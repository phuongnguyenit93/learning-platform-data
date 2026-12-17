# Checking the postMessage Origin Before Using Data

This lesson falls within the scope of SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, in the **DOM security** chapter. This scope covers designing controls for untrusted data entering and leaving an application, distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, or JSON contexts. These controls help prevent injection and XSS, handle dangerous files, and reduce data leakage through logs, APIs, and shells.

The `postMessage` API allows windows, iframes, and certain browsing contexts to exchange data across origins. It is a useful mechanism for embedded widgets, login popups, integrated applications, and communication between parts of a system. However, messages arriving from another window must be treated as untrusted data until the application verifies the sender and validates the content.

**Always verify `event.origin` before using `event.data`.** Compare origins by exact value including scheme, hostname, and port; never use substring, prefix, or suffix checks. When the sending window is known in advance, also verify `event.source` to bind the message to the expected iframe or popup. Only then should you validate the payload's structure, types, size, and business meaning. A valid origin does not automatically make all data inside the message safe.

## 1. postMessage and trust boundaries between windows

A page may embed an iframe from a different origin or open a popup to a partner service. Because of the Same-Origin Policy, the two sides cannot arbitrarily read each other's DOM and state. `postMessage` provides a controlled messaging channel between browsing contexts.

When receiving a message, the browser dispatches a `MessageEvent`. Key properties:

- **`event.origin`:** the origin of the sending window at the time it called `postMessage`. An origin consists of scheme, hostname, and port; it does not include path, query, or fragment.
- **`event.source`:** a reference to the browsing context that sent the message, typically the `WindowProxy` of the window or iframe.
- **`event.data`:** the transmitted payload. The browser transfers data via the structured clone algorithm; this does not validate correctness, business provenance, or authorization of the data.
- **`event.ports`:** any `MessagePort` instances transferred alongside the message if the sender used `MessageChannel` or a transfer mechanism.

Origin is one part of sender verification, not proof that the payload is valid. A page on a trusted origin can still have XSS, be compromised, or send malformed messages. An origin can also host multiple applications or multiple distinct users. Therefore, origin checks must be combined with source checks where possible, schema validation, and appropriate authorization.

## 2. Exact origin checking

An origin is defined by three components:

1. Scheme, e.g., HTTPS.
2. Hostname.
3. Effective port.

For example, `https://partner.example` and `http://partner.example` are two different origins. `https://partner.example` and `https://partner.example:8443` are also different. Paths like `/widget` are not part of the origin; when an endpoint or route must be checked, verify it separately after parsing a URL—do not append paths to the origin string.

Compare exact origins against an allowlist:

~~~js
const allowedOrigins = new Set([
  "https://widget.partner.example",
  "https://login.partner.example"
]);

window.addEventListener("message", (event) => {
  if (!allowedOrigins.has(event.origin)) {
    return;
  }

  // Only inspect the payload after verifying the origin.
  handleMessageFromAllowedOrigin(event.data);
});
~~~

In this example, origins are explicitly configured and compared by exact equality. Never use checks like:

~~~js
// Unsafe: accepts hostnames with forged suffixes.
if (event.origin.endsWith("partner.example")) {
  handleMessageFromAllowedOrigin(event.data);
}

// Unsafe: string match fails to distinguish origin boundaries.
if (event.origin.includes("partner.example")) {
  handleMessageFromAllowedOrigin(event.data);
}
~~~

Suffix or substring checks can accept spoofed origins containing extra hostnames, characters, or differing structures. Generic regular expressions are also error-prone when handling dots, ports, schemes, and IDNs. Use a full-origin allowlist with exact string comparison. For configurations derived from URLs, parse via the `URL` API and store the normalized origin value; accept only configurations controlled by the application.

Example configuration normalization:

~~~js
function configuredOrigin(value) {
  const url = new URL(value);

  if (url.protocol !== "https:" || url.username || url.password) {
    throw new Error("Invalid configured origin");
  }

  if (url.pathname !== "/" || url.search || url.hash) {
    throw new Error("Configuration must be an origin, not a URL with a path");
  }

  return url.origin;
}

const trustedOrigin = configuredOrigin("https://widget.partner.example");
~~~

The `URL` API normalizes scheme, hostname, and port according to URL rules. Configuration must come from a trusted source; never let clients declare trusted origins themselves. If the system requires a non-default port, state the port explicitly in the configuration. If internationalized hostnames must be supported, normalize and review the serialized origin form actually produced by the browser before adding it to the allowlist.

## 3. Verifying event.source when the sending window is known

Checking the origin alone may be insufficient if multiple windows or iframes share the same origin. When a page expects messages only from one specific iframe, compare `event.source` against that iframe's `contentWindow`:

~~~html
<iframe
  id="partner-widget"
  src="https://widget.partner.example/embed"
  title="Partner widget">
</iframe>
~~~

~~~js
const widgetFrame = document.querySelector("#partner-widget");
const widgetOrigin = "https://widget.partner.example";

window.addEventListener("message", (event) => {
  if (event.origin !== widgetOrigin) {
    return;
  }

  if (event.source !== widgetFrame.contentWindow) {
    return;
  }

  handleWidgetMessage(event.data);
});
~~~

Checking `source` binds the message to the expected browsing context. For popups, store the `WindowProxy` reference returned by `window.open` and compare `event.source` to that reference. Do not rely on window names, self-reported message data, or a payload-supplied `senderId` field as a substitute for `event.source`.

`event.source` identifies the browsing context; it does not prove which user or account is signed in inside that window. If multiple users can log in on the same origin or a partner application is multi-tenant, identity and permissions must still be verified at the business/server layer.

## 4. Check origin and source before reading or processing the payload

Processing order matters. Never pass `event.data` into an HTML parser, DOM sink, router, or business function before verifying the sender. Reject messages that do not come from an allowed origin and source early:

~~~js
const trustedOrigin = "https://widget.partner.example";
const widgetFrame = document.querySelector("#partner-widget");

window.addEventListener("message", (event) => {
  if (event.origin !== trustedOrigin) {
    return;
  }

  if (event.source !== widgetFrame.contentWindow) {
    return;
  }

  const message = event.data;
  processValidatedWidgetMessage(message);
});
~~~

Do not log the entire payload before verifying the source. If metrics on rejected messages are needed, log only minimal metadata such as origin, error category, and correlation ID; avoid logging tokens, personal data, or sensitive message content.

## 5. A valid origin is not enough: validate the schema of event.data

After verifying origin and source, validate the payload against an explicit message contract. Never assume `event.data` is an object of the expected type merely because the sender is on the allowlist. Version mismatches, bugs, XSS on the partner origin, message replays, or malformed data can still occur.

A contract should specify:

- Allowlisted `type` or `action` fields.
- Protocol version if the two sides deploy independently.
- Required fields, data types, and whether extra fields are allowed.
- Limits on string length, element count, nesting depth, and total size.
- Numeric ranges and enums.
- Which actions are permitted in the current context.
- How missing fields, `null`, wrong types, and unrecognized messages are handled.

Example of validating a message requesting an iframe height change:

~~~js
function isResizeMessage(value) {
  if (value === null || typeof value !== "object" || Array.isArray(value)) {
    return false;
  }

  if (value.type !== "resize") {
    return false;
  }

  if (!Object.hasOwn(value, "height")) {
    return false;
  }

  return Number.isInteger(value.height) &&
    value.height >= 100 &&
    value.height <= 1200;
}

window.addEventListener("message", (event) => {
  if (event.origin !== "https://widget.partner.example") return;
  if (event.source !== widgetFrame.contentWindow) return;
  if (!isResizeMessage(event.data)) return;

  widgetFrame.style.height = event.data.height + "px";
});
~~~

In this example, data can only choose a known action and supply an integer within a bounded range. The application appends the CSS unit itself; the payload cannot supply an arbitrary CSS string. In older JavaScript environments lacking `Object.hasOwn`, use `Object.prototype.hasOwnProperty.call` for the same purpose.

For complex messages, use a schema validator with limits on depth, node count, and execution time. Reject unrecognized fields if the protocol mandates a closed schema. Do not perform arbitrary implicit type coercion, because the string `"100"` and the number `100` may have different meanings in the contract.

## 6. Do not pass messages into dangerous sinks

Origin checking is a sender verification step, not output encoding. Once a message is accepted, the payload must still be consumed via appropriate APIs:

- Display strings: use `textContent` or framework text binding.
- Creating elements: use `createElement` and assign fixed attributes.
- Navigation: parse URLs, verify scheme/host/origin against an allowlist.
- Updating CSS: use class allowlists or fixed properties with validated values.
- Rich HTML: use only a maintained HTML sanitizer with an explicit allowlist.
- API requests or sensitive operations: verify authorization and data on the server.

Do not do the following:

~~~js
window.addEventListener("message", (event) => {
  if (event.origin !== "https://widget.partner.example") return;

  // Unsafe: message data is parsed as HTML.
  resultPanel.innerHTML = event.data.content;
});
~~~

Safe approach when only displaying plain text:

~~~js
window.addEventListener("message", (event) => {
  if (event.origin !== "https://widget.partner.example") return;
  if (event.source !== widgetFrame.contentWindow) return;
  if (typeof event.data !== "string" || event.data.length > 2000) return;

  resultPanel.textContent = event.data;
});
~~~

