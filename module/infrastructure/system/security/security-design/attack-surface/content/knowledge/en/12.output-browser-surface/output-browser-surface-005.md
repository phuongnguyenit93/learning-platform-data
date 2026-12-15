# Template rendering

Template rendering is the process of combining a UI template with data to generate HTML, emails, documents, or content displayed to users. In web applications, templates can be rendered on the server, in the browser, or on both sides. Data passed into templates typically comes from users, APIs, databases, CMSs, partners, or internal systems; consequently, how the template handles data determines which content the browser interprets as text, attributes, URLs, JavaScript code, or active HTML.

In managing the output and browser attack surface, template rendering is a transformation point between data and content that the browser can execute. If data is not encoded for the exact context, the application can produce Cross-Site Scripting (XSS). If untrusted data is used as the template source itself, the application can suffer from Server-Side Template Injection (SSTI), leading to data access or unintended execution capabilities depending on the engine and configuration. Other bugs can arise when templates load partials/includes from untrusted sources, render unsanitized rich HTML content, or embed application state into scripts unsafely.

The goal is to inventory rendering points, determine the source and trust level of both templates and data, apply context-aware output encoding, prevent untrusted data from becoming template source, control active HTML, and protect browser-side sinks. The inventory should link templates to routes, owners, engine/version, input data, output types, escaping mechanisms, sanitizers, browser policies, and test evidence.

## 1. What Is Template Rendering?

A template is a structured pattern containing static content along with placeholders filled with data or conditional logic during rendering. The engine can substitute variables, iterate over lists, select conditional branches, invoke helpers, and include partials/components in the output.

Example of a template displaying a username:

```html
<p>Hello, {{ displayName }}</p>
```

The engine replaces displayName with the corresponding value. If the value is user-entered data, the engine must output it as safe text within the HTML context. When a template or helper disables escaping, the value may be interpreted by the browser as markup instead of plain text.

A rendering flow typically includes:

1. Receiving a request or event requiring content generation.
2. Fetching data from session, database, API, CMS, or payload.
3. Selecting the appropriate template and layout.
4. Normalizing data and building a view model.
5. Rendering the template using the engine.
6. Sending the result to a browser, email service, file storage, or downstream system.
7. The browser parses the HTML, builds the DOM, and may execute scripts or load resources.

Template rendering does not apply solely to HTML pages. HTML emails, PDFs generated from HTML, admin pages, notifications, reports, preview pages, CMS content, and mobile web templates can all produce output that must be protected.

## 2. Where Does Template Rendering Sit in the Attack Surface?

Rendering points can appear across multiple components:

| Rendering point | Example | Risks to evaluate |
|---|---|---|
| Server-side page | Profile, search, order pages | Reflected/stored XSS, template injection |
| Client-side component | React/Vue/Angular components | DOM XSS, unsafe HTML insertion, hydration issues |
| Email template | Confirmation, invoice, password reset emails | HTML injection, link manipulation, data leakage |
| CMS/content platform | Articles, landing pages, rich text | Unsafe HTML, overly broad editor permissions |
| Admin dashboard | Log viewer, user notes, support tickets | Stored XSS in a privileged context |
| PDF/report renderer | HTML-to-PDF, exports | Template injection, resource access, output leakage |
| Notification | Toasts, activity feeds, in-app messages | Untrusted data rendered in the wrong context |
| Search/result snippet | Keywords, highlighting, excerpts | Reflected XSS, unsafe highlighting |
| Preview/editor | Email, Markdown, or template previews | Preview content and template source not isolated |
| Shared component/partial | Headers, footers, modals, reusable widgets | One escaping flaw can impact multiple routes |

A single template can be used by multiple routes or multiple tenants. Accordingly, it is necessary to identify every call site, passed data, and output context for each usage; a template cannot be deemed safe simply because one route uses it safely.

## 3. Rendering Models: Server, Client, and Hybrid

| Model | How it works | Points to manage |
|---|---|---|
| Server-side rendering (SSR) | Server combines templates and data to return HTML | Contextual escaping, template source, data serialized into HTML |
| Client-side rendering (CSR) | Browser receives JavaScript and data, then constructs the DOM | DOM sinks, framework bindings, API responses, and unsafe HTML |
| Static site generation (SSG) | HTML is generated prior to deployment | Build-time data, CMS content, and cache/CDN |
| Hydration | Client attaches JavaScript behavior to rendered HTML | Serialization, markup mismatches, and script state |
| Incremental/dynamic rendering | Part of a page is rendered per request or cached | Cache keys, tenant isolation, and personal data |
| Email/document rendering | Server renders HTML or markup for another system | Output contexts, URLs, attachments, and separate engines |

