# postMessage test: testing secure cross-origin communication

`window.postMessage()` allows browsing contexts to exchange data even when they belong to different origins. This mechanism is commonly used between a parent page and an iframe, login popups, payment widgets, or embedded applications. Because messages cross origin boundaries, a handler lacking validation can become an entry point for XSS, data leakage, or unintended privileged actions.

Testing `postMessage` must examine both the sender and receiver sides. The sender must restrict recipients using `targetOrigin`. The receiver must verify `event.origin`, `event.source`, and the schema of `event.data` before processing. Advanced tests must also cover window navigation, sandboxed iframes, opaque origins, `MessageChannel`, duplicate messages, and actions requiring server-side authorization.

This lesson presents a methodology for testing `postMessage` in web applications, connecting it with Same-Origin Policy, cookies, CSP, CSRF, COOP, and DOM XSS.

## Learning objectives

After this lesson, you will be able to:

- Explain the security model of `postMessage` and `MessageEvent`.
- Distinguish `targetOrigin`, `event.origin`, and `event.source`.
- Validate origins using exact matching, including scheme, host, and port.
- Detect wildcard flaws, substring matching, and missing source window checks.
- Design a message schema with version, type, payload, and request identifier.
- Test malformed types, oversized payloads, duplicates, or out-of-state messages.
- Evaluate navigation races, sandboxed iframes, and opaque origins.
- Test `MessageChannel`, popups, and COOP.
- Distinguish origin validation from authorization and CSRF protection.
- Build a test harness with two distinct origins and automate test cases.
- Check whether message data flowing into DOM sinks can cause XSS.

## 1. postMessage and origin boundaries

The Same-Origin Policy (SOP) restricts a document from reading the DOM, JavaScript state, and data of a cross-origin document. An application may still require intentional cross-origin communication—for example, a parent page embedding a widget, a login popup sending results back to its opener, or an iframe reporting payment status.

`postMessage` enables controlled data exchange without granting direct DOM read permissions between the two origins.

### 1.1 What components make up an origin?

An origin is the tuple of scheme, host, and port. Two URLs share the same origin only when all three components match under browser normalization rules.

| URL | Relationship to `https://app.example.test` |
|---|---|
| `https://app.example.test/account` | Same origin |
| `https://app.example.test:443/help` | Same origin because 443 is the default port |
| `http://app.example.test` | Cross-origin because scheme differs |
| `https://admin.example.test` | Cross-origin because host differs |
| `https://app.example.test:8443` | Cross-origin because port differs |

Do not confuse origin with site. Two subdomains may be treated as same-site under certain cookie/SameSite rules, yet remain two distinct origins when handling `postMessage`.

### 1.2 Messages do not grant DOM access

The receiver obtains only the payload sent by the sender. However, the receiver may use that payload to call APIs or perform privileged actions. If an untrusted iframe can send `{ type: "delete-account" }` and the host executes that command without checking, the host can become a confused deputy.

Message handlers must therefore be reviewed like HTTP endpoints: authenticate the source, validate input, and verify state and business permissions.

## 2. How postMessage works

The sender can send an object using:

~~~javascript
const frame = document.querySelector("#widget");

frame.contentWindow.postMessage(
  { type: "READY", version: 1 },
  "https://widget.example.test"
);
~~~

The second argument is `targetOrigin`. The browser delivers the message only when the receiving window's current origin matches the specified origin. If the window is navigated to another origin before delivery, a message with the old `targetOrigin` will not be delivered to the new document.

The receiver registers a listener:

~~~javascript
window.addEventListener("message", (event) => {
  console.log(event.origin);
  console.log(event.source);
  console.log(event.data);
});
~~~

Three properties to distinguish:

| Component | Meaning | Used by |
|---|---|---|
| `targetOrigin` | Origin permitted to receive the message | Sender |
| `event.origin` | Origin of the sender at the time of sending | Receiver |
| `event.source` | Browsing context that sent the message | Receiver |

`targetOrigin` does not authenticate the sender. `event.origin` does not confirm it is the exact iframe the application manages. `event.source` identifies the browsing context but does not replace checking the current origin.

### 2.1 Origin and source at a point in time

`event.origin` reflects the sender's origin at the moment the message was sent. If the sender navigates afterward, this value does not change retroactively.

`event.source` is typically a `WindowProxy` reference representing the browsing context and can persist across navigations. Therefore, both origin and source must be verified.

### 2.2 Structured clone is not validation

`postMessage` uses structured clone to transfer data. Objects, arrays, `Date`, `Map`, `Set`, and certain binary types can be cloned. Functions and DOM nodes cannot be cloned in the usual way.

