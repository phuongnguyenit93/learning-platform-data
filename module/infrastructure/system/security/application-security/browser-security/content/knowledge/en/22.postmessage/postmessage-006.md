# Wildcard targetOrigin: Risks and Using postMessage Safely

## 1. What Is targetOrigin?

The `window.postMessage()` API allows two browsing contexts to exchange data even when they belong to different origins. When sending a message, the sender specifies **targetOrigin** so the browser verifies the receiving document's origin before delivering the message.

Example:

~~~js
const frame = document.querySelector("#widget-frame");

frame.contentWindow.postMessage(
  { type: "theme-change", theme: "dark" },
  "https://widget.example.test"
);
~~~

The second parameter is `targetOrigin`. The browser delivers the message only if the origin of the document currently occupying the target browsing context matches the specified origin at delivery time. If it does not match, the message is discarded.

Some code uses the wildcard character:

~~~js
frame.contentWindow.postMessage(
  { type: "theme-change", theme: "dark" },
  "*"
);
~~~

The `*` character means **do not restrict the origin of the receiving document inside the target browsing context**. The message can be delivered to whatever document is currently occupying that context, regardless of its origin. This is a risk if the context can navigate to an untrusted page before the message is delivered.

Wildcard is not a broadcast to all tabs or all iframes. It still sends to a specific `Window`/`WindowProxy` object; `*` only skips the origin restriction on the document currently in that context.

This lesson belongs to the **postMessage** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. The module studies security boundaries between the browser, origins, cookies, and web applications; this lesson focuses on sending cross-origin messages, how `targetOrigin` protects recipients, risks of using wildcards, opaque origin cases, and verifying messages on the receiving side.

### Learning Objectives

After this lesson, learners can:

1. Explain the role of `targetOrigin` in `window.postMessage`.
2. Distinguish wildcard `*` from a specific origin and understand when the browser checks the target.
3. Describe the risk when a `WindowProxy` persists across iframe or popup navigation.
4. Write exact `targetOrigin` values by scheme, host, and port.
5. Distinguish `targetOrigin` on the sending side from `event.origin` and `event.source` on the receiving side.
6. Identify opaque origin scenarios where a specific target origin cannot be specified.
7. Build handshakes, validate schemas, and use `MessageChannel` appropriately.
8. Know when wildcard is acceptable and what data must never be sent with it.
9. Verify behavior using two test origins and DevTools.

## 2. What Problem Does postMessage Solve?

The Same-Origin Policy (SOP) prevents JavaScript from one origin from arbitrarily reading the DOM and data of another origin. However, applications often need intentional integration between parent and child, for example:

- A portal embedding a reporting widget.
- A main page communicating with a payment iframe.
- A login popup sending results back to the page that opened it.
- An application embedding video or maps needing to receive configuration.
- Micro-frontends running on separate origins.
- A host page sending language or theme settings to embedded content.

`postMessage` provides a messaging channel across origin boundaries without granting direct DOM read access.

Example of a parent sending configuration to a child:

~~~js
const child = document.querySelector("#child-frame");

child.contentWindow.postMessage(
  {
    type: "initialize",
    locale: "vi",
    theme: "light"
  },
  "https://widget.example.test"
);
~~~

Child receives:

~~~js
window.addEventListener("message", (event) => {
  if (event.origin !== "https://portal.example.test") return;
  if (event.source !== window.parent) return;

  if (event.data?.type === "initialize") {
    initializeWidget(event.data);
  }
});
~~~

These are two distinct layers of verification:

- `targetOrigin` on the sending side restricts the **receiving document**.
- `event.origin` and `event.source` on the receiving side check the **sending source**.

Neither layer replaces the other.

## 3. When Does the Browser Check targetOrigin?

When `postMessage` is called, the browser creates the message and queues delivery in the target browsing context's queue. When the message is dispatched, the browser compares the current origin of the receiving document against `targetOrigin`.

If the origins do not match, the message is not delivered. This is especially important because an iframe or popup can navigate after the sender has obtained a reference to it.

Example sequence:

1. Parent retrieves `frame.contentWindow` while the iframe is displaying `widget.example.test`.
2. Parent prepares to send a message.
3. Iframe navigates to `attacker.example.test`.
4. The message is dispatched after navigation completes.
5. With `targetOrigin` `*`, the new document can still receive the message.
6. With `targetOrigin` `https://widget.example.test`, the message is not delivered to the document at `attacker.example.test`.

This is why wildcard should not be used when the target origin is known.

### 3.1. WindowProxy Can Persist Across Navigation

The `contentWindow` property returns a reference representing the iframe's browsing context. Browsers use `WindowProxy` to represent a window across navigations. When the internal document changes, the `WindowProxy` reference held by the parent can still represent that same browsing context.

Therefore:

~~~js
const target = frame.contentWindow;
~~~

does not mean the document occupying the frame at every later point in time is still the initial document.

Distinguish clearly:

- **WindowProxy:** reference to the browsing context.
- **Current Document:** the document currently loaded in that context.
- **Current Origin:** the origin of the document currently occupying the context.
- **targetOrigin:** the condition the browser uses to decide whether to deliver the message to that document.

### 3.2. Wildcard Removes the Recipient Check

If using:

~~~js
target.postMessage({ type: "session-ready" }, "*");
~~~

the browser does not check the receiving document's origin. If the context navigates to another page, that page can receive the data when the message is delivered.

Even if the message was originally intended only for a legitimate widget, wildcard removes the guarantee that only the intended widget origin receives the message.

## 4. Security Risks of Wildcard targetOrigin

There are two main risk categories: **data disclosure** and **control flow subversion**.

### 4.1. Data Disclosure

If a message contains sensitive information, an unintended page can receive it:

- Access tokens, refresh tokens, or session identifiers.
- Profile data or payment details.
- Internal report contents.
- Verification codes or account recovery data.
- Private user configuration details.
- Capability tokens used to call APIs or manipulate resources.

Never send these values using a wildcard.

### 4.2. Control Flow Subversion

A message containing no secrets can still cause harm if it triggers an action. For example:

~~~js
target.postMessage(
  { type: "confirm-payment", orderId: "ORDER-123" },
  "*"
);
~~~

If an unexpected document receives the message and has a listener handling that command, the application may execute an action in the wrong context.

Messages such as `delete-record`, `approve-transfer`, `connect-account`, or `change-role` require sender/recipient verification, schema checks, authorization, and business state checks. Do not assume a payload without tokens is safe.

### 4.3. Messages Can Be Delivered to a Different-Origin Document in the Same Context

Wildcard does not create additional browsing contexts and does not send to all windows. It allows delivery to any document currently occupying the exact target context. Risk arises when that context can navigate or be replaced by a document no longer belonging to the expected origin.

### 4.4. Same-Host Origin Is Still a Broad Trust Boundary

Even an exact `targetOrigin` restricts only by origin—consisting of scheme, host, and port; it does not restrict by path. If an origin hosts both a trusted application and user-controllable content, an untrusted document on that same origin still matches `targetOrigin`.

If isolating tenants or untrusted content is needed, use separate origins or an appropriate architectural boundary. Do not use paths to simulate an origin boundary.

## 5. Using Exact targetOrigin

If the receiving document's origin is known, specify it exactly:

~~~js
const frame = document.querySelector("#widget-frame");

frame.contentWindow.postMessage(
  { type: "resize", height: 420 },
  "https://widget.example.test"
);
~~~

The origin must match scheme, host, and port. For example, the following values are different origins:

~~~text
https://widget.example.test
http://widget.example.test
https://widget.example.test:8443
https://portal.example.test
~~~

Path is not part of an origin. `targetOrigin` cannot restrict the receiving document specifically to `/widget` or `/checkout`.

### 5.1. Use a URL Parser Instead of String Concatenation for Origins

If the target URL is configured in the application:

~~~js
const widgetUrl = new URL(
  "https://widget.example.test/embed",
  window.location.href
);

const targetOrigin = widgetUrl.origin;

frame.contentWindow.postMessage(
  { type: "initialize", locale: "vi" },
  targetOrigin
);
~~~

