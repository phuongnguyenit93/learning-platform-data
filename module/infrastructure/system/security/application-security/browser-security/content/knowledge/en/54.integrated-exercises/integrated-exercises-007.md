# Securing Iframes and Messaging

## Practice Objectives

This exercise builds a project management page containing two types of iframes: a trusted widget from an approved partner origin and a preview of user-supplied content. The two frames have different trust levels and communication needs.

After this lesson, you will be able to:

- Distinguish `frame-src`, `frame-ancestors`, `X-Frame-Options`, `sandbox`, and `Permissions-Policy`.
- Restrict which origins may be embedded and which origins may embed the application.
- Reduce iframe privileges using sandbox and delegate browser features only when needed.
- Defend sensitive pages against clickjacking.
- Design a `postMessage` protocol with `targetOrigin`, `event.origin`, `event.source`, and schema validation.
- Use `MessageChannel` to establish a narrow communication channel after verifying a bootstrap message.
- Handle opaque origins, navigation, and iframe lifecycle.
- Test spoofed messages, wrong origins, disallowed frames, and navigation edge cases.

## 1. Problem Context

A project management application runs at `https://app.example.test`. The project detail page needs to embed two components:

1. **Project widget** at `https://widget.partner.test`: displays task status from an approved partner. The widget needs to run JavaScript and send UI dimensions back to the parent page. It does not need camera, microphone, geolocation, or privileges to perform administrative actions.
2. **Content preview** at `https://preview.untrusted.test`: displays HTML previews uploaded by project members. This content may contain malicious markup, so it must not access the app's cookies/sessions, open popups, submit forms, or navigate the parent tab.

The application also has account and admin pages containing sensitive data. External websites must not be allowed to embed these pages to mount clickjacking attacks.

Target architecture:

```mermaid
flowchart TB
  subgraph Browser[Browser]
    P[Parent app\napp.example.test]
    W[Approved widget\nwidget.partner.test]
    U[Untrusted preview\npreview.untrusted.test]
    P <-->|Narrow MessageChannel| W
    P -.->|No privileged bridge| U
  end
  P -->|Same-origin API / server authorization| API[Application API]
  W -->|Own origin and own API scope| WP[Widget service]
```

The parent page permits only two specific frame sources. The widget communicates over a narrow protocol. The preview only renders content and has no privileged message channel.

## 2. Identifying Trust Boundaries

Before writing code, classify data and actions by origin.

| Component | Trust Level | Required Capabilities | Prohibited Actions |
| --- | --- | --- | --- |
| Parent app | Organization-controlled code; still susceptible to XSS or dependency compromise. | Manage UI, sessions, and business APIs. | Trusting any message merely because it came from an embedded iframe. |
| Approved widget | Approved third party, running on a separate origin. | Display status and send resize/theme messages per schema. | Receiving app tokens/sessions or requesting arbitrary actions. |
| Untrusted preview | Untrusted; content may be attacker-crafted. | Render preview inside a sandbox. | Accessing app cookies/storage, submitting forms, opening popups, navigating top-level, or calling privileged APIs via parent. |
| Application API | Server-side authorization boundary. | Authenticate principals and check permissions per resource/action. | Treating origin, frame, or message as proof of authorization. |

A cross-origin iframe is restricted by SOP from reading another frame's DOM. However, SOP does not block all interactions: the parent can navigate the iframe, the iframe can send `postMessage`, and the browser can send certain requests. Therefore, combine SOP with CSP, sandbox, Permissions Policy, and message validation.

### 2.1. Questions to Ask for Every Flow

- Who decides the iframe's URL? Can it be controlled by query parameters or user input?
- Does the frame need JavaScript, forms, popups, downloads, storage, or browser device APIs?
- Does the parent need to receive data from the frame? What is the minimal data needed?
- What privileged actions could the frame ask the parent to perform?
- Could the frame redirect or navigate to another origin?
- If the frame is compromised, what is the worst-case impact?
- If the parent suffers XSS, does the message protocol still protect data?

Never start from a list of available sandbox tokens and grant them all. Start from required functionality and add only the matching tokens.

## 3. Distinguishing Iframe Protection Mechanisms

The following mechanisms control different directions:

| Mechanism | Where Configured? | What Does It Control? |
| --- | --- | --- |
| CSP `frame-src` | Parent page response | Which iframe sources the parent page is allowed to load. |
| CSP `frame-ancestors` | Embedded page response | Which origins are permitted to embed this page. |
| `X-Frame-Options` | Embedded page response | Legacy mechanism restricting framing via `DENY` or `SAMEORIGIN`. |
| iframe `sandbox` | Parent iframe element or CSP sandbox | Restricts scripts, forms, popups, navigation, origin, and specific frame capabilities. |
| iframe `allow` | Parent iframe element | Delegates specific browser features to the frame. |
| `Permissions-Policy` | Parent document response | Restricts browser features available to the document and frames. |
| SOP | Enforced by browser | Restricts reading DOM and data across origins. |
| `postMessage` | Code in both browsing contexts | Intentional cross-context communication channel; app must authenticate and validate messages. |

