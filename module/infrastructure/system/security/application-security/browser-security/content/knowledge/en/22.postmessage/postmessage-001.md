# What Is postMessage?

## 1. Communication Between Browsing Contexts

`window.postMessage()` is a browser API that allows two **browsing contexts** to exchange data intentionally. A browsing context can be a tab window, a popup, or an iframe. This API is especially useful when two pages belong to different origins and the Same-Origin Policy (SOP) prevents them from directly reading each other's DOM.

For example: `https://shop.example` embeds a payment iframe at `https://pay.example`. The shop page cannot freely read the DOM inside the payment iframe because the two pages have different origins. However, both sides can design a message protocol: the shop page sends the order ID, and the iframe acknowledges receipt and sends back the completion status.

`postMessage` does not disable SOP and does not make two origins the same origin. It creates an explicit data exchange channel in which the application must verify the sender, validate the content, and restrict permitted actions.

In the `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` module, this API is directly related to origin boundaries, SOP, CORS, and XSS protection. This lesson focuses on how to send/receive messages safely between windows and iframes, how to understand `origin`, `source`, `targetOrigin`, structured clone, and common trust mistakes.

### Learning Outcomes

After this lesson, learners can:

1. Explain what problem `window.postMessage()` solves and its limitations.
2. Distinguish between origin, site, `event.origin`, `event.source`, and `targetOrigin`.
3. Send messages to the exact origin using a specific target origin.
4. Verify the sender and validate the schema of `event.data`.
5. Understand structured clone, transferable objects, and `MessageChannel`.
6. Identify the risks of the wildcard `*`, opaque origins, and messages from popups/iframes.
7. Build and test a small message protocol in a local environment.

## 2. Why Is postMessage Needed?

SOP restricts a document from directly accessing data of a document from a different origin. For example, a parent page at `http://localhost:8000` cannot read `iframe.contentDocument` of an iframe at `http://localhost:8001`. Different ports already create two different origins, even though the hostname is the same.

If the two sides need to coordinate, `postMessage` allows sending a copy of data through the browser:

```mermaid
sequenceDiagram
    participant P as Parent: localhost:8000
    participant B as Browser
    participant F as Iframe: localhost:8001
    P->>B: postMessage(data, targetOrigin)
    B->>F: Check targetOrigin and deliver message
    F->>F: Check event.origin, event.source, schema
    F-->>B: postMessage(reply, parentOrigin)
    B-->>P: Deliver reply message
    P->>P: Check sender and reply data
```

Some usage scenarios:

- A parent page sends display configuration to a widget iframe.
- A payment iframe sends transaction status back to an e-commerce page.
- A login popup sends authentication completion results back to the window that opened the popup.
- Two applications participating in an embedded workflow need to exchange state.
- A page sends data to a worker or another appropriate message channel.

If two documents share the same origin and access rights, the application can use direct APIs. `postMessage` is useful when an explicit message protocol is needed or when two browsing contexts are isolated by SOP.

`postMessage` is not CORS. CORS controls whether JavaScript can read the response of certain cross-origin requests such as `fetch` or XMLHttpRequest via server response headers. `postMessage` is a separate browser communication API: the sender chooses `targetOrigin`, and the receiver checks `event.origin` and `event.source`. Adding `Access-Control-Allow-Origin` does not make a `message` listener safer, nor does it grant permission to read the iframe's DOM.

## 3. Origin, Site, and Three Key Values

### 3.1. What Is an Origin?

An origin is defined by the tuple:

- Scheme (protocol), for example `https`.
- Host (hostname), for example `app.example.com`.
- Port, for example `443` or `8443`.

Examples:

| URL | Origin | Relationship |
| --- | --- | --- |
| `https://app.example.com/home` | `https://app.example.com` | Origin A |
| `https://app.example.com:443/profile` | `https://app.example.com` | Same as origin A; default HTTPS port is normalized |
| `http://app.example.com` | `http://app.example.com` | Different from A due to scheme |
| `https://api.example.com` | `https://api.example.com` | Different from A due to host |
| `https://app.example.com:8443` | `https://app.example.com:8443` | Different from A due to port |

An origin does not include the path, query, or fragment. When comparing origins, do not compare full URLs using arbitrary strings.

**Site** is a different concept, commonly used in `SameSite` cookies and some browser policies. Two subdomains can be considered same-site yet still have different origins. `postMessage` requires exact origin checks by scheme, host, and port.