`URL.origin` produces the normalized origin consisting of scheme, host, and effective port. Do not use the entire `location.href` as `targetOrigin` because that value contains path, query, and fragment.

### 5.2. Do Not Verify Using Prefix or Suffix

Do not write:

~~~js
if (event.origin.includes("example.test")) {
  acceptMessage(event);
}
~~~

Or:

~~~js
if (event.origin.endsWith("example.test")) {
  acceptMessage(event);
}
~~~

These string checks can accept hosts like `example.test.attacker.test` or misleadingly structured domains.

Compare exact origins instead:

~~~js
const allowedOrigins = new Set([
  "https://portal.example.test",
  "https://admin.example.test"
]);

if (!allowedOrigins.has(event.origin)) {
  return;
}
~~~

## 6. Default targetOrigin and Wildcard Are Different

Common syntax:

~~~js
targetWindow.postMessage(message, targetOrigin);
~~~

In modern APIs there is also an options form:

~~~js
targetWindow.postMessage(message, {
  targetOrigin: "https://widget.example.test"
});
~~~

If the `targetOrigin` parameter is omitted in a supported overload, the default value `/` denotes the caller's own origin. Even so, security-sensitive code should explicitly pass the target origin so intent is easy to review and does not rely on defaults or overloads.

| Value | Meaning |
| --- | --- |
| `https://widget.example.test` | Deliver only if the target document has this exact origin. |
| `*` | Do not restrict the origin of the document currently occupying the target context. |
| `/` | Default origin matching the caller's origin in supported overloads. |

Do not confuse `/` with the root path of a website. It is a special value in the `postMessage` API.

## 7. targetOrigin and event.origin Are Opposite Directions

The names look similar, but the two values are used on opposite sides:

| Property | Where it resides | Question |
| --- | --- | --- |
| targetOrigin | Parameter of `postMessage` on the sending side | Documents of which origin are allowed to receive this message? |
| event.origin | `MessageEvent` on the receiving side | Which origin was the message sent from? |
| event.source | `MessageEvent` on the receiving side | Which window/context sent the message? |
| event.data | `MessageEvent` on the receiving side | What is the payload? |

Example parent sending to child:

~~~js
childWindow.postMessage(
  { type: "ready" },
  "https://widget.example.test"
);
~~~

Child verifies parent:

~~~js
window.addEventListener("message", (event) => {
  if (event.origin !== "https://portal.example.test") return;
  if (event.source !== window.parent) return;

  handleParentMessage(event.data);
});
~~~

`targetOrigin` on the parent does not verify who sent messages to the parent. The parent also needs a listener checking `event.origin` and `event.source` when receiving messages back.

## 8. Checking event.origin and event.source on the Receiving Side

A secure listener must verify at least:

1. Is the sending origin in an exact allowlist?
2. Is the sending window/context the expected object?
3. Does the message match the schema and a supported command type?
4. Do values match expected types, length limits, and value ranges?
5. Is the action appropriate for the current state and user permissions?

Example:

~~~js
const PORTAL_ORIGIN = "https://portal.example.test";

window.addEventListener("message", (event) => {
  if (event.origin !== PORTAL_ORIGIN) return;
  if (event.source !== window.parent) return;

  const data = event.data;

  if (
    data === null ||
    typeof data !== "object" ||
    Array.isArray(data) ||
    data.type !== "set-locale" ||
    typeof data.locale !== "string"
  ) {
    return;
  }

  const supportedLocales = new Set(["vi", "en"]);
  if (!supportedLocales.has(data.locale)) return;

  setLocale(data.locale);
});
~~~

Origin/source checks only verify the sending channel under the browser model. They do not replace authentication, authorization, or business validation. An allowlisted origin can still have XSS or compromised code.

### 8.1. event.origin Reflects Origin at Send Time

`event.origin` indicates the origin of the sending context when the message was dispatched. It is not a guarantee that the sending context is still on that origin when the receiver handles the event.

If the application needs to know whether the current sender is still the expected document, protocol design must consider navigation, handshakes, and connection state. Do not use `event.origin` alone to infer the sender's current state.

### 8.2. event.source Is a WindowProxy, Not an Immutable Document Identifier