No single header replaces the others. For instance, `frame-src` does not stop other websites from embedding your page; `frame-ancestors` does not decide which iframes the parent page can load; CORS does not control iframe embedding.

## 4. Restricting Iframe Sources with CSP

### 4.1. `frame-src` on the Parent Page

The parent app needs to embed only the designated widget and preview. The response can use a policy such as:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-src https://widget.partner.test https://preview.untrusted.test; frame-ancestors 'none'
```

In this policy:

- `frame-src` restricts URLs loaded into iframes.
- `frame-ancestors 'none'` prevents the parent app itself from being embedded by other websites.
- `object-src 'none'` disables legacy object/embed plugins.
- `base-uri 'self'` restricts the document's base URL.

Include only required origins in `frame-src`. Avoid `frame-src *`, `https:`, or broad wildcard subdomains when the application needs only a few specific widgets.

`frame-src` applies to child frames created from that document. If nested iframes exist, review policies on each document and its ancestors.

### 4.2. `frame-ancestors` on the Embedded Page

The widget may be embedded only by the approved parent app:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors https://app.example.test
```

`frame-ancestors` checks the entire ancestor chain. If the widget sits inside an intermediate iframe, every ancestor must satisfy the policy. This directive must be delivered via an HTTP response header; `<meta>` declarations cannot substitute for it.

If the widget needs not be embedded anywhere, use `frame-ancestors 'none'`. If only same-origin embedding is required, consider `'self'`.

### 4.3. `X-Frame-Options`

`X-Frame-Options: DENY` or `SAMEORIGIN` remains useful for legacy compatibility. However, `ALLOW-FROM` is obsolete and not a modern way to allowlist multiple origins. For pages needing controlled cross-origin embedding, use CSP `frame-ancestors` and test on target browsers.

Do not send `X-Frame-Options: DENY` or `SAMEORIGIN` for the widget if it needs to be embedded cross-origin by `app.example.test`; that header can block the legitimate use case. Account/admin pages that should never be embedded can use `frame-ancestors 'none'` plus a compatible legacy policy if needed.

## 5. Limiting Iframe Privileges with Sandbox

Without the `sandbox` attribute, an iframe can perform many actions allowed by its document and browser privileges. Adding `sandbox` applies a default set of restrictions; each added token unlocks a specific capability.

Common tokens:

| Token | Permits |
| --- | --- |
| `allow-scripts` | Scripts inside the frame may execute. |
| `allow-same-origin` | Frame retains its real origin instead of receiving a sandboxed opaque origin. |
| `allow-forms` | Forms inside the frame may be submitted. |
| `allow-popups` | Frame may open popups/windows. |
| `allow-popups-to-escape-sandbox` | Opened popups do not inherit sandbox restrictions per applicable rules. |
| `allow-top-navigation` | Frame may navigate the top-level context. |
| `allow-top-navigation-by-user-activation` | Allows certain top-level navigations with user activation. |
| `allow-downloads` | Allows downloads from the frame per browser policy. |
| `allow-modals` | Allows certain modal dialogs such as `alert`, `confirm`, `prompt`. |

Grant only tokens genuinely needed. Do not copy broad token strings like `allow-scripts allow-forms allow-popups allow-top-navigation allow-downloads` out of habit.

### 5.1. Approved Widget

The widget needs JavaScript and must keep its own origin so `postMessage` can be verified by exact origin. You can use:

```html
<iframe
  id="project-widget"
  title="Project status"
  sandbox="allow-scripts allow-same-origin"
  referrerpolicy="no-referrer">
</iframe>
```

Here `allow-same-origin` preserves the `https://widget.partner.test` origin for the widget. The widget remains cross-origin from `https://app.example.test`, so SOP still prevents it from reading the parent's DOM. Combining these two tokens is sound only when the widget is served from a dedicated, controlled origin.

Never use `allow-scripts allow-same-origin` for content sharing the parent's origin. When a frame is same-origin and permitted to run scripts, scripts can access their own frame element, remove the sandbox attribute, and reload, defeating the sandbox. Host untrusted content on a separate origin, ideally a separate site that does not share a cookie domain with the application.

### 5.2. Untrusted Preview

The preview does not need scripts, forms, or popups. Minimal configuration:

```html
<iframe
  id="content-preview"
  src="https://preview.untrusted.test/render/preview-123"
  title="Content preview"
  sandbox
  referrerpolicy="no-referrer">
</iframe>
```