An application may use SSR for the initial page, CSR for interactivity, and then APIs to update parts of the DOM. Each step can have a different escaping mechanism. Data already escaped for server-side HTML is not necessarily safe when inserted into JavaScript, CSS, or a URL attribute on the client.

## 4. Trust Boundary Between Templates and Data

The most important point is distinguishing template source from data passed into the template.

- **Template source:** rendering structure and logic, typically managed in a repository, package, or CMS with controlled editing permissions.
- **Template data:** values used to populate the template, which may come from users, partners, databases, or APIs; must be treated as untrusted until verified.
- **Trusted markup:** a fragment of HTML generated or cleaned through a controlled process and used strictly in its designated context.
- **Rendered output:** the string or DOM produced after the engine combines the template with data; must be handled safely where delivered to the browser or target system.

Do not concatenate user-controlled data into template source and then compile or render it as a new template. Use fixed templates and pass data via context/parameters. The fact that a string comes from a database does not make it trusted data; stored content may originate from users or external integrations.

Design-safe example:

```python
# Template managed by the application; display_name is data.
return render_template("profile.html", display_name=user_input)
```

A risky design takes user_input as the content of the template and passes it to a compile/render-string function. In that case, control symbols of the template engine can be interpreted as template logic. This is a common root cause of SSTI.

## 5. Output Encoding Must Match Exact Context

Escaping is not a single generic operation applicable everywhere. Characters with special meaning in HTML text can have different meanings in attributes, JavaScript, CSS, or URLs. Use an encoder suited to the exact output position.

| Context | Appropriate handling | Notes |
|---|---|---|
| HTML text node | HTML entity encoding via template autoescape | Data is displayed as plain text |
| HTML attribute | Attribute encoding and always quote the value | Do not place data in attribute names or event handlers |
| URL in href/src | Parse and allowlist scheme/host as needed, encode each URL component | Plain HTML escaping does not block dangerous schemes |
| JavaScript | Avoid direct data interpolation; serialize with a safe JSON serializer | Do not concatenate strings into code or script sources |
| CSS | Do not pass arbitrary input into CSS; use allowlisted values/enums | CSS escaping is complex and does not replace validation |
| JSON response | Use a standard JSON serializer and accurate content type | Do not manually concatenate JSON strings |
| HTML in rich text | Allowlist-based sanitizer, then render only in HTML context | Sanitization differs from encoding |
| SVG/XML | Use format-appropriate parsers and sanitizers, restrict external references | SVG can contain active behavior depending on context |

### HTML Text and Attributes

Template engines with autoescape typically handle special characters when data is placed inside standard HTML text nodes or attributes. Even so, attributes must be quoted, and dynamic attribute names should not be constructed from data.

Example:

```html
<input value="{{ displayName }}">
```

Using quoted attributes combined with autoescape ensures data is treated as an attribute value. Do not use user values in event attributes such as onclick, onload, or attributes accepting JavaScript.

### URL Context

When generating links, in addition to encoding, validate the scheme and destination as needed. If the application only needs web links, accept only https (and http in permitted environments), or application-generated internal routes. Do not trust a URL merely because it has been HTML-escaped; a URL with an inappropriate scheme can still trigger dangerous behavior in the browser.

For redirects or external links, use a standard URL parser, allowlist hosts when business logic requires it, and generate URLs via route helpers. Do not validate URLs using simple substring comparisons.

### JavaScript Context

Avoid placing user data directly into inline JavaScript code. If state must be passed from server to client, serialize it to JSON using a standard library and use the data-embedding mechanism supported by the framework. Do not build scripts by string concatenation, as quotes, slashes, and special sequences can alter code structure.

Prefer placing data in a JSON response or a data element with safe serialization rules, then reading it via JavaScript. Do not use HTML escaping as a substitute for JavaScript string encoding.

### CSS Context

Do not concatenate arbitrary data into selectors, properties, or stylesheets. If users must be allowed to choose colors, sizes, or themes, map input values through an allowed value set and generate styles from defined tokens. HTML-escaping does not protect data placed into CSS.

## 6. Cross-Site Scripting in Template Output

