# Frame communication

> **Chapter:** Iframe  
> **Topic:** Frame communication  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyzing security boundaries between the browser, origins, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms. Practicing XSS, CSRF, and clickjacking defenses with CSP, Trusted Types, security headers, and verifying real-world behavior.

## Learning Objectives

After this lesson, you can:

1. Explain why two cross-origin frames cannot arbitrarily read each other's DOM yet can still send messages.
2. Use `window.postMessage()` with an explicit `targetOrigin` and verify both `event.origin` and `event.source`.
3. Validate message structure, version, and contents before processing.
4. Design request/response flows with correlation IDs, timeouts, and stale message rejection.
5. Distinguish `postMessage`, `MessageChannel`, and same-origin communication.
6. Understand the impact of iframe sandbox, opaque origins, and CSP `frame-ancestors`.
7. Test parent-child flows and detect forged messages from other frames.

## 1. Why do frames need to communicate?

A page can embed another application using an `iframe`: for example a payment gateway, map, editor, partner dashboard, or support widget. Parent and child may belong to two different origins.

Under the Same-Origin Policy (SOP), a page cannot arbitrarily read the DOM, JavaScript state, or private data of a cross-origin frame. This restriction prevents an untrusted widget from reading the parent's account contents. However, the product may still need controlled data exchange:

- Parent sends display configuration or language settings to the widget.
- Child reports content height so the parent can adjust layout.
- Parent asks the child to close a dialog or advance to another step.
- Child sends a workflow result or completion status.
- Both sides coordinate authentication or grant a limited capability.

Browsers provide `window.postMessage()` to exchange data across browsing contexts without relaxing SOP for DOM reading. This mechanism opens a messaging channel; it **does not automatically authenticate message contents or the sender**.

## 2. How does postMessage work?

One window sends a message to another window via:

```js
targetWindow.postMessage(message, targetOrigin);
```

- `targetWindow` is the Window/WindowProxy object of the destination window, usually `iframe.contentWindow` or `window.parent`.
- `message` is structured-cloned data; not an HTML string to render.
- `targetOrigin` restricts which origin is allowed to receive the message. The browser delivers it only if the destination's current origin matches this value.

The receiver registers:

```js
window.addEventListener('message', (event) => {
  console.log(event.origin);
  console.log(event.source);
  console.log(event.data);
});
```

| Field | Meaning | Usage |
|---|---|---|
| `event.origin` | Origin of the sending window at the time postMessage was called | Compare strictly with allowed origins |
| `event.source` | WindowProxy of the sending window | Compare with the specific trusted frame/window |
| `event.data` | Structured-cloned payload | Validate schema and values before processing |

An origin includes scheme, hostname, and port. For example, `https://widget.example.test:8443` differs from `https://widget.example.test` and differs from `http://widget.example.test:8443`. Origin comparison must evaluate all three components.

### 2.1. targetOrigin must be specific

Parent sends configuration to the widget:

```js
const widgetOrigin = 'https://widget.example.test';
const frame = document.querySelector('#payment-widget');

frame.contentWindow.postMessage(
  { version: 1, type: 'SET_LANGUAGE', language: 'vi' },
  widgetOrigin
);
```

Avoid sending sensitive data with a wildcard:

```js
frame.contentWindow.postMessage(secretData, '*');
```

The message could reach a different document if the frame navigates unexpectedly. Do not send session tokens, personal information, payment data, or secrets with a wildcard.

In production, read the destination origin from trusted configuration or a controlled allowlist. Do not take it directly from query strings, untrusted messages, or arbitrary user-supplied values.

### 2.2. Check both event.origin and event.source

Checking only the payload is insufficient:

```js
window.addEventListener('message', (event) => {
  if (event.data.type === 'PAYMENT_COMPLETE') {
    markOrderPaid(event.data.orderId);
  }
});
```

Any page can call `postMessage` on a window if it holds a reference to that window. A seemingly valid payload does not prove the sender is trustworthy.

Basic verification pattern:

```js
const EXPECTED_ORIGIN = 'https://widget.example.test';
const widgetFrame = document.querySelector('#payment-widget');

window.addEventListener('message', (event) => {
  if (event.origin !== EXPECTED_ORIGIN) return;
  if (event.source !== widgetFrame.contentWindow) return;

  // Only after verifying the source should you validate and process the payload.
});
```

These two checks answer two different questions:

- `event.origin`: did the message come from a permitted origin?
- `event.source`: did the message come from the exact browsing context the application embedded?

Checking both prevents accepting messages from another iframe at the same origin, which is common when a page embeds multiple widgets or multiple instances from the same provider.

### 2.3. Origin reflects the sender at send time

`event.origin` reflects the sender's origin when it called `postMessage`. The window may navigate afterwards; the `event.source` object typically remains the WindowProxy representing that browsing context. Therefore:

- Check origin on every message.
- Do not treat a one-time check as a blank check to accept all future messages.
- When a frame can navigate, monitor navigation/load events and send data only after verifying integration state.
- Do not send secrets before completing the handshake and verifying the source.

## 3. Validating message schemas

After verifying the sender, validate the payload against a structured protocol. Do not assume `event.data` is always a properly formatted object.

Example:

```json
{
  "version": 1,
  "type": "RESIZE",
  "height": 420
}
```

Validation rules:

1. Data is an object, not null or an array.
2. Has a supported protocol version.
3. `type` is in the list of allowed messages.
4. Required fields have exact types.
5. Numbers have min/max bounds; strings have length limits.
6. Do not process unknown fields or undefined nested structures.
7. Messages may only request actions the sender is authorized to propose.

Example validating a resize message:

```js
function isResizeMessage(data) {
  if (data === null || typeof data !== 'object' || Array.isArray(data)) {
    return false;
  }
  const keys = Object.keys(data).sort();
  if (keys.join(',') !== 'height,type,version') return false;
  if (data.version !== 1 || data.type !== 'RESIZE') return false;
  if (!Number.isInteger(data.height)) return false;
  return data.height >= 100 && data.height <= 2000;
}

window.addEventListener('message', (event) => {
  if (event.origin !== 'https://widget.example.test') return;
  if (event.source !== widgetFrame.contentWindow) return;
  if (!isResizeMessage(event.data)) return;

  widgetFrame.style.height = event.data.height + 'px';
});
```

The code only adjusts height within bounds. Do not treat messages as HTML and do not pass message data into `innerHTML`, `eval()`, or navigation URLs without separate validation.

### 3.1. Designing a message type allowlist

| Type | Direction | Purpose | Data to validate |
|---|---|---|---|
| `READY` | Child → Parent | Notify that child initialized | Version, instance ID if applicable |
| `INIT` | Parent → Child | Send initial configuration | Language, theme, non-sensitive feature flags |
| `RESIZE` | Child → Parent | Report content dimensions | Integer within bounds |
| `REQUEST_CLOSE` | Child → Parent | Request closing the widget | Parent still enforces its own policy |
| `RESULT` | Child → Parent | Report workflow outcome | Request ID, status, server-verified data |
| `ERROR` | Child → Parent | Report UI error | Allowlisted error code; do not accept stack/HTML to render |

Do not design generic messages like `EXECUTE` or `SET_HTML` allowing the child to ask the parent to execute arbitrary actions.

### 3.2. Messages are not proof of authorization

Even when a message arrives from the right iframe and right origin, the parent still needs to verify business permissions:

- `PAYMENT_COMPLETE` from a widget is not enough to mark an order as paid.
- `DELETE_ACCOUNT` must not be executed merely because an iframe sends a request.
- `NAVIGATE` should not let the child navigate the parent to an arbitrary URL.

For payment outcomes, the parent should verify status via a backend or an authenticated callback from the provider. The message is merely a UI signal telling the parent to refresh state.

## 4. Request/response, correlation IDs, and stale messages

Two-way communication often follows a request/response pattern:

1. Parent generates a unique request ID.
2. Parent sends the request to the exact origin.
3. Child processes it and returns a response with the request ID.
4. Parent accepts the response only if the ID is pending and the type matches.
5. If the request expires or is canceled, late responses are ignored.

Request framework example:

```js
const pending = new Map();
let nextId = 1;

function requestWidget(type, payload, timeoutMs = 5000) {
  const requestId = 'req-' + nextId++;

  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => {
      pending.delete(requestId);
      reject(new Error('Widget request timeout'));
    }, timeoutMs);

    pending.set(requestId, {
      resolve,
      reject,
      timer,
      expectedType: type + '_RESULT',
    });

    widgetFrame.contentWindow.postMessage(
      { version: 1, type, requestId, payload },
      'https://widget.example.test'
    );
  });
}

window.addEventListener('message', (event) => {
  if (event.origin !== 'https://widget.example.test') return;
  if (event.source !== widgetFrame.contentWindow) return;

  const data = event.data;
  if (!data || typeof data !== 'object' || Array.isArray(data)) return;
  if (typeof data.requestId !== 'string') return;

  const item = pending.get(data.requestId);
  if (!item || data.type !== item.expectedType) return;

  clearTimeout(item.timer);
  pending.delete(data.requestId);
  item.resolve(data);
});
```

This is an illustrative skeleton; production code must fully validate request and response schemas, limit concurrent pending requests, handle errors, support cancellation, and inspect returned data before updating the UI. A request ID only correlates a response to a pending request; it is not a secret or authentication token.

### 4.1. Replay prevention and state management

For messages that can trigger effects:

- Use request IDs that are unique within the communication session.
- Track handled request states to reject duplicate messages.
- Set timeouts and message count limits.
- Permit state transitions only along a defined state machine.
- Do not treat sender-supplied timestamps as proof of authenticity.
- For sensitive operations, use nonces/challenges and verify on the server; do not rely on UI-layer replay protection.

If the parent reloads or the iframe is replaced, clear pending requests and establish a new handshake. Do not let a response from an old instance update the UI of a new instance.

## 5. Secure handshake between parent and child

```mermaid
sequenceDiagram
    participant P as Parent
    participant C as Iframe child
    P->>C: Load iframe
    C->>P: READY
    P->>P: Verify origin, source, schema
    P->>C: INIT (exact targetOrigin)
    C->>C: Verify origin, source, schema
    C->>P: INIT_ACK
    P->>P: Confirm handshake
    P->>C: Request with requestId
    C->>P: Response with same requestId
```

Principles:

- Do not send sensitive data before verifying origin/source and completing the handshake.
- Use protocol versions to detect incompatibility between both sides.
- Attach an instance ID to distinguish multiple iframes sharing the same origin.
- Set a timeout if the child fails to send READY or fails to ACK.
- If the handshake fails, keep the widget in an unconnected state and do not process business messages.

Do not rely solely on the `iframe.onload` event to conclude the embedded app is ready. Load only indicates the frame finished a loading phase; the app may still be initializing.

## 6. MessageChannel when a private channel is needed

`MessageChannel` creates two linked ports. The parent can transfer one port to the child via `postMessage`:

```js
const channel = new MessageChannel();
const childPort = channel.port1;

childPort.addEventListener('message', (event) => {
  // Message schema and state must still be validated.
  console.log(event.data);
});
childPort.start();

iframe.contentWindow.postMessage(
  { version: 1, type: 'CONNECT' },
  'https://widget.example.test',
  [channel.port2]
);
```

The child receives the port in `event.ports`:

```js
window.addEventListener('message', (event) => {
  if (event.origin !== 'https://parent.example.test') return;
  if (event.source !== window.parent) return;
  if (!event.data || event.data.type !== 'CONNECT') return;
  if (event.ports.length !== 1) return;

  const port = event.ports[0];
  port.onmessage = (messageEvent) => {
    // Validate schema for every message on the port.
    handleWidgetMessage(messageEvent.data);
  };
  port.start();
});
```