### 3.2. `targetOrigin`: Where the Recipient Is Allowed to Receive the Message

The `targetOrigin` parameter in the send call specifies the origin to which the browser is allowed to deliver the message:

```js
otherWindow.postMessage(
  { type: "READY" },
  "https://widget.example"
);
```

The browser delivers the message only if the target document's origin matches the target origin at the time the message is dispatched. The value should be a specific origin, including scheme, host, and port when present.

Do not include a path in `targetOrigin`:

```js
// Correct: origin only, no path.
popup.postMessage({ type: "DONE" }, "https://login.example");

// Wrong: this is a URL with a path, not an origin.
popup.postMessage({ type: "DONE" }, "https://login.example/callback");
```

If the target window navigated to a different origin before the message is dispatched, a specific target origin prevents the browser from delivering the message to that new document.

### 3.3. `event.origin`: Origin of the Sender

On the receiving side, `MessageEvent.origin` indicates the origin of the document that called `postMessage` at the time of sending. Compare it strictly:

```js
const TRUSTED_ORIGIN = "https://widget.example";

window.addEventListener("message", event => {
  if (event.origin !== TRUSTED_ORIGIN) {
    return;
  }

  // Only continue inspecting the message after verifying the origin.
  handleMessage(event.data);
});
```

`event.origin` is not a full URL and does not contain a path. Do not use loose checks like:

```js
// Insecure: can match a spoofed host with the same suffix.
if (event.origin.endsWith("example.com")) {
  // ...
}
```

An origin like `https://example.com.attacker.test` can mislead suffix or `includes()` checks. Use an exact origin allowlist.

### 3.4. `event.source`: Browsing Context That Sent the Message

`event.source` references the browsing context that sent the message. It can be compared against the parent window, iframe, or popup whose reference the application holds:

```js
function isExpectedSource(event, iframe) {
  if (event.source !== iframe.contentWindow) {
    return false;
  }
  return true;
}
```

Origin and source complement each other:

- `event.origin` verifies the origin of the sending document at the time of sending.
- `event.source` verifies the browsing context the application expects.

Do not check only one of them when the protocol can identify both.

`event.source` is typically a `WindowProxy`, representing a browsing context. That window can navigate to another document during its lifetime; therefore, a source reference does not replace checking `event.origin` on every message.

## 4. Sending Messages with postMessage

### 4.1. Basic Syntax

Common form:

```js
targetWindow.postMessage(message, targetOrigin);
```

Transferable objects can be passed in the third parameter:

```js
targetWindow.postMessage(message, targetOrigin, transferList);
```

Modern browsers also support the options form:

```js
targetWindow.postMessage(message, {
  targetOrigin: "https://widget.example",
  transfer: []
});
```

`targetWindow` is typically `window`, `window.parent`, `window.opener`, or `iframe.contentWindow`. The message is queued for the browser to deliver to the target browsing context; this is asynchronous communication.

Example sending a message to an iframe:

```js
const frame = document.querySelector("#payment-frame");
const paymentOrigin = "https://pay.example";

frame.contentWindow.postMessage(
  {
    type: "PAYMENT_INIT",
    version: 1,
    orderId: "ORDER-2026-001"
  },
  paymentOrigin
);
```

### 4.2. Waiting for the Iframe to Be Ready

Do not assume the iframe has already registered a listener as soon as the element is created. A simple approach is to send a message when the iframe loads, then let both sides perform an explicit handshake:

```js
const frame = document.querySelector("#widget-frame");
const widgetOrigin = "https://widget.example";

frame.addEventListener("load", () => {
  frame.contentWindow.postMessage(
    { type: "HOST_HELLO", version: 1 },
    widgetOrigin
  );
});
```

In real applications, an iframe can reload or navigate. The protocol should handle re-initialization, timeouts, and duplicate messages. Do not send secrets just because the `load` event fired; the receiving side still must verify the sender and content.

### 4.3. Avoiding Wildcard `*`

Do not use `*` when the message contains private data, tokens, account information, or privileged commands:

```js
// Do not send sensitive data using a wildcard.
popup.postMessage(
  { type: "AUTH_RESULT", accessToken: token },
  "*"
);
```

If the target window navigates or is controlled unexpectedly, a wildcard can cause the data to be delivered to a document with a different origin. Use a specific origin:

```js
popup.postMessage(
  { type: "AUTH_COMPLETE" },
  "https://app.example"
);
```

Wildcard should only be considered when the data is truly public, carries no secrets or authority to perform actions, and the application accepts any target origin. A case that commonly requires wildcard is certain documents with an opaque origin; in that case, revisit the design and do not send sensitive data.

## 5. Receiving and Verifying Messages Safely

A secure listener needs to perform multiple steps before using `event.data`:

1. Check `event.origin` against an exact allowlist.
2. Check `event.source` if the valid browsing context is known.
3. Validate structure, version, and data types.
4. Allow only defined message types.
5. Limit size and rate if messages can cause resource exhaustion.
6. Do not interpret data as HTML or JavaScript.
7. Check authorization on the server for sensitive actions.

Example:

```js
const PARENT_ORIGIN = "https://shop.example";

function isRecord(value) {
  return value !== null &&
    typeof value === "object" &&
    !Array.isArray(value);
}

function parsePaymentMessage(data) {
  if (!isRecord(data)) return null;
  if (data.version !== 1) return null;
  if (data.type !== "PAYMENT_STATUS") return null;
  if (typeof data.orderId !== "string") return null;
  if (data.orderId.length < 1 || data.orderId.length > 64) return null;
  if (!["pending", "paid", "failed"].includes(data.status)) return null;

  return {
    type: data.type,
    orderId: data.orderId,
    status: data.status
  };
}

window.addEventListener("message", event => {
  if (event.origin !== PARENT_ORIGIN) return;
  if (event.source !== window.parent) return;

  const message = parsePaymentMessage(event.data);
  if (!message) return;

  document.querySelector("#status").textContent =
    "Order " + message.orderId + ": " + message.status;
});
```

The example above illustrates message type allowlisting and schema validation. In a real application, you must verify that `orderId` belongs to the current transaction session/context. Do not update payment status solely based on a browser message; the server must verify the transaction with an authoritative source.

### 5.1. Checking Both Sender and Payload

Checking only `event.origin` is not enough. Many applications have multiple pages or multiple scripts sharing the same origin; an XSS or a compromised endpoint within a trusted origin can still send forged messages.

Conversely, checking only `event.source` is also insufficient. The same iframe browsing context can navigate to another origin. Checking source and origin together binds the message to the expected browsing context and document origin.

### 5.2. Messages Are Data, Not Arbitrary Commands

Do not write handlers like:

```js
window.addEventListener("message", event => {
  window[event.data.method](...event.data.args);
});
```

This turns received data into function names and arguments that control behavior. Replace it with explicit dispatch by message type:

```js
const handlers = {
  CLOSE_WIDGET(message) {
    closeWidget();
  },
  RESIZE_WIDGET(message) {
    if (!Number.isInteger(message.height)) return;
    if (message.height < 100 || message.height > 1200) return;
    resizeWidget(message.height);
  }
};

function dispatchMessage(message) {
  if (!isRecord(message) || typeof message.type !== "string") return;
  const handler = handlers[message.type];
  if (!handler) return;
  handler(message);
}
```

Do not use `eval`, `Function`, `innerHTML`, or dynamic property access to interpret messages. When displaying content, use `textContent` or an appropriate DOM API.

## 6. Structured Clone and Transferable Objects

### 6.1. What Is Structured Clone?

`postMessage` does not pass objects by directly sharing the same JavaScript reference. The browser uses the **structured clone algorithm** to create a copy of the data on the receiving side.

Commonly supported data types include:

- Primitive values such as string, number, boolean, `null`, `undefined`, bigint.
- Plain objects and arrays.
- `Date`, `RegExp`, `Map`, `Set`.
- `ArrayBuffer`, typed arrays, and certain browser data objects like `Blob`, depending on type.
- Nested structures with circular references.

Functions, DOM nodes, and certain objects that do not support structured clone throw a `DataCloneError`. Custom prototypes, getters/setters, or class behaviors are not transferred as a shared JavaScript object. Therefore, design messages using a simple, explicit data schema.

Example:

```js
const message = {
  type: "PROFILE_SUMMARY",
  version: 1,
  profile: {
    displayName: "Lan",
    roles: ["viewer"]
  }
};

iframe.contentWindow.postMessage(
  message,
  "https://widget.example"
);
```

The receiver gets cloned data. The fact that data is cloned does not mean it is trustworthy; schema and permissions must still be validated.

