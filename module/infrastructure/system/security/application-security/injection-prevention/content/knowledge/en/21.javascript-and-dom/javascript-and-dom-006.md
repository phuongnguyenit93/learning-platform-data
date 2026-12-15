# postMessage origin check

## Learning Objectives

After this lesson, you can:

- Explain the mechanism of cross-window, iframe, or popup communication via `window.postMessage`, and why data received through the `message` event must be treated as **untrusted**.
- Distinguish **sender-side `targetOrigin`** from **receiver-side `event.origin`**; understand that both protect different boundaries.
- Accurately verify **origin, source, message type, schema, `requestId`, communication session, and operation permissions** before processing a message.
- Analyze risks when using `targetOrigin: "*"`, checking hostnames by substring, ignoring protocol/port, trusting `event.data`, or replying with uncontrolled origins.
- Build parent–iframe communication flows in JavaScript/TypeScript with a message contract, origin allowlist, `event.source`, and safe DOM API handling.
- Recognize tricky cases: popups navigating pages, iframes navigating after initialization, `about:blank`, `data:`, sandboxed iframes with **opaque origin** `"null"`, multiple iframes on the same origin, and IDNs.
- Separate **origin check** from **authorization**, **data validation**, **output encoding**, **HTML/DOM injection**, and privilege/operation restrictions.
- Design unit tests, real two-origin integration tests, and code review checklists for `postMessage`.

This lesson belongs to the **JavaScript and DOM** chapter of module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. The module addresses injection when untrusted data is interpreted as commands, queries, or executable syntax: SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection. Here, the critical boundary is **data from another browsing context → JavaScript/DOM logic in the receiving page**. Although `postMessage` is a legitimate cross-origin communication mechanism, trusting a wrong-source message or passing payloads into DOM sinks can create security flaws.

## 1. Why is `postMessage` needed?

Browsers enforce the **Same-Origin Policy** to restrict direct access between pages of different origins. However, a website sometimes needs controlled exchange with:

- Payment iframes or iframes displaying partner-operated widgets.
- Login popups, account linking, or completing an authorization step.
- Embedded iframes for document previews.
- Shell applications hosting micro-frontends on another origin.
- Main sites and admin tools separated into distinct origins.

`window.postMessage` allows sending a value via the **structured clone** mechanism to another window, even when the two windows have different origins.

Structural example:

~~~text
https://app.example             https://widget.partner.example
┌──────────────────┐           ┌─────────────────────────────┐
│ Parent page      │           │ Embedded iframe             │
│                  │  message  │                             │
│ postMessage(...) ├──────────>│ addEventListener("message") │
│                  │ <─────────┤ postMessage(...)            │
└──────────────────┘  message  └─────────────────────────────┘
~~~

**Point to remember:** The API allowing messages to be **sent** does not mean every **received** message is trustworthy. Other windows can call `postMessage` on a window to which they hold a reference; the browser attaches metadata helping the recipient identify the source based on properties at send time.

## 2. What components make up a message?

On the sender side:

~~~js
targetWindow.postMessage(messageData, targetOrigin);
~~~

On the receiver side:

~~~js
window.addEventListener("message", (event) => {
  console.log(event.origin);
  console.log(event.source);
  console.log(event.data);
});
~~~

| Component | Meaning | Policy |
| --- | --- | --- |
| `targetWindow` | Window requested to receive message: iframe/popup/parent | Select the known target window object |
| `messageData` | Payload structured-cloned on send | Do not send secrets or out-of-scope privileges |
| `targetOrigin` | Required origin of **target page at send time** | Specify exact origin whenever possible |
| `event.origin` | Origin of **sender at time `postMessage` is called** | Exact match against trusted allowlist |
| `event.source` | Reference to source window, when provided | Match against the specific expected window |
| `event.data` | Content controlled by sender | Validate schema, action, bounds, and permissions |
| `event.ports` | Transferred `MessagePort`s | Control lifecycle/capabilities; do not trust by default |

Four important points:

1. `origin` is a **browser-attached source property on the message event**, not a client-stuffed `origin` field inside `event.data`.
2. `event.source` identifies the **window**, not proving code running in that window remains trusted after navigation.
3. `event.data` remains **untrusted data**, even when `event.origin` is valid.
4. Wildcard `*` in `targetOrigin` performs no authentication; it relaxes origin acceptance conditions on the receiving side.

## 3. What exactly is an origin?

For HTTP(S) web URLs, an origin essentially consists of **scheme, hostname, and effective port**.

Examples:

| URL | Canonical origin | Same origin as `https://app.example`? |
| --- | --- | --- |
| `https://app.example/home` | `https://app.example` | Yes |
| `https://app.example/order?id=1` | `https://app.example` | Yes |
| `https://app.example:443/home` | `https://app.example` | Yes, default HTTPS port |
| `http://app.example/home` | `http://app.example` | No, different scheme |
| `https://app.example:8443/home` | `https://app.example:8443` | No, different port |
| `https://shop.app.example/home` | `https://shop.app.example` | No, different subdomain |
| `https://app.example.attacker.test` | `https://app.example.attacker.test` | No, different hostname |

**Paths, query strings, and fragments are not part of the origin.** If you need to restrict a widget to a specific page on the same origin, an origin check does **not** prove which path the sender is on. You need authorization of pages, handshake/capability protocols, sessions, or separating origins by trust tier.

Never use prefix/suffix string comparisons on URLs or hostnames to replace exact origin checks.

## 4. What does an origin check protect?

Suppose a parent at `https://app.example` only accepts results from a partner iframe at `https://widget.partner.example`.

A receiver should accept only if:

~~~js
event.origin === "https://widget.partner.example"
~~~

Exact comparison rejects:

- `http://widget.partner.example` (different scheme).
- `https://widget.partner.example:8443` (different port).
- `https://widget.partner.example.attacker.test` (hostname not an approved origin).
- `https://other.partner.example` (different subdomain).
- `"null"` (opaque origin, carrying no host identity to accept).

However, an origin check **does not automatically verify** that a message has the right function, usage permissions, or valid values. A valid partner origin can send the wrong type, suffer XSS, be misconfigured, or host multiple widgets with differing privileges. Thus origin is **one layer**, not the entire trust decision.

## 5. Anti-pattern: failing to check `event.origin`

Intentionally unsafe example:

~~~js
window.addEventListener("message", (event) => {
  document.querySelector("#status").innerHTML = event.data.message;
});
~~~

There are two independent flaws:

1. **No sender verification**: any window able to send a message to the receiver can affect this content.
2. **Using an HTML parsing sink**: `event.data.message` is converted to markup via `innerHTML` instead of being displayed as text.

A safer approach when only text notifications are needed:

~~~js
const TRUSTED_ORIGIN = "https://widget.partner.example";
const partnerFrame = document.querySelector("#partner-frame");

window.addEventListener("message", (event) => {
  if (event.origin !== TRUSTED_ORIGIN) return;
  if (event.source !== partnerFrame?.contentWindow) return;

  const data = event.data;
  if (!data || typeof data !== "object" || Array.isArray(data)) {
    return;
  }
  if (data.type !== "STATUS_TEXT" ||
      typeof data.message !== "string" ||
      data.message.length > 200) {
    return;
  }

  document.querySelector("#status").textContent = data.message;
});
~~~

This example illustrates separating **source + structure + sink**. Real applications also require rejecting extra fields, session binding, message-type permissions, rate limiting, and proper null DOM handling.

## 6. Origin checks must be exact, never substrings

Some error-prone checks:

~~~js
// INTENTIONALLY UNSAFE: longer strings can contain the trusted domain.
if (event.origin.includes("partner.example")) {
  handle(event.data);
}
~~~

~~~js
// INTENTIONALLY UNSAFE: prefix does not uniquely identify an origin.
if (event.origin.startsWith("https://partner.example")) {
  handle(event.data);
}
~~~

~~~js
// INTENTIONALLY UNSAFE: checking hostname alone can ignore scheme/port.
if (new URL(event.origin).hostname === "widget.partner.example") {
  handle(event.data);
}
~~~

These approaches can accept origins outside the approved list or miss scheme/port requirements mandated by policy.

Preferred approach:

~~~js
const ALLOWED_ORIGINS = new Set([
  "https://widget.partner.example",
  "https://checkout.partner.example"
]);

function isAllowedOrigin(origin) {
  return ALLOWED_ORIGINS.has(origin);
}
~~~

**Only place origins with genuinely identical privileges into the same allowlist.** If a reporting widget and a payment widget have different privileges, use **policies per message type and window**, not just a single shared `Set`.

## 7. Configure origins by environment, not from client data

In production code, frontends may run across development, staging, and production:

~~~text
Development: https://app.dev.example
Staging:     https://app.staging.example
Production:  https://app.example
~~~

Do not default `window.location.origin` as a **partner origin** if the partner is not same-origin. Never take origin allowlist values from query parameters or self-declared `event.data.origin` from the sender.

Best practices:

- Configure exact origins per partner per deployment environment.
- Verify hostname, protocol, and port before releasing configuration.
- Never add `http://localhost:*` or `*` into production allowlists for debugging convenience.
- Do not accept an origin merely because it shares a parent domain.
- When multiple origins are required, define a **privilege map by origin and action**.
- When changing tenants/partners, update policies on the server or trusted manifest rather than taking raw domains from requests.

## 8. `targetOrigin` on the sending side

Senders typically write:

~~~js
iframe.contentWindow.postMessage(
  { type: "INIT", locale: "vi" },
  "https://widget.partner.example"
);
~~~

`targetOrigin` serves this purpose: the browser delivers the message to the target window only if **the target window's current origin** matches the condition. If the iframe has navigated to a different origin, the message must not be delivered to that page.

Conversely:

~~~js
// NOT RECOMMENDED when payload is sensitive.
iframe.contentWindow.postMessage(
  { type: "INIT", accountInfo: sensitiveData },
  "*"
);
~~~

With `"*"`, the browser does not require the target origin to match an approved origin. A window can navigate over time; if the target content at send time is no longer the partner, data risks being sent to the wrong place.

**Rule:** When the target origin is known, **pass the exact origin string**. Never use wildcard just to bypass integration errors.

## 9. Distinguishing `targetOrigin` from `event.origin`

| Property | Side using it | Question | If omitted |
| --- | --- | --- | --- |
| `targetOrigin` | **Sender** calling `postMessage` | Which origin may receive the message? | Data sent to wrong origin after navigation or wrong window |
| `event.origin` | **Receiver** in `message` handler | Which origin did the sender come from? | Accepting directives from out-of-allowlist origins |
| `event.source` | **Receiver** | Which exact window sent it? | Another same-origin window can impersonate the role |
| `event.data` schema | **Receiver** | Which action does the message request, is payload valid? | Out-of-contract execution or DOM injection |
| Authorization | **Application** | Is principal/tenant/role allowed to perform the action? | Unauthorized actions despite valid origin |

A sender passing a proper `targetOrigin` **does not force the receiver to check origin**. A receiver checking `event.origin` **does not stop other senders using `targetOrigin: "*"` from leaking data**.

Both sides must do their part.

## 10. Checking `event.source`: matching the exact window

If a parent embeds two different iframes, both may run on the same origin; or multiple same-origin popups may exist. A receiver relying solely on origin cannot distinguish **which party is authorized to send which message type**.

Example:

~~~js
const shippingFrame = document.getElementById("shipping-frame");
const billingFrame = document.getElementById("billing-frame");

const SHIPPING_ORIGIN = "https://widget.partner.example";
const BILLING_ORIGIN = "https://billing.partner.example";

window.addEventListener("message", (event) => {
  if (event.origin === SHIPPING_ORIGIN &&
      event.source === shippingFrame?.contentWindow) {
    handleShippingMessage(event.data);
    return;
  }

  if (event.origin === BILLING_ORIGIN &&
      event.source === billingFrame?.contentWindow) {
    handleBillingMessage(event.data);
  }
});
~~~

**Do not use `event.source` alone.** An iframe can navigate from a trusted page to an untrusted page while still matching the same `WindowProxy` reference. Checking only `source` without `origin` lacks constraint.

**Do not use `event.origin` alone** when that origin hosts multiple pages/apps with different roles and you need to identify the specific frame/popup.

## 11. Structured clone does not mean payload is verified

`postMessage` uses the **structured clone** mechanism for API-supported data, so payloads can be strings, objects, arrays, `ArrayBuffer`s, and suitable types. This is **not** a source authentication or business validation mechanism.

For example, the receiver gets:

~~~js
window.addEventListener("message", event => {
  // event.data can be object, string, null, array...;
  // do not assume an object with expected fields.
});
~~~

A schema may define:

~~~json
{
  "type": "WIDGET_RESIZE",
  "requestId": "req_ab12",
  "height": 420
}
~~~

Contract conditions:

- `type` is an approved enum.
- `requestId` is a properly formatted string matching the communication session.
- `height` is an integer within permitted UI bounds.
- No extra fields outside schema.
- Only origin + source authorized for `WIDGET_RESIZE` are processed.
- Rate limiting exists if messages can be sent continuously.

Even with a valid origin, a message like `{"type":"WIDGET_RESIZE","height":999999}` must still be rejected or bounded per policy.

## 12. A narrow validator in JavaScript

~~~js
const ALLOWED_KEYS = new Set(["type", "requestId", "height"]);

function isPlainObject(value) {
  if (value === null || typeof value !== "object" ||
      Array.isArray(value)) {
    return false;
  }

  const proto = Object.getPrototypeOf(value);
  return proto === Object.prototype || proto === null;
}

function isResizeMessage(data) {
  if (!isPlainObject(data)) return false;

  const keys = Object.keys(data);
  if (keys.length !== 3 ||
      !keys.every(key => ALLOWED_KEYS.has(key))) {
    return false;
  }

  return data.type === "WIDGET_RESIZE" &&
    typeof data.requestId === "string" &&
    /^req_[A-Za-z0-9_-]{1,48}$/.test(data.requestId) &&
    Number.isInteger(data.height) &&
    data.height >= 160 &&
    data.height <= 1200;
}
~~~

Mechanism:

1. Rejects `null`, arrays, and non-object types.
2. Rejects out-of-contract fields, helping catch unexpected payloads.
3. Constrains type, identifier, and numeric bounds.
4. Does not execute any method/function by client-supplied field name.
5. Valid data is still **not processed** until origin/source and session checks pass.

**Limitation:** `isPlainObject` is a validation illustration; complex payloads can exhibit nuances across structured clone. For multi-type contracts, use a battle-tested schema validator and explicitly define handling for typed arrays, transferable objects, and nested objects. Never merge raw payloads into privileged state/config objects.

## 13. Complete flow: Parent sends INIT, iframe returns size

Assume a parent at `https://app.example` embeds an iframe at `https://widget.partner.example`. The tool only needs:

- Parent sends `INIT` with `requestId` and locale.
- Iframe responds `WIDGET_RESIZE` with a valid height.
- Parent updates a **numerically typed** style property, executing no scripts or HTML supplied by the iframe.

### 13.1. Parent HTML

~~~html
<iframe
  id="partner-widget"
  title="Partner widget"
  src="https://widget.partner.example/embed"
  referrerpolicy="strict-origin-when-cross-origin"
></iframe>
~~~

The `src` path is fixed in approved configuration. Attributes like `sandbox`, `allow`, and `referrerpolicy` must be chosen per feature/threat model; this example does not prescribe sandbox policy for every widget.

### 13.2. Parent-side JavaScript

~~~js
const WIDGET_ORIGIN = "https://widget.partner.example";
const widgetFrame = document.getElementById("partner-widget");

if (!(widgetFrame instanceof HTMLIFrameElement)) {
  throw new Error("Partner frame is unavailable");
}

let currentRequestId = null;

function startWidgetSession() {
  currentRequestId = "req_" +
    crypto.randomUUID().replaceAll("-", "");

  widgetFrame.contentWindow?.postMessage(
    {
      type: "PARENT_INIT",
      requestId: currentRequestId,
      locale: "vi"
    },
    WIDGET_ORIGIN
  );
}

widgetFrame.addEventListener("load", startWidgetSession);

window.addEventListener("message", (event) => {
  if (event.origin !== WIDGET_ORIGIN) return;
  if (event.source !== widgetFrame.contentWindow) return;
  if (!isResizeMessage(event.data)) return;
  if (event.data.requestId !== currentRequestId) return;

  widgetFrame.style.height = String(event.data.height) + "px";
});
~~~

Notes:

- Parent checks **exact origin** and **known iframe source**.
- Parent generates `requestId` itself, never letting the iframe pick the session code.
- `requestId` provides **session/request correlation**, not replacing origin authentication or authorization.
- Height is bounded; no raw string concatenation into `style`.
- When the iframe loads/navigates, parent creates a new `requestId`; stale non-matching messages are ignored.
- Real apps may also need timeouts, handling unresponsive iframes, listener cleanup, and rate limits.

**Important regarding navigation:** `iframe.contentWindow` can continue referencing the same browsing context after navigation. Checking `event.source` alone does not prove the content is still the partner page; always check `event.origin` as well and apply `targetOrigin` when sending.

### 13.3. Partner iframe-side JavaScript

~~~js
const PARENT_ORIGIN = "https://app.example";

function isInitMessage(data) {
  if (!data || typeof data !== "object" ||
      Array.isArray(data)) return false;

  const keys = Object.keys(data);
  if (keys.length !== 3 ||
      !keys.every(k => ["type", "requestId", "locale"].includes(k))) {
    return false;
  }

  return data.type === "PARENT_INIT" &&
    typeof data.requestId === "string" &&
    /^req_[A-Za-z0-9_-]{1,48}$/.test(data.requestId) &&
    data.locale === "vi";
}

window.addEventListener("message", (event) => {
  if (event.origin !== PARENT_ORIGIN) return;
  if (event.source !== window.parent) return;
  if (!isInitMessage(event.data)) return;

  const measuredHeight = Math.max(
    160, Math.min(1200, document.documentElement.scrollHeight)
  );

  window.parent.postMessage(
    {
      type: "WIDGET_RESIZE",
      requestId: event.data.requestId,
      height: measuredHeight
    },
    PARENT_ORIGIN
  );
});
~~~

The iframe also checks origin, source, and payload before running logic. When replying, the iframe uses the **configured parent origin**, never wildcard.

### Example limitations

This lesson illustrates **low-privilege** communication (UI resizing). If messages involve payments, money transfers, permission updates, account changes, or personal data, dedicated **backend authorization, server-side verification, anti-replay protocols, and business outcome verification** are needed. A random `requestId` is not proof of successful payment.

## 14. Do not trust self-declared `origin` fields in payloads

A payload might contain:

~~~json
{
  "origin": "https://widget.partner.example",
  "type": "WIDGET_RESIZE",
  "height": 420
}
~~~

If the receiver verifies using:

~~~js
// UNSAFE: origin is a sender-supplied field.
if (event.data.origin === "https://widget.partner.example") {
  handle(event.data);
}
~~~

then a sender on another origin can write that exact string.

**Use only browser-supplied `event.origin`** to identify sender origin in real `message` events. However, unit tests may construct mock objects simulating events; thus integration tests must verify real-browser behavior, and if XSS already lets an attacker run script inside the receiver, they can invoke internal logic directly — origin checks do not cure an already-compromised page.