No sandbox tokens are added, so the browser applies all default restrictions. If the preview needs JavaScript for a specific rendering feature, consider only `allow-scripts`; keep the opaque origin by omitting `allow-same-origin`, granting no forms/popups/top navigation, and providing no privileged message bridge.

Opaque origins typically cause `event.origin` on messages from the frame to be the string `"null"`. Many different contexts share `"null"` as their origin serialization; never treat that value as a trusted identity. If exact origin verification and sensitive data exchange are required, use a distinct named origin rather than an opaque origin.

### 5.3. Sandbox Does Not Replace Sanitization

Sandboxing limits the embedded document's capabilities, but does not make content completely safe. Content can still conduct phishing inside its display area, trick users into clicking links, consume resources, or exploit browser bugs. Sanitize data server-side whenever possible, cap sizes, strip unneeded resources, and clearly label the content as user-supplied.

## 6. Permissions Policy for Iframes

If the parent does not use camera, microphone, geolocation, or payment, disable those features in the response:

```http
Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=()
```

If an approved widget requires geolocation, delegate it only to that origin and specific iframe:

```http
Permissions-Policy: camera=(), microphone=(), geolocation=(self "https://widget.partner.test"), payment=()
```

```html
<iframe
  src="https://widget.partner.test/map"
  title="Project map"
  sandbox="allow-scripts allow-same-origin"
  allow="geolocation">
</iframe>
```

The parent's header bounds the allowlist; the iframe's `allow` attribute further restricts features delegated to that frame. User browser permissions remain an independent layer. If the widget does not need geolocation, omit the corresponding directive/attribute.

Never grant camera, microphone, or geolocation to untrusted previews. Test cases where the frame is granted a feature, denied a feature, and where the browser does not support the feature.

## 7. Clickjacking Defense

Clickjacking occurs when an attacker embeds a legitimate page inside an iframe or overlays UI elements to trick users into clicking sensitive controls unwittingly. An admin page could be embedded in another website with a transparent overlay tricking users into clicking a permission-granting button.

### 7.1. Protecting Sensitive Pages

For pages requiring no embedding:

```http
Content-Security-Policy: frame-ancestors 'none'
```

You may add `X-Frame-Options: DENY` for legacy browsers per your support matrix. For pages embeddable only by an internal portal:

```http
Content-Security-Policy: frame-ancestors https://portal.example.test
```

The allowlist must contain exact origins. Never use broad wildcards or substring hostname checks.

### 7.2. Approaches That Are Insufficient

- JavaScript frame-busting like `if (top !== self) top.location = self.location` is not reliable protection; sandboxes and browser policies can block it, and scripts can be bypassed.
- Hiding buttons with CSS does not stop attackers from framing the page or overlaying UI.
- CORS does not prevent clickjacking.
- SameSite cookies do not replace frame policies.
- Client-side `window.top` checks do not replace `frame-ancestors` in HTTP responses.

### 7.3. Defense in Depth for Sensitive Actions

For actions like changing email, adding an administrator, exporting data, or making payments:

- Verify authorization on the server for each resource/action.
- Use re-authentication or step-up authentication for high-risk actions.
- Require CSRF proof for cookie-authenticated state-changing requests.
- Display clear confirmation details rather than relying solely on button placement.
- Never allow parent/iframe messages to automatically execute sensitive actions without valid user intent.

Frame policies prevent certain embedding vectors; authorization remains the final boundary for data and actions.

## 8. Designing the postMessage Protocol

`window.postMessage()` allows two browsing contexts to exchange data even across origins. It is an intentional communication API; browsers do not apply CORS to messages. Therefore, applications must authenticate the sender and validate the data themselves.

### 8.1. Sending with an Exact targetOrigin

Never send data to `"*"` when the destination origin is known:

```js
const WIDGET_ORIGIN = "https://widget.partner.test";

iframe.contentWindow.postMessage(
  { type: "SET_THEME", version: 1, theme: "dark" },
  WIDGET_ORIGIN
);
```

The browser delivers the message only if the document in the target window matches `targetOrigin` at dispatch time. This reduces the risk of delivering messages to the wrong document if the iframe navigated to another origin.

### 8.2. Validating Origin and Source on the Receiver

```js
const PARENT_ORIGIN = "https://app.example.test";

window.addEventListener("message", (event) => {
  if (event.origin !== PARENT_ORIGIN) return;
  if (event.source !== window.parent) return;
  if (!event.data || typeof event.data !== "object") return;
  if (event.data.type !== "SET_THEME") return;
  if (event.data.version !== 1) return;
  if (event.data.theme !== "light" && event.data.theme !== "dark") return;

  document.documentElement.dataset.theme = event.data.theme;
});
```