### 6.2. Transferable Objects

Some objects can have their **ownership transferred** instead of being cloned, via a transfer list. For example, an `ArrayBuffer` after transfer becomes detached on the sending side; the receiving side owns the transferred buffer.

```js
const buffer = new ArrayBuffer(1024);
const view = new Uint8Array(buffer);
view[0] = 42;

workerOrWindow.postMessage(
  { type: "BINARY_DATA", buffer },
  targetOrigin,
  [buffer]
);

// After transfer, the sender's buffer is detached.
```

Transferring can reduce the cost of copying large data. However, the application must clearly understand ownership: the sender cannot continue using the buffer as before after a successful transfer.

Common transferables include `ArrayBuffer`, `MessagePort`, and `ImageBitmap`. Transfer only objects whose ownership the protocol genuinely needs to transfer.

### 6.3. `MessageChannel` for a Private Channel

`MessageChannel` creates two `MessagePort` endpoints that can be transferred to two sides. This pattern is useful when a private two-way channel is needed after a one-time verification via `window.postMessage`.

```js
const channel = new MessageChannel();

channel.port1.onmessage = event => {
  console.log("Reply:", event.data);
};

iframe.contentWindow.postMessage(
  { type: "CONNECT_PORT", version: 1 },
  "https://widget.example",
  [channel.port2]
);

channel.port1.start();
```

The iframe receives the port via `event.ports`:

```js
window.addEventListener("message", event => {
  if (event.origin !== "https://shop.example") return;
  if (event.source !== window.parent) return;
  if (!event.data || event.data.type !== "CONNECT_PORT") return;
  if (event.ports.length !== 1) return;

  const port = event.ports[0];
  port.onmessage = messageEvent => {
    handlePortMessage(messageEvent.data);
  };
  port.start();
});
```

After the port is transferred, both sides communicate over `MessagePort`. A port acts as a capability: whoever holds the port can send messages over that channel. Do not transfer a port to an untrusted party, and still validate every message passing through the port. Messages on a port should not be verified with `event.origin` like window messages; rely on the authenticated handshake, port ownership, and protocol schema.

## 7. Opaque Origins, Sandboxing, and the Null Value

Some documents have an **opaque origin**, meaning their origin is not represented as a regular scheme/host/port tuple. Examples can include `data:` documents and sandboxed iframes without `allow-same-origin`.

For such documents:

- `event.origin` can be the string `"null"`.
- A regular specific origin cannot be used to target an opaque origin.
- Some cases of sending to an opaque origin require using `targetOrigin: "*"`.

Do not treat `"null"` as a trusted origin. Many unrelated opaque documents can all serialize to the string `"null"`. If an application accepts a message merely because `event.origin === "null"`, the authentication boundary is effectively bypassed.

Recommendations:

- Avoid sending secrets to opaque-origin documents.
- If untrusted content must be embedded, design a dedicated capability protocol with minimal data and restricted permissions.
- Consider using a separate, controlled HTTPS origin for widgets that need to exchange data.
- For sandboxed iframes, add `allow-same-origin` only when the security implications are understood; do not relax the sandbox just to work around origin issues.
- Check `event.source` and the message schema, but remember they do not turn an opaque origin into a verified identity.

## 8. Popups, Iframes, and Navigation

### 8.1. Communicating with Popups

When opening a popup with `window.open`, the parent window can keep a reference to the popup and use `postMessage` to exchange data:

```js
const loginOrigin = "https://login.example";
const popup = window.open(
  loginOrigin + "/authorize",
  "login",
  "width=500,height=650"
);

window.addEventListener("message", event => {
  if (event.origin !== loginOrigin) return;
  if (event.source !== popup) return;
  if (!event.data || event.data.type !== "LOGIN_COMPLETE") return;

  finishLoginFlow();
});
```

If the application uses `Cross-Origin-Opener-Policy` (COOP) or `noopener`, the opener relationship may be severed. In that case, `window.opener` can be `null` and the communication model must be redesigned. Do not weaken COOP just to make a popup work without evaluating the isolation consequences.

For OAuth/OIDC flows, do not build a custom authentication protocol based solely on a `LOGIN_COMPLETE` message. Use standard flows, verify `state`, PKCE, and validate the result on the server using an appropriate library/provider.

### 8.2. Navigation After Sending a Message