XSS occurs when untrusted data is inserted into a page and the browser interprets it as active content rather than plain data. Template rendering is a common source because it turns server-side data into HTML.

Common forms:

- **Reflected XSS:** data from a request is placed into the response immediately within the same processing flow, such as search terms or error messages.
- **Stored XSS:** data is stored and later rendered for other users, such as comments, display names, tickets, or CMS content.
- **DOM-based XSS:** client-side JavaScript reads data from sources like URLs, fragments, postMessage, or APIs and passes it to dangerous sinks.
- **Client-side template injection:** untrusted data is interpreted as template syntax or expressions in browser frameworks.

Stored XSS in admin consoles or support portals can be particularly severe because viewers have high privileges. Do not inspect only public pages; audit dashboards, audit viewers, notifications, email previews, and internal screens.

### Untrusted Data Sources

Sources to examine include query strings, path parameters, forms, headers, cookies, API responses, user-originated database data, CMS content, imported files, filenames, metadata, logs, and partner messages. Data having been stored or passed through another service does not automatically make it safe.

### Output Sinks

Common sinks include HTML responses, DOM properties, innerHTML, outerHTML, insertAdjacentHTML, document.write, eval, dynamic scripts, URL navigation, and CSS assignments. Trace from source to sink and verify whether the encoder/sanitizer matches the final context.

## 7. Autoescaping and Cases Where It Is Disabled

Autoescaping is the mechanism where an engine automatically encodes data when placed in certain output contexts. It is an important defense layer, but cannot be assumed to guarantee safety in every location.

Situations that can negate its effect:

- The template disables autoescape for an entire file or block.
- Using filters/helpers such as safe, raw, html_safe, mark_safe, or triple braces to bypass escaping.
- Data is marked trusted before being properly validated/sanitized.
- The template places data into a JavaScript, CSS, or URL context where an HTML encoder is unsuitable.
- Custom helpers manually concatenate HTML strings or return raw markup.
- A template uses a different engine/configuration from the rest of the application.
- Output is rendered a second time in a new context without being re-encoded properly.

Do not invoke autoescape twice or manually encode out of guesswork; double-encoding can corrupt content while still failing to address the wrong context. Use framework APIs for each output context and keep rules consistent.

## 8. Server-Side Template Injection (SSTI)

SSTI occurs when untrusted data is placed in a position that the template engine treats as template source or an expression to evaluate. Unlike XSS, which usually occurs in the browser, SSTI can execute logic within the server-side template engine environment. Impact depends on the engine, process privileges, sandbox, exposed helpers, and resource access capabilities.

Sources that can create SSTI:

- Allowing users to enter or edit email, invoice, notification, or report templates.
- Using CMS or database data as template source.
- Concatenating template names, partials, or include paths from input without an allowlist.
- Rendering request-submitted strings via a compile/render-string API.
- Allowing plugins or tenants to define custom templates without isolation.
- Using template previews in admin tools with overly broad server privileges.

Controls:

- Keep template sources in repositories/packages or access-controlled and reviewed template stores.
- Pass data through context parameters; never compile user data as template source.
- If business logic genuinely requires custom templates, use a restricted template language, appropriate sandboxing, and least privilege; do not expose sensitive objects, helpers, or APIs.
- Allowlist template IDs, partials, and include paths; do not accept arbitrary paths from requests.
- Isolate tenants and template editing permissions.
- Run renderers with minimal filesystem/network access and CPU/memory/time limits.
- Log who creates, edits, publishes, and renders templates.

A template engine sandbox is a mitigation layer, not an absolute trust boundary. If custom templates can call powerful helpers or objects, evaluate the granted capabilities and isolate the renderer.

## 9. Rich HTML Content and Sanitization

Some features require allowing users to format text using rich text, Markdown, or HTML. In those cases, encoding all content breaks formatting, whereas rendering raw HTML creates XSS risk.

Sanitization is the process of parsing markup and removing or normalizing disallowed elements, attributes, URLs, or structures according to policy. A sanitizer must be maintained and configured with an allowlist suited to the product.

Principles:

- Prefer storing content as Markdown or a structured document if arbitrary HTML is not needed.
- When HTML is needed, use a dedicated, regularly updated sanitizer configured with an allowlist.
- Permit only essential elements, attributes, and URL schemes.
- Strip event handlers, script-capable content, dangerous URLs, and unnecessary structures.
- Handle SVG, MathML, styles, and embedded content separately; do not assume a basic HTML sanitizer protects all of them.
- Sanitize after converting Markdown to HTML, before rendering.
- Do not alter the sanitized HTML string afterward with string concatenation or unsafe transformations.
- Render sanitized output solely within the intended HTML context.
- Do not use a sanitizer to replace authorization or content access checks.

