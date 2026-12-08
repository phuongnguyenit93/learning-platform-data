# postMessage Abuse — Identifying and Preventing Abuse of Cross-Window Communication

> **Chapter:** postMessage  
> **Goal:** Identify common security flaws in `window.postMessage()` communication: missing origin/source verification, wildcard usage, loose origin checks, unsafe payload handling, and turning messages into privileged action execution. Learn how to build secure receivers, restrict messages, handle opaque origins, prevent replay, and test using DevTools.

## 1. Why Can postMessage Become an Attack Surface?

`postMessage` allows browsing contexts to exchange data even when they belong to different origins. This is the mechanism browsers provide so iframes, popups, and parent windows can integrate without breaking the Same-Origin Policy (SOP).

This communication is useful, but every message is data crossing a trust boundary. A page can receive messages from multiple windows, iframes, or popups; a message can contain user-controlled data; and the receiving window can navigate during communication.

Mistakes commonly lead to:

- **Data disclosure:** sending tokens or private data to a window no longer on the expected origin.
- **DOM XSS:** passing message payloads into HTML sinks or script sinks.
- **Confused deputy:** the receiver uses the application's own privileges to perform an action requested by an under-privileged sender.
- **Privilege escalation:** unverified messages alter roles, configuration, login state, or access rights.
- **Replay and state confusion:** stale or repeated messages trigger actions multiple times or out of order.
- **Denial of service:** oversized, excessive, or expensive messages cause the receiver to perform resource-intensive work.

`postMessage` does not automatically authenticate the sender, validate payload semantics, or grant authorization. Applications must build those checks at both ends of the communication.

## 2. Attack Model: Sender, Receiver, and Trust Boundary

A typical integration has a parent page and a widget iframe:

```mermaid
flowchart LR
  A["Parent page / application"] -->|"postMessage(payload, targetOrigin)"| B["Iframe / popup"]
  B -->|"message event"| C["Receiver listener"]
  C --> D{"Check origin, source, schema"}
  D -->|Invalid| E["Reject message"]
  D -->|Valid| F["Process via allowlist"]
  F --> G["Safe DOM / authorized API"]
```

Analyze both directions separately:

1. **Sending side:** is the target window on the expected origin? Does the message contain only the minimum necessary data?
2. **Receiving side:** which document sent the message? Is it the expected browsing context? Does the payload match the schema and is it valid in the current state?

A check on the sending side does not replace a check on the receiving side. Likewise, a receiver verifying the sender does not stop the sender from leaking secrets to the wrong window if `targetOrigin` is set too broadly.

## 3. Mistake 1: Receiver Does Not Check event.origin

A message listener that processes every payload trusts any window capable of sending a message to it:

```js
// Insecure: does not verify the sending source.
window.addEventListener("message", (event) => {
  if (event.data.type === "SET_ACCOUNT_EMAIL") {
    updateAccountEmail(event.data.email);
  }
});
```

Another page can send messages mimicking the protocol the application expects. If the receiver executes privileged actions, it can become a confused deputy: using the current user's login session and permissions to execute a request controlled by another page.

Fix by comparing exact origins:

```js
const TRUSTED_ORIGIN = "https://portal.partner.example";

window.addEventListener("message", (event) => {
  if (event.origin !== TRUSTED_ORIGIN) return;
  // Continue checking source and payload before processing.
});
```

`event.origin` holds the origin of the sending document at the time it called `postMessage`. For HTTP(S), an origin consists of scheme, host, and port; path is not part of origin. Exact comparison distinguishes HTTPS from HTTP and default ports from custom ports.

## 4. Mistake 2: Checking Origin with Loose Substring or Suffix Matching

Inaccurate string checks can accept unintended hostnames:

```js
// Insecure: "notpartner.example" also ends with this string.
if (event.origin.endsWith("partner.example")) {
  handleMessage(event.data);
}

// Insecure: hostname or path can contain this string.
if (event.origin.includes("partner.example")) {
  handleMessage(event.data);
}
```

Use a full-origin allowlist:

```js
const TRUSTED_ORIGINS = new Set([
  "https://portal.partner.example",
  "https://admin.partner.example",
]);

if (!TRUSTED_ORIGINS.has(event.origin)) {
  return;
}
```