Both checks have distinct meanings:

- `event.origin` verifies the origin of the sending context at the time of sending.
- `event.source` verifies the message came from the expected browsing context/window, such as `window.parent` or `iframe.contentWindow`.

Never check only `event.data.source === "trusted-app"`; an attacker can fabricate that field. Never use substring checks like `event.origin.includes("example.test")`; compare exact normalized origins.

### 8.3. Schema Validation and Data Bounds

Even after verifying origin/source, validate the payload:

- `event.data` must have the expected type.
- `type` must be on an allowlist of message types.
- `version` must match the protocol version.
- Required fields must have proper types and length/count bounds.
- URLs must be parsed and checked for origin/path if the protocol genuinely requires URLs.
- Numeric values must lie within valid bounds; never interpolate directly into arbitrary CSS/HTML.
- Reject unknown fields if the schema specifies strict matching.
- Rate-limit messages to prevent spam or UI freezes.

Never turn messages into generic commands like `execute(action, args)` or pass strings into `eval`, `innerHTML`, `document.write`, or `new Function`. Each message type should map to a narrow action with explicit permissions.

### 8.4. Never Send Secrets over Messages

Never send session cookies, access tokens, refresh tokens, CSRF secrets, API keys, or personal data the widget does not need. A third-party widget can be compromised even if its origin is allowlisted. Pass only minimal data such as display state or theme.

If the widget needs business data, the parent should call an authorized API and pass only the permitted slice of data. The server must still verify permissions; a message is not proof that the user is authorized to view a resource.

## 9. Using MessageChannel After Handshake

For frequent two-way communication, `MessageChannel` creates a pair of `MessagePort`s. The parent transfers one port to the iframe after verifying the origin/source of a bootstrap message. Subsequent messages travel over the dedicated port rather than having every script in the window share one global event listener.

A MessagePort is a capability: whoever holds a port can send messages over that channel. Therefore, transfer the port only to a verified frame, do not leak the port to unneeded scripts, and expose only a narrow protocol.

### 9.1. Parent HTML

```html
<iframe
  id="project-widget"
  title="Project status"
  sandbox="allow-scripts allow-same-origin"
  referrerpolicy="no-referrer">
</iframe>
```

The parent sets `src` after attaching the `load` listener so the initial load is not missed:

```js
const WIDGET_ORIGIN = "https://widget.partner.test";
const frame = document.querySelector("#project-widget");
let activePort = null;
let connectionVersion = 0;

function isRecord(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

function handleWidgetMessage(data, currentConnection) {
  if (currentConnection !== connectionVersion) return;
  if (!isRecord(data) || data.version !== 1) return;

  if (data.type === "READY") {
    document.documentElement.dataset.widgetState = "ready";
    return;
  }

  if (data.type === "RESIZE") {
    if (!Number.isInteger(data.height)) return;
    if (data.height < 160 || data.height > 640) return;
    frame.style.height = `${data.height}px`;
  }
}

frame.addEventListener("load", () => {
  activePort?.close();
  activePort = null;
  connectionVersion += 1;

  const currentConnection = connectionVersion;
  const channel = new MessageChannel();
  activePort = channel.port1;
  activePort.onmessage = ({ data }) => {
    handleWidgetMessage(data, currentConnection);
  };
  activePort.start();

  frame.contentWindow.postMessage(
    { type: "INIT", version: 1 },
    WIDGET_ORIGIN,
    [channel.port2]
  );
});

frame.src = `${WIDGET_ORIGIN}/embed/project-status`;

function setWidgetTheme(theme) {
  if (theme !== "light" && theme !== "dark") return;
  activePort?.postMessage({ type: "SET_THEME", version: 1, theme });
}
```

Key points:

- The iframe URL is a constant/allowlist; never concatenate user input directly into the hostname.
- `targetOrigin` is an exact origin.
- The parent closes the old port and increments the connection version on every frame reload.
- The parent accepts only `READY` and `RESIZE` matching the schema.
- Height is clamped within valid bounds; the widget cannot ask the parent to navigate or call arbitrary APIs.
- `setWidgetTheme()` sends only two allowlisted values.

In production code, verify element existence, handle `postMessage` errors when the frame is not ready, and clean up ports on component unmount. If the frame can be navigated by the user, handle navigation/error states and controlled reconnection.

### 9.2. Widget JavaScript

The widget accepts the bootstrap message only from the parent origin and the exact parent window:

```js
const PARENT_ORIGIN = "https://app.example.test";
let activePort = null;

function isRecord(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

window.addEventListener("message", (event) => {
  if (event.origin !== PARENT_ORIGIN) return;
  if (event.source !== window.parent) return;
  if (!isRecord(event.data)) return;
  if (event.data.type !== "INIT" || event.data.version !== 1) return;
  if (event.ports.length !== 1) return;

  activePort?.close();
  activePort = event.ports[0];

  activePort.onmessage = ({ data }) => {
    if (!isRecord(data) || data.version !== 1) return;

    if (data.type === "SET_THEME") {
      if (data.theme !== "light" && data.theme !== "dark") return;
      document.documentElement.dataset.theme = data.theme;
    }
  };

  activePort.start();
  activePort.postMessage({ type: "READY", version: 1 });
});

function reportHeight() {
  if (!activePort) return;
  const height = Math.ceil(document.documentElement.scrollHeight);
  if (!Number.isInteger(height) || height < 160 || height > 640) return;
  activePort.postMessage({ type: "RESIZE", version: 1, height });
}
```

The widget does not accept arbitrary URLs, does not receive tokens, and has no message types such as `FETCH_URL`, `EXECUTE`, `OPEN_ADMIN`, or `DELETE_RESOURCE`. If new functionality is needed, add a specific message type, validate its fields, and define corresponding server-side authorization.

MessagePorts do not automatically carry `origin` on individual messages. The receiver trusts the port based on it having been transferred during a verified bootstrap. Consequently, checking `event.origin`/`event.source` before transferring the port is vital; afterward, schema validation is still required for every message received over the port.

### 9.3. Limits of the Handshake

The handshake verifies that the frame was at the expected origin and window at connection time. It does not prove the widget code is vulnerability-free, does not protect the widget from XSS within the widget's own origin, and does not protect the parent if the parent origin suffers XSS. `connectionVersion` helps ignore messages from stale connections in the example; it is neither a credential nor an authorization mechanism.

If a protocol needs request-response semantics, use random request IDs, timeouts, operation allowlists, and response schemas. Do not treat a request ID as proof of user consent. For sensitive actions, the parent must require proper user intent and the server must authorize independently.

## 10. Opaque Origins and Messages from Sandboxes

A sandboxed iframe without `allow-same-origin` typically receives an opaque origin. When sending messages, `event.origin` can be `"null"`. Different opaque origins cannot be distinguished by this string alone.

Safety rules:

- Never treat `event.origin === "null"` as a trusted origin.
- Never send secrets to an opaque-origin frame.
- Never use `targetOrigin: "*"` for sensitive data.
- If communication is necessary, transfer only a very narrow capability to the exact `contentWindow` and validate `event.source` plus schema.
- Preferably, use a distinct named origin for widgets requiring exact origin verification.
- Never grant privileged API calling rights to an opaque-origin preview.

With an opaque-origin frame, browsers may require `targetOrigin: "*"` to post messages because there is no specific origin to match. That is why sensitive protocols should avoid relying on opaque-origin frames. If unavoidable, send only non-sensitive data and provide a minimally scoped channel; never turn it into a proxy for parent privileges.

## 11. Navigation, Redirects, and Iframe Lifecycle

Iframes can reload, redirect, change `src`, be removed, or be recreated by an SPA. A message sent to `contentWindow` can be delivered to another document if the frame navigated before the message was processed; an exact `targetOrigin` lets the browser drop the message if the target origin no longer matches at dispatch time.

When managing lifecycle:

- Use constant or allowlisted URLs; never take `src` directly from user input.
- Register listeners before setting `src`.
- Close old MessagePorts when the frame reloads or the component unmounts.
- Establish a fresh handshake for each new document.
- Ignore messages belonging to stale connection versions.
- Do not retain privileges or sensitive state merely because an iframe still exists.
- Handle timeouts, frame load errors, and partner outages.
- When switching accounts or logging out, close channels and clear data provided to the widget.

Do not assume redirects preserve the origin or that the frame always loads the initial URL. CSP `frame-src` limits loaded frame sources, while the destination response's `frame-ancestors` controls who may embed it; verify both sides.

## 12. CORS, SOP, and postMessage Do Not Replace Each Other

Three commonly confused mechanisms:

| Mechanism | Applies To | Role |
| --- | --- | --- |
| SOP | Documents/windows/storage across origins | Restricts reading cross-origin data. |
| CORS | Certain script-initiated cross-origin requests | Allows JavaScript to read responses when the server grants permission. |
| `postMessage` | Communication between browsing contexts | Enables intentional communication across origin boundaries; code must verify sender and payload. |

A parent can embed a cross-origin iframe without needing CORS. The parent cannot freely read the iframe's DOM, yet can send messages. CORS does not authenticate messages and does not restrict actions taken by the receiver. If the widget calls its own API, those requests are governed by the CORS/API rules of the widget's origin.

Never enable `Access-Control-Allow-Origin: *` to fix iframe or `postMessage` issues. Identify the exact mechanism blocking the behavior.