## 15. Right origin, wrong source

If a receiver trusts any sender from a valid origin, a popup or iframe **outside the authorized session** can still send message types beyond its privileges.

Example:

~~~js
// Insufficient for apps with multiple windows and differing privileges.
if (event.origin === "https://widget.partner.example") {
  approveSensitiveAction(event.data);
}
~~~

Bind **message type → expected origin → expected window/source → authorization**. If a widget is only allowed to resize height, it **must not** be permitted to send an account deletion command just for sharing the same origin.

Illustrative policy:

| Message type | Valid origin | Valid source | Action |
| --- | --- | --- | --- |
| `WIDGET_RESIZE` | Widget origin | Specific widget iframe | Resize height within range only |
| `WIDGET_READY` | Widget origin | Specific widget iframe | Initialize session |
| `PAYMENT_RESULT` | Payment origin | Specific payment popup | Request backend status verification |
| `LOGOUT_REQUEST` | Not accepted from widget | Not applicable | Never process via this message |

Sensitive operations must be tied to **backend principal and permissions**, not granted merely because the sending page belongs to a listed domain.

## 16. Popups: window.opener and navigation

A popup flow might look like:

~~~text
Parent: https://app.example
  └── opens popup at https://auth.partner.example
         ↓
      Partner handles login
         ↓
      Popup sends "AUTH_DONE" to parent
         ↓
      Parent asks backend to verify result
~~~

On the parent:

~~~js
const AUTH_ORIGIN = "https://auth.partner.example";
const popup = window.open(
  "https://auth.partner.example/login",
  "auth-popup",
  "popup,width=560,height=700"
);

window.addEventListener("message", async (event) => {
  if (event.origin !== AUTH_ORIGIN) return;
  if (event.source !== popup) return;

  const data = event.data;
  if (!data || data.type !== "AUTH_DONE") return;
  if (typeof data.flowId !== "string") return;

  // Backend verifies flowId bound to principal and current session.
  // Never mark login successful merely because popup reported AUTH_DONE.
  await verifyAuthFlowWithBackend(data.flowId);
});
~~~

In the popup, if the contract allows messaging the opener:

~~~js
window.opener?.postMessage(
  { type: "AUTH_DONE", flowId: verifiedFlowId },
  "https://app.example"
);
~~~

### Important notes

- Popups can be navigated to another URL by the user or partner site; both `origin` and `targetOrigin` must be exact.
- `event.source` identifies the referenced popup, **not proving the popup's current content is authorized**.
- `window.opener` can be restricted or `null` due to `noopener`, COOP, or tab architecture; design fallback/redirect paths if appropriate.
- Authentication flows should follow provider standard protocols including state/nonce/PKCE and backend verification where applicable; `postMessage` is only a notification channel, not authentication proof.
- Do not send tokens, refresh tokens, or secret data over messages unless truly necessary with a clear threat model.

## 17. Navigation creates a "time-of-check/time-of-use" problem

A window does not necessarily keep the same origin throughout its lifetime. An iframe or popup can:

1. Be opened with a trusted URL.
2. Later navigate to another URL.
3. Still match a window reference held by the parent.
4. Receive messages if the sender uses wildcard `targetOrigin: "*"`.

Therefore, do not believe the argument "the frame initially loaded from the partner so wildcard can be used forever".

On the receiving side, `event.origin` reflects **the sender's origin at the moment the sender called `postMessage`**, not a guarantee the sender remains on that origin when the receiver handles the event or replies.

When replying:

~~~js
window.addEventListener("message", (event) => {
  if (event.origin !== "https://auth.partner.example") return;
  if (event.source !== expectedPopup) return;

  // When replying, constrain target origin; never use "*".
  event.source?.postMessage(
    { type: "ACK" },
    "https://auth.partner.example"
  );
});
~~~

If the popup navigated to another origin before the reply, the browser should not deliver the message to that origin when `targetOrigin` is constrained. **Do not infer from `event.origin` which path or account the sender is on at processing time.**

## 18. Why is `targetOrigin: "*"` dangerous?

Example sender with high-privilege data:

~~~js
// INAPPROPRIATE for messages containing sensitive data.
popup.postMessage(
  { type: "ACCOUNT_DATA", email: currentUserEmail },
  "*"
);
~~~

With wildcard, the sender drops the requirement that **the receiver must be at an approved origin**. If the popup has navigated, the information can go to a different page than the sender intended.

When might wildcard ever be needed?

- Certain targets have an **opaque origin**, such as `data:` documents, lacking a stable string origin to match normally; in some cases APIs require `"*"` to send to such targets.
- Completely public messages with zero side effects, still requiring review before using wildcard.

However, for messages carrying accounts, sessions, user data, or operation privileges, **never use wildcard as a temporary workaround**. If the destination origin cannot be reliably determined, redesign the channel or reduce the data and privileges sent over it.

## 19. Opaque origins and `"null"`

Not every document has an explicit host-based HTTP(S) origin. Cases like `data:` documents and sandboxed iframes lacking `allow-same-origin` can have an **opaque origin**. When messaging from such a context, `event.origin` is typically serialized as the string:

~~~text
"null"
~~~

**Never trust solely because the string equals `"null"`.** Many unrelated documents can serialize to the same opaque origin string, so `"null"` **does not identify a specific site, author, or iframe**.

A flawed check:

~~~js
// DO NOT treat all opaque-origin senders as a single principal.
if (event.origin === "null") {
  processPrivilegedMessage(event.data);
}
~~~

If an application must accept messages from an opaque-origin sandboxed frame:

- Design a protocol with **individually issued capabilities** or a controlled bootstrapped channel, remembering never to treat `"null"` as an identity.
- Bind expected window/source, message types, and capabilities/handshakes with very limited privileges.
- Never grant secrets or backend privileges based solely on an opaque origin.
- Consider a `MessageChannel`/`MessagePort` transferred after a verified bootstrap step.
- If possible, use an app-controlled separate HTTP(S) origin with clear policy rather than opaque origins for sensitive tasks.

**Attention:** `about:blank` and certain other contexts have distinct origin rules or inherit origins under specific conditions. Never apply a blanket rule "every `about:blank` is null"; verify against your architecture and real browsers.

## 20. Sandboxed iframes: origin and capabilities are not the same

An iframe can be configured:

~~~html
<iframe
  sandbox="allow-scripts"
  src="https://widget.partner.example/embed"
  title="Isolated widget"