If origins are configured as URLs, normalize using the URL API before adding to the allowlist:

```js
const partnerOrigin = new URL(
  "https://portal.partner.example/embed",
).origin;
```

Do not use regex or suffix matching to allow all subdomains unless that is a reviewed requirement with strict domain boundary rules. A subdomain may be managed by another tenant, team, or user-content system.

## 5. Mistake 3: Not Checking event.source

Origin verifies which origin the sending document belongs to, but one origin can have multiple windows and iframes. If the application checks only origin, another window on the same origin can still send messages to the listener.

Example of a receiver allowing a partner origin without checking the window:

```js
window.addEventListener("message", (event) => {
  if (event.origin !== "https://portal.partner.example") return;
  handlePartnerCommand(event.data);
});
```

If the application intends to receive messages only from a specific iframe, also check `event.source`:

```js
const partnerFrame = document.querySelector("#partner-frame");
const PARTNER_ORIGIN = "https://portal.partner.example";

window.addEventListener("message", (event) => {
  if (event.origin !== PARTNER_ORIGIN) return;
  if (event.source !== partnerFrame.contentWindow) return;

  handlePartnerCommand(event.data);
});
```

For popups, compare `event.source` against the window reference created by `window.open()`. For iframes, compare against `iframe.contentWindow`. For child pages, check `event.source === window.parent` if the protocol accepts only the direct parent window.

`event.source` is typically a `WindowProxy`. This reference can persist across navigation; therefore, check both origin and source, and handle protocol state when the frame/popup navigates or re-initializes.

## 6. Mistake 4: Sending Sensitive Data with targetOrigin '*'

The wildcard `"*"` allows the browser to deliver the message regardless of the receiving window's current origin:

```js
// Insecure if the payload contains sensitive information.
popup.postMessage(
  { type: "AUTH_RESULT", accessToken },
  "*",
);
```

A popup initially opened to a trusted partner can navigate to another document before the message is delivered. If `targetOrigin` is a wildcard, data can reach the new document.

Specify an exact origin:

```js
popup.postMessage(
  { type: "AUTH_RESULT", code: shortLivedCode },
  "https://login.partner.example",
);
```

`targetOrigin` is checked by the browser at delivery time. Checking the popup URL beforehand does not replace this mechanism because the popup can navigate immediately after the check.

Use wildcard only when an origin cannot be specified, such as certain opaque-origin contexts. In those cases, do not send secrets in the first message; limit payloads, control navigation, and design a short-scoped handshake/capability. If the protocol needs to exchange sensitive data regularly, consider using a dedicated, stable HTTPS origin.

## 7. Mistake 5: Accepting Opaque Origins by Trusting the "null" String

Some documents have an opaque origin, such as `data:` documents or sandboxed iframes without `allow-same-origin`. When receiving messages from them, `event.origin` can be the string `"null"`.

Do not do this:

```js
// Insecure: many unrelated documents can have an opaque origin.
if (event.origin === "null") {
  acceptMessage(event.data);
}
```

The string `"null"` does not uniquely identify a website or a trusted application. It can originate from many different opaque-origin sources.

If communicating with an opaque iframe is necessary:

- Verify `event.source` matches the expected iframe.
- Keep the iframe URL and sandbox policy under control.
- Do not send credentials or sensitive data in the initial message.
- Use a handshake and constrained payloads; if needed, transfer a `MessagePort` after establishing the channel.
- Do not treat `event.origin === "null"` as authentication.

When possible, use a dedicated HTTPS origin instead of an opaque origin when the protocol requires a stable origin identity.

## 8. Mistake 6: Failing to Validate Schema and Message Type

After verifying origin/source, the payload is still input data. Never invoke a handler directly based on an unvalidated field:

```js
// Insecure: type and fields are not verified.
window.addEventListener("message", (event) => {
  handlers[event.data.type](event.data);
});
```

A sender can send a non-existent type, mistyped fields, oversized objects, or values outside the protocol state. Use an allowlist and schema validation:

```js
function parseWidgetMessage(data) {
  if (data === null || typeof data !== "object" || Array.isArray(data)) {
    return null;
  }

  if (data.type === "SET_THEME") {
    if (data.version !== 1) return null;
    if (data.theme !== "light" && data.theme !== "dark") return null;
    return { type: "SET_THEME", theme: data.theme };
  }

  if (data.type === "CLOSE_WIDGET") {
    if (data.version !== 1) return null;
    return { type: "CLOSE_WIDGET" };
  }

  return null;
}
```

