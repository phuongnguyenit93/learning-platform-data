# JavaScript response

A JavaScript response is content sent by a server to a browser with the intent of being executed by the browser or a JavaScript component. The content can be a static JavaScript file, a bundle packaged at build time, a script generated dynamically per request, a JSON response read by JavaScript, or a response using the legacy JSONP mechanism. Each form has different browser handling and security boundaries.

Within the output and browser attack surface, JavaScript responses are a sensitive area because untrusted data injected into JavaScript source code can become commands executed within the application's origin. Bugs commonly occur when the server concatenates user data into script strings, when templates render in the wrong context, or when client-side code converts data into HTML or JavaScript via an unsafe DOM sink.

It is necessary to inventory where JavaScript is generated and distributed, identify what data enters the response, understand the context parsed by the browser, and apply safe data-transfer mechanisms and DOM APIs. The goal is to maintain a boundary between data and executable code, reduce cross-site scripting (XSS) risks, protect response content, and control which scripts are permitted to run.

## 1. Forms of JavaScript Responses

JavaScript can appear in a system in several ways:

| Form | Example | Security characteristics |
|---|---|---|
| Static JavaScript file | /assets/app.js | Built and distributed as a static asset; requires controlling source, version, and dependency integrity |
| Frontend bundle | app.bundle.js | Can contain many modules; risks from dependencies, build pipelines, and source maps |
| Dynamic JavaScript | Endpoint returning a script with tenant or config data | Server-inserted data in source code can alter syntax or behavior |
| Inline script in HTML | Script initializing the app or passing bootstrap data | Data embedded in HTML requires proper script-context handling |
| JSON response | /api/config returning application/json | Should be handled as data; should not be placed directly into HTML or evaluated as script |
| JSONP | Callback wrapping data as a JavaScript function call | Can cause data from another domain to execute within the page's origin |
| JavaScript module | type="module" or dynamic import | Subject to module and CORS rules; module sources and dependencies must still be trusted |

Not every response containing a JavaScript string is executed by the browser. Execution depends on how the document references the resource, MIME type, loading mechanism, browser policies, and context. However, when an endpoint is used as a script source or its content enters an execution point, the response must be treated as privileged code within that origin.

## 2. Why Are JavaScript Responses Part of the Attack Surface?

JavaScript running in a page's context can interact with the DOM, read or modify data the page is allowed to access, send requests under the current session identity, and control the UI. If an attacker causes their data to execute as script in a trusted origin, the impact can include:

- Reading page content and data the current user is authorized to view.
- Performing actions on behalf of the user via APIs the current session is permitted to call.
- Altering content, forms, links, or navigation flows.
- Capturing data users enter on the page.
- Abusing application privileges within the same origin.
- Issuing requests to internal services reachable by the browser.
- Persisting malicious behavior across the session if code is stored or reloaded.

HttpOnly cookies restrict JavaScript from reading cookies, but do not prevent malicious scripts from issuing requests with cookies automatically attached. Therefore, XSS can still perform actions within a user's session even when cookies are marked HttpOnly.

JavaScript responses must be evaluated alongside endpoints, origins, data, CSP, authentication, browser permissions, and dependencies. A public script without dynamic data can still be a risk point if the build pipeline or a dependency is compromised.

## 3. Building a Source-to-Sink Inventory for JavaScript

To uncover output flaws, trace data from the point of ingestion to where the browser interprets or executes it. A data source can reside on the server or browser; a sink is where data is parsed into code, HTML, URLs, or content capable of triggering behavior.

Common sources:

- Query parameters, path parameters, headers, cookies, and request bodies.
- Profile data, post content, comments, filenames, and custom fields stored in the database.
- Data from APIs, webhooks, partners, or third-party services.
- Tenant configuration, feature flags, and administrative content.
- location.search, location.hash, document.referrer, and window.name in the browser.
- postMessage received from another window or frame.
- Data from localStorage, sessionStorage, IndexedDB, or service workers.
- Content extracted from the DOM, HTML attributes, or page metadata.

Sinks to audit:

- innerHTML, outerHTML, insertAdjacentHTML, and document.write.
- eval, the Function constructor, and APIs accepting strings as executable code.
- setTimeout or setInterval when passed a string instead of a callback.
- Inline event handlers or HTML attributes capable of executing JavaScript.
- Dynamically assigned src, href, action, formaction, or URLs.
- Script loaders, dynamic imports, and module loading mechanisms.
- Template engines or helpers with unescaped HTML rendering modes.
- APIs generating server-side JavaScript responses via string concatenation or templates.

The inventory should document source, sink, endpoint, origin, data type, normalization method, active controls, owner, and test evidence. For complex flows, map data flow from request to response and from browser source to DOM sink.

## 4. XSS and Execution Contexts

Cross-site scripting occurs when untrusted data is placed in a context that the browser can interpret as code or active markup. Three categories are commonly used for classification:

| XSS type | How it forms | Example location |
|---|---|---|
| Reflected XSS | Data in a request is echoed immediately in the page or script | Search page reflecting a query parameter |
| Stored XSS | Data is stored and later displayed to other users | Comments, display names, or support content |
| DOM-based XSS | Client-side JavaScript reads a source and passes it to an unsafe sink | Extracting URL fragment and assigning to innerHTML |

A value can be safe in a text context yet dangerous in another context. For instance, escaping rules for HTML text differ from those for HTML attributes, JavaScript strings, CSS, or URLs. Thus, no single universal escape function fits all locations.

Determine precisely where data is placed: HTML text node, attribute, JavaScript literal, CSS value, URL, or JSON structure. Prefer avoiding generating dynamic markup or code from data; when displaying content, use text APIs or templates with context-appropriate auto-escaping.

## 5. Do Not Concatenate Untrusted Data into JavaScript Source

A dangerous pattern is concatenating request or database data directly into server-generated scripts:

~~~javascript
const displayName = 'VALUE_FROM_REQUEST';
renderWelcome(displayName);
~~~

If the value is inserted without proper JavaScript syntax handling, it can break out of the string and alter the script content. Stripping a few characters or manually replacing quotes is not a reliable control.

Design should prefer transferring data separately from executable code:

- Create a separate JSON endpoint and read data using fetch.
- Use DOM APIs to assign data into text nodes.
- If bootstrap data is required, use a standard JSON serializer and a safe HTML embedding mechanism.
- Do not build a custom JavaScript serializer via string concatenation.
- Do not place sensitive data or credentials inside scripts sent to the browser.

Example using a JSON API:

~~~javascript
const response = await fetch("/api/profile", {
  headers: { "Accept": "application/json" }
});

if (!response.ok) {
  throw new Error("Unable to load profile");
}

const profile = await response.json();
document.querySelector("#display-name").textContent = profile.displayName;
~~~

The server must return an accurate Content-Type: application/json, enforce access control, and provide only required fields. The client must still use safe display APIs; JSON does not automatically become safe if later passed to innerHTML or an execution sink.

## 6. Context-Aware Output Encoding

Output encoding transforms characters with special meaning into a data form suited for the target context. Rules must be chosen according to the exact location where the value is placed.

| Context | Appropriate control |
|---|---|
| HTML text | HTML entity encoding or text-setting API |
| HTML attribute | Attribute encoding, quoted attributes, and template auto-escaping |
| JavaScript string in HTML | Avoid embedding if possible; if mandatory, use an appropriate serializer and safe mechanisms when embedding in scripts |
| URL | Parse URL, verify scheme/host, and encode individual URL components per structure |
| CSS value | Avoid putting free-form data in CSS; use an allowlist for valid values |
| JSON response | Standard JSON serializer and Content-Type: application/json |
| SQL | Server-side parameterized queries; do not use HTML/JS escaping to protect SQL |

Encoding must occur at the point of output to the final context. Do not HTML-encode at database storage time and encode again on every display, as this can cause double encoding and corrupt data. Also do not store a version escaped for one context and reuse it in a different context.

## 7. Safely Embedding JSON in HTML

Some applications embed initial data inside HTML for the frontend to read on page load. This requires care because the HTML parser processes the script tag before JavaScript reads its contents.

Prefer using a separate JSON endpoint. If data must be embedded in HTML, use a standard serializer, escape characters capable of closing or altering the script element's context (especially the less-than sign), and read the data as JSON rather than executing it. A non-executable data element with an appropriate MIME type can be used, though content must still be serialized and escaped safely for HTML.

