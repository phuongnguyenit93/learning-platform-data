# Clipboard API: reading, writing, and protecting data in the system clipboard

> **Chapter:** Permissions  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyzing security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms; practicing defense against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and verifying real-world behavior.

The clipboard is a temporary data area managed by the operating system that lets users transfer text, images, or formatted content across applications. Websites can participate in this workflow through two API groups: the **Clipboard Event API** handles user-initiated copy/cut/paste operations; the **Async Clipboard API** lets JavaScript read from or write to the clipboard using Promises.

The clipboard can hold highly sensitive data such as passwords, verification codes, addresses, tokens, command snippets, or customer information. Consequently, browsers enforce secure context, user activation, permissions, or prompts depending on the case. A page must never read the clipboard automatically on load or silently alter what the user is copying.

This lesson explains both API groups, reading/writing text and multi-format data, permission differences across browsers, safely handling pasted content, iframe policies, and verifying behavior using a Node.js application running on `localhost`.

## Learning objectives

After this lesson, learners can:

1. Distinguish the Clipboard Event API from the Async Clipboard API.
2. Use `navigator.clipboard.readText()` and `writeText()` for text data.
3. Use `ClipboardItem`, `read()`, and `write()` for HTML, text, and images where supported by the browser.
4. Handle `copy`, `cut`, and `paste` via `ClipboardEvent.clipboardData`.
5. Explain secure context, focus, user activation, and permission requirements.
6. Understand why the Permissions API does not provide a single uniform clipboard permission model across all browsers.
7. Delegate `clipboard-read` and `clipboard-write` to iframes when needed and supported by the browser.
8. Treat pasted HTML as untrusted data to prevent DOM XSS.
9. Identify clipboard poisoning, pastejacking, and data exfiltration risks.
10. Check API support, handle errors, and design sensible fallbacks.

## 1. Clipboard and the two API groups

### 1.1 What is the system clipboard?

The system clipboard is a temporary buffer provided by the operating system. Users can copy from one application, switch to another, and paste. A single clipboard item can contain multiple representations of the same content, for example:

- `text/plain`: plain text content.
- `text/html`: formatted HTML content.
- `image/png`: PNG image data.
- Other MIME types or custom formats depending on the browser and OS.

A table in a document editor can be copied simultaneously as an HTML table and tab-separated text. The receiving application can choose whichever representation it understands.

### 1.2 Clipboard Event API

Main events:

- `copy`: the user performs a copy operation.
- `cut`: the user cuts selected content.
- `paste`: the user pastes data into the page.
- `clipboardchange`: notifies of clipboard changes in supporting browsers.

Inside an event handler, the `clipboardData` property provides a `DataTransfer` object to read or write appropriate representations. For example, a `copy` event can set `text/plain` or `text/html` and call `preventDefault()` to replace the default behavior.

The Clipboard Event API is tied to user actions. It is not an API for a page to read the clipboard freely at arbitrary times.

### 1.3 Async Clipboard API

The Async Clipboard API accesses the clipboard via `navigator.clipboard`:

~~~js
await navigator.clipboard.writeText('Copied content');
const text = await navigator.clipboard.readText();
~~~

Common methods:

| Method | Purpose |
|---|---|
| `navigator.clipboard.writeText(text)` | Write plain text |
| `navigator.clipboard.readText()` | Read text representation |
| `navigator.clipboard.write(items)` | Write one or more `ClipboardItem`s |
| `navigator.clipboard.read()` | Read `ClipboardItem`s and representations |

These methods return Promises because interacting with the system clipboard is asynchronous and may require permission checks or waiting on the browser/OS.

### 1.4 Do not use execCommand for new code

`document.execCommand('copy')` and `document.execCommand('paste')` are legacy mechanisms and are deprecated. They behave inconsistently across browsers and are not the primary choice for new applications.

Prefer the Async Clipboard API for asynchronous operations. Use the Clipboard Event API when customizing data attached to genuine user `copy`/`cut`/`paste` actions.

The Async Clipboard API is exposed on a document's `Navigator`, not on `WorkerNavigator`. Workers cannot call `navigator.clipboard` directly; if an application needs clipboard access, handle it in the `window` context after a user action.

## 2. Security requirements when accessing the clipboard

### 2.1 Secure context

The Async Clipboard API is only exposed in a secure context. In production, use HTTPS with a valid certificate.

