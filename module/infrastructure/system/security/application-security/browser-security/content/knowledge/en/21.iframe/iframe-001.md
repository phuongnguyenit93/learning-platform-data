# Iframe security: protecting the boundary between the parent page and embedded documents

An iframe allows a page to display another HTML document inside its content area. This mechanism is useful for document viewers, maps, payments, videos, and integrated applications. However, each iframe creates an additional document with its own lifecycle, origin, permissions, and security policy. If configured loosely, embedded content can navigate the parent page, open new windows, send unintended messages, or leak data.

Protecting iframes requires multiple coordinated layers: the Same-Origin Policy (SOP), the `sandbox` attribute, Permissions Policy via the `allow` attribute, CSP `frame-src` and `frame-ancestors`, `postMessage` controls, along with cookie and storage policies. No single attribute can replace all of these layers.

## Learning Objectives

After this lesson, you can:

- Explain how an iframe creates a separate document and origin boundary.
- Distinguish the permissions of the parent page from the permissions of the child document.
- Select minimal `sandbox` tokens for each use case.
- Use Permissions Policy to restrict camera, microphone, geolocation, and other features.
- Distinguish CSP `frame-src` from `frame-ancestors` and X-Frame-Options.
- Exchange data via `postMessage` with origin, source, and message structure validation.
- Assess the impact of cookies, storage, referrer, and clickjacking.
- Test iframe configurations in DevTools and build a review checklist.

## 1. An iframe creates a nested document inside

An iframe is an element that embeds a browsing context with its own document. For example:

~~~html
<iframe
  src="https://docs.example.test/viewer"
  title="Document viewer">
</iframe>
~~~

The page containing the iframe is called the parent page (parent or embedding document). The document loaded inside the iframe is the child document (child or embedded document).

The two documents can be:

- Same-origin, for example sharing the same scheme, hostname, and port.
- Cross-origin, for example one document from `app.example.test` and another document from `docs.example.test`.
- From a special source such as `srcdoc`, `data:`, or a sandboxed document forming an opaque origin.

An iframe is not simply an HTML region sitting inside the parent page's DOM. It has its own document, window, JavaScript context, and navigation lifecycle. The parent page can hold a reference to the iframe element and `contentWindow`, but permission to read or modify the child document still depends on the same-origin policy and sandbox.

### 1.1 What is an origin?

An origin is defined by the tuple:

~~~text
scheme + hostname + port
~~~

For example:

| URL | Comparison with `https://app.example.test` |
|---|---|
| `https://app.example.test/home` | Same origin |
| `https://app.example.test:443/profile` | Same origin because 443 is the default port for HTTPS |
| `http://app.example.test` | Cross-origin because the scheme differs |
| `https://docs.example.test` | Cross-origin because the hostname differs |
| `https://app.example.test:8443` | Cross-origin because the port differs |

SOP restricts how a document can read or manipulate data of a document at another origin. For example, a cross-origin parent page normally cannot read `iframe.contentDocument` or access DOM elements inside. The browser still allows certain explicitly designed operations such as navigating the iframe, embedding documents, and sending messages via `postMessage`.

SOP does not mean two cross-origin documents cannot communicate at all. It restricts direct access; purpose-built communication APIs can still operate.

### 1.2 Parent pages and child documents have different permissions

| Action | Same-origin, no sandbox | Cross-origin, no sandbox |
|---|---|---|
| Parent reads child DOM | Usually allowed | Blocked by SOP |
| Parent holds `contentWindow` | Allowed | Allowed |
| Parent navigates iframe | Allowed per navigation rules | Allowed per navigation rules |
| Child document sends `postMessage` | Allowed | Allowed |
| Child document reads parent DOM | Allowed per same-origin permissions | Blocked by SOP |

Sandbox can restrict permissions even further, even when both documents are same-origin. Therefore, when reviewing an iframe, identify both the origin and the enabled sandbox tokens.

## 2. Security boundaries and threat model

An iframe can come from the organization's own server, an external vendor, or user-uploaded content. Each source has a different trust level.

Common threats include:

- Child content executes unexpected JavaScript and attempts to access the parent page.
- The iframe navigates the top-level page to a phishing or spoofed page.
- Child content opens popups or submits forms without the user's awareness.
- The iframe is granted overly broad camera, microphone, geolocation, or fullscreen permissions.
- Forged `postMessage` messages cause the parent page to perform sensitive actions.
- A sensitive page is embedded on another website to perform clickjacking.
- Login data or user state is affected by browser cookie and storage policies.
- The iframe URL is taken from untrusted data, allowing unapproved content to be loaded.

Two control directions must be distinguished:

1. The parent page decides which documents are allowed to be embedded in it and what permissions are granted to the iframe.
2. The child document decides which parent pages are allowed to embed it.

The parent page's CSP `frame-src` and the child document's CSP `frame-ancestors` answer two different questions.

## 3. Using sandbox to restrict iframe behavior

The `sandbox` attribute applies a set of restrictions to the embedded document. When `sandbox` is present without allowing tokens, the browser applies restrictions such as:

- Preventing scripts inside the document from running.
- Placing the document into an opaque origin, unless the `allow-same-origin` token is present.
- Blocking form submissions.
- Restricting popups and top-level navigation.
- Restricting certain other APIs, interactions, and features.

Locked-down example:

~~~html
<iframe
  src="https://untrusted.example.test/widget"
  title="External widget"
  sandbox>
</iframe>
~~~

This configuration is suitable when the document only needs to display static content. If a widget needs scripts or forms, grant only the required tokens after understanding their impact.

### 3.1 Common sandbox tokens

Sandbox starts in a restricted state. Each token in the attribute is an exception for a specific behavior.

| Token | Relaxed permission | Security considerations |
|---|---|---|
| `allow-scripts` | Allows scripts in the child document to run | Scripts can manipulate the document's own content and send messages |
| `allow-same-origin` | Preserves the document's real origin instead of an opaque origin | May allow access to cookies/storage per browser policy and same-origin permissions |
| `allow-forms` | Allows form submission | Check the submission target and actions the form can perform |
| `allow-popups` | Allows opening popups or new tabs | Popups may be used to deceive users |
| `allow-popups-to-escape-sandbox` | New popups do not inherit the iframe's sandbox | Enable only when popups must run independently and the destination is controlled |
| `allow-top-navigation` | Allows navigating the top-level page | Can replace the entire parent page |
| `allow-top-navigation-by-user-activation` | Allows top-level navigation after user activation | More restrictive than the general navigation token |
| `allow-downloads` | Allows downloads | Evaluate the content and file download behavior |
| `allow-modals` | Allows modal dialogs such as alert/confirm/prompt | Can disrupt or deceive users |
| `allow-pointer-lock` | Allows pointer lock | Grant only to applications that genuinely need pointer control |
| `allow-presentation` | Allows using the Presentation API | Grant based on presentation needs |
| `allow-orientation-lock` | Allows locking screen orientation | Mainly relevant to fullscreen apps on applicable devices |
| `allow-storage-access-by-user-activation` | Allows requesting the Storage Access API after user activation | Does not automatically bypass all third-party cookie policies |

Tokens and support levels may vary by browser version. Check the documentation for the platforms your product supports, especially for less common tokens.

### 3.2 Selecting minimal tokens

Suppose a widget needs JavaScript to render and needs to submit a form, but does not need popups or parent page navigation:

~~~html
<iframe
  src="https://widget.example.test/embed"
  title="Widget"
  sandbox="allow-scripts allow-forms">
</iframe>
~~~

Only add a token when there is a specific product requirement. If the widget does not need forms, omit `allow-forms`. If it does not need scripts, omit `allow-scripts`.

Do not use a broad list of tokens just to avoid integration errors. When adding a permission, document which feature needs it and test the related behavior.

### 3.3 Be careful with allow-scripts combined with allow-same-origin

A particularly dangerous configuration is using both simultaneously:

~~~html
<iframe
  src="/same-origin-widget"
  sandbox="allow-scripts allow-same-origin">
</iframe>
~~~

If the child document is same-origin with the parent page, `allow-scripts` lets child code execute and `allow-same-origin` preserves its real origin. In this case, scripts inside can access the parent DOM under SOP, locate the containing iframe element, remove the sandbox attribute, and navigate or reload to escape sandbox restrictions.