Example of organizing bootstrap data:

~~~html
<script id="app-bootstrap" type="application/json">
{"locale":"vi","displayName":"Example"}
</script>
<script type="module" src="/assets/app.js"></script>
~~~

JavaScript reads the data element via textContent and parses JSON:

~~~javascript
const bootstrapNode = document.querySelector("#app-bootstrap");
const bootstrap = JSON.parse(bootstrapNode.textContent);
initializeApp(bootstrap);
~~~

The example above is only safe when the server uses a serializer and JSON-embedding rules suited for HTML, including handling characters that can terminate a script tag. Do not construct JSON content via string concatenation. Do not place secrets, access tokens, or unnecessary data inside the bootstrap object.

## 8. Safe DOM APIs and Sinks to Avoid

When displaying data, prefer APIs that create nodes and assign text. Example:

~~~javascript
const label = document.createElement("span");
label.textContent = userProvidedLabel;
container.append(label);
~~~

textContent treats the value as text. Conversely, innerHTML instructs the browser to parse the string as HTML and can create active content if data is not cleaned according to policy.

APIs requiring careful review:

| API or property | Risk | Handling direction |
|---|---|---|
| innerHTML, outerHTML | Parses string as markup | Use textContent, DOM APIs, or an appropriate sanitizer when HTML is truly needed |
| insertAdjacentHTML | Inserts markup from string | Avoid untrusted data; use node APIs |
| document.write | Writes string into document parser | Avoid using in modern applications |
| eval, Function | Converts string into executable code | Use data structures, parsers, or dispatch tables |
| setTimeout with string | Executes string as code | Pass a callback function |
| setAttribute | Can assign to event handlers or sensitive attributes | Use fixed attribute names and validated values only; do not create event handlers from data |
| location or URL sink | Can navigate to dangerous schemes or hosts | Parse and allowlist scheme/host |
| srcdoc | Parses string as an HTML document in iframe | Avoid untrusted data, or sandbox and clean per context |

Example replacing a timer string with a callback:

~~~javascript
setTimeout(() => {
  refreshStatus();
}, 1000);
~~~

Do not use a blocklist of dangerous characters to decide which strings may enter innerHTML. If business logic strictly requires displaying user-generated HTML, use a maintained sanitizer configured with a strict tag/attribute/protocol allowlist and test the sanitized output.

## 9. URLs, Script Loaders, and Dynamic Imports

Untrusted data can influence the URL of a script, module, iframe, image, or link. If an application lets users pick a URL and then loads a script from it, they can cause the page to execute code from an unintended source.

Controls:

- Do not allow users to supply URLs directly for scripts or modules executed in the application's origin.
- Map IDs or business selections to statically approved URLs.
- For navigation URLs, parse using the URL API and allowlist required schemes, hostnames, ports, and paths.
- Reject inappropriate schemes such as javascript: where only web links are expected.
- Control redirects and URL shorteners; do not merely check whether the string starts with the expected hostname.
- Use CSP to restrict script sources.
- Consider Subresource Integrity for static scripts loaded from CDNs where appropriate.
- Monitor changes to dependencies, bundles, and script loaders in the pipeline.

Dynamic imports should use paths or module identifiers controlled by the application. Do not pass an arbitrary user-submitted string into import() and assume it is a safe plugin mechanism.

## 10. Template Engines and Frontend Frameworks

Modern frameworks usually escape data automatically when rendering text, but still provide escape hatches for rendering raw HTML. Those escape hatches must be treated as sensitive sinks.

Examples of mechanisms to review:

- React: dangerouslySetInnerHTML.
- Vue: v-html.
- Angular: bypass security trust APIs or direct HTML bindings.
- Server-side template engines: raw, safe, or unescaped output modes.
- Handlebars or similar engines: helpers permitting unescaped HTML output.
- Markdown/rich-text components: custom renderers and extension plugins.

Principles:

- Prefer text bindings and default auto-escaping.
- Do not disable escaping globally to fix display issues.
- Use raw HTML only for content cleaned according to a specific policy.
- Do not mark data as trusted just because it comes from the database.
- Review custom helpers, directives, and HTML-rendering components.
- Test actual output in the browser, not just the input object.

