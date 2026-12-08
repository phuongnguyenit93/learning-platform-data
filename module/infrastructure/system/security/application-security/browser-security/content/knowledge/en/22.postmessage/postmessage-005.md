# Validating postMessage Messages Safely Between Browsing Contexts

## Learning Objectives

After this lesson, learners can:

1. Explain how `window.postMessage()` exchanges data between cross-origin windows, tabs, and iframes.
2. Verify both `event.origin` and `event.source` before processing a message.
3. Validate message structure, type, data types, size, and state according to an explicit protocol.
4. Send messages with an exact `targetOrigin` and understand the risks of wildcard `*`.
5. Handle opaque origins, navigation, and handshakes using `MessageChannel`.
6. Avoid DOM XSS, confused deputy issues, and data leaks when handling messages.
7. Test message flows using Chrome DevTools and build a negative test matrix.

> **Context:** The Browser Security module analyzes boundaries between the browser, origins, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms. `postMessage` is an API that allows browsing contexts to exchange data intentionally across origin boundaries. This mechanism is useful for iframes, popups, and multi-application integrations, but every received message must be verified as untrusted data.

## 1. What Is postMessage Used For?

The Same-Origin Policy (SOP) prevents JavaScript from one origin from arbitrarily reading the DOM or data of another origin. However, applications sometimes need two cross-origin pages to coordinate:

- A commerce page embedding a partner's payment widget.
- A login popup window needing to report the result back to the page that opened it.
- A host application embedding a dashboard on a separate origin.
- Micro-frontends running on isolated origins needing to exchange limited state.

`window.postMessage()` provides an intentional messaging channel across that boundary:

```js
// Sender
targetWindow.postMessage(
  { type: "checkout:ready", version: 1 },
  "https://shop.example.test"
);
```

The receiving page registers a message event listener:

```js
window.addEventListener("message", (event) => {
  console.log(event.origin);
  console.log(event.source);
  console.log(event.data);
});
```

The browser creates a `MessageEvent` with key properties:

| Property | Meaning | Safe Usage |
| --- | --- | --- |
| event.data | Message data after structured clone | Treat as untrusted input; validate schema and values |
| event.origin | Serialized origin of the sender at the time `postMessage` was called | Compare strictly against an allowlist |
| event.source | `WindowProxy` of the browsing context that sent the message | Compare against the expected window/iframe |
| event.ports | `MessagePort` objects transferred along | Accept and use only when the protocol has an explicit handshake |

**Do not process `event.data` just because the event has type `message`.** Any page can attempt to send a message to the application's window. Receiving a message does not mean the sender has been authenticated.

## 2. Two Layers of Source Verification: Origin and Source

When receiving a message, verify both simultaneously:

1. **Origin:** did the message come from the exact trusted scheme, host, and port?
2. **Source:** did the message come from the exact window or iframe that the application intentionally opened/embedded?

Example of a host embedding a payment iframe:

```html
<iframe
  id="payment-frame"
  title="Payment"
  src="https://payments.partner.test/checkout">
</iframe>
```

```js
const paymentFrame = document.querySelector("#payment-frame");
const trustedPaymentOrigin = "https://payments.partner.test";

window.addEventListener("message", (event) => {
  if (event.origin !== trustedPaymentOrigin) return;
  if (event.source !== paymentFrame.contentWindow) return;

  // Inspect event.data only after both source checks pass.
  handlePaymentMessage(event.data);
});
```

`event.origin` identifies the sender's origin at the time the message was sent. `event.source` identifies the browsing context that sent the message. Combining both conditions prevents accepting messages from another window that happens to share the same origin.

### Why Not Check Only the Hostname?

An origin is the tuple **scheme + host + port**. The following origins are all different:

```text
https://payments.partner.test
http://payments.partner.test
https://payments.partner.test:8443
https://admin.partner.test
```

Do not use substrings or suffixes:

```js
// WRONG: a spoofed host can contain the trusted string
if (event.origin.includes("partner.test")) {
  handleMessage(event.data);
}

// WRONG: an attacker origin can end with this string
if (event.origin.endsWith("partner.test")) {
  handleMessage(event.data);
}
```

Compare the exact serialized origin:

```js
const trustedOrigins = new Set([
  "https://payments.partner.test",
  "https://portal.example.test"
]);

if (!trustedOrigins.has(event.origin)) return;
```

Do not put wildcards, staging origins, or all subdomains into the allowlist just to avoid integration errors. Every trusted origin must have a clear owner and purpose.

