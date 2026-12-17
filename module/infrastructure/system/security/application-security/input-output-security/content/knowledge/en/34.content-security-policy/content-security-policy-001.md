# CSP Reduces the Impact of Certain XSS Attacks

Cross-Site Scripting (XSS) occurs when untrusted content is interpreted by the browser as code or markup capable of performing unintended actions. The primary defense remains handling data in the proper context: using text sinks for plain text, appropriate output encoding, an allowlist-based sanitizer for rich HTML, and avoiding dangerous DOM APIs. However, large applications have many templates, libraries, data flows, and rendering points; an XSS vulnerability can still slip past those defensive layers.

Content Security Policy (CSP) is a supplementary defensive layer enforced by the browser. The server sends the policy in a response header, specifying the sources and types of resources that the document is allowed to load or execute. A strict policy can block many inline scripts, event handlers, scripts from unlisted hosts, plugin content, and certain unwanted resource loading paths. If an injection bug occurs, CSP can make the payload harder to execute and reduce the impact of some XSS vulnerabilities.

CSP does not make input data trustworthy, does not automatically fix dangerous HTML, and does not replace output encoding or sanitization. A broad policy that trusts too many script sources or allows inline/eval can lose most of its protective value. You must design CSP according to actual resource requirements, roll it out from reporting mode to enforcement, and then test it in browsers and monitor violations.

## 1. Where Does CSP Operate?

CSP is a security policy attached to a document or response. The server sends the policy via an HTTP response header, and the browser reads and applies the policy when the document loads resources or performs certain actions.

Example response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'
~~~

When the browser processes the document, it checks actions within the scope of the policy. For example:

- Whether a script is allowed to execute.
- Whether a script or stylesheet is allowed to be loaded from that source.
- Whether images, fonts, media, and network connections are allowed.
- Whether the document is allowed to be embedded in a frame of another page.
- Whether a form is allowed to be submitted to that destination.
- Whether the document's base URL is allowed to be changed.

If an action violates the policy, the browser blocks the corresponding behavior and may generate a violation report if reporting is configured and supported by the browser.

CSP is enforced in the browser. It does not replace server-side authorization checks, does not filter incoming requests, and does not prevent a server-side process from running dangerous commands. The goal of this lesson is to reduce the likelihood that injected content turns into script execution in the browser.

## 2. How Does CSP Reduce XSS Impact?

XSS can appear in several forms:

| XSS Type | Example Data Flow | CSP Role |
|---|---|---|
| Reflected XSS | Request data is reflected into the response | Can block unauthorized scripts or event handlers |
| Stored XSS | Stored content is rendered to other users | Can block injected scripts when the browser displays the content |
| DOM-based XSS | Client-side JavaScript passes data into a dangerous sink | Can restrict certain script sources and sinks, depending on the policy |
| Third-party script compromise | Script from a library or CDN is altered | Can restrict loading sources; does not protect if that source is already trusted too broadly |

For example, if an application only allows scripts with a valid nonce, a script block injected into HTML without a matching nonce will be blocked by the browser. If the policy disallows inline event handlers, attributes such as `onclick` or `onerror` added through injection will also not execute under that policy.

CSP is useful because it establishes an independent rule on the browser side. A rendering bug may still produce unintended markup, but the browser can refuse to execute part of the dangerous behavior.

### CSP Is Defense in Depth

Defensive layers serve different roles:

1. Input validation confirms that data conforms to the business contract.
2. Canonicalization helps inspection and processing layers interpret data consistently.
3. Sanitization removes disallowed constructs when the product accepts rich HTML.
4. Output encoding protects data when placed into HTML, attribute, JavaScript, URL, or JSON contexts.
5. CSP restricts which scripts and resources the browser is allowed to execute or load.

Do not use CSP as an excuse to skip the previous four layers. For example, if user data is inserted into HTML via `innerHTML`, CSP may block certain script payloads but still leave malformed markup, phishing links, or other unintended behavior.

## 3. What CSP Does Not Guarantee

