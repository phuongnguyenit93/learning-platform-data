# MessageEvent origin: Verifying Cross-Origin Message Sources

## 1. Why Must MessageEvent.origin Be Checked?

Web pages often need to exchange data between different browsing contexts: a main page with a payment iframe, a login window opened via `window.open()`, a partner widget, or frames within a multi-origin application. Browsers provide `window.postMessage()` so these contexts can send messages to each other without relaxing the Same-Origin Policy.

When receiving a message, the listener receives a `MessageEvent` object. The **`event.origin`** property indicates the origin of the sending context at the time the message was sent. The application uses this information to decide whether to trust the sending source.

If all messages are accepted without checking the origin, an untrusted page can send forged data, trigger operations, or alter UI state. For example, an attacker could open a window to the application and send a spoofed "payment completed" message, or embed the application page in an iframe and attempt to send commands to the parent page.

`event.origin` is an important signal, but it is not the only proof. Applications typically also need to check `event.source`, validate the structure of `event.data`, check communication session state, and enforce action authorization on the server.

In the browser security module, `MessageEvent.origin` ties directly to origin, SOP, iframes, popups, clickjacking, XSS, and boundaries between the application and external widgets. This lesson focuses on properly verifying the source before processing received data.

After this lesson, you can:

- Explain `event.origin`, `event.source`, `event.data`, and `event.ports`.
- Check origin accurately by scheme, host, and port.
- Combine origin verification with the expected window/iframe identity.
- Handle opaque origins with the string value `"null"`.
- Validate schema and message type before performing actions.
- Use exact `targetOrigin` when sending and design secure `MessageChannel` channels.
- Test spoofed messages and navigation in DevTools.

## 2. How Do postMessage and MessageEvent Work?

One window can send a message to another window using `postMessage()`:

```javascript
// Sending page
const targetWindow = window.opener;

targetWindow.postMessage(
  { type: "HELLO", version: 1 },
  "https://app.example.com"
);
```

The receiving page registers a listener:

```javascript
window.addEventListener("message", event => {
  console.log(event.origin);
  console.log(event.source);
  console.log(event.data);
});
```

When a message arrives, the browser creates a `MessageEvent`. For `window.postMessage()`, the key properties include:

| Property | Meaning |
| --- | --- |
| `origin` | Origin of the sending context at the time `postMessage()` was called, serialized as a string. |
| `source` | Reference to the sending context, usually a `WindowProxy` for window messaging. |
| `data` | Data sent, passed through the structured clone algorithm. |
| `ports` | List of `MessagePort` objects transferred along with the message, if any. |
| `lastEventId` | Message ID in certain message event types such as Server-Sent Events; typically not data needed for window `postMessage()`. |

Do not confuse `event.origin` with the receiving page's URL. `event.origin` describes the sender, whereas `location.origin` describes the origin of the current page.

## 3. What Components Make Up an Origin?

An origin is defined by three components:

- Scheme: for example `https` or `http`.
- Host: domain name or host address.
- Port: effective port of the connection.

Examples:

| Origin | Same as `https://app.example.com`? | Reason |
| --- | --- | --- |
| `https://app.example.com` | Yes | Same scheme, host, and effective port. |
| `http://app.example.com` | No | Different scheme. |
| `https://api.example.com` | No | Different host. |
| `https://app.example.com:8443` | No | Different port. |
| `https://app.example.com.attacker.test` | No | Actual host is different. |

Default ports are usually normalized when serializing an origin: HTTPS uses port 443 and HTTP uses port 80. Therefore, `event.origin` usually omits `:443` or `:80` when those are the default ports.

Compare against the configured canonical origin:

```javascript
const TRUSTED_ORIGIN = "https://app.example.com";

window.addEventListener("message", event => {
  if (event.origin !== TRUSTED_ORIGIN) {
    return;
  }

  // Continue processing only after an exact origin match.
});
```

Exact string comparison avoids bugs like `includes("example.com")` or `endsWith("example.com")`, which can accept spoofed hostnames such as `app.example.com.attacker.test` or `notexample.com`.

