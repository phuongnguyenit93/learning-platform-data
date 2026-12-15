# HTML response

## Lesson Objectives

After this lesson, you will be able to explain HTML responses as part of the browser attack surface, identify data and functionality injected into a page, distinguish output contexts requiring different encoding, and evaluate risks of XSS, HTML injection, data leakage, misconfigured caching, and insecure header configuration. You will also know how to review templates and response headers, apply CSP and browser protections, test security within an approved scope, and monitor post-release changes.

## 1. What Is an HTML Response?

An **HTML response** is the HTML content returned by a server or rendering layer to a browser to construct a page. A response can contain HTML structure, text, attributes, forms, links, metadata, scripts, styles, application bootstrap data, and references to other resources.

An HTML response typically consists of:

- **Document structure:** `doctype`, `html`, `head`, `body`, and UI elements.
- **Text content:** page content, messages, usernames, product data, or search results.
- **Attributes:** `href`, `src`, `value`, `data-*`, `title`, `class`, `style`, and other attributes.
- **Forms:** input fields, hidden inputs, action URLs, and anti-CSRF information.
- **Metadata:** title, description, canonical URL, Open Graph, and other meta tags.
- **Executable content:** inline scripts, modules, event handlers, or application initialization code.
- **Embedded state:** initial data serialized into the page for client-side frameworks to hydrate the application.
- **Resource references:** CSS, JavaScript, fonts, images, iframes, and external resources.

An HTML response does not merely display data. The browser parses the content according to its own syntax rules and can execute scripts, navigate, submit forms, load resources, or store data in cache. An untrusted value placed in the wrong context can turn into HTML or executable code.

The HTML response is therefore the boundary between application data and the browser parser. All dynamic data inserted into the response must be handled according to its exact context, and protective policies must be applied consistently across all routes and page types.

## 2. HTML Generation and Delivery Flow

A page can be generated in several ways: server-side rendering (SSR), static generation, client-side rendering (CSR), or a combination of SSR with hydration. Regardless of the rendering approach, the browser still receives HTML or an equivalent document that must be handled safely.

```mermaid
flowchart TD
    A[Request from browser] --> B[Router / controller]
    B --> C[Authentication and authorization]
    C --> D[Load data and view model]
    D --> E[Template / rendering engine]
    E --> F[HTML response]
    F --> G[Response headers and cache policy]
    G --> H[Browser HTML parser]
    H --> I[DOM and CSSOM]
    I --> J[Script, form, and resource loading]
    J --> K[Client-side behavior]
```

Points to review:

- Is the data fetched from a database, API, user, tenant, URL, or external system?
- Is access control checked before data is placed into the view model?
- Does the template engine automatically escape according to context?
- Are there any sections that render raw HTML or disable auto-escaping?
- How are inline scripts and bootstrap data serialized?
- Do response headers have the correct content type, charset, CSP, and cache policy?
- Can a CDN, reverse proxy, or service worker cache and redistribute the response to other users?
- Do error routes, redirects, login pages, and admin pages share the same security baseline?

A page can be safe during initial rendering yet become unsafe when JavaScript reads a query parameter and updates the DOM. Therefore, a review must inspect both the initial response and client-side behavior after the page loads.

## 3. Classifying Data Injected into HTML

Before evaluating how content is rendered, identify the source and trust level of the data.

| Data source | Example | Questions to verify |
|---|---|---|
| System data | Product name, order status | Is it filtered by permissions and tenant? |
| User data | Display name, comments, address | Can it contain special characters or HTML? |
| Query/path parameters | Search keywords, return URL | Are they validated and contextually encoded? |
| Third-party data | Integrated content, profile from IdP | Can the source be modified or contain markup? |
| Tenant configuration | Logo, colors, support URL | Are schemes, URLs, and content types restricted? |
| Client bootstrap data | User profile, feature flags, API state | Does it contain secrets or over-privileged data? |
| Error messages | Validation messages, exception details | Do they disclose stack traces or internal data? |