CSP is not a complete XSS filter and does not guarantee that an application is immune to XSS.

CSP does not:

- Clean or validate input.
- Replace `textContent`, template auto-escaping, or output encoding.
- Replace an HTML sanitizer when rendering rich text is required.
- Prevent all malicious behavior from valid scripts already trusted by the policy.
- Protect against malicious scripts loaded from an allowlisted host that has been compromised.
- Prevent all data exfiltration via APIs or channels that the policy still permits.
- Replace authorization, CSRF defenses, or session controls.
- Protect clients that do not support or enforce CSP.
- Protect server-side code from command injection, SQL injection, or deserialization bugs.

If a policy allows all scripts from a shared host, that host becomes part of the trusted computing base. If the host serves JSONP, user uploads, or content controlled by multiple tenants, allowlisting that host can open unintended execution paths.

An application with CSP must still fix the root XSS vulnerability. CSP should reduce the probability that a payload executes and limit certain remaining attack paths.

## 4. Starting with a Deny-by-Default Policy

The `default-src` directive sets the default source for many resource types when the corresponding specific directive is not declared. A strict policy can start by denying all sources, and then open only what the application truly needs.

Example starting policy:

~~~http
Content-Security-Policy: default-src 'none'; base-uri 'none'; object-src 'none'; script-src 'nonce-{RANDOM_PER_RESPONSE}'; script-src-attr 'none'; style-src 'self' 'nonce-{RANDOM_PER_RESPONSE}'; img-src 'self'; font-src 'self'; connect-src 'self' https://api.example.test; form-action 'self'; frame-ancestors 'none'; upgrade-insecure-requests
~~~

This is an example to illustrate structure, not a policy to copy verbatim for every website. Replace hosts and directives according to your application, generate a new nonce for each response, and verify that all required resources are declared.

Meaning of the main parts:

- `default-src 'none'`: denies resource groups that use the fallback mechanism when no specific directive is present.
- `base-uri 'none'`: prevents the document from changing its base URL via the `base` element.
- `object-src 'none'`: blocks object/embed content.
- `script-src`: only allows scripts granted a nonce in the example policy.
- `script-src-attr 'none'`: blocks event-handler attributes.
- `style-src`: only allows same-origin stylesheets and style elements with a matching nonce.
- `img-src`: only loads images from the same origin.
- `font-src`: governed by `default-src 'none'` if not declared separately; can be added when the application needs external fonts.
- `connect-src`: restricts fetch, XHR, WebSocket, and corresponding connections.
- `form-action 'self'`: restricts form submission targets to the same origin.
- `frame-ancestors 'none'`: prevents other sites from embedding this document.
- `upgrade-insecure-requests`: instructs the browser to upgrade certain HTTP requests to HTTPS; enable only when the infrastructure is ready for HTTPS.

A real-world policy may need `media-src`, `manifest-src`, `worker-src`, `frame-src`, `child-src`, or other directives. Declare them according to the resource types actually used. Do not broaden `default-src` just to silence console errors without identifying which resource needs permission.

### `default-src` Is Not a Fallback for Every Directive

`default-src` serves as a fallback for many fetch directives, but it does not replace all directives. For example, `base-uri`, `form-action`, and `frame-ancestors` must be declared explicitly if the application needs to control them. Do not assume `default-src 'none'` automatically forbids every document-related behavior.

## 5. Key Directives