### How Does postMessage Differ from CORS?

Both mechanisms relate to cross-origin communication, but they solve different problems:

| Mechanism | Purpose | Who checks? |
| --- | --- | --- |
| SOP | Restricts scripts from reading cross-origin data/DOM | Browser |
| CORS | Allows scripts to read certain cross-origin responses per server policy | Browser based on response headers |
| postMessage | Allows two browsing contexts to exchange intentional messages | Sending/receiving applications must check origin, source, and payload |

CORS does not authenticate message events, and `postMessage` does not grant permission to read fetch/XHR responses. An application can use both, but they do not replace each other.

## 3. Checking event.source Against Registered Browsing Contexts

Comparing `event.source` binds the message to the exact window:

### Iframe

```js
const frame = document.getElementById("reports-frame");

window.addEventListener("message", (event) => {
  if (event.origin !== "https://reports.example.test") return;
  if (event.source !== frame.contentWindow) return;

  // Validate message after verifying the source.
});
```

### Popup

```js
const popup = window.open(
  "https://login.identity.test/authorize",
  "login-popup",
  "popup,width=520,height=680"
);

window.addEventListener("message", (event) => {
  if (event.origin !== "https://login.identity.test") return;
  if (event.source !== popup) return;

  // Accept results only from the popup opened by the application.
});
```

In a real application, you must handle cases where the popup is blocked, closed, or the reference becomes invalid. If the application uses `noopener`, the opened window may no longer have `window.opener`; in that case, do not design a protocol that depends on `opener`.

### WindowProxy and Navigation

`event.source` is a reference to a browsing context (`WindowProxy`), not proof of a fixed origin at all times. An iframe or popup can navigate to another document within the same browsing context. Therefore:

- Check `event.origin` on every message.
- Check that `event.source` matches the registered context.
- Do not assume a single earlier origin check applies to subsequent messages.
- When actively navigating the frame/popup, update protocol state and accept messages only during the appropriate phase.

`event.origin` reflects the sender's origin when the message was sent. If the window navigated before the message was delivered, the window's current origin may differ from `event.origin`; always use the origin in the event to identify that message's sender.

Do not read properties of a cross-origin window to try to verify the sender; SOP restricts that. Comparing `WindowProxy` via `event.source` is the browsing context identity check, while `event.origin` identifies the message's origin.

## 4. Validate the Message Schema, Not Only the Source

Even a trusted origin can have bugs, suffer from XSS, or send malformed data. Therefore, after verifying origin/source, validate the payload.

A simple protocol might require:

```json
{
  "type": "checkout:complete",
  "version": 1,
  "requestId": "req-123",
  "payload": {
    "orderId": "order-456",
    "status": "paid"
  }
}
```

Validation steps should include:

1. Data must have the object structure expected by the protocol.
2. `type` must be in the message type allowlist.
3. `version` must be supported.
4. Required fields must exist and have the right types.
5. Strings have length limits; arrays/objects have appropriate element count and depth limits.
6. Enums accept only allowed values.
7. Reject unknown fields if the protocol does not require free-form extensibility.
8. Verify whether the message is valid for the application's current state.

### Strict Validator Example

```js
const allowedStatuses = new Set(["paid", "failed", "cancelled"]);

function isRecord(value) {
  return value !== null &&
    typeof value === "object" &&
    !Array.isArray(value);
}

function validateCheckoutMessage(data) {
  if (!isRecord(data)) return null;

  const topKeys = Object.keys(data).sort();
  const expectedTopKeys = ["payload", "requestId", "type", "version"];
  if (topKeys.join("|") !== expectedTopKeys.join("|")) return null;

  if (data.type !== "checkout:complete") return null;
  if (data.version !== 1) return null;
  if (typeof data.requestId !== "string" || data.requestId.length > 80) {
    return null;
  }

  if (!isRecord(data.payload)) return null;
  const payloadKeys = Object.keys(data.payload).sort();
  if (payloadKeys.join("|") !== "orderId|status") return null;

  const { orderId, status } = data.payload;
  if (typeof orderId !== "string" || orderId.length < 1 || orderId.length > 64) {
    return null;
  }
  if (!allowedStatuses.has(status)) return null;

  return {
    requestId: data.requestId,
    orderId,
    status
  };
}
```

The validator returns a new object containing strictly the validated values. Business code uses only this result, not an arbitrary object from `event.data`.

The example above uses exact field allowlisting to illustrate a small protocol. For larger protocols, use a maintained schema validator that explicitly defines optional fields, versioning, size limits, and compatibility rules.