Therefore, do not use this combination for same-origin content that is not fully trusted. If you need to run untrusted content, host it on a separate origin and design communication over `postMessage`. If the content truly belongs to the application and is trusted, evaluate whether a sandboxed iframe is needed at all.

For cross-origin documents, the `allow-same-origin` token does not make it same-origin with the parent page; it only preserves the child document's own origin instead of turning its origin into an opaque one. However, granting this token can still allow the document to use its own origin's cookies or storage according to browser policies.

### 3.4 Sandbox does not replace URL validation

Sandbox restricts a document's behavior after it is embedded. It is not a URL allowlist and does not replace CSP `frame-src`. If the iframe URL can be controlled by users, the application still needs to verify the allowed scheme, origin, and path before assigning it to `src`.

## 4. Permissions Policy via the allow attribute

The iframe `allow` attribute applies a Permissions Policy to the child document. It can restrict the use of features such as camera, microphone, geolocation, fullscreen, autoplay, and several other APIs.

For example:

~~~html
<iframe
  src="https://meeting.example.test/room"
  title="Meeting room"
  allow="camera 'self'; microphone 'self'; geolocation 'none'; fullscreen 'self'">
</iframe>
~~~

In this example:

- Camera and microphone are granted only to the origin specified by the policy.
- Geolocation is disabled inside the iframe.
- Fullscreen is permitted according to the declared allowlist.

The `allow` attribute must be coordinated with the parent page's `Permissions-Policy` header. The header can set an upper bound; the iframe attribute cannot expand permissions beyond the policy allowed by the parent document.

Example header restricting camera and microphone:

~~~http
Permissions-Policy: camera=(self), microphone=(self), geolocation=()
~~~

The iframe can then be granted more specific permissions within those bounds. Syntax and feature names depend on the specification version and browser; check the feature list your product actually uses.

### 4.1 Sandbox and Permissions Policy differ

| Mechanism | Primary control |
|---|---|
| `sandbox` | Ability to run scripts, submit forms, open popups, navigate, and other sandbox restrictions |
| `allow` | Permission to use browser features governed by Permissions Policy |
| CSP `frame-src` | Document sources the parent page is allowed to load into a frame |
| CSP `frame-ancestors` | Which ancestors are allowed to embed the current document |

An iframe can be allowed to load while still being restricted from using the camera. Conversely, granting camera access does not mean the iframe source is permitted to load. Review each layer separately.

## 5. CSP frame-src: where can the parent page load iframes from?

`frame-src` is a CSP fetch directive on the parent page. It restricts the document sources loaded into frame elements such as `<iframe>` and `<frame>`.

Example allowing only same-origin iframes and one specific provider:

~~~http
Content-Security-Policy: default-src 'self'; frame-src 'self' https://video.example.test
~~~

The page can load iframes from the same origin or `video.example.test`. Other sources are blocked according to the policy.

HTML example:

~~~html
<iframe
  src="https://video.example.test/embed/lesson-42"
  title="Lesson video"
  loading="lazy">
</iframe>
~~~

If `frame-src` is not declared, CSP may fall back to `child-src`, and then `default-src`. To make intent clear to reviewers, explicitly declare `frame-src` when the application has embedded content.

### 5.1 frame-src is not frame-ancestors

- `frame-src`: which documents is this page allowed to load into a frame?
- `frame-ancestors`: which pages are allowed to embed this page?

For example:

~~~http
Content-Security-Policy: default-src 'self'; frame-src https://video.example.test; frame-ancestors 'self'
~~~

The parent page only loads iframes from `video.example.test`, while that page itself may only be embedded by same-origin ancestors.

The two directives do not replace each other. `frame-src 'none'` does not stop other websites from embedding the current page. `frame-ancestors 'none'` does not stop the current page from embedding another iframe.

### 5.2 Do not confuse with child-src

`child-src` is an older directive that previously controlled certain worker and frame contexts. In modern policies, `frame-src` and `worker-src` can be declared separately. When `frame-src` is missing, browsers may follow the CSP fallback chain.