`event.source` helps compare the sender against a specific parent, iframe, or popup. However, a `WindowProxy` can represent a context across navigations. Therefore, `event.source` must be accompanied by `event.origin`, schema validation, and protocol state.

Do not accept a message just because `event.source === window.parent` if any document could navigate or occupy the parent context.

## 9. Special Case: Opaque Origin

Some documents have an **opaque origin** instead of a regular origin tuple. Examples include:

- Documents using `data:` URLs.
- Sandboxed iframes without the `allow-same-origin` token.
- Certain documents created in environments where origins are made opaque per browser standards.

An opaque origin lacks a scheme/host/port tuple that can be matched like a normal origin. When serialized in `event.origin`, it usually appears as the string `"null"`.

Do not treat `event.origin === "null"` as proof of a trusted sender. Many different opaque-origin documents serialize to this same string.

### 9.1. Why Is a Wildcard Sometimes Necessary?

When the target browsing context has an opaque origin, the sender cannot specify a concrete origin tuple to match. In some cases, the API requires using `*` to send a message to that context.

Example sandboxed iframe:

~~~html
<iframe
  id="isolated-frame"
  src="https://untrusted-widget.example.test"
  sandbox="allow-scripts"
  title="Isolated widget"
></iframe>
~~~

Because `allow-same-origin` is absent, the child document is assigned an opaque origin. The parent may need:

~~~js
const frame = document.querySelector("#isolated-frame");

frame.contentWindow.postMessage(
  { type: "initialize", theme: "light" },
  "*"
);
~~~

This is an exception requiring an explicit threat model. The message should contain only public, non-sensitive data and grant no capabilities that can be used to access resources.

### 9.2. The Receiver Still Must Verify the Sender

On the iframe side, the parent's origin can be a normal origin tuple:

~~~js
window.addEventListener("message", (event) => {
  if (event.origin !== "https://portal.example.test") return;
  if (event.source !== window.parent) return;

  if (event.data?.type === "initialize") {
    applyPublicConfiguration(event.data);
  }
});
~~~

The child's opaque origin does not prevent verifying the parent's origin. However, a parent sending to the child using a wildcard still lacks a specific origin guarantee for the receiving document.

### 9.3. Do Not Send Secrets into an Opaque-Origin Frame via Wildcard

If the receiving document has an opaque origin, a specific `targetOrigin` cannot act as a recipient restriction. If the content or browsing context can be replaced, secrets sent via wildcard can reach the wrong document.

If sensitive information must be sent, consider serving the receiving application from a dedicated, stable, allowlistable origin; redesign the sandbox to achieve appropriate boundaries. Do not relax the sandbox just to send tokens without evaluating the consequences.

## 10. Handshake Before Exchanging Messages

A handshake helps both sides confirm the protocol and connection state before exchanging business data. A handshake does not authenticate origins if a wildcard is used; it must be combined with `targetOrigin` and origin/source checks.

Parent:

~~~js
const widgetOrigin = "https://widget.example.test";
const frame = document.querySelector("#widget-frame");

function sendInitialization() {
  frame.contentWindow.postMessage(
    {
      type: "host-init",
      version: 1,
      locale: "vi"
    },
    widgetOrigin
  );
}
~~~

Child:

~~~js
const hostOrigin = "https://portal.example.test";

window.addEventListener("message", (event) => {
  if (event.origin !== hostOrigin) return;
  if (event.source !== window.parent) return;

  if (
    event.data?.type === "host-init" &&
    event.data.version === 1
  ) {
    window.parent.postMessage(
      { type: "widget-ready", version: 1 },
      hostOrigin
    );
  }
});
~~~

The parent also needs a listener verifying `event.origin`, `event.source`, and schema before marking the widget as ready.

### 10.1. A Handshake Does Not Make Wildcard Safe

A `hello` or `ready` message does not prove the receiving document is trustworthy if the parent sent the first message using a wildcard. Another document occupying the same context can still reply according to a spoofed protocol.

A handshake must start from a verifiable origin or an independently designed identification mechanism. Do not send secrets before verifying the recipient.

### 10.2. Versions and State Machines