Copy only validated fields into a new object. Avoid arbitrarily merging payloads into application configuration/permission objects using `Object.assign` or unchecked deep merges; special keys such as `__proto__`, `constructor`, and `prototype` must be handled by schema rather than imported freely.

Also restrict:

- String length and array element count.
- Numeric ranges and enums.
- Field count and object depth if the protocol permits nested structures.
- Protocol version and current widget state.
- Message rate and processing cost.

Structured clone only transfers data; it does not confirm schema, permissions, or user intent.

## 9. Mistake 7: Passing event.data into Dangerous DOM Sinks

A common mistake is rendering messages using `innerHTML`:

```js
// Insecure: payload may contain untrusted HTML.
window.addEventListener("message", (event) => {
  document.querySelector("#status").innerHTML = event.data.message;
});
```

Even when the sender origin is permitted, the payload may still come from user data stored or displayed by the partner. An origin allowlist does not make every string sent by a partner safe HTML.

When only plain text needs to be displayed:

```js
window.addEventListener("message", (event) => {
  if (event.origin !== PARTNER_ORIGIN) return;
  if (event.source !== partnerFrame.contentWindow) return;

  const message = parseStatusMessage(event.data);
  if (!message) return;

  document.querySelector("#status").textContent = message.text;
});
```

If the product genuinely needs to render rich HTML, use a maintained sanitizer such as DOMPurify with minimal configuration and consider Trusted Types. Do not write custom regex sanitizers and do not use sanitized HTML output for URL, JavaScript, or CSS contexts.

## 10. Mistake 8: Using Messages as Privileged Commands

A receiver can inadvertently become a **confused deputy** if a message from an external window is permitted to drive application actions:

```js
// Dangerous: message self-declares privileges and requests an account change.
window.addEventListener("message", (event) => {
  if (event.data.type === "SET_ROLE") {
    currentUser.role = event.data.role;
  }
});
```

Do not trust fields such as `role`, `isAdmin`, `accountId`, or `authorized` sent by a message. A browser message is not proof of authority. Permissions must be verified on the server based on a valid session/token, resource ownership, and active policy.

A secure protocol should restrict messages to necessary UI requests such as `RESIZE`, `READY`, or `SET_THEME`. For sensitive actions:

- Do not allow messages to self-confirm transactions or grant privileges.
- Display details clearly and require user confirmation in a trusted UI.
- Send requests to the server through normal APIs.
- Server verifies session, authorization, CSRF, and business state.
- Use an idempotency key or transaction state if the operation can be retried.

## 11. Mistake 9: Replay, Stale Messages, and Out-of-Order Execution

A valid message can be sent multiple times or arrive late after the UI has transitioned state. Checking only origin/source does not prevent replay from the same window.

Risk examples:

- A `PAYMENT_CONFIRMED` message is processed twice.
- An old `LOGIN_COMPLETE` message arrives after the user has logged out.
- A response from an earlier request overwrites the state of a newer request.
- Two messages changing settings arrive out of order.

Mitigations:

1. Design a state machine for the protocol: which messages are valid in which states.
2. Use a request ID/correlation ID to match responses with pending requests.
3. For one-time operations, use a single-use, expiring nonce or transaction ID verified by the server.
4. Enforce idempotency on the server for impactful transactions.
5. Remove listeners, close `MessagePort` instances, and mark the communication session ended when the widget/popup closes or navigates.

A correlation ID only matches requests and responses; it does not authenticate the sender and does not inherently prevent replay. Anti-replay values must be bound to the transaction, expiration, and server-side state when actions have security impact.

## 12. Mistake 10: Message Floods and Oversized Payloads

A listener can receive many messages continuously. If each message triggers complex parsing, heavy rendering, or API requests, the application can slow down or exhaust resources.

Do the following:

- Limit string lengths, element counts, and data sizes per the protocol.
- Reject unsupported message types as early as possible.
- Avoid parsing or rendering unnecessarily deep nested structures.
- Rate-limit messages that do not require continuous processing.
- Coalesce UI updates where possible.
- Do not trigger an expensive network request for every unchecked message.
- Close channels or remove listeners when no longer needed.