Structured clone only defines how data is transmitted. It does not authenticate the sender, validate the schema, or prove the payload is permitted in business logic.

### 2.3 Transferable objects

Certain objects such as `MessagePort` or `ArrayBuffer` can be transferred rather than cloned:

~~~javascript
const channel = new MessageChannel();

frame.contentWindow.postMessage(
  { type: "CONNECT" },
  "https://widget.example.test",
  [channel.port2]
);

channel.port1.start();
~~~

When transferred, ownership of the object moves to the receiving context. The handshake, ports, and connection lifecycle must be properly managed.

## 3. Validating messages at the receiver

A handler should execute checks in order:

1. Check that `event.origin` is in an exact allowlist.
2. Check that `event.source` matches the expected browsing context.
3. Check that the message is a properly structured object.
4. Check that `type` and `version` are supported.
5. Validate `payload` against the schema specific to `type`.
6. Verify that current state permits the action.
7. Verify business permissions on the server if sensitive operations are involved.
8. Only then process the payload.

Example:

~~~javascript
const trustedOrigin = "https://widget.example.test";
const widgetFrame = document.querySelector("#payment-widget");

window.addEventListener("message", (event) => {
  if (event.origin !== trustedOrigin) return;
  if (event.source !== widgetFrame.contentWindow) return;

  const message = event.data;

  if (
    message === null ||
    typeof message !== "object" ||
    Array.isArray(message)
  ) {
    return;
  }

  if (message.version !== 1 || message.type !== "PAYMENT_STATUS") {
    return;
  }

  if (
    message.payload === null ||
    typeof message.payload !== "object" ||
    typeof message.payload.status !== "string"
  ) {
    return;
  }

  const allowedStatuses = new Set(["pending", "completed", "failed"]);
  if (!allowedStatuses.has(message.payload.status)) return;

  handlePaymentStatus(message.payload.status);
});
~~~

This is a skeleton example. Production applications must thoroughly validate lengths, identifiers, enums, and state transitions. Do not call sensitive APIs simply because a message has a valid type.

### 3.1 Exact origin matching

Use fixed origin strings or an allowlist:

~~~javascript
const allowedOrigins = new Set([
  "https://widget.example.test",
  "https://login.example.test"
]);

if (!allowedOrigins.has(event.origin)) {
  return;
}
~~~

Do not use substring or suffix matching:

~~~javascript
if (event.origin.includes("example.test")) {
  process(event.data);
}

if (event.origin.endsWith("example.test")) {
  process(event.data);
}
~~~

Hostnames such as `evil-example.test` or `example.test.attacker.invalid` can bypass weak matching. Do not write custom regexes to parse URLs when you can compare the serialized origin against an allowlist.

### 3.2 Scheme and port are also part of the origin

Checking only the hostname may inadvertently accept HTTP instead of HTTPS or an unauthorized port.

~~~javascript
const sender = new URL(event.origin);

if (
  sender.protocol === "https:" &&
  sender.hostname === "widget.example.test" &&
  sender.port === ""
) {
  // Origin matches HTTPS policy and default port.
}
~~~

For small allowlists, exact origin string matching is usually simpler and less error-prone.

### 3.3 Checking event.source

If a host embeds two iframes from the same origin, checking only `event.origin` can accept messages from the wrong functional iframe.

~~~javascript
const paymentFrame = document.querySelector("#payment-frame");

window.addEventListener("message", (event) => {
  if (event.origin !== "https://pay.example.test") return;
  if (event.source !== paymentFrame.contentWindow) return;

  processPaymentMessage(event.data);
});
~~~

`event.source` is especially helpful when a single origin serves multiple apps or multiple iframes with different privilege levels.

### 3.4 Do not rely on isTrusted

`event.isTrusted` does not replace checking origin, source, and schema. It does not prove the sender is a specific application or that the message is authorized to trigger a business action.

## 4. targetOrigin and wildcards

A common mistake is sending sensitive data using a wildcard:

~~~javascript
popup.postMessage(
  { type: "AUTH_RESULT", token: accessToken },
  "*"
);
~~~

A wildcard allows message delivery regardless of the target window's current origin. If the popup or iframe navigates, data can reach the wrong document.

Prefer a specific target origin:

~~~javascript
popup.postMessage(
  { type: "AUTH_RESULT", code: authorizationCode },
  "https://login.example.test"
);
~~~

If the origin does not match, the browser does not deliver the message to that document. Do not switch to a wildcard just to work around integration bugs; inspect the window's URL and lifecycle instead.