Do not use `child-src` as a default substitute if the application needs explicit iframe control. Declare `frame-src` and `worker-src` according to actual needs.

## 6. frame-ancestors: who is allowed to embed your page?

If a page contains sensitive functionality such as account settings, payments, administration, or transaction confirmation, unauthorized websites must be prevented from embedding the page in an iframe to perform clickjacking.

CSP `frame-ancestors` controls the ancestors of the current document:

~~~http
Content-Security-Policy: frame-ancestors 'none'
~~~

This configuration forbids any page from embedding the document. If embedding is only allowed within the same origin:

~~~http
Content-Security-Policy: frame-ancestors 'self'
~~~

If specific partners are needed:

~~~http
Content-Security-Policy: frame-ancestors 'self' https://portal.partner.test
~~~

The browser checks the entire ancestor chain. If a frame sits inside multiple layers of iframes, every ancestor must match the policy. Checking only the immediate parent frame is not enough.

### 6.1 frame-ancestors does not use default-src as a fallback

If `frame-ancestors` is not declared, `default-src` does not automatically forbid embedding. Therefore, explicitly declare this directive for pages that need protection against framing.

### 6.2 Configure via response header only

`frame-ancestors` is not supported in `<meta http-equiv="Content-Security-Policy">`. Send the directive in the HTTP response header of the document to be protected.

For example:

~~~http
Content-Security-Policy: default-src 'self'; frame-ancestors 'self'
~~~

The header must be returned on the right documents, including sensitive routes and related responses. Check Network to verify the actual response, not just the application-layer configuration file.

## 7. X-Frame-Options and compatibility

X-Frame-Options (XFO) is an older response header used to restrict page embedding.

Two common values:

~~~http
X-Frame-Options: DENY
~~~

Does not allow the page to be displayed in a frame.

~~~http
X-Frame-Options: SAMEORIGIN
~~~

Allows embedding only within the same origin according to the browser's handling.

The `ALLOW-FROM` value is obsolete and should not be used for new configurations. If you need a list of multiple partners, use CSP `frame-ancestors`.

Some systems send both XFO and CSP `frame-ancestors` to support legacy browsers. The two policies must be consistent. On modern browsers that support `frame-ancestors`, the CSP directive is the more flexible mechanism; check your browser matrix and actual behavior when sending both.

On browsers that support `frame-ancestors`, the CSP directive takes precedence and XFO is ignored when both are present. XFO can still serve as a fallback for older browsers that do not understand this directive; therefore, do not configure XFO more permissively than your `frame-ancestors` policy.

Strict policy example:

~~~http
Content-Security-Policy: default-src 'self'; frame-ancestors 'none'
X-Frame-Options: DENY
~~~

For applications that need same-origin embedding:

~~~http
Content-Security-Policy: frame-ancestors 'self'
X-Frame-Options: SAMEORIGIN
~~~

XFO and `frame-ancestors` are policies of the embedded document. They do not determine which hosts that page can load iframes from; that belongs to the parent page's `frame-src`.

## 8. Secure communication with postMessage

A parent page and a cross-origin iframe cannot read each other's DOM directly due to SOP. `window.postMessage` is the standard API for controlled data exchange.

Example of a parent page sending a message to an iframe:

~~~js
const frame = document.querySelector("#payment-frame");

frame.contentWindow.postMessage(
  {
    type: "INIT_CHECKOUT",
    version: 1,
    requestId: "req-42"
  },
  "https://pay.example.test"
);
~~~

The `targetOrigin` parameter must be the exact origin you expect. Do not use `*` if the receiving document's origin is known in advance.

### 8.1 Verify origin and source on receipt

In the parent page:

~~~js
const paymentFrame = document.querySelector("#payment-frame");
const PAYMENT_ORIGIN = "https://pay.example.test";

window.addEventListener("message", event => {
  if (event.origin !== PAYMENT_ORIGIN) return;
  if (event.source !== paymentFrame.contentWindow) return;

  const message = event.data;

  if (
    !message ||
    typeof message !== "object" ||
    message.type !== "CHECKOUT_COMPLETE" ||
    message.version !== 1 ||
    typeof message.requestId !== "string"
  ) {
    return;
  }

  // Only process data after verifying the protocol.
  handleCheckoutComplete(message);
});
~~~