For multi-step protocols, define explicit states:

- created
- waiting-for-ready
- initialized
- active
- closed

Accept only messages valid for the current state. Reject duplicate messages, out-of-order messages, or unsupported versions. This helps reduce logic bugs and replay in certain protocols.

## 11. Does MessageChannel Replace targetOrigin?

`MessageChannel` creates two linked `MessagePort` instances for both sides to communicate after channel setup. It is useful when a private channel is needed for a widget or session.

Parent creates channel:

~~~js
const channel = new MessageChannel();
const frame = document.querySelector("#widget-frame");
const widgetOrigin = "https://widget.example.test";

frame.contentWindow.postMessage(
  { type: "connect", version: 1 },
  widgetOrigin,
  [channel.port2]
);

channel.port1.onmessage = (event) => {
  handleWidgetMessage(event.data);
};
~~~

Child receives port after verifying source:

~~~js
window.addEventListener("message", (event) => {
  if (event.origin !== "https://portal.example.test") return;
  if (event.source !== window.parent) return;
  if (event.data?.type !== "connect") return;

  const port = event.ports[0];
  if (!port) return;

  port.postMessage({ type: "connected", version: 1 });
});
~~~

`MessagePort` can make the protocol cleaner, but **does not automatically authenticate the recipient during the bootstrap step**. If the parent transfers a port to the iframe using `targetOrigin` `*`, an unintended document occupying the frame at delivery time can receive the port and use it.

Use an exact `targetOrigin` for the port transfer step whenever possible. Afterward, continue validating schema and permissions for every message.

## 12. When Can Using Wildcard Be Acceptable?

Wildcard can be reasonable when the application deliberately accepts that any document occupying the target browsing context may receive a non-sensitive message, or when the target has an opaque origin and the API does not allow specifying a concrete origin.

Conditions to consider:

- Payload is public, containing no secrets, personal data, or capability tokens.
- Message does not directly trigger sensitive actions.
- Application does not rely on the receiving document's identity for authorization decisions.
- Receiver validates sender origin/source and schema.
- Navigation risk of the browsing context has been evaluated.
- It is acceptable if the message is received by another document in the context.

Example of public UI data:

~~~js
frame.contentWindow.postMessage(
  { type: "display-hint", colorScheme: "light" },
  "*"
);
~~~

Even in this example, if the target origin is known, a specific origin should be used. Wildcard is a conscious choice for limited cases, not a default value just to make code "work."

## 13. When Must Wildcard Be Strictly Avoided?

Avoid `*` when sending:

- Access tokens, refresh tokens, session identifiers, or cookie secrets.
- Personal information, profiles, financial data, or internal data.
- Verification codes, reset tokens, or one-time passwords.
- Capability tokens or authorization-granting data.
- State-changing commands or business approvals.
- Data that only a specific partner origin is permitted to know.
- `MessagePort` or privileged handles that an unintended recipient could use.

If the target context can navigate, wildcard removes protection at the recipient boundary. Use exact `targetOrigin` or redesign the integration to have a stable target origin.

## 14. Same Origin with Multiple Applications or Tenants

Exact `targetOrigin` does not restrict by path. For example:

~~~text
https://app.example.test/dashboard
https://app.example.test/user-content
~~~

Both share the origin `https://app.example.test`. If `user-content` contains user-controlled content or untrusted scripts, a message sent to this origin can be received by that document.

This is why multi-tenant or user-generated content sometimes needs a separate origin, such as:

~~~text
https://app.example.test
https://usercontent.example-cdn.test
~~~

Separating origins enables the browser to enforce SOP and `targetOrigin` more accurately. However, cookie domains, CORS, CSP, DNS, and authentication flows must be managed to align with the architecture.

Do not treat different paths as a security boundary between two applications.

## 15. postMessage Data and Structured Clone

`postMessage` uses structured clone to copy many data types between contexts. Payloads can be objects, arrays, strings, numbers, booleans, `Date`, `Map`, or other supported types. Transferables like `ArrayBuffer` and `MessagePort` can be transferred.

Structured clone does not mean the payload is trustworthy. The receiver must still validate:

- Top-level data type.
- Allowed fields.
- String lengths and array sizes.
- Whether enum/ID values belong to the supported set.
- Whether the message matches protocol state.
- That no arbitrary URLs or commands flow into sensitive sinks.

Simple schema validation example:

~~~js
function isResizeMessage(value) {
  return (
    value !== null &&
    typeof value === "object" &&
    !Array.isArray(value) &&
    value.type === "resize" &&
    Number.isInteger(value.height) &&
    value.height >= 100 &&
    value.height <= 1200
  );
}
~~~

Then:

~~~js
window.addEventListener("message", (event) => {
  if (event.origin !== "https://widget.example.test") return;
  if (event.source !== expectedFrame.contentWindow) return;
  if (!isResizeMessage(event.data)) return;

  resizeWidget(event.data.height);
});
~~~

Do not pass message data directly into `innerHTML`, `eval`, `script.src`, or `location` without context-specific checks and allowlisting.

## 16. postMessage Is Not CORS

`postMessage` and CORS both deal with cross-origin communication, but operate differently:

| Mechanism | Purpose |
| --- | --- |
| postMessage | Intentional message exchange between browsing contexts/windows. |
| CORS | Determines whether JavaScript is permitted to read cross-origin responses under the fetch/CORS mechanism. |
| SOP | Restricts data access between origins. |
| CSP | Restricts sources and certain behaviors of a document. |

A cross-origin iframe can use `postMessage` without enabling CORS just to send messages. Conversely, enabling CORS for an API does not automatically create a secure message protocol and does not authenticate `postMessage` senders.

Do not use `Access-Control-Allow-Origin` to replace `event.origin`/`source` validation.

## 17. postMessage, Sandbox, and CSP

A sandboxed iframe can have an opaque origin if `allow-same-origin` is not granted. This affects `targetOrigin` and `event.origin` as discussed earlier.

CSP also has directives related to frame loading:

- `frame-src`: parent controls URL sources loaded into iframes.
- `frame-ancestors`: child controls which ancestors are permitted to embed it.

These directives control embedding/loading documents; they do not validate individual `postMessage` messages.

Example:

~~~http
Content-Security-Policy: default-src 'self'; frame-src https://widget.example.test; object-src 'none'; base-uri 'none'
~~~

Child:

~~~http
Content-Security-Policy: frame-ancestors https://portal.example.test
~~~

Even when CSP permits integration, the application must still use `targetOrigin` and validate messages.

## 18. Navigation Races and Iframe/Popup Lifecycle

An often overlooked issue is that the target browsing context can change its document while the application is running.

Scenarios:

- An iframe navigates itself after an event.
- The parent updates `src` during route transitions.
- A popup navigates via redirects.
- The user closes and reopens a window.
- A frame is replaced with an error page or login page.
- An endpoint redirects to another origin.

For popups opened to external websites, use `rel="noopener"` or the `noopener` option of `window.open()` if the opener page does not need to retain an opener relationship. In that case, the popup cannot use `window.opener.postMessage()` to call back to the opener page. If the product requires a callback, design a separate flow with explicit authentication and target origin; retain the opener relationship only when the popup belongs to a trusted integration and genuinely requires it.

If the application keeps a long-lived `WindowProxy` reference, bind the connection state to the frame lifecycle. When a new navigation begins, invalidate the old message session and establish a new handshake once a valid document is ready.

Exact `targetOrigin` causes the browser to discard the message if the target origin does not match at delivery time. However, if the new document shares the same origin, `targetOrigin` still matches; in that case, ensure all documents on that origin share the same trust boundary or separate their origins.

## 19. Common Implementation Mistakes