`localhost`/loopback origins are generally treated by browsers as potentially trustworthy for development. Therefore, a lab on `localhost` can use the Clipboard API without configuring TLS certificates. Do not generalize this exception to internal hostnames or LAN IP addresses served over HTTP.

Check:

~~~js
if (!window.isSecureContext) {
  console.warn('Page is not in a secure context.');
}

if (!navigator.clipboard) {
  console.warn('Async Clipboard API is unavailable.');
}
~~~

Secure context is a necessary condition, not a guarantee that the browser allows the operation.

### 2.2 User activation

Browsers generally require a direct user interaction, especially for clipboard reads. An appropriate example is calling `readText()` inside the handler of a Paste button the user just clicked.

~~~js
pasteButton.addEventListener('click', async () => {
  try {
    const text = await navigator.clipboard.readText();
    output.textContent = text;
  } catch (error) {
    output.textContent = 'Unable to read clipboard: ' + error.name;
  }
});
~~~

Do not delay a clipboard operation across many asynchronous steps before calling the API. Transient user activation has a short lifetime and can expire before the browser checks permissions.

For clipboard writes, many browsers also require user activation. Chromium may allow writes once permission has been granted; Firefox and Safari generally require a user interaction for each write.

### 2.3 Focus and document state

The Async Clipboard API typically requires the document to have focus. A background tab should not be treated as allowed to read the clipboard arbitrarily.

If an operation is denied, check:

- Is the page in a secure context?
- Does the tab/document have focus?
- Was the API called directly from a user interaction?
- Does the browser require a prompt or separate permission?
- Has an iframe been delegated the clipboard feature?
- Did the user deny permission or did browser policy block it?

### 2.4 Permissions API is inconsistent across browsers

Do not assume every browser supports the same permission names or prompt flows:

| Browser family | Clipboard read | Clipboard write |
|---|---|---|
| Chromium | May use `clipboard-read` permission and prompt when needed; usually requires document focus | May rely on `clipboard-write` permission or transient activation |
| Firefox | Typically relies on transient activation and a temporary browser paste prompt | Typically requires transient activation |
| Safari | Typically relies on transient activation and a temporary browser paste prompt | Typically requires transient activation |

Details can change across versions, configurations, and platforms. Firefox and Safari do not implement the `clipboard-read` and `clipboard-write` descriptors under the Chromium model described on MDN. The current W3C Working Draft is also adjusting the permission model; do not treat one browser's permission names as a universal compatibility contract.

You can try querying permission on supporting browsers:

~~~js
async function inspectClipboardPermission(name) {
  if (!navigator.permissions?.query) {
    return 'Permissions API unavailable';
  }

  try {
    const result = await navigator.permissions.query({ name });
    return result.state;
  } catch {
    return 'Browser does not support querying this permission';
  }
}

const readState = await inspectClipboardPermission('clipboard-read');
const writeState = await inspectClipboardPermission('clipboard-write');

console.log({ readState, writeState });
~~~

The query may reject because the browser does not recognize the descriptor. Handle this with `try/catch` and perform the operation inside a user gesture; never block the feature simply because the permission query failed.

### 2.5 Clipboard permissions and iframes

In Chromium, an iframe accessing the clipboard may require Permissions Policy for `clipboard-read` and `clipboard-write`. The parent page's header can restrict which origins are delegated:

~~~http
Permissions-Policy: clipboard-read=(self "https://editor.example"), clipboard-write=(self "https://editor.example")
~~~

The iframe can declare:

~~~html
<iframe
  src="https://editor.example/embed"
  title="Editor"
  allow="clipboard-read; clipboard-write">
</iframe>
~~~

In the HTML `allow` attribute, a feature name without an explicit allowlist typically uses the origin of `src`. The upstream header remains the upper bound; an iframe cannot enable a feature that an ancestor has blocked.

Permissions Policy and iframe `allow` syntax have varying browser support. Test on target browsers. This configuration also does not replace secure context, user activation, or permission prompts.

## 3. Writing text with writeText()

### 3.1 Basic example

~~~html
<button id="copy" type="button">Copy reference code</button>
<p id="status" aria-live="polite"></p>
~~~

~~~js
const copyButton = document.querySelector('#copy');
const status = document.querySelector('#status');