Check all of the following:

- `event.origin`: the sender's origin.
- `event.source`: the specific sending window.
- `event.data`: data type, schema, size, and valid values.
- `type` and `version`: whether the message conforms to the protocol expected by the application.

Do not just check `event.origin` and immediately perform a sensitive action. A valid origin can still send malformed data or a message at the wrong time.

### 8.2 Do not use wildcard as targetOrigin carelessly

Dangerous pattern:

~~~js
frame.contentWindow.postMessage(
  { type: "SEND_TOKEN", token: accessToken },
  "*"
);
~~~

If the iframe is navigated to another document before the message is delivered, the data may reach an untrusted destination. When the origin is known, always use the exact origin.

### 8.3 Handling iframes with an opaque origin

A sandboxed iframe without `allow-same-origin` typically has an opaque origin. In a message event, the origin may be represented as the string `"null"`. Do not treat `"null"` as a trusted identity, because many different opaque-origin documents can have this representation.

Some cases of sending messages to an opaque origin cannot specify a concrete target origin and must use `*`. If your design requires this case:

- Send only non-sensitive data.
- Verify `event.source` matches the created iframe.
- Use a narrow message protocol and validate the schema.
- Optionally use a random, short-lived capability that grants only the needed permissions.
- Do not rely on `event.origin === "null"` to authenticate the sender.

If possible, use a dedicated, stable origin for child content so communication can be verified by exact origin.

### 8.4 Do not turn postMessage into executable commands

Do not accept a string from an iframe and pass it to `eval`, `Function`, `innerHTML`, `outerHTML`, or an arbitrary navigation API. Use a strongly typed data protocol, such as `RESIZE`, `CLOSE_DIALOG`, `CHECKOUT_COMPLETE`, and validate every field before acting.

## 9. Cookies, storage, and login inside an iframe

An iframe can load same-origin or third-party documents. Cookies and storage are affected by origin, cookie attributes, and browser privacy policies.

Key points to understand:

- Cookies are bound to domain/path and attributes such as `Secure`, `HttpOnly`, and `SameSite`.
- `SameSite=Lax` or `Strict` cookies may not be sent in certain cross-site iframe contexts.
- `SameSite=None` cookies require `Secure`, yet browsers may still block or partition third-party cookies.
- Storage such as localStorage is typically scoped to an origin and may be partitioned by top-level site under privacy protections.
- A sandbox creating an opaque origin can alter the child document's ability to access cookies and storage.
- `allow-same-origin` does not automatically bypass browser third-party cookie policies.

Do not design authentication around the assumption that third-party cookies are always sent. If your application requires login inside an iframe, test target browsers and consider top-level authentication flows, controlled redirects, or the Storage Access API when appropriate.

Do not relax `SameSite` or grant storage permissions just to avoid integration errors without evaluating the security impact. Sensitive data should not be passed via URL query strings to compensate for non-working cookies.

## 10. srcdoc and inline HTML content

The `srcdoc` attribute allows placing HTML content directly inside an iframe:

~~~html
<iframe
  title="Preview"
  srcdoc="<p>Preview content</p>">
</iframe>
~~~

A `srcdoc` document typically has an origin relationship with the parent page if it is not sandboxed into an opaque origin. If content is generated from user input, string concatenation into `srcdoc` can create DOM XSS within the browsing context.

Do not do this:

~~~js
frame.srcdoc = "<p>" + userProvidedText + "</p>";
~~~

If you only need to display text, create a text node or assign `textContent` inside the child document instead of interpolating HTML strings. If the child document is sandboxed into an opaque origin, design rendering inside the child document rather than assuming the parent page can access its DOM. If rich HTML is genuinely required, use a maintained sanitizer and sandbox the content.

Example with a sandboxed iframe:

~~~html
<iframe
  title="Untrusted preview"
  sandbox
  srcdoc="<p>Static controlled content</p>">
</iframe>
~~~

`srcdoc` does not create an isolated origin by itself. Check how it combines with sandbox and avoid granting unnecessary tokens.