| Directive | Controls | Configuration Question |
|---|---|---|
| default-src | Default source for many resource types | If no specific directive is declared, which sources are allowed? |
| script-src | Script sources and execution methods | Which scripts are allowed to execute? |
| script-src-elem | Script elements | Where are script tags allowed from, or by which nonce/hash? |
| script-src-attr | Inline event handler attributes | Is there a need to allow inline handlers? Usually no |
| style-src | Stylesheets and certain inline styles | Where is CSS loaded or applied from? |
| img-src | Images | Are data URLs or an image CDN needed? |
| font-src | Fonts | Are there external font hosts? |
| connect-src | Fetch, XHR, WebSocket, EventSource, and certain connections | Which API or telemetry hosts does the frontend need to call? |
| object-src | Object/embed | Is there a business reason to enable plugin content? |
| base-uri | The `base` element | Should the document be allowed to change how relative URLs are resolved? |
| form-action | Form submission targets | Where are forms submitted to? |
| frame-ancestors | Who may embed this document | Which pages are allowed to frame the application? |
| frame-src | Frames that the document loads | Which pages is the application allowed to embed? |
| worker-src | Worker, SharedWorker, and ServiceWorker | Where are worker scripts loaded from? |
| media-src | Audio and video | Which hosts are media files loaded from? |
| manifest-src | Web app manifest | Where is the manifest fetched from? |
| require-trusted-types-for | Certain DOM injection sinks | Can Trusted Types be required for script sinks? |

Directives must be chosen according to actual features. If object/embed is not needed, `object-src 'none'` is a simple safeguard. If the application does not need to be embedded in another website, `frame-ancestors 'none'` may be appropriate; if it needs to be embedded by a specific portal, declare the specific origin instead of a wildcard.

`frame-ancestors` controls which other websites are allowed to embed the current page. `frame-src` controls which frames the current page is allowed to load. The two directives address two different directions.

## 6. Nonce-Based CSP for Scripts

A nonce is a random value used once or within the scope of a single response to authorize a specific script element. The server generates the nonce using a cryptographically secure random generator, puts the value into the CSP response header, and attaches the same nonce to legitimate script elements in the HTML.

Header:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'nonce-r4Nd0mV4lu3'; object-src 'none'; base-uri 'none'
~~~

HTML response:

~~~html
<script nonce="r4Nd0mV4lu3" src="/assets/app.js"></script>
<script nonce="r4Nd0mV4lu3">
  initializeApplication();
</script>
~~~

The browser allows script elements whose nonce matches the policy. An injected script tag without a valid nonce will not execute under this policy.

Nonces must follow these principles:

- Generate using a CSPRNG; do not use timestamps, counters, or predictable values.
- Generate a new nonce for every HTML response.
- Use the same nonce in the header and valid script elements of that response.
- Do not accept a nonce from query parameters, cookies, or request bodies.
- Do not reuse nonces across users or independent responses.
- Do not write nonces to logs or analytics unnecessarily.
- Do not allow untrusted content to attach a nonce itself.
- Check whether the framework has an official nonce mechanism for SSR, hydration, and bootstrap scripts.

A nonce is not a long-term secret; the browser needs to receive it to enforce the policy. The protection comes from the fact that an attacker cannot predict or place a valid nonce into the markup at injection time. If an attacker already has the ability to execute legitimate scripts in the document, a CSP nonce is no longer a remediation for that flaw.

### Nonces and Caching

HTML containing a nonce must match the CSP header of the response exactly. If a CDN or reverse proxy caches HTML and replays the same nonce across multiple independent responses, the nonce may be unintentionally reused or the header and body may become mismatched.

Implementation options:

- Generate HTML dynamically per request.
- Use an edge/server mechanism that replaces the nonce consistently in both the header and the HTML.
- Do not cache nonce-bearing HTML as an immutable static object without a safe nonce-replacement mechanism.
- Verify that cache hits, cache revalidation, and compression do not break the header/body pairing.

Do not generate the nonce on the client after HTML has already been sent; the CSP header must contain the nonce before the browser begins applying the policy to the response.

## 7. Hash-Based CSP for Static Scripts

A hash source allows a specific inline script block based on the hash of the script content. Hashes are suitable for static inline scripts that rarely change, especially when the application does not need a per-response nonce.

Illustrative example:

~~~http
Content-Security-Policy: script-src 'sha256-{BASE64_HASH_OF_SCRIPT}'
~~~

HTML:

~~~html
<script>
  initializeStaticWidget();
</script>
~~~

The hash must be computed from the script content according to CSP rules. Changing a character or whitespace can cause the hash to stop matching. The build pipeline should generate the hash from the final artifact rather than manually copying stale values.