### 4.1 The opaque origin case

A sandboxed iframe without `allow-same-origin` can have an opaque origin. Some cases sending messages to an opaque origin require `targetOrigin` to be `"*"` because there is no origin tuple to specify.

If the design necessitates using a wildcard:

- Do not send high-value secrets or tokens.
- Verify `event.source` is the exact expected iframe.
- Use a bounded handshake that is accepted only once.
- Issue a `MessageChannel` when appropriate.
- Validate all messages after creating the channel.
- Restrict iframe capabilities via `sandbox`.

A wildcard does not become safe simply because an iframe has `sandbox`. Evaluate the iframe's content, navigation capabilities, and how capabilities are granted.

### 4.2 Do not rely on confusing defaults

Modern overloads of `postMessage` can accept an options object. When sending data cross-origin, explicitly declare the target origin rather than relying on defaults or hard-to-read configuration strings.

## 5. Designing a message schema

Do not send free-form strings and infer commands from prefixes. Use a stable schema:

~~~json
{
  "version": 1,
  "type": "PAYMENT_STATUS",
  "requestId": "req-7f12",
  "payload": {
    "status": "completed",
    "transactionId": "txn-42"
  }
}
~~~

| Field | Purpose |
|---|---|
| `version` | Manages protocol changes |
| `type` | Identifies permitted message types |
| `requestId` | Correlates requests and responses |
| `payload` | Data for the message type |
| `sequence` | Controls ordering if needed |
| `timestamp` | Assists diagnostics; does not prove freshness |
| `nonce` | Used in handshakes or replay protection per design |

### 5.1 Type allowlist

~~~javascript
const allowedTypes = new Set([
  "READY",
  "RESIZE",
  "PAYMENT_STATUS",
  "CLOSE"
]);

if (!allowedTypes.has(message.type)) return;
~~~

Never invoke functions dynamically based on sender data, such as `window[message.action]()` or `api[message.method](message.payload)`, without a strict allowlist and tight parameter validation.

### 5.2 Per-type validation

Each message type should define:

- Required fields and data types.
- Valid enum values.
- Maximum length.
- Identifier format.
- Disallowed fields.
- Application states allowed to receive the message.

For example, `RESIZE` needs only a numeric height within a reasonable range. `PAYMENT_STATUS` needs a status in an enum and a valid transaction identifier.

### 5.3 Replay protection and duplicate messages

Timestamps supplied by the sender can be wrong or forged. If replay protection is required, use a single-use nonce, session-bound sequence number, or server-side state.

For state-changing messages:

- Use a unique `requestId`.
- Track processed requests.
- Design operations to be idempotent if possible.
- Validate state transitions.
- Verify permissions and transaction state on the server.
- Do not re-execute commands merely because a duplicate message arrived.

## 6. Security risks to test

### 6.1 Trusting all origins

~~~javascript
window.addEventListener("message", (event) => {
  updateAccount(event.data);
});
~~~

This handler checks neither sender, schema, nor permissions. An untrusted page can send data that causes the host to perform actions.

### 6.2 Origin matching by substring

~~~javascript
if (event.origin.indexOf("trusted.example") !== -1) {
  process(event.data);
}
~~~

Origin `https://trusted.example.attacker.invalid` can bypass substring checks. Compare exact origin strings.

### 6.3 Checking origin only, ignoring source

If multiple iframes share the same origin, messages from another context could be mistaken for messages from the trusted widget. Store the expected window reference and verify `event.source`.

### 6.4 Sending secrets with a wildcard

If the target window navigates before delivery, a wildcard can expose data to another origin. Use a specific `targetOrigin` and minimize sensitive data sent via messages.

### 6.5 Treating messages as privileged commands

Do not let messages directly delete accounts, change emails, confirm payments, create API keys, or access another tenant's data. The server must still enforce sessions, CSRF protection where applicable, authorization, and business rules.

### 6.6 DOM XSS from event.data

Message data may contain HTML controlled by the sender. Dangerous example:

~~~javascript
window.addEventListener("message", (event) => {
  document.querySelector("#output").innerHTML = event.data.html;
});
~~~

If the payload contains executable markup, the application can introduce DOM XSS. If only plain text display is needed, use `textContent`:

~~~javascript
window.addEventListener("message", (event) => {
  document.querySelector("#output").textContent =
    String(event.data);
});
~~~

If rich HTML is required, use a well-maintained sanitizer, an explicit allowlist, and consider Trusted Types. Origin validation does not make an HTML payload safe.