### State Verification and Request Correlation

A `checkout:complete` message should not be accepted at any arbitrary time. The application can require:

- A corresponding checkout request was already sent.
- `requestId` matches a pending request.
- `orderId` belongs to the transaction currently in progress.
- The message has not already been processed.
- Order status is confirmed on the backend before recording payment.

`requestId` helps correlate requests/responses and detect duplicate messages, but **it is not an authentication secret** if an attacker can read or predict it.

## 5. Sending Messages with Exact targetOrigin

The sender must also restrict the recipient. The second parameter of `postMessage()` is `targetOrigin`:

```js
const frame = document.querySelector("#payment-frame");

frame.contentWindow.postMessage(
  {
    type: "checkout:init",
    version: 1
  },
  "https://payments.partner.test"
);
```

The browser delivers the message only if the target browsing context is still on the specified origin at delivery time. If the frame navigated to another origin, the message is not delivered to the new document.

### Do Not Use Wildcard for Sensitive Data

```js
// RISK: delivers the message to whatever origin the target window is currently on
popup.postMessage(
  { type: "auth:result", accessToken: token },
  "*"
);
```

If the popup navigates to an attacker-controlled page before the message is delivered, data can be leaked. For sensitive information, use only an exact target origin:

```js
popup.postMessage(
  { type: "auth:complete", code: authorizationCode },
  "https://login.identity.test"
);
```

Even with an exact `targetOrigin`, do not send access tokens or credentials if the protocol can use a short-lived, single-use authorization code exchanged by the backend over an authenticated channel. `postMessage` does not encrypt secrets at the application layer and does not replace authentication.

### When Can '*' Be Used?

There are cases where the recipient has an opaque origin, such as certain sandboxed iframes without `allow-same-origin`, or `data:` documents. The browser cannot match a regular origin for these contexts, so sending may require `targetOrigin` `"*"` per the API specification.

If a wildcard is unavoidable:

- Do not send credentials, tokens, or secret data.
- Verify `event.source` and the protocol on the receiving side.
- Use a capability channel/port transferred after establishing a verified context where appropriate.
- Keep data minimal and design so that an exposed message grants no access rights.

Do not use a wildcard as a convenient shortcut for an iframe with a normal origin.

## 6. Opaque Origins and event.origin Value "null"

Some documents have an opaque origin, such as:

- `data:` URLs.
- Certain sandboxed iframes not granted `allow-same-origin`.
- Contexts whose origin is made opaque according to platform rules.

Messages from these contexts can have:

```js
event.origin === "null"
```

`"null"` is not a unique origin. Many different opaque origins can serialize to the exact same string. Therefore:

```js
// INSECURE: accepts any opaque origin
if (event.origin === "null") {
  handleMessage(event.data);
}
```

does not verify sender identity. If the application must communicate with an opaque-origin frame, trust must be designed through a different mechanism:

1. Keep an exact reference to the created iframe and check `event.source`.
2. Use a one-time handshake with a sufficiently strong random nonce bound to the specific session/iframe.
3. Transfer a dedicated `MessagePort` after the handshake and use only that port for the defined protocol.
4. Do not send valuable data if the context cannot be authenticated strongly enough.

A nonce handshake does not turn the `"null"` string into a trusted origin. It only has value when the nonce is generated, distributed, and bound to the browsing context in a way that cannot be guessed or reused by another context.

## 7. Using MessageChannel for a Private Exchange Channel

`MessageChannel` creates two `MessagePort` endpoints. One port can be transferred to an iframe via `postMessage()` as a transferable, after which both sides communicate over the private port:

```js
const frame = document.querySelector("#widget-frame");
const widgetOrigin = "https://widget.partner.test";
const channel = new MessageChannel();

channel.port1.onmessage = (event) => {
  const message = validateWidgetMessage(event.data);
  if (!message) return;
  handleWidgetMessage(message);
};

frame.contentWindow.postMessage(
  { type: "host:connect", version: 1 },
  widgetOrigin,
  [channel.port2]
);
```

The widget receives the port:

```js
window.addEventListener("message", function onConnect(event) {
  if (event.origin !== "https://shop.example.test") return;
  if (event.source !== window.parent) return;
  if (event.data?.type !== "host:connect") return;
  if (event.data?.version !== 1) return;
  if (event.ports.length !== 1) return;

  window.removeEventListener("message", onConnect);

  const port = event.ports[0];
  port.onmessage = (portEvent) => {
    const message = validateHostMessage(portEvent.data);
    if (!message) return;
    handleHostMessage(message);
  };
  port.start();
});
```