Example workflow:

```text
User input
   -> Markdown parser
   -> HTML sanitizer with allowlist
   -> Store sanitized representation or source plus policy version
   -> Render in HTML context
```

If both source and sanitized versions are stored, specify which version is rendered and whether legacy content is reprocessed when the sanitizer policy changes.

## 10. Client-Side Rendering and DOM Sinks

In CSR, JavaScript receives data from URLs, APIs, or storage and updates the DOM. Modern frameworks generally escape text bindings by default, but raw HTML insertion APIs or dynamic code can still create DOM XSS.

Example preferring a text sink:

```javascript
const message = apiResponse.message;
document.querySelector("#notice").textContent = message;
```

textContent inserts data into the node as text. If innerHTML is used, the browser parses the string as markup:

```javascript
// Use only when HTML content has been sanitized per an appropriate policy.
container.innerHTML = sanitizedHtml;
```

Sinks to audit:

- innerHTML, outerHTML, insertAdjacentHTML, and document.write.
- eval, Function, or timer APIs receiving code strings.
- Dynamic script URLs, module loaders, and script elements.
- setAttribute with sensitive attribute names or values.
- Navigation or resource URLs taken from untrusted data.
- Framework escape bypasses such as raw HTML directives or dangerously-set-inner-html APIs.

Prefer text-setting APIs or constructing nodes with DOM methods. If HTML rendering is mandatory, use a vetted sanitizer and consider Trusted Types to restrict sinks accepting arbitrary HTML strings.

## 11. Frameworks and Template Engines

Each engine has different autoescape rules and ways of marking trusted content. Do not extrapolate configurations from one framework to another.

| Technology | Common behavior | Points to review |
|---|---|---|
| Jinja2 | Autoescape when configured; depends on environment and file type | Enable autoescape for HTML/XML appropriately; avoid safe; do not render user input as template source |
| Django Templates | Autoescape typically enabled by default in HTML templates | Avoid safe/mark_safe with untrusted data; inspect custom filters and template loaders |
| Handlebars | {{value}} escapes HTML; {{{value}}} outputs raw content | Avoid triple braces with untrusted input; audit helpers returning SafeString |
| React | JSX text/attribute bindings are escaped by default | Avoid dangerouslySetInnerHTML; do not pass unvalidated input into scripts or URLs |
| Vue | Text interpolation is escaped; raw HTML directives require caution | Audit v-html, dynamic components, and template compiler |
| Angular | Provides contextual sanitization by binding context | Avoid bypass security trust APIs without justification and review |
| Thymeleaf | Has separate text and unescaped HTML syntax | Prefer text output; audit th:utext and expression evaluation |
| EJS/Pug and similar engines | Have distinct escaped/raw output syntax | Verify exact escaping syntax for the version and custom helpers |

### Jinja2 Example

```python
from flask import render_template

@app.get("/profile")
def profile():
    display_name = load_profile_name()
    return render_template("profile.html", display_name=display_name)
```

In HTML templates, use variables with autoescape enabled. Do not turn user-entered content into template source using string-rendering functions. With Jinja2, configure autoescape explicitly by template type rather than relying on unverified defaults.

### React Example

```jsx
function Profile({ displayName }) {
  return <p>Hello, {displayName}</p>;
}
```

JSX escapes text binding values. If a component uses raw HTML APIs, responsibility for sanitization and context returns to the application. Default framework escaping does not protect URL schemes or authorization logic.

### Handlebars Example

```handlebars
<p>Hello, {{displayName}}</p>
```

Double braces perform HTML escaping per the engine. Triple braces output raw markup and are suitable only for controlled, properly cleaned content. Audit helpers that return SafeString or equivalent types.

## 12. Template Loaders, Includes, and Partials

Template engines often support include, inheritance, import, or partial mechanisms. If a template name or path is taken from a request, users may influence which template is selected or which path is loaded.

Controls:

- Use template IDs or names from an allowlist; do not accept arbitrary filesystem paths.
- Restrict the template loader to permitted directories/packages.
- Disallow includes from external URLs or filesystems if unneeded.
- Audit path normalization, symlinks, and process read permissions.
- Isolate templates by tenant and environment; prevent tenants from reading another tenant's templates.
- Control permissions to create, edit, preview, and publish templates.
- Review template changes like code changes because templates can contain logic and markup.
- Version templates, record editors, and maintain rollback capability.

If tenants are permitted to customize email or report templates, explicitly define provided capabilities. Do not expose global objects, service containers, filesystem helpers, or admin APIs to custom templates unnecessarily.

## 13. Serialization and Hydration

SSR often embeds part of application state into HTML so client-side JavaScript can resume execution. If state is embedded in a script or HTML node without proper serialization/escaping, data can alter the document or script structure.

Principles:

- Use a standard JSON serializer instead of manually concatenating JSON strings.
- Use framework-recommended mechanisms to embed SSR state.
- Ensure the serializer handles characters capable of closing or altering script/HTML contexts.
- Do not place secrets, access tokens, or unnecessary data in HTML sent to the browser.
- Keep hydration data minimal per page and per user.
- Verify server and client interpret the same schema, avoiding fallback to raw HTML on mismatch.
- Verify caching does not serve another user's or tenant's state.

A JSON response with Content-Type application/json read via response.json() is usually cleaner than embedding data in inline scripts. If embedding is necessary, use a helper/serializer designed by the framework for that purpose.

## 14. Caching and Tenant Isolation in Rendered Output

Rendered HTML can be cached in browsers, reverse proxies, CDNs, or application caches. If a response contains per-user or per-tenant data and the cache key does not distinguish context properly, content may be returned to another person.

Audit:

- Are pages with sessions or personal data cached publicly?
- Does the cache key include necessary attributes such as tenant, locale, or role?
- Are responses containing Set-Cookie or authentication details cached?
- Does static page generation include private data fetched at build time?
- Do template previews share a cache with production pages?
- Does invalidation occur when permissions or data change?
- Does the CDN honor the application's cache-control and Vary policies?

Do not arbitrarily add every header to the cache key as this can cause cache fragmentation. Identify precisely which variables affect output and choose an appropriate policy. For sensitive per-user content, consider Cache-Control private or no-store as business needs dictate.

## 15. Content Security Policy and Trusted Types

Output encoding and sanitization are the primary controls preventing data from being interpreted as code. Content Security Policy (CSP) is an additional defense layer restricting sources of scripts, styles, frames, and other resources that the browser is allowed to load or execute.

A strong CSP typically:

- Uses nonces or hashes for required scripts rather than allowing arbitrary inline scripts.
- Avoids unsafe-inline and unsafe-eval if the application can operate without them.
- Restricts script-src, object-src, base-uri, frame-ancestors, and related directives per the architecture.
- Tests in report-only mode before enforcing when impact assessment is needed.
- Collects violation reports without logging sensitive data.
- Does not treat CSP as a replacement for output encoding or fixing XSS.

Trusted Types on supporting browsers can require data entering certain dangerous DOM sinks to pass through a defined policy. This helps reduce accidental insertion of untrusted strings into innerHTML or similar sinks. Trusted Types does not sanitize data automatically; policies must use proper sanitizers and avoid creating an overly broad default policy just to make the app run.

## 16. Templates for Email, PDF, and Non-Browser Content

Not all output is rendered immediately by a browser, yet content may later be opened in a browser or processed by another renderer.

### HTML Email

Emails can contain names, addresses, order IDs, and confirmation links. Encode data for the HTML context, generate URLs using route helpers, validate hosts, and avoid passing input into raw CSS/HTML. Password reset or invitation emails require time-limited, narrowly scoped tokens that never appear in logs.

### PDF and Documents

HTML-to-PDF engines can fetch fonts, images, or URLs during rendering. Do not allow custom templates to access unintended resources; restrict filesystem/network access, size, and processing time. Isolate the renderer from systems with broad access privileges.

### Markdown and Rich Text

Markdown parsers can emit HTML, links, images, or embedded content. Sanitize HTML after conversion and control URL schemes. If the application supports raw HTML in Markdown, treat it as a feature requiring its own policy.

## 17. Error Handling and Logging

Rendering errors can disclose template paths, variable names, stack traces, internal structures, or passed-in data. In template engines with expression evaluation, detailed errors sometimes reveal exposed objects or helpers.

Principles:

- Return generic errors and a reference code to clients.
- Write access-controlled technical logs, but do not log full contexts containing secrets or personal data.
- Do not place access tokens, session cookies, reset links, or sensitive data into template debug output.
- Log template ID/version, route, engine/version, request ID, render duration, and error category.
- Monitor usages of raw HTML, template compilation from input, or helper bypasses.
- Protect preview and debug routes with authentication/authorization.
- Restrict access to template sources and render logs.
- Prevent error messages from displaying internal template contents or expressions to end users.

## 18. Designing a Template Rendering Inventory

The inventory should describe each rendering point along with its engine, template source, data, and browser context. A template used across multiple output contexts should have corresponding controls for each context.

| Field group | Suggested fields | Purpose |
|---|---|---|
| Identity | Render flow ID, application ID, template ID | Link to application and template |
| Call site | Route, job, event, component, email trigger | Identify where rendering is triggered |
| Engine | Engine/framework, version, runtime | Identify escaping behavior and dependencies |
| Template source | Repository, package, CMS, tenant editor | Identify who controls source |
| Data sources | User input, database, API, CMS, partner | Identify trust level |
| Output context | HTML text, attribute, URL, JS, CSS, JSON, SVG, email | Select encoder/sanitizer |
| Escape policy | Autoescape, context encoder, raw bypass | Verify output mechanisms |
| Sanitizer | Library, version, allowlist, policy version | Manage rich HTML |
| Template capability | Helpers, includes, filters, loader, sandbox | Assess template privileges |
| Browser controls | CSP, Trusted Types, security headers | Document additional defense layers |
| Cache | Cache layer, key dimensions, private/public policy | Prevent cross-user/tenant leakage |
| Ownership | Business owner, technical owner, content owner | Assign accountability |
| Evidence | Source, test date, observed_at, review date | Traceability and freshness |
| Lifecycle | Active, deprecated, retired, exception | Change management |

Example record:

```yaml
render_flow_id: customer-profile-page
application: customer-portal
entry_point:
  route: /profile
  method: GET
rendering:
  mode: server_side
  engine: approved-template-engine
  version: managed-version
  template_id: profile-page-v3
template_source:
  location: application-repository
  editable_by: application-maintainers
data_sources:
  - authenticated-profile-service
  - user-managed-display-name
output_context:
  - html_text
  - html_attribute
controls:
  autoescape: enabled
  raw_html: prohibited
  url_allowlist: enforced
  csp: nonce_based
  cache_policy: private
owner: customer-platform
lifecycle_status: active
```

Values are illustrative only. Do not store user content, session data, tokens, or secrets in the inventory. Record references to template sources and policy versions rather than copying full sensitive content.

## 19. Scoped Template Rendering Testing

Testing should use test applications and test accounts, non-sensitive marker data, and approved routes. The goal is to verify that data is displayed as data, not interpreted as markup/script, and that template sources cannot be controlled by input.

The plan should record:

- Application, route, template ID, engine/version, and environment.
- Data sources and output contexts to test.
- Test accounts, tenants, and permissions.
- Cases for HTML text, attribute, URL, JavaScript, CSS, and rich HTML if applicable.
- In-scope raw output bypasses, custom helpers, template includes, and template previews.
- Request limits, marker data, and stop conditions.
- Excluded production features or real user data.
- Contacts, approval ticket, and evidence storage approach.

Verification steps:

1. Read engine configuration and determine autoescape behavior by file type/context.
2. Trace data from request/database/API to template and browser sink.
3. Use harmless text markers to confirm special characters are encoded in HTML text/attributes.
4. Check that URLs are parsed and restricted by scheme/host per policy.
5. Audit locations where data is serialized into scripts or JSON.
6. Search for raw HTML bypasses, trusted helpers, innerHTML, and equivalent sinks.
7. Test rich text through the sanitizer with safe fixtures, verifying the allowlist.
8. Verify user data is not compiled as template source.
9. Check CSP/Trusted Types and cache policies if applicable.
10. Verify logs/error responses do not expose template sources, tokens, or sensitive data.
11. After remediation, repeat tests and update the inventory.

Do not test impactful payloads against real users or out-of-scope production pages. For XSS testing, use a test environment and non-executable markers; run script-behavior verification only in an approved lab. Do not test another tenant's custom templates or CMS data outside granted permissions.

## 20. Remediation When Template Flaws Are Found

When unencoded output, SSTI, or uncontrolled raw HTML is found, identify the source, sink, context, and scope of shared templates.