### 3.1 Origin Is Different from Site

Origin and site are two distinct concepts. `https://portal.example.com` and `https://app.example.com` have different origins because their hostnames differ, even though they may be same-site. `event.origin` must be compared as a full origin; do not use the same-site concept to replace an origin allowlist.

### 3.2 Do Not Construct Origins via String Concatenation

Do not extract a hostname from message data and concatenate it into a trusted origin. Compare `event.origin` against a fixed origin allowlist. If an allowlist must be built dynamically from configuration, parse the URL at configuration time, check scheme/host/port, and store the normalized origin form.

## 4. Check Origin Before Reading and Processing Data

Example of a widget iframe allowed to send messages to the parent page:

```javascript
const WIDGET_ORIGIN = "https://widget.example";
const widgetFrame = document.querySelector("#payment-widget");

window.addEventListener("message", event => {
  if (event.origin !== WIDGET_ORIGIN) {
    return;
  }

  if (event.source !== widgetFrame.contentWindow) {
    return;
  }

  // Continue verifying event.data before processing.
});
```

The two conditions serve different roles:

1. `event.origin` verifies the origin of the document sending the message.
2. `event.source` verifies that the message comes from the exact browsing context the application expects.

Checking only origin may not be enough if multiple windows with the same origin are allowed to send messages. Checking only source is also insufficient because the same `WindowProxy` can navigate to a document of a different origin.

### 4.1 Why Does event.source Matter?

Suppose an application has two iframes both loading content from `https://widget.example`. Both have a valid origin, but only one iframe is allowed to drive the current payment flow. Checking `event.origin` confirms both come from a trusted host; checking `event.source === expectedFrame.contentWindow` restricts messages to the right iframe.

`event.source` in window messaging is typically a `WindowProxy`, representing a browsing context. This reference can persist across window navigation. Therefore, always combine source identity with origin verification on every message.

### 4.2 Check Both Before Side Effects

Do not update payment status, user permissions, login session, or sensitive data before completing source and data checks. A listener should follow this order:

1. Check exact origin.
2. Check expected source context.
3. Check the type and schema of `event.data`.
4. Check current protocol state, such as nonce or request ID.
5. Check server-side business permissions if the action affects data.
6. Only then update the UI or perform the action.

`postMessage` is not a CSRF defense. If the server-side operation uses cookie authentication, the state-changing endpoint still needs a CSRF token or appropriate CSRF protection, along with authorization. A message arriving from an allowed origin only verifies the message's source in the browser protocol; it does not by itself prove the user consented to the business action.

## 5. Opaque Origins and the "null" Value

Not every document has a regular scheme/host/port origin. Some contexts have an **opaque origin**, such as `data:` documents or sandboxed iframes without the `allow-same-origin` permission.

In some of those cases, `event.origin` is serialized to the string:

```text
null
```

This is the string `"null"`, not JavaScript `null`. It does not identify a specific website, and many different opaque-origin documents share the exact same `"null"` representation.

Do not write logic like:

```javascript
// Wrong: accepts any message with an opaque origin.
if (event.origin === "null") {
  processMessage(event.data);
}
```

This condition does not verify a specific sender. If the application receives messages from an opaque-origin iframe due to sandbox requirements, a dedicated capability design is required, providing only minimal data and never sending secrets based solely on the `"null"` string.

### 5.1 Sandbox Iframe

Example:

```html
<iframe
  src="https://untrusted.example/content"
  sandbox="allow-scripts">
</iframe>
```

Without `allow-same-origin`, the iframe content is placed in an opaque origin. Messages from this frame may have `event.origin === "null"`. Adding `allow-same-origin` changes the origin model of the embedded content; do not add this flag just to make origin checks simpler.

If communicating with an opaque-origin frame is unavoidable:

- Identify the frame with `event.source` when possible.
- Use a handshake with a random, single-use, short-lived nonce.
- Do not send login tokens, cookies, or secret data via `targetOrigin: "*"`.
- Grant only a `MessagePort` with a narrow set of actions after verifying the initialization step.
- Treat all data from the frame as untrusted input and validate its schema.

