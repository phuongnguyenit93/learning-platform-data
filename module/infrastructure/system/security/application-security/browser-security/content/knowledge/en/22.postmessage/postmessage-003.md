# targetOrigin — Sending postMessage to the Right Receiving Origin

> **Chapter:** postMessage  
> **Goal:** Understand the role of the `targetOrigin` parameter in `window.postMessage()`, how the browser matches the receiving window's scheme/host/port, why a wildcard can leak data when a window navigates, how to distinguish targetOrigin from `event.origin`, and how to verify sender, payload schema, iframes, and window.opener.

## 1. What Problem Does targetOrigin Solve?

`window.postMessage()` allows two browsing contexts to exchange data even when they have different origins. Common examples are a parent page communicating with an iframe, a popup window, or a partner application.

When sending a message, the code must specify **the origin the receiving window must have at the time the browser delivers the message**. That parameter is `targetOrigin`:

```js
const partnerWindow = document.querySelector("#partner").contentWindow;

partnerWindow.postMessage(
  { type: "INITIALIZE", version: 1 },
  "https://widget.partner.example"
);
```

The browser delivers the message only if the receiving window currently has an origin matching `https://widget.partner.example`. If the window navigated to a different origin before the message is delivered, the browser does not deliver that message.

This is an important control when the receiving window is an iframe or popup that can navigate. If sensitive data is sent using a wildcard, the data could reach a different document than the one the application intended to communicate with.

## 2. What Components Make Up an Origin?

For HTTP(S) URLs, an origin is defined by the tuple:

- **Scheme:** for example `https` or `http`.
- **Host:** hostname or IP address.
- **Port:** effective port of the connection.

Examples:

| URL | Origin |
| --- | --- |
| `https://app.example.com/profile` | `https://app.example.com` |
| `https://app.example.com:443/settings` | `https://app.example.com` |
| `http://app.example.com` | `http://app.example.com` |
| `https://app.example.com:8443` | `https://app.example.com:8443` |
| `https://api.example.com` | `https://api.example.com` |

Path, query, and fragment do not belong to the origin. Default ports are normalized by scheme: HTTPS uses 443, HTTP uses 80. Thus, `https://app.example.com` and `https://app.example.com:443` share the same origin; HTTP and HTTPS have different origins; port 8443 has a different origin from the default port.

`targetOrigin` must be an origin, not a full URL with a path. Use a value like `https://widget.partner.example`, not `https://widget.partner.example/embed/page`.

## 3. Exact Matching, Not Approximate Matching

Origin is a security boundary. When sending a message, use the exact configured origin value:

```js
const PARTNER_ORIGIN = "https://widget.partner.example";

partnerWindow.postMessage(
  { type: "REFRESH" },
  PARTNER_ORIGIN
);
```

Do not construct `targetOrigin` by string concatenation from user data and do not use wildcard hostnames. The following checks are not equivalent to origin matching:

```js
// Insecure: suffix check can accept a spoofed hostname.
if (location.hostname.endsWith("partner.example")) {
  // ...
}

// Insecure: includes can match in the path or query.
if (someUrl.includes("partner.example")) {
  // ...
}
```

If an origin configuration comes from a URL, parse it and take its origin:

```js
const configuredUrl = new URL(
  "https://widget.partner.example/embed",
);
const targetOrigin = configuredUrl.origin;
```

For multiple partners, use a vetted origin allowlist. Compare `event.origin` strictly against normalized origin strings; do not use regex or suffix-based domain checks without handling domain boundaries and the Public Suffix List.

## 4. How Does targetOrigin Differ from event.origin?

These two values sit on opposite sides of the protocol:

| Value | Who uses it? | Question answered |
| --- | --- | --- |
| `targetOrigin` | Sender, passed into `postMessage()` | Which origin must the receiving window have for the browser to be allowed to deliver the message? |
| `event.origin` | Receiver, read from the message event | Which origin did the sending document have at the time postMessage was called? |
| `event.source` | Receiver | Which window/browsing context sent the message? |

