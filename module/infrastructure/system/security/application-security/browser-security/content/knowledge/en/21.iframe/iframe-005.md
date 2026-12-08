# Navigation in iframes: browsing contexts, sandbox, and security boundaries

## 1. What is navigation in an iframe?

An **iframe** creates a nested browsing context inside the current page. The browser loads a document into that context and can navigate that context to another document without replacing the parent page. This is a common way to embed videos, maps, payment pages, widgets, documents, or a sub-application.

Example:

~~~html
<iframe
  id="report-frame"
  src="https://reports.example.test/weekly"
  title="Weekly report"
></iframe>
~~~

When a user clicks a link inside the iframe, submits a form, or JavaScript changes the frame's location, the browser navigates the **iframe's browsing context**. Depending on the selected target, the action can stay inside the frame, navigate the parent frame, navigate the top-level tab, or open a new context.

Navigation in an iframe has security implications because an embedded document can attempt to:

- Navigate the iframe itself to another page.
- Navigate the parent page or top-level tab.
- Open a popup or new tab.
- Submit a form to a different destination.
- Create redirect flows that cause the user to confuse the parent page with the child page.
- Abuse window.opener to affect the page that opened it.

Key mechanisms include target browsing contexts, the Same-Origin Policy (SOP), the sandbox attribute, user activation, CSP, and inter-frame message validation. No single attribute solves all risks.

This lesson belongs to the **Iframe** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. It focuses on how browsers route navigation across browsing contexts, sandboxed iframe permissions, same-origin/cross-origin boundaries, and controls to restrict navigation in web applications.

### Learning Objectives

After this lesson, learners can:

1. Explain browsing contexts and how an iframe creates a child context.
2. Distinguish the targets _self, _parent, _top, _blank, and named contexts.
3. Explain that SOP restricts reading frame content without forbidding all navigation.
4. Understand sandbox and the tokens controlling top navigation, popups, forms, and scripts.
5. Distinguish allow-top-navigation from allow-top-navigation-by-user-activation.
6. Identify window.opener risks, reverse tabnabbing, and how to use noopener.
7. Use postMessage safely when two frames need to exchange data cross-origin.
8. Distinguish frame-src, frame-ancestors, and form-action in CSP.
9. Test navigation behavior using DevTools in a controlled environment.

## 2. Browsing contexts and the frame tree

Browsers organize open pages into **browsing contexts**. A tab is typically a top-level browsing context; each iframe creates a nested browsing context inside another context.

Example structure:

~~~text
Tab / top-level context: portal.example.test
  └── iframe: dashboard.example.test
        └── iframe: charts.example.test
~~~

Each context has its own document, URL, navigation history, and relationship to its parent context. Navigating an iframe normally replaces the document inside that frame without replacing the parent tab's document.

### 2.1. Related window objects

In a document running inside an iframe:

- `window` or `self` represents the current frame's own window.
- `parent` represents the window of the immediate parent context.
- `top` represents the top-level browsing context in the frame tree.
- `frames` provides access to child browsing contexts subject to browser security limits.

Example:

~~~js
console.log(window === self);  // true in the current window
console.log(window === parent); // true if the document is not inside an iframe
console.log(window === top);    // true if this is the top-level document
~~~

Window references can exist across different origins, but SOP restricts which properties and data can be read. Holding a reference to a window does not grant permission to read that window's DOM.

### 2.2. An iframe navigates independently of the parent page

When an iframe is navigated, the browser loads a new document into the child context. The parent page keeps its own document unless the operation targets _parent or _top.

Frame navigation can be initiated by:

- A link with a target specifying a browsing context.
- A form with a target.
- JavaScript assigning location on a context permitted to navigate.
- Browser UI or user interaction.
- Server redirects while loading a document.

Distinguish **who initiates navigation**, **which context is the target**, and **which sandbox/CSP policies apply**.

## 3. Target browsing contexts: _self, _parent, _top, _blank

HTML uses the `target` attribute on links and forms to choose the browsing context that receives the result.