Client-side rate limiting helps protect tab responsiveness and resources. System-impacting actions still require server-side rate limiting and authorization.

## 13. Secure Receiver: Combining Origin, Source, and Schema

A receiver template to use as a starting point:

```js
const PARTNER_ORIGIN = "https://widget.partner.example";
const partnerFrame = document.querySelector("#partner-frame");
const statusElement = document.querySelector("#partner-status");

function parseMessage(data) {
  if (data === null || typeof data !== "object" || Array.isArray(data)) {
    return null;
  }

  if (data.type !== "STATUS" || data.version !== 1) {
    return null;
  }

  if (typeof data.value !== "string" || data.value.length > 100) {
    return null;
  }

  return { value: data.value };
}

window.addEventListener("message", (event) => {
  if (event.origin !== PARTNER_ORIGIN) return;
  if (event.source !== partnerFrame.contentWindow) return;

  const message = parseMessage(event.data);
  if (!message) return;

  statusElement.textContent = message.value;
});
```

This pattern restricts to one message type and one text field. Real applications need initialization state, timeouts, navigation handling, rate limits, and widget teardown logic.

## 14. Secure Sender: Specific targetOrigin and Minimal Payload

The sender must choose the right browsing context and `targetOrigin`:

```js
const frame = document.querySelector("#partner-frame");
const PARTNER_ORIGIN = "https://widget.partner.example";

function sendInitialize() {
  frame.contentWindow.postMessage(
    {
      type: "INITIALIZE",
      version: 1,
      locale: "vi",
    },
    PARTNER_ORIGIN,
  );
}
```

Principles:

- Use a full origin consisting of scheme, host, and port.
- Do not use wildcards for sensitive data.
- Do not send session cookies, refresh tokens, or long-lived access tokens in messages if the protocol does not require it.
- Send only needed fields; do not send entire user/session objects.
- If a popup or iframe can navigate, still use a specific `targetOrigin` on every send.
- Do not treat message delivery as proof the receiver handled it safely.

If authentication data must be shared, prefer a standard flow with a short-lived authorization code, PKCE, state, and server-side verification instead of passing bearer tokens via messages.

## 15. Handshake and MessageChannel Do Not Automatically Authenticate the Peer

A handshake confirms both sides are ready and agree on a version:

```mermaid
sequenceDiagram
    participant P as Parent
    participant F as Iframe
    P->>F: INIT (exact targetOrigin)
    F->>P: READY (exact parent origin)
    P->>P: Check event.origin, source, schema
    P->>F: CONFIG (exact targetOrigin)
    F->>F: Check parent origin, source, schema
    F->>P: ACK
```

A handshake requires checking origin/source in each direction, version, state, and timeout. A `READY` message does not prove the partner has authenticated the user or has authority to execute sensitive actions.

`MessageChannel` can create a private channel after verifying the initial window:

```js
const channel = new MessageChannel();

partnerFrame.contentWindow.postMessage(
  { type: "CONNECT", version: 1 },
  PARTNER_ORIGIN,
  [channel.port2],
);

channel.port1.onmessage = (event) => {
  const message = parseMessage(event.data);
  if (!message) return;
  statusElement.textContent = message.value;
};
```

A `MessagePort` is a **capability**: whichever party owns the port can send messages over the channel. Verify origin/source before transferring the port, transfer it only to the right context, and close the port when the protocol finishes. Messages on the port still require schema validation, payload limits, and authorization.

## 16. postMessage and Other Security Boundaries

Do not confuse `postMessage` with other mechanisms:

| Mechanism | Role | What it does not do |
| --- | --- | --- |
| Same-Origin Policy | Restricts cross-origin DOM and data reading/manipulation | Does not automatically validate `postMessage` payloads |
| postMessage | Enables intentional data transfer between browsing contexts | Does not grant authorization or sanitize data |
| CORS | Controls JavaScript reading cross-origin responses per server policy | Does not replace origin/source checks for messages |
| CSP | Restricts sources and execution of content | Does not verify message senders |
| Trusted Types | Controls strings flowing into certain DOM injection sinks | Does not validate message schema or business permissions |
| CSRF protection | Verifies state-changing requests per application mechanisms | Does not inherently prevent UI redress or spoofed messages |