MessageChannel is useful when a dedicated channel, continuous message streams, or port lifecycle management are needed. A port acts as a capability: anyone holding the port can communicate over that channel. Therefore, the initial port transfer step still requires verifying sender and target origin. Never transfer a port to an unverified frame.

## 7. Iframe sandbox and opaque origins

The `sandbox` attribute restricts certain capabilities of embedded content:

```html
<iframe
  src="https://untrusted.example.test/widget"
  sandbox="allow-scripts"
  title="Untrusted widget">
</iframe>
```

Without `allow-same-origin`, sandboxed content is typically assigned an **opaque origin**. When it sends a message, the parent may observe `event.origin` as the string `"null"` instead of a normal URL origin.

### 7.1. Do not authenticate by origin null

Many different documents with opaque origins can all report `event.origin` as `"null"`. Therefore, checking `event.origin === 'null'` does not uniquely identify a trusted iframe.

For sandboxed opaque-origin content:

- Keep data sent to the frame non-sensitive.
- Check `event.source` matches the exact browsing context.
- Validate schemas and restrict actions.
- If capabilities must be granted, design an explicit handshake and transfer ports only after verifying a parent-controlled context.
- Do not use `targetOrigin: '*'` as an excuse to send secrets to an opaque-origin frame.

Some opaque-origin contexts cannot be targeted with a specific origin tuple, so initial messages may have to use a wildcard. If you must do so, send only public/non-sensitive data and never grant permissions based solely on the first message.

### 7.2. Be careful with allow-scripts and allow-same-origin

Do not grant sandbox tokens casually. In particular, if an iframe is same-origin with its parent and is granted both `allow-scripts` and `allow-same-origin`, the content may have enough permissions to access the parent and remove the sandbox attribute in certain configurations. For untrusted content, host it on a separate origin and grant only minimal required tokens.

## 8. CSP frame-ancestors and embedding rights

Message communication does not replace policies governing who is allowed to embed an iframe. The embedded page's server should control embedding via CSP:

```http
Content-Security-Policy: frame-ancestors https://app.example.test
```

`frame-ancestors` specifies which ancestor origins are allowed to embed the page. Multiple origins can be listed, or `'none'` used to forbid embedding; `'self'` permits only same-origin. This directive is not supported via meta elements and must be sent in an HTTP response header.

The parent side can restrict which iframe sources it loads using:

```http
Content-Security-Policy: frame-src https://widget.example.test
```

The two directives solve opposite sides:

- The parent's `frame-src` restricts which frames the parent may load.
- The child's `frame-ancestors` restricts which parents may embed the child.

Do not rely on the fact that an iframe loaded successfully as proof to trust its messages. CSP controls embedding; checking origin/source/schema remains essential for the protocol.

## 9. Common design mistakes

| Mistake | Why it is dangerous | Fix |
|---|---|---|
| Using `targetOrigin: '*'` for sensitive data | Messages can reach another document after navigation | Use the exact origin tuple |
| Not checking `event.origin` | Any origin can send forged payloads | Compare scheme/host/port strictly |
| Checking origin only without checking source | Another frame at the same origin can forge messages | Compare `event.source` with the exact WindowProxy |
| Checking source only once | The frame can navigate and send from another origin | Verify origin and source on every message |
| Trusting all fields in `event.data` | Wrong types or oversized payloads can cause errors/logic abuse | Validate schema, types, bounds, and version |
| Passing messages into `innerHTML` | Can create DOM XSS | Use textContent or a controlled sanitizer |
| Using messages to confirm payment | The UI sender is not the business source of truth | Verify status on the backend |
| Missing request ID/timeout | Stale responses can bind to the wrong request or leave promises hanging | Use correlation IDs, timeouts, and state management |
| Accepting origin null as a trusted origin | Many opaque origins share this value | Verify exact context, minimize data and capabilities |
| Granting overly broad sandbox tokens | The frame can receive unnecessary privileges | Grant minimal tokens, isolate untrusted origins |

## 10. Hands-on: postMessage lab between frames

This lab uses built-in Node.js with no external dependencies. It runs:

- Parent at `http://localhost:3000`.
- Trusted child at `http://localhost:4000/child`.
- Another iframe same-origin with the child at `http://localhost:4000/sibling`.
- Another cross-origin iframe at `http://localhost:4001/foreign`.

The parent only accepts messages when **both origin and source match**. The sibling frame has a valid origin but a different source; the foreign frame has a different origin. Both send a forged PONG to verify the filter.

### Step 1 — Create file `frame-communication-lab.cjs`

```js
const http = require('node:http');

const parentOrigin = 'http://localhost:3000';
const childOrigin = 'http://localhost:4000';

const parentHtml = `<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>postMessage parent lab</title></head>
<body>
  <h1>Parent frame</h1>
  <p>Only messages from the exact child frame and exact origin are accepted.</p>
  <pre id="log"></pre>
  <iframe id="trusted-child" title="Trusted child"
    src="http://localhost:4000/child"></iframe>
  <iframe id="same-origin-sibling" title="Same-origin sibling"
    src="http://localhost:4000/sibling"></iframe>
  <iframe id="foreign-frame" title="Foreign origin"
    src="http://localhost:4001/foreign"></iframe>

  <script>
    const CHILD_ORIGIN = 'http://localhost:4000';
    const REQUEST_ID = 'demo-001';
    const trustedFrame = document.querySelector('#trusted-child');
    const logElement = document.querySelector('#log');
    let pingSent = false;
    let pongReceived = false;

    function log(message) {
      logElement.textContent += message + '\n';
    }

    function isRecord(value) {
      if (value === null || typeof value !== 'object' ||
          Array.isArray(value)) return false;
      const prototype = Object.getPrototypeOf(value);
      return prototype === Object.prototype || prototype === null;
    }

    function hasExactKeys(value, expected) {
      const actual = Object.keys(value).sort();
      const wanted = expected.slice().sort();
      return actual.length === wanted.length &&
        actual.every((key, index) => key === wanted[index]);
    }

    window.addEventListener('message', (event) => {
      const originOK = event.origin === CHILD_ORIGIN;
      const sourceOK = event.source === trustedFrame.contentWindow;

      if (!originOK || !sourceOK) {
        log('REJECT origin=' + event.origin +
          ' originOK=' + originOK + ' sourceOK=' + sourceOK);
        return;
      }

      const data = event.data;
      if (!isRecord(data) || data.version !== 1 ||
          typeof data.type !== 'string') {
        log('REJECT invalid message shape');
        return;
      }

      if (data.type === 'READY' &&
          hasExactKeys(data, ['version', 'type'])) {
        if (pingSent) return;
        pingSent = true;
        log('ACCEPT READY from trusted child');
        trustedFrame.contentWindow.postMessage(
          { version: 1, type: 'PING', requestId: REQUEST_ID },
          CHILD_ORIGIN
        );
        return;
      }

      if (data.type === 'PONG' &&
          hasExactKeys(data, ['version', 'type', 'requestId', 'text']) &&
          data.requestId === REQUEST_ID &&
          typeof data.text === 'string' && data.text.length <= 100) {
        if (pongReceived) {
          log('REJECT duplicate PONG');
          return;
        }
        pongReceived = true;
        log('ACCEPT PONG: ' + data.text);
        return;
      }

      log('REJECT unsupported or invalid message');
    });
  </script>
</body>
</html>`;

function childHtml(role) {
  const template = `<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Child frame</title></head>