### 6.7 Prototype pollution and object merging

Do not arbitrarily merge message objects into state:

~~~javascript
Object.assign(appConfig, event.data);
~~~

Pick fields via an allowlist, validate the schema, and avoid unsafe recursive merges.

### 6.8 Confused deputy

A less-privileged iframe might ask the host to call an API using the user's session. If the host fails to verify intent, state, and business permissions, the host becomes a confused deputy. Restrict the protocol to necessary operations and enforce authorization on the server.

## 7. Sandboxed iframes and opaque origins

Example iframe:

~~~html
<iframe
  id="untrusted-widget"
  src="https://widget.example.test/embed"
  sandbox="allow-scripts">
</iframe>
~~~

When `sandbox` omits `allow-same-origin`, the document gets an opaque origin and `event.origin` may be `"null"`.

### 7.1 Do not trust origin null

The value `null` does not identify a unique website. Many different opaque origins serialize to `null`.

Do not use:

~~~javascript
if (event.origin === "null") {
  trustMessage(event.data);
}
~~~

Checking the source window remains important, and you must also evaluate navigation and the code permitted to run inside the iframe.

### 7.2 Grant least-privilege sandbox permissions

| Token | Effect |
|---|---|
| `allow-scripts` | Allows scripts in the iframe to run |
| `allow-forms` | Allows form submission |
| `allow-popups` | Allows opening popups |
| `allow-same-origin` | Preserves real origin instead of opaque origin |
| `allow-top-navigation` | Allows navigating the top-level browsing context per token scope |

Do not add tokens merely to make messaging work. Certain sandbox combinations significantly reduce isolation.

### 7.3 Testing navigation

An advanced test should:

1. Load the iframe from a trusted origin.
2. Save the `contentWindow` reference.
3. Send a valid message.
4. Navigate the iframe to another origin.
5. Send a message after navigation.
6. Verify the old `targetOrigin` does not deliver the message to the new document.
7. Verify the receiver rejects messages with the wrong origin or source.

`WindowProxy` can continue representing the browsing context across navigations. Do not assume the `source` reference changes automatically; check both origin and handshake state.

## 8. MessageChannel

`MessageChannel` creates two connected `MessagePort` instances. Each context receives one port and communicates over a dedicated channel.

Host sends a port to the iframe:

~~~javascript
const frame = document.querySelector("#widget");
const channel = new MessageChannel();

channel.port1.addEventListener("message", (event) => {
  handleWidgetMessage(event.data);
});

channel.port1.start();

frame.contentWindow.postMessage(
  { type: "INIT", version: 1 },
  "https://widget.example.test",
  [channel.port2]
);
~~~

Iframe receives the port:

~~~javascript
window.addEventListener("message", (event) => {
  if (event.origin !== "https://app.example.test") return;
  if (event.source !== window.parent) return;

  if (
    event.data === null ||
    typeof event.data !== "object" ||
    event.data.type !== "INIT" ||
    event.data.version !== 1
  ) {
    return;
  }

  const port = event.ports[0];
  if (!port) return;

  port.onmessage = (messageEvent) => {
    handleHostMessage(messageEvent.data);
  };

  port.start();
}, { once: true });
~~~

This is a skeleton example. Port count, schema, handshake, and lifecycle must be checked. If `INIT` can arrive repeatedly, reject the new port or close the old channel cleanly.

### 8.1 Ports do not replace initial authentication

After transfer, messages over a port do not carry the same origin/source verification model as initial window messages. Possession of the port acts as a capability.

- Transfer ports only after verifying the sender and handshake state.
- Restrict message types permitted over the port.
- Close ports when the iframe unloads, navigates, or integration finishes.
- Do not treat a port as unrestricted access to every host API.

### 8.2 Handshake and stale connections

Handshakes should have explicit states such as `idle`, `connecting`, `connected`, and `closed`. Accept `INIT` only when in the appropriate state.

A single-use random nonce can be used to correlate requests and responses. Nonces must be generated from a cryptographically secure random source when used for security purposes; do not use `Math.random` as a security token. When establishing a new connection, close the old port and invalidate request identifiers from the prior session.

## 9. Popups, opener, and COOP

Popups are often opened with `window.open()`:

~~~javascript
const authWindow = window.open(
  "https://login.example.test/authorize",
  "auth",
  "popup,width=480,height=640"
);
~~~

The login page can send results back to the opener:

~~~javascript
window.opener.postMessage(
  { type: "AUTH_COMPLETE", code: "temporary-code" },
  "https://app.example.test"
);
~~~

The host checks origin and source:

~~~javascript
window.addEventListener("message", (event) => {
  if (event.origin !== "https://login.example.test") return;
  if (event.source !== authWindow) return;

  if (
    event.data === null ||
    typeof event.data !== "object" ||
    event.data.type !== "AUTH_COMPLETE"
  ) {
    return;
  }

  completeLogin(event.data.code);
});
~~~

Validate the code format, request correlation, expiration, and state; final authentication must complete on the server. Do not treat an `AUTH_COMPLETE` message as proof of a successful login.

### 9.1 COOP and noopener

`noopener` or Cross-Origin-Opener-Policy (COOP) can sever the opener relationship or change the browsing context group. Popups may be unable to access `window.opener` as expected.

Test popups with production-like COOP response headers. Do not remove `noopener` or relax COOP just to fix a poorly designed messaging flow.

### 9.2 Do not pass long-lived access tokens

Prefer short-lived, single-use authorization codes bound to `state`/PKCE according to the login protocol. The host exchanges the code with the server and verifies callback state. Do not transmit passwords, refresh tokens, or long-lived access tokens over messages if a safer design exists.

## 10. postMessage, cookies, CSRF, and SOP

`postMessage` does not share cookies directly. Cookies remain governed by domain, path, `Secure`, `HttpOnly`, `SameSite`, and browser rules.

However, a message can prompt the host to send requests to the server with the user's session cookie. This is where CSRF and authorization must be evaluated.

### 10.1 Messages are not CSRF tokens

An allowlisted origin does not prove the user intentionally initiated an action. If the host uses session cookies to send requests on behalf of the user, the server still needs appropriate CSRF protection.

Do not substitute `event.origin` for a CSRF token. Origin validation in a message handler and CSRF validation on the server protect different boundaries.

### 10.2 SameSite does not replace message validation

`SameSite` controls cookie transmission in certain cross-site contexts. It does not authenticate a `postMessage` sender. Two same-site subdomains can still be different origins.

Therefore, always check origin, source, and schema even when cookies use `SameSite=Lax` or `Strict`.

### 10.3 SOP still applies

`postMessage` is an intentional data-exchange API. It does not disable SOP and does not allow the sender to read the receiver's DOM directly. Each side receives a payload and decides independently whether to trust and process it.

## 11. Two-origin test harness

Cross-origin testing requires two genuinely different origins. Different ports also produce different origins.

Local lab example:

- Host app: `http://localhost:3000`.
- Widget: `http://localhost:4000`.
- Attacker simulation: `http://localhost:5000`.

Changing only the path does not create a cross-origin scenario if scheme, host, and port remain identical.

### 11.1 Host page

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>postMessage host lab</title>
</head>
<body>
  <iframe id="widget" src="http://localhost:4000/widget.html"></iframe>
  <pre id="log"></pre>
  <script src="/host.js"></script>
</body>
</html>
~~~

### 11.2 Host-side receiver

~~~javascript
const widget = document.querySelector("#widget");
const log = document.querySelector("#log");
const widgetOrigin = "http://localhost:4000";

function writeLog(message) {
  log.textContent += String(message) + "\n";
}

window.addEventListener("message", (event) => {
  if (event.origin !== widgetOrigin) {
    writeLog("Rejected: origin");
    return;
  }

  if (event.source !== widget.contentWindow) {
    writeLog("Rejected: source");
    return;
  }

  const message = event.data;

  if (
    message === null ||
    typeof message !== "object" ||
    Array.isArray(message)
  ) {
    writeLog("Rejected: shape");
    return;
  }

  if (message.version !== 1 || message.type !== "READY") {
    writeLog("Rejected: type or version");
    return;
  }

  writeLog("Accepted: widget ready");
});
~~~

### 11.3 Widget sender

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Widget lab</title>
</head>
<body>
  <button id="send">Send READY</button>
  <script>
    document.querySelector("#send").addEventListener("click", () => {
      window.parent.postMessage(
        { version: 1, type: "READY" },
        "http://localhost:3000"
      );
    });
  </script>
</body>
</html>
~~~

### 11.4 Attacker simulation

Create a page on a third origin and send a forged message:

~~~javascript
window.parent.postMessage(
  { version: 1, type: "READY" },
  "http://localhost:3000"
);
~~~

Open the host in a popup or create another iframe pointing to the attacker page. Confirm the handler rejects it due to origin or source mismatch. An ordinary message from an untrusted origin is sufficient to test origin validation; an XSS payload is unnecessary.

## 12. Security test matrix