`MessageChannel` reduces global message listening after connection and creates a private channel for the two sides. However, **a port does not automatically authenticate the sender**. Transferring the port must happen only after checking origin, source, and handshake; data over the port still requires schema, state, and permission validation.

Close the port when no longer used:

```js
channel.port1.close();
```

## 8. Validate Messages Before Modifying the DOM

A message with a valid origin can still contain user-controlled content. Do not insert that data directly into HTML:

```js
// INSECURE: message may contain markup/script injection
window.addEventListener("message", (event) => {
  if (event.origin !== "https://widget.partner.test") return;
  document.querySelector("#result").innerHTML = event.data.html;
});
```

If displaying text only, use `textContent`:

```js
window.addEventListener("message", (event) => {
  if (event.origin !== "https://widget.partner.test") return;
  if (event.source !== widgetFrame.contentWindow) return;

  const message = validateWidgetMessage(event.data);
  if (!message) return;

  document.querySelector("#result").textContent = message.label;
});
```

If the product genuinely needs to receive rich HTML, there must be a schema and an appropriate sanitizer, considering Trusted Types and CSP. An origin allowlist does not make HTML from the sender safe.

### Do Not Execute Messages as Code

Do not use:

```js
eval(event.data);
new Function(event.data)();
setTimeout(event.data, 0);
```

Messages are data. Define message types and map each type to a predefined function:

```js
const handlers = {
  "widget:resize": handleResize,
  "widget:ready": handleReady,
  "widget:close": handleClose
};

function dispatchMessage(message) {
  const handler = handlers[message.type];
  if (!handler) return;
  handler(message);
}
```

Do not use a message-supplied key to arbitrarily access methods on high-privilege objects or invoke administrative APIs.

## 9. postMessage Does Not Replace Authentication, Authorization, or CSRF

Checking `event.origin` answers the question **which origin did the message come from**. It does not answer:

- Who is the current user?
- Does the user have permission to perform this action?
- Does the order or resource belong to that user?
- Has the transaction been confirmed by the backend?

If a widget sends a `payment:success` message, the host should not simply trust that message and mark the order as paid. The backend must verify the payment status via an authenticated webhook/API with the provider.

### Confused Deputy

A host page may have higher privileges than a widget. If the host receives a message and performs an action on the widget's behalf, the host can become a confused deputy:

```js
// Dangerous: arbitrary message dictates fetch URL using the host's privileges
window.addEventListener("message", (event) => {
  if (event.origin !== widgetOrigin) return;
  fetch(event.data.url, { credentials: "include" });
});
```

The sender could cause the host to send requests to internal or sensitive endpoints. Design a command allowlist:

```js
const allowedCommands = new Set([
  "profile:request-summary",
  "checkout:request-status"
]);

function handleWidgetCommand(message) {
  if (!allowedCommands.has(message.type)) return;

  switch (message.type) {
    case "profile:request-summary":
      return sendLimitedProfileSummary();
    case "checkout:request-status":
      return sendCurrentCheckoutStatus();
  }
}
```

The backend must still enforce authentication and authorization. Do not turn the host into an arbitrary proxy just because a message comes from an allowlisted origin.

### Messages Are Not CSRF Tokens

`postMessage` can work alongside CSRF flows, but a message by itself does not prove a backend request is valid. If subsequent operations use a cookie session, the backend still needs proper CSRF defenses such as tokens, Origin/Referer validation, and permission checks.

## 10. Message Protocols Should Have Versions and State

A stable protocol needs to define:

| Component | Question to answer |
| --- | --- |
| type | What is the message requesting or announcing? |
| version | Do both sides understand the same protocol? |
| requestId | Which request does the message belong to? |
| payload | What data is allowed to be sent? |
| State | Is the message valid at the current stage? |
| Timeout | When does a request expire? |
| Replay handling | How are duplicate messages handled? |

Example flow:

```text
Host                         Widget
  |                              |
  |---- host:init, version 1 --->|
  |                              |
  |<--- widget:ready, version 1 -|
  |                              |
  |---- host:request, id 42 ---->|
  |                              |
  |<--- widget:response, id 42 --|
  |                              |
```

The host only accepts responses with a pending `requestId`, matching type/version, and before timeout. When the iframe reloads or navigates, cancel old requests and perform a new handshake.

### Size and Rate Limits