| Target | Target context | Behavior |
| --- | --- | --- |
| `_self` | Current context | Navigates the frame or tab containing the element itself. |
| `_parent` | Immediate parent context | Navigates parent; if there is no separate parent, equivalent to _self. |
| `_top` | Top-level context | Navigates the topmost tab/window. |
| `_blank` | Auxiliary/new browsing context | Opens a new context, usually a new tab or window depending on the browser. |
| Specific name | Context with that matching name | Reuses a named context if the browser finds and allows it. |

Example:

~~~html
<a href="/details" target="_self">Open in this frame</a>
<a href="/portal-home" target="_parent">Open in parent</a>
<a href="/home" target="_top">Open in top tab</a>
<a href="https://docs.example.test" target="_blank" rel="noopener">
  Open document in new tab
</a>
~~~

Target determines the **navigation destination**; it does not prove the URL is trusted or that the user is authorized to access it.

### 3.1. _self: navigating the current frame

`_self` is the default choice if no other target is set. Links inside an iframe typically replace the iframe's content:

~~~html
<a href="/next-step">Continue</a>
~~~

If this link is inside an iframe, the new URL loads inside that iframe unless another target or mechanism specifies a different context.

### 3.2. _parent: navigating the parent context

`_parent` asks the browser to navigate the immediate parent. If iframes are nested multiple levels deep, parent may still be another iframe rather than the top-level tab.

Example:

~~~html
<a href="/summary" target="_parent">Open summary page in parent</a>
~~~

If parent is cross-origin, the child frame can still request that the browser navigate the context per allowed rules, even though it cannot read the parent's DOM. Sandbox can restrict this operation.

### 3.3. _top: navigating the top tab

`_top` targets the top-level browsing context:

~~~html
<a href="https://login.example.test" target="_top">Continue to sign in</a>
~~~

A frame can be restricted when attempting top-level navigation. With sandbox, browsers typically block top navigation unless the iframe is granted the appropriate token or has user activation per the granted token.

Do not grant broad top navigation permissions just because a link in a widget needs to open a new page. Use _blank or parent-controlled navigation by design.

### 3.4. _blank: opening a new context

`_blank` typically opens a new tab or window. Consider the opener relationship between the new context and the page that opened it.

~~~html
<a href="https://docs.example.test" target="_blank" rel="noopener">
  Documentation
</a>
~~~

`rel="noopener"` ensures the new context does not receive a window.opener reference to the opening page where applicable. Modern browsers typically default to noopener for target="_blank" links, yet declaring it explicitly makes intent clear and aids code reading/review.

`rel="noreferrer"` additionally requests not sending Referer where applicable and implies noopener behavior. Use it only when privacy/referrer policy requires it; losing Referer can affect analytics or integration flows.

### 3.5. Named browsing contexts

A custom target name can navigate an already-named context:

~~~html
<iframe name="help-panel" title="Help"></iframe>
<a href="/help/article" target="help-panel">Open help</a>
~~~

Named contexts can let multiple links share a single frame. However, avoid overly generic names or relying on names set by untrusted content without understanding browsing context selection rules. Names starting with an underscore have special meanings such as _self and _top.

## 4. Navigation via JavaScript

JavaScript can ask the browser to navigate the current context or another context the script is permitted to control.

Navigate the current frame:

~~~js
window.location.href = "/next";
~~~

Navigate the parent context:

~~~js
window.parent.location.href = "/portal";
~~~

Navigate top-level:

~~~js
window.top.location.href = "https://login.example.test";
~~~

These assignments are navigation requests. The browser still applies sandbox, user activation, popup policy, SOP, and other rules.

### 4.1. Cross-origin navigation can work without free read access

SOP generally prevents scripts from a child origin from reading the DOM or sensitive properties of a cross-origin parent. However, certain navigation operations via Location are allowed under the browser model.

For example, a child may request parent navigation under certain conditions, yet cannot arbitrarily read parent page contents or inspect the parent's full location. Do not equate "reading is blocked" with "navigation is blocked."

### 4.2. Validate URLs before navigating

Do not use untrusted URL data as a navigation destination without parsing and validating it. Safer example for internal redirects:

~~~js
function getInternalDestination(value) {
  const url = new URL(value, window.location.origin);

  if (url.origin !== window.location.origin) {
    throw new TypeError("Only same-origin destinations are allowed");
  }

  if (url.protocol !== "https:" && url.protocol !== "http:") {
    throw new TypeError("Disallowed scheme");
  }

  return url.pathname + url.search + url.hash;
}

const destination = getInternalDestination(
  new URLSearchParams(location.search).get("next") || "/"
);

window.location.assign(destination);
~~~

This example illustrates a same-origin allowlist. Real systems must handle path normalization, redirect chains, HTTPS environments, and specific route rules. If you only need to navigate among business choices, it is better to use an allowlisted ID/enum mapped to fixed URLs.

## 5. Same-Origin Policy and cross-origin navigation

An origin consists of scheme, host, and port. Two same-origin documents may access each other's DOM under SOP, subject to other conditions. Cross-origin documents are restricted from reading each other's data.

For iframes:

- The parent can access certain attributes on the iframe element in the parent's own DOM, such as changing src.
- The parent cannot freely read the document inside a cross-origin frame.
- A cross-origin child cannot freely read the parent's DOM or state.
- Certain navigation operations remain allowed by the browser and may be restricted by sandbox.
- Intentional data communication should use postMessage with origin/source checks.

Example of the parent changing the iframe URL:

~~~js
const frame = document.querySelector("#report-frame");
frame.src = "https://reports.example.test/monthly";
~~~

The parent can modify the src attribute on its own iframe element. This tells the browser to navigate the child context, without granting the parent permission to read the new cross-origin content.

### 5.1. Do not use document.domain to "open" permissions across subdomains

The legacy document.domain mechanism was previously used to relax boundaries between certain subdomains. It has many limitations, weakens the origin model, and is deprecated in modern browsers. New designs should use postMessage with source validation and structured APIs instead of trying to share DOM across subdomains.

### 5.2. Cross-origin navigation is not cross-origin DOM access

Separate three capabilities:

1. **Load:** can the browser load the URL into the frame?
2. **Navigate:** can scripts/users navigate the browsing context?
3. **Read:** can scripts read the document/response of the other context?

CSP frame-src, sandbox, SOP, and frame-ancestors act at different points. Do not lump them together under a single notion of "cross-origin is blocked."

## 6. Iframe sandboxing

The `sandbox` attribute enables a set of restrictions on the embedded document:

~~~html
<iframe
  src="https://widgets.example.test/view"
  title="Widget"
  sandbox
></iframe>
~~~

When sandbox has no permission-granting tokens, the browser applies restrictions such as:

- Blocking scripts in the frame.
- Placing the document into an opaque origin under sandbox conditions.
- Blocking form submission.
- Restricting popups and top-level navigation.
- Restricting certain plugins, downloads, and other capabilities under the HTML sandbox model.

Sandbox is designed around **restrict by default, open permissions individually when needed**.

### 6.1. Selectively enabling scripts

If a widget needs JavaScript:

~~~html
<iframe
  src="https://widgets.example.test/view"
  title="Widget"
  sandbox="allow-scripts"
></iframe>
~~~

allow-scripts allows scripts to run in the frame. It does not by itself allow the frame to read a cross-origin parent's DOM or remove other sandbox restrictions.

Add only needed tokens after understanding which permissions the widget requires. A page with scripts can still navigate the frame itself, process data, and send requests per other browser-permitted rules; sandbox is not a network firewall.

### 6.2. allow-same-origin

allow-same-origin preserves the document's real origin instead of giving it an opaque origin under sandbox. This may be required for cookies/storage or same-origin interactions in certain apps, yet it significantly alters the security boundary.

In particular, for a same-origin iframe controlled by the same application, combining:

~~~html
<iframe sandbox="allow-scripts allow-same-origin" src="/untrusted-widget"></iframe>
~~~

can defeat most of the purpose of sandbox. Scripts in a same-origin child can access the parent DOM and in certain designs remove the sandbox attribute on the iframe element and navigate/reload to escape restrictions.

