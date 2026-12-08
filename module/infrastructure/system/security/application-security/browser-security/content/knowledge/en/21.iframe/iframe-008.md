# Iframe isolation

> **Chapter:** Iframe  
> **Module:** Application Security — Browser Security (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`)

An `iframe` creates a separate **browsing context** inside the current page. The parent page can embed content from another origin, while the browser enforces the Same-Origin Policy (SOP), sandbox, and permission policies to limit what both sides may do. This is the foundation for embedding videos, maps, partner widgets, or user-supplied content while maintaining boundaries between applications.

However, `iframe` does not automatically equate to a secure environment. A same-origin frame may have broad DOM access; a cross-origin frame is restricted by SOP yet can still render content, send requests, and communicate via `postMessage`; sandbox can make the origin opaque and restrict scripts, forms, popups, or navigation. Configuration must stem from the trust level of the embedded content and the permissions the feature genuinely needs.

## 1. Learning Objectives

After this lesson, you can:

1. Describe an iframe's browsing context and the parent/child relationship.
2. Explain how SOP restricts DOM access between different origins.
3. Configure the `sandbox` attribute according to the principle of least privilege.
4. Distinguish a sandboxed opaque origin from the embedded document's real origin.
5. Identify the risks of combining `allow-scripts` and `allow-same-origin`.
6. Design `postMessage` communication with source, target, and data schema verification.
7. Distinguish `frame-src`, `frame-ancestors`, Permissions Policy, and iframe `allow`.
8. Evaluate cookies, storage, navigation, and popups in iframes.
9. Verify parent/child boundaries in a lab environment.

## 2. An iframe creates a separate browsing context

When an HTML document contains:

```html
<iframe src="https://widget.example.net/embed" title="Widget"></iframe>
```

the browser creates a child browsing context and loads the document at the specified URL. The parent document and child document have separate documents, windows, navigation histories, and lifecycles. The parent can hold a reference to `iframe.contentWindow`; child content can reference `window.parent` or `window.top` according to the frame hierarchy.

```mermaid
flowchart TD
    A["Top-level page: app.example.com"] --> B["iframe browsing context"]
    B --> C["Child document: widget.example.net"]
    A --> D["Parent DOM / JavaScript"]
    C --> E["Child DOM / JavaScript"]
    D -. "SOP restricts direct access" .-> E
    E -. "SOP restricts direct access" .-> D
    D <-->|"postMessage / MessageChannel"| E
```

A page can contain multiple nested iframes. Each frame is a separate context; origin and policies are evaluated for each document. The parent trusting a child frame does not automatically make grandchild frames embedded by the child trustworthy.

## 3. Origin is the primary access boundary

An origin is defined by the tuple:

```text
scheme + host + port
```

Example:

| URL | Relationship to `https://app.example.com` |
| --- | --- |
| `https://app.example.com/profile` | Same-origin |
| `https://app.example.com:8443/` | Cross-origin because port differs |
| `http://app.example.com/` | Cross-origin because scheme differs |
| `https://widget.example.com/` | Cross-origin because host differs |
| `https://example.net/` | Cross-origin |

SOP restricts scripts at one origin from directly reading or modifying the DOM and many properties of a document at another origin. A cross-origin parent cannot arbitrarily read `iframe.contentDocument.body`, read the child's private JavaScript variables, or access the child's cookies. Likewise, the child cannot freely read the parent's DOM.

SOP does not prevent the browser from loading an iframe, rendering content, sending requests, or allowing controlled two-way communication. Certain `Window` properties are designed for cross-origin communication, including `postMessage`. This is why SOP is a DOM/API access boundary, not a ban on all network interaction between two origins.

## 4. Same-origin iframes and cross-origin iframes

An iframe that is same-origin with its parent can have broader access permissions if not restricted by sandbox. For example, the parent can read the child DOM via `contentDocument`, and the child can access certain properties of the parent.

For cross-origin iframes, direct DOM access is blocked by SOP. Example:

```js
const frame = document.querySelector("#partner-frame");

try {
  // Succeeds only if the frame document is same-origin with appropriate permissions.
  console.log(frame.contentDocument.body.textContent);
} catch (error) {
  console.log("Cross-origin DOM read is not permitted", error);
}
```

Do not rely on DOM access failure as the sole defense. Assume the child can still send requests to its server, render UI, navigate within browser limits, and send messages through APIs exposed by the application.

## 5. `sandbox` restricts iframe capabilities

The `sandbox` attribute instructs the browser to apply restrictions to embedded content. When `sandbox` is declared without allowing tokens, the browser applies a strict set of restrictions, including a sandboxed origin and blocking scripts, form submission, popups, and top-level navigation per sandbox rules.

Strong restriction example:

```html
<iframe
  src="https://untrusted.example.net/content"
  sandbox
  title="Untrusted content"></iframe>
```

The frame can still display content, yet many features are disabled. When the application needs a specific capability, add only the corresponding token after assessment.

```html
<iframe
  src="https://widget.example.net/embed"
  sandbox="allow-scripts"
  title="Interactive widget"></iframe>
```

This example lets scripts run in the frame while keeping other sandbox restrictions, including a sandboxed opaque origin if `allow-same-origin` is absent.

## 6. Common sandbox tokens

| Token | Relaxed permission | Security considerations |
| --- | --- | --- |
| `allow-scripts` | Allows scripts inside the frame to run | Scripts can modify DOM, send requests, and communicate; enable only when needed |
| `allow-same-origin` | Keeps the document's real origin instead of forcing an opaque origin | Removes the origin isolation layer created by sandbox; evaluate carefully |
| `allow-forms` | Allows form submission | Forms can send data or trigger server-side operations |
| `allow-popups` | Allows opening popups | Popups can lead users to other content; also check `allow-popups-to-escape-sandbox` |
| `allow-popups-to-escape-sandbox` | Opened popups do not inherit the frame's sandbox | Strong permission; grant only when the popup flow genuinely needs it |
| `allow-top-navigation` | Allows navigating the top-level browsing context | Can navigate users away from the parent page |
| `allow-top-navigation-by-user-activation` | Allows top-level navigation when user activation is present | More restricted, yet navigation behavior still requires review |
| `allow-downloads` | Allows downloading files from the frame | Can be abused to download unwanted content |
| `allow-modals` | Allows `alert`, `confirm`, `prompt` | Can disrupt or mislead UI |
| `allow-pointer-lock` | Allows Pointer Lock API | Enable only for experiences requiring cursor lock |
| `allow-presentation` | Allows Presentation API | Grant only for necessary presentation features |
| `allow-storage-access-by-user-activation` | Allows requesting Storage Access API with user activation | Does not automatically grant access to all third-party cookies |

The token list and behavior may vary by specification/browser. Check documentation and your product's browser matrix before relying on a specific token.

## 7. Opaque origin when `allow-same-origin` is missing

A sandboxed iframe without the `allow-same-origin` token is placed in an **opaque origin**. It does not retain the normal origin tuple of the URL that loaded the content for same-origin comparisons. This isolates the frame more strongly from the parent and other documents.

Observable effects:

- The child document is not same-origin with the parent merely because the URL is on the same host.
- Certain storage APIs or origin-based resource accesses may be restricted or behave differently.
- When the child sends `postMessage`, `event.origin` on the receiving side is normally the string `"null"` for opaque-origin documents.
- The parent cannot use a specific origin tuple to authenticate senders from an opaque frame.
- When sending messages to an opaque-origin target, `targetOrigin: "*"` is often required because there is no specific origin to match.

The last point is critical: do not send secret data to an opaque frame merely because you know the iframe's initial URL. If communication is required, design a narrow capability protocol, bind messages to the exact `iframe.contentWindow`, send minimal data, and never treat `event.origin === "null"` as a trusted identity.

## 8. Risk of combining `allow-scripts` and `allow-same-origin`

The following combination requires special caution:

```html
<iframe
  src="/untrusted-content/preview"
  sandbox="allow-scripts allow-same-origin"
  title="Preview"></iframe>
```

If the child document is **same-origin with the parent**, `allow-scripts` allows scripts to run and `allow-same-origin` keeps the real origin. The child can then have enough same-origin permissions to access the parent and manipulate the iframe element in the parent DOM, including removing the `sandbox` attribute and reloading the frame. This can defeat the purpose of the sandbox.

If content genuinely needs to run scripts without needing same-origin privileges, keep the sandbox opaque by omitting `allow-same-origin`. If `allow-same-origin` is required for a widget, place the widget on a separate origin from the parent and govern it as an independent application; SOP still prevents cross-origin widgets from accessing the parent DOM.

Do not treat a path like `/untrusted-content/` on the same host as a security boundary. Origins do not include paths. User content on the same scheme/host/port remains same-origin even in a different directory.

## 9. `srcdoc` and the origin of inline content

`srcdoc` allows putting HTML content directly in an iframe attribute:

```html
<iframe srcdoc="<p>Preview content</p>" title="Preview"></iframe>
```

A `srcdoc` document typically inherits the embedding page's origin unless forced into an opaque origin by sandbox. Therefore, placing untrusted HTML into `srcdoc` without sandboxing lets the content execute under the application's origin and create severe DOM XSS.

If untrusted HTML must be rendered via `srcdoc`, sandbox it with minimal permissions—usually starting with `sandbox` and no tokens, then relaxing only required permissions. Do not interpolate user input into the `srcdoc` attribute via HTML string concatenation. Construct documents safely, serialize for the appropriate context, and test sandbox/origin in the browser.

An iframe `src` pointing to a separate subdomain is also not automatically safe if the subdomain server can be taken over, serves user-controlled content, or shares credentials with the main application. A separate origin must be operated as a real boundary: DNS, hosting, cookie scope, CSP, and deployment pipelines must all be secured.

## 10. Parent/child communication with `postMessage`

When two cross-origin frames need to communicate, use `window.postMessage` instead of trying to read the DOM directly. The sender specifies the target origin; the receiver verifies `origin`, `source`, and message structure.

Example of parent sending to a widget with a fixed origin:

```js
const frame = document.querySelector("#partner-frame");
const widgetOrigin = "https://widget.example.net";

frame.contentWindow.postMessage(
  { type: "SET_THEME", theme: "dark" },
  widgetOrigin
);
```

Child verifies the sender:

```js
const parentOrigin = "https://app.example.com";

window.addEventListener("message", (event) => {
  if (event.origin !== parentOrigin) return;
  if (event.source !== window.parent) return;

  const data = event.data;
  if (!data || data.type !== "SET_THEME") return;
  if (data.theme !== "light" && data.theme !== "dark") return;

  applyTheme(data.theme);
});
```

Checking `event.origin` confirms the sender's origin at the time the message was sent; checking `event.source` binds the message to the expected browsing context. Validate the schema and values of every field because an otherwise valid sender can still send malformed or malicious data.

## 11. Security rules for `postMessage`

- Use an exact `targetOrigin`; do not use `"*"` when the target has a known origin tuple.
- Receiver performs exact comparison on `event.origin`; do not use `includes`, `endsWith`, or loose regexes like `example.com`.
- Check `event.source` if only a specific frame/window is accepted.
- Validate `event.data` against a schema: types, fields, enums, lengths, and size limits.
- Expose only the minimum message types required for the feature.
- Do not send cookies, access tokens, refresh tokens, or long-lived secrets over messages.
- Do not execute received strings with `eval`, `Function`, or `innerHTML`.
- Handle iframe navigation/reload: the same `WindowProxy` can persist across navigations while the document inside has changed.
- Clearly define who can initiate a handshake and what permissions are granted after the handshake.

Do not validate origin via substring matching:

```js
// Wrong: attacker.example.com.evil.test can contain this substring.
if (event.origin.includes("example.com")) {
  handleMessage(event.data);
}
```

Compare exact origins instead:

```js
if (event.origin !== "https://widget.example.com") return;
```

## 12. `postMessage` with an opaque origin

If a sandboxed iframe lacks `allow-same-origin`, its origin is opaque. Messages from this frame arrive at the parent with `event.origin === "null"`. Many different documents can also have opaque origins, so the string `"null"` does not authenticate identity.

If communication must be supported:

1. Confirm `event.source === iframe.contentWindow` to bind to the expected browsing context.
2. Use a one-time handshake and random, narrowly scoped, short-lived capabilities if the architecture requires it.
3. Send capabilities to the frame only after controlling the URL/load lifecycle and never send account secrets.
4. Do not grant permission to read data or perform sensitive actions based solely on `origin === "null"`.
5. If strong origin verification is needed, consider moving the widget to a separate origin with an explicit tuple and appropriate sandbox.

Because an opaque target has no origin tuple to match against, the sender may be forced to use `targetOrigin: "*"`. This makes destination control harder; avoid sending messages containing sensitive data in this situation.

## 13. Using `MessageChannel` when a private channel is needed

`MessageChannel` creates two `MessagePort` instances that can be transferred to two contexts to communicate over a private channel after initialization. It is useful when a stateful two-way protocol is needed, though it does not automatically authenticate the peer's identity.

Example of the parent creating a channel and transferring a port to an identified child:

```js
const frame = document.querySelector("#partner-frame");
const widgetOrigin = "https://widget.example.net";
const channel = new MessageChannel();

channel.port1.onmessage = (event) => {
  const message = event.data;
  if (!message || message.type !== "READY") return;
  // Process response per defined schema.
};

frame.contentWindow.postMessage(
  { type: "INIT" },
  widgetOrigin,
  [channel.port2]
);
```

The child receives the port via `event.ports[0]` after verifying the parent's origin/source. Every message on the port must still be validated. Do not transfer a privileged port to an unverified frame; holding the port only proves the recipient was handed the capability, not that the code inside is safe.

## 14. Permissions Policy and the `allow` attribute

An iframe can request permission to use browser features such as camera, microphone, geolocation, or fullscreen. Permissions Policy helps the parent and server restrict use of these features.

Parent response header example:

```http
Permissions-Policy: camera=(), microphone=(), geolocation=()
```

The header above is an example of **denying all** those features completely. If the parent genuinely needs to delegate camera/microphone to a specific partner frame, the header must allow that origin, for example:

```http
Permissions-Policy: camera=(self "https://meeting.example.net"), microphone=(self "https://meeting.example.net"), geolocation=()
```

Example of an iframe granted only needed permissions:

```html
<iframe
  src="https://meeting.example.net/room"
  allow="camera https://meeting.example.net; microphone https://meeting.example.net; fullscreen https://meeting.example.net"
  title="Meeting room"></iframe>
```

`allow` is a feature delegation/restriction mechanism for the frame; it does not replace `sandbox`, SOP, or `frame-ancestors`. The parent's Permissions Policy header sets the upper bound; the `allow` attribute on the iframe can further restrict or grant permissions within what the policy permits. The browser may also require separate user permission.

If the parent's header sets `camera=()` or `microphone=()`, the iframe's `allow` attribute cannot re-open those permissions. The two header examples above illustrate two different policies: one denies everything, while the other delegates to a specific meeting origin.

Do not grant `camera`, `microphone`, `geolocation`, or other capabilities to all iframes by default. Delegate only the features the widget needs, and verify browser support for the corresponding directives.

## 15. CSP: `frame-src` and `frame-ancestors`

These two directives control opposite directions:

| Directive | Configured on | Controls |
| --- | --- | --- |
| `frame-src` | Parent page | Which sources the current page is allowed to load into iframes/frames |
| `frame-ancestors` | Child page | Which origins are allowed to embed the current page |

Example parent loading frames only from an approved widget:

```http
Content-Security-Policy: default-src 'self'; frame-src 'self' https://widget.example.net
```

Example child allowing only a specific portal to embed it:

```http
Content-Security-Policy: frame-ancestors https://app.example.com
```

`frame-src` helps the parent control frame sources, while `frame-ancestors` helps the child prevent clickjacking or unintended embedding. A secure integration typically requires both sides to be configured properly.

## 16. Sandboxing via CSP response header

CSP includes the `sandbox` directive so a server can ask the browser to apply sandbox restrictions to the response document itself. Example:

```http
Content-Security-Policy: sandbox allow-scripts
```

This directive resembles some restrictions of the iframe `sandbox` attribute, sent from the document's response. It is useful when the server wants to guarantee the document is always sandboxed regardless of whether the parent adds the attribute. Not all HTML sandbox tokens are permitted in CSP sandbox; check grammar and browser support before deploying.

A parent-set iframe `sandbox` attribute and a response-sent CSP `sandbox` can both apply. Restrictions from multiple layers do not relax one another; test actual behavior when policies overlap.

## 17. Cookies, storage, and authentication in iframes

Iframes do not have a cookie store completely isolated from the browser profile. Cookies are evaluated by host/domain, path, `Secure`, `SameSite`, partitioning, and browser policies. Therefore:

- A same-origin iframe can use cookies matching the parent.
- A cross-site iframe may have third-party cookies restricted; `SameSite=None; Secure` is necessary in many flows yet does not guarantee the browser will allow cookies.
- Storage access and partitioning can differ across browsers and private modes.
- A sandbox opaque origin can prevent origin-based storage APIs from functioning like a document with an origin tuple.
- Do not pass session tokens to a child via query strings or `postMessage` just to bypass cookie restrictions.

If a widget requires login, design an officially supported integration flow, considering top-level authentication, short-lived tokens with appropriate audience/expiry, or the Storage Access API when genuinely needed and browser-supported. Do not assume an iframe can always use session cookies like a top-level page.

## 18. Navigation, popups, and forms

Sandbox can block or restrict actions such as submitting forms, opening popups, downloading files, and top-level navigation. Grant tokens only when required by the feature:

```html
<iframe
  src="https://editor.example.net/embed"
  sandbox="allow-scripts allow-forms"
  title="Editor"></iframe>
```

This example allows scripts and forms without granting top-level navigation or popup permissions. If the editor needs to open a sign-in page in a popup, evaluate `allow-popups` and whether the popup inherits the sandbox. Add `allow-popups-to-escape-sandbox` only if specifically needed and popup content has been assessed.

Do not add all tokens to make a widget work quickly. Enable permissions one by one, run tests, and document the reason and owner. For user-controlled frames, default to minimal privileges.

## 19. Origin separation for embedding untrusted content

If an application needs to render user-generated HTML, preview documents, or low-trust widgets, consider a separate host, such as `usercontent.example.net`, rather than sharing the main application's origin.

A separate origin lets SOP prevent scripts in that content from reading `app.example.com`'s DOM, provided:

- Cookies are not shared via `Domain=example.com` unnecessarily.
- Credentials with access to the main application are not used on the content origin.
- Broad CORS is not allowed to sensitive APIs.
- Backend APIs still enforce authentication and authorization independently.
- The content host has its own CSP, TLS, DNS, and deployment pipeline.
- The parent uses sandbox and explicit-schema `postMessage` when communication is needed.

A separate subdomain is not an absolute boundary if domain-wide cookies, CORS, postMessage, or APIs are configured too broadly. Origin isolation is an important layer that must go hand in hand with credential management and server-side permissions.

## 20. Browser process isolation is not equivalent to SOP

Modern browsers may run different sites in separate renderer processes as a mitigation if a process is compromised. This implementation mechanism is commonly called site isolation. However, web applications must rely on SOP, sandbox, CSP, and defined web standards, rather than assuming every iframe always runs in a separate process.

COOP and COEP can participate in establishing a cross-origin isolated environment for certain APIs and capabilities such as `SharedArrayBuffer` under appropriate conditions. They do not replace `sandbox`, `frame-ancestors`, or `postMessage` validation; nor do they automatically make an iframe a safe sandbox.

## 21. Iframe configuration patterns by trust level

| Content type | Starting configuration | Notes |
| --- | --- | --- |
| Untrusted HTML content | `sandbox` with no tokens; separate origin if possible | Do not grant scripts/forms/storage unless needed |
| Cross-origin widget needing scripts | `sandbox="allow-scripts"` | Opaque origin; design restricted messaging |
| Cross-origin widget needing scripts and its own origin | Consider `allow-scripts allow-same-origin` | SOP still prevents cross-origin parent access; audit widget APIs and cookies |
| Same-origin page needing to embed itself | Prefer no sandbox if unnecessary; if sandboxed, avoid the dangerous combination | Same-origin may have broad DOM access |
| Provider video or embedded content | Minimal sandbox/allow per requirements, CSP `frame-src` specific host | Check fullscreen, autoplay, and permissions |
| Payment/authentication page | Embed only when explicitly designed and supported by provider | Control framing, redirects, cookies, and transaction confirmation |

Starting example for an interactive cross-origin widget that does not need same-origin permissions with the parent:

```html
<iframe
  id="partner-widget"
  src="https://widget.example.net/embed"
  sandbox="allow-scripts"
  referrerpolicy="strict-origin-when-cross-origin"
  title="Partner widget"></iframe>
```

If an opaque sandbox origin prevents a widget from using a needed feature, evaluate whether the widget can run on a separate origin with `allow-same-origin`. Do not add permissions just to bypass errors without understanding the relaxed boundary.

## 22. Hands-on verification in a lab environment

Use only two local/test origins that you control, dummy data, and non-destructive actions. Do not embed real websites or send real tokens into iframes.

### Test A — SOP blocks cross-origin DOM access

Run parent on `http://localhost:5173` and child on `http://localhost:5174`. Parent embeds child:

```html
<iframe id="child" src="http://localhost:5174/child.html"></iframe>
```

Try reading:

```js
const frame = document.querySelector("#child");
console.log(frame.contentWindow.location.href);
console.log(frame.contentDocument.body.textContent);
```

**Expected:** The parent is not permitted to read SOP-protected cross-origin DOM properties. Then run both on the same origin in the lab to compare.

### Test B — Sandbox opaque origin

Add:

```html
<iframe id="child" src="http://localhost:5174/child.html" sandbox="allow-scripts"></iframe>
```

Have the child send a simple `{ type: "HELLO" }` message to the parent. Observe `event.origin`, `event.source`, and storage access inside the child.

**Expected:** Scripts can execute, yet the frame lacks `allow-same-origin` and thus has an opaque origin; the parent usually receives `event.origin` as `"null"`. Do not treat this string as an authenticated identity.

### Test C — Testing sandbox combinations

Try `sandbox`, `sandbox="allow-scripts"`, `sandbox="allow-same-origin"`, and `sandbox="allow-scripts allow-same-origin"` in turn on a same-origin child in the lab. Record script execution, storage, and ability to access the parent.

**Expected:** Different tokens relax different permissions. The `allow-scripts allow-same-origin` combination on a same-origin child must be avoided because the child can remove the sandbox via the parent DOM if same-origin conditions permit.

### Test D — Validating `postMessage`

Have cross-origin parent and child exchange messages with a defined `type` and fields. Try changing `targetOrigin`, sending from a third origin, altering `event.source`, and sending objects with invalid field types.

**Expected:** The receiver rejects mismatched origins/sources and malformed schemas. Never process a message merely because it arrived at the `message` listener.

### Test E — CSP framing and Permissions Policy

On the child, test response header `frame-ancestors 'none'`, then `'self'`. On the parent, restrict `frame-src` only to the lab child. Test `allow="camera 'none'; microphone 'none'"` or the corresponding Permissions Policy header if supported by the browser.

**Expected:** `frame-ancestors` determines who can embed the child; `frame-src` determines where the parent can load frames from; Permissions Policy restricts features inside the frame. Observe Console and response headers.

## 23. Common configuration mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking iframes are automatically sandboxed | Frames may have broad permissions depending on origin and attributes | Apply sandbox according to the threat model |
| Using `sandbox="allow-scripts allow-same-origin"` for same-origin content | Child may remove sandbox if it can access parent DOM | Separate origins or drop an unneeded token |
| Putting untrusted content in unsandboxed `srcdoc` | Content can execute with the parent's origin | Sandbox with opaque origin and serialize for the right context |
| Using `event.origin === "null"` to authenticate a frame | Multiple opaque origins can produce this value | Bind source, capabilities, and minimize data |
| Using `targetOrigin: "*"` for targets with a known origin | Can send messages to another document after navigation | Use exact target origin |
| Checking origin with `includes`/`endsWith` | Can accept spoofed domains | Compare exact origin tuple |
| Trusting all `event.data` | Source-valid messages can still contain bad data | Validate schema, enums, size, and permissions |
| Thinking `frame-src` stops others from embedding your page | Confuses control direction | Use `frame-ancestors` on the child |
| Thinking `allow` replaces sandbox | Permissions Policy only controls features | Combine sandbox, SOP, CSP, and allow as needed |
| Assuming a separate subdomain is automatically safe | Cookies/CORS/APIs can bridge two origins | Audit cookie scope, CORS, credentials, and backend authorization |
| Transferring secret tokens via postMessage | Tokens can leak to the child or wrong flow | Do not send credentials; use minimal, short-lived capabilities |

## 24. Iframe isolation review checklist

- [ ] Identified whether frame content is first-party, partner, or untrusted.
- [ ] Identified exact origins of parent and child (scheme, host, port).
- [ ] Used `sandbox` with a minimal set of tokens.
- [ ] Avoided `allow-scripts allow-same-origin` when child is same-origin with parent.
- [ ] Did not place untrusted HTML in `srcdoc` without sandboxing/context controls.
- [ ] Understood when child has an opaque origin and the impact on storage/messages.
- [ ] `postMessage` uses exact `targetOrigin` when possible.
- [ ] Receiver checks `event.origin`, `event.source`, and data schema.
- [ ] Did not treat `event.origin === "null"` as a trusted identity.
- [ ] Did not pass cookies/tokens/secrets via messages or URLs.
- [ ] Parent's `frame-src` restricts loaded frame sources.
- [ ] Child's `frame-ancestors` restricts where embedding is allowed.
- [ ] Permissions Policy and `allow` attribute delegate only required features.
- [ ] Cookies, storage, CORS, and API authorization evaluated independently.
- [ ] Tested navigation, popups, forms, downloads, and nested frames.
- [ ] Browser matrix and regression tests exist for integration flows.

## 25. Self-check questions

1. Which browsing context does an iframe create, and how is an origin determined?
2. What does SOP prevent a cross-origin parent from accessing, and what activities does it still allow?
3. What basic restrictions does a tokenless `sandbox` impose?
4. What is an opaque origin, and why can `event.origin` be `"null"`?
5. Why is the `allow-scripts allow-same-origin` combination dangerous for same-origin iframes?
6. Under what condition can `srcdoc` inherit the parent's origin?
7. How must a `postMessage` receiver check origin, source, and schema?
8. When is `MessageChannel` useful, and why does it not authenticate a peer on its own?
9. How does `frame-src` differ from `frame-ancestors`?
10. How does Permissions Policy `allow` differ from sandbox?
11. Why is browser process isolation not a boundary applications can simply assume?
12. Which conditions must be audited when embedding user content from a separate subdomain?

## 26. Key Takeaways

An iframe creates a separate browsing context, yet the level of isolation depends on origin, SOP, sandbox, and accompanying policies. SOP restricts cross-origin DOM access; `sandbox` relaxes permissions token by token and can force documents into an opaque origin. Specifically, avoid combining `allow-scripts` with `allow-same-origin` for same-origin content because the child can defeat sandbox protections.

When parent and child must communicate, use `postMessage` with an exact `targetOrigin`, verify `event.origin`, `event.source`, and schema; an opaque origin (`"null"`) is not an identity. Combine `frame-src`, `frame-ancestors`, Permissions Policy, cookie scope, and server-side authorization according to their roles. **Grant iframes only the permissions the feature needs, keep untrusted content on a separate origin, and treat every message from a frame as data requiring validation.**
