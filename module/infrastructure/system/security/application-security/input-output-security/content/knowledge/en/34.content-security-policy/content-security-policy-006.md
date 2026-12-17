# CSP Does Not Replace Output Encoding

## Objective

Content Security Policy (CSP) is a browser-enforced protective layer that allows an application to restrict the sources and ways certain types of content are loaded or executed. A strict CSP can reduce the impact of many cross-site scripting (XSS) bugs, yet it does not turn untrusted data into safe HTML, JavaScript, CSS, or URLs.

Output encoding handles data right where it is placed into a specific output context. CSP governs certain behaviors the browser is allowed to perform after parsing the response. The two mechanisms protect at different layers and complement each other.

After this lesson, you will be able to:

- Explain why CSP does not replace context-aware output encoding.
- Choose safe encoding or APIs for HTML text, attribute, JavaScript, URL, and CSS contexts.
- Use HTML sanitization when the product intentionally permits a subset of markup.
- Design a strict CSP policy using nonces or hashes.
- Recognize CSP limitations, common directives, and configurations that weaken a policy.
- Test both output sinks and CSP in real browsers.

## 1. Two Defensive Layers Solve Two Different Problems

Suppose an application displays a user-entered username. If the application concatenates that name into HTML without encoding, the string can be parsed by the browser as markup or attributes. This is an output-handling bug at the sink.

CSP can block certain ways of executing scripts or loading resources, yet the browser still has to parse the HTML before applying many execution policies. Injected markup can alter page layout, create fake links, change forms, obscure content, load resources, or interact with legitimate scripts. An overly broad or misconfigured policy can even allow the payload to execute.

| Mechanism | Where It Protects | Purpose |
| --- | --- | --- |
| Input validation | When receiving data | Restrict types, lengths, ranges, and business rules |
| Canonicalization | Before checking or comparing | Normalize representations to prevent differing interpretations |
| Output encoding | At the output sink | Keep data as data in the exact target context |
| HTML sanitization | Before passing rich HTML into a sink | Retain only markup, attributes, and URLs in an allowlist |
| CSP | In the browser when processing content | Restrict allowed scripts, styles, frames, connections, and resources |
| Trusted Types | At certain DOM sinks | Control the source creating values passed into dangerous sinks |

No mechanism in the table completely replaces the others. For instance, validating a username's length does not prevent XSS if the name is still concatenated into HTML; nor does CSP make that string concatenation safe.

## 2. Output Encoding Protects Data in the Right Context

Output encoding converts syntactically meaningful characters in the target context into a representation that the parser treats as data. Encoding must match where the value is inserted. An HTML-encoded string is not automatically safe when placed into JavaScript, CSS, or a URL.

### 2.1. HTML Text Context

When displaying data as plain text between tags, use a template engine with auto-escaping or a text-setting API:

~~~javascript
const name = untrustedName;
document.querySelector("#display-name").textContent = name;
~~~

If using HTML templates, choose the framework's default escaping mechanism. Never use raw HTML helpers for user data.

### 2.2. HTML Attribute Context

Do not concatenate untrusted data into attribute strings. Use a template engine with attribute escaping and place data only in appropriate attributes. For URL attributes such as `href` or `src`, HTML attribute encoding alone is insufficient: parse the URL and check the scheme and host against policy first.

~~~javascript
const link = document.createElement("a");
link.textContent = "Open document";
link.href = validateAllowedHttpsUrl(untrustedUrl);
container.append(link);
~~~

Never assign user data to event handler attributes such as `onclick`, `onerror`, or `onload`. Use `addEventListener` with static code functions.

### 2.3. JavaScript Context

Avoid embedding untrusted data directly into JavaScript source, inline scripts, or event handlers. HTML escaping is not JavaScript string encoding. When passing data from server to client, use a standard JSON serializer or a dedicated JSON endpoint and parse the data strictly as data.