Advantages of hashes:

- No need to generate a per-response nonce for static scripts.
- Suitable for small, stable inline bootstraps.
- Clearly reviewable which scripts are allowed to run.

Limitations:

- Changing inline content requires updating the hash.
- Many inline scripts make the policy hard to manage.
- A hash only authorizes content matching that exact hash; dynamically generated scripts may need a different mechanism.
- For external scripts, CSP hash sources need to work alongside Subresource Integrity and the appropriate `integrity` attribute; do not treat putting a hash in the policy as sufficient for all external resources.

Do not use hashes to legitimize batches of inline event handlers. Move handlers to `addEventListener` and keep scripts in external files or script elements with a nonce/hash.

## 8. Avoiding `unsafe-inline` and `unsafe-eval`

Two source expressions that commonly weaken CSP are `unsafe-inline` and `unsafe-eval`.

- `unsafe-inline` allows certain inline scripts/styles or event handlers depending on the directive and policy context; it reduces the ability to prevent directly injected scripts.
- `unsafe-eval` allows string-to-code evaluation mechanisms such as `eval` or `Function` in applicable cases; this increases risk when untrusted data reaches code evaluation.

Do not add these two sources just to clear CSP errors in the console. Instead:

- Convert inline event handlers to `addEventListener`.
- Move static inline scripts to external files or use a nonce/hash.
- Replace `eval` and `Function` with parsers or structured data logic.
- Use template engines that do not require compiling untrusted templates into JavaScript.
- Identify which dependency requires eval/inline and upgrade or reconfigure it.

Some older frameworks or template libraries may need inline/eval during development. Distinguish the dev server from production; do not carry relaxed development policies into production responses.

## 9. Event Handlers and `javascript:` URLs

Event handlers such as `onclick`, `onerror`, and `onload` are frequent targets in XSS attacks. A strict policy should block inline handlers, typically using `script-src-attr 'none'` or a `script-src` that does not grant permission to inline handlers.

Instead of:

~~~html
<button onclick="saveProfile()">Save</button>
~~~

Use:

~~~html
<button id="save-profile">Save</button>
<script nonce="RESPONSE_NONCE">
  document
    .getElementById("save-profile")
    .addEventListener("click", saveProfile);
</script>
~~~

URLs using the `javascript:` scheme are also a way of injecting code into navigation. Do not allow `javascript:` URLs in rich text content; validate schemes with a URL parser and allowlist. CSP can block the execution of certain `javascript:` URLs, but do not use CSP as a reason to allow dangerous URLs into stored data.

If the application needs event behavior, place the logic in managed scripts rather than storing code in user-controlled HTML.

## 10. `strict-dynamic` and the Script Trust Model

CSP has the `strict-dynamic` source keyword. In supporting browsers, when a policy uses a matching nonce or hash, `strict-dynamic` can allow an already trusted script to create additional script elements and changes how host sources are handled.

This is useful for applications with a loader/bootstrap that needs to load scripts dynamically, but it also changes the trust model: a script with a trusted nonce can become a source of authorization for the scripts it creates.

Use `strict-dynamic` only when:

- There is a clear reason for needing a dynamic script loader.
- The bootstrap script has been reviewed and does not pass user-controlled URLs into the script loader.
- There is allowlist validation for loaded modules/chunks.
- Behavior has been tested in target browsers along with fallbacks for older browsers.
- You understand that host allowlists may be ignored or interpreted differently when `strict-dynamic` is supported.

Do not add `strict-dynamic` just because an online CSP example includes that directive. If the application loads known static scripts, nonces/hashes and a narrow source list can be easier to control.

## 11. Restricting External Script Sources

If the application needs to load external scripts, allow only the hosts that are genuinely required. Avoid:

- Overly broad wildcard domains.
- The `https:` scheme source for all hosts unless clearly required.
- Domains containing user-uploaded content.
- Hosts with JSONP or endpoints returning dynamic JavaScript.
- CDNs or subdomains with overly broad write permissions.
- Redirect endpoints that can forward to hosts outside the allowlist.
- Script hosts without versioning and integrity controls.