copyButton.addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText('ORDER-2026-0042');
    status.textContent = 'Reference code copied.';
  } catch (error) {
    status.textContent = 'Copy failed: ' + error.name;
  }
});
~~~

The Promise resolves once the browser has updated the clipboard. Display the success message only after `await` completes.

### 3.2 Do not report success before the API completes

Avoid:

~~~js
navigator.clipboard.writeText(value);
status.textContent = 'Copied';
~~~

The Promise may reject due to `NotAllowedError`, unfocused document, browser policy, or an OS error. The right approach is to `await` and handle errors.

### 3.3 Fallback when the API is unavailable

If the Async Clipboard API is unavailable, the application can provide a button that selects the content so the user can copy using keyboard shortcuts or the browser menu. There is no need to call `execCommand` just to try automating every browser.

~~~js
if (!navigator.clipboard?.writeText) {
  status.textContent = 'Please select the content and use Ctrl+C or Cmd+C.';
}
~~~

Fallbacks should keep the user in control and never silently modify the clipboard.

## 4. Reading text with readText()

### 4.1 Read only when requested by the user

~~~html
<button id="paste" type="button">Paste clipboard content</button>
<textarea id="destination" rows="4"></textarea>
<p id="paste-status" aria-live="polite"></p>
~~~

~~~js
const pasteButton = document.querySelector('#paste');
const destination = document.querySelector('#destination');
const pasteStatus = document.querySelector('#paste-status');

pasteButton.addEventListener('click', async () => {
  try {
    const text = await navigator.clipboard.readText();
    destination.value = text;
    pasteStatus.textContent = text
      ? 'Text content read.'
      : 'Clipboard contains no text.';
  } catch (error) {
    pasteStatus.textContent = 'Unable to read clipboard: ' + error.name;
  }
});
~~~

This is a sensitive action because the clipboard may hold passwords, tokens, or personal data. The button should clearly describe its function and read only when the user requests it.

### 4.2 An empty result is not necessarily an error

`readText()` may return an empty string when the clipboard is empty or contains no text representation that the browser can return. Distinguish an empty string from a Promise rejection.

### 4.3 NotAllowedError

`NotAllowedError` generally means the browser did not permit the operation at the time of the call. Possible causes include:

- User denied the prompt.
- Missing user activation.
- Document does not have focus.
- Browser disallows clipboard reading in the current context.
- Iframe has not been delegated the feature.
- Access is blocked by browser or OS policy.

Do not loop `readText()` repeatedly to force a prompt. Display clear guidance and let the user use the browser's default paste if appropriate.

## 5. Reading and writing multiple formats with ClipboardItem

### 5.1 One item can have multiple representations

A `ClipboardItem` can contain multiple formats of the same content. For example, an app can write formatted HTML alongside a plain text fallback:

~~~js
const html = '<strong>Notification</strong><p>Your order has been confirmed.</p>';
const plain = 'Notification\nYour order has been confirmed.';

const item = new ClipboardItem({
  'text/html': new Blob([html], { type: 'text/html' }),
  'text/plain': new Blob([plain], { type: 'text/plain' })
});

await navigator.clipboard.write([item]);
~~~

The receiving app can choose HTML to preserve formatting or plain text if it does not support HTML.

HTML written to the clipboard must be generated from trusted content or sanitized beforehand. Do not concatenate untrusted user input directly into an HTML string and write it to the clipboard.

### 5.2 Reading representations

~~~js
const items = await navigator.clipboard.read();

for (const item of items) {
  console.log('Formats:', item.types);

  if (item.types.includes('text/plain')) {
    const blob = await item.getType('text/plain');
    const text = await blob.text();
    console.log('Plain text:', text);
  }

  if (item.types.includes('text/html')) {
    const blob = await item.getType('text/html');
    const html = await blob.text();

    // Treat strictly as untrusted data.
    console.log('HTML from clipboard:', html);
  }
}
~~~

Never assign HTML read from the clipboard directly to `innerHTML`. Use `textContent` when only displaying text; if rich HTML is required, sanitize it with a dedicated library and apply an allowlist of elements/attributes.

### 5.3 Checking format support

Commonly supported formats include `text/plain`, `text/html`, and `image/png`. Other formats like SVG or custom formats have varying support.

You can check beforehand:

~~~js
if (typeof ClipboardItem !== 'undefined' &&
    ClipboardItem.supports?.('image/png')) {
  console.log('Browser supports image/png in ClipboardItem.');
}
~~~