Do not use this combination for untrusted same-origin content. If untrusted scripts must run, consider serving the content from a separate origin and granting only minimal tokens.

### 6.3. Top navigation in sandbox

By default, sandbox restricts the child document from navigating the top-level context. Related tokens:

| Token | Meaning |
| --- | --- |
| allow-top-navigation | Allows the frame to navigate the top-level context without requiring user activation; broad permission. |
| allow-top-navigation-by-user-activation | Allows top navigation only when the operation is triggered by user activation per browser rules. |
| allow-top-navigation-to-custom-protocols | Allows certain navigations to custom protocols per HTML rules; requires separate evaluation. |

Example granting permission upon user interaction:

~~~html
<iframe
  src="https://checkout.example.test"
  title="Checkout"
  sandbox="allow-scripts allow-forms allow-top-navigation-by-user-activation"
></iframe>
~~~

The allow-top-navigation-by-user-activation token reduces the ability of a frame to arbitrarily replace the parent page without appropriate user interaction. Still, it does not verify that the user understands the destination content or that the action is legitimate; UI and business logic still need confirmation.

Do not grant allow-top-navigation unless explicitly required and impact-assessed.

### 6.4. Popups from sandboxed iframes

A sandboxed iframe can be blocked from opening popups. The allow-popups token permits creating an auxiliary browsing context:

~~~html
<iframe
  src="https://widgets.example.test"
  title="Widget"
  sandbox="allow-scripts allow-popups"
></iframe>
~~~

Popups normally inherit the sandbox restrictions of the opening frame. The allow-popups-to-escape-sandbox token allows the created popup not to inherit sandbox flags in defined cases:

~~~html
<iframe
  src="https://checkout.example.test"
  title="Checkout"
  sandbox="allow-scripts allow-popups allow-popups-to-escape-sandbox"
></iframe>
~~~

This is a significant permission: the popup can run with fewer restrictions. Use it only when the popup must run as an independent page and the destination opened is trusted.

### 6.5. Form submission

Default sandbox can block form submission from the child document. The token:

~~~html
<iframe sandbox="allow-forms" src="https://forms.example.test"></iframe>
~~~

allows submitting forms from the frame. It does not replace CSRF protection, server-side validation, or authorization. If a form performs state changes using session cookies, the backend still needs CSRF checks per the threat model.

## 7. User activation and top-level navigation

Browsers distinguish actions directly initiated by a user from automatic actions triggered by scripts. User activation is a temporary state created by actions such as a click, tap, or key interaction recognized by the browser.

Even when an iframe is not sandboxed, some browsers restrict automatic top-level navigation initiated by a cross-origin subframe without user activation. Details vary by browser and version; treat this as an additional browser control layer, not a security contract replacing sandbox or application policy.

This matters for:

- Popups / window.open.
- Top-level navigation from sandboxed frames.
- Clipboard, fullscreen, and certain other sensitive APIs.
- Operations that could disrupt or hijack page control.

### 7.1. User activation is not a permanent permission

A click can grant transient user activation for a limited duration. Some APIs consume activation; async tasks or long callback chains can lose the required condition.

Do not assume a single user click permits all subsequent popup openings or top navigations. Test on target browsers and design explicit interaction flows.

### 7.2. Script-initiated navigation requests

A frame may call:

~~~js
window.top.location.assign("https://destination.example.test");
~~~

However, if sandbox does not grant a token permitting top navigation, the browser may reject it and log a Console message. If the token requires user activation, the operation must happen within a valid activation context.

Do not use fake buttons or misleading UI to exploit user activation. Clickjacking can cause user activation to occur on UI the user does not understand; combine frame-ancestors, action confirmations, and clear UI.

## 8. Popups, opener, and reverse tabnabbing

When a page opens a new context, the new context may obtain a `window.opener` reference back to the opening page, depending on target and policy. If the new page is untrusted, it could attempt to navigate the opener page to a spoofed URL.

Example opening a tab:

~~~html
<a href="https://external.example.test" target="_blank">
  Open external page
</a>
~~~

Clear defense:

~~~html
<a
  href="https://external.example.test"
  target="_blank"
  rel="noopener noreferrer"