1. **Using `*` for convenience:** messages can reach any document occupying the target context.
2. **Sending tokens via wildcard:** creates a leak path for credentials or capabilities.
3. **Keeping a WindowProxy and assuming the document does not change:** iframes/popups can navigate.
4. **Confusing targetOrigin with event.origin:** one restricts the recipient, one identifies the sender's origin.
5. **Checking only event.source:** `WindowProxy` can persist across navigation.
6. **Checking event.origin only with includes/endsWith:** easily accepts spoofed origins.
7. **Accepting event.origin as null:** an opaque origin does not uniquely identify a trusted document.
8. **Using a path in targetOrigin:** origins do not contain paths.
9. **Using location.href as targetOrigin:** that value has path/query, not a pure origin.
10. **Assuming postMessage requires CORS:** they are two distinct mechanisms.
11. **Assuming CORS makes messages safe:** CORS does not replace protocol validation.
12. **Using wildcard to transfer a MessagePort:** an unintended recipient can acquire the channel.
13. **Not validating event.data:** payloads can be mistyped, oversized, or invalid for current state.
14. **Using messages directly in sinks:** can cause DOM XSS, open redirects, or unintended actions.
15. **Trusting a simple handshake:** hello/ready does not authenticate the recipient if the initial step used a wildcard.
16. **Treating sandbox as sufficient:** sandbox restricts frame capabilities but does not automatically validate messages.
17. **Not resetting state on frame navigation:** stale messages can be processed in a new connection session.
18. **Sharing an origin between a trusted app and untrusted content:** exact `targetOrigin` does not distinguish paths.

## 20. Lab A — Comparing Exact targetOrigin and Wildcard

Create two local pages on two different test origins, for example `portal.test` and `widget.test`. Embed an iframe in the portal.

Send a message with a specific origin:

~~~js
const frame = document.querySelector("#widget-frame");

frame.contentWindow.postMessage(
  { type: "demo", value: "public" },
  "https://widget.test"
);
~~~

Then replace `targetOrigin` with `*` and observe the event listener in the child.

The goal is to confirm both forms deliver when the widget is on the matching origin, whereas exact `targetOrigin` enforces the origin condition at delivery time.

## 21. Lab B — Observing a Navigation Race in a Local Environment

Use two test pages you control; do not send sensitive data.

1. Create an iframe initially loading a page on origin A.
2. Parent retrieves `frame.contentWindow`.
3. Parent queues a public message.
4. Navigate the iframe to origin B before the message is processed if the test environment permits creating that timing.
5. Compare results with `targetOrigin` `*` versus `targetOrigin` set to origin A.
6. Observe which listener receives the message in DevTools.

Expected result: wildcard does not restrict the receiving document's origin; exact origin A causes the message to be discarded if the context is already on origin B when the browser checks the target.

Do not use access tokens, cookies, or user data in this lab.

## 22. Lab C — Verifying event.origin and event.source

In the parent, the listener accepts only the configured widget:

~~~js
const frame = document.querySelector("#widget-frame");
const widgetOrigin = "https://widget.test";

window.addEventListener("message", (event) => {
  if (event.origin !== widgetOrigin) return;
  if (event.source !== frame.contentWindow) return;

  if (
    event.data?.type === "status" &&
    typeof event.data.ready === "boolean"
  ) {
    console.log("Widget status:", event.data.ready);
  }
});
~~~

Try sending messages from another origin and from a second iframe. Verify that the listener ignores both. Try sending an invalid-schema payload and confirm no action is taken.

## 23. Lab D — Opaque Origin and Sandbox

Create an iframe:

~~~html
<iframe
  id="sandboxed"
  src="https://widget.test/demo"
  sandbox="allow-scripts"
  title="Sandbox demo"
></iframe>
~~~

Due to the lack of `allow-same-origin`, the child has an opaque origin. The parent tries sending a public configuration using `targetOrigin` `*`. On the child side, check the parent's `event.origin` and `event.source`.

Note:

- The parent needs a wildcard because there is no concrete origin tuple to target the opaque child.
- The child can still verify the parent's origin.
- The child's own `event.origin` when sending back may serialize as `"null"`.
- Do not send secrets or capability tokens into an opaque-origin-only frame without a secure identification and authorization design.

## 24. Wildcard targetOrigin Review Checklist