~~~javascript
const response = await fetch("/api/profile");
const profile = await response.json();
document.querySelector("#display-name").textContent = profile.displayName;
~~~

Do not use `eval`, the `Function` constructor, or `setTimeout` with data strings. Do not construct script source by concatenating request data.

### 2.4. URL Context

URLs must be parsed and checked for scheme, host, port, path, or origin according to intent. Then encode individual URL components per URL rules when building query or path segments. URL encoding does not replace destination allowlisting and does not make dangerous schemes safe.

For example, if a feature only allows HTTPS links to documentation on a specific host, use a URL parser, verify protocol and hostname, and then use the normalized URL. Do not validate via substring searches such as `contains("trusted.example")`.

### 2.5. CSS Context

Do not insert untrusted data into CSS source, `style` attributes, or selectors via string concatenation. Prefer fixed classes, enums, or validated typed values. If a feature genuinely requires custom CSS, a dedicated CSS parser and policy are needed; CSP is not a CSS sanitizer.

## 3. When HTML Sanitization Is Needed

Output encoding is appropriate when content only needs to be displayed as plain text. If the product allows users to enter rich text containing paragraphs, bold formatting, lists, or links, the application needs a maintained HTML sanitizer configured with a minimal allowlist.

A sanitizer parses HTML and strips or transforms elements, attributes, and URLs outside the policy. For example, a policy might allow `p`, `strong`, `em`, `ul`, `ol`, `li`, and `a` with safe `href` values, while stripping `script`, event handlers, arbitrary `style`, `iframe`, `object`, and `SVG` if there is no use case.

Never use regular expressions to build an HTML sanitizer. Never sanitize and then concatenate additional HTML or attributes from untrusted data. Complete Markdown rendering, linkification, and all transformations before the final sanitization pass; then pass the result into the designated HTML sink.

CSP does not replace a sanitizer. If an unintended tag or attribute survives, CSP may block some behavior, yet it does not guarantee removing that construct, cannot prevent all redirections or UI spoofing, and cannot fix malformed data at the source.

## 4. CSP Is a Supplementary Defensive Layer

CSP is sent by the server via the `Content-Security-Policy` response header. The browser applies directives to govern which content types or actions are permitted. A policy can restrict:

- Which scripts execute.
- Which styles load or apply.
- Sources for images, fonts, media, and other resources.
- Connections from the page to APIs or WebSockets.
- Content embedded via frames.
- Form submissions and certain navigation behaviors.
- Certain DOM sinks via Trusted Types in supporting browsers.

CSP helps reduce impact if an application still contains an injection flaw. However, CSP does not guarantee every payload is blocked. A policy can allow a source by mistake, be bypassed via legitimate scripts, be weakened by leaked nonces/hashes, or fail to cover the behavior needing protection.

Therefore, the primary goal is to prevent data from becoming syntax in the first place via output encoding or sanitization. CSP is an added layer to limit consequences if another point still fails.

## 5. Strict CSP Policy Example

A strict CSP typically uses a per-response random nonce or hashes for static inline scripts. Illustrative example:

~~~http
Content-Security-Policy: default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; script-src 'nonce-{RANDOM_PER_RESPONSE}' 'strict-dynamic'; style-src 'self'; img-src 'self' https://images.example.com; connect-src 'self' https://api.example.com; form-action 'self'; upgrade-insecure-requests
~~~

This is a directional example, not a policy to copy verbatim for every application. Replace the nonce placeholder with a fresh cryptographically random value for each HTML response, never reuse a static nonce, and never expose the nonce in user-controlled data.

Directives in the example:

| Directive | Meaning |
| --- | --- |
| `default-src 'self'` | Default value for several resource types when no specific directive is present |
| `base-uri 'self'` | Restricts the base URL of the `base` element |
| `object-src 'none'` | Blocks object/embed/plugin content |
| `frame-ancestors 'none'` | Prevents the page from being embedded in a frame |
| `script-src` nonce and `strict-dynamic` | Allows only scripts matching the nonce mechanism and dynamically loaded trust propagation as supported by the browser |
| `style-src 'self'` | Allows stylesheets only from the same origin under this policy |
| `img-src` | Restricts image sources |
| `connect-src` | Restricts fetch, XHR, WebSocket, and corresponding connections |
| `form-action 'self'` | Restricts where forms can be submitted |
| `upgrade-insecure-requests` | Instructs the browser to upgrade eligible insecure resource URLs to HTTPS |

Specific directives must be selected to fit the architecture. Applications may need `font-src`, `media-src`, `worker-src`, `manifest-src`, or `frame-src`. Do not add broad sources just to clear Console errors; identify the actually needed resource and add only that exact source.

## 6. Nonces and Hashes Are Not Output Encoding

### 6.1. Nonce

A nonce is a random token generated for an HTML response and placed in both the CSP header and valid script tags. Example:

~~~http
Content-Security-Policy: script-src 'nonce-AbCdEf...'
~~~

~~~html
<script nonce="AbCdEf...">
  initializeApplication();
</script>
~~~

A nonce must:

- Be generated by a cryptographic random number generator.
- Differ across HTML responses by design.
- Be unpredictable and never derived from user data.
- Be attached only to genuinely trusted scripts/styles.
- Not be written to public logs or exposed unnecessarily.

A nonce permits the browser to execute a validly marked script. It does not encode data inserted inside the script's body. If an application embeds user strings inside a nonce-carrying script, the script is still allowed to run and may execute the injected data as code.

### 6.2. Hash

A hash permits inline scripts or styles with fixed content when the content's hash matches the policy value. Whenever the content changes, the hash must be updated. Hashes suit static blocks, not legitimizing untrusted dynamic data.

Never generate hashes from user payloads to "allow" those scripts to run. A hash is solely a mechanism to identify approved content; it is neither a sanitizer nor an encoder.

## 7. CSP Configurations That Weaken Protection

Certain directives can make a policy broader than intended:

| Configuration | Issue |
| --- | --- |
| `script-src 'unsafe-inline'` | Allows many inline scripts/event handlers and reduces the benefit of nonces/hashes in browsers applying the corresponding rules |
| `script-src 'unsafe-eval'` | Allows string-to-code evaluation mechanisms such as `eval` in CSP-enforcing browsers |
| `script-src *` | Allows scripts from an overly broad set of sources |
| `script-src https:` | Can permit scripts from many uncontrolled HTTPS hosts |
| `data:` in `script-src` | Opens an unnecessary script source in many applications |
| `object-src *` | Allows plugin/object content from broad sources |
| `frame-ancestors *` | Does not restrict who can embed the page |
| `connect-src *` | Allows the page to connect to too many destinations |

Do not add `unsafe-inline` or `unsafe-eval` just to make the application run without evaluating the root cause. If a legacy framework needs inline scripts, consider migrating to nonces/hashes or changing how scripts initialize. If a temporary exception is unavoidable, document its scope, owner, and removal plan.

Broad host allowlists can also be dangerous. An allowed host might expose JSONP endpoints, user-controlled content, or mutable scripts. Host-allowlist CSP does not by itself prove that every script on that host is safe.

## 8. CSP Does Not Prevent All Forms of XSS or Injection

CSP can reduce script execution likelihood, yet it is not a fix for injection vulnerabilities. Situations CSP does not fully resolve include:

- HTML injection that alters content, forms, links, or layout even when scripts are blocked.
- Dangerous URL schemes or redirects outside application policy.
- Data passed into SQL, shells, logs, or file paths; CSP does not govern these sinks.
- Legitimate scripts reading data injected into the DOM and handling it unsafely.
- Scripts from an allowlisted host having abused endpoints or libraries.
- CSP configured too broadly, missing directives, or omitted on responses requiring protection.
- Payloads affecting browser features not covered by a specific policy.