></iframe>
~~~

Without `allow-same-origin`, the iframe is sandboxed with an opaque origin in many cases; the sender origin seen from the parent can be `"null"`. That **changes how the `postMessage` protocol is designed**.

Enabling `allow-same-origin` lets the iframe keep its normal origin, yet reduces isolation; especially when embedding **same-origin content** and combining `allow-scripts` + `allow-same-origin`, the sandbox can lose its protective value because same-origin content may manipulate the frame element depending on conditions.

Therefore:

- Choose sandbox tokens by **required capabilities**, not merely to make origin checks "work".
- Never remove sandbox protections just to avoid `event.origin === "null"`.
- For untrusted content, prefer a **separate origin** and proper isolation.
- When communicating with an opaque frame, define a restricted protocol and never accept privileged messages based on the origin string alone.
- Test on the real browser/iframe configuration in use.

Sandboxing reduces frame capabilities, yet does not automatically validate `event.data` or protect a receiver with a dangerous HTML sink.

## 21. IDN, Punycode, and canonical origins

Internationalized domain names (IDNs) can appear in Unicode or ASCII/Punycode form. Depending on environment, origin serialization can require careful string comparison. Designs should:

1. Store permitted origins as **canonical HTTPS origins** in trusted configuration.
2. If IDNs must be supported, standardize ASCII/Punycode hostnames and test in real browsers.
3. Never build allowlists using substrings or "arbitrary normalization" on attacker input.
4. Never add wildcards for all hostname/port variations just to pass tests.
5. Verify each hostname is managed and shares the same policy/authority.

Example parsing a configured origin from a trusted source:

~~~js
function canonicalHttpOrigin(configuredUrl) {
  const url = new URL(configuredUrl);

  if (url.protocol !== "https:" ||
      url.username || url.password ||
      url.origin === "null") {
    throw new Error("Invalid trusted origin configuration");
  }

  return url.origin;
}
~~~

This snippet only serves **trusted configuration validation**; it does not replace authorization conditions. For `event.origin`, the simplest solution is usually exact matching against tested origins. Never let external sources request "canonicalize and add to allowlist".

## 22. Message types and authorization must be bound together

A message might request:

~~~json
{
  "type": "SET_THEME",
  "theme": "dark"
}
~~~

or:

~~~json
{
  "type": "DELETE_USER",
  "userId": "u_123"
}
~~~

The two actions differ in privilege. Even coming from the same valid partner origin, a display widget should not be allowed to send data-deletion requests merely because the JavaScript receiver has a generic dispatcher.

Do not design dispatchers like:

~~~js
// UNSAFE: client chooses method name.
window.addEventListener("message", (event) => {
  const name = event.data?.type;
  appActions[name]?.(event.data);
});
~~~

Replace with a narrow allowlist:

~~~js
const ACTION_HANDLERS = Object.freeze({
  WIDGET_RESIZE: handleWidgetResize,
  WIDGET_READY: handleWidgetReady
});

function dispatchMessage(type, data, context) {
  if (typeof type !== "string" ||
      !Object.hasOwn(ACTION_HANDLERS, type)) {
    return false;
  }

  if (!context.originAllowed ||
      !context.sourceAllowed ||
      !context.sessionAllowed) {
    return false;
  }

  ACTION_HANDLERS[type](data);
  return true;
}
~~~

**Note:** Illustrative code still must perform **per-action schema validation** inside the dispatcher/handler. A boolean `context` passed by callers is insufficient as a security boundary if user-constructible. In real code, context must be computed from browser-provided `MessageEvent` metadata and internal session state.

## 23. Never use `event.data` to build code or HTML

An origin check verifies one aspect of the **sender**, not turning payloads into trusted script or HTML.

Sinks to avoid:

~~~js
// UNSAFE: HTML parser receives raw message.
panel.innerHTML = event.data.html;

// UNSAFE: code execution.
eval(event.data.expression);

// UNSAFE: string-based Function constructor.
const handler = new Function(event.data.code);
handler();
~~~

For text:

~~~js
panel.textContent = event.data.message;
~~~

For numbers/layout:

~~~js
if (Number.isInteger(event.data.height) &&
    event.data.height >= 160 &&
    event.data.height <= 1200) {
  frame.style.height = event.data.height + "px";
}
~~~

For URLs:

- Accept only schemes and origins/hosts per policy.
- Use the `URL` API and compare normalized fields.
- Never put raw URLs into `href` or `location` merely because a partner sent them.

If business requires rich HTML, use a sanitizer/Trusted Types per policy and assess source risk. **Origin and permission checks are still required**; sanitizers do not authenticate the sender.

## 24. URLs inside messages are a separate boundary

Example payload:

~~~json
{
  "type": "NAVIGATE_TO",
  "url": "https://app.example/help"
}
~~~

Do not automatically call:

~~~js
// UNSAFE if URL is arbitrary input.
window.location.href = event.data.url;
~~~

A simple policy accepting only URLs on the application's origin:

~~~js
const APP_ORIGIN = "https://app.example";

function requireInternalDestination(raw) {
  if (typeof raw !== "string" ||
      raw.length < 1 || raw.length > 2048) {
    throw new Error("Invalid destination");
  }

  const parsed = new URL(raw, APP_ORIGIN);
  if (parsed.protocol !== "https:" ||
      parsed.origin !== APP_ORIGIN ||
      parsed.username || parsed.password) {
    throw new Error("Destination not allowed");
  }

  return parsed.toString();
}
~~~

Determine **whether the sender is permitted to navigate this page**, even for internal URLs. A navigation command can also break flows, alter state, or enable phishing if invoked too freely.

Preventing HTML/DOM XSS and preventing open redirect/URL abuse are two distinct controls.

## 25. Multiple participants: per-role policy, not "one origin trusts all"

An application has:

- A support chat iframe displaying text.
- A payment iframe only reporting "flow finished".
- A login popup.
- A user-content preview iframe.

Do not lump them all into one handler:

~~~js
// NOT RECOMMENDED: fails to classify each source's role.
if (ALL_ORIGINS.has(event.origin)) {
  globalMessageDispatcher(event.data);
}
~~~

Instead, apply per-channel policies:

| Channel | Origin | Source | Accepted types | Maximum privilege |
| --- | --- | --- | --- | --- |
| Chat widget | `https://chat.partner.example` | Chat iframe | `CHAT_HEIGHT`, `CHAT_UNREAD` | Minor chat UI adjustment |
| Payment popup | `https://pay.partner.example` | Active popup | `PAYMENT_FINISHED` | Trigger backend payment check |
| Auth popup | `https://auth.partner.example` | Current flow popup | `AUTH_DONE` | Trigger backend auth check |
| User preview | Separate sandbox origin | Preview iframe | `PREVIEW_SIZE` | Resize within bounds |