- [ ] Identify whether the target browsing context is an iframe, popup, or another window.
- [ ] Use an exact `targetOrigin` if the receiving document's origin is known.
- [ ] Match full scheme, host, and port; do not use prefix/suffix checks.
- [ ] Do not include path, query, or fragment in `targetOrigin`.
- [ ] Understand that `WindowProxy` can persist across navigation.
- [ ] Assess whether the iframe/popup can navigate before message delivery.
- [ ] Do not send tokens, secrets, personal data, or capabilities via wildcard.
- [ ] Do not use wildcard for state-changing or approval commands.
- [ ] If wildcard is required due to an opaque origin, restrict payload to public, low-privilege data.
- [ ] Do not treat `event.origin` as a unique identifier when its value is `"null"`.
- [ ] Receiver checks exact `event.origin` and expected `event.source`.
- [ ] Validate schema, types, lengths, enums, and protocol state.
- [ ] Do not use message data directly in HTML, script, URL, or command sinks.
- [ ] Use versioned handshakes and state machines for multi-step protocols.
- [ ] Use `MessageChannel` when a private channel is needed, but authenticate the bootstrap step first.
- [ ] Reset message state when a frame/popup navigates or closes.
- [ ] Separate origins for untrusted content or tenants with different trust levels.
- [ ] Distinguish `postMessage` from CORS, SOP, and CSP.
- [ ] Test navigation races with public data on test origins.
- [ ] Record browser/version and inspect Console/Network while debugging.

## 25. Common Misconceptions

| Statement | Assessment | Explanation |
| --- | --- | --- |
| "`*` sends the message to all tabs." | **False** | It removes the origin restriction for a specific `WindowProxy`, not a broadcast. |
| "If `contentWindow` is already held, the recipient cannot change." | **False** | `WindowProxy` can represent a browsing context across navigations. |
| "`targetOrigin` `*` is just shorthand for self." | **False** | Wildcard does not restrict the receiving document's origin. |
| "Exact `targetOrigin` also specifies the path." | **False** | An origin consists only of scheme, host, and port. |
| "`event.origin` and `targetOrigin` are the same." | **False** | One checks the sender; the other restricts the recipient. |
| "`event.source` alone authenticates the sender." | **False** | `WindowProxy` can persist across navigation; check both origin and protocol. |
| "If `event.origin` is null, the sender is anonymous yet trustworthy." | **False** | Many opaque origins serialize to `"null"`; not a trusted identity. |
| "Opaque origins can be targeted by host source." | **False** | There is no concrete origin tuple to match; wildcard may be required. |
| "`MessageChannel` eliminates wildcard risks." | **False** | The port can still be transferred to the wrong document during bootstrap. |
| "`postMessage` requires CORS." | **False** | `postMessage` is a separate messaging mechanism between browsing contexts. |
| "CSP `frame-src` validates messages." | **False** | `frame-src` restricts loaded frame sources, not payload validation. |
| "A hello/ready handshake always authenticates the widget." | **False** | Handshakes need origin/source validation and a safe initial send step. |
| "Message objects are structured-cloned so they are trustworthy." | **False** | Structured clone only copies data; the receiver still must validate. |
| "Exact origins always isolate tenants." | **False** | Path is not part of origin; untrusted tenants need separate boundaries. |

## 26. Summary

`targetOrigin` is the recipient control layer in `window.postMessage`. Using an exact origin ensures the browser delivers the message only if the document occupying the target browsing context has the specified scheme, host, and port. Using `*` removes that restriction; the message can reach another document if the iframe or popup navigates before delivery.

Three principles to remember:

1. **Prefer exact targetOrigin:** use configured origins or `URL.origin`; do not use wildcards just to avoid integration errors.
2. **Verify in both directions:** the sender restricts the recipient with `targetOrigin`; the receiver checks `event.origin`, `event.source`, and schema. `WindowProxy` does not imply an immutable document.
3. **Handle opaque origins intentionally:** wildcards are sometimes needed for sandboxed/opaque targets, but send only public, non-sensitive, non-privileged data. If secrets must be sent, design a stable, verifiable target origin.

When reviewing a `postMessage` call, ask: **can the target context navigate, which origin will receive the message at delivery time, does the payload contain secrets or grant authority, how does the receiver verify the sender, and is wildcard genuinely forced by an opaque origin or merely used for convenience?** Answering these questions clearly helps keep cross-frame communication within proper trust boundaries.