Opaque origin should not be treated as a general allowlisted origin.

## 6. targetOrigin When Sending Messages

`postMessage()` takes a `targetOrigin` parameter to restrict which target document may receive the message:

```javascript
otherWindow.postMessage(
  { type: "ACCOUNT_READY", version: 1 },
  "https://portal.example.com"
);
```

The browser delivers the message only if the target document's origin matches `targetOrigin` at delivery time. If the target window navigated to another origin, the message will not be delivered to the new document.

Do not use a wildcard when sending sensitive data:

```javascript
// Risk: the message can be received by a document of a different origin
// if the browsing context navigates before the message is delivered.
otherWindow.postMessage(
  { type: "SESSION_TOKEN", token: secretToken },
  "*"
);
```

Prefer an exact origin:

```javascript
otherWindow.postMessage(
  { type: "WIDGET_INIT", requestId: "req-123" },
  "https://widget.example"
);
```

`targetOrigin` protects the sender from accidentally delivering data to a document that navigated to a different origin. `event.origin` protects the receiver from processing messages from an untrusted origin. The two checks complement each other.

### 6.1 When Might a Wildcard Be Needed?

`targetOrigin: "*"` is sometimes used when the target has an opaque origin because that origin cannot be specified as a regular origin tuple. This is a case requiring dedicated design: do not send secrets, verify the source context, use a capability handshake, and send only minimal data. Do not use a wildcard simply because the target window's origin is not yet known.

## 7. Validating the Schema of event.data

Even when origin and source are valid, message data can still be malformed or contain unexpected values. Origin verifies where it was sent from, not the meaning or validity of the payload.

Example message expected by the application:

```javascript
{
  type: "PAYMENT_STATUS",
  version: 1,
  requestId: "req-123",
  status: "completed"
}
```

It can be validated explicitly:

```javascript
function isPaymentStatusMessage(data) {
  if (data === null || typeof data !== "object" || Array.isArray(data)) {
    return false;
  }

  return data.type === "PAYMENT_STATUS"
    && data.version === 1
    && typeof data.requestId === "string"
    && data.requestId.length > 0
    && data.requestId.length <= 100
    && (data.status === "completed" || data.status === "failed");
}
```

Listener:

```javascript
const WIDGET_ORIGIN = "https://widget.example";
const widgetFrame = document.querySelector("#payment-widget");

window.addEventListener("message", event => {
  if (event.origin !== WIDGET_ORIGIN) return;
  if (event.source !== widgetFrame.contentWindow) return;
  if (!isPaymentStatusMessage(event.data)) return;

  updatePaymentStatus(event.data.status);
});
```

This is an example of client-side schema validation. For actual payments, a `"completed"` message must not be treated as final proof that the transaction has been paid. The server must verify the transaction status from an authoritative source; the message should only be used to synchronize the UI.

### 7.1 Accept Only Defined Message Types

Avoid accepting any object and invoking an arbitrary function or property:

```javascript
// Insecure: the message controls an arbitrary action name.
window.addEventListener("message", event => {
  handlers[event.data.action](event.data.payload);
});
```

Use a message type allowlist and explicit dispatch:

```javascript
const handlers = {
  "WIDGET_READY": handleWidgetReady,
  "PAYMENT_STATUS": handlePaymentStatus
};

window.addEventListener("message", event => {
  if (event.origin !== "https://widget.example") return;
  if (event.source !== widgetFrame.contentWindow) return;

  const data = event.data;
  if (!data || typeof data !== "object" || Array.isArray(data)) return;
  if (typeof data.type !== "string") return;

  const handler = handlers[data.type];
  if (!handler) return;
  if (!isValidMessage(data)) return;

  handler(data);
});
```

In a real implementation, `isValidMessage()` should validate a separate schema for each `type`, limit string/array sizes, and reject extraneous fields if the protocol requires a strict schema.

### 7.2 Structured Clone Is Not a Security Check

`postMessage()` transfers data using the structured clone algorithm. It supports many data types such as `object`, `array`, `Date`, `Map`, `Set`, `ArrayBuffer`, and several other structured types. Functions, DOM nodes, and certain special objects cannot be cloned in the normal way.