`targetOrigin` does not verify the sender. `event.origin` does not restrict where the sender dispatches data. A secure application typically needs both:

1. The sender uses a specific `targetOrigin` so data is not sent to a different-origin document.
2. The receiver checks `event.origin` and `event.source` to process messages only from the expected window.
3. The receiver validates schema, message type, and business permissions before acting.

Do not assume that setting `targetOrigin` properly on one side makes all messages from the other side trustworthy.

## 5. Why Is the Wildcard '*' Dangerous?

The value `"*"` means the browser may deliver the message regardless of the receiving window's current origin. This is useful in some special cases, but dangerous if the payload contains private data or capabilities:

```js
// Risky if the payload contains tokens or account data.
popup.postMessage(
  { type: "AUTH_RESULT", accessToken },
  "*"
);
```

Suppose an application opens a popup to a trusted partner. Before the message is delivered, the popup may be navigated to another page. With a wildcard, the browser can still deliver the payload to the new document inside that window.

Use a specific `targetOrigin`:

```js
popup.postMessage(
  { type: "AUTH_RESULT", code: shortLivedCode },
  "https://login.partner.example"
);
```

Even when using a specific origin, send only the minimum required data. Do not send long-lived access tokens, refresh tokens, or secrets unnecessary for the protocol.

### When Might a Wildcard Be Necessary?

Some browsing contexts have an **opaque origin**, such as documents from a `data:` URL or sandboxed iframes without `allow-same-origin`. An opaque origin cannot be represented by a specific HTTP(S) origin; in those cases, a wildcard may be the only way to send a message to the context.

If `"*"` must be used:

- Do not send secrets or data that grants authority immediately in the first message.
- Keep the iframe URL and content under the application's control.
- Use an appropriate sandbox and limit the frame's ability to navigate.
- Check `event.source` on the receiving side; note that `event.origin` of an opaque origin is typically `"null"` and cannot authenticate a specific website.
- Design a dedicated handshake/capability with a short scope and lifetime; do not treat wildcard as authentication.
- Consider using a dedicated, stable HTTPS origin if the protocol needs to exchange sensitive data.

## 6. Windows Can Navigate Between Send and Receive

`postMessage()` dispatches messages asynchronously. The receiving window can navigate after the sender obtains a reference to it but before the browser delivers the message.

Example:

```js
const popup = window.open(
  "https://login.partner.example/start",
  "partner-login",
);

// Some time later, the application sends the result.
popup.postMessage(
  { type: "COMPLETE", result: "ok" },
  "https://login.partner.example"
);
```

If the popup navigated to another origin, the browser will not deliver the message when `targetOrigin` does not match. This is why a specific `targetOrigin` is valuable even if the code checked the popup URL beforehand.

A pre-send check like `popup.location.origin` does not replace `targetOrigin`:

- Reading the location of a cross-origin window can be blocked by SOP.
- The window can navigate immediately after the check.
- `targetOrigin` is checked by the browser at message delivery time.

`targetOrigin` only binds the origin, not the path or a specific document. Multiple applications may share an origin; if that origin serves untrusted content or allows user-controlled navigation, strict content and protocol controls on the receiving side are still needed.

## 7. Same-Origin Cases and targetOrigin '/'

When two browsing contexts share the same origin, the exact origin can be specified:

```js
const child = document.querySelector("iframe").contentWindow;
child.postMessage({ type: "PING" }, location.origin);
```

Some modern overloads allow `"/"` as shorthand for the sender's own origin. Even so, in application code, passing the explicit origin is usually easier to read and audit:

```js
child.postMessage({ type: "PING" }, window.location.origin);
```

Do not confuse `"/"` with the wildcard `"*"`. The slash is a same-origin shorthand per the API; the wildcard bypasses target origin checking. When reading legacy code or targeting specific browsers, verify the overload in use and never omit `targetOrigin` for sensitive messages.

## 8. Sending Messages to an Iframe