If the business requirement needs rich HTML from a partner, define an explicit protocol and content policy. The sanitizer must run before the HTML sink; an origin allowlist does not replace a sanitizer. Never use `eval`, `Function`, or event-handler attributes to execute messages.

## 7. Senders must also specify an exact targetOrigin

Receiver-side checks must be paired with safe sending practices. When calling `postMessage`, the sender should specify an exact `targetOrigin` so the browser only delivers the message if the target window still has the expected origin:

~~~js
const message = {
  type: "ready",
  version: 1
};

widgetFrame.contentWindow.postMessage(
  message,
  "https://widget.partner.example"
);
~~~

Never use the wildcard `"*"` for messages containing sensitive data or impactful instructions. If the target window navigates to another origin before the message is delivered, an exact `targetOrigin` prevents the data from being delivered to that new origin.

Sender checks cannot replace receiver verification of `event.origin` and `event.source`. Both sides must verify because either side may be misconfigured or running legacy code. When communicating with a browsing context that has an opaque origin—such as certain sandboxed documents or `data:` URLs—the origin may serialize as `"null"`. Do not put `"null"` in a general allowlist and never use a wildcard to send secrets. If opaque-origin contexts must be supported, design a dedicated capability channel with minimal data scope and a controlled handshake, and never treat a `"null"` origin as a trusted identity.

## 8. Limitations of origin: send time, navigation, and trust boundaries

`event.origin` reflects the sender's origin at the moment the sender called `postMessage`, not necessarily the window's current origin when the receiver processes the event. A window may navigate after sending a message. Therefore:

- Use `event.origin` to verify the source of the sent message.
- Use `event.source` to bind the message to the expected browsing context.
- Do not assume `event.source` means the window is still on the same document or in the same state when the handler runs.
- For sensitive actions, do not rely on a standalone message to grant permissions; server-side authentication and authorization remain authoritative.

An allowlisted origin can still suffer from XSS or compromise. If a partner application stores user content and has an XSS vulnerability, an attacker can send messages from a valid origin. Consequently, the message contract should permit only the minimum necessary actions, reject arbitrary commands, and never grant privileges exceeding the widget's functionality.

When multiple applications are hosted on the same origin, consider isolating origins for components with different trust levels. Specific source checks and strict protocol bounds help reduce the risk of another page on the same origin sending unintended messages.

## 9. MessageChannel and MessagePort

`MessageChannel` creates two `MessagePort` objects so two parties can communicate after transferring one port via `postMessage`. This is useful when a dedicated channel is needed after a handshake. However, receiving a `MessagePort` does not inherently prove the peer is trustworthy; the initial handshake must still verify origin and source.

General workflow:

1. Parent creates a `MessageChannel`.
2. Parent sends one port to the iframe via `postMessage` with an exact `targetOrigin`.
3. Iframe verifies the initialization message and receives the port.
4. Both sides exchange messages over the port according to the defined protocol.
5. Every message on the port is still validated for schema, size, action type, and session state.

A port is a capability: whoever holds the port can send messages on that channel. Only transfer ports to verified browsing contexts, never leak ports to untrusted content, and close ports when the session ends. If a port is transferred mistakenly or handshake logic is flawed, every message on the channel remains untrusted.

## 10. Preventing replay, forged messages, and sensitive actions

Origin and source identify the sending browsing context, but they do not guarantee a message is fresh, unique, or valid for the current state. For impactful operations, the protocol should consider:

- Unique request IDs or nonces to correlate requests/responses and prevent unintended duplicate processing.
- Protocol versioning to reject outdated or malformed messages.
- An explicit state machine: accept messages only when the session is in the expected state.
- Expiration lifetimes for server-issued challenges or tokens.
- Idempotency keys for operations that might be retried.
- Server-side authorization for every data access or state-changing action.

Never treat a `userId`, `role`, `isAdmin`, or `permission` field in `event.data` as proof of authorization. These fields can be modified by any code executing within the sender origin. The server must identify the user from an authenticated session/token and verify permissions on the specific resource.

For messages containing secrets, send only to a specific `targetOrigin`, minimize payloads, and never broadcast via wildcard. Avoid passing long-lived access tokens or unnecessary sensitive data in messages.

## 11. Resource limits and error handling

Even a legitimate sender can send messages too frequently or with oversized payloads. Enforce:

- Limits on string lengths, element counts, nesting depth, and payload size per protocol.
- Rate limits on messages and concurrency limits on in-flight tasks.
- Avoid heavy synchronous parsing or rendering inside message handlers.
- Use deadlines, cancellation, and bounded queues for asynchronous processing.
- Reject unrecognized types, disallowed extra fields, and unsupported protocol versions.
- Do not reply infinitely or trigger ping-pong loops on invalid messages.