Structured clone transfers data between contexts without sharing ordinary object references directly, but it does not guarantee the data is business-valid. Validate type, range, length, enum, and protocol state just like any other input.

## 8. Complete Example: Parent Page and Widget Iframe

Suppose:

- Parent page: `https://shop.example.com`.
- Widget: `https://widget.example.net`.
- Parent page accepts messages only from the iframe widget it created.

HTML:

```html
<iframe
  id="payment-widget"
  src="https://widget.example.net/checkout"
  title="Payment widget">
</iframe>
```

Parent-side JavaScript:

```javascript
const WIDGET_ORIGIN = "https://widget.example.net";
const frame = document.querySelector("#payment-widget");

function isReadyMessage(data) {
  return data !== null
    && typeof data === "object"
    && !Array.isArray(data)
    && data.type === "WIDGET_READY"
    && data.version === 1;
}

function isStatusMessage(data) {
  return data !== null
    && typeof data === "object"
    && !Array.isArray(data)
    && data.type === "PAYMENT_STATUS"
    && data.version === 1
    && typeof data.requestId === "string"
    && data.requestId.length <= 100
    && ["completed", "failed"].includes(data.status);
}

window.addEventListener("message", event => {
  if (event.origin !== WIDGET_ORIGIN) return;
  if (event.source !== frame.contentWindow) return;

  if (isReadyMessage(event.data)) {
    frame.contentWindow.postMessage(
      { type: "PARENT_INIT", version: 1 },
      WIDGET_ORIGIN
    );
    return;
  }

  if (isStatusMessage(event.data)) {
    // Only update display status.
    // The server remains the final source of transaction confirmation.
    showPaymentStatus(event.data.status);
  }
});
```

Widget side:

```javascript
const PARENT_ORIGIN = "https://shop.example.com";

window.parent.postMessage(
  { type: "WIDGET_READY", version: 1 },
  PARENT_ORIGIN
);

window.addEventListener("message", event => {
  if (event.origin !== PARENT_ORIGIN) return;
  if (event.source !== window.parent) return;

  if (
    event.data
    && event.data.type === "PARENT_INIT"
    && event.data.version === 1
  ) {
    initializeWidget();
  }
});
```

This example checks origin and source on both sides while using a specific `targetOrigin`. In a production product, add a request ID/nonce to correlate messages with the right checkout session and verify the transaction on the backend.

## 9. Navigation and When event.origin Is Determined

An important detail: `event.origin` reflects the sender's origin **at the time `postMessage()` was called**. It is not a guarantee that the sending window is still on that origin when the message is processed.

Example:

1. A window at `https://trusted.example` calls `postMessage()`.
2. Immediately afterward, that window navigates to another page.
3. The sent message may still arrive at the receiver; `event.origin` describes the origin at send time.

Because `event.source` is a browsing context reference rather than an immutable snapshot of a document, check the origin on every message. If the application needs to bind a message to a specific session, use an unpredictable, time-limited, single-use nonce or request ID.

### 9.1 Do Not Trust Messages Just Because the Initial Popup Was Trusted

`window.open()` returns a reference to a browsing context. The popup can navigate after being opened. Therefore, do not only check that the message came from `window.opener` or a stored popup; still check exact `event.origin` and schema.

Similarly, an iframe's `contentWindow` can keep its identity across navigation. `event.source === iframe.contentWindow` is a useful condition, but it must be combined with origin verification.

## 10. MessageChannel and Transferring Communication Authority

For multi-message two-way communication, you can create a `MessageChannel` and transfer one `MessagePort` to a verified frame. The port creates a private channel, avoiding having every module listen on the shared `window` message event.

Parent-side example:

```javascript
const WIDGET_ORIGIN = "https://widget.example.net";
const frame = document.querySelector("#payment-widget");
const channel = new MessageChannel();

channel.port1.addEventListener("message", event => {
  const data = event.data;
  if (!isWidgetEvent(data)) return;
  handleWidgetEvent(data);
});

channel.port1.start();

frame.addEventListener("load", () => {
  frame.contentWindow.postMessage(
    { type: "CONNECT", version: 1 },
    WIDGET_ORIGIN,
    [channel.port2]
  );
});
```