This is even more critical when multiple origins share the same organizational domain: same organization **does not mean same trust level**.

## 26. MessageChannel and MessagePort

`MessageChannel` creates two `MessagePort`s usable for communicating over an established channel. One port can be transferred to a window via `postMessage` during bootstrap.

Design benefits:

- Enables separating communication channels per session/capability.
- Reduces routing all window messages through a single global listener.
- Can close ports when sessions end.

However:

- **`MessagePort` does not carry `event.origin` the way window messages do**. Never treat receiving a port as proof of origin if bootstrap was flawed.
- A port is a **capability**: whoever holds the port can send messages on that channel until closed/revoked.
- Validate **every payload** on the port, restricting types/actions and resources.
- Never transfer a port to the wrong origin/window or an unauthorized page via `"*"` bootstrap.

Reference flow:

~~~text
1. Parent creates MessageChannel.
2. Parent verifies iframe/window matches origin and intent.
3. Parent transfers port to exact window via postMessage with exact targetOrigin.
4. Both sides enforce narrow schema and capability protocol.
5. Close port when flow finishes or frame is destroyed.
~~~

With opaque-origin iframes, channel bootstrap requires dedicated design because `"null"` is not an identity. A secret/capability token exchanged over a channel is only safe if **the exchange step itself** does not leak it to unintended parties.

## 27. requestId, nonces, and replay protection

In flows requiring matched responses, a parent-generated `requestId` or nonce helps:

- Distinguish individual calls.
- Ignore stale messages sent after navigation.
- Avoid mixing results from two popups/iframes.
- Correlate responses with a pending operation.

However:

- **Does not replace origin/source checks.**
- A `requestId` does not prove the principal is authorized to act.
- Response data can still be replayed if the server does not track state.
- Sensitive operations require backend verification against principal, session, flow state, and idempotency/expiry policies.

Local state example:

~~~js
const requests = new Map();

function registerRequest(requestId, expectedType) {
  requests.set(requestId, {
    expectedType,
    createdAt: Date.now()
  });
}

function acceptResponse(requestId, type) {
  const pending = requests.get(requestId);
  if (!pending || pending.expectedType !== type) return false;

  if (Date.now() - pending.createdAt > 30_000) {
    requests.delete(requestId);
    return false;
  }

  requests.delete(requestId);
  return true;
}
~~~

This is **correlation/lifecycle logic**, not an origin authentication mechanism. Always verify browser event metadata and schema before looking up pending requests.

## 28. Never send credentials or sensitive data unnecessarily

Cross-origin messaging can cause data exposure if apps include:

- Access tokens, refresh tokens, session cookie values.
- Personal data beyond the widget's needs.
- Raw payment card information or financial records.
- Backend/worker secrets.
- Records belonging to other tenants.
- URLs containing unprotected tokens or one-time codes.

Best practices:

1. **Data minimization**: send only information needed for the feature.
2. Use the backend to enforce permissions and reconcile info from trusted sources.
3. For payment outcomes, the popup only signals flow completion; the backend queries/verifies status per provider protocol.
4. Never pass internal cookies/tokens to an iframe just for "sync convenience".
5. Review privacy and permissions of third-party origins before sharing data.

Origin checks protect part of the delivery path, yet **do not decide which data the recipient is entitled to hold**.

## 29. Valid origin, yet the partner page has XSS

A scenario:

~~~text
Parent trusts origin https://widget.partner.example
           ↓
Page on that origin suffers XSS or deploys unreviewed code
           ↓
Hijacked code sends valid postMessage from partner origin
           ↓
Receiver accepts exact event.origin
~~~

This is an inherent limitation: **origin is a site-level security boundary**, not proof every piece of code on that site has been reviewed.

To reduce impact:

- Never grant sensitive backend privileges based solely on origin.
- Isolate widgets with differing privileges onto separate origins when needed.
- Restrict message types, payloads, resources, and side effects.
- Use backend verification for critical outcomes.
- Control script/third-party supply chains and CSP on involved pages.
- Use short-lived, low-privilege, revocable channels/sessions.

A client browser suffering XSS inside the parent can also invoke internal handlers/actions directly; `postMessage` origin checks **do not cure XSS on the same origin**.

## 30. Unit tests: separate policy from DOM logic

A good way to unit-test is separating the sender predicate and message validator from side effects.

~~~js
const ORIGIN = "https://widget.partner.example";

function acceptsResizeEvent(event, expectedWindow, requestId) {
  if (!event || event.origin !== ORIGIN ||
      event.source !== expectedWindow) {
    return false;
  }

  if (!isResizeMessage(event.data)) return false;
  return event.data.requestId === requestId;
}
~~~

Testing with `node:test`:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

const expectedWindow = {};
const requestId = "req_abc123";

function mkEvent(origin, source, data) {
  return { origin, source, data };
}

test("accepts matching origin, source, schema, and requestId", () => {
  const event = mkEvent(ORIGIN, expectedWindow, {
    type: "WIDGET_RESIZE",
    requestId,
    height: 420
  });

  assert.equal(
    acceptsResizeEvent(event, expectedWindow, requestId),
    true
  );
});

test("rejects spoofed origins by prefix or scheme", () => {
  for (const origin of [
    "http://widget.partner.example",
    "https://widget.partner.example.attacker.test",
    "https://widget.partner.example:8443",
    "null",
    "https://other.partner.example"
  ]) {
    const event = mkEvent(origin, expectedWindow, {
      type: "WIDGET_RESIZE", requestId, height: 420
    });

    assert.equal(
      acceptsResizeEvent(event, expectedWindow, requestId),
      false
    );
  }
});

test("rejects different source window", () => {
  const event = mkEvent(ORIGIN, {}, {
    type: "WIDGET_RESIZE", requestId, height: 420
  });

  assert.equal(
    acceptsResizeEvent(event, expectedWindow, requestId),
    false
  );
});