Data should not be considered trusted just because it is stored in a database. Data may have been entered by a user, synced from a partner, or generated from a compromised source. When data traverses multiple systems, maintain provenance information and apply safe handling at the point of HTML output.

## 4. Context-Aware Output Encoding

**Output encoding** converts special characters into a form that the browser interprets as data in a specific context. The goal is to preserve content meaning without allowing data to become HTML syntax, attributes, URLs, CSS, or JavaScript.

There is no single escape function suitable for every location. Handling depends on where the value is inserted.

| Context | Example | Handling approach |
|---|---|---|
| HTML text node | `<p>username</p>` | HTML text encoding or template auto-escape |
| HTML attribute | `<input value="...">` | Attribute encoding and always quote the value |
| URL attribute | `<a href="...">` | Parse and allowlist scheme/host, then attribute-encode |
| JavaScript string | Inline script containing data | Avoid direct insertion; use a safe serializer or separate JSON data |
| CSS value | Dynamic value in style | Avoid concatenating CSS; use a property/value allowlist |
| Rich HTML | Content allowing formatting | Maintained HTML sanitizer with an explicit allowlist |

### 4.1. HTML Text Context

When displaying data such as names, titles, or messages, use template auto-escaping or text-setting APIs. Characters such as angle brackets and ampersands must be represented so that the parser treats them as text.

Safe example in JavaScript:

```javascript
const heading = document.querySelector("#welcome");
heading.textContent = userDisplayName;
```

`textContent` sets the content as text. If `innerHTML` is used, the browser parses the string as markup; use it only when the content comes from a trusted source or has been properly sanitized.

### 4.2. HTML Attribute Context

Dynamic values inside attributes must be attribute-encoded and placed inside quotes. Do not concatenate strings directly to build attributes or attribute names. Avoid letting users control event attributes such as `onclick`, `onerror`, or `onload`.

Values of URL attributes require an additional URL validation step. Attribute encoding does not prevent a dangerous scheme such as `javascript:` from being interpreted in attributes capable of navigating or loading content.

### 4.3. URL Context

When rendering `href`, `src`, `action`, or URLs in metadata, parse the URL using an appropriate library, verify the scheme and host as needed, and then encode it for placement into the attribute. Only allow necessary schemes, typically `https` and sometimes `http` for approved cases; reject `javascript:`, `data:`, or other schemes unless there is a separately evaluated requirement.

If the URL must point to an internal or partner domain, use an allowlist instead of only checking whether the string starts with a prefix. Handle relative URLs, protocol-relative URLs, Unicode hostnames, redirects, and encoding consistently.

### 4.4. JavaScript Context

Do not concatenate untrusted data directly into inline JavaScript code. Quotes, slashes, and newline characters can alter syntax; plain JSON strings also need to be embedded properly within an HTML script context.

Prefer placing data in a separate JSON response or using a proven serialization mechanism provided by the framework. If data must be embedded inside `<script>`, use a serializer that is safe for the HTML/JavaScript context, handle characters that can close the script tag, and avoid manual string concatenation.

### 4.5. CSS Context

Do not allow users to supply arbitrary CSS snippets and concatenate them into `style` or `<style>` without clear sandboxing and policy. For custom colors or dimensions, use format allowlists and map them to permitted properties. Avoid inserting arbitrary data into CSS URLs or expressions that could trigger unexpected resource loading.

## 5. Template Engines and Raw HTML

Modern template engines usually support auto-escaping, but behavior depends on the engine, syntax, and context. Some templates can disable escaping via filters or raw syntax. These locations require careful review.

Principles:

- Enable auto-escaping by default for HTML templates.
- Do not use `safe`, `raw`, `noescape`, or similar mechanisms on unsanitized data.
- Do not construct HTML by concatenating strings from input.
- Separate the view model from raw data and pass only required fields into templates.
- Do not let users control attribute names, tags, or HTML structure.
- Audit shared helpers, partials, and components because a single bug can affect many pages.
- Keep templates and sanitizers updated; review changes that disable escaping.