Remediation process:

1. Identify affected routes, template IDs, engine/version, and input data.
2. Locate all callers sharing the partial/helper/template to determine blast radius.
3. Classify the flaw: contextual escaping, raw HTML, SSTI, URL handling, DOM sink, sanitizer, or cache leakage.
4. Fix at the output generation point or template source; do not merely filter a specific character.
5. Use a context-appropriate encoder or an allowlist sanitizer if rich HTML is required.
6. Eliminate compiling untrusted data as template source and restrict template capabilities.
7. Review stored data that may be re-rendered, such as comments or CMS content.
8. Check CSP, Trusted Types, caching, and template editor permissions as supplementary layers.
9. Add regression tests for affected routes and components.
10. Deploy per workflow, re-verify, and update the inventory and evidence.

If malicious content has already been stored, fixing the current template may not suffice; determine where legacy data is rendered and clean or neutralize it per policy. If there are signs of server-side execution or unauthorized data access, escalate to the appropriate incident response process.

## 21. Integrating Controls into SDLC and Content Workflows

Templates are part of the code and content supply chain. Changes to templates, helpers, sanitizers, or CMS permissions can alter the attack surface even if API routes remain unchanged.

Controls:

- Review template source like code, especially when adding helpers, filters, includes, or raw HTML.
- Manage engine and sanitizer versions; monitor advisories and patches.
- Use secure defaults for autoescape and verify configurations in CI.
- Scan for escape bypass APIs such as safe, raw, mark_safe, triple braces, v-html, or dangerouslySetInnerHTML.
- Run static analysis and code review to detect source-to-sink flows.
- Use versioned sanitizer allowlists and regression tests.
- Enforce CMS permissions by role, tenant, and draft/review/publish workflows.
- Separate template previews from production privileges and data.
- Restrict template loaders, helpers, and resource access.
- Include CSP/Trusted Types and cache policies in the frontend baseline.
- Record template ID/version in deployments and audit events.

Do not automatically remove every raw HTML API without understanding business intent; instead, require owners to prove the source, sanitizer, and safe context, and restrict justified exceptions.

## 22. Risk Prioritization and Governance Metrics

Prioritize based on data source, output context, executability, viewer privilege level, and template reuse scope.

| Factor | Assessment question |
|---|---|
| Data trust | Does data come from users, partners, CMS, or logs? |
| Output context | HTML, attribute, URL, JS, CSS, JSON, or SVG? |
| Escaping | Does the engine autoescape the right context and are there bypasses? |
| Template source | Who can edit or select the template source? |
| Render privilege | What filesystem, network, or service access do the engine/helpers have? |
| Audience | Is content viewed by public users, admins, support, or other tenants? |
| Persistence | Is data stored and rendered elsewhere? |
| Browser sinks | Are there raw HTML, dynamic script, or unsafe URL sinks? |
| Defense in depth | Are CSP, Trusted Types, sanitizers, and cache policies appropriate? |
| Confidence | Has the source-to-sink path been verified or only hypothesized? |

High-priority scenarios typically include:

- User input rendered raw in admin/support pages.
- User data compiled as template source.
- Custom templates able to call helpers or objects with broad privileges.
- URLs in output able to navigate to unintended schemes/hosts.
- Unsanitized rich HTML stored and rendered for multiple users.
- SSR hydration embedding sensitive or unsafely serialized data into HTML.
- Caches serving one user/tenant's rendered output to another user/tenant.

Metrics to track:

| Metric | Meaning |
|---|---|
| Percentage of render flows with owner and engine/version | Measures inventory coverage |
| Percentage of HTML templates enabling baseline autoescape | Measures escaping adoption |
| Unreviewed raw HTML bypass count | Tracks risky exceptions |
| Routes with untrusted data reaching DOM sinks | Tracks source-to-sink risk |
| Percentage of rich text using a maintained sanitizer | Measures HTML content governance |
| Template sources controllable by users/tenants | Tracks SSTI exposure |
| CSP/Trusted Types enforcement rate | Measures browser defense layer |
| XSS/SSTI findings by severity | Tracks risk and remediation |
| Time to remediate critical template flaws | Measures remediation effectiveness |

Each metric needs a defined scope, denominator, source, and cadence. Do not assess safety solely by the count of templates with autoescape enabled; evaluate exact output contexts and any bypasses in the flow.