There is no single size threshold suitable for every application. A protocol should limit:

- String length.
- Number of fields and array elements.
- Object nesting depth.
- Message frequency.
- Number of pending requests.
- Maximum processing time.

When receiving large payloads, consider transferring data via an authenticated API or transferables like `ArrayBuffer` when appropriate, instead of huge message objects. Structured clone is not a schema filter and does not ensure business-valid data.

## 11. Integration Example: Host and Payment Iframe

### Host Page

```html
<iframe
  id="payment-frame"
  title="Payment"
  src="https://payments.partner.test/checkout">
</iframe>
<p id="payment-status" aria-live="polite"></p>
```

```js
const paymentFrame = document.getElementById("payment-frame");
const paymentOrigin = "https://payments.partner.test";
const statusNode = document.getElementById("payment-status");

function validatePaymentMessage(data) {
  if (!data || typeof data !== "object" || Array.isArray(data)) {
    return null;
  }

  if (data.type !== "checkout:status") return null;
  if (data.version !== 1) return null;
  if (typeof data.orderId !== "string" || data.orderId.length > 64) {
    return null;
  }
  if (!["pending", "failed", "completed"].includes(data.status)) {
    return null;
  }

  return {
    orderId: data.orderId,
    status: data.status
  };
}

window.addEventListener("message", (event) => {
  if (event.origin !== paymentOrigin) return;
  if (event.source !== paymentFrame.contentWindow) return;

  const message = validatePaymentMessage(event.data);
  if (!message) return;

  if (message.orderId !== currentOrderId) return;

  // Display status only; backend remains the source of payment confirmation.
  statusNode.textContent = "Status: " + message.status;
  refreshOrderStatusFromServer();
});
```

### Payment Iframe

```js
const hostOrigin = "https://shop.example.test";

function reportStatus(orderId, status) {
  window.parent.postMessage(
    {
      type: "checkout:status",
      version: 1,
      orderId,
      status
    },
    hostOrigin
  );
}
```

Both sides must agree on the actual origins, schema, and lifecycle. If the host has multiple environments, configure origins per deployment; do not infer the host origin from message data.

## 12. Testing with Chrome DevTools

Perform in a local or staging application with two origins you control. Use different ports to create cross-origin setups on localhost.

### Step 1 — Observe the Message Event

1. Open the host page and iframe in a browser.
2. DevTools -> Console.
3. Add a message listener on the host and temporarily log `event.origin`, `event.source`, `event.data`.
4. Trigger an action in the iframe to send a message.
5. Confirm `origin` is the iframe's origin and `source` equals `iframe.contentWindow`.

Log only mock payloads; do not log tokens, sessions, or sensitive payment information.

### Step 2 — Test Wrong Origin

1. Create a test page on another origin.
2. Send a message to the host with the same type from the test page.
3. Confirm the host rejects it because `event.origin` is not in the allowlist.

### Step 3 — Test Wrong Source

1. Open a second iframe on the same origin as the trusted iframe.
2. Send a message from the second iframe.
3. Confirm the `event.source` check rejects the message because it is not the registered browsing context.

### Step 4 — Test Invalid Payloads

Test sequentially:

```js
[
  null,
  "checkout:complete",
  { type: "unknown", version: 1 },
  { type: "checkout:status", version: 99 },
  { type: "checkout:status", version: 1, orderId: 123, status: "paid" },
  { type: "checkout:status", version: 1, orderId: "x", status: "admin" }
]
```

Confirm the validator rejects each payload with an invalid type, version, message type, or enum.

### Step 5 — Check targetOrigin

1. Send a message with an exact `targetOrigin`.
2. Navigate the iframe to another origin in the lab environment.
3. Send the message again; confirm the browser does not deliver the message to a document whose origin does not match `targetOrigin`.
4. Do not use real tokens to test wildcards.

### Test Matrix

| Test Case | Condition | Expected Result |
| --- | --- | --- |
| Valid sender | Right origin, right source, valid schema | Processed according to protocol |
| Wrong origin | Different host or different scheme/port | Ignored |
| Wrong source | Same origin but different iframe/popup | Ignored |
| Null origin | Opaque origin outside a trusted protocol | Rejected by default |
| Disallowed type | `type` not in allowlist | Ignored or returns protocol error |
| Unsupported version | Different version | Controlled rejection |
| Invalid schema payload | Missing field or wrong type | Does not invoke business logic |
| Duplicate message | `requestId` already processed | Does not re-execute side effects |
| Navigated frame | New origin does not match | Message not delivered by browser or rejected by listener |
| Payload with HTML | String contains markup | Not assigned to `innerHTML`; uses `textContent` or sanitizer |
| Wrong targetOrigin | Does not match target origin | Message not delivered |