Some OSes/browsers only allow writing one `ClipboardItem` per `write()` call. Do not assume all platforms preserve multiple items or custom formats identically.

### 5.4 Writing a PNG image

If you already have a PNG image `Blob`:

~~~js
async function copyPng(blob) {
  if (!ClipboardItem.supports('image/png')) {
    throw new Error('Browser does not support writing image/png.');
  }

  const item = new ClipboardItem({
    'image/png': blob
  });

  await navigator.clipboard.write([item]);
}
~~~

The `Blob` must have the correct MIME type. Do not read untrusted files or URLs and write them to the clipboard without validating origin, size, and content.

### 5.5 Custom formats

`ClipboardItem` supports custom web formats in some browsers, typically using MIME names prefixed with `web `. This is an advanced feature with uneven support and may not be understood by other desktop applications.

Always provide a standard representation like `text/plain` or `text/html` as a fallback. Do not use a custom format as the sole format if users need to copy into other apps.

## 6. Clipboard Event API: copy, cut, and paste

### 6.1 Reading data in the paste event

`ClipboardEvent.clipboardData` is a `DataTransfer` available inside the handler:

~~~js
document.querySelector('#editor').addEventListener('paste', event => {
  const text = event.clipboardData.getData('text/plain');
  console.log('User is pasting:', text);
});
~~~

The event fires when the user performs a paste action. Do not retain a reference to `clipboardData` for use outside the handler; data and access rights are tied to the event context.

Synthetic events constructed by JavaScript do not grant access to read the real system clipboard.

### 6.2 Customizing copied content

~~~js
document.querySelector('#editor').addEventListener('copy', event => {
  const editor = event.currentTarget;
  const start = editor.selectionStart;
  const end = editor.selectionEnd;
  const selected = editor.value.slice(start, end);

  if (!selected) return;

  event.clipboardData.setData('text/plain', selected);
  event.preventDefault();
});
~~~

When `preventDefault()` is called, the handler cancels the default copy behavior and the data set by the handler is used. If the event is not canceled, the browser proceeds with copying the default selection.

Never silently replace links or text the user is copying with different content. If an application appends a citation or metadata, disclose that clearly.

### 6.3 Customizing paste into a textarea

~~~js
const editor = document.querySelector('#editor');

editor.addEventListener('paste', event => {
  const text = event.clipboardData.getData('text/plain');

  if (text === '') return;

  event.preventDefault();

  const start = editor.selectionStart;
  const end = editor.selectionEnd;

  editor.setRangeText(text, start, end, 'end');
});
~~~

This example inserts only plain text into the textarea. `setRangeText()` keeps data as text, avoiding parsing clipboard content as HTML.

If customization is unnecessary, let the browser handle default paste into `input`/`textarea`. Do not intercept the event merely to read data without a clear purpose.

### 6.4 Cut event

The `cut` event allows customizing the data written to the clipboard. If the handler calls `preventDefault()`, the browser will not automatically delete the selection from the document; the application must update the content itself to preserve cut semantics.

This is a key difference between `copy` and `cut`: `cut` both updates the clipboard and modifies the edited document.

### 6.5 clipboardchange

Some browsers support the `clipboardchange` event on `navigator.clipboard` to notify when the clipboard changes. This event may be subject to activation/permission conditions and is not uniformly supported.

Do not use `clipboardchange` to continuously monitor the user's clipboard or sync data to a server without an explicit request. This is a sensitive area requiring user agency.

## 7. Protecting the application when pasting data

### 7.1 The clipboard is untrusted input

Clipboard data can come from other websites, desktop apps, downloaded documents, or malicious software. Never assume data has been completely sanitized by the browser.

The clipboard may contain:

- HTML with dangerous links or attributes.
- Hidden text or comments containing unwanted data.
- URLs with unsafe schemes.
- Shell commands or script snippets the user might accidentally execute.
- Large images or files.
- Content containing tokens or personal data.

### 7.2 Do not assign clipboard text to innerHTML

Wrong:

~~~js
const text = await navigator.clipboard.readText();
container.innerHTML = text;
~~~

Right if displaying plain text only:

~~~js
const text = await navigator.clipboard.readText();
container.textContent = text;
~~~

`textContent` creates a text node and does not interpret content as HTML. If the application needs rich text, use a reputable sanitizer such as DOMPurify, restrict allowed elements/attributes, and only then construct DOM nodes.