`postMessage` is designed to cross SOP's cross-origin reading restriction in a controlled way. Therefore, the application must define its own explicit protocol and trust boundaries.

## 17. Hands-On Practice: Testing postMessage Flaws in a Lab

Perform on two test origins you control, for example `https://parent.example.test` and `https://child.example.test`. Use mock payloads; do not use real tokens or real user data.

### Step 1 — Create an Unchecked Receiver

Create a parent page with a listener that writes message content into an element. In the lab, send a harmless text string from the iframe. Observe that the listener accepts messages without distinguishing the sender.

### Step 2 — Add Origin and Source Validation

Accept only the expected origin and `event.source` matching the iframe. Send a message from another origin or a second iframe; the receiver must ignore it.

### Step 3 — Test Loose Origin Matching

In the lab, compare an exact allowlist against `endsWith`/`includes` checks. Create a lookalike test hostname to see how string matching can misidentify origins. Do not use third-party domains.

### Step 4 — Compare Specific targetOrigin and Wildcard

Open a test popup, send a harmless message with an exact `targetOrigin`, then try navigating the popup to another lab origin before sending. Observe that the message is discarded when the origin does not match. Repeat with a wildcard using only public payloads.

### Step 5 — Test Schema Validation

Send payloads with:

- Missing `type`.
- Wrong `version`.
- Wrong field type.
- Enum outside the allowlist.
- String exceeding length limits.
- Unsupported message type.

The receiver must reject them before updating the UI or calling APIs.

### Step 6 — Test DOM Sinks

Test a message containing harmless markup like `<strong>Lab</strong>`. Compare `innerHTML` with `textContent`; confirm the application displays content strictly as text unless rich HTML is explicitly required.

### Step 7 — Test Replay and Cleanup

Send the same message multiple times and after the widget closes. Verify that the receiver behaves idempotently per the protocol, discards out-of-state messages, removes listeners, and closes `MessagePort` when finished.

## 18. postMessage Defense Checklist

- Sender uses an exact `targetOrigin`; never uses wildcard for sensitive data.
- Receiver validates `event.origin` using a full-origin allowlist.
- Receiver checks `event.source` matches the expected iframe, popup, or parent.
- Does not accept `event.origin === "null"` as a trusted identity.
- Validates type, version, fields, data types, lengths, enums, and protocol state.
- Copies only verified fields; avoids merging arbitrary message objects into privileged configuration.
- Uses `textContent` for text; avoids `innerHTML` with untrusted messages.
- Parses/allowlists URLs before assigning to URL sinks or loading scripts.
- Does not use messages as sole proof for login, payment, role, or access permissions.
- Uses state machines, correlation IDs, and idempotency for async/sensitive flows.
- Limits payloads, rate, and processing cost; cleans up listeners/channels.
- Verifies peers before transferring `MessagePort` and treats ports as capabilities.
- Tests navigation races, sibling windows, nested iframes, opaque origins, and target browsers.
- Verifies impactful actions on the server using appropriate session, authorization, and CSRF controls.

## 19. Self-Check Questions

1. Why does `postMessage` create a trust boundary even though the browser enforces SOP?
2. What is the difference between checking `event.origin` and `event.source`?
3. Why can `endsWith`/`includes` accept spoofed origins?
4. How can a wildcard `targetOrigin` leak data in a navigation race scenario?
5. Why is `event.origin` equal to `"null"` not an identity?
6. Does structured clone replace schema validation?
7. How can a message turn a receiver into a confused deputy?
8. Why should `event.data` not be placed directly into `innerHTML`?
9. Does a correlation ID inherently prevent replay or authenticate the sender?
10. What capability is a `MessageChannel`, and how must it be protected when transferring ports?
11. Why can't a "payment success" message replace server-side verification?
12. What checks are required before allowing a message to modify application state?

**Key Takeaway:** `postMessage` abuse usually begins with a bypassed trust boundary: a receiver not checking origin/source, a sender using a wildcard, an unvalidated payload schema, or messages treated as privileged commands. Restrict `targetOrigin`, verify the sender by origin and browsing context, validate payloads against an allowlist, use safe sinks, and bind messages to protocol state. Actions affecting accounts, permissions, or transactions must still be verified and authorized on the server.