Auto-escaping does not always protect URL, JavaScript, CSS, or rich HTML contexts. Understand which contexts the template engine escapes and add validation for special locations.

### 5.1. Rich Text Content

Some products allow users to format articles or descriptions using HTML. In this case, escaping the entire content would break the feature; instead, an HTML sanitizer with an allowlist of tags, attributes, and URL schemes is required.

The sanitizer must strip scripts, event handlers, dangerous attributes or elements, disallowed URLs, and markup capable of creating an execution context. Do not use hand-written regex to clean HTML. Inspect the sanitizer configuration, library version, and how the application handles SVG, MathML, namespaces, and embedded content.

After sanitization, avoid modifying the HTML string by appending or concatenating unprocessed data. If content is stored long-term, it may need to be sanitized upon storage and/or upon rendering according to policy, along with a process to reprocess legacy data when the sanitizer or policy changes.

## 6. Cross-Site Scripting and HTML Injection

**Cross-site scripting (XSS)** occurs when untrusted data is placed into a script execution context in the browser. An attacker can cause scripts to run in the application's origin, thereby manipulating the DOM, making requests in the user's context, or reading data that scripts are permitted to access.

Common types:

- **Reflected XSS:** data from the request, typically a query or path parameter, is echoed immediately in the HTML without proper handling.
- **Stored XSS:** malicious data is stored in the system and later displayed to other users.
- **DOM-based XSS:** client-side JavaScript passes untrusted data into a DOM sink or code-execution API.

HTML injection can alter page structure or create spoofed links, forms, and content even without executing JavaScript. It can still assist phishing, local clickjacking, or tricking users into disclosing information.

### 6.1. Reflected XSS

For example, a search page displays the search keyword in the heading. If the server concatenates the keyword into HTML without context-appropriate encoding, request content can alter the page structure. The fix is to use template auto-escaping, identify the exact context, and avoid placing request values into raw HTML.

### 6.2. Stored XSS

Stored XSS commonly appears in comments, display names, product descriptions, tickets, support content, or configuration fields. Data can be entered in one feature but displayed across many different pages, so all rendering locations must be reviewed, not just input points.

Store data according to the business model rather than storing HTML concatenated from input. When rendering, encode according to context; if rich text is permitted, sanitize using a managed policy. Classify sanitized data by policy and version in case reprocessing is needed later.

### 6.3. DOM-Based XSS

DOM-based XSS can occur even when the initial HTML contains no dangerous data. Client scripts can read `location.search`, `location.hash`, `postMessage`, storage, or API responses and pass them into `innerHTML`, `document.write`, `insertAdjacentHTML`, `eval`, or similar APIs.

Audit the relationship between **sources** (data sources) and **sinks** (where data is interpreted). Prefer text APIs like `textContent`, safe properties, and rendering components with escaping. Where HTML is necessary, use a configured sanitizer and do not modify the result with unprocessed strings.

### 6.4. Why HttpOnly Cookies Do Not Solve XSS

`HttpOnly` prevents JavaScript from reading cookies via standard APIs, but an XSS script can still send requests from the authenticated page, read DOM content the user is authorized to view, or perform actions on their behalf. XSS prevention requires addressing data sources, output contexts, sanitizers, CSP, Trusted Types, and script dependencies.

## 7. Bootstrap Data and Hydration State

SSR applications often embed initial data into HTML so the client can hydrate the UI. Data may reside in JSON scripts, `data-*` attributes, hidden inputs, or state-holding tags.

Common risks:

- Embedding data belonging to another user or tenant due to missing backend authorization in queries.
- Placing access tokens, refresh tokens, API secrets, or internal credentials in HTML.
- Serializing strings in the wrong context, allowing data to break out of the script tag.
- Sending excessive data fields by passing a full database object directly as the view model.
- Exposing internal feature flags, admin endpoints, or unnecessary deployment information.