For example, if an application displays a notice by concatenating raw HTML, CSP may block an inline event handler yet still leave forged markup or deceptive links. Output encoding via `textContent` directly solves the goal of displaying text.

## 9. Trusted Types Supplements DOM Sink Protection

Trusted Types can require dangerous DOM sinks, such as `innerHTML`, to accept only values created via a registered policy in supporting browsers. CSP provides the `require-trusted-types-for` directive to enable this control.

Example header:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-rich-html
~~~

Trusted Types helps locate and constrain paths passing strings into sinks, yet it does not clean content by itself. If a policy returns arbitrary strings without invoking a sanitizer, the application can still introduce XSS into the DOM under a type marked as trusted.

You should:

- Create clearly named policies and keep their count minimal.
- Permit policies to invoke only a maintained sanitizer with an appropriate allowlist.
- Never create a default policy just to convert every string into `TrustedHTML`.
- Use `textContent` and typed DOM APIs for plain text data.
- Test browser support and application fallbacks.

Trusted Types, sanitizers, output encoding, and CSP address different parts of the DOM boundary. Never use one mechanism to skip the others.

## 10. Sending CSP on the Right Responses and Checking Browsers

CSP must be applied to the actual HTML responses loaded by browsers. Setting the header at a reverse proxy or in the application can both work, provided all critical response paths are covered:

- Main pages and HTML routes.
- Login, error, and admin pages.
- Responses rendered by server-side frameworks.
- Subdomains or applications with distinct policies.
- Redirects and responses behind CDNs/gateways.

The effective CSP header is the one the browser actually receives. A configuration in source code does not prove the header reached the client; a gateway may overwrite or strip headers. Use DevTools Network to inspect response headers of HTML documents.

When multiple CSP policies are present, the browser applies all policies in a way that can become stricter; never assume a later policy overrides an earlier one. Avoid emitting conflicting headers without testing.

Meta elements can deliver part of CSP, yet they do not support all directives. For security-critical policies, prefer HTTP response headers and verify directives that cannot be set via meta tags.

## 11. Report-Only and Policy Rollout

`Content-Security-Policy-Report-Only` allows observing violations without blocking resources yet. This is a useful way to discover scripts, styles, fonts, APIs, or frames used by the application before enabling enforcement.

Example:

~~~http
Content-Security-Policy-Report-Only: default-src 'self'; object-src 'none'; base-uri 'self'; report-to csp-endpoint
Reporting-Endpoints: csp-endpoint="https://reports.example.com/csp"
~~~

Endpoint names and reporting syntax must be configured according to the browsers and standards the application supports. Some systems still use `report-uri` for compatibility; verify current support and do not rely on reports from a single browser alone.

Rollout process:

1. Inventory genuinely required resources and scripts.
2. Create a strict initial policy.
3. Enable Report-Only in test/staging environments and gather violations.
4. Triage genuine violations, user browser extensions, third-party content, and anomalous requests.
5. Update the application to use nonces/hashes or specific sources; do not blindly broaden the policy.
6. Switch to `Content-Security-Policy` enforcement.
7. Monitor reports, verify browser support, and review periodically.

Report-Only does not block payloads. Never treat zero reports as proof that no XSS exists or that CSP is sufficiently strict; browsers may not send reports, the reporting endpoint may be failing, or payloads may not trigger the monitored directives.

## 12. End-to-End Example: Fixing Bugs with Encoding and CSP

Suppose an application displays a profile name:

~~~javascript
// Unsafe: data becomes HTML source.
profileElement.innerHTML = "<h2>" + profile.displayName + "</h2>";
~~~

A nonce-based CSP may block certain injected inline scripts, yet the operation above remains a bug because data is parsed as HTML. Fix at the sink:

~~~javascript
const heading = document.createElement("h2");
heading.textContent = profile.displayName;
profileElement.replaceChildren(heading);
~~~

Next, configure CSP to permit only approved application scripts, such as using nonces for server-rendered scripts or hashes for static scripts. If another flaw remains in the application, CSP can reduce the chance of payload execution. Yet data must still be properly encoded or sanitized at every sink.

For permitted rich HTML, the proper flow is:

~~~text
Untrusted input
       |
       v
Validation and data constraints
       |
       v
Required transformations
       |
       v
HTML sanitizer with allowlist
       |
       v
Designated HTML sink
       |
       v
CSP restricts scripts/resources browser may execute/load
~~~

CSP operates at the browser layer and complements data handling. It does not replace validation, sanitization, or output encoding steps.

## 13. Testing Output Encoding Together with CSP

Tests must verify both output data and browser policy:

| Category | Case | Expected Result |
| --- | --- | --- |
| HTML text | Name with angle brackets and special characters | Displayed as text, creates no HTML nodes |
| Attribute | Data containing quotes | Does not break out of attribute or create new attributes |
| URL | Scheme or host outside allowlist | Rejected before assigning `href`/`src` |
| JavaScript | Data containing quotes or code-like content | Not concatenated into source; parsed as data |
| CSS | Value outside enum | Rejected; creates no arbitrary CSS source |
| Rich HTML | Tags, event handlers, and URLs outside allowlist | Stripped by sanitizer per policy |
| Post-sanitization | String concatenation or DOM mutation after sanitizing | No unchecked new content enters the sink |
| CSP header | Actual document response | Browser receives the exact policy on Network |
| Nonce | Two independent HTML responses | Random nonce matching between header and scripts of each response |
| Hash | Static inline script modified | Browser blocks when hash no longer matches policy |
| Inline handler | Disallowed event handler | Blocked by CSP; code must still remove the handler |
| Unsafe directives | Policy contains `unsafe-inline` or `unsafe-eval` | Caught by review and requires justified exception |
| Resource source | Script/font/API from host outside allowlist | Blocked by browser and violation recorded |
| Report-Only | Resource not yet allowed by policy | Report sent if supported; request not blocked by Report-Only |
| Trusted Types | String passed directly to `innerHTML` | Blocked on supporting browsers when policy requires trusted values |

Test in real browsers, not solely string unit tests. Open DevTools Console to observe CSP violations; use Network to inspect headers, nonces, and final responses. For XSS tests, confirm the final DOM contains no unlisted nodes/attributes and triggers no unexpected scripts or requests.

## 14. Implementation Review Checklist

- Is every piece of data encoded at the exact output context?
- Are `textContent` or template auto-escaping used for plain text?
- Is data ever concatenated into inline scripts, event handlers, or CSS sources?
- Are URLs parsed and scheme/host-allowlisted before assignment to `href`/`src`?
- Does rich HTML pass through a maintained sanitizer with a minimal allowlist?
- Are post-sanitization modifications or concatenations of untrusted data avoided?
- Is CSP sent via HTTP response headers on every important document?
- Does the policy use nonces/hashes instead of allowing arbitrary inline scripts?
- Is the nonce cryptographically random, fresh per response, and never leaked through untrusted data?
- Are `unsafe-eval`, `unsafe-inline`, and overly broad host allowlists avoided?
- Have `base-uri`, `object-src`, `frame-ancestors`, `form-action`, and `connect-src` been reviewed?
- Is Trusted Types used as a sink control with policies that genuinely sanitize?
- Was Report-Only used for rollout before transitioning to enforcement?
- Are final headers and the resulting DOM verified in real browsers?

CSP does not replace output encoding because CSP only restricts certain actions a browser is permitted to perform; it does not keep data as data at each output sink. Encode according to context or sanitize HTML using an allowlist before rendering, then use a strict CSP policy as a supplementary defensive layer to limit impact if an injection bug still remains.