## 11. Referrer Policy and navigation data

When an iframe loads a document, the browser may send Referer according to the Referrer Policy. The parent page's URL may contain information that should not be disclosed, such as campaign codes, resource identifiers, or internal parameters.

You can restrict the referrer for an iframe:

~~~html
<iframe
  src="https://partner.example.test/embed"
  title="Partner content"
  referrerpolicy="strict-origin">
</iframe>
~~~

Common values include `no-referrer`, `same-origin`, `strict-origin`, and `strict-origin-when-cross-origin`. Choose a policy suited to integration requirements and avoid putting secrets in URLs in the first place.

The `loading="lazy"` attribute can defer loading offscreen iframes, improving performance. It is not a security measure and does not replace CSP or sandbox.

## 12. Clickjacking and protecting pages from being embedded

Clickjacking occurs when an attacker places a legitimate page inside an iframe but overlays or positions it so the user clicks on different areas than they think. For example, a transaction confirmation button could be placed beneath a fake UI layer.

For sensitive pages, use:

~~~http
Content-Security-Policy: frame-ancestors 'none'
~~~

If embedding by same-origin pages is needed:

~~~http
Content-Security-Policy: frame-ancestors 'self'
~~~

If specific partners must be allowed, list only verified origins. Remember to inspect the entire ancestor chain and apply the header on all sensitive routes.

XFO can be used as a fallback for older browsers, but CSP `frame-ancestors` is the more flexible option.

### 12.1 JavaScript frame-busting is not enough

Some legacy pages use a snippet to detect if they are inside an iframe and navigate the top-level window. This approach is less reliable than headers because:

- Scripts can be blocked or fail to execute.
- Sandbox can prevent top-level navigation.
- Browsers and nested frame structures behave differently.
- An attacker can obscure content or trick interaction before the code runs.

Use `frame-ancestors` or XFO in the response instead of relying on frame-busting scripts.

## 13. Secure iframe configurations by scenario

### 13.1 External content for display only

When embedding untrusted content that does not need scripts:

~~~html
<iframe
  src="https://content.example.test/article"
  title="External article"
  sandbox
  referrerpolicy="no-referrer"
  loading="lazy">
</iframe>
~~~

### 13.2 Widget needing scripts but no top-level permissions

~~~html
<iframe
  src="https://widget.example.test/embed"
  title="Widget"
  sandbox="allow-scripts"
  referrerpolicy="strict-origin">
</iframe>
~~~

Only add `allow-forms`, `allow-popups`, or other tokens if a product requirement has been verified.

### 13.3 Video from an approved provider

~~~html
<iframe
  src="https://video.example.test/embed/lesson-42"
  title="Lesson video"
  loading="lazy"
  referrerpolicy="strict-origin"
  allow="fullscreen; picture-in-picture"
  sandbox="allow-scripts allow-same-origin allow-presentation">
</iframe>
~~~

This example only illustrates the permission groups a player might require. Actual sandbox tokens must be tested with the provider; if the child document is same-origin with the parent page, avoid the `allow-scripts allow-same-origin` combination as explained earlier. With a cross-origin provider, this combination does not make the child document same-origin with the parent page, but you still need to evaluate script permissions and its own origin.

### 13.4 Same-origin and trusted application

If an iframe is part of the same application and needs to access the parent DOM, consider using an internal component instead of an iframe. If an iframe is still needed for architectural reasons, clearly define same-origin permissions and the actions the child document may perform. Do not assume sandbox provides isolation when granting tokens that remove core restrictions.

## 14. A security baseline to start with

No single iframe configuration fits every application. The following baseline is a starting point for a parent page that only needs to load a few approved services, does not need object/embed, and does not want other pages to embed it:

~~~http
Content-Security-Policy: default-src 'self'; frame-src 'self' https://video.example.test; object-src 'none'; frame-ancestors 'none'; base-uri 'self'
Permissions-Policy: camera=(), microphone=(), geolocation=()
X-Frame-Options: DENY
Referrer-Policy: strict-origin-when-cross-origin
~~~

When using the baseline:

- Replace `video.example.test` with the actual approved host.
- If the product needs to be embedded by a same-origin portal or partner, replace `frame-ancestors` and XFO with consistent policies.
- If an iframe needs camera, microphone, or geolocation, grant minimal permissions using Permissions Policy and the `allow` attribute.
- If the parent page does not need to deny all ancestors, do not copy `frame-ancestors 'none'` mechanically.
- Add other CSP directives as needed by the application; this example is not a complete CSP for all resources.

## 15. Testing iframes in DevTools

### 15.1 Inspecting response headers

Open DevTools, go to Network, and reload the page. Select the Document-type request for the parent page and the iframe document. Check:

- The parent page's CSP `frame-src`.
- The child document's CSP `frame-ancestors`.
- X-Frame-Options.
- Permissions-Policy.
- Referrer-Policy.
- Cookies sent or excluded from the request.
- Redirects and the final URL of the iframe.

### 15.2 Testing sandbox

Create a lab iframe with an empty `sandbox`, then add tokens one by one. Observe:

- Whether scripts run.
- Whether forms can be submitted.
- Whether popups open.
- Whether top-level navigation is blocked.
- Whether the child document can access its origin and storage.
- Whether the parent page can read the child DOM.

Do not enable multiple tokens at once from the start. Adding permissions one by one helps determine which tokens are truly necessary.

### 15.3 Testing frame-src

Set CSP:

~~~http
Content-Security-Policy: default-src 'self'; frame-src 'self'
~~~

Try loading a same-origin iframe and an iframe from another origin. Verify that the iframe outside the allowlist is blocked and Console logs a violation related to `frame-src`.

### 15.4 Testing frame-ancestors

On a protected lab page, return:

~~~http
Content-Security-Policy: frame-ancestors 'none'
~~~

From another lab page, try embedding that page. Verify that the browser blocks rendering inside the frame. Then try `'self'` and an approved partner origin to understand the difference.

### 15.5 Testing postMessage

Send valid messages as well as messages with a wrong origin, wrong source, missing fields, or wrong data types. Verify that the application only processes messages conforming to the protocol and does not execute sensitive actions from invalid payloads.

## 16. Common implementation mistakes

### 16.1 Not setting a title on the iframe

Missing `title` makes it difficult for assistive technology users to understand iframe content. Give each frame a descriptive title.

### 16.2 Using sandbox but granting too many tokens

A sandbox with many exceptions can lose most of its effectiveness. Only grant permissions the feature needs and document the reason.

### 16.3 Confusing frame-src with frame-ancestors

One directive controls what content a page loads into frames; the other controls who may embed the page. Configure both as needed.

### 16.4 Trusting postMessage without checking origin

Messages from other windows can reach the listener. Always verify origin, source, and schema.

### 16.5 Using asterisk as targetOrigin

Using `*` can send data to another document after the iframe is navigated. Use the exact origin when the destination is known.

### 16.6 Assuming cross-origin alone isolates everything

SOP restricts direct DOM access but does not automatically block all navigation, popups, forms, or messages. Use sandbox and additional policies per the threat model.

### 16.7 Assuming frame-busting scripts prevent clickjacking

JavaScript can be blocked or run too late. Use CSP `frame-ancestors` and XFO.

### 16.8 Requiring third-party cookies as a hard dependency

Browsers may block or partition third-party cookies. Design login and integration flows without assuming every iframe receives cookies.

### 16.9 Embedding arbitrary user-supplied URLs

If `src` is taken from untrusted input, the iframe can load an unexpected website. Use an origin/path allowlist and CSP `frame-src`.

## 17. Hands-on exercises

Perform these on lab pages you control. Do not test against real accounts, real data, or live payment pages.

### Exercise 1: Observing SOP

Create two pages on two different lab origins. Embed the second page in an iframe. Try reading `contentDocument` from the parent page and note the SOP error. Then send a non-sensitive message via `postMessage` and inspect the listener.

### Exercise 2: Finding the minimal sandbox

Create a child page with a JavaScript button, a form, and a link that opens a popup. Start with an empty sandbox. Add `allow-scripts`, `allow-forms`, and `allow-popups` step by step, recording behavior changes and why each token is needed.