## 13. Common Mistakes

| Mistake | Risk | Fix |
| --- | --- | --- |
| Checking only `event.data.type` | Any sender can spoof the message type | Check origin and source first |
| Checking only `event.origin` | Another window on the same origin can send messages | Bind `event.source` to registered iframe/popup |
| Using substring for origin | Accepts spoofed domains | Exact origin allowlist |
| Sending tokens with `targetOrigin` `*` | Token can reach another page after navigation | Use exact `targetOrigin`; minimize secret data |
| Accepting `event.origin` as `"null"` | Cannot identify an opaque sender | Reject by default or use dedicated protocol |
| Trusting payload because sender shares origin | Sender may have XSS or bugs | Validate schema, state, and permissions |
| Assigning message to `innerHTML` | DOM XSS | `textContent`, DOM APIs, or sanitizer/TrustedHTML |
| Calling `eval` on message | Code injection | Message type allowlist and static handlers |
| Using message to confirm payment | Client can spoof notice or replay | Verify with backend/provider |
| Letting message choose arbitrary fetch URL | Confused deputy and unintended requests | Command allowlist and fixed endpoints |
| Not checking `requestId`/state | Replay or stale responses | Correlation ID, timeouts, and state machine |
| Assuming `MessagePort` self-authenticates | Port is only a channel, not an identity | Verify handshake before transferring port |

## 14. Reinforcement Questions

**Question 1.** Why is it necessary to check both `event.origin` and `event.source`?

**Answer:** Origin identifies the source by scheme/host/port; source identifies the exact browsing context opened or embedded by the application. Combining both conditions prevents accepting messages from another window on the same origin.

**Question 2.** Is `event.origin` always the current origin of the sender window when the event is processed?

**Answer:** No. It is the sender's origin at the time `postMessage` was called. The sender may have navigated before the message was delivered.

**Question 3.** Should `targetOrigin` `*` be used to send an access token to a popup?

**Answer:** No. The popup can navigate to another origin before the message is delivered. Use an exact `targetOrigin` and design the flow so long-lived credentials do not have to be sent.

**Question 4.** Does `event.origin` being `"null"` verify the sender?

**Answer:** No. Many different opaque origins can serialize to `"null"`. Reject by default or design a dedicated protocol binding context and capabilities.

**Question 5.** Does `MessageChannel` replace origin and schema checks?

**Answer:** No. Origin/source must be verified before transferring a port; messages over the port still require schema, state, and authorization checks.

**Question 6.** A widget sends `payment:success`; can the host immediately mark the order as paid?

**Answer:** No. The message is only a UI signal. The backend must verify the transaction status with the payment provider over an authenticated channel.

## 15. Summary

`postMessage` allows browsing contexts to exchange data across origin boundaries, but every received message is untrusted input. Verify the **exact `event.origin`**, the **`event.source`** of the registered iframe/popup, and then validate type, version, schema, data limits, and protocol state before taking action.

On the sending side, use an exact `targetOrigin` and never send secrets with a wildcard. Opaque origins can appear under the `"null"` value; do not treat it as an identity. `MessageChannel` creates a private channel but does not automatically authenticate the peer. Finally, do not turn messages into HTML or code, do not use them instead of authentication/authorization/CSRF, and always let the backend confirm sensitive actions such as payments.

## References

1. [WHATWG — HTML Standard: Web messaging](https://html.spec.whatwg.org/multipage/web-messaging.html): `postMessage` algorithm, `MessageEvent`, and `MessageChannel`.
2. [MDN — Window.postMessage()](https://developer.mozilla.org/en-US/docs/Web/API/Window/postMessage): sending messages between browsing contexts and `targetOrigin`.
3. [MDN — MessageEvent](https://developer.mozilla.org/en-US/docs/Web/API/MessageEvent): `event.origin`, `event.source`, `data`, and `ports`.
4. [MDN — MessageChannel](https://developer.mozilla.org/en-US/docs/Web/API/MessageChannel): creating a `MessagePort` pair for communication.
5. [OWASP — HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html): checking origin and data when using `postMessage`.
6. [OWASP — DOM based XSS Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/DOM_based_XSS_Prevention_Cheat_Sheet.html): handling untrusted data in DOM sinks.