Serialize only the data the client actually needs. Build view models with a field allowlist, enforce authorization before rendering, and use a safe serializer. Do not treat hidden inputs or `data-*` as secrets; users can view and modify them.

If the client requires an access token, evaluate the token storage architecture and scope separately; do not embed credentials into HTML simply for hydration convenience. Prefer HttpOnly cookies or mechanisms suited to the authentication model.

## 8. Response Headers and Browser Protection Policies

HTTP response headers instruct the browser to enforce security restrictions. Headers must be configured consistently across the application, reverse proxy, or CDN and verified on actual responses.

| Header | Purpose | Notes |
|---|---|---|
| `Content-Type` | Specifies content type and charset | HTML needs `text/html` and an appropriate charset; avoid unintended content sniffing |
| `Content-Security-Policy` | Restricts sources for scripts, styles, frames, and resource types | Should deploy nonce/hash-based policies and monitor reports |
| `X-Content-Type-Options: nosniff` | Prevents certain types of MIME sniffing | Requires returning the correct content type for each resource |
| `Referrer-Policy` | Controls referrer information sent | Choose a policy that reduces exposure of sensitive URLs and queries |
| `Strict-Transport-Security` | Requires the browser to use HTTPS for the domain | Enable only when HTTPS is ready across the applicable scope |
| `frame-ancestors` in CSP | Restricts sites allowed to embed the page | Used to mitigate clickjacking; consider legitimate embedding needs |
| `X-Frame-Options` | Legacy compatibility mechanism for framing restrictions | CSP `frame-ancestors` is the modern option |
| `Permissions-Policy` | Restricts certain browser APIs | Only allow features the application genuinely needs |

No single header set fits every application. Routes, resources, and integration flows must be identified. For example, a page legitimately embedded in a partner portal may require a `frame-ancestors` allowlist; admin pages typically do not need to allow embedding.

### 8.1. Content-Type and Charset

HTML pages must return the proper `Content-Type: text/html; charset=utf-8` or an appropriate charset. If the server returns an inaccurate content type, the browser may interpret content unexpectedly. Do not rely on browser sniffing to determine the response type.

For endpoints returning JSON, use `application/json` instead of `text/html`. Do not return JSON containing sensitive data as HTML merely to reuse the same template. Check error responses and redirects as well, since they may pass through different middleware.

### 8.2. Referrer and Sensitive URLs

The referrer can contain the path or query parameters of the source page. If URLs contain reset tokens, invitation tokens, or sensitive data, avoid placing credentials in URLs and configure an appropriate Referrer-Policy. A referrer policy does not replace secure token design.

## 9. Content Security Policy (CSP)

CSP is a defense layer that restricts the sources from which the browser is allowed to load and execute scripts, styles, frames, images, and other resources. A strong CSP can reduce the impact of certain injection bugs, but it does not replace output encoding or authorization.

Common directives:

- `default-src`: default source for certain resource types.
- `script-src`: allowed script sources.
- `style-src`: allowed stylesheet and style sources.
- `img-src`, `font-src`, `connect-src`: sources for images, fonts, and connections.
- `frame-src` and `frame-ancestors`: control loaded frames and sites allowed to embed the page.
- `object-src`: typically set to `none` if plugin objects are not needed.
- `base-uri`: restricts the `base` element, which can alter relative URL resolution.
- `form-action`: restricts form submission targets.
- `upgrade-insecure-requests`: helps upgrade insecure resource requests to HTTPS in appropriate cases.

Illustrative policy example:

```http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'; script-src 'self' 'nonce-{per-response-random}'; connect-src 'self' https://api.example.com; img-src 'self' data:; style-src 'self'
```