Widget receiving the transferred port:

```javascript
window.addEventListener("message", event => {
  if (event.origin !== "https://shop.example.com") return;
  if (event.source !== window.parent) return;
  if (!isConnectMessage(event.data)) return;

  const port = event.ports[0];
  if (!port) return;

  port.addEventListener("message", handleParentCommand);
  port.start();
  port.postMessage({ type: "CONNECTED", version: 1 });
});
```

This is a protocol outline; you must handle iframe reloads and issuing a new port, closing old ports, handshake timeouts, schema validation, and avoiding inadvertently issuing multiple channels. A `MessagePort` is a capability: whoever holds the port can send messages over that channel. Only transfer the port after verifying origin, source, and handshake.

`MessageChannel` does not automatically authenticate the sender and does not replace schema validation. After a port has been issued, every message on the port remains input that must be validated.

## 11. Common Security Mistakes

| Mistake | Why It Is Dangerous | Fix |
| --- | --- | --- |
| Not checking `event.origin` | Untrusted pages can send spoofed messages. | Compare exact origin against an allowlist. |
| Checking hostname only with `includes()` | May accept spoofed hostnames or unexpected schemes/ports. | Compare the full origin. |
| Accepting `"null"` as a trusted origin | Many different opaque origins serialize to this same string. | Use a dedicated capability design, check source, and limit data. |
| Checking only origin | Multiple windows with the same origin can send messages. | Also check `event.source`. |
| Checking only source | A browsing context can navigate to a different-origin document. | Check `event.origin` on every message. |
| Sending secrets with `targetOrigin: "*"` | Target window may navigate before the message is delivered. | Use exact target origin; do not send secrets to opaque contexts. |
| Trusting all `event.data` from a valid origin | Payload may violate schema or exceed limits. | Validate type, schema, length, enum, and state. |
| Using a message to confirm payment | Client can spoof status or widget may have bugs. | Server verifies the transaction from an authoritative source. |
| Using arbitrary message types to invoke handlers | Attackers can trigger unintended actions. | Allowlist types and dispatch explicitly. |
| Not handling navigation/reload | Old messages or old ports may bind to a new session. | Use nonce, request ID, timeout, and explicit lifecycle handling. |
| Assuming MessageChannel is safe by default | A port is a capability that can be mis-transferred or leaked. | Transfer only after handshake and validate every payload. |

## 12. Testing MessageEvent origin

Perform this in a lab environment you control, with two separate origins:

- Parent page: `http://localhost:3000`.
- Test widget page: `http://localhost:4000`.
- Untrusted page: `http://localhost:5000`.

Different ports create different origins, even though they may be same-site. The goal is to observe the values of `event.origin`, `event.source`, and the listener rejecting unexpected messages.

### 12.1 Register a Validating Listener

On the parent page:

```javascript
const expectedOrigin = "http://localhost:4000";
const frame = document.querySelector("#widget");

window.addEventListener("message", event => {
  console.log({
    origin: event.origin,
    sourceMatches: event.source === frame.contentWindow,
    data: event.data
  });

  if (event.origin !== expectedOrigin) return;
  if (event.source !== frame.contentWindow) return;
  if (!event.data || event.data.type !== "LAB_READY") return;

  console.log("Accepted widget message");
});
```

### 12.2 Send a Message from the Valid Widget

On the widget page:

```javascript
window.parent.postMessage(
  { type: "LAB_READY", version: 1 },
  "http://localhost:3000"
);
```

The parent page must log the expected origin and source, and only then accept the message according to the schema.

### 12.3 Send a Message from Another Origin

On the untrusted page:

```javascript
window.parent.postMessage(
  { type: "LAB_READY", version: 1 },
  "http://localhost:3000"
);
```

The parent page may receive the event, but `event.origin` is `http://localhost:5000` and it must ignore it. The fact that the browser allows sending a message does not mean the listener has to trust it.