test("rejects invalid fields/height/requestId", () => {
  for (const data of [
    null,
    "not an object",
    { type: "WIDGET_RESIZE", requestId, height: -1 },
    { type: "WIDGET_RESIZE", requestId, height: 999999 },
    { type: "WIDGET_RESIZE", requestId, height: "420" },
    { type: "WIDGET_RESIZE", requestId: "req_other", height: 420 },
    { type: "WIDGET_RESIZE", requestId, height: 420, command: "run" }
  ]) {
    const event = mkEvent(ORIGIN, expectedWindow, data);

    assert.equal(
      acceptsResizeEvent(event, expectedWindow, requestId),
      false
    );
  }
});
~~~

**Unit test limitation:** `mkEvent` is a mock object and does not prove how real browsers populate `event.origin`/`event.source` when an iframe navigates. Test with **two real origins** in a browser to verify communication behavior and origin/sandbox/runtime quirks.

## 31. Integration tests: using two real origins

A test plan using Playwright or browser automation in an authorized environment:

~~~text
Parent test origin:  https://app.test.example
Iframe test origin:  https://widget.test.example

Application config:
  expected parent origin and widget origin are these two origins.
~~~

Steps:

1. Open parent on origin A, embed iframe on origin B.
2. Verify valid message type and valid source are accepted.
3. Create a window on origin C (different from B), send the same payload; parent must ignore it.
4. From a different iframe **on the same origin B** that is not the widget, send payload; parent must ignore it via source check.
5. Test scheme/port variations if the test environment permits; parent still rejects.
6. Navigate the iframe from B to C, then attempt to send a message; parent must not process it.
7. Verify sender uses exact `targetOrigin` when iframe navigated to C: sensitive messages must not be delivered to C.
8. Test malformed `event.data` schemas, oversized payloads, wrong `requestId`, or rapid repeated sends.
9. For sandboxing, verify `allow-same-origin` and `"null"` string effects in the real environment.
10. Inspect DOM: data must never enter `innerHTML`/`eval` or create unintended elements.

**Avoid putting real user data or secrets into tests.** Use harmless fixtures and isolated test environments.

## 32. Security testing matrix

| Group | Case | Expected |
| --- | --- | --- |
| Trusted origin | `https://widget.partner.example` | Accepted if source/schema match |
| Different scheme | `http://widget.partner.example` | Rejected |
| Different port | `https://widget.partner.example:8443` | Rejected |
| Spoofed subdomain | `https://widget.partner.example.attacker.test` | Rejected |
| Similar origin | `https://other.partner.example` | Rejected |
| Opaque origin | `event.origin === "null"` | Never treated as trusted identity |
| Different `event.source` | Another same-origin iframe | Rejected if not expected window |
| Navigation | Iframe/popup moves to different origin | No privileged messages sent/received on new origin |
| Wildcard `targetOrigin` | Sending sensitive payload with `"*"` | No such code path exists |
| Unknown type | `type: "DELETE_ALL"` | Rejected |
| Primitive payload | `null`, string, array | Rejected if contract requires object |
| Extra fields | `command` or `html` outside schema | Rejected |
| Wrong type | Height as string/object | Rejected |
| Out of range | Height too large | Rejected |
| Stale request | Mismatched `requestId` | Rejected |
| Replay | Repeated response after flow completes | Does not re-execute side effect |
| Rate abuse | Thousands of resize messages | Processing throttled/bounded |
| DOM sink | Message containing HTML-like text | Creates no unintended markup |
| URL sink | Message containing out-of-policy URL | Rejected |
| Backend state | Message claims payment succeeded | Backend verifies, never trusts flag alone |
| IDN | Internationalized hostname | Matches tested canonical origin |
| Multi-tenant | Session requests cross-tenant data | Backend authorization |
| CI regression | Changing URL/origin/widget version | Re-test sender/receiver policy |

Tests should check **actual side effects**, not just HTTP codes or event invocations.

## 33. Common anti-patterns during review

| Anti-pattern | Issue |
| --- | --- |
| `addEventListener("message", e => handle(e.data))` | Fails to verify sender |
| `e.data.origin === trustedOrigin` | Trusts self-declared origin inside payload |
| `e.origin.includes("partner")` | Accepts lookalike strings |
| `e.origin.startsWith("https://partner.example")` | Spoofed origins can share prefix |
| Checking `hostname` only | Ignores scheme/port |
| Checking `e.source` only | Window can navigate to another origin |
| Checking `e.origin` only | Cannot distinguish multiple same-origin frames/windows |
| Calling `postMessage(secret, "*")` | Fails to constrain target origin |
| `if (e.origin === "null") accept()` | Opaque origin is not a unique identity |
| Trusting `e.data.type` to invoke dynamic methods | Client picks handler outside allowlist |
| `panel.innerHTML = e.data.html` | DOM XSS/HTML injection at sink |
| `eval(e.data.code)` | Code injection |
| `location.href = e.data.url` | Navigation using uncontrolled URL |
| Trusting payment popup success report | Lacks server-side verification |
| Passing tokens in messages for sync | Can unnecessarily expose credentials |
| Grouping all origins into one privilege tier | Over-privileged channel |
| Failing to clean up listeners/ports | Stale messages can continue acting |
| Failing to check `requestId`/session | Mixes flows or allows replay |
| Trusting another page run by same company | Same organization does not equal same privileges |

## 34. Code review workflow: source → message sink

When reviewing a feature using `postMessage`:

1. **Find all senders:** `window.parent.postMessage`, `iframe.contentWindow.postMessage`, `popup.postMessage`, message bus wrappers.
2. **Find all receivers:** `window.addEventListener("message", ...)`, `onmessage`, and abstractions.
3. **Check sender:** exact `targetOrigin`; no wildcards for sensitive payloads.
4. **Check receiver:** exact `event.origin`, `event.source` matches browsing context, never trust `payload.origin`.
5. **Check message contract:** type enum, version, schema, required/extra fields, ranges, sizes.
6. **Check session:** `requestId`, nonce, timeout, replay, lifecycle across iframe/popup navigation.
7. **Check capabilities:** what each type may do; no arbitrary method dispatch.
8. **Check backend authorization:** permissions to view/edit resources and sensitive transactions verified server-side.
9. **Check DOM/URL/JS sinks:** never pass `event.data` to HTML parser, `eval`, raw URLs, or arbitrary CSS.
10. **Check iframe/popup policies:** sandbox, opener/COOP, allowed origins, third-party scripts.
11. **Check data:** data minimization, secret handling, tenant/privacy scope.
12. **Check tests:** unit predicates, multi-origin browser tests, navigation, opaque origins, and regressions.

Data from `event.data` may go through several transforms before reaching a sink, so **do not read only the initial listener** and stop there.

## 35. Self-analysis scenarios