The parent page usually obtains the iframe's browsing context via `contentWindow`:

```html
<iframe
  id="payment-widget"
  src="https://pay.partner.example/widget"
  title="Payment"
></iframe>
```

Once the iframe is ready according to the protocol, the parent sends a message:

```js
const frame = document.querySelector("#payment-widget");
const PAYMENT_ORIGIN = "https://pay.partner.example";

frame.contentWindow.postMessage(
  {
    type: "INITIALIZE",
    version: 1,
    locale: "vi",
  },
  PAYMENT_ORIGIN,
);
```

Inside the iframe, verify the sending source:

```js
const PARENT_ORIGIN = "https://shop.example.com";

window.addEventListener("message", (event) => {
  if (event.origin !== PARENT_ORIGIN) return;
  if (event.source !== window.parent) return;
  if (!event.data || event.data.type !== "INITIALIZE") return;
  if (event.data.version !== 1) return;
  if (event.data.locale !== "vi" && event.data.locale !== "en") return;

  initializeWidget(event.data);
});
```

Checking `event.source === window.parent` confirms the message came from the direct parent window. If the protocol allows multiple parents or multiple iframes, explicitly identify which browsing context should be trusted.

## 9. Sending Messages to Popups and window.opener

When a window is opened with `window.open()`, the popup page can use `window.opener` to send a message back to the page that opened it:

```js
const OPENER_ORIGIN = "https://app.example.com";

if (window.opener) {
  window.opener.postMessage(
    { type: "LOGIN_COMPLETE", status: "success" },
    OPENER_ORIGIN,
  );
}
```

The opener page receives the message:

```js
const LOGIN_ORIGIN = "https://login.partner.example";
const expectedPopup = loginPopup;

window.addEventListener("message", (event) => {
  if (event.origin !== LOGIN_ORIGIN) return;
  if (event.source !== expectedPopup) return;
  if (!event.data || event.data.type !== "LOGIN_COMPLETE") return;
  if (event.data.status !== "success") return;

  finishLoginFlow();
});
```

`window.opener` can be severed by `noopener` or COOP depending on how it was opened and the cross-origin opener policy. If the protocol needs an opener, design it explicitly; do not arbitrarily remove opener protections just to make messages work.

For OAuth/OIDC, prefer standard flows: check `state`, PKCE, issuer, redirect URI, and authorization code. Do not treat a standalone "login complete" message as proof of authentication; the server or client must complete protocol verification before creating a login session.

## 10. Receivers Must Check event.origin and event.source

A message listener can be invoked by many windows. Do not process a message based solely on `event.data`:

```js
window.addEventListener("message", (event) => {
  if (event.origin !== "https://widget.partner.example") return;
  if (event.source !== expectedFrame.contentWindow) return;

  handlePartnerMessage(event.data);
});
```

Compare exact origins including scheme, host, and port. For example, `http://widget.partner.example` does not match `https://widget.partner.example`; port 8443 also differs from the default port.

`event.origin` reflects the sending document's origin at the time it called `postMessage()`. It does not guarantee that the document is still on that origin when the receiver processes the message. `event.source` is a browsing context reference, which can remain the same across navigation.

Therefore, for sensitive flows:

- Use a specific `targetOrigin` on the sending side.
- Check origin and source on the receiving side.
- Include handshake/versioning if state synchronization is needed.
- Do not trust stale messages after a frame/popup has navigated or a session has ended.
- Verify business state on the server before important actions.

## 11. Validating the Message Payload Schema

Structured clone transfers data between browsing contexts without requiring JSON stringify/parse. However, structured clone **does not validate the meaning or safety of the payload**.

Example payload with a schema:

```js
{
  type: "SET_THEME",
  version: 1,
  theme: "dark"
}
```

The receiver should check:

1. The payload is an object matching the expected structure.
2. `type` is in the message type allowlist.
3. `version` is supported.
4. Required fields have the correct types.
5. Strings, arrays, and objects adhere to size limits.
6. Enum values belong to the allowed set.
7. The message is valid in the current state of the protocol.