## 13. Integrating CSRF and Authorization for Messages

Suppose the widget sends a `REQUEST_EXPORT` message. The parent must not turn this message into an immediate API call. If the product genuinely requires that action:

1. Accept messages only from verified origin/source and the proper channel.
2. Validate schema, resource identifier, and protocol version.
3. Display explicit confirmation to the user if the action is sensitive.
4. Send the request to the backend using the current session and CSRF proof if using cookie authentication.
5. The backend verifies session, CSRF, role, tenant, and resource permissions.
6. Write an audit event with a request ID; never log tokens or sensitive data.

A valid origin only proves the message came from a context at that origin. It does not prove the user consented, that the widget is uncompromised, or that the user is authorized on the resource.

Never allow an iframe to dictate `userId`, `tenantId`, role, or authorization scope. The backend extracts the principal from the authenticated session/token and enforces authorization itself.

## 14. Integrating CSP, Referrer-Policy, and Cookies

A sample configuration for the parent app:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-src https://widget.partner.test https://preview.untrusted.test; frame-ancestors 'none'; connect-src 'self' https://api.example.test
Referrer-Policy: no-referrer
Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=()
X-Content-Type-Options: nosniff
```

Widget response:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors https://app.example.test
Referrer-Policy: no-referrer
X-Content-Type-Options: nosniff
Cache-Control: private, no-store
```

Headers must be tailored to actual resources. The parent's `frame-src` permits loading both frames; the widget's `frame-ancestors` permits embedding only by the app. The preview should have its own CSP, needing no scripts if displaying static content only, and sharing no cookies/sessions with the app.

Never use broad Domain cookies like `.example.test` if subdomains have different trust levels. In particular, user-controlled content should be served from a separate site without the application's authentication cookies. `HttpOnly` stops JavaScript from reading cookies, yet does not stop the browser from sending cookies in all request contexts; combine with appropriate SameSite and CSRF defenses.

## 15. Integrated Lab

### 15.1. Preparing the Environment

Set up three HTTPS hostnames in staging:

```text
https://app.example.test          Parent application
https://widget.partner.test      Approved widget
https://preview.untrusted.test   User content preview
```

Environment requirements:

- Use valid test certificates and never point hostnames to production.
- Parent and widget have different origins; preview resides on a separate site.
- Never use production cookies or real accounts.
- Widget returns fixture data only and has no rights to call admin APIs.
- Preview uses harmless markers to test that scripts/forms/popups are restricted.
- Enable request ID logging and CSP reporting in staging; never log cookies/tokens.

### 15.2. Configuring the Parent

1. Set CSP `frame-src` for only `widget.partner.test` and `preview.untrusted.test`.
2. Set `frame-ancestors 'none'` for the parent app.
3. Set `Permissions-Policy` to disable camera, microphone, geolocation, and payment if the parent does not need them.
4. Embed the widget with minimal sandbox for JavaScript and its separate origin.
5. Embed the preview with an empty sandbox, granting no forms/scripts/popups/top navigation.
6. Set `referrerpolicy="no-referrer"` if frames do not need referrer information.
7. Register listeners before assigning `src` and use only allowlisted URLs.

### 15.3. Configuring the Widget

1. Return `frame-ancestors https://app.example.test`.
2. Do not return `X-Frame-Options` conflicting with the cross-origin embed requirement.
3. Execute only scripts packaged from the widget origin.
4. Establish a `MessageChannel` after receiving INIT from the exact parent origin/source.
5. Send only `READY` and `RESIZE`; accept only `SET_THEME`.
6. Validate version, type, fields, and height bounds.
7. Close old ports upon receiving a new handshake or document unload.

### 15.4. Configuring the Preview

1. Serve content from a separate origin without the parent's session cookies.
2. Sanitize content if rendering rich text; never pass raw input to HTML sinks.
3. Grant no scripts, forms, popups, downloads, or top navigation without explicit requirements.
4. Expose no `postMessage` bridge capable of accessing parent privileges.
5. Cap document sizes and downloaded resources.
6. If scripts must be supported in preview, add only `allow-scripts`, keep the opaque origin, and pass no secrets.

### 15.5. Testing Clickjacking

1. From `https://attacker.test`, attempt to embed the parent app.
2. Confirm the browser blocks it due to `frame-ancestors 'none'`.
3. Attempt to embed the widget from a disallowed origin.
4. Confirm the widget blocks ancestors outside the allowlist.
5. Test account/admin pages and confirm they do not render in external frames.
6. Inspect actual responses through CDN/gateway to ensure headers are not stripped or overwritten.

### 15.6. Testing Messaging