Data entered by administrators can also be compromised or misentered. Internal content or content stored in a database is no reason to skip sanitization when rendering as HTML.

## 11. Content Security Policy (CSP)

Content Security Policy is an additional defense layer that restricts script sources and certain execution behaviors in the browser. CSP does not replace fixing XSS, but can reduce impact when an output path is missed.

A modern policy typically aims to:

- Use a random per-response nonce or hash for approved inline scripts.
- Restrict script-src to necessary sources.
- Avoid unsafe-inline and unsafe-eval if the application can operate without them.
- Consider object-src 'none', base-uri 'self', and appropriate frame-ancestors.
- Use report-to or equivalent reporting mechanisms to observe violations.
- Deploy Content-Security-Policy-Report-Only first to evaluate impact.
- Monitor and remove script sources that are no longer needed.

Illustrative example of a policy to tailor to the architecture:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-{RANDOM_PER_RESPONSE}'; object-src 'none'; base-uri 'self'; frame-ancestors 'self'
~~~

Nonces must be unpredictable, freshly generated per response, and attached strictly to permitted scripts. Do not use a static nonce in configuration or reuse one across multiple responses. Hashes are suitable only when script content is controlled and stable.

Do not copy a sample policy into production without inventorying CDNs, analytics, identity providers, and legitimate scripts. Overly broad CSPs reduce effectiveness; overly strict CSPs deployed without testing can break functionality.

## 12. Trusted Types and Controlling DOM XSS

Trusted Types is a browser mechanism that helps applications restrict passing plain strings into certain sensitive DOM sinks. When enforcement is enabled, sinks such as innerHTML can require values created via a registered policy.

How to apply:

1. Inventory DOM sinks currently in use.
2. Replace occurrences where possible with textContent or safe DOM APIs.
3. Where HTML is required, create a centralized policy using a maintained sanitizer.
4. Enable Trusted Types in report or test mode first.
5. Fix code paths still passing raw strings directly into sinks.
6. Enable enforcement and monitor violations.

Trusted Types helps reduce DOM XSS caused by code accidentally passing strings into sinks, but does not make content safe on its own. A policy allowing every string or a misconfigured sanitizer can still open paths to XSS. Grant TrustedHTML creation privileges only to modules with clear responsibility.

## 13. MIME Types, CORS, and Script Distribution

Servers must return MIME types matching the content type. JavaScript is typically served with a registered JavaScript MIME type, while API data should use application/json. Setting X-Content-Type-Options: nosniff helps prevent browsers from MIME-sniffing in supported cases.

Points to audit:

- Do script endpoints return the proper MIME type?
- Do JSON endpoints return application/json without unnecessary JSONP?
- Is CORS controlled for sensitive data?
- Do cross-origin scripts use integrity where appropriate?
- Can the CDN mistakenly return personalized responses under a shared cache key?
- Are JavaScript responses cached or shared across tenants?
- Are version control and rollback available for script bundles?

CORS is not a mechanism that blocks all ways of loading cross-origin scripts. CORS policies primarily govern response reading in specific contexts; whether a page can reference a script from another source depends on script loading rules and CSP. Do not use CORS as a substitute for CSP, script source control, or output encoding.

## 14. JSONP and Dynamic JavaScript Endpoints

JSONP is a legacy technique using script tags to load cross-origin data by wrapping data in a callback invocation. Example response format:

~~~javascript
callbackName({"status":"ok","count":3});
~~~

Because the browser executes the response as JavaScript, JSONP carries higher risk than standard JSON endpoints. If an attacker controls the callback or the wrapped data is unsafe, the response can produce unintended behavior in the origin of the page loading the script.

Prefer replacing JSONP with properly configured CORS and JSON endpoints. If JSONP must be maintained for compatibility:

- Allow callbacks strictly by syntax and a tight allowlist.
- Do not insert arbitrary callbacks into responses.
- Do not place sensitive data in responses loadable as scripts from other origins.
- Control caching, authentication, and access permissions.
- Maintain a sunset plan and track remaining consumers.
- Test responses after data serialization.