Example:

```js
function parseThemeMessage(data) {
  if (!data || typeof data !== "object") return null;
  if (data.type !== "SET_THEME") return null;
  if (data.version !== 1) return null;
  if (data.theme !== "light" && data.theme !== "dark") return null;

  return { theme: data.theme };
}
```

Do not use `eval`, `Function`, or `innerHTML` to process payloads. To display text, use `textContent`; if URLs are needed, parse and allowlist them; if account state changes are needed, verify permissions on the server.

## 12. Structured Clone and Transferable Objects

`postMessage()` uses the structured clone algorithm to copy many data types such as objects, arrays, strings, numbers, Map, Set, and certain built-in objects. Functions and DOM nodes cannot be cloned in the normal way.

Certain objects can have ownership transferred via the transfer list, such as `MessagePort` or `ArrayBuffer`:

```js
const channel = new MessageChannel();

partnerWindow.postMessage(
  { type: "CONNECT" },
  PARTNER_ORIGIN,
  [channel.port2],
);

channel.port1.onmessage = (event) => {
  handleChannelMessage(event.data);
};
```

Transferables can be more efficient when passing large data or setting up a private channel. However:

- Transfer does not authenticate the peer.
- `MessagePort` still requires protocol and schema validation.
- A transferred `ArrayBuffer` becomes detached on the sending side.
- Do not transfer credentials or sensitive data without first verifying the recipient.

## 13. Handshake and Protocol State

Do not send sensitive messages immediately when an iframe is created if you do not yet know whether the target document is ready and at the right version. You can design a handshake:

```mermaid
sequenceDiagram
    participant P as Parent
    participant F as Iframe
    P->>F: postMessage(INIT, exact targetOrigin)
    F->>P: postMessage(READY, exact parent origin)
    P->>P: Validate origin, source, schema, version
    P->>F: postMessage(CONFIG, exact targetOrigin)
    F->>F: Validate parent origin/source and config schema
    F->>P: postMessage(ACK, exact parent origin)
```

A handshake can include:

- Protocol version.
- Nonce/correlation ID to match requests with responses.
- Initialization state and timeouts.
- Allowed message type list.
- Source/origin confirmation in each direction.

A correlation ID helps match responses with requests, but it is not an authentication secret. Do not use a predictable value as proof of identity. If a capability token is needed, restrict its scope, lifetime, and usage; do not send it via a wildcard to a context that can navigate.

## 14. MessageChannel: Creating a Private Communication Channel

After verifying the right iframe or popup, an application can create a `MessageChannel` and transfer one port to the other side:

```js
const channel = new MessageChannel();
const frame = document.querySelector("#partner");

channel.port1.onmessage = (event) => {
  const data = event.data;
  if (!data || data.type !== "STATUS") return;
  if (typeof data.value !== "string") return;
  updateStatus(data.value);
};

frame.contentWindow.postMessage(
  { type: "CONNECT", version: 1 },
  "https://widget.partner.example",
  [channel.port2],
);
```

`MessageChannel` creates a private two-way channel over ports, avoiding a global message listener for every message after connection. However, the initial port transfer must still be sent to the exact window using a specific `targetOrigin` and a verified handshake.

A port is a capability: whoever holds the port can send messages over that channel. Do not transfer a port to an unidentified document, do not share ports with untrusted scripts, and close ports when the session ends:

```js
channel.port1.close();
```

## 15. Opaque Origins and Sandboxed Iframes

An iframe with a `sandbox` attribute but without `allow-same-origin` typically receives an opaque origin. When sending messages to such a context, a specific HTTP(S) origin cannot be used as `targetOrigin`. Message events may carry `event.origin` as `"null"`.

Example sandboxed iframe:

```html
<iframe
  id="isolated-widget"
  src="https://widget.partner.example/"
  sandbox="allow-scripts"
  title="Isolated widget"
></iframe>
```