`event.origin` reflects the sender's origin at the time `postMessage` was called. `event.source` is a browsing context reference, which can persist when the document in that window navigates. Therefore, every message must check the origin, not just remember the source reference from the first time.

On the sending side, a specific `targetOrigin` helps prevent sending messages to a document that navigated to a different origin. On the receiving side, checking both `origin` and `source` helps prevent accepting messages from an unexpected document.

## 9. Common Security Mistakes

### 9.1. Using Wildcard for Sensitive Data

```js
// Wrong: sends session information to any target origin.
window.opener.postMessage(
  { type: "SESSION", token: sessionToken },
  "*"
);
```

Use an exact origin and send only the minimum required data. Generally, do not send access tokens or session secrets via messages if a safer callback design is possible.

### 9.2. Not Verifying `event.origin`

```js
// Wrong: messages sent by any window are processed.
window.addEventListener("message", event => {
  updateAccount(event.data);
});
```

Any page can open or embed your page and send a message. Check an origin allowlist before reading the payload.

### 9.3. Verifying Origin Only by Suffix

```js
// Wrong: inaccurate domain check.
if (event.origin.includes("trusted.example")) {
  process(event.data);
}
```

Use full origin comparison against a fixed value or a parsed/normalized allowlist. Do not invent suffix rules to represent subdomains without controlling DNS and host boundaries.

### 9.4. Trusting the Payload Just Because the Origin Is Valid

A valid origin only identifies that the sending document belonged to that origin at the time of sending. If that origin has XSS, a compromised script, or another page on the same origin allowed to send messages, the payload can still be malicious.

Validate the schema, restrict message types, check the current context, and enforce authorization on the server. Do not treat postMessage as a user authorization mechanism.

### 9.5. Inserting Messages into the DOM as HTML

```js
// Wrong: the message may contain markup or event handlers.
result.innerHTML = event.data.message;
```

Use:

```js
result.textContent = event.data.message;
```

If the product requires rich HTML, use a dedicated sanitizer with an explicit allowlist and policy. Do not use regex to filter HTML.

### 9.6. Over-Privileged Message Handlers

Do not allow messages to directly invoke arbitrary functions, change `location` to an unvalidated URL, update account permissions, or execute payments without server-side verification. Design a small set of messages, each with a clear schema, preconditions, and effects.

### 9.7. No Resource Limits

A sender can continuously send many messages or large payloads. If the handler performs heavy parsing, renders many DOM nodes, or makes API calls per message, it can cause overload. Limit size, rate, item count, and handle asynchronous work in a controlled manner.

## 10. Hands-On Lab: Parent and Iframe on Two Origins

This lab uses two local origins on different ports: `http://localhost:8000` and `http://localhost:8001`. Create two static pages and serve them on two different ports using the static server you use. Two different ports create two different origins, sufficient to observe origin checking.

### 10.1. Parent Page on Port 8000

Create `parent.html`:

```html
<!doctype html>
<meta charset="utf-8">
<title>postMessage parent lab</title>
<h1>Parent origin :8000</h1>
<iframe
  id="child"
  src="http://localhost:8001/child.html"
  title="Child lab">
</iframe>
<p id="status">Waiting for iframe...</p>
<script>
  const CHILD_ORIGIN = "http://localhost:8001";
  const frame = document.querySelector("#child");
  const status = document.querySelector("#status");

  function isRecord(value) {
    return value !== null &&
      typeof value === "object" &&
      !Array.isArray(value);
  }

  frame.addEventListener("load", () => {
    frame.contentWindow.postMessage(
      { type: "HOST_HELLO", version: 1 },
      CHILD_ORIGIN
    );
  });

  window.addEventListener("message", event => {
    if (event.origin !== CHILD_ORIGIN) return;
    if (event.source !== frame.contentWindow) return;
    if (!isRecord(event.data)) return;
    if (event.data.version !== 1) return;
    if (event.data.type !== "CHILD_READY") return;
    if (typeof event.data.label !== "string") return;
    if (event.data.label.length > 40) return;

    status.textContent = "Received: " + event.data.label;
    frame.contentWindow.postMessage(
      { type: "PARENT_ACK", version: 1 },
      CHILD_ORIGIN
    );
  });
</script>
```

### 10.2. Child Page on Port 8001

Create `child.html`:

```html
<!doctype html>
<meta charset="utf-8">
<title>postMessage child lab</title>
<h2>Iframe origin :8001</h2>
<p id="child-status">Initializing...</p>
<script>
  const PARENT_ORIGIN = "http://localhost:8000";
  const status = document.querySelector("#child-status");

  window.addEventListener("message", event => {
    if (event.origin !== PARENT_ORIGIN) return;
    if (event.source !== window.parent) return;
    if (!event.data || typeof event.data !== "object") return;
    if (event.data.version !== 1) return;

    if (event.data.type === "HOST_HELLO") {
      window.parent.postMessage(
        {
          type: "CHILD_READY",
          version: 1,
          label: "Widget is ready"
        },
        PARENT_ORIGIN
      );
      return;
    }

    if (event.data.type !== "PARENT_ACK") return;
    status.textContent = "Parent acknowledged connection";
  });
</script>
```

### 10.3. Run and Observe

1. Serve `parent.html` at `http://localhost:8000/parent.html`.
2. Serve `child.html` at `http://localhost:8001/child.html`.
3. Open the parent page in a browser.
4. Observe the parent receiving `CHILD_READY` and sending `PARENT_ACK`.
5. Observe the iframe receiving the ACK and updating its status.
6. Open DevTools -> Console and add temporary logs to inspect `event.origin`, `event.source`, and `event.data`.
7. Try changing `CHILD_ORIGIN` to a wrong origin; the parent should ignore the message.
8. Try sending an object with an invalid schema; the parent must not update the UI.

If the two pages are served from the same origin, the lab no longer verifies cross-origin boundaries. Confirm the scheme, host, and port in the address bar.

## 11. Test Matrix

| ID | Scenario | Expected Result |
| --- | --- | --- |
| PM-01 | Message from valid origin and valid iframe | Processed if schema is valid |
| PM-02 | Message from an origin not in the allowlist | Ignored |
| PM-03 | Message from another window with the same origin | Rejected if source does not match |
| PM-04 | `event.data` is not an object matching the schema | Safely rejected |
| PM-05 | Message has an unsupported type | No action taken |
| PM-06 | String field exceeds limit | Rejected |
| PM-07 | Specific `targetOrigin` but iframe navigates to another origin | Browser does not deliver the message to the different-origin document |
| PM-08 | `targetOrigin` is `*` | Accepted only in evaluated public-data/opaque-origin designs |
| PM-09 | Sender has an opaque origin (`event.origin === "null"`) | Not trusted based solely on the null string |
| PM-10 | Message contains HTML markup | Rendered as text or sanitized according to policy |
| PM-11 | Repeated/high-frequency messages | Rate-limited and does not freeze the UI |
| PM-12 | Transfer ArrayBuffer | Receiver gets buffer; sender does not continue using the detached buffer |
| PM-13 | Invalid MessageChannel port | Channel not opened; port closed if unused |
| PM-14 | Valid sender origin but forged payload | Schema/context/authorization checks still reject it |

## 12. postMessage Protocol Design Checklist

- [ ] Use a specific `targetOrigin` with exact scheme/host/port.
- [ ] Do not use wildcard `*` for sensitive data or privileged messages.
- [ ] Validate `event.origin` using an exact allowlist.
- [ ] Validate `event.source` against the expected iframe, popup, or parent.
- [ ] Do not trust the origin string `"null"` as an identity.
- [ ] Define clear message types, versions, and schemas.
- [ ] Validate all fields, lengths, value ranges, and payload sizes.
- [ ] Do not use messages as authorization; the server still verifies permissions.
- [ ] Do not use `eval`, dynamic function dispatch, or `innerHTML` with payloads.
- [ ] Use structured clone for structured data; understand ownership when transferring.
- [ ] Transfer `MessagePort` only to verified parties and validate messages on the port.
- [ ] Handle iframe reloads, closed popups, timeouts, and duplicate messages.
- [ ] Enforce rate/size limits for messages that could cause load.
- [ ] Test in target browsers and inspect message events in DevTools.

### Key Takeaway

`postMessage` is an intentional communication channel between browsing contexts, enabling applications to exchange data when SOP prevents direct DOM access. Security depends on sending to a specific `targetOrigin`, verifying `event.origin` and `event.source`, validating the schema of `event.data`, and then executing only defined actions. Structured clone helps transfer data between contexts; it does not prove the data is trustworthy. Wildcards, opaque origins, compromised same-origin scripts, and over-privileged message handlers must all be addressed in the protocol design.