1. Send INIT from the parent with valid origin/source; widget replies READY.
2. Send INIT from an attacker origin; widget ignores it.
3. Send a message from the same origin but a different frame; widget ignores it because `event.source` is not `window.parent`.
4. Send a message with wrong version, non-allowlisted type, or missing port; widget does not connect.
5. Send `RESIZE` with negative height, oversized height, string, or object; parent does not alter layout.
6. Send types like `EXECUTE`, `FETCH_URL`, or `DELETE_RESOURCE`; parent/widget ignore them.
7. Navigate the iframe to another URL then reload; old port closes and new handshake succeeds only with the valid origin.
8. Remove iframe/unmount component; no active listeners/ports remain.
9. Log out of parent; close channel and clear data passed to the widget.

## 16. Sample Playwright Tests

### 16.1. Verifying a Valid Message Handshake

Tests run in staging with both configured origins:

```ts
import { test, expect } from "@playwright/test";

test("approved widget establishes a narrow message channel", async ({ page }) => {
  await page.goto("https://app.example.test/projects/test-project");

  await expect(page.locator("html")).toHaveAttribute("data-widget-state", "ready");

  await page.getByRole("button", { name: "Use dark theme" }).click();
  await expect(page.frameLocator("#project-widget").locator("html"))
    .toHaveAttribute("data-theme", "dark");
});
```

This example assumes the parent has a "Use dark theme" button calling `setWidgetTheme("dark")`. The test verifies the result in the widget's document via Playwright's frame locator; it does not require the parent to expose the MessagePort to test code.

### 16.2. Verifying frame-src Blocks Origins Outside the Allowlist

```ts
test("parent CSP blocks an unapproved frame origin", async ({ page }) => {
  await page.goto("https://app.example.test/projects/test-project");

  const violation = page.evaluate(() => new Promise<string>((resolve) => {
    document.addEventListener("securitypolicyviolation", (event) => {
      if (event.violatedDirective === "frame-src") {
        resolve(event.violatedDirective);
      }
    }, { once: true });
  }));

  await page.evaluate(() => {
    const frame = document.createElement("iframe");
    frame.src = "https://attacker.test/frame";
    document.body.append(frame);
  });

  await expect(violation).resolves.toBe("frame-src");
});
```

Fixtures must disallow `attacker.test` in `frame-src`. You can also check the CSP report endpoint or browser console, while ensuring no sensitive URLs/queries are logged in reports.

### 16.3. Testing the Preview Sandbox

In staging, place harmless script/form/popup markers inside the preview. Confirm scripts do not run, forms do not submit, popups/top navigation do not open, and the parent receives no privileged messages. If the preview has `allow-scripts`, verify scripts execute only in an opaque origin and cannot read app cookies/storage.

### 16.4. Testing Invalid Message Sources

Open an attacker page embedding the widget iframe and send an INIT with the same schema. The widget must not connect because `event.origin` does not match `PARENT_ORIGIN`. Create a second iframe on the attacker origin to test `event.source`; only the exact `window.parent` may be accepted.

Do not merely assert that the handler does not throw. Verify there is no `READY`, no active port created, and no unexpected state/UI changes.

## 17. Security Test Matrix

| Group | Scenario | Expected Result |
| --- | --- | --- |
| Parent CSP | Load iframe from allowlisted origin | Frame loads. |
| Parent CSP | Load iframe from non-allowlisted origin | Browser blocks via `frame-src`. |
| Child CSP | Widget embedded by app origin | Allowed per `frame-ancestors`. |
| Child CSP | Widget embedded by attacker origin | Browser blocks framing. |
| Clickjacking | Account/admin page embedded outside allowlist | Protected page does not render inside frame. |
| Widget sandbox | Scripts required | Only scripts permitted; popups/top navigation remain restricted. |
| Preview sandbox | Untrusted content | Scripts/forms/popups blocked under empty sandbox. |
| Origin isolation | Preview attempts to read parent DOM/cookies | Blocked by SOP/sandbox; no app credentials present in preview. |
| Message origin | Message from valid widget origin | Passes origin check. |
| Message source | Message from another window on the same origin | Rejected due to wrong source. |
| Message schema | Invalid type/version/fields | Rejected with no side effects. |
| Message bounds | Negative or oversized height | Rejected; layout unchanged. |
| Message capability | Widget requests arbitrary action | No matching handler; no API call made. |
| Opaque origin | `event.origin` is `null` | Not treated as trusted identity. |
| Navigation | Frame reload/redirect | Old port closed; new handshake verified. |
| Logout | Parent session ends | Channel closed and private data cleared. |
| Permissions Policy | Frame attempts ungranted camera/geolocation | Browser denies feature. |
| Referrer | Frame is loaded | Sends no referrer beyond selected policy. |
| API authorization | Valid message requests resource not belonging to user | Backend rejects independently of message. |