This is a directional example, not a policy to copy verbatim. The application must inventory actual resource sources, integrations, fonts, analytics, payment widgets, and embedding requirements. Nonces must be randomly generated per appropriate response, bound properly to permitted scripts, and not statically reused.

### 9.1. Nonces and Hashes

A nonce allows a specific inline script to execute when the value on the script tag matches the response policy. Nonces must be unpredictable, not reused across responses, and not leaked in ways that defeat the control. If a response can be cached and redistributed, ensure the nonce and CSP header still match the HTML content.

A hash allows fixed-content scripts to execute when the content matches the hash in the policy. When a script changes, the hash must be updated during the build and release process. Do not use hashes for dynamic scripts that change per user.

### 9.2. Avoiding Overly Broad Policies

Sources like `*`, `unsafe-inline`, and `unsafe-eval` can weaken CSP. Some legacy applications need transition time; report-only mode can be deployed first to collect violations, eliminate inline handlers, and migrate to nonces/hashes. Reports must be filtered and protected to avoid creating an unwanted data exfiltration channel or spam vector.

## 10. Trusted Types and DOM Sinks

Trusted Types is a browser mechanism that restricts passing arbitrary strings into certain sensitive DOM sinks, especially APIs that can interpret HTML or scripts. When proper enforcement is enabled, the application must route values through a policy that produces values marked as trusted.

Trusted Types does not sanitize data on its own. Policies must use a maintained and properly configured sanitizer; if a policy accepts every string, the protection loses effect. Sinks must be inventoried, migrated incrementally, monitored for violations, and tested for framework compatibility.

APIs to review include `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval`, `Function`, and dynamic script loading paths. Prefer text APIs or safe DOM construction whenever possible.

## 11. Caching, CDNs, and Sensitive Data in HTML

HTML can contain usernames, account details, tenant data, CSRF tokens, dashboard content, or bootstrap data. If a response is improperly cached by a browser, proxy, or CDN, one user's data can be served to another user.

Classify pages:

- **Public cacheable:** public content, identical for all users, containing no session-specific data.
- **Private user-specific:** personalized pages or pages containing data of an authenticated user.
- **Sensitive/no-store:** pages containing particularly sensitive data, tokens, or content that must avoid cache storage.

Principles:

- Use `Cache-Control: no-store` for responses containing sensitive data that must avoid caching.
- Use `private` when a response is intended only for the client's private cache and must not be stored by shared caches.
- Do not rely on `Vary: Cookie` as the sole protection for personalized content.
- Configure appropriate CDN bypasses or cache keys for login pages and session-based content.
- Inspect service worker caches and offline mode.
- Do not place secrets in HTML, metadata, or hidden inputs.
- After logout, evaluate residual cache and sensitive data stored in the browser.

`no-cache` does not mean `no-store`: it permits storage but requires revalidation before reuse. Choose directives according to data requirements and desired cache behavior.

### 11.1. Cache Keys and Per-User Content

If a CDN caches HTML by URL without distinguishing session or tenant, one user's response may be returned to another. If personalized content must be cached, controlled cache keys and purge policies are required, though shared caching should generally be avoided for sensitive data.

Inspect redirects, error responses, fragments, and bootstrap endpoints as well. A main page with `no-store` can still leak data if a bootstrap API or fragment containing personal data is publicly cached.

## 12. HTML Forms, CSRF, and Sensitive Data

HTML forms typically submit data to processing endpoints. Review methods, actions, hidden fields, anti-CSRF tokens, autocomplete, and how the server verifies requests.

Points to review:

- State-changing forms should use an appropriate method, typically POST/PUT/PATCH/DELETE via API; do not use GET to modify data.
- If authenticating with cookies, assess CSRF and use tokens or controls suited to the architecture.
- Do not trust hidden inputs for roles, tenants, owners, prices, or permission states.
- The server must validate and authorize every submitted value.
- Use HTTPS for forms containing login credentials or sensitive data.
- Do not place passwords, tokens, or sensitive information in URLs.
- Use autocomplete contextually; do not arbitrarily disable password managers.
- Client-side validation only aids UX; the server must still validate independently.