`'self'` only means same origin. If the application serves uploaded HTML files or user-controlled JavaScript on the same origin, `'self'` may allow dangerous content to be loaded. Isolating uploaded content to a separate origin without application cookies is an important control.

When using a CDN, consider Subresource Integrity for static assets so the browser verifies that downloaded content matches the expected hash. CSP restricts the source; SRI verifies the bytes of a specific resource. The two mechanisms complement each other.

## 12. Controlling Other Resource Sinks

CSP is not only about `script-src`. Other directives help reduce certain external content loading paths or unintended navigation.

- `img-src` restricts image sources.
- `style-src` restricts stylesheets and certain inline styles.
- `font-src` restricts font sources.
- `connect-src` restricts connections from scripts such as fetch, XHR, and WebSocket.
- `media-src` restricts audio/video.
- `object-src 'none'` eliminates plugin content.
- `base-uri 'none'` or a narrow source prevents the `base` element from altering relative URL resolution.
- `form-action` restricts form submission targets.
- `frame-src` restricts frames loaded by the page.
- `frame-ancestors` restricts who may embed the page.
- `worker-src` restricts worker sources.
- `manifest-src` restricts web app manifest sources.

Each directive should match real functionality. If adding an API host to `connect-src`, verify the exact hostname, port, and scheme. Do not use `connect-src *` just so the application can call any endpoint.

CSP does not replace URL validation. If user data controls the URL of an image or form, validate the URL against business policy before rendering. CSP is an additional browser-side restriction, not an application URL parser.

## 13. Trusted Types for DOM XSS

Trusted Types is a browser mechanism that helps control passing strings into certain dangerous DOM injection sinks, such as `innerHTML`. When supported by the browser and required by CSP, the application must use a defined policy to create trusted values for protected sinks.

Common directive:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
~~~

Conceptual example:

~~~javascript
const appHtmlPolicy = trustedTypes.createPolicy("app-html", {
  createHTML(input) {
    return sanitizeWithApprovedLibrary(input);
  }
});

container.innerHTML = appHtmlPolicy.createHTML(untrustedRichText);
~~~

This is an illustration. A policy that creates `TrustedHTML` must use a reviewed sanitizer; do not return the input unchanged. Do not create a default policy that returns every input string as trusted, as that defeats the protection.

Trusted Types can reduce certain DOM XSS bugs by forcing code to go through a managed policy. It does not replace sanitizers, output encoding, URL validation, or CSP script policies. Check browser support and roll out per application before enabling enforcement.

## 14. Report-Only Before Enforcement

A strict policy can block legitimate scripts or resources that the development team was unaware of. Deploying enforcement directly across the entire application can break login, checkout, analytics, or UI functionality.

CSP provides a reporting mode:

~~~http
Content-Security-Policy-Report-Only: default-src 'none'; script-src 'nonce-{RANDOM_PER_RESPONSE}'; object-src 'none'; base-uri 'none'
~~~

Report-Only lets the browser evaluate the policy and send violation reports without blocking behavior. It is useful for discovering missing legitimate resource sources and inline scripts that have not yet been migrated.

Workflow:

1. Build an initial policy from a resource inventory.
2. Send the policy in Report-Only mode.
3. Collect violations across key routes and browsers.
4. Triage violations: legitimate resources, legacy code, misconfigurations, or injected content.
5. Fix the application and narrow the policy; do not add wildcards to silence warnings.
6. Run functional and XSS regression tests.
7. Switch to `Content-Security-Policy` enforcement.
8. Monitor post-rollout violations and adjust with review.

Report-Only is not a protective mode; it is observation only. Once the policy is confirmed accurate, send the `Content-Security-Policy` header for browser enforcement.

### Reporting Endpoint

You can configure `report-to` with `Reporting-Endpoints`, or `report-uri` for environments/browsers still using the older mechanism. Support varies by browser and version; verify your deployment matrix.