### 7.3 Sanitize pasted HTML with an allowlist

A rich text editor might allow a small set:

- `p`, `br`, `strong`, `em`.
- `ul`, `ol`, `li`.
- `a` with validated `href`.
- Supported headings.
- Necessary tables and structures.

Strip `script`, event handler attributes, `javascript:` URLs, `iframe`, `object`, `embed`, and uncontrolled `style` attributes. Validate URLs after parsing and allow only appropriate schemes such as `https:` or `mailto:` per business rules.

Sanitizers must be kept up to date and configured properly. Hand-rolled regexes are not safe HTML sanitizers.

### 7.4 Clipboard HTML may be sanitized by the browser

Browsers may sanitize HTML when reading from the clipboard, such as stripping scripts or dangerous markup. However, the level of sanitization differs across browsers. Do not rely on browser sanitization to skip input handling in the application.

Some APIs offer an option to request unsanitized representations in supporting browsers. Do not use that option without a clear technical justification; if used, treat the data as dangerous input.

### 7.5 Validating URLs and structured data

When pasting a URL:

~~~js
function isAllowedLink(value) {
  try {
    const url = new URL(value);
    return ['https:', 'mailto:'].includes(url.protocol);
  } catch {
    return false;
  }
}
~~~

Do not merely check whether the string starts with `https`, because URLs can include control characters, `username:password`, or deceptive formatting. Parse with `URL` and verify `protocol` and `hostname` per application requirements.

When pasting CSV/JSON, validate size, structure, and data types before saving or executing business actions.

## 8. Common clipboard risks

### 8.1 Clipboard poisoning

Clipboard poisoning occurs when a website or script alters the content the user thinks they copied. For example, a user selects a wallet address or safe command, but the page replaces it with a different address.

Mitigations:

- Never silently alter copied content.
- Append metadata only with clear notification.
- For payment details, redisplay the final value before confirmation.
- Never treat the clipboard as an authentication channel for addresses or commands.

### 8.2 Pastejacking

Pastejacking is a technique that tricks users into copying visible text while the actual clipboard contains a different command, possibly including newlines or hidden additions. When the user pastes into a terminal, shell, or admin tool, unintended commands can execute.

Applications must avoid altering the clipboard in subtle or deceptive ways. Users should also inspect pasted commands before executing them.

### 8.3 Clipboard data exfiltration

If a page automatically reads the clipboard and sends it to a server, it can leak passwords, tokens, OTP codes, or customer data.

Safe design:

- Read only when the user clicks a button or chooses Paste.
- Clearly display the purpose of reading the data.
- Never write clipboard content to logs or analytics.
- Never send content to a server unless the feature explicitly requires it and the user confirms.
- Clear sensitive data from state/UI when no longer needed.
- Do not retain clipboard content longer than the processing time.

### 8.4 Clipboard is not secure storage

The clipboard is a shared area across multiple applications. Any app with appropriate OS permissions can modify its contents. Do not store long-lived secrets, session tokens, or credentials in the clipboard unnecessarily.

If a secret must be copied for the user, clearly notify them that the content was placed on the clipboard and may persist after leaving the page.

### 8.5 Size and format limits

Do not write unbounded data to the clipboard. Excessively large payloads can freeze the browser or the receiving application. Enforce size limits, validate MIME types, and handle errors when the browser/OS does not support a format.

## 9. Permissions Policy, iframes, and origin boundaries

### 9.1 Iframes need delegation

An iframe may need to read or write the clipboard to provide an editor, spreadsheet, or copy/paste widget. In supporting browsers, the parent page can restrict access via the `Permissions-Policy` header and the `allow` attribute.

Example:

~~~http
Permissions-Policy: clipboard-read=(self "https://editor.example"), clipboard-write=(self "https://editor.example")
~~~

~~~html
<iframe
  src="https://editor.example/embed"
  allow="clipboard-read; clipboard-write"
  title="Editor">
</iframe>
~~~

The header sets document-level limits; the `allow` attribute delegates features to the iframe. If an ancestor disabled the feature, the iframe cannot re-enable it.

### 9.2 Cross-origin does not mean unrestricted clipboard access

SOP still governs DOM access across origins. Clipboard permission is a separate mechanism: a page allowed to use the Clipboard API still cannot automatically read another page's DOM.