>
  Open external page
</a>
~~~

noopener removes the opener relationship; noreferrer simultaneously restricts Referer. Modern browsers normally apply noopener by default for target="_blank" on anchor/area elements, yet it should still be understood and declared explicitly for compatibility or review clarity.

If you need to communicate with an app-owned popup, use postMessage with an exact targetOrigin and check event.origin/event.source on the receiving side. Do not omit noopener merely for communication convenience if a safer channel can be designed.

### 8.1. window.open and the noopener feature

You can use:

~~~js
window.open(
  "https://docs.example.test",
  "_blank",
  "noopener,noreferrer"
);
~~~

Check return value behavior and browser support according to application requirements. When results are needed from a new window, consider postMessage or a verified callback flow rather than letting an external page control the opener.

## 9. postMessage: cross-origin frame communication

When parent and child are cross-origin, SOP prevents direct DOM access. The `postMessage` API enables structured message exchange across origin boundaries.

Parent sends:

~~~js
const frame = document.querySelector("#payment-frame");

frame.contentWindow.postMessage(
  { type: "init", locale: "vi" },
  "https://checkout.example.test"
);
~~~

Child receives:

~~~js
window.addEventListener("message", (event) => {
  if (event.origin !== "https://portal.example.test") return;
  if (event.source !== window.parent) return;

  if (event.data?.type === "init") {
    initializeCheckout(event.data.locale);
  }
});
~~~

### 9.1. Always verify origin and source

The receiver should:

- Compare event.origin with the exact configured origin.
- Check event.source if accepting only the parent or a specific frame.
- Validate the schema, data types, length, and values of event.data.
- Perform only allowlisted actions.
- Never use a wildcard targetOrigin when the destination origin is known.

Do not validate origins with includes or string suffixes. Values like portal.example.test.attacker.test must not be accepted as portal.example.test.

### 9.2. Avoid sending unnecessary sensitive data

postMessage is a communication channel; it does not automatically encrypt or authorize business data. Send only data the receiver is permitted to know. Do not send session IDs, access tokens, or secrets just to synchronize UI.

If the child navigates to another origin, the message listener could receive messages from the current context along the browsing context lifecycle. Verify origin/source and session state before processing sensitive messages.

## 10. CSP related to navigation and iframes

CSP has several closely related directives that control different directions:

| Directive | Role |
| --- | --- |
| frame-src | Parent controls which URLs can be loaded into frames. |
| frame-ancestors | Child controls which ancestors are allowed to embed the child. |
| form-action | Controls where a document's forms may be submitted. |
| default-src | Fallback for some fetch directives; does not replace frame-ancestors. |
| navigate-to | Previously described in CSP but lacks sufficiently broad browser support to rely on in production. |

Example parent allowing frame loads only from checkout:

~~~http
Content-Security-Policy: default-src 'self'; frame-src https://checkout.example.test; object-src 'none'; base-uri 'none'
~~~

Child allowing only portal to embed it:

~~~http
Content-Security-Policy: frame-ancestors https://portal.example.test
~~~

If forms in the document may only submit to the same origin or a payment endpoint:

~~~http
Content-Security-Policy: form-action 'self' https://checkout.example.test
~~~

### 10.1. frame-src does not restrict every context navigation

frame-src controls the URLs used to load nested browsing contexts of the current document. It is not a general allowlist for all tab, link, or popup navigations.

For example, a link:

~~~html
<a href="https://news.example.test" target="_top">News</a>
~~~

is not controlled simply by adding news.example.test to frame-src. For top-level navigation, design application-level URL allowlists, sandbox/user activation for sandboxed frames, and other appropriate controls.

### 10.2. form-action does not replace CSRF protection

form-action restricts where forms from a document may submit. It does not prove user intent, verify business permissions, or replace CSRF tokens. The server must still authenticate requests and validate data.

## 11. Referrer policy when an iframe navigates

When a frame loads a URL, the browser may send Referer according to the active Referrer-Policy of the initiating document or the relevant referrerpolicy attribute. This affects what source URL data is sent to the destination.

Example:

~~~html
<iframe
  src="https://reports.example.test"
  title="Report"
  referrerpolicy="strict-origin"
></iframe>
~~~

strict-origin sends only the origin under policy-permitted conditions, rather than the full path/query. Another policy like no-referrer can omit Referer altogether.

Referer can contain sensitive paths or query parameters if the application designs URLs carelessly. Avoid putting secret tokens in URLs; use Referrer-Policy as a metadata leak-reduction layer.

Referrer-Policy does not decide which URLs are allowed to load and does not replace SOP, CSP, or sandbox.

## 12. Navigation, cookies, and sessions in iframes

Navigating an iframe to another origin can change the site context, cookies sent, and how the browser handles storage. Modern cookie policies, especially SameSite and third-party cookie restrictions, can affect embedded integrations.

Key points to remember:

- SameSite=Strict cookies are generally not sent in cross-site contexts.
- SameSite=Lax generally does not send cookies in cross-site iframes; top-level navigation rules differ from nested frames.
- SameSite=None requires Secure in modern browsers and remains subject to third-party cookie blocking policies.
- Cookie partitioning/storage access policies can make iframe integrations behave differently across browsers.
- Navigating a frame to a new origin can generate requests with a different cookie and storage context.

Do not assume an iframe always shares the same session as a top-level tab. For payments/SSO/widgets, design authentication flows according to browser support and current cookie policies; do not use redirects or navigation to try to work around third-party cookie protections.

## 13. Navigation and clickjacking

A malicious frame can try to navigate the parent or open another page to cause confusion. Conversely, a parent can embed a sensitive page and overlay fake UI on top of it.

Relevant layers:

- frame-ancestors or X-Frame-Options on the page to protect, controlling who can embed it.
- sandbox on the iframe to restrict child permissions.
- allow-top-navigation-by-user-activation when top navigation with user activation is genuinely needed.
- noopener to prevent a new context from controlling its opener.
- Transaction confirmation, re-authentication, and CSRF defenses for sensitive actions.
- UI indicating to users which application they are in and where navigation leads.

Do not treat the browser's user activation requirement as sufficient to defeat clickjacking. Users can be tricked into clicking a covered frame; framing policies and business confirmations remain necessary.

## 14. Navigating to user-controlled URLs

Some applications accept query parameters like `next`, `returnUrl`, or `continue` to decide the post-login destination. Passing this value into iframe navigation or top navigation without validation can create an open redirect or send users to a phishing page.

### 14.1. Use route keys instead of free-form URLs

Prefer:

~~~js
const destinations = {
  dashboard: "/dashboard",
  settings: "/settings",
  help: "/help"
};

const key = new URLSearchParams(location.search).get("next");
const destination = destinations[key] ?? "/dashboard";

window.location.assign(destination);
~~~

This is a business-key allowlist. Users can only choose a destination predefined by the application.

### 14.2. If a URL is needed, parse then allowlist

~~~js
function validateReturnUrl(value) {
  const url = new URL(value, location.origin);
  const allowedOrigins = new Set([
    location.origin,
    "https://portal.example.test"
  ]);

  if (!allowedOrigins.has(url.origin)) {
    throw new TypeError("Return URL not allowed");
  }

  if (url.username || url.password) {
    throw new TypeError("Userinfo is not allowed in URL");
  }

  return url.href;
}
~~~

Compare the exact origin rather than matching prefixes. If redirecting through another internal endpoint, that endpoint must also validate the redirect chain and never reflect arbitrary URLs.

### 14.3. A valid URL can still be a spoofed or unsafe page

An allowlist only verifies the destination belongs to a permitted origin. It does not prove the content on that origin is safe or that the user understands the action. Identify the owner of each origin, protect subdomains, and avoid allowlisting tenant hosts that do not share the same trust level.

## 15. Common implementation mistakes