| ID | Scenario | Expected result |
|---|---|---|
| PM-01 | Allowlisted origin, valid source, valid schema | Accepted |
| PM-02 | Origin outside allowlist | Rejected |
| PM-03 | Hostname similar to trusted domain | Rejected |
| PM-04 | Same hostname but different scheme | Rejected if scheme is not permitted |
| PM-05 | Same hostname but different port | Rejected if port is not permitted |
| PM-06 | Valid origin but source is a different iframe | Rejected |
| PM-07 | Valid source but origin after navigation is invalid | Rejected |
| PM-08 | `event.data` is null, primitive, or invalid-schema array | Rejected |
| PM-09 | Unknown message type | Rejected |
| PM-10 | Unsupported version | Rejected or explicitly negotiated |
| PM-11 | Payload exceeds size limit | Rejected cleanly |
| PM-12 | Duplicate message with same `requestId` | Not executed a second time |
| PM-13 | Message arrives in invalid state | Rejected |
| PM-14 | Sender transmits HTML string | Rendered as text, not executed |
| PM-15 | Sandboxed iframe has opaque origin | Not trusted solely because origin is `null` |
| PM-16 | `MessageChannel` receives port outside handshake | Rejected or port closed |
| PM-17 | Popup closed before callback | Timeout/close handled without crashing |
| PM-18 | Popup or iframe navigates during handshake | Safely aborted or reset |
| PM-19 | Message requests sensitive action | Server still checks authorization and CSRF |
| PM-20 | Rapidly repeated messages | Rate-limited or processing-bounded |

### 12.1 Testing targetOrigin

Send messages with valid, invalid, and wildcard `targetOrigin`. Navigate the target window to a third origin before sending. Confirm a message with the old `targetOrigin` is not delivered to the new document.

### 12.2 Testing event.origin and event.source independently

Create two iframes on the same origin. Allow only the first iframe. Send a message from the second iframe. The origin check will pass, but the source check must fail.

### 12.3 Testing invalid data

Send `null`, strings, numbers, arrays, objects missing `type`, unknown types, old versions, wrong payload types, overly long strings, deeply nested objects, and malformed identifiers.

The handler must reject safely without breaking the listener or mutating state.

### 12.4 Testing navigation races

Verify that `targetOrigin` restricts recipients, `event.origin` is checked, `event.source` matches the expected context, old handshakes are invalidated, and old ports are closed after navigation.

### 12.5 Testing XSS sinks

Send a lab HTML string:

~~~text
<img src=x onerror=alert(1)>
~~~

If the UI only needs to display text, the string must appear as a text node. No event handlers may execute. Use the console and DOM inspector to confirm.

## 13. Automating with Playwright

Browser automation can spin up local origins and verify that handlers accept or reject messages. Skeleton example:

~~~javascript
import { test, expect } from "@playwright/test";

test("accepts message from the expected widget", async ({ page }) => {
  await page.goto("http://localhost:3000");

  const frame = page.frameLocator("#widget");
  await frame.locator("#send").click();

  await expect(page.locator("#log")).toContainText(
    "Accepted: widget ready"
  );
});

test("rejects message from an untrusted origin", async ({ page }) => {
  await page.goto("http://localhost:3000");

  await page.evaluate(() => {
    const attacker = document.createElement("iframe");
    attacker.src = "http://localhost:5000/attacker.html";
    document.body.appendChild(attacker);
  });

  await expect(page.locator("#log")).toContainText(
    "Rejected: origin"
  );
});
~~~

This is an illustrative skeleton. The fixture must serve three local origins and ensure the attacker page sends its message after loading. Do not use fixed sleeps for synchronization; use events, locators, or state conditions.

### 13.1 Unit tests and browser integration tests

Unit tests check the schema validator using object fixtures. Browser integration tests must verify:

- The browser actually creates a `MessageEvent`.
- Origins are serialized accurately.
- `event.source` references the right browsing context.
- `targetOrigin` behaves properly across navigation.
- Sandboxed iframes and popups obey policy.
- `MessageChannel` transfers ports as designed.

Unit tests do not replace tests that depend on browser lifecycle.

### 13.2 Test evidence

Each test should record host/sender origins, browsing context type, `targetOrigin`, `event.origin`, source expectation, message type/version, accept/reject outcome, before/after state, browser/version, and console errors. Use mock fixtures; do not store tokens or personal data.

## 14. CSP, frame policy, sandbox, and COOP

`postMessage` is part of the browser integration design. Other mechanisms can affect embedding or relationships between windows:

- `frame-src` restricts which sources the current page is allowed to embed.
- `frame-ancestors` restricts which origins are allowed to embed the current page.
- Iframe `sandbox` restricts scripts, forms, popups, navigation, and origin.
- COOP can separate browsing context groups and affect `opener`.
- Trusted Types help restrict certain data flows into HTML sinks in supporting browsers.

Trusted Types do not validate the sender or message schema. CSP also does not replace origin validation. When a test fails, check actual response headers before loosening defensive policies.

## 15. Troubleshooting failed tests

When a message does not arrive or is rejected, inspect in order:

1. Have both browsing contexts finished loading?
2. What are the scheme, hostname, and port of each URL?
3. Does `targetOrigin` match the current destination origin?
4. Is `event.origin` in the allowlist?
5. Is `event.source` the exact `WindowProxy`?
6. Was the listener registered before sending?
7. Does `event.data` match the schema and version?
8. Is the iframe sandboxed or given an opaque origin?
9. Is the popup/opener affected by COOP or `noopener`?
10. Did the handler throw an exception or hit an invalid state transition?
11. Was the `MessagePort` transferred and started properly?
12. Did CSP block a required iframe or script?

Do not fix issues by removing origin checks or changing `targetOrigin` to a wildcard. Find the faulty condition in the URL, handshake, or lifecycle.

## 16. Common implementation mistakes

### 16.1 Using wildcards for every message

Wildcards can deliver messages to a document no longer on the expected origin. Use a specific `targetOrigin` whenever possible.

### 16.2 Checking only event.origin

One origin may serve multiple iframes. Verify `event.source` to pinpoint the exact context.

### 16.3 Checking origin via substring

Weak matching can accept attacker-controlled hostnames. Use exact matching.

### 16.4 Trusting origin null

`null` is the serialization of an opaque origin, not a unique identity.

### 16.5 Parsing messages by guessing

Use `version`, `type`, schema, and allowlists to prevent misinterpreting commands.

### 16.6 Using messages in place of authorization

A valid sender does not mean the user is authorized to perform every action. The server must still verify permissions and state.

### 16.7 Passing messages into innerHTML

Structured clone does not make strings safe for HTML. Use `textContent` or a sanitizer/Trusted Types.

### 16.8 Not handling duplicate messages

Use `requestId`, idempotency, and state transitions for side-effecting actions.

### 16.9 Failing to close old MessagePorts

Close ports when a session ends, on navigation, or during a new handshake.

### 16.10 Testing on the same origin

Changing only the path does not create a cross-origin test. Use different hosts or ports and verify origins in the browser.

### 16.11 Calling handlers directly only in unit tests

Unit tests do not verify `targetOrigin`, `event.origin`, `event.source`, or browser lifecycle. Integration tests with real windows and iframes are required.

### 16.12 Ignoring COOP and sandbox

Local tests lacking production headers may pass while production fails. Use production-like configurations.

## 17. postMessage review checklist

- [ ] Sender specifies an exact `targetOrigin`.
- [ ] Tokens or sensitive data are not sent using a wildcard.
- [ ] Receiver checks `event.origin` against an exact allowlist.
- [ ] Receiver verifies `event.source` against the expected browsing context.
- [ ] Substrings, weak regexes, or bare hostnames are not used to validate origins.
- [ ] Clear message schema, version, and type allowlist are defined.
- [ ] Payload types, lengths, and enums are validated.
- [ ] Size limits and processing rate limits are enforced.
- [ ] State is verified before executing actions.
- [ ] Duplicate messages do not trigger side effects twice.
- [ ] Data is not rendered with `innerHTML` or executed dynamically.
- [ ] Messages do not replace authorization or CSRF protection.
- [ ] Sandboxed iframes grant least-privilege tokens.
- [ ] Opaque origin `null` is not treated as a trusted identity.
- [ ] Navigation and stale handshakes are handled.
- [ ] `MessageChannel` is issued only after a valid handshake.
- [ ] Ports are closed when connections end.
- [ ] Popup tests account for `noopener` and COOP.
- [ ] Integration tests use at least two genuinely different origins.
- [ ] Tests cover wrong origin, wrong source, wrong schema, and malformed payloads.
- [ ] Tests verify XSS sinks and confirm outputs render safely.
- [ ] Tests use production-like configuration and record browser/version.

## 18. Practice exercises

Perform these in a local lab or an environment you control.

### Exercise 1: Verify origins

Run the host on port 3000 and the widget on port 4000. Send a message from the widget to the host. Record `event.origin` and confirm the two URLs have different origins because their ports differ.

### Exercise 2: Compare targetOrigin