### Exercise 3: Testing Permissions Policy

Create a test iframe using geolocation or camera in an environment with appropriate permissions. Block the feature using the Permissions-Policy header, then try granting it again via the `allow` attribute. Observe the effective permissions and Console errors.

### Exercise 4: Testing bidirectional CSP

On the parent page, use `frame-src` to allow a host. On the child document, use `frame-ancestors` to allow only one parent. Try changing each side and explain why one side allowing loading does not mean the other side allows embedding.

### Exercise 5: Testing postMessage

Build a protocol with `INIT`, `READY`, and `COMPLETE`. Verify `event.origin`, `event.source`, version, request ID, and data types. Send payloads with missing fields or invalid types and confirm they are ignored.

### Exercise 6: Simulating clickjacking in a lab

Create a lab page containing no sensitive information and try embedding it from another origin. Add `frame-ancestors 'none'` and observe the result. Do not build fake UI to deceive real users.

## 18. Iframe security review checklist

- [ ] Identified the origins of the parent page and child document.
- [ ] Iframe URL is taken only from verified and allowlisted sources.
- [ ] Descriptive `title` is set for the iframe.
- [ ] `sandbox` is applied if child content needs restriction.
- [ ] Only genuinely necessary sandbox tokens are granted.
- [ ] Evaluated the risk of the `allow-scripts allow-same-origin` combination.
- [ ] Permissions Policy restricts features such as camera, microphone, and geolocation.
- [ ] CSP `frame-src` allows only required iframe sources.
- [ ] Sensitive pages have an appropriate `frame-ancestors` policy.
- [ ] X-Frame-Options is configured consistently if legacy browser support is required.
- [ ] `postMessage` validates origin, source, and schema.
- [ ] Sensitive data is not sent via `postMessage` with targetOrigin `*` when an exact origin can be specified.
- [ ] Cookies and storage have been tested on target browsers.
- [ ] Referrer Policy does not leak unnecessary information.
- [ ] Verified actual response headers and the full ancestor chain.
- [ ] Regression tests exist for sandbox, CSP, permissions, and message communication.

## 19. Self-check questions

**1. Is an iframe just a part of the parent page's DOM?**

No. It creates a separate browsing context and document with its own window, document, and navigation lifecycle.

**2. What does SOP control when an iframe is cross-origin?**

SOP restricts direct reading or manipulation of DOM and data of a cross-origin document. Purpose-built communication APIs like `postMessage` can still work.

**3. What does an empty sandbox do?**

It applies default restrictions to the child document, including restricting scripts, forms, popups, navigation, and creating an opaque origin.

**4. Why should allow-scripts with allow-same-origin be avoided for untrusted same-origin iframes?**

Because the child script can access the parent DOM and potentially remove the sandbox attribute from the iframe element and reload the document.

**5. How do frame-src and frame-ancestors differ?**

`frame-src` restricts the sources a parent page loads into iframes. `frame-ancestors` restricts which pages are allowed to embed the current document.

**6. Does Permissions Policy replace sandbox?**

No. Permissions Policy restricts browser features; sandbox controls a set of behaviors and permissions of the embedded document.

**7. Why must event.source be checked in postMessage?**

To confirm the message comes from the exact intended browsing context, avoiding accepting messages from another window with the same origin.

**8. Can event.origin equal to the string null be trusted?**

No. An opaque origin is often serialized as `"null"`; multiple opaque-origin documents can share this value. Design authentication based on source and an appropriate protocol.

**9. Does frame-ancestors use default-src as a fallback?**

No. If you need to restrict who can embed a page, `frame-ancestors` must be declared explicitly.

**10. Why might X-Frame-Options still appear alongside frame-ancestors?**

XFO can serve as a fallback for legacy browsers. When using both, the values must be consistent with the CSP policy.

## Key Takeaways

An iframe creates a document with its own origin, permissions, and lifecycle. Clearly define the iframe source, restrict behavior with sandbox, grant features via Permissions Policy, control load sources with `frame-src`, protect pages from being embedded with `frame-ancestors`, and validate all messages with `postMessage`. Cookies, storage, and referrers must also be tested in real browsers.