Hidden inputs are not secrets, and users can modify them via Developer Tools. A CSRF token should also not be treated as authorization; it assists in verifying request origin within a specific model and must be bound to the session or appropriate mechanism.

## 13. HTML Comments, Metadata, and Hidden Data

Content not visible in the UI can still be read in the response source or DOM.

Examples:

- HTML comments containing internal notes, environment names, or debug information.
- Hidden inputs containing IDs, tenants, or business states.
- Meta tags containing tokens, endpoints, or data that should not be public.
- `data-*` attributes containing bootstrap data or feature flags.
- Links or forms not displayed visually that can still be invoked directly.
- JSON scripts containing fuller objects than the data rendered on screen.
- Stack traces, build paths, or library versions in error pages.

Do not place secrets in HTML comments or hidden elements. If the client needs an ID to send a request, the server must still verify the caller has permission on that object. If the client needs feature flags, send only publicly permitted flags and never use flags to replace access control.

## 14. Error Pages and Redirect Responses

Error pages are part of the HTML response surface and are frequently overlooked during reviews. Exceptions or upstream failures can expose stack traces, filesystem paths, queries, hostnames, framework versions, or request data.

In production:

- Return generic messages with a correlation ID to assist troubleshooting.
- Write technical details to protected logs with restricted access.
- Do not render exception messages directly into HTML if they might contain untrusted data.
- Do not leave debug toolbars or profilers publicly enabled.
- Apply the same security headers and appropriate cache policies to error pages.
- Check 404, 403, 500 pages, maintenance pages, and error pages from reverse proxies.

Redirects must validate destinations to avoid open redirects. If a redirect URL comes from a query or form, only allow relative routes or destinations in a defined allowlist. Do not reflect arbitrary URLs into `Location` or HTML links without validation.

## 15. Clickjacking and Framing

Clickjacking occurs when a page is embedded inside a frame on another site and users are tricked into interacting with the real UI while it is overlaid or placed in a misleading context.

CSP `frame-ancestors` specifies which origins are permitted to embed the page. If the application does not require embedding, `frame-ancestors 'none'` can be used; if required, allowlist only trusted origins. `X-Frame-Options` remains useful for compatibility with certain older clients, though its limitations must be understood.

Do not allow all origins simply because one internal portal needs to embed the page. Identify the exact portal and authentication flow; check login pages, transaction confirmation pages, and admin pages.

## 16. Controlled HTML Response Review Process

A review requires an explicit scope: domains, routes, environments, account types, test data, and operational limits. It can combine inspecting response source, DOM, headers, and template code in authorized repositories.

Reference process:

1. **Confirm scope:** list domains, routes, environments, and test accounts.
2. **Collect responses:** record status, headers, content type, cache directives, and HTML source for representative routes.
3. **Classify data:** identify dynamic fields, data sources, personal data, secrets, and tenant-specific content.
4. **Review contexts:** determine whether each value is placed in text, attribute, URL, JavaScript, CSS, or rich HTML.
5. **Review template/client code:** locate raw HTML, disabled auto-escaping, DOM sinks, inline scripts, and hydration data.
6. **Review headers:** inspect CSP, HSTS, MIME, referrer, framing, permissions, and cache policies.
7. **Check caching:** verify personalized responses are not served incorrectly by shared caches.
8. **Check forms/errors/redirects:** verify CSRF, hidden fields, error disclosure, and redirect destinations.
9. **Safe verification:** use harmless test strings, test accounts, and synthetic data; do not perform actions impacting real users.
10. **Record and retest:** link findings to routes, templates, response headers, owners, and post-remediation releases.