A cross-origin iframe can receive clipboard capabilities if the browser, Permissions Policy, and user permission allow it. It still has no permission to read arbitrary data from the parent document.

### 9.3 Do not confuse the Clipboard API with postMessage

`postMessage` exchanges data between browsing contexts. The Clipboard API reads/writes the system clipboard. If parent and child only need to exchange application data, prefer `postMessage` with a specific `targetOrigin` and validate `event.origin` rather than using the clipboard as an intermediary channel.

## 10. Error handling and UX design

### 10.1 Common errors

| Error | Possible meaning | How to handle |
|---|---|---|
| `NotAllowedError` | Browser disallowed read/write at call time | Check user activation, permission, focus, and iframe policy |
| `NotFoundError` | Requested representation is missing | Check `item.types` before calling `getType` |
| `navigator.clipboard` undefined | Not a secure context or API unsupported | Use HTTPS/`localhost` and feature detection |
| `ClipboardItem` undefined | Browser lacks rich clipboard API support | Use `readText`/`writeText` or manual fallback |
| `readText` returns empty string | Clipboard is empty or lacks a text representation | Display "no text available" status |
| `write()` fails with multiple items | Platform supports only one `ClipboardItem` | Combine representations into a single item |
| Permission query rejects | Browser does not support that descriptor | Do not require `query` as a prerequisite; call API inside a user gesture |
| Iframe denied | Permissions Policy not delegated or ancestor blocked | Check header and `allow` attribute |

### 10.2 Clear messages

Messages should state which action failed and what the user can do next:

- "Unable to read clipboard. Please use Ctrl+V or Cmd+V in the input field."
- "The browser denied clipboard access permission."
- "This image format is not yet supported by the browser."
- "Text copied."

Avoid vague messages like "System error" when an accurate cause can be shown.

### 10.3 Do not request permission too early

Do not request clipboard permission as soon as the user opens the page if the feature only needs copying after an action. Call the API when the user clicks the corresponding button. Requesting permission at the right moment helps users understand why the browser displays a prompt.

## 11. Hands-on: building a Clipboard API lab with Node.js

This lab builds a local page with buttons to copy, paste, write multi-format HTML/text, and read the list of MIME types. Use `localhost` to satisfy the secure-context requirement during development. Your real OS clipboard will be modified when clicking Copy; use demo data only.

### 11.1 Create structure

~~~text
clipboard-lab/
  server.mjs
~~~

### 11.2 Create server.mjs

~~~js
import { createServer } from 'node:http';