1. **Using target=_top without evaluating sandbox:** the browser may block the operation, or overly broad top navigation permission might be granted.
2. **Granting allow-top-navigation to every iframe:** the child can navigate the parent tab without user activation.
3. **Confusing parent with top:** in nested frames, _parent is only the immediate parent context; _top is the topmost context.
4. **Assuming SOP blocks all cross-origin navigation:** SOP mainly restricts reading; certain navigation operations are still allowed.
5. **Assuming frame-src controls links/popups:** this directive controls nested frame fetches, not all navigations.
6. **Using target=_blank without understanding opener:** the new context may affect opener if that relationship exists.
7. **Using sandbox="allow-scripts allow-same-origin" for untrusted same-origin content:** can negate the benefits of sandbox.
8. **Enabling allow-popups-to-escape-sandbox carelessly:** popups may not inherit the frame's restrictions.
9. **Using postMessage with targetOrigin="*" when destination origin is known:** messages can reach an unintended context after navigation.
10. **Failing to check event.origin/event.source:** forged messages can trigger actions.
11. **Using URL query parameters directly as returnUrl:** can create open redirects or deceptive navigation.
12. **Relying on user activation to confirm intent:** clickjacking can spoof user actions.
13. **Believing iframes always have cookies/sessions like top-level tabs:** SameSite and third-party cookie policies can alter behavior.
14. **Using form-action instead of CSRF tokens:** CSP does not verify intent or business authorization.
15. **Ignoring referrer leaks:** URLs with tokens or sensitive data may be sent in Referer.

## 16. Hands-on A — Observing targets in an iframe

Create a parent page and a local iframe:

~~~html
<iframe
  src="/frame-child.html"
  name="demo-frame"
  title="Test frame"
></iframe>

<a href="/inside.html" target="demo-frame">Navigate frame</a>
<a href="/parent.html" target="_parent">Navigate parent</a>
<a href="/top.html" target="_top">Navigate top</a>
<a href="/new.html" target="_blank" rel="noopener">Open new tab</a>
~~~

Open DevTools → Network and observe which context loads the new document. Test each target on a demo page you control.

**Objective:** determine navigation destination by browsing context rather than guessing from URLs.

## 17. Hands-on B — Comparing sandbox top navigation

On the child page, create a button:

~~~html
<button id="go-top">Open top-level page</button>
<script>
  document.querySelector("#go-top").addEventListener("click", () => {
    window.top.location.assign("/top-demo.html");
  });
</script>
~~~

Embed the child with sandbox lacking top navigation tokens:

~~~html
<iframe src="/child.html" sandbox="allow-scripts"></iframe>
~~~

Watch the Console when clicking the button. Then try:

~~~html
<iframe
  src="/child.html"
  sandbox="allow-scripts allow-top-navigation-by-user-activation"
></iframe>
~~~

Compare the click interaction with automatic navigation on page load. Do not add allow-top-navigation unless an evaluated requirement calls for it.

## 18. Hands-on C — Testing opener and noopener

Create a target="_blank" link to a test page you control:

~~~html
<a href="/popup-test.html" target="_blank">Open test window</a>
~~~

Inside the popup, check:

~~~js
console.log(window.opener);
~~~

Then add rel="noopener" to the link and test again on target browsers. Observe that opener is no longer provided per noopener behavior.

Only run this with local/test pages; do not use external sites to test opener navigation.

## 19. Hands-on D — postMessage with an origin allowlist

Create parent at portal.example.test and child at checkout.example.test. Parent sends a message:

~~~js
frame.contentWindow.postMessage(
  { type: "ping", requestId: "demo-1" },
  "https://checkout.example.test"
);
~~~

Child checks:

~~~js
window.addEventListener("message", (event) => {
  if (event.origin !== "https://portal.example.test") return;
  if (event.source !== window.parent) return;
  if (event.data?.type !== "ping") return;

  event.source.postMessage(
    { type: "pong", requestId: event.data.requestId },
    event.origin
  );
});
~~~

Try sending a message from a different origin and verify the child ignores it. Inspect Network/Console and do not send secrets in messages.

## 20. Checklist for reviewing iframe navigation