```mermaid
flowchart TD
    A[Scope and test accounts] --> B[Collect HTML responses]
    B --> C[Classify data and contexts]
    C --> D[Review templates and DOM sinks]
    D --> E[Review headers and cache]
    E --> F[Review forms, errors, and redirects]
    F --> G[Safe verification]
    G --> H[Findings, owners, and remediation]
    H --> I[Retest responses post-release]
```

Executable payloads do not need to be tested in production to prove a data reflection point. Verification can be performed using harmless markers, template review, and confirming encoders/sanitizers. If runtime XSS testing is needed, use a test environment and payloads without out-of-scope impact.

## 17. Recording Findings and Prioritizing Remediation

An HTML response finding should state the route, response type, data source, output context, relevant headers, test account, and evidence with sensitive data redacted.

| Finding | Potential impact | Remediation direction |
|---|---|---|
| User data rendered raw in text/attribute | XSS or HTML injection | Contextual encoding and template auto-escaping |
| Rich HTML not sanitized | Stored XSS | Sanitizer with allowlist, policy review, and legacy data reprocessing |
| Dynamic URL allows unsafe schemes | Unexpected script/navigation | Parse URL and allowlist scheme/host |
| Data serialized improperly into script | Script injection or data leakage | Safe serializer, reduce view model, and separate JSON |
| CSP overly broad or missing | Reduced script restriction | Nonce/hash CSP, report-only, and migration |
| Personalized HTML cached by shared CDN | Cross-user/tenant data leak | `private`/`no-store`, appropriate cache keys, and CDN bypass |
| Hidden field contains role or tenant | Client alters value and sends over-privileged requests | Compute permissions server-side, verify object/tenant |
| Error page exposes stack trace | Internal information disclosure | Generic error handling and protected logs |
| Page can be embedded unexpectedly | Clickjacking | CSP `frame-ancestors` and framing policy |
| Form lacks CSRF protection | Unintended state-changing requests | Appropriate CSRF controls and server-side checks |

Prioritize based on executability, accessible data, victim privileges, route reach, and response distribution. Stored XSS in an admin page or a page accessed by many privileged users generally has a broader impact than a display bug affecting only public content.

## 18. Example: Reviewing a Customer Profile Page

Suppose an SSR application returns a customer profile page with display name, address, order history, a CSRF token, and bootstrap data for a JavaScript application.

Review team findings:

| Component | Observation | Questions to verify |
|---|---|---|
| Display name | Placed into heading and title | Is auto-escaping active in both contexts? |
| Profile bio | Allows rich text | Is there an allowlist sanitizer and a legacy data reprocessing workflow? |
| Avatar URL | Updated by user | Are scheme and loading source validated? |
| Bootstrap JSON | Contains profile and order summary | Are there over-privileged fields or tokens? |
| CSRF token | Rendered in form | Is it bound properly to the session and excluded from shared caching? |
| Response cache | Personalized page | Are `private` or `no-store` and appropriate CDN bypasses configured? |
| CSP | Allows scripts from multiple sources | Are the sources necessary and can they migrate to nonce/hash? |

The team uses test accounts across two tenants and synthetic data. They verify that tenant A users do not receive tenant B bootstrap data, rich text is sanitized, avatar URLs only use permitted schemes, and responses are not shared-cached. After remediation, the team re-verifies the HTML response, DOM, headers, and CDN behavior using the same test account suite.

## 19. Monitoring Changes to HTML and Browser Surface

HTML responses evolve with templates, frameworks, components, data, feature flags, headers, and CDN configurations. These changes can open new output contexts or drop a protective layer.

Monitor:

- New templates or changes to where dynamic data is rendered.
- Raw HTML blocks, disabled auto-escaping, or sanitizer policy changes.
- Inline scripts, script sources, or new third-party resources.
- Changes to CSP, HSTS, Referrer-Policy, framing, and MIME headers.
- Personalized responses changing cache directives or CDN cache keys.
- New fields introduced into bootstrap state, hidden inputs, or metadata.
- New forms, action URLs, redirects, or CSRF flow modifications.
- Error pages or debug features enabled in production.
- Changes to sanitizers, frameworks, or template engines.

