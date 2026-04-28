import threading
import time
import os
from typing import Any, Dict, Iterable
from urllib.parse import urljoin
from flask import Flask, render_template_string, request, Response, jsonify
import requests
from werkzeug.serving import make_server
from loguru import logger

HTML_PAGE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="color-scheme" content="light dark">
  <meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no" />
  <title>endpoint webchat streaming test</title>
  <style>
    :root { --panel: #7f81861e; --line: #8f90a054; --accent: #0f766e; --accent-dim: #115e59; --danger: #b91c1c; }
    * { box-sizing: border-box; }
    body { margin: 0; font-family: ui-rounded, sans-serif; min-height: 100vh; }
    .shell { display: grid; grid-template-columns: 340px 1fr; height: 100vh; background: var(--panel); }
    .panel { overflow: hidden; display: flex; flex-direction: column; height: 100%; }
    .chats { border-right: 1px solid var(--line); }
    .panel h2 { margin: 0; padding: 16px; font-size: 14px; border-bottom: 1px solid var(--line); }
    #chat-list { list-style: none; overflow-y: auto; flex: 1; padding: 0; margin: 0; }
    #chat-list li { padding: 12px 16px; border-bottom: 1px solid #7f7f7f5f; cursor: pointer; transition: background .2s; }
    #chat-list li:hover { background: #7f7f7f1a; }
    #chat-list li.active { border-left: 3px solid var(--accent); background: #7f7f7f2a; }
    form { display: flex; gap: 8px; padding: 12px; border-top: 1px solid var(--line); }
    .chat-actions { display: flex; gap: 8px; padding: 10px 12px; border-top: 1px solid var(--line); }
    .chat-actions button { flex: 1; padding: 7px 10px; }
    .toolbar { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; padding: 10px 12px; border-top: 1px solid var(--line); }
    .toolbar label { font-size: 12px; font-weight: 700; opacity: .78; }
    select { min-width: 220px; max-width: 100%; border-radius: 6px; border: 1px solid var(--line); padding: 7px 8px; font: inherit; background: Canvas; color: CanvasText; }
    textarea { flex: 1; border-radius: 6px; border: 1px solid var(--line); padding: 8px; font: inherit; }
    button { cursor: pointer; background: var(--accent); border: none; border-radius: 6px; padding: 8px 16px; color: white; font-weight: 600; }
    button:hover { background: var(--accent-dim); }
    #messages { padding: 20px; overflow-y: auto; display: flex; flex-direction: column; gap: 12px; flex: 1; }
    .msg { max-width: 80%; border-radius: 12px; padding: 10px 14px; border: 1px solid var(--line); line-height: 1.4; }
    .user { align-self: flex-end; background: #94a1b933; border-bottom-right-radius: 4px; }
    .assistant { align-self: flex-start; background: #7f7f7f1f; border-bottom-left-radius: 4px; }
    .system { align-self: center; font-size: 12px; opacity: 0.7; font-style: italic; border: none; background: none; }
    .error { color: #f87171; border-color: #f87171; }
    .msg :first-child { margin-top: 0; }
    .msg :last-child { margin-bottom: 0; }
    .msg p { margin: 0 0 0.7em; }
    .msg h1, .msg h2, .msg h3, .msg h4, .msg h5, .msg h6 { margin: 0.15em 0 0.45em; line-height: 1.2; }
    .msg h1 { font-size: 1.35em; }
    .msg h2 { font-size: 1.2em; }
    .msg h3 { font-size: 1.08em; }
    .msg h4, .msg h5, .msg h6 { font-size: 1em; }
    .msg hr { border: 0; border-top: 1px solid var(--line); margin: 0.35em 0 0.7em; }
    .msg ul, .msg ol { margin: 0 0 0.7em; padding-left: 1.4em; }
    .msg blockquote { margin: 0 0 0.7em; padding-left: 0.8em; border-left: 3px solid var(--line); opacity: .86; }
    .msg pre { overflow-x: auto; padding: 10px; border-radius: 6px; background: #0000001f; }
    .msg code { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: .92em; background: #00000018; border-radius: 4px; padding: 0.1em 0.28em; }
    .msg pre code { background: none; padding: 0; }
    .msg a { color: var(--accent); }
    .msg table { border-collapse: collapse; margin: 0 0 0.7em; width: 100%; }
    .msg th, .msg td { border: 1px solid var(--line); padding: 6px 8px; text-align: left; }
    .msg th { background: #00000014; }
  </style>
</head>
<body>
  <main class="shell">
    <section class="panel chats">
      <h2>Chats</h2>
      <ul id="chat-list"></ul>
      <div class="chat-actions">
        <button type="button" id="export-chats-btn">Export</button>
        <button type="button" id="import-chats-btn">Import</button>
        <input id="import-chats-file" type="file" accept="application/json,.json" hidden />
      </div>
      <form id="new-chat-form"><input id="chat-title" placeholder="Session Name" required style="flex:1; padding:8px; border-radius:6px; border:1px solid var(--line);" /><button type="submit">New</button></form>
    </section>
    <section class="panel chat">
      <div id="messages"></div>
      <div class="toolbar">
        <label for="model-select">Model</label>
        <select id="model-select" disabled>
          <option value="">Loading models...</option>
        </select>
        <label for="translate-select">Translate</label>
        <select id="translate-select">
          <option value="">Off</option>
          <option value="English">English</option>
          <option value="Spanish">Spanish</option>
          <option value="French">French</option>
          <option value="German">German</option>
          <option value="Italian">Italian</option>
          <option value="Portuguese">Portuguese</option>
          <option value="Japanese">Japanese</option>
          <option value="Korean">Korean</option>
          <option value="Chinese">Chinese</option>
        </select>
      </div>
      <form id="send-form">
        <textarea id="prompt" placeholder="Type a message" required></textarea>
        <input id="image-file" type="file" accept="image/*" />
        <button type="submit" id="send-btn">Send</button>
      </form>
    </section>
  </main>

  <script>
    let activeId = null;
    let sessions = JSON.parse(localStorage.getItem('endpoint_sessions') || '[]');
    let selectedModel = localStorage.getItem('endpoint_selected_model') || '';
    let translationLanguage = localStorage.getItem('endpoint_translation_language') || '';
    const endpointUrl = "/v1/responses";
    const modelsUrl = "/v1/models";

    const escapeHtml = (value) => value
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');

    const renderInlineMarkdown = (value) => {
      const codeParts = [];
      let text = escapeHtml(value).replace(/`([^`]+)`/g, (_, code) => {
        const token = `@@CODE${codeParts.length}@@`;
        codeParts.push(`<code>${code}</code>`);
        return token;
      });
      text = text
        .replace(/&lt;br\\s*\\/?&gt;/gi, '<br>')
        .replace(/\\[([^\\]]+)\\]\\((https?:\\/\\/[^\\s)]+)\\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>')
        .replace(/\\*\\*([^*]+)\\*\\*/g, '<strong>$1</strong>')
        .replace(/__([^_]+)__/g, '<strong>$1</strong>')
        .replace(/\\*([^*]+)\\*/g, '<em>$1</em>')
        .replace(/_([^_]+)_/g, '<em>$1</em>');
      codeParts.forEach((html, index) => {
        text = text.replace(`@@CODE${index}@@`, html);
      });
      return text;
    };

    const renderMarkdown = (content) => {
      const lines = content.replace(/\\r\\n/g, '\\n').split('\\n');
      const html = [];
      let paragraph = [];
      let listType = null;
      let inCode = false;
      let codeLines = [];
      let tableRows = [];

      const flushParagraph = () => {
        if (paragraph.length) {
          html.push(`<p>${renderInlineMarkdown(paragraph.join(' '))}</p>`);
          paragraph = [];
        }
      };
      const closeList = () => {
        if (listType) {
          html.push(`</${listType}>`);
          listType = null;
        }
      };
      const splitTableRow = (line) => line
        .trim()
        .replace(/^\\|/, '')
        .replace(/\\|$/, '')
        .split('|')
        .map(cell => cell.trim());
      const isTableDivider = (line) => /^\\s*\\|?\\s*:?-{3,}:?\\s*(\\|\\s*:?-{3,}:?\\s*)+\\|?\\s*$/.test(line);
      const flushTable = () => {
        if (!tableRows.length) return;
        const [header, divider, ...body] = tableRows;
        if (!divider || !isTableDivider(divider)) {
          paragraph.push(...tableRows);
          tableRows = [];
          return;
        }
        const headerCells = splitTableRow(header)
          .map(cell => `<th>${renderInlineMarkdown(cell)}</th>`)
          .join('');
        const bodyRows = body.map(row => {
          const cells = splitTableRow(row)
            .map(cell => `<td>${renderInlineMarkdown(cell)}</td>`)
            .join('');
          return `<tr>${cells}</tr>`;
        }).join('');
        html.push(`<table><thead><tr>${headerCells}</tr></thead><tbody>${bodyRows}</tbody></table>`);
        tableRows = [];
      };

      for (const line of lines) {
        if (line.startsWith('```')) {
          if (inCode) {
            html.push(`<pre><code>${escapeHtml(codeLines.join('\\n'))}</code></pre>`);
            codeLines = [];
            inCode = false;
          } else {
            flushParagraph();
            closeList();
            flushTable();
            inCode = true;
          }
          continue;
        }
        if (inCode) {
          codeLines.push(line);
          continue;
        }

        if (!line.trim()) {
          flushParagraph();
          closeList();
          flushTable();
          continue;
        }

        if (line.includes('|')) {
          flushParagraph();
          closeList();
          tableRows.push(line);
          continue;
        } else {
          flushTable();
        }

        if (/^\\s*([-*_])\\s*(\\1\\s*){2,}$/.test(line)) {
          flushParagraph();
          closeList();
          html.push('<hr>');
          continue;
        }

        const heading = line.match(/^(#{1,6})\\s+(.+)$/);
        if (heading) {
          flushParagraph();
          closeList();
          const level = heading[1].length;
          html.push(`<h${level}>${renderInlineMarkdown(heading[2])}</h${level}>`);
          continue;
        }

        const quote = line.match(/^>\\s?(.+)$/);
        if (quote) {
          flushParagraph();
          closeList();
          html.push(`<blockquote>${renderInlineMarkdown(quote[1])}</blockquote>`);
          continue;
        }

        const ordered = line.match(/^\\s*\\d+\\.\\s+(.+)$/);
        const unordered = line.match(/^\\s*[-*+]\\s+(.+)$/);
        if (ordered || unordered) {
          flushParagraph();
          const nextType = ordered ? 'ol' : 'ul';
          if (listType !== nextType) {
            closeList();
            listType = nextType;
            html.push(`<${listType}>`);
          }
          html.push(`<li>${renderInlineMarkdown((ordered || unordered)[1])}</li>`);
          continue;
        }

        closeList();
        paragraph.push(line.trim());
      }

      if (inCode) html.push(`<pre><code>${escapeHtml(codeLines.join('\\n'))}</code></pre>`);
      flushTable();
      flushParagraph();
      closeList();
      return html.join('');
    };

    const setMsgContent = (el, content) => {
      if (el.classList.contains('system') || el.classList.contains('error')) {
        el.textContent = content;
      } else {
        el.innerHTML = renderMarkdown(content);
      }
      document.getElementById('messages').scrollTop = document.getElementById('messages').scrollHeight;
    };

    const addMsgToUI = (role, content, isError = false) => {
      const el = document.createElement('div');
      el.className = `msg ${role} ${isError ? 'error' : ''}`;
      document.getElementById('messages').appendChild(el);
      setMsgContent(el, content);
      return el;
    };

    const saveHistory = (id, history) => {
      localStorage.setItem(`history_${id}`, JSON.stringify(history));
    };

    const getHistory = (id) => {
      return JSON.parse(localStorage.getItem(`history_${id}`) || '[]');
    };

    const normalizeMessageContent = (content) => {
      if (typeof content === 'string') return content;
      if (!Array.isArray(content)) return String(content ?? '');
      return content.map(part => {
        if (typeof part === 'string') return part;
        if (!part || typeof part !== 'object') return '';
        if (typeof part.text === 'string') return part.text;
        if (part.type === 'input_text' && typeof part.text === 'string') return part.text;
        if (part.type === 'output_text' && typeof part.text === 'string') return part.text;
        if (part.type === 'image_url') return '[image]';
        return '';
      }).filter(Boolean).join('\\n');
    };

    const toOpenAiMessage = (message) => ({
      role: message.role,
      content: normalizeMessageContent(message.content)
    });

    const fromOpenAiMessage = (message) => {
      const role = ['system', 'user', 'assistant'].includes(message.role) ? message.role : 'user';
      return {
        role,
        content: normalizeMessageContent(message.content)
      };
    };

    const historyMessageToInputItem = (message) => {
      const role = ['system', 'user', 'assistant'].includes(message.role) ? message.role : 'user';
      const text = normalizeMessageContent(message.content).trim();
      if (!text) return null;
      return {
        type: "message",
        role,
        content: [{
          type: role === "assistant" ? "output_text" : "input_text",
          text
        }]
      };
    };

    const newUserInputItem = (contentParts) => ({
      type: "message",
      role: "user",
      content: contentParts
    });

    const currentExportPayload = () => ({
      object: 'chat.history',
      exported_at: new Date().toISOString(),
      data: sessions.map(session => ({
        title: session.title,
        messages: getHistory(session.id)
          .filter(message => ['system', 'user', 'assistant'].includes(message.role))
          .map(toOpenAiMessage)
      }))
    });

    const downloadJson = (filename, data) => {
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    };

    const sessionTitleFromMessages = (messages, fallback) => {
      const firstUser = messages.find(message => message.role === 'user' && message.content);
      if (!firstUser) return fallback;
      return firstUser.content.replace(/\\s+/g, ' ').slice(0, 48) || fallback;
    };

    const importedSessionsFromJson = (data) => {
      if (Array.isArray(data)) {
        if (data.every(item => item && typeof item === 'object' && 'role' in item)) {
          const messages = data.map(fromOpenAiMessage).filter(message => message.content);
          return [{ title: sessionTitleFromMessages(messages, 'Imported chat'), messages }];
        }
        return data.flatMap((item, index) => importedSessionsFromJson({
          title: item && item.title ? item.title : `Imported chat ${index + 1}`,
          messages: item && (item.messages || item.history)
        }));
      }

      if (!data || typeof data !== 'object') {
        throw new Error('JSON must be an object or array');
      }

      if (Array.isArray(data.data)) {
        return data.data.flatMap((item, index) => importedSessionsFromJson({
          title: item && item.title ? item.title : `Imported chat ${index + 1}`,
          messages: item && (item.messages || item.history)
        }));
      }

      if (Array.isArray(data.messages) || Array.isArray(data.history)) {
        const rawMessages = data.messages || data.history;
        const messages = rawMessages.map(fromOpenAiMessage).filter(message => message.content);
        if (messages.length === 0) return [];
        return [{
          title: data.title || sessionTitleFromMessages(messages, 'Imported chat'),
          messages
        }];
      }

      if (data.choices && Array.isArray(data.choices)) {
        const messages = data.choices
          .map(choice => choice && choice.message)
          .filter(Boolean)
          .map(fromOpenAiMessage)
          .filter(message => message.content);
        return messages.length ? [{ title: data.title || 'Imported chat', messages }] : [];
      }

      throw new Error('No OpenAI-style messages found');
    };

    const importChatHistory = (data) => {
      const imported = importedSessionsFromJson(data);
      if (imported.length === 0) {
        throw new Error('No messages found');
      }

      const created = imported.map((item, index) => {
        const id = `sess_${Date.now().toString(16)}_${index}`;
        const title = item.title || `Imported chat ${index + 1}`;
        saveHistory(id, item.messages);
        return { id, title };
      });
      sessions = [...created, ...sessions];
      selectSession(created[0].id);
      return created.length;
    };

    const selectSession = (id) => {
      activeId = id;
      renderSessions();
      const messagesContainer = document.getElementById('messages');
      messagesContainer.innerHTML = '';

      const history = getHistory(id);
      if (history.length === 0) {
        addMsgToUI('system', 'New session started.');
      } else {
        history.forEach(m => addMsgToUI(m.role, m.content));
      }
    };

    const translationInstructions = () => {
      if (!translationLanguage) return undefined;
      return `Translate all human-readable prose in the assistant response into ${translationLanguage} as it streams. Preserve Markdown syntax and structure exactly, including heading markers, thematic breaks, code blocks, inline code, links, lists, tables, and literal <br> line break tags. Translate heading text and table cell text, but do not translate code, URLs, <br> tags, or Markdown punctuation. Do not add commentary about the translation.`;
    };

    const renderSessions = () => {
      const list = document.getElementById('chat-list');
      list.innerHTML = '';
      sessions.forEach(s => {
        const li = document.createElement('li');
        li.textContent = s.title;
        if (s.id === activeId) li.className = 'active';
        li.onclick = () => selectSession(s.id);
        list.appendChild(li);
      });
      localStorage.setItem('endpoint_sessions', JSON.stringify(sessions));
    };

    const loadModels = async () => {
      const select = document.getElementById('model-select');
      try {
        const r = await fetch(modelsUrl);
        const data = await r.json();
        if (!r.ok) throw new Error(data.error || 'Failed to load models');

        const models = Array.isArray(data.data) ? data.data : [];
        select.innerHTML = '';
        if (models.length === 0) {
          select.appendChild(new Option('No models available', ''));
          return;
        }

        models
          .map(model => typeof model === 'string' ? model : model.id)
          .filter(Boolean)
          .sort((a, b) => a.localeCompare(b))
          .forEach(id => select.appendChild(new Option(id, id)));

        if (!selectedModel || !models.some(model => (typeof model === 'string' ? model : model.id) === selectedModel)) {
          selectedModel = select.options[0].value;
          localStorage.setItem('endpoint_selected_model', selectedModel);
        }
        select.value = selectedModel;
        select.disabled = false;
      } catch (err) {
        select.innerHTML = '';
        select.appendChild(new Option('Failed to load models', ''));
        addMsgToUI('system', 'Error loading models: ' + err.message, true);
      }
    };

    const readFileAsDataUrl = (file) => new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = () => reject(reader.error || new Error('Failed to read file'));
      reader.readAsDataURL(file);
    });

    const parseSse = (chunk, onEvent) => {
      const events = chunk.split('\\n\\n');
      for (const evt of events) {
        if (!evt.trim()) continue;
        let eventName = '';
        let dataLines = [];
        evt.split('\\n').forEach(line => {
          if (line.startsWith('event:')) eventName = line.slice(6).trim();
          if (line.startsWith('data:')) dataLines.push(line.slice(5).trim());
        });
        const data = dataLines.join('\\n');
        if (!data) continue;
        onEvent(eventName, data);
      }
    };

    document.getElementById('new-chat-form').onsubmit = (e) => {
      e.preventDefault();
      const title = document.getElementById('chat-title').value;
      const id = 'sess_' + Date.now().toString(16);
      sessions.unshift({ id, title });
      document.getElementById('chat-title').value = '';
      selectSession(id);
    };

    document.getElementById('export-chats-btn').onclick = () => {
      downloadJson(`chat-history-${new Date().toISOString().slice(0, 10)}.json`, currentExportPayload());
    };

    document.getElementById('import-chats-btn').onclick = () => {
      document.getElementById('import-chats-file').click();
    };

    document.getElementById('import-chats-file').onchange = async (e) => {
      const file = e.target.files && e.target.files[0] ? e.target.files[0] : null;
      e.target.value = '';
      if (!file) return;
      try {
        const data = JSON.parse(await file.text());
        const count = importChatHistory(data);
        addMsgToUI('system', `Imported ${count} chat${count === 1 ? '' : 's'}.`);
      } catch (err) {
        addMsgToUI('system', 'Import error: ' + err.message, true);
      }
    };

    document.getElementById('send-form').onsubmit = async (e) => {
      e.preventDefault();
      if (!activeId) {
        alert("Please select or create a session first.");
        return;
      }
      if (!selectedModel) {
        alert("Please select a model first.");
        return;
      }

      const promptEl = document.getElementById('prompt');
      const imageInput = document.getElementById('image-file');
      const imageFile = imageInput.files && imageInput.files[0] ? imageInput.files[0] : null;
      const content = promptEl.value.trim();
      if (!content && !imageFile) return;

      const sendBtn = document.getElementById('send-btn');
      promptEl.value = '';
      imageInput.value = '';
      promptEl.disabled = true;
      sendBtn.disabled = true;

      const history = getHistory(activeId);

      const userLabel = imageFile ? (content ? content + " [image]" : "[image]") : content;
      addMsgToUI('user', userLabel);
      history.push({ role: 'user', content: userLabel });
      saveHistory(activeId, history);

      let streamEl = null;
      let streamText = '';

      try {
        const imageDataUrl = imageFile ? await readFileAsDataUrl(imageFile) : null;
        const contentParts = [];
        if (content) contentParts.push({ type: "input_text", text: content });
        if (imageDataUrl) contentParts.push({ type: "image_url", image_url: { url: imageDataUrl } });
        const priorInput = history
          .slice(0, -1)
          .map(historyMessageToInputItem)
          .filter(Boolean);
        const inputPayload = [
          ...priorInput,
          newUserInputItem(contentParts)
        ];
        const r = await fetch(endpointUrl, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            input: inputPayload,
            instructions: translationInstructions(),
            model: selectedModel,
            user: "web-test-user",
            stream: true
          })
        });

        const contentType = r.headers.get('content-type') || '';
        if (!r.ok || !contentType.includes('text/event-stream')) {
          const data = await r.json();
          throw new Error(data.error || 'Server error');
        }

        streamEl = addMsgToUI('assistant', '');

        const reader = r.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';
        let finalResponseId = null;

        while (true) {
          const { value, done } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const parts = buffer.split('\\n\\n');
          buffer = parts.pop();
          parts.forEach(part => {
            parseSse(part, (event, data) => {
              if (data === '[DONE]') return;
              let payload = null;
              try { payload = JSON.parse(data); } catch (_) { payload = null; }

              if (event === 'response.output_text.delta' && payload && payload.delta) {
                streamText += payload.delta;
                setMsgContent(streamEl, streamText);
              } else if (event === 'response.completed' && payload) {
                finalResponseId = payload.id || finalResponseId;
                if (payload.output && Array.isArray(payload.output)) {
                  const msgItem = payload.output.find(item => item.type === 'message');
                  if (msgItem && msgItem.content && Array.isArray(msgItem.content)) {
                    const textPart = msgItem.content.find(c => c.type === 'text');
                    if (textPart) streamText = textPart.text;
                  }
                }
                setMsgContent(streamEl, streamText);
              } else if (event === 'response.error') {
                throw new Error((payload && payload.error) || 'Server error');
              }
            });
          });
        }

        if (streamText) {
          history.push({ role: 'assistant', content: streamText, id: finalResponseId });
          saveHistory(activeId, history);
        } else {
          addMsgToUI('system', 'No output received.', true);
        }

      } catch (err) {
        addMsgToUI('system', 'Error: ' + err.message, true);
      } finally {
        promptEl.disabled = false;
        sendBtn.disabled = false;
        promptEl.focus();
      }
    };

    document.getElementById('model-select').onchange = (e) => {
      selectedModel = e.target.value;
      localStorage.setItem('endpoint_selected_model', selectedModel);
    };

    const translateSelect = document.getElementById('translate-select');
    translateSelect.value = translationLanguage;
    translateSelect.onchange = (e) => {
      translationLanguage = e.target.value;
      localStorage.setItem('endpoint_translation_language', translationLanguage);
    };

    loadModels();

    if (sessions.length > 0) {
      selectSession(sessions[0].id);
    } else {
      renderSessions();
    }
  </script>
</body>
</html>
"""

class TestEndpointStreamingWebChat:
    def __init__(self, port=8082):
        self.app = Flask(__name__)
        self.port = port
        self._setup_routes()
        self.config = {}

    def _config_value(self, name: str, default: Any = None) -> Any:
        if isinstance(self.config, dict):
            return self.config.get(name, default)
        return getattr(self.config, name, default)

    def _endpoint_url(self, path: str) -> str:
        path_name = path.strip("/").split("/")[-1]
        configured = self._config_value(f"{path_name}_url")
        if configured:
            return configured

        responses_url = self._config_value("endpoint_url", "http://localhost:8080/v1/responses")
        if responses_url.endswith("/v1/responses"):
            return responses_url[:-len("/v1/responses")] + path
        return urljoin(responses_url.rstrip("/") + "/", path.lstrip("/"))

    def _auth_headers(self) -> Dict[str, str]:
        return {
            'Content-Type': 'application/json',
            'Authorization': 'Bearer ' + os.getenv('NANOBOT_API_KEY', '')
        }

    def _setup_routes(self) -> None:
        """Define routes for the test interface."""

        @self.app.route('/')
        def index():
            return render_template_string(HTML_PAGE)

        @self.app.route('/v1/responses', methods=['POST'])
        def proxy_stream():
            """Proxy the streaming request to the actual EndpointChannel."""
            endpoint_url = self._endpoint_url("/v1/responses")
            payload = dict(request.json or {})
            payload["stream"] = True
            try:
                upstream = requests.post(
                    endpoint_url,
                    headers=self._auth_headers(),
                    json=payload,
                    timeout=self._config_value("request_timeout", 65.0),
                    stream=True
                )

                def generate():
                    for chunk in upstream.iter_content(chunk_size=8192):
                        if chunk:
                            yield chunk

                headers = {
                    "Cache-Control": "no-cache",
                    "Connection": "keep-alive",
                    "X-Accel-Buffering": "no"
                }
                return Response(generate(), status=upstream.status_code, mimetype="text/event-stream", headers=headers)
            except Exception as e:
                logger.error(f"Responses streaming proxy error: {e}")
                return jsonify({"error": str(e)}), 500

        @self.app.route('/v1/models', methods=['GET'])
        def proxy_models():
            """Proxy model listing to the configured endpoint."""
            models_url = self._endpoint_url("/v1/models")
            try:
                upstream = requests.get(
                    models_url,
                    headers=self._auth_headers(),
                    timeout=self._config_value("request_timeout", 65.0)
                )
                content_type = upstream.headers.get("Content-Type", "application/json")
                return Response(upstream.content, status=upstream.status_code, content_type=content_type)
            except Exception as e:
                logger.error(f"Models proxy error: {e}")
                return jsonify({"error": str(e)}), 500

    def start(self):
        self._server = make_server("0.0.0.0", self.port, self.app)
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        logger.info(f"Streaming test UI running on http://0.0.0.0:{self.port}")

if __name__ == "__main__":
    ui = TestEndpointStreamingWebChat()
    ui.start()
    try:
        while True: time.sleep(1)
    except KeyboardInterrupt: pass