In this configuration, scripts can run, but the document is placed in an opaque origin by the sandbox. If the protocol requires communication:

- Use a wildcard only when an origin truly cannot be specified.
- Do not send secrets in the very first message.
- Check `event.source` matches the expected iframe and verify handshake state.
- Keep the iframe URL fixed, restrict navigation, and grant only necessary sandbox tokens.
- A `MessagePort` can be transferred after verifying the initialization channel; the port must also be treated as a sensitive capability.
- If login credentials or account data need to be exchanged, consider a dedicated HTTPS origin instead of an opaque origin.

Do not accept all events with `event.origin === "null"`. The string `"null"` does not uniquely identify a page or a trusted sender.

## 16. Navigation, Redirects, and Window Identity

`targetOrigin` binds the origin at delivery time, but does not bind a path or a specific application on that origin. If an origin hosts multiple applications or has unvalidated redirects, evaluate:

- Does the host serve user-supplied or other-tenant content?
- Could a route redirect to an untrusted page on the same origin?
- Could the window navigate to another application on the same origin?
- Can a dedicated origin be used for the widget or auth callback?
- Should session/transaction state be verified via the server rather than trusting client messages?

If opening a popup with a dynamic URL, validate the destination before opening. After the popup navigates, continue using a specific `targetOrigin` for every message. Do not rely on client-side path checks as the sole proof that the current document is the right application.

## 17. Complete Example: Parent and Partner Widget

Parent page:

```html
<iframe
  id="widget"
  src="https://widget.partner.example/embed"
  title="Partner widget"
></iframe>
```

```js
const frame = document.querySelector("#widget");
const WIDGET_ORIGIN = "https://widget.partner.example";
let initialized = false;

window.addEventListener("message", (event) => {
  if (event.origin !== WIDGET_ORIGIN) return;
  if (event.source !== frame.contentWindow) return;
  if (!event.data || typeof event.data !== "object") return;

  if (event.data.type === "READY" && event.data.version === 1) {
    if (initialized) return;
    initialized = true;

    frame.contentWindow.postMessage(
      { type: "CONFIG", version: 1, locale: "vi" },
      WIDGET_ORIGIN,
    );
    return;
  }

  if (event.data.type === "STATUS" && typeof event.data.value === "string") {
    document.querySelector("#widget-status").textContent =
      event.data.value.slice(0, 100);
  }
});
```

Partner widget:

```js
const PARENT_ORIGIN = "https://shop.example.com";

window.addEventListener("message", (event) => {
  if (event.origin !== PARENT_ORIGIN) return;
  if (event.source !== window.parent) return;
  if (!event.data || typeof event.data !== "object") return;
  if (event.data.type !== "CONFIG" || event.data.version !== 1) return;
  if (event.data.locale !== "vi" && event.data.locale !== "en") return;

  setLocale(event.data.locale);
});

window.parent.postMessage(
  { type: "READY", version: 1 },
  PARENT_ORIGIN,
);
```

This is a minimal protocol example. Production applications must manage timeouts, errors, multiple initializations, per-environment origins, per-message permissions, and server-side checks for sensitive actions.

## 18. Testing targetOrigin with DevTools

Practice on two lab origins you control, for example `https://parent.example.test` and `https://child.example.test`. Do not send real tokens or user data.

### Step 1 — Send a Message with the Correct Origin

The parent page retrieves `iframe.contentWindow` and sends a benign message with the exact `targetOrigin`. The child page logs `event.origin`, `event.source`, and payload contents.

Expected: the message is delivered when the iframe is on the specified origin.

### Step 2 — Try a Wrong Origin

Send a message with a `targetOrigin` using the wrong scheme or port. Observe that the child page does not receive the message.

### Step 3 — Navigate the Iframe Before Message Delivery

In the lab, send a message to the iframe and then navigate it to another origin before the message is delivered. With a specific `targetOrigin`, the browser does not deliver the message to the document on the new origin.

### Step 4 — Compare Wildcard