- [ ] Identified current browsing context, immediate parent, and top-level context.
- [ ] Reviewed all targets: _self, _parent, _top, _blank, and custom names.
- [ ] Did not grant broad top navigation if only frame or popup link opening is needed.
- [ ] Used restrictive default sandbox and added only required tokens.
- [ ] Distinguished allow-top-navigation from allow-top-navigation-by-user-activation.
- [ ] Evaluated allow-popups and allow-popups-to-escape-sandbox.
- [ ] Avoided allow-scripts + allow-same-origin for untrusted same-origin content.
- [ ] Controlled redirect/returnUrl URLs via route keys or URL parser plus origin allowlist.
- [ ] Used rel=noopener for links opening new contexts when opener is not needed.
- [ ] Used noreferrer only when needed to reduce Referer leakage and understood its impact.
- [ ] Checked SOP: distinguished load, navigate, and read.
- [ ] Used postMessage with exact targetOrigin.
- [ ] Validated event.origin, event.source, and event.data schema.
- [ ] Used frame-src to restrict children loaded by the parent.
- [ ] Used frame-ancestors to restrict parents allowed to embed the child.
- [ ] Used form-action for form targets; still enforced CSRF checks on the server.
- [ ] Did not rely on navigate-to as a broadly compatible control layer.
- [ ] Configured Referrer-Policy and avoided secrets in URLs.
- [ ] Evaluated SameSite, third-party cookies, and storage behavior in iframes.
- [ ] Tested top navigation, popups, forms, redirects, and nested frames on target browsers.
- [ ] Monitored Console, Network, and response headers in DevTools.

## 21. Common misconceptions

| Claim | Assessment | Explanation |
| --- | --- | --- |
| “SOP prevents all cross-origin navigation.” | **False** | SOP restricts reading; browsers still allow certain navigations. |
| “_parent is always the top tab.” | **False** | _parent is the immediate parent context; _top is top-level. |
| “_blank is always safe regarding opener.” | **Insufficient** | Modern browsers usually default to noopener for target=_blank anchors; declare explicitly and verify popup flows. |
| “frame-src controls every link leaving the iframe.” | **False** | frame-src controls nested frame sources, not every top-level navigation. |
| “frame-ancestors limits which frames the current page loads.” | **False** | It limits which ancestors are permitted to embed the current page. |
| “allow-scripts is always safe if the child is on another origin.” | **False** | Scripts can still use granted permissions, send requests, and interact within remaining sandbox rules. |
| “allow-same-origin is just another name for SOP.” | **False** | This token affects the child's sandbox origin and can drastically alter the boundary. |
| “allow-top-navigation-by-user-activation confirms the user understands the destination.” | **False** | It only checks browser user activation, not intent. |
| “Sandbox replaces CSP and CSRF.” | **False** | These mechanisms protect different layers. |
| “postMessage authenticates the sender automatically.” | **False** | The receiver must verify origin, source, and data. |
| “CORS is required just to display images/frames.” | **False** | CORS mainly controls reading responses; embedding also depends on CSP and dedicated policies. |
| “form-action prevents CSRF.” | **False** | It restricts form targets, not request authenticity or business permissions. |
| “An iframe always has cookies like a top-level tab.” | **False** | SameSite and third-party cookie policies can change cookie transmission. |

## 22. Summary

Navigation in an iframe is the browser transitioning a nested browsing context's document to a destination URL or context. target selects the current frame, parent, top-level, or new context; sandbox can restrict top navigation, popups, and forms; SOP limits reading cross-origin data without banning all navigation.

Three principles to remember:

1. **Choose the right context and restrict permissions:** understand _self, _parent, _top, _blank; use sandbox and grant top navigation/popups only when genuinely needed.
2. **Maintain origin boundaries:** do not confuse navigation with DOM access; use postMessage with targetOrigin, origin, and source validation.
3. **Combine policies by role:** frame-src restricts frames loaded by the parent, frame-ancestors restricts who may embed the child, form-action restricts form targets; the server still needs CSRF, authentication, and authorization.

When reviewing an iframe, ask: **where is navigation initiated, which context is the target, which tokens does sandbox grant, are URLs allowlisted, does the new context have an opener, and do parent/child exchange messages with origin/source validation?** Answering these questions clearly keeps iframe navigation within the functional scope the application actually needs.