const html = [
  '<!doctype html>',
  '<html lang="en">',
  '<head>',
  '<meta charset="utf-8">',
  '<meta name="viewport" content="width=device-width, initial-scale=1">',
  '<title>Clipboard API lab</title>',
  '<style>',
  'body { font: 16px sans-serif; max-width: 760px; margin: 2rem auto; padding: 0 1rem; }',
  'textarea { width: 100%; min-height: 100px; }',
  'button { margin: .3rem; padding: .5rem .8rem; }',
  'pre { white-space: pre-wrap; overflow-wrap: anywhere; background: #f2f2f2; padding: 1rem; }',
  '</style>',
  '</head>',
  '<body>',
  '<h1>Clipboard API lab</h1>',
  '<p>This lab uses demo data only. Click each button to test permissions and browser behavior.</p>',
  '<label for="source">Source text</label>',
  '<textarea id="source">Demo code CLIPBOARD-2026-001</textarea>',
  '<div>',
  '<button id="write-text" type="button">Write text to clipboard</button>',
  '<button id="read-text" type="button">Read text from clipboard</button>',
  '<button id="write-rich" type="button">Write HTML + text</button>',
  '<button id="read-types" type="button">Read MIME types</button>',
  '</div>',
  '<label for="destination">Text result</label>',
  '<textarea id="destination" placeholder="Read data will appear here"></textarea>',
  '<p id="status" role="status" aria-live="polite">Ready.</p>',
  '<pre id="details">No operations yet.</pre>',
  '<script>',
  'const source = document.querySelector("#source");',
  'const destination = document.querySelector("#destination");',
  'const status = document.querySelector("#status");',
  'const details = document.querySelector("#details");',
  '',
  'function showError(label, error) {',
  '  status.textContent = label + ": " + error.name;',
  '  details.textContent = error.message;',
  '}',
  '',
  'document.querySelector("#write-text").addEventListener("click", async () => {',
  '  try {',
  '    await navigator.clipboard.writeText(source.value);',
  '    status.textContent = "Text written to clipboard.";',
  '    details.textContent = "writeText() completed.";',
  '  } catch (error) {',
  '    showError("Clipboard write failed", error);',
  '  }',
  '});',
  '',
  'document.querySelector("#read-text").addEventListener("click", async () => {',
  '  try {',
  '    const text = await navigator.clipboard.readText();',
  '    destination.value = text;',
  '    status.textContent = text ? "Text read." : "Clipboard contains no text.";',
  '    details.textContent = "readText() returned " + text.length + " characters.";',
  '  } catch (error) {',
  '    showError("Clipboard read failed", error);',
  '  }',
  '});',
  '',
  'document.querySelector("#write-rich").addEventListener("click", async () => {',
  '  try {',
  '    const plain = source.value;',
  '    const htmlValue = "<strong>" + plain.replace(/[&<>]/g, char => ({',
  '      "&": "&amp;",',
  '      "<": "&lt;",',
  '      ">": "&gt;",',
  '    })[char]) + "</strong>";',
  '    const item = new ClipboardItem({',
  '      "text/plain": new Blob([plain], { type: "text/plain" }),',
  '      "text/html": new Blob([htmlValue], { type: "text/html" })',
  '    });',
  '    await navigator.clipboard.write([item]);',
  '    status.textContent = "Wrote HTML and text representations.";',
  '    details.textContent = "One ClipboardItem with text/plain and text/html.";',
  '  } catch (error) {',
  '    showError("Rich clipboard write failed", error);',
  '  }',
  '});',
  '',
  'document.querySelector("#read-types").addEventListener("click", async () => {',
  '  try {',
  '    const items = await navigator.clipboard.read();',
  '    const result = [];',
  '    for (const item of items) {',
  '      result.push("Item types: " + item.types.join(", "));',
  '      if (item.types.includes("text/plain")) {',
  '        const blob = await item.getType("text/plain");',
  '        result.push("Plain text length: " + (await blob.text()).length);',
  '      }',
  '    }',
  '    details.textContent = result.join("\\n") || "Clipboard has no items.";',
  '    status.textContent = "Read clipboard metadata.";',
  '  } catch (error) {',
  '    showError("Unable to read clipboard items", error);',
  '  }',
  '});',
  '',
  'if (!window.isSecureContext || !navigator.clipboard) {',
  '  status.textContent = "Async Clipboard API is unavailable in this context.";',
  '}',
  '</script>',
  '</body>',
  '</html>'
].join('\n');

createServer((req, res) => {
  if (req.url !== '/') {
    res.writeHead(404);
    return res.end('Not found');
  }

  res.writeHead(200, {
    'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'no-store'
  });

  res.end(html);
}).listen(3000, 'localhost', () => {
  console.log('Clipboard lab: http://localhost:3000');
});
~~~

### 11.3 Run the lab

~~~bash
node server.mjs
~~~

Open `http://localhost:3000`. Verify:

1. Click "Write text to clipboard"; the browser may ask for permission or require a user gesture.
2. Switch to another app and paste to verify the content.
3. Copy different content externally, return to the page, and click "Read text from clipboard".
4. Click "Write HTML + text", paste into a rich-text editor to view formatting.
5. Click "Read MIME types" to observe the representations returned by the browser.
6. Deny permission or omit user activation in a separate test to observe `NotAllowedError`.
7. Test in other browsers to compare prompt and permission behavior.

Do not use real passwords or tokens in the lab. After testing, stop the server and optionally copy harmless text to overwrite the demo clipboard content.

## 12. Self-check questions

**Question 1.** How do the Clipboard Event API and the Async Clipboard API differ?

**Answer:** The Clipboard Event API handles user-initiated copy/cut/paste operations; the Async Clipboard API allows JavaScript to read/write directly via Promises and is subject to stricter permission controls.

**Question 2.** Why does the Async Clipboard API require a secure context?

**Answer:** The clipboard is an OS resource that can contain sensitive data. Browsers expose this API only in a secure context to reduce the risk of unauthorized access or tampering over insecure connections.

**Question 3.** What does `writeText()` return?

**Answer:** A Promise that resolves when the content has been written to the system clipboard; the Promise may reject if the browser disallows it.