CSP violation reports are untrusted input data. The receiving endpoint must enforce size, rate, schema, and retention limits; do not render reports as HTML and do not write raw reports into unescaped logs. Reports may contain URLs, directives, blocked URIs, or sensitive information; redact before storing or forwarding when necessary.

Do not treat every report as definitive proof of an attack. Browser extensions, browser features, application misconfigurations, or legitimate content blocked by the policy can generate reports. Triage and correlate with requests/routes before drawing conclusions.

## 15. Policy Rollout for Multi-Route Applications

An application may have multiple page types: public pages, admin, upload preview, checkout, embedded widgets, and legacy pages. A single global policy may be too broad for some routes or too strict for others.

Recommendations:

- Inventory scripts, styles, images, fonts, APIs, and frames per route.
- Identify routes that handle user content or HTML uploads.
- Use separate policies when the threat model or functionality differs significantly.
- Ensure every response has the expected CSP header.
- Prevent downstream middleware from overwriting a policy set by upstream middleware.
- Verify that reverse proxies/CDNs do not unexpectedly strip or duplicate headers.
- Review policies for error pages, login pages, and redirect responses.
- Keep strict policies for pages with sessions and sensitive data.

Multiple enforced CSP headers on the same response do not create a more permissive policy by merging sources. The browser applies each policy; behavior must satisfy all sent policies. Therefore, duplicate headers can block more on a page than intended. Inspect the final response on the wire rather than only checking application configuration.

If a route serves uploaded HTML content, do not rely on the main page's CSP to protect files served as standalone documents. Serve raw files as attachments or on a separate origin; configure a dedicated policy for the preview origin if needed.

## 16. Common Mistakes That Weaken CSP

| Mistake | Why It Is Dangerous | Remediation |
|---|---|---|
| Adding `unsafe-inline` to stop errors | Allows many inline scripts/handlers | Switch to nonce/hash and `addEventListener` |
| Adding `unsafe-eval` for a legacy library | Allows string-to-code evaluation | Replace or upgrade the dependency |
| Using wildcards for script sources | Trusts too many hosts | Allowlist specific hosts or use nonce/hash |
| Using only `default-src 'self'` | Does not explicitly control `base-uri`, `form-action`, `frame-ancestors` | Declare separate directives |
| Allowing an entire CDN | The CDN or path may host untrusted scripts | Restrict host/path, use SRI, and manage assets |
| Allowing `'self'` while same origin serves HTML uploads | Uploaded content can become a same-origin script source | Separate origins or serve as attachment |
| Reusing nonces | Increases chance of nonce exposure/prediction or response mismatch | New nonce per response |
| Enabling only Report-Only | Provides no blocking behavior | Transition to enforcement after rollout |
| Ignoring reports due to high volume | May miss policy bugs or XSS | Triage, rate limit, and improve the policy |
| Trusting CSP instead of a sanitizer | Dangerous markup is still stored/rendered | Keep validation, sanitization, and encoding |
| Rendering report payloads as HTML | Can create XSS in dashboards | Render as text and encode for the sink |

## 17. Testing CSP in Browsers

CSP must be tested in real browsers or browser automation. Checking header strings in unit tests is insufficient because the browser is where policy enforcement happens.

Test categories:

| Category | How to Test | Expected Result |
|---|---|---|
| Header presence | Inspect response headers on main routes | CSP has the correct policy, not overwritten by proxies |
| Nonce | Compare header nonce with script tags | Matches within the same response, changes on the next response |
| Inline script | Page contains inline script without nonce/hash | Browser blocks it and logs a violation |
| Approved script | Script has a valid nonce/hash | Allowed to run |
| Event handler | Element has an inline handler | Not executed |
| `javascript:` URL | Disallowed URL scheme | Not executed under the policy |
| External script | Host outside the allowlist | Blocked by the browser |
| `connect-src` | Call a disallowed API | Browser blocks the connection |
| `frame-ancestors` | Attempt to embed page from a disallowed origin | Browser refuses framing |
| `form-action` | Form submits to an external origin | Blocked by the browser |
| `base-uri` | Insert a disallowed `base` element | Browser rejects the base change |
| Trusted Types | Assign a string to a protected sink | Browser throws an error when enforcement is active |
| Report-Only | Trigger a violation in tests | Report is sent, behavior still proceeds |
| Enforce | Same violation after enabling enforcement | Behavior is blocked |
| Cache | Check response cache hits/misses | Nonce in header and HTML always match |