Similarly, endpoints returning JavaScript per tenant or user require thorough review. If the content is only configuration data, return JSON. Do not use JavaScript responses merely to avoid writing a structured data API.

## 15. Source Maps, Debug Output, and Sensitive Information

Source maps help developers debug minified bundles, but can expose filenames, module structures, internal paths, comments, and sometimes source code. Debug endpoints or bootstrap scripts can also inadvertently contain configurations not intended for clients.

Check:

- Are source maps public or provided only to a controlled error-monitoring system?
- Do bundles contain API keys, secrets, tokens, or internal environment details?
- Are debug flags enabled in production?
- Are error responses or stack traces embedded into JavaScript?
- Are feature flags or administrative endpoints exposed?
- Are build artifacts scanned for secrets before publishing?
- Do CDNs and artifact registries have appropriate access permissions?

Everything sent to the browser can be viewed by the user. Do not place server-side secrets inside JavaScript, even when files are minified or obfuscated.

## 16. Testing JavaScript Responses and Browser Output

Testing should combine source-to-sink review, response inspection, bundle analysis, and browser behavior verification in authorized environments.

Test categories:

1. **Response type:** check Content-Type, charset, cache headers, and nosniff.
2. **Reflected data:** verify queries, paths, headers, and bodies cannot break out of script or HTML contexts.
3. **Stored content:** test stored data when displayed across multiple roles and users.
4. **DOM source-to-sink:** audit location, storage, postMessage, and API responses flowing to DOM sinks.
5. **Template escaping:** verify auto-escaping and points using raw HTML.
6. **JSON embedding:** confirm serializers and embedding approaches prevent data from closing script contexts.
7. **Script loader:** confirm script sources and dynamic imports reside in an allowlist.
8. **CSP:** check nonces/hashes, violation reports, and necessary directives.
9. **Trusted Types:** inspect sinks and policies if supported by the application.
10. **Cache isolation:** verify per-user/tenant scripts or bootstrap data are not improperly shared.
11. **Dependency integrity:** check packages, bundles, source maps, and distribution sources.
12. **Error handling:** ensure responses contain no stack traces, secrets, or internal data.

Test results must document endpoint, origin, role, data source, sink, preconditions, expected result, and evidence. Do not test against out-of-scope systems or use real personal data unnecessarily.

## 17. Example: Profile Page Reflecting Display Name

A profile page receives displayName from an API and inserts it into a dynamically generated HTML snippet. Since the name is stored in the database, the development team assumes the data is trusted. However, users can change their own names, or data can be imported from an external system.

Source-to-sink flow:

1. User updates displayName.
2. Server stores the value in the database.
3. API returns displayName in JSON.
4. Frontend receives the data.
5. Component passes the string into innerHTML.
6. Browser parses the string as markup.

Hardening steps:

- Server validates type, length, and business rules for displayName.
- API returns data as JSON with an explicit schema.
- Frontend displays it using textContent or framework text bindings.
- If rich text is needed, use a sanitizer with an allowlist and a dedicated policy.
- Do not treat database data as trusted HTML.
- Enable an appropriate CSP and consider Trusted Types to reduce dangerous sinks.
- Add tests for reflected data and previously stored data.
- Record source, sink, owner, and test evidence in the inventory.

The core fix is keeping displayName as data throughout the flow. Validation enforces business rules; safe rendering prevents the browser from interpreting the string as markup or code.

## 18. Change Management and Responsibilities

JavaScript responses change when new frontends are built, dependencies added, templates modified, bootstrap APIs updated, or CSPs changed. Every change can introduce new sources or sinks.

Trigger a review when:

- Adding endpoints returning JavaScript or modifying JSONP.
- Adding dynamic data to inline scripts or HTML templates.
- Using new DOM APIs such as innerHTML, srcdoc, or dynamic script loaders.
- Adding Markdown, rich-text, or template rendering libraries.
- Changing CSP, nonces, hashes, or Trusted Types policies.
- Adding CDNs, analytics, tag managers, or external script sources.
- Modifying response schemas containing sensitive data.
- Enabling source maps or debug output in production.
- Changing origins, CORS, or cache policies.