<body>
  <p>Frame role: __ROLE__</p>
  <script>
    const ROLE = __ROLE__;
    const PARENT_ORIGIN = 'http://localhost:3000';

    function isRecord(value) {
      if (value === null || typeof value !== 'object' ||
          Array.isArray(value)) return false;
      const prototype = Object.getPrototypeOf(value);
      return prototype === Object.prototype || prototype === null;
    }

    if (ROLE === 'child') {
      window.parent.postMessage(
        { version: 1, type: 'READY' },
        PARENT_ORIGIN
      );
    } else {
      window.parent.postMessage(
        {
          version: 1,
          type: 'PONG',
          requestId: 'demo-001',
          text: 'forged message from ' + ROLE
        },
        PARENT_ORIGIN
      );
    }

    window.addEventListener('message', (event) => {
      if (event.origin !== PARENT_ORIGIN) return;
      if (event.source !== window.parent) return;

      const data = event.data;
      if (!isRecord(data) || data.version !== 1 ||
          data.type !== 'PING' ||
          typeof data.requestId !== 'string') return;

      if (ROLE !== 'child') return;
      window.parent.postMessage(
        {
          version: 1,
          type: 'PONG',
          requestId: data.requestId,
          text: 'hello from verified child'
        },
        PARENT_ORIGIN
      );
    });
  </script>
</body>
</html>`;
  return template.replaceAll('__ROLE__', JSON.stringify(role));
}

const parentServer = http.createServer((req, res) => {
  const url = new URL(req.url, parentOrigin);
  if (url.pathname !== '/') {
    res.writeHead(404);
    return res.end('Not found');
  }
  res.writeHead(200, {
    'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'no-store',
    'Content-Security-Policy':
      "default-src 'none'; script-src 'unsafe-inline'; " +
      "frame-src http://localhost:4000 http://localhost:4001; " +
      "object-src 'none'; base-uri 'none'",
  });
  res.end(parentHtml);
});

function createChildServer() {
  return http.createServer((req, res) => {
    const url = new URL(req.url, childOrigin);
    const roles = {
      '/child': 'child',
      '/sibling': 'sibling',
      '/foreign': 'foreign',
    };
    const role = roles[url.pathname];
    if (!role) {
      res.writeHead(404);
      return res.end('Not found');
    }
    res.writeHead(200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
      'Content-Security-Policy':
        "default-src 'none'; script-src 'unsafe-inline'; " +
        "frame-ancestors http://localhost:3000; object-src 'none'; base-uri 'none'",
    });
    res.end(childHtml(role));
  });
}

const childServer = createChildServer();
const foreignServer = createChildServer();

parentServer.listen(3000, 'localhost', () => {
  console.log('Parent: http://localhost:3000');
});
childServer.listen(4000, 'localhost', () => {
  console.log('Child:  http://localhost:4000');
});
foreignServer.listen(4001, 'localhost', () => {
  console.log('Foreign: http://localhost:4001');
});
```

Run:

```sh
node frame-communication-lab.cjs
```

Open `http://localhost:3000` in the browser. The lab only runs on loopback/localhost; stop the server with Ctrl+C.

### Step 2 — Observe valid messages

In the parent log, expected output:

```text
ACCEPT READY from trusted child
ACCEPT PONG: hello from verified child
```

The child sends READY. The parent verifies origin `http://localhost:4000` and source matching `trustedFrame.contentWindow`, then sends PING with the exact target origin. The child verifies parent origin and `event.source === window.parent`, then replies with PONG.

### Step 3 — Observe a same-origin forged message

The `/sibling` iframe shares the same `http://localhost:4000` origin as the trusted child but is a different browsing context. It sends a forged PONG.

The parent log should show `originOK=true` yet `sourceOK=false` and reject the message. This proves checking origin alone is not enough when a page embeds multiple same-origin iframes.

### Step 4 — Observe a cross-origin message

The `/foreign` iframe is loaded via `http://localhost:4001`. Hostname and scheme match the trusted child, but the port differs, making it cross-origin. The two addresses remain same-site; postMessage checks origin rather than site.

The parent must reject this message with `originOK=false`. Observe both `event.origin` and `event.source` in the log.

### Step 5 — Experiment with protocol variations

In the child's DevTools or by temporarily editing the local lab:

- Send a message missing `version`.
- Send `height` as a string instead of an integer.
- Send a type not on the allowlist.
- Send PONG with a different request ID.
- Send PONG with overly long text.

The parent must reject payloads failing schema validation or not matching a pending request.

## 11. Testing and troubleshooting in real applications

When integrating partner iframes or internal widgets, verify:

1. **Origin:** exact scheme, hostname, and port on both sides.
2. **Source:** exact iframe instance or parent WindowProxy.
3. **Target:** every message send uses an appropriate target origin; never use wildcards for sensitive data.
4. **Schema:** version, type, fields, data types, length limits, and value bounds.
5. **State:** handshake, request IDs, timeouts, duplicate messages, and navigation.
6. **Authorization:** messages only request actions; the backend still verifies permissions and business state.
7. **Rendering:** message data does not enter unsafe HTML/script/URL sinks.
8. **Sandbox:** grant only needed sandbox tokens; understand opaque origins and null values.
9. **Embedding:** CSP frame-src and frame-ancestors are configured on the proper sides.
10. **Compatibility:** test browsers/webviews in the product's support matrix.

| Symptom | Possible cause | Resolution |
|---|---|---|
| Messages not received | targetOrigin does not match destination's current origin | Check scheme/host/port and the frame's actual URL |
| Message arrives but is rejected | event.origin or event.source does not match | Log both values as metadata and verify the frame instance |
| event.origin is null | Frame has an opaque origin from sandbox or special URL | Do not trust origin null; design channel with limited data/capabilities |
| Widget loads without sending READY | Child app not initialized yet, listener registered late, or script error | Inspect Console, lifecycle, and handshake timeout |
| Multiple widgets receive the same message | Checked origin only, not source/instance | Verify WindowProxy of the exact iframe |
| Stale response updates new UI | Missing request ID or pending requests not cleared on navigation | Use correlation IDs, timeouts, and reset state on frame change |
| CSP blocks iframe | frame-src or frame-ancestors disallows the origin | Inspect parent and child headers |
| Valid message triggers unauthorized action | Message treated as authorization | Enforce permissions and state checks on the backend |

## 12. Self-check questions

**1.** Why doesn't SOP completely block communication between two cross-origin frames?  
**Answer:** SOP restricts reading resources/DOM; `postMessage` provides a controlled data exchange channel without granting cross-origin DOM read access.

**2.** What is the role of `targetOrigin`?  
**Answer:** Restricts which origin may receive the message; the browser will not deliver it if the destination's current origin does not match.

**3.** Why must both `event.origin` and `event.source` be checked?  
**Answer:** Origin verifies where it came from; source verifies the exact browsing context/iframe instance. Another same-origin iframe can forge messages if only origin is checked.

**4.** Does `event.origin` always reflect the sender's current URL when the receiver processes the message?  
**Answer:** No. It reflects the sender's origin at the moment `postMessage` was called; the sender could navigate afterwards.

**5.** Why should secret tokens never be sent with `targetOrigin: '*'`?  
**Answer:** The frame could navigate to a different document and the message could reach an unintended origin.

**6.** Does a trusted origin sending a message mean the payload is completely trustworthy?  
**Answer:** No. Schema, data bounds, state, and business permissions must still be validated.

**7.** Why does `event.origin === 'null'` not authenticate a unique sandboxed frame?  
**Answer:** Many different opaque origins can all be represented by the string null.

**8.** How does MessageChannel differ from regular postMessage?  
**Answer:** MessageChannel creates two linked ports for exchanging multiple messages over a private channel; a port is a capability so it must be transferred after verified bootstrapping.

**9.** How do `frame-src` and `frame-ancestors` differ?  
**Answer:** The parent's frame-src restricts frames the parent can load; the child's frame-ancestors restricts which origins can embed the child.

**10.** Is a PAYMENT_COMPLETE message sufficient for the backend to mark an order paid?  
**Answer:** No. The parent/backend must verify payment status through an authenticated server-side source; the message is only a UI signal.

## Summary

Inter-frame communication requires a small, controlled protocol. Use `postMessage` with an exact target origin; on the receiving side, check **both event.origin and event.source**, then validate schema, version, request ID, and state before processing. MessageChannel fits when a long-lived private channel is needed; sandbox and opaque origins require dedicated design, especially never treating null as an identity. Combine CSP frame-src/frame-ancestors, data minimization, and backend business verification so messages do not become an unintended privilege path.