### Testing Nonces in Responses

Tests must confirm that the nonce is generated on the server per response, and that the header and script elements use the same value. Send multiple independent requests to verify that nonces are not unintentionally reused. Also verify that HTML caching does not serve one response's body with another response's CSP header.

### Testing Violations

Use a dedicated test page in staging to trigger behaviors blocked by the policy. Confirm that the browser console and reporting endpoint record the appropriate directive, route, and violation type. Do not run test XSS payloads in production or on pages with real user data.

### Testing Browser Compatibility

Newer CSP directives may not be supported uniformly. Test across the browsers and versions your product commits to supporting. For older browsers, clearly define the fallback policy and residual risks; do not broaden the global policy just to accommodate an end-of-life client.

## 18. Observability and Operations

Monitor these metrics:

- CSP violation counts by directive, route, and browser family.
- Percentage of requests receiving the CSP header.
- Percentage of scripts authorized by nonce/hash.
- Violations from external hosts and dependencies.
- Number of reports dropped due to schema/size/rate limits.
- Policy changes across deployment versions.
- Functional errors after enabling enforcement.

Do not include full URLs with queries or tokens in dashboards unnecessarily. Do not store nonces or sensitive data in reports. Bound cardinality by route template and directive; do not use raw URLs or user IDs as unbounded metric labels.

When a new violation appears, determine whether it is a legitimate resource. If legitimate, add the exact source or migrate the code to nonce/hash; if illegitimate, keep the policy and investigate. Never automatically add a source host just because reports show a URL was blocked.

## 19. Implementation Checklist

- [ ] CSP is sent via HTTP response header on pages requiring protection.
- [ ] Policy starts from `default-src 'none'` or an appropriate narrow baseline.
- [ ] `script-src` uses nonce/hash or controlled static sources.
- [ ] Nonce is generated via CSPRNG, fresh per response, and matches between header and body.
- [ ] Hashes are generated from exact script artifacts and updated during builds.
- [ ] Inline event handlers are blocked; code uses `addEventListener`.
- [ ] `unsafe-inline` and `unsafe-eval` are not enabled without reviewed exceptions.
- [ ] `object-src`, `base-uri`, `form-action`, and `frame-ancestors` are explicitly declared.
- [ ] `img-src`, `style-src`, `font-src`, `connect-src`, and other fetch directives match actual needs.
- [ ] Wildcards or hosts containing user content are not used as trusted script sources.
- [ ] HTML uploads are not served on the same origin as application sessions.
- [ ] `strict-dynamic` is enabled only when trust propagation is understood and tested.
- [ ] Trusted Types is considered for DOM XSS if supported by target browsers/frameworks.
- [ ] Report-Only is used for inventory and rollout, followed by transition to enforcement.
- [ ] Reporting endpoint enforces size/rate limits, validates schema, and treats reports as untrusted input.
- [ ] Cache/CDN keeps headers and nonces in HTML synchronized.
- [ ] Browser tests cover inline scripts, event handlers, external sources, frames, forms, and connections.
- [ ] Violations are monitored post-deployment; policy is not relaxed automatically.
- [ ] Output encoding, sanitization, and input validation remain independently enforced.

CSP reduces the impact of certain XSS vulnerabilities by ensuring the browser only executes scripts and loads resources according to a server-defined policy. A strict policy typically relies on nonces or hashes, blocks inline handlers, restricts script sources, and explicitly declares critical directives. Roll out Report-Only to discover legitimate violations, fix the application, and then enable enforcement with continuous monitoring. CSP is a supplementary defensive layer; input validation, sanitization, and context-aware output encoding remain the foundation for preventing XSS at the root.