### 12.4 Test a Mismatched targetOrigin

From the widget, send a message with a non-matching target origin:

```javascript
window.parent.postMessage(
  { type: "SHOULD_NOT_ARRIVE" },
  "https://wrong.example"
);
```

The message is not delivered to the target document if the target's origin does not match the target origin at delivery time.

### 12.5 Observe in DevTools

1. Open DevTools -> Console on the parent page.
2. Log `event.origin`, `event.source`, and `event.data`.
3. Send messages sequentially from the widget and the untrusted page.
4. Confirm messages from the other origin are ignored.
5. Try reloading or navigating the iframe and observe source/origin.
6. Send a malformed-schema payload and confirm there are no side effects.

Do not log access tokens, session IDs, or real personal data.

## 13. Secure Message Protocol Design Process

1. **List contexts:** identify which parent page, iframes, popups, workers, or services need to communicate.
2. **Define origins:** specify scheme, host, and port for each side; do not use wildcard domains.
3. **Identify sources:** store expected iframe/popup references and compare `event.source`.
4. **Define message schemas:** each message has `type`, `version`, request ID, and required fields.
5. **Restrict permissions:** allow only necessary actions; do not let messages invoke arbitrary APIs or handlers.
6. **Choose targetOrigin:** send to exact origins, avoiding `*` for sensitive data.
7. **Handle lifecycle:** include handshake, timeout, nonce, and port revocation when frames reload/navigate.
8. **Verify on the server:** every business-impacting action must still be authenticated/authorized on the backend.
9. **Test negative cases:** wrong origin, wrong source, `"null"`, malformed schema payload, duplicate messages, and navigation.

## 14. Security Checklist

- [ ] Listener checks `event.origin` using exact comparison.
- [ ] Listener checks `event.source` matches the expected iframe/popup.
- [ ] Does not accept the `"null"` string as a general allowlisted origin.
- [ ] Every message has a defined `type` and schema.
- [ ] Limits string length, array size, and message count.
- [ ] Does not execute strings from messages via `eval`, `Function`, or HTML sinks.
- [ ] Payment/permission status messages are verified on the server.
- [ ] Sender uses a specific `targetOrigin` whenever possible.
- [ ] Does not send secrets using a wildcard target origin.
- [ ] Handshake includes a nonce/request ID when session binding is needed.
- [ ] `MessagePort` is transferred only after verifying the recipient.
- [ ] Tested messages from unknown origins and iframe/popup navigation cases.
- [ ] Logs do not contain tokens or sensitive data.

## 15. Self-Check Questions

1. Does `event.origin` describe the sender's origin or the receiver's origin?
2. Why is it necessary to check `event.source` in addition to `event.origin`?
3. At what point in time is `event.origin` determined?
4. How does origin differ from site? Why shouldn't same-site be used instead of an origin allowlist?
5. Why does the value `"null"` not represent a specific origin?
6. How does `targetOrigin` protect the sending side?
7. Why does a valid origin not prove `event.data` matches the schema?
8. Does structured clone make a payload trustworthy?
9. What capability does `MessageChannel` create and what checks are needed before transferring a port?
10. Why is a `"PAYMENT_STATUS: completed"` message insufficient to confirm a transaction on the backend?

## 16. Summary

`MessageEvent.origin` indicates the origin of the context that sent the message at the time `postMessage()` was called. Compare scheme, host, and port strictly against an allowlist, and check `event.source` to confirm the exact iframe or popup. Do not accept the string `"null"` as a generally trusted origin because it can represent many opaque origins.

After verifying the source, continue checking schema, message type, request ID, and protocol state before performing any side effects. Senders should set a specific `targetOrigin` to avoid delivering data to a document that navigated to another origin. `MessageChannel` can create a private channel, but a port is a capability that must be issued in a controlled manner. For sensitive operations, the server remains the final authority for authentication and authorization. Test both valid and invalid origin/source cases, invalid payloads, opaque origins, and navigation to keep the communication boundary between browsing contexts secure.