## 18. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using only `frame-src` to protect a page from clickjacking | Other websites can still embed the page if response lacks proper frame-ancestors/XFO. | Set `frame-ancestors` on the protected document. |
| Using `frame-ancestors` to restrict iframes loaded by parent | Parent can still load unexpected frames. | Use `frame-src` on the parent. |
| Granting all sandbox tokens | Frame can submit forms, open popups, or navigate unexpectedly. | Grant only minimal tokens per feature. |
| Combining `allow-scripts allow-same-origin` with a frame same-origin to parent | Scripts in frame can strip sandbox under matching conditions. | Use a separate origin; avoid this combination on same-origin content. |
| Using `targetOrigin: "*"` for known-origin widgets | Messages may reach another document after navigation. | Use exact destination origin. |
| Checking only `event.data.source` | Attacker fabricates identical field. | Verify `event.origin` and `event.source`. |
| Checking origin without checking source | Another window on the same origin can send messages. | Verify the expected browsing context as well. |
| Trusting message after origin check | Payload can still have wrong types, oversized values, or dangerous action requests. | Validate schema, type, bounds, and rate. |
| Using generic `EXECUTE` message types | Iframe can become a proxy for privileged APIs. | Narrow protocol, action allowlist, and server-side authorization. |
| Treating CORS as postMessage control | CORS does not authenticate or filter window messages. | Implement dedicated sender validation. |
| Trusting `event.origin === "null"` | Multiple opaque contexts share the same serialization. | Do not treat null as a trusted origin; avoid sensitive bridges. |
| Not closing MessagePort when frame reloads | Stale connection may continue handling invalid state/messages. | Close port, increment generation, and re-handshake. |
| Using only JavaScript frame-busting | Can be neutralized by sandboxes or browser policies. | Use CSP `frame-ancestors` and compatible legacy policies. |

## 19. Pre-Release Checklist

### Frame Policy

- [ ] Parent has an exact `frame-src` allowlist.
- [ ] Sensitive pages have `frame-ancestors 'none'` or a narrow allowlist.
- [ ] Cross-origin widgets have `frame-ancestors` permitting only approved parents.
- [ ] No `X-Frame-Options` conflicts with embedding requirements.
- [ ] CSP is delivered via response headers and verified through CDN/gateway.

### Sandbox and Permissions

- [ ] Each iframe has minimal sandbox tokens.
- [ ] Untrusted content does not share origin/site with the app and holds no app session cookies.
- [ ] `allow-scripts allow-same-origin` is not used on content same-origin to parent.
- [ ] Permissions Policy disables unneeded features; iframes are delegated only specific features.
- [ ] Popups, forms, downloads, or top navigation are not granted without justification.

### Message Protocol

- [ ] Messages are sent with an exact `targetOrigin`.
- [ ] Receivers verify `event.origin` and `event.source`.
- [ ] Payloads enforce schema/version/type allowlists and size/value bounds.
- [ ] `eval`, `innerHTML`, or generic command dispatch are never used with messages.
- [ ] Tokens, cookies, CSRF secrets, or unnecessary data are never sent.
- [ ] MessagePorts are transferred only after verified bootstrap and closed when frames change.
- [ ] Sensitive actions still require user intent, CSRF, and server authorization.

### Testing and Operations

- [ ] Allow/deny tests exist for `frame-src` and `frame-ancestors`.
- [ ] Clickjacking tests exist for account/admin pages.
- [ ] Tests cover invalid message origin/source/schema.
- [ ] Tests cover navigation, reload, logout, and cleanup.
- [ ] Tests verify browser features blocked by Permissions Policy.
- [ ] Logs contain no tokens, cookies, raw message payloads, or unneeded personal data.
- [ ] Owner and review process exist when adding new widgets/origins/frames.

## 20. Deliverables

Upon completing the lab, prepare the following artifacts in your team's exercise environment:

1. A trust boundary diagram showing parent, widget, preview, API, and origins.
2. CSP/Permissions Policy configurations for the parent and each frame, with rationale for each permitted origin/feature.
3. List of sandbox tokens for each iframe and corresponding functional requirements.
4. Message protocol specification with types, versions, schemas, send/receive directions, and privileges per message.
5. Test evidence for clickjacking, `frame-src`, `frame-ancestors`, sandbox, and message validation.
6. Navigation/reload/logout test results proving stale channels are closed.
7. List of remaining limitations, tested browsers/versions, and responsible owners.

Never include real cookies, tokens, account data, or raw HAR files in artifacts. Use markers and mock accounts.

The exercise is complete when the parent embeds only approved origins, sensitive pages cannot be clickjacked, untrusted previews are tightly sandboxed, the widget exchanges only narrow-schema messages over a verified channel, and all business actions remain independently authorized by the server.