**Scenario A — Receiver checks only `payload.origin`.** An iframe sends an object with `origin: "https://widget.partner.example"`. Parent trusts that field and updates the UI.

*Analysis:* This field is set by the sender and can be spoofed. Parent must use browser-provided `event.origin`, check `event.source`, and validate payload schema.

**Scenario B — Receiver uses hostname substring.** Code checks `event.origin.includes("partner.example")`.

*Analysis:* Does not uniquely identify an origin; longer hostnames or spoofed domains can contain the trusted substring. Use an exact origin allowlist covering scheme, host, and port.

**Scenario C — Parent uses wildcard.** The iframe initially loads an approved origin; parent sends account info using `postMessage(data, "*")`.

*Analysis:* The iframe can navigate to another page before delivery; wildcard does not protect target origin. Use exact `targetOrigin` and minimize sent data.

**Scenario D — `event.source` matches, yet iframe navigated.** Parent compares only `event.source === iframe.contentWindow`.

*Analysis:* Browsing context references can persist across navigation. Must also check `event.origin`.

**Scenario E — Valid origin, wrong message type.** A widget authorized for resizing sends `{"type":"DELETE_USER"}`.

*Analysis:* Origin checks do not grant permission to call every handler. Reject out-of-allowlist types; enforce backend authorization for sensitive operations.

**Scenario F — Sandboxed iframe has `"null"` origin.** Developer adds `if (event.origin === "null") accept()`.

*Analysis:* Many opaque-origin documents share the exact same string. Never use `"null"` as a principal; replace with narrow channel/capability design, source binding, and proper isolation.

**Scenario G — Popup reports login succeeded.** Parent receives `AUTH_DONE` from a valid origin and sets `isLoggedIn = true`.

*Analysis:* The message should only signal flow progress; the backend must verify state/session/protocol before establishing authenticated state.

**Scenario H — Valid origin, yet data contains HTML.** Parent runs `innerHTML = event.data.message`.

*Analysis:* Even a legitimate sender can have bugs/compromise or forward user content. Use `textContent` for text; rich HTML requires a sanitizer and policy.

**Scenario I — Multiple same-origin iframes.** Notification iframe A is allowed to update order status; iframe B shares the same origin yet is only a preview.

*Analysis:* Origin alone cannot distinguish A from B. Check `event.source` and type/role, minimizing privileges per channel.

**Scenario J — Mismatched session `requestId`.** A message from an old session arrives after the iframe reloads.

*Analysis:* Bind responses to current `requestId`/session; reject stale messages, enforce TTLs, and clean up.

**Scenario K — Third-party origin suffers XSS.** A message arrives from the exact trusted origin yet with malicious content.

*Analysis:* Origin checks do not prove code on that origin is uncompromised. Constrain actions/payloads, and never trust high-privilege outcomes without backend verification.

**Scenario L — Trying to use `MessagePort` to skip origin checks.** The app transfers a port to any iframe without checking `targetOrigin`.

*Analysis:* `MessagePort` is a capability; if issued to the wrong recipient, the channel remains unsafe. Bootstrap must restrict window/origin, then validate payloads and permissions on the port.

## 36. End-of-lesson checklist

- [ ] Listed all `postMessage` senders/receivers and corresponding wrappers.
- [ ] Sender uses **exact `targetOrigin`** from trusted config rather than wildcard for sensitive data.
- [ ] Receiver uses **browser-provided `event.origin`**, never `event.data.origin` as source proof.
- [ ] **Exact origin** comparison covers scheme, hostname, and effective port; no substring/prefix or hostname-only checks.
- [ ] Receiver checks **`event.source`** matching the specific iframe/popup, except in flows with separately evaluated equivalent authentication architecture.
- [ ] Never treat source check as replacing origin check; never assume a window keeps the same origin after navigation.
- [ ] Each origin/window is only allowed its authorized **message types and actions**.
- [ ] `event.data` is validated against schema: type, required fields, extra fields, types, ranges, lengths.
- [ ] No raw dispatch by function/method names taken from data.
- [ ] Messages containing `requestId`/nonce/session are checked for TTL, lifecycle/replay when needed.
- [ ] No sensitive actions are executed solely on a message success flag; backend verifies state/permissions.
- [ ] No tokens or user info sent beyond partner requirements.
- [ ] Message data never enters `innerHTML`, `eval`, `new Function`, raw CSS, or unpolicied URLs.
- [ ] For text in DOM, use `textContent` or `createTextNode`.
- [ ] For URLs/redirects, validate scheme/origin/permissions before navigating.
- [ ] Behavior documented for `about:blank`, `data:`, sandboxed iframes, and opaque-origin `"null"`.
- [ ] Never treat `event.origin === "null"` as authentication.
- [ ] `MessagePort`s are issued through controlled bootstrap and closed at session end.
- [ ] Popup/iframe navigation, opener policy, COOP/sandbox tested in real environments.
- [ ] IDN/Punycode, port/scheme variations tested if supported by application.
- [ ] Unit tests cover origin/source/schema/session and integration tests span at least two origins.
- [ ] Tests cover other same-origin windows, frame navigation, wildcard leaks, malformed payloads, and rate abuse.
- [ ] Tenant/role authorization tested independently of sender checks.
- [ ] Security headers, CSP, and other browser mechanisms serve only as supplemental layers, never replacing origin/schema validation.
- [ ] Run regression tests whenever updating partner URLs, iframe/popup frameworks, or browser policies.

## 37. Remember

- **`postMessage` is a cross-origin communication channel, not an automatically trusted data pipe.** Payloads still require validation like any cross-boundary input.
- **Sender uses exact `targetOrigin`** to constrain target origin; **receiver verifies exact `event.origin`** to constrain source origin. These two controls **do not replace each other**.
- **Also verify `event.source`** when messages must bind to a specific iframe/popup; matching origin does not guarantee matching window or matching privileges.
- **`event.data` is untrusted data**, requiring schema validation, type/action allowlists, size bounds, and authorization. Never pass raw messages into `innerHTML`/`eval`.
- **Windows can navigate.** `event.origin` is a snapshot at send time, `event.source` does not guarantee current content, and replies need controlled `targetOrigin`.
- **Opaque origin `"null"` is not a trusted identity**; sandboxed/data-URL iframes require constrained capability protocols or dedicated origin architecture.
- **`requestId`/nonce/`MessageChannel`** help manage sessions and channels, yet do not replace origin checks, backend verification, or authorization controls.
- Complete defense is **origin + source + schema + session + permissions + safe DOM sink + multi-origin browser testing**.