Send messages with valid, invalid, and wildcard `targetOrigin`. Navigate the iframe before sending. Record which document receives the message.

### Exercise 3: Detect substring bugs

Create a mock origin whose hostname contains the trusted domain string without being on the allowlist. Confirm exact matching rejects it and test detecting a weak substring matcher.

### Exercise 4: Check event.source

Create two iframes on the same origin. Register only one iframe as a trusted source. Send a message from the other iframe and confirm the handler rejects it.

### Exercise 5: Validate schema

Send messages with wrong types, missing fields, unknown types, old versions, overly long payloads, and deeply nested objects. Confirm no state mutation or unhandled exceptions occur.

### Exercise 6: Test navigation

Load a valid widget, start a handshake, and then navigate the iframe to another origin. Confirm stale messages and old ports cannot perform new actions.

### Exercise 7: Sandboxed iframes

Compare iframes with and without `allow-same-origin`. Observe `event.origin`. Confirm the `null` origin is not accepted as a trusted origin.

### Exercise 8: MessageChannel

Establish a channel after a handshake. Try repeating `INIT`, transferring an invalid port, and sending messages after closing the port. Confirm the state machine rejects invalid cases.

### Exercise 9: DOM XSS

Send a lab HTML string via a message and render it in the host. Compare `innerHTML` against `textContent`. Confirm safe rendering creates no executable elements.

### Exercise 10: Server-side authorization

Send a message requesting a data update from an allowlisted sender lacking business permissions. Confirm the server rejects it despite valid origin and source.

## 19. Self-check questions

**1. What does postMessage allow?**

It allows browsing contexts to exchange data intentionally, even across origins, without granting direct DOM read access across SOP.

**2. How does targetOrigin differ from event.origin?**

`targetOrigin` restricts the receiving origin on the sender side. `event.origin` reports the sender's origin at the time of sending on the receiver side.

**3. Why must event.source be checked?**

To verify the message came from the exact iframe or popup the application expects, especially when multiple contexts share the same origin.

**4. Why not use substrings to check origins?**

Attacker-controlled hostnames can contain the trusted hostname string. Exact matching prevents this mistake.

**5. What does a null origin mean?**

It typically represents an opaque origin. Many different opaque origins can serialize to `null`, so this value cannot serve as a unique identity.

**6. Does structured clone validate data?**

No. It defines how data is cloned between contexts; it does not prove sender identity or business validity.

**7. Does MessageChannel replace origin validation?**

No. You must validate the sender and handshake before transferring a port, and continue validating messages per protocol afterward.

**8. Why does postMessage not replace CSRF protection?**

A message can prompt the host to send requests using session cookies. The server must still check CSRF and authorization.

**9. Can XSS be concluded solely from receiving HTML via a message?**

No. You must determine whether the data enters an executable sink. If displayed using `textContent`, HTML strings render as plain text.

**10. What conditions are needed for cross-origin tests?**

Two browsing contexts must have genuinely different origins—differing in scheme, host, or port. Changing only the path does not create a cross-origin scenario.

## Key takeaways

`postMessage` is a data-exchange channel across browsing context boundaries. Senders must restrict recipients using an exact `targetOrigin`; receivers must validate `event.origin`, `event.source`, and schema before processing. A valid origin does not grant business authorization by itself. Message data remains untrusted and can cause XSS if passed into unsafe DOM sinks. Advanced testing must cover navigation, sandboxed iframes, opaque origins, popups/COOP, `MessageChannel`, replays, malformed payloads, and server-side authorization. Use a test harness with genuinely different origins to verify browser behavior.

## References

- [WHATWG HTML Standard: Web Messaging](https://html.spec.whatwg.org/multipage/web-messaging.html)
- [MDN: Window.postMessage()](https://developer.mozilla.org/en-US/docs/Web/API/Window/postMessage)
- [MDN: MessageEvent](https://developer.mozilla.org/en-US/docs/Web/API/MessageEvent)
- [MDN: MessageChannel](https://developer.mozilla.org/en-US/docs/Web/API/MessageChannel)
- [MDN: MessagePort](https://developer.mozilla.org/en-US/docs/Web/API/MessagePort)
- [MDN: HTMLIFrameElement sandbox](https://developer.mozilla.org/en-US/docs/Web/HTML/Element/iframe#sandbox)
- [MDN: Cross-Origin-Opener-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Opener-Policy)
- [OWASP: HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html)
- [Playwright: Frames](https://playwright.dev/docs/frames)
- [Playwright: Browser contexts](https://playwright.dev/docs/browser-contexts)