Handlers should fail early, avoid leaking internal details, and avoid logging full payloads. You may log origin, message type, error code, and correlation ID provided these fields contain no secrets. Monitor rejection rates, oversized messages, and schema errors to detect broken integrations or anomalous behavior.

## 12. Common mistakes

| Mistake | Why unsafe | Fix |
|---|---|---|
| Not checking `event.origin` | Any window can send messages | Exact match against an origin allowlist |
| Using `includes`/`startsWith`/`endsWith` for origin | Can accept spoofed hostnames or other origins | Compare the entire origin |
| Checking only origin when iframe/popup is known | Other same-origin windows can send messages | Also check `event.source` |
| Trusting `event.data` after origin check alone | Valid origin can still send bad schemas or be compromised | Validate type, schema, ranges, and permissions |
| Using `"*"` as `targetOrigin` for sensitive data | Message can reach a window that navigated to another origin | Specify an exact `targetOrigin` |
| Accepting `"null"` origin generically | Many opaque origins serialize as `"null"` | Do not treat `"null"` as a trusted identity |
| Passing `event.data` into `innerHTML` | Message becomes markup parsed by browser | `textContent`, DOM APIs, or context-appropriate sanitizer |
| Trusting `userId`/`role` inside payload | Sender self-asserts identity and privileges | Session/server-based authorization |
| Assuming `MessagePort` authenticates the peer | Port is just a capability passed during handshake | Verify origin/source at bootstrap and validate protocol |
| Ignoring rate/size limits | Legitimate sender can still cause resource exhaustion | Quotas, rate limits, and payload bounds |

## 13. Testing postMessage origin and payload handling

Tests must demonstrate that the handler processes messages only from the exact expected origin and browsing context, and subsequently accepts only protocol-compliant payloads. Use test windows with distinct origins in an isolated test environment; there is no need to send data to internal services or real production resources.

Test matrix:

| Case | Expected outcome |
|---|---|
| Message from exact allowlisted origin | Proceeds to check source and schema |
| Same hostname, different scheme | Rejected |
| Same hostname, different port | Rejected |
| Hostname with forged suffix/prefix | Rejected |
| Valid origin, but `event.source` is a different window | Rejected when protocol binds source |
| `event.origin` is `"null"` | Rejected under default policy |
| Message missing `type` or wrong `version` | Rejected |
| Wrong payload type, missing fields, or disallowed fields | Rejected |
| Oversized string, out-of-range number, or oversized array | Rejected before heavy processing |
| Valid message requesting unauthorized action | Rejected by authorization |
| Message sent to a different `targetOrigin` after navigation | Browser does not deliver message to new origin |
| `MessageChannel` initiated by invalid peer | Port not transferred or handshake rejected |

Test both success and failure paths. Verify payloads are never used before origin/source checks; verify the DOM never receives message strings via dangerous sinks; verify the server still enforces authorization for sensitive actions. Maintain regression tests whenever iframe origins, popup flows, protocol versions, or `MessageChannel` mechanics change.

## 14. Review checklist

- [ ] Every `message` listener explicitly defines allowed origins.
- [ ] `event.origin` is compared with an exact match against the full origin including scheme, host, and port.
- [ ] Substring, prefix, suffix, or ambiguous regex checks are not used for origin verification.
- [ ] When the iframe/popup is known in advance, `event.source` is compared against the expected `WindowProxy`.
- [ ] `"null"`/opaque origins are rejected by default; wildcards are never used to send secrets.
- [ ] Senders specify an exact `targetOrigin` instead of a wildcard when transmitting sensitive data.
- [ ] `event.data` is validated for schema, type, version, size, and value ranges.
- [ ] Message payloads are never used as evidence of user identity or permissions.
- [ ] Messages never enter `innerHTML`, `eval`, `Function`, or string-execution sinks.
- [ ] URLs, CSS, and HTML are handled according to output context after message acceptance.
- [ ] Sensitive actions remain authorized on the server.
- [ ] `MessageChannel`/`MessagePort` objects are transferred only after a trusted handshake with clear lifecycles.
- [ ] Rate limits, payload bounds, safe logging, and regression tests are in place.

## Conclusion

`postMessage` opens a communication boundary across browsing contexts, so messages must be treated as untrusted until the sender is verified. Receivers must compare `event.origin` exactly against an allowlist and verify `event.source` when the iframe or popup is known in advance. Only then should schema, types, sizes, protocol versions, and action permissions be validated. Senders must also specify an exact `targetOrigin`, especially when transmitting sensitive data. A valid origin does not make payloads automatically safe and does not replace authorization; consume data through context-appropriate DOM/APIs, enforce resource limits, and test all rejection paths.