Repeat the experiment using `"*"` with a non-sensitive mock payload. Observe that the message can still be delivered after the iframe navigates. Do not test with real tokens or sensitive information.

### Step 5 — Check the Receiving Side

Send messages from another origin and from a different iframe. Verify that the listener rejects them when `event.origin` or `event.source` does not match.

### Step 6 — Check Payloads

Send messages with missing fields, wrong versions, invalid enums, or overly long strings. The receiver must reject them without invoking HTML sinks, executing code, or altering business state.

## 19. Common Mistakes

| Mistake | Risk | Fix |
| --- | --- | --- |
| Using `"*"` for tokens or account data | Message may reach another document after navigation | Use a specific `targetOrigin` and send minimal data |
| Using a full URL with path as `targetOrigin` | Confuses URL with origin; checks do not match by path | Parse URL and use `url.origin` |
| Checking only `targetOrigin` on the sender | Does not verify who the message came from | Receiver checks `event.origin` and `event.source` |
| Checking only `event.origin` | Another window of the same origin can send messages | Also check `event.source` and protocol state |
| Matching hostname by suffix | Accepts spoofed hostnames or unexpected origins | Compare exact origins |
| Trusting `event.origin === "null"` | Multiple different opaque origins serialize to null | Use dedicated design, source check, and limited capabilities |
| Treating structured clone as validation | Payload may violate schema or business limits | Validate type, version, fields, size, and state |
| Using `innerHTML` with `event.data` | Message can cause DOM XSS | Use `textContent` or an appropriate sanitizer |
| Sending messages as soon as the iframe is created | Document may not be ready or in the right state | Design handshake and timeouts |
| Trusting payment/login confirmation messages | Client messages can be spoofed or replayed | Verify transactions on the server using standard protocols |
| Transferring a MessagePort without verifying the peer | Port becomes a capability handed to the wrong document | Verify origin/source before transferring port |

## 20. postMessage targetOrigin Security Checklist

- Use an exact `targetOrigin` including scheme, host, and port.
- Use `new URL(...).origin` when normalizing configured URLs.
- Do not use wildcard for messages containing sensitive data or capabilities.
- Use wildcard for opaque origins only when no better option exists; restrict payload and navigation.
- Distinguish `targetOrigin` from `event.origin` and `event.source`.
- Receivers verify exact origin, expected source, and protocol state.
- Validate payload schema, version, message type, length, and enums.
- Do not use message payloads directly in `eval`, `innerHTML`, URL, or CSS sinks.
- Include handshake/timeout and correlation ID when async flows need request-response matching.
- Use `MessageChannel` when a private channel is needed, but verify the peer before transferring the port.
- Do not treat messages as the sole proof of login, payment, or permission changes; verify on the server.
- Test navigation races, wrong schemes/ports, nested iframes, popups, and target browsers.

## 21. Self-Check Questions

1. What does `targetOrigin` control at the time the browser delivers a message?
2. What components make up an origin, and why is path not part of an origin?
3. How does `targetOrigin` differ from `event.origin` and `event.source`?
4. Why can a wildcard leak a message when a popup or iframe navigates?
5. When does an opaque origin prevent an application from specifying an exact `targetOrigin`?
6. Why does `event.origin` equal to `"null"` not identify a trusted sender?
7. Why does a receiver need to check both origin and source?
8. What data transfer problem does structured clone solve, and what checks does it not replace?
9. How does `MessageChannel` help, and why is a port still a capability?
10. Why can't a "login complete" or "payment success" message replace server-side verification?

**Key Takeaway:** `targetOrigin` is a sender-side origin filter: the browser delivers a message only if the receiving window has the exact scheme, host, and port at delivery time. It does not authenticate the sender; the receiving side still must check `event.origin`, `event.source`, and the payload schema. Use a specific origin instead of a wildcard, especially when sending sensitive data; for opaque origins, limit data, control navigation, and design a dedicated handshake. Never use `postMessage` as the sole proof of permissions or transaction status.