## 23. Practical Example: Stored Content Rendered in an Admin Page

A customer support application allows users to submit incident descriptions. Content is stored in the database and displayed in an admin page for support staff. That page uses a shared partial to display ticket content. The review team discovers the partial uses a raw HTML helper to preserve formatting provided by the CMS, yet the same helper is also invoked with user-entered ticket content.

| Observation | Risk | Remediation direction |
|---|---|---|
| Ticket text and CMS HTML share an output path | Untrusted data can be rendered as markup | Separate plain text from rich content |
| Partial uses raw HTML helper | Autoescape is bypassed | Default to text binding; render sanitized HTML only in a dedicated component |
| Content is persisted long-term | Stored content can impact many staff members | Reprocess legacy data and identify all rendering routes |
| Support page has high privileges | XSS impact can compromise privileged accounts | Prioritize remediation, strengthen CSP, and audit |
| No inventory for partial | Unknown which other routes use the same helper | Link templates, routes, owners, and output contexts |

The team changes ticket content to plain text, uses text binding in the default partial, and creates a separate rich-text component with an allowlist sanitizer for approved CMS content. The team audits legacy data, adds regression tests, checks CSP, and updates the inventory for all routes using the partial. Post-fix evidence confirms ticket content displays as plain text and CMS content is rendered only after sanitization.

This example illustrates that a single partial can receive data from different trust levels. Handling must be based on source and context, not on whether data already sits in a database or is labeled internal content.

## 24. Common Pitfalls

- **Assuming autoescape solves every context:** HTML escaping does not replace JavaScript, CSS, or URL handling.
- **Using raw HTML for database data:** stored data can still be user-controlled.
- **Compiling input as template source:** creates SSTI risk.
- **Testing only public pages:** misses admin, support, email preview, and report renderers.
- **Trusting the framework to escape every sink:** bypass APIs and DOM sinks can remain dangerous.
- **Sanitizing before converting Markdown:** the subsequent conversion step can generate new uncleaned markup.
- **Using regex to clean HTML:** does not fully understand markup structure and context.
- **HTML-escaping URLs and treating them as safe:** fails to check schemes or hosts.
- **Inserting input into scripts via string concatenation:** alters JavaScript or HTML syntax.
- **Permitting arbitrary template paths:** expands unintended template/partial selection.
- **Failing to isolate data across tenants:** caches or template contexts can leak content.
- **Treating CSP as an XSS fix:** CSP is an additional layer, not a substitute for fixing source-to-sink paths.
- **Skipping review of stored content:** stored XSS flaws can persist after templates are fixed.

## 25. Template Rendering Management Checklist

- [ ] Inventoried SSR, CSR, SSG, email, PDF, CMS, previews, and shared partials/components.
- [ ] Identified engine/framework, version, template source, and owner.
- [ ] Template source access is controlled; untrusted data passes only through context parameters.
- [ ] User data is never compiled or evaluated as template source.
- [ ] Autoescape is enabled for the exact template type and output context.
- [ ] Raw HTML bypasses/helpers are inventoried, reviewed, and restricted.
- [ ] HTML text and attributes are properly encoded; attributes are quoted.
- [ ] URLs are parsed and allowlisted by scheme/host as needed.
- [ ] Data is not concatenated directly into JavaScript or CSS.
- [ ] JSON/hydration state is serialized via standard helpers and contains no secrets.
- [ ] Rich HTML/Markdown is sanitized using an allowlist prior to rendering.
- [ ] DOM sinks such as innerHTML, document.write, and dynamic scripts are audited.
- [ ] Template loaders, includes, partials, and helpers are restricted by allowlist/least privilege.
- [ ] CMS and tenant templates have access control, review, audit, and versioning.
- [ ] CSP/Trusted Types are applied as supplementary defenses where appropriate.
- [ ] Caching does not serve user/tenant-specific output to others.
- [ ] Errors/logs do not disclose template source, tokens, or sensitive data.
- [ ] Testing defines explicit scope, fixtures, accounts, and stop conditions.
- [ ] Existing stored content is audited when fixing stored XSS flaws.
- [ ] Inventory includes evidence, review date, and lifecycle status.

Template rendering is the boundary between data and content interpreted by browsers or other renderers. When template sources are controlled, data is encoded per exact context, rich HTML is sanitized, DOM sinks are managed, and cache/hydration flows are audited, organizations can reduce XSS, SSTI, and data exposure across the entire output surface.