Each flow needs a technical owner, data source, sink, output rules, CSP policy, test coverage, and review evidence. Frontend, backend, platform, and security teams must coordinate because bugs can sit at the boundary between server responses and browser data consumption.

## 19. Monitoring Metrics

Metrics that can evaluate JavaScript response management quality:

- **Percentage of response endpoints classified:** endpoints with documented MIME type, origin, owner, and content type.
- **Percentage of critical source-to-sink flows inventoried:** data flows to DOM or script sinks reviewed.
- **Number of remaining dangerous sinks:** innerHTML, eval, document.write, or raw templates lacking approved controls.
- **Percentage of templates using default escaping:** reflects reliance on framework safety mechanisms.
- **Percentage of JSON endpoints returning proper Content-Type:** separates data from script responses.
- **CSP enforcement rate:** applications deploying enforced and monitored CSP.
- **CSP and Trusted Types violation counts:** categorized by source and owner.
- **Percentage of bundles checked for dependencies and secrets:** reflects frontend supply chain controls.
- **Remediation time for XSS/output encoding findings:** from confirmation to verified fix evidence.
- **Percentage of flows with regression tests:** critical source-to-sink paths tested periodically.

Do not use raw CSP report counts alone to gauge security posture. Reports can come from browser extensions, legitimate content, or misconfigured policies. Triage and correlate them with requests, endpoints, and owners.

## 20. Common Pitfalls

- **Concatenating data into JavaScript source:** breaks the boundary between data and code.
- **Using one escape function for all contexts:** HTML, JavaScript, CSS, and URLs have different rules.
- **Trusting data in the database:** stored data can still be controlled by users or external systems.
- **Using innerHTML for text:** causes browsers to parse data as markup.
- **Passing arbitrary URLs to script loaders:** can load and execute unintended code.
- **Assuming JSON is automatically safe:** JSON can still cause XSS when passed to the wrong sink.
- **Treating CSP as an XSS fix:** CSP is an additional defense layer; output must still be safe.
- **Using static nonces:** defeats the script-injection prevention purpose of nonces.
- **Maintaining uncontrolled JSONP:** turns data endpoints into executable JavaScript.
- **Embedding secrets in bundles:** any data sent to the browser can be viewed by users.
- **Skipping raw HTML escape hatches:** misses paths bypassing framework auto-escaping.
- **Ignoring source maps and debug output:** exposes internal information in production.

## 21. Practical Checklist

When designing or reviewing JavaScript responses, verify:

- [ ] Static script files, bundles, inline scripts, JSON, and dynamic JavaScript endpoints are classified?
- [ ] Sources and sinks are identified on both the server and browser?
- [ ] Untrusted data is kept separated from JavaScript source?
- [ ] Data APIs return JSON with an appropriate Content-Type rather than unnecessary JavaScript/JSONP?
- [ ] If embedding JSON in HTML, do serializers and escaping protect script boundaries?
- [ ] Displayed data uses textContent or safe text bindings?
- [ ] innerHTML, outerHTML, insertAdjacentHTML, eval, and document.write sinks are eliminated or controlled?
- [ ] URLs, script loaders, and dynamic imports have valid source allowlists?
- [ ] Template engines enable auto-escaping and raw HTML escape hatches are reviewed?
- [ ] CSP uses per-response nonces/hashes and avoids overly broad script sources?
- [ ] Trusted Types are considered for applications with complex DOM sinks?
- [ ] Content-Type, CORS, caching, and nosniff are properly configured?
- [ ] Legacy JSONP is replaced or restricted with a sunset plan?
- [ ] Bundles, source maps, dependencies, and build artifacts are scanned for secrets?
- [ ] Logs and error responses avoid sensitive data?
- [ ] Reflected, stored, DOM XSS, and regression tests exist for source-to-sink paths?
- [ ] Owners and inventories are updated when endpoints, templates, scripts, or CSP change?

JavaScript responses are a sensitive part of the output and browser attack surface because the browser can execute content with the privileges of the origin loading it. When data is kept separate from code, output is contextually encoded, safe DOM APIs are preferred, script sources are restricted, and source-to-sink flows are tested, organizations can reduce XSS risks and limit the impact of rendering flaws in web applications.