Template linting, dependency scanning, header checks, and response snapshot checks can be integrated into CI/CD. Snapshots should strip personal data and tokens, comparing structure, headers, and data fields rather than storing full sensitive responses. Intentional changes require an owner and review.

Metrics to track:

- Percentage of HTML routes with verified baseline headers.
- Number of raw HTML locations or DOM sinks without an owner/justification.
- Number of open XSS/HTML injection findings.
- Percentage of personalized pages with an appropriate cache policy.
- Number of third-party script sources and percentage with an owner.
- Percentage of templates using auto-escaping or a managed sanitizer.
- Number of CSP changes reviewed and CSP violations requiring action.
- Time from detecting an anomalous response change to verification.

## 20. Common Misconceptions

- **"Data stored in the database is trusted."** The data origin may be a user, partner, or compromised system; handle it at output.
- **"One escape function works everywhere."** Text, attribute, URL, JavaScript, and CSS require context-specific handling.
- **"HTML hidden fields cannot be modified."** Users can inspect and alter the DOM or requests; the server must verify permissions.
- **"HttpOnly eliminates XSS."** Scripts can still issue requests in the context of the logged-in session.
- **"CSP replaces output encoding."** CSP is a mitigation layer; data still needs proper encoding/sanitization.
- **"Disabling source maps is enough to protect client code."** Distributed code can still be downloaded and analyzed; do not embed secrets in HTML or bundles.
- **"no-cache means do not store."** `no-cache` permits storage but requires revalidation; `no-store` is what instructs caches not to store the response.
- **"Error pages are not an attack surface."** Error pages can expose stack traces, paths, versions, or request data.
- **"Sanitize once and then concatenate HTML freely."** Any modification after sanitization can reintroduce untrusted data into markup.
- **"Security headers on the main page are enough."** Error routes, redirects, login, admin pages, and responses from proxies/CDNs must also be checked.

## 21. HTML Response Review Checklist

- [ ] Have SSR, CSR, static generation, and HTML routes in scope been identified?
- [ ] Have dynamic data fields and the source of each field been inventoried?
- [ ] Is each value encoded properly for text, attribute, URL, JavaScript, or CSS context?
- [ ] Is template auto-escaping enabled and does raw HTML have justification/sanitization?
- [ ] Is rich text sanitized using a maintained library with an explicit allowlist?
- [ ] Have reflected, stored, and DOM-based XSS been evaluated?
- [ ] Have DOM sinks and client data sources been audited?
- [ ] Do bootstrap state, hidden inputs, metadata, and HTML comments exclude secrets or over-privileged data?
- [ ] Are Content-Type, charset, `nosniff`, CSP, HSTS, and Referrer-Policy appropriate?
- [ ] Does CSP use nonce/hash properly and avoid overly broad sources?
- [ ] Does `frame-ancestors` or the framing policy match embedding requirements?
- [ ] Have Trusted Types been considered for applications using many DOM sinks?
- [ ] Do personalized pages have appropriate cache policies across browser, proxy, CDN, and service worker?
- [ ] Do forms have appropriate CSRF controls and server-side validation?
- [ ] Do error pages avoid disclosing stack traces, debug data, or secrets?
- [ ] Are redirect URLs allowlisted without reflecting arbitrary destinations?
- [ ] Does testing use test accounts/data, harmless markers, and stay within approved scope?
- [ ] Do changes to templates, headers, scripts, and cache policies have owners and monitoring?

## Conclusion

The HTML response is the boundary where application data is parsed by the browser into UI, DOM, and executable behavior. By inventorying dynamic data, encoding according to exact context, managing templates and rich HTML, protecting hydration state, applying appropriate headers/CSP, controlling caches and forms, and reviewing error/redirect responses, teams can reduce XSS, HTML injection, data leakage, and risks arising from how browsers process content.
