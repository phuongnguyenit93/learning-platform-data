# CSP Complements but Does Not Replace a Sanitizer

Content Security Policy (CSP) and HTML sanitizers both help reduce cross-site scripting (XSS) risk, but they solve two different problems. A sanitizer parses untrusted HTML content and strips or transforms disallowed structures before the application inserts the content into the DOM. CSP is a browser-enforced policy restricting which resource sources and behaviors a page is allowed to use—such as which scripts can execute, which frames can be embedded, or where forms can submit.

Within `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, this lesson belongs to the **HTML Uploads and Rich Content** chapter and focuses on the boundary between these two defensive layers. When a product permits uploading or displaying rich HTML, the application must still sanitize according to an allowlist and output context. CSP adds a layer that limits blast radius if another bug slips through; CSP does not turn malicious HTML into safe HTML and does not strip dangerous nodes, attributes, or URLs from content.

## 1. Two Mechanisms, Two Goals

| Mechanism | Question It Answers | Primary Scope |
|---|---|---|
| HTML sanitizer | Which HTML content is permitted to exist in the output? | Tags, attributes, namespaces, URLs, structure, and retained markup. |
| Content Security Policy | What is the browser allowed to load or execute on the page? | Scripts, styles, images, frames, connections, form destinations, objects, and other capabilities. |

A sanitizer operates on data before it enters an HTML sink. CSP is delivered via an HTTP response header or meta policy and enforced by the browser when processing the document. The sanitizer modifies content; CSP restricts document behavior in the browser.

For example, a sanitizer strips an event-handler attribute from rich text. A CSP whose `script-src` disallows inline scripts may block some remaining inline event handlers. However, if an application turns on CSP while still passing raw HTML into `innerHTML`, the DOM can still contain unintended markup: spoofed links, forms, embedded content, navigation attributes, or misleading layouts. The policy may block some execution paths, yet it does not turn that DOM into valid business content.

**Design rule:** sanitize content against an allowlist before using an HTML sink; use CSP as defense-in-depth to limit execution and resource loading if another layer has a flaw.

## 2. Why Does CSP Not Replace a Sanitizer?

CSP is not an HTML parser or markup cleaner. It does not walk every node to decide which tags are valid for a rich text feature. A strong CSP can stop unauthorized scripts from executing, yet it does not necessarily prevent:

- An HTML element spoofing UI or page content.
- A link navigating users to an untrusted website.
- An unintended form if `form-action` policy is not restricted.
- Embedded content or frames if frame/object policies are loose.
- Unwanted images or resources if `img-src` allows broad sources.
- Data leakage via navigation, URLs, forms, or endpoints permitted by policy.
- Malformed HTML or markup altering layout and user experience.
- A DOM XSS vulnerability in another sink not covered by CSP or covered by a policy exception.

Conversely, a sanitizer does not replace CSP either. A sanitizer can have parser bugs, overly broad allowlist configurations, or be bypassed at a call site. CSP limits certain execution paths even if unsafe markup reaches the DOM.

The two layers complement each other, though they do not combine into an absolute guarantee. You must define the threat model, actual sinks, and supported browser policies.

## 3. How Does a Sanitizer Protect Rich HTML Content?

When a product needs to allow formatting such as paragraphs, lists, links, or emphasis, use a dedicated parser-based HTML sanitizer. The policy should permit exactly the structures the feature requires, such as:

- Text tags such as `p`, `br`, `strong`, `em`, `ul`, `ol`, and `li`.
- Selected headings if the product requires document structure.
- Links with scheme-checked `href` and additional policy-defined attributes.
- Truly necessary presentational attributes, without retaining all source attributes.

By default, strip scripts, event handlers, unnecessary embedded tags, executable attributes, and unsupported namespaces. If the product does not need SVG, MathML, `iframe`, `style`, or custom elements, exclude them from the allowlist.

Illustrative example with DOMPurify:

~~~js
const cleanHtml = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: [
    "p", "br", "strong", "em", "ul", "ol", "li", "a"
  ],
  ALLOWED_ATTR: ["href", "title"]
});

richContentContainer.innerHTML = cleanHtml;
~~~

This is a sample configuration for a simple rich text feature, not a configuration suitable for every product. Verify the library's URL policy, sanitizer version, DOM implementation, and target browsers. If a feature needs an additional tag or attribute, add each item after evaluating its semantics and adding regression tests. Do not widen the allowlist just to make legacy content display as before.

### 3.1. The Sanitizer Must Run at the Right Place in the Pipeline

A safe flow may consist of:

1. Receive uploaded content or rich text with size limits.
2. Decode according to the declared encoding and reject malformed data.
3. Validate format and business rules.
4. Sanitize using a maintained library according to the product's allowlist.
5. Store the original content in an area that is never rendered directly if business needs require retaining the original; store a sanitized representation or regenerate it from the original using the current sanitizer version.
6. On display, ensure the final result goes through the proper pipeline and enters the proper HTML context.

Do not modify the post-sanitization string by concatenating raw markup, converting text to HTML, or adding arbitrary attributes. If content is transformed after sanitization, that change can void the sanitizer's guarantees. When structure must be added, construct DOM nodes using safe APIs or re-run the sanitizer over the entire output under policy.

### 3.2. A Sanitizer Is Not an Encoder for Every Context

An HTML sanitizer is appropriate only when the product needs to permit a specific subset of HTML. Do not use sanitizer output to:

- Interpolate into a JavaScript string or script source.
- Place inside CSS or a style string.
- Use as SQL, a shell command, or a header value.
- Skip URL validation during navigation or server-side fetches.
- Insert into attributes outside the context supported by the library.

If content only needs to be displayed as text, use `textContent` or template auto-escaping; there is no need for a sanitizer followed by `innerHTML`. If a URL is constructed from content, parse it and apply a separate scheme/origin allowlist. Each sink requires handling suited to its semantics.

## 4. CSP Restricts Document Behavior

CSP is a set of directives. Each directive controls a class of resources or behaviors. Policies should be delivered via HTTP response headers because they apply early during document processing and offer fuller support than meta policies. Meta CSP has limitations and does not support all directives; configure at the server or edge whenever possible.

Commonly used directives:

| Directive | Purpose |
|---|---|
| `default-src` | Default source for fetch directives not explicitly specified. |
| `script-src` | Script sources and conditions permitting script execution. |
| `script-src-elem` / `script-src-attr` | Separate policies for `script` elements and event-handler attributes when supported by browsers. |
| `style-src` | Stylesheet sources and inline styles per policy. |
| `img-src` | Image sources. |
| `font-src` | Font sources. |
| `connect-src` | Sources for `fetch`, XHR, WebSocket, EventSource, and certain other connections. |
| `frame-src` | Frame sources the page is allowed to load. |
| `frame-ancestors` | Origins permitted to embed the current page. |
| `object-src` | `object`/`embed` sources; typically set to `'none'` when unused. |
| `base-uri` | Restricts base URLs that a `base` element may set. |
| `form-action` | Destinations to which forms on the page are allowed to submit. |
| `upgrade-insecure-requests` | Instructs the browser to upgrade eligible HTTP URLs to HTTPS. |

Unspecified directives may fall back to `default-src` depending on directive type; certain directives such as `base-uri`, `form-action`, and `frame-ancestors` must be configured explicitly. Do not assume `default-src 'self'` covers every critical behavior.

### 4.1. Basic CSP Example

A starter policy for an application that needs no plugins or inline scripts might look like:

~~~http
Content-Security-Policy:
  default-src 'self';
  base-uri 'self';
  object-src 'none';
  frame-ancestors 'none';
  form-action 'self';
  img-src 'self' data:;
  style-src 'self';
  script-src 'self';
  connect-src 'self'
~~~

This example illustrates directive groups, not a policy to copy verbatim into every product. An application may need a CDN, a separate API origin, fonts, or an image service; declare only the exact sources required. Avoid adding wildcards or broad scheme sources just to silence console errors. Set `frame-ancestors` according to actual embedding requirements; if the product must be embedded by a portal, allowlist that specific origin rather than opening it to all sites.

### 4.2. Nonces and Hashes for Scripts

For applications requiring inline scripts, CSP can allow specific scripts using a per-response random nonce or a hash of static script content. Nonces must come from a cryptographically secure random source, change on every response, and be unpredictable; the identical nonce is placed in the policy header and on server-rendered `script` elements.

Example policy form:

~~~http
Content-Security-Policy: script-src 'nonce-{random-per-response}' 'strict-dynamic'; object-src 'none'; base-uri 'self'
~~~

The placeholder string above must be replaced with an actual nonce generated per response; never hardcode a static nonce in source code or shared configuration. A nonce is not a way to mark user-submitted HTML as trusted. Only application-controlled scripts receive the nonce. Never source nonces from input, a database, or rich content.

Hashes suit static inline scripts with stable content. When content changes, the hash must be updated. Never use `unsafe-inline` as a shortcut if the goal is to block inline scripts and event handlers.

### 4.3. Avoid Overly Broad Policies

Sources such as `unsafe-inline`, `unsafe-eval`, wildcard hosts, or broad schemes substantially weaken CSP effectiveness. Some legacy applications require exceptions during migration; measure them, plan their removal, and restrict exceptions to the smallest possible scope.

Do not add a CDN domain to `script-src` merely because the page loads an image from that CDN. Each directive must match the resource type. If third-party scripts are allowed, assess their supply chain, script privileges, and ability to load additional scripts. Use Subresource Integrity for third-party static assets where appropriate, alongside origin-specific CSP rules.

## 5. CSP and Rich Content: An Additional Layer

When rendering user-submitted rich HTML, the main page's CSP can constrain scripts and resources, yet the content still resides in the same DOM and same origin as the application. If the sanitizer has a bypass, an unwanted node can alter the UI or interact with other features even when CSP blocks certain scripts.

For high-risk content or broad HTML requirements, consider isolating the content:

- Serve content on a separate origin that does not share cookies or authentication privileges with the primary application.
- Use a `sandbox` iframe with minimal privileges; enable only genuinely required capabilities.
- Do not casually combine `allow-same-origin` with `allow-scripts`, as this combination can significantly weaken isolation depending on origin architecture.
- Apply a dedicated CSP to the content origin, using `script-src 'none'`, `object-src 'none'`, and other appropriate directives if the content is display-only.
- Set `X-Content-Type-Options: nosniff` and appropriate `Content-Disposition` for uploaded file types that do not need inline rendering.
- Do not allow uploaded content to access internal APIs using the main application's cookies or credentials.

Iframe sandboxing and origin isolation are complementary architectural controls. They do not replace a sanitizer if the product displays content directly in the main application's DOM. If content is rendered inside an iframe, still verify URLs, sandbox flags, `postMessage` origins, and data exchanged between frame and parent.

## 6. CSP Does Not Protect Against All Injection or Leakage

CSP focuses on browser behavior, primarily resource loading and execution. It is not a blanket control for every injection class:

- It does not prevent server-side SQL injection, shell injection, or template injection.
- It does not validate business data or object access permissions.
- It does not prevent server-side path traversal or file overwrites.
- It does not automatically validate URL redirects or SSRF when the backend fetches URLs.
- It does not strip spoofed content, phishing links, or layout-breaking markup.
- It does not replace output encoding in HTML, attributes, JavaScript, URLs, or JSON.
- It does not prevent all data exfiltration via URLs, forms, images, or endpoints allowed by policy.

For example, `form-action 'self'` restricts where forms submit data, but it does not confirm whether the user is authorized to perform the action or whether form data is valid. `connect-src` restricts connections from the browser, but it does not replace API authorization checks. CSP must be viewed as a browser policy, not a business policy.

## 7. Configuring CSP for Rich-Content and Upload Delivery

Rich HTML inside the main page and directly accessed uploaded files may require different policies:

| Scenario | Handling |
|---|---|
| Rich text displayed inside application pages | Sanitize with a small allowlist, then use a controlled HTML sink; apply strict CSP to application pages. |
| HTML content needing preview | Prefer a separate origin and sandboxed iframe; still apply a sanitizer per the preview policy. |
| User-uploaded HTML files not needing preview | Serve as attachment or via a separate origin; do not render inline in the application origin. |
| Uploaded images | Validate format and dimensions; serve via an appropriate image pipeline/origin, with CSP `img-src` permitting only needed sources. |
| SVG uploads | Treat as active content where possible; rasterize or serve isolated per policy rather than trusting as harmless images by default. |
| PDF or documents with active content | Use a viewer/sandbox or attachment download per threat model; do not rely solely on the parent page's CSP. |

Do not let the browser render arbitrary uploaded files in the same origin as the logged-in application. An HTML file served from the same origin may gain access to that origin's resources depending on deployment. Origin separation and cookie scoping are vital protections for uploaded content.

## 8. Phased CSP Rollout

An overly strict CSP can break legitimate application behavior; an overly broad CSP may barely reduce risk. Roll out incrementally with measurement:

1. Inventory the scripts, styles, images, fonts, frames, API connections, and form destinations the application genuinely needs.
2. Author an initial policy with specific sources; avoid wildcards and broad exceptions.
3. Deploy `Content-Security-Policy-Report-Only` to collect violations without blocking, if supported by the environment.
4. Triage reports: legitimate code, third-party dependencies, legacy inline scripts, untrusted content, or false reports.
5. Refactor code to use external scripts, nonces/hashes, safe DOM APIs, and managed resource origins.
6. Test staging and critical product flows.
7. Transition gradually to an enforcing policy; monitor errors and plan updates when dependencies change.

Report-Only does not enforce blocking. It helps reveal where a policy will impact behavior before enforcement, though reports may contain URLs or sensitive data; the reporting endpoint must be protected and bounded in size and rate. Do not rely exclusively on reports because not every browser or execution path sends them.

### 8.1. Reading CSP Violation Reports

When receiving a report, determine:

- Which directive was violated, e.g., `script-src`, `img-src`, or `connect-src`.
- Which resource or inline action was blocked.
- Which page/route and release are running.
- Whether the violating source belongs to the application, a dependency, or untrusted content.
- Whether the violation is legitimate behavior needing a specific policy entry or an unauthorized load path.

Do not add a source to the allowlist just to make reports disappear. Verify resource ownership and necessity first; then choose the minimal directive. Avoid logging full reports unbounded, as reports can contain long URLs or sensitive details.

## 9. Example Combining a Sanitizer and CSP

A rich text page can apply both layers in order:

~~~js
const clean = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: ["p", "br", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href", "title"]
});

preview.replaceChildren();
const template = document.createElement("template");
template.innerHTML = clean;
preview.append(template.content.cloneNode(true));
~~~

In this example, the sanitizer generates allowlisted HTML; template/DOM APIs build the preview from that sanitized output. The application still requires CSP configured in the response header—such as `script-src` with a nonce/hash or controlled external scripts, `object-src 'none'`, `base-uri`, and appropriate frame policies. CSP is not set inside this JavaScript snippet; it is a document response policy.

If the preview does not need interactivity, consider rendering inside a sandboxed iframe on a separate origin. If rich text only needs to be displayed without HTML formatting, use `textContent` instead of a sanitizer and HTML parser. The goal is to minimize places where the application must interpret untrusted content.

## 10. Testing Both Layers Independently

Sanitizer tests and CSP tests must have separate criteria:

| Layer | Test | Expected Result |
|---|---|---|
| Sanitizer | Out-of-allowlist tags, attributes, namespaces, and URLs | Do not appear in the sanitized DOM. |
| Sanitizer | Valid rich text content | Permitted tags/attributes still display properly. |
| Sanitizer | Mutation across browser parse/serialize | Final DOM still complies with the allowlist. |
| Sanitizer | Library upgrade or configuration change | Regression suite detects behavioral changes. |
| CSP | Disallowed inline scripts/event handlers | Browser blocks under enforcing policy. |
| CSP | Valid scripts with nonce/hash or permitted external source | Execute normally under policy. |
| CSP | Images, frames, connections, and forms targeting out-of-allowlist sources | Blocked under the corresponding directive. |
| CSP | Report-Only | Reports arrive without blocking; report data is protected. |
| Combined | Sanitizer fixture containing out-of-allowlist structure on a CSP-enabled page | Sanitizer removes the structure; CSP further constrains any residual behavior. |
| Combined | Simulated call site bypassing the sanitizer in an isolated environment | CSP limits certain execution paths; tests still flag the call site as a bug to fix. |
| Isolation | Preview inside a separate iframe/origin | Cannot access main application cookies/APIs beyond granted capabilities. |

Verify the actual DOM in a browser rather than only comparing strings. CSP tests must run against responses with real headers; meta tags in fixtures do not fully represent production policies. Test supported browsers and verify the behavior of active directives.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Turning on CSP and passing raw HTML to `innerHTML` | Unwanted markup remains; behaviors not blocked by CSP can still occur. | Sanitize against an allowlist before the sink. |
| Using a sanitizer without CSP | A bypass or another sink may leave an execution path open. | Add strict CSP as defense-in-depth. |
| Using `unsafe-inline` to silence errors | Allows many inline scripts/event handlers, undermining XSS defense. | Refactor to external scripts, nonces, or hashes. |
| Allowing wildcards in `script-src` | Vastly expands trusted script sources. | Allowlist specific origins and control dependencies. |
| Assuming `default-src` governs every directive | Several directives require explicit configuration. | Set `base-uri`, `form-action`, `frame-ancestors`, and required directives. |
| Using an HTML sanitizer for URLs/JavaScript/CSS | Wrong context; can introduce vulnerabilities in other sinks. | Use context-appropriate parsers/validators/encoders. |
| Running uploaded HTML files on the main application origin | Uploaded content can hold same-origin privileges. | Serve as download attachment or use a separate origin and sandbox. |
| Treating Report-Only as if it blocks | Browser only reports and does not enforce. | Transition to enforcing after triaging and testing reports. |
| Treating Trusted Types or CSP as a sanitizer | Policies do not clean data themselves. | Keep the sanitizer and safe sinks; policies only supplement them. |

## 12. Design and Review Checklist

1. Does the rich HTML content truly need to render as HTML, or can `textContent` be used?
2. Does the sanitizer use a maintained parser, explicit tag/attribute/namespace allowlists, and a URL policy?
3. Are there any call sites bypassing the sanitizer or calling raw HTML APIs?
4. Do any post-sanitization transformations or markup concatenations invalidate guarantees?
5. Is CSP delivered via response headers with explicit directives for scripts, objects, `base`, frames, forms, and required resources?
6. Does the script policy avoid `unsafe-inline`/`unsafe-eval` and use nonces/hashes or managed external sources?
7. Are nonces random per response and attached only to application-controlled scripts?
8. Was CSP rolled out in Report-Only mode to measure impact before enforcement, and is the reporting endpoint protected?
9. Are uploaded HTML/SVG/PDF files served via attachment, a separate origin, or an appropriate sandbox?
10. Do preview iframes enforce minimal sandboxing, origin isolation, and `postMessage` validation?
11. Do sanitizer tests verify the final DOM, and do CSP tests run against real response headers?
12. Are dependencies, CSP violations, and browser/framework updates monitored after deployment?

The sanitizer decides which markup is allowed to exist; CSP restricts the behaviors and resources the browser is permitted to execute or load. When handling uploads and rich content, sanitize against an allowlist before hitting an HTML sink, keep original data separate from rendered output, and apply strict CSP as an impact-limiting layer if a bug occurs. For active files or rich HTML requiring broader privileges, prefer separate origins and sandboxing. Never use CSP to justify rendering raw HTML; both layers are effective only when each fulfills its own responsibility.