**Question 4.** When can `readText()` return an empty string?

**Answer:** When the clipboard is empty or has no text representation that the browser can return.

**Question 5.** Why can't you rely on querying `clipboard-read` via the Permissions API in every browser?

**Answer:** Browsers implement clipboard permissions differently. Chromium supports `clipboard-read`/`clipboard-write` permissions under its own model; Firefox and Safari generally use user activation and a paste prompt rather than those descriptors.

**Question 6.** What is `ClipboardItem` used for?

**Answer:** It holds multiple MIME representations of the same content, such as `text/plain` and `text/html`, allowing the receiving application to pick the appropriate format.

**Question 7.** Why must `text/html` data from the clipboard be sanitized?

**Answer:** The clipboard may contain untrusted markup, event handlers, dangerous URLs, or hidden content. Assigning it directly to `innerHTML` can introduce DOM XSS.

**Question 8.** When a `paste` handler calls `preventDefault()`, what happens?

**Answer:** The browser cancels the default paste behavior. If the application still wants to insert content, the handler must process the data and update the editor itself.

**Question 9.** What does an iframe need to use the clipboard in browsers supporting Permissions Policy?

**Answer:** The parent policy must allow `clipboard-read`/`clipboard-write` and the iframe must be delegated via the `allow` attribute. Secure context, activation, and permission still apply.

**Question 10.** Why shouldn't you read the clipboard as soon as the page loads?

**Answer:** The clipboard may contain passwords, tokens, OTPs, and personal data. Read only when the user explicitly requests it, explain the purpose, and avoid sending data to a server unnecessarily.

## 13. Clipboard API security checklist

Before shipping a clipboard feature, verify:

1. **Purpose:** Does the copy/paste feature have a clear purpose understandable to users?
2. **Secure context:** Does the document run on HTTPS or a browser-trusted `localhost` environment?
3. **User gesture:** Are APIs called directly from user interactions when required by the browser?
4. **Permission:** Are `prompt`, `denied` states, and browser differences handled without assuming permission queries always exist?
5. **Focus:** Ensure the document has focus when performing operations that require focus.
6. **Least access:** Read the clipboard only when the user requests it; never poll or read on page load.
7. **Data handling:** Never log or send clipboard content to a server beyond the disclosed need.
8. **Paste safety:** Treat `text/html`, URLs, CSV, JSON, and file metadata as untrusted input.
9. **DOM safety:** Use `textContent` for text; sanitize HTML with a dedicated library before creating DOM nodes.
10. **Copy integrity:** Never silently alter the content users believe they are copying.
11. **Iframe:** Configure `Permissions-Policy`/`allow` for the exact origin if delegation is needed.
12. **Compatibility:** Feature-detect `ClipboardItem`, image formats, and permission descriptors.
13. **Error handling:** Handle `NotAllowedError`, `NotFoundError`, and missing APIs.
14. **Size limits:** Restrict payload size, MIME types, and representation count.
15. **Secrets:** Warn when copying secrets; do not treat the clipboard as secure storage.
16. **Regression:** Test across Chromium, Firefox, Safari, and target OS environments.

**Key takeaway:** The clipboard bridges websites, browsers, operating systems, and other apps. Use the Async Clipboard API for direct operations, the Clipboard Event API for user-driven copy/cut/paste, and always treat pasted data as untrusted input. Secure context, user activation, permission, and Permissions Policy are control layers that must be verified together.

## References

- [W3C — Clipboard API and events (Working Draft, 24 June 2026)](https://www.w3.org/TR/clipboard-apis/)
- [MDN — Clipboard API](https://developer.mozilla.org/en-US/docs/Web/API/Clipboard_API)
- [MDN — Clipboard.readText()](https://developer.mozilla.org/en-US/docs/Web/API/Clipboard/readText)
- [MDN — Clipboard.writeText()](https://developer.mozilla.org/en-US/docs/Web/API/Clipboard/writeText)
- [MDN — Clipboard.read()](https://developer.mozilla.org/en-US/docs/Web/API/Clipboard/read)
- [MDN — Clipboard.write()](https://developer.mozilla.org/en-US/docs/Web/API/Clipboard/write)
- [MDN — ClipboardItem](https://developer.mozilla.org/en-US/docs/Web/API/ClipboardItem)
- [MDN — Permissions Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Permissions_Policy)
- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html)
