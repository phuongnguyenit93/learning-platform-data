# Reflected output: Identifying and Protecting Data Echoed Back to the Browser

Web applications frequently pass data from a request back into the response to display search results, error messages, filters, account names, paths, or operation statuses. For instance, a user submits a search keyword and the results page displays that keyword again; a login form shows a message when a username is invalid; or an error page shows part of the requested URL. Echoing data back is normal functionality, but if untrusted data is placed into HTML or a browser execution context without proper handling, the application can introduce **reflected cross-site scripting (reflected XSS)**.

**Reflected output** is data from a request or external source echoed in an application response. Reflection itself is not always a vulnerability. Risk arises when the browser interprets that data as markup, attributes, URLs, JavaScript code, or executable content rather than plain text. A page echoing malicious data in an unsafe context can cause the browser to execute actions under the application's origin, with the privileges and session of the visiting user.

Within the `SECURITY_SECURITY_DESIGN_ATTACK_SURFACE` module, reflected output must be inventoried as part of the browser attack surface. Data sources, paths through servers and templates, final display contexts, client-side DOM sinks, browser protection policies, and test evidence must all be identified. The goal is to ensure untrusted data is always interpreted according to its exact context while uncovering unprotected reflection paths.

## 1. Reflected Output and Reflected XSS

A simple reflection flow:

1. A user sends a request containing a parameter, path, or header.
2. The application reads the data from the request.
3. The data is placed into a template, message, error page, or response.
4. The browser parses the response according to HTML, JavaScript, CSS, or URL rules.

If the application places an untrusted value inside an HTML text region and HTML-encodes it properly, the browser renders the value as text. If the application concatenates the value into raw HTML, part of the data can be interpreted as tags or attributes. If the data is placed in a JavaScript, CSS, or URL context, the protective rules differ from HTML text.

**Reflected XSS** is the case where actor-controlled data is reflected in a response and the browser interprets it as executable content. A common scenario is an actor crafting a URL containing special data and luring a victim into opening it. The server responds with a page containing the reflected data; if the context is unsafe, code can execute in the application's origin.

Not every reflected value is XSS. A string returned inside pure JSON, a properly HTML-encoded text snippet, or a value appearing solely in server logs does not automatically create XSS. Determine whether a browser receives the response, which parser is used, which sink the data enters, and whether it can break out of the data context into structure.

### 1.1. Distinguishing Reflected, Stored, and DOM-Based XSS

| Type | Data source and lifecycle | High-level example |
|---|---|---|
| **Reflected XSS** | Data from a request is echoed immediately in that request's response | Results page reflects a search keyword inside unencoded HTML |
| **Stored XSS** | Data is persisted and later displayed to users in subsequent requests or other sessions | Malicious comment content stored in a database and rendered on an admin page |
| **DOM-based XSS** | Client-side JavaScript reads data from browser sources and passes it to an unsafe DOM sink | Script reads `location.hash` and assigns it directly to `innerHTML` |

These types can combine. A value from a query string may be reflected by the server into HTML, and then further processed by client-side JavaScript. During investigation, classify by actual data path and sink rather than relying solely on endpoint names.

## 2. Data Sources That Can Be Reflected

Query parameters are not the only input source. Any data controllable by the caller or external parties must be treated as untrusted until verified.

| Source | Example appearances | Things to check |
|---|---|---|
| Query string | Search keywords, filters, tabs, messages | Is it inserted into HTML or scripts? |
| Path parameter | Slugs, resource names, dynamic routes | Is it used in titles, breadcrumbs, or error messages? |
| Form/body | Display names, user inputs, search fields | Is it echoed back when validation fails? |
| HTTP header | `User-Agent`, `Referer`, custom headers | Do debug or error pages display headers? |
| Cookie | UI preferences, state values | Is it used directly to build markup? |
| Third-party data | Vendor names, webhook messages, API descriptions | Is it mistakenly treated as trusted because it comes from a partner? |
| URL fragment | `location.hash` in the browser | Does JavaScript read the fragment and place it in the DOM? Fragments are typically not sent to the server in HTTP requests |
| Error details | Route names, parameters, upstream messages | Do exceptions or user-controlled data get reflected? |

Data sources can undergo multiple transformations: URL decoding, Unicode normalization, JSON parsing, string concatenation, template rendering, or client-side routing. Record the value at each critical boundary. If a gateway and an application decode or normalize differently, the same string may be interpreted differently across layers.

## 3. Identify the Output Context Before Handling

Safe handling depends on how the browser interprets the data's position. No single encoding function works for every context. The key rule is **apply context-aware output encoding at the moment data enters the sink**.

Common contexts:

1. Text content inside an HTML element.
2. Value of an HTML attribute.
3. URL inside `href`, `src`, `action`, or navigation attributes.
4. String or data embedded inside JavaScript.
5. Value placed into CSS.
6. JSON data read by a client and displayed in the DOM.
7. Formatted HTML content intentionally supplied by users.

An HTML-encoded string is not automatically safe when placed into JavaScript or a URL. Likewise, URL encoding does not replace HTML attribute encoding if the URL sits inside an HTML attribute. Identify which parser processes the value next and apply rules for that parser.

## 4. HTML Text Context

When displaying data inside the text content of an HTML element, characters with structural meaning must be encoded as HTML entities. At minimum, handle `&`, `<`, and `>`; when sharing a function across contexts, double and single quotes should also be encoded.

Unsafe template example:

```html
<p>Search results: {{ rawSearchTerm }}</p>
```

If `rawSearchTerm` is inserted verbatim, the browser may parse markup characters as HTML structure. Safer example when the template engine supports auto-escaping:

```html
<p>Search results: {{ searchTerm }}</p>
```

In this example, `{{ ... }}` must be the auto-escaping syntax of the engine in use. Template syntax varies by framework; verify that auto-escape configuration is actually enabled. Do not use `raw`, `safe`, `html` helpers, or escaping-bypass mechanisms on untrusted data.

When constructing DOM nodes with JavaScript, prefer `textContent` or `createTextNode`:

```javascript
const message = document.querySelector("#message");
message.textContent = searchTerm;
```

`textContent` inserts data as text. Avoid assigning untrusted data to `innerHTML`, `outerHTML`, `insertAdjacentHTML`, or `document.write` when there is no need to generate controlled markup.

## 5. HTML Attribute Context

Values inside HTML attributes must be placed inside quotes and properly encoded. Do not create unquoted attributes by concatenating input strings. Avoid passing untrusted data into event attributes such as `onclick`, `onerror`, `onload`, or attributes capable of executing scripts.

Structurally safe template example:

```html
<input type="text" name="q" value="{{ searchTerm }}">
```

Requirement: the template engine must HTML-attribute-escape the value and keep the attribute structure fixed. Do not generate attribute names from caller data. Do not put arbitrary strings into event attributes or attributes with execution semantics.

With DOM APIs, use specific properties and validated data. Example setting an input value:

```javascript
const field = document.querySelector("#search-term");
field.value = searchTerm;
```

If setting attributes dynamically is required, allowlist attribute names and validate values according to attribute semantics. Do not assume `setAttribute` is safe for every attribute name; `setAttribute("onclick", untrustedValue)` can still create a dangerous handler.

## 6. URL Context and Redirects

URLs in `href`, `src`, `action`, `formaction`, or `location` require two separate steps:

1. **Validate URL by purpose:** do the scheme, hostname, port, path, and destination fall within permitted bounds?
2. **Context-appropriate encoding:** if the URL is placed in an HTML attribute, subsequently HTML-attribute-encode the entire value after the URL has been validated.

Do not merely URL-encode a string and assume it is safe. A URL can be syntactically valid yet use a disallowed scheme or point to an untrusted hostname. For external navigation links, typically permit only `https` (and `http` if genuinely required by the product). Reject executable schemes such as `javascript:` and unsupported formats. When restricting to specific domains, compare the parsed hostname against an exact allowlist; do not use naive substring checks like `endsWith` lacking domain boundaries.

Structurally safe example:

```html
<a href="{{ validatedHttpsUrl }}">Open document</a>
```

Here `validatedHttpsUrl` must be parsed and checked for scheme/host per policy, then encoded by the template engine for the HTML attribute. Do not take arbitrary URLs from requests and insert them straight into `href`.

For URLs with dynamic components, encode each component in its proper position (path segment, query value) using standard URL APIs. Do not blindly encode the entire URL, which can alter delimiters and semantics. Do not concatenate user strings directly into the hostname, scheme, or authority portions.

### 6.1. Reflected Output and Open Redirect

A `returnUrl`, `next`, or `redirect` parameter can be reflected into the `Location` header or used in JavaScript navigation. If the application permits redirecting to caller-controlled domains, this can constitute an **open redirect**. Open redirect is distinct from XSS, though both can originate from the same input field and support phishing or other attack chains.

To reduce risk, prefer internal destination codes or validated relative paths. If redirecting to external domains is needed, use an exact hostname allowlist and verify the scheme. Do not automatically trust a URL simply because it begins with the organization's domain; userinfo forms, lookalike subdomains, encoded delimiters, and nested redirects can mislead naive string checks.

## 7. JavaScript Context

Embedding untrusted data directly into JavaScript code is one of the hardest contexts to defend. Data can be interpreted as quotes, delimiters, expressions, or code snippets if concatenated improperly.

Unsafe example:

```html
<script>
  const searchTerm = "{{ searchTerm }}";
</script>
```

Standard HTML escaping is not necessarily safe for JavaScript string contexts. A better approach is to avoid embedding data into inline scripts altogether. Deliver data through a separate JSON endpoint, then have the client parse the JSON and use `textContent` or safe DOM APIs to display it.

If architecture forces embedding JSON data into HTML, use a dedicated serializer and escaping mechanism specifically designed for embedding within HTML script contexts. In particular, handle the `<` character so that a `</script>` sequence cannot close the script element under HTML parser rules; depending on implementation, `>`, `&`, U+2028, and U+2029 may also require handling per serializer and context. `JSON.stringify` alone is not always sufficient for safe embedding inside script tags.

Do not use `eval`, `new Function`, `setTimeout(string)`, or `setInterval(string)` with input data. JSON data should be parsed with `JSON.parse` or standard APIs, then validated against a schema before use.

## 8. CSS Context

Do not place untrusted data directly into CSS, selector names, style declarations, or URLs inside CSS. CSS has its own syntax and interpretation rules; HTML encoding does not protect every position inside styles.

Prefer:

- Using fixed CSS classes and choosing classes from an allowlist.
- For numeric values like width or position, parsing as numeric types, enforcing min/max bounds, and appending fixed units in code.
- For colors, picking from a defined palette of color codes rather than accepting arbitrary CSS strings.
- Never concatenating data into `<style>`, `style` attributes, or CSS `url(...)`.
- If custom themes must be supported, using a restricted data structure and mapping to controlled CSS variables.

For example, instead of setting `style="color: USER_VALUE"`, validate an enum value such as `primary`, `warning`, or `muted`, then map it to a fixed CSS class.

## 9. JSON Responses and Data Displayed on the Client

An API returning JSON does not automatically cause XSS simply because the response contains special strings. Browsers and clients must process responses using the proper media type and DOM APIs.

Principles:

- Return `Content-Type: application/json` for JSON responses and use a standard serializer.
- Never serve sensitive JSON as HTML or JavaScript merely for display convenience.
- Configure `X-Content-Type-Options: nosniff` to reduce browser MIME-sniffing in supported situations.
- When the client receives JSON, parse via `response.json()` or a standard parser.
- Display fields using `textContent`, input `.value`, or framework components with default escaping.
- Never pass JSON strings or fields inside JSON into `innerHTML` without separate handling.

Client example:

```javascript
const response = await fetch("/api/search?q=" + encodeURIComponent(searchTerm));
const result = await response.json();

document.querySelector("#result-title").textContent = result.title;
```

The fact that a response is JSON does not protect the application if the client subsequently puts `result.title` into raw HTML. Risk depends on the final sink.

## 10. DOM Sinks and Browser Processing Flows

Even when the server does not reflect data in HTML, client-side JavaScript can read URLs, fragments, `postMessage`, storage, or API data and pass them to dangerous sinks. When reviewing the browser surface, inspect both server-rendered output and client-side DOM manipulation.

| Sink/API | Safer usage |
|---|---|
| `textContent` | Displays data as plain text |
| `createTextNode` | Creates a text node instead of parsing HTML |
| `input.value` | Sets form control values |
| `innerHTML` / `outerHTML` | Avoid with untrusted data; if HTML is needed, sanitize with a dedicated library |
| `insertAdjacentHTML` | Avoid raw data; use DOM construction or a sanitizer |
| `document.write` | Avoid in modern applications, especially with dynamic data |
| `eval` / `new Function` | Never use with data received from requests or APIs |
| String-based `setTimeout` / `setInterval` | Pass callback functions instead of code strings |
| `location` / `window.open` | Validate URLs, schemes, and destinations against an allowlist |
| `setAttribute` | Control attribute names and validate per semantics; avoid event handlers |

Modern frameworks typically auto-escape when rendering text, but this protection can be bypassed via raw HTML APIs, special directives, or custom components. Identify the exact library and version rather than relying solely on the framework name.

### 10.1. Common DOM Sources

Data sources can include `location.search`, `location.hash`, `document.referrer`, `window.name`, `postMessage`, `localStorage`, `sessionStorage`, and API responses. URL fragments are generally not sent to the server in HTTP requests; if scripts read fragments and place them in the DOM, that is a DOM-based XSS path requiring separate review.

With `postMessage`, verify the `origin` of the message sender, message structure, data types, and action permissions before processing. Never trust a message simply because it comes from an open frame or window within the same user workflow.

## 11. Sanitization When Products Need to Permit HTML

Some features must render formatted user-generated content, such as product descriptions, articles, or comments with links. In this case, encoding all HTML displays markup as text and strips formatting. **HTML sanitization** via a dedicated library with an allowlist of elements, attributes, and URL schemes may be required.

Sanitization differs from output encoding:

- **Output encoding** converts data into safe text within a specific context.
- **Sanitization** parses HTML and strips disallowed structures/attributes in intentional HTML content.

Do not write custom sanitizers with regex or simple string replacements. HTML involves complex parsers, entities, namespaces, attributes, and nested structures. Use a maintained, regularly updated library configured to minimal requirements.

When using a sanitizer:

- Permit only essential elements, such as paragraphs, lists, and links.
- Strip event handlers, scriptable URLs, embeds, forms, and unnecessary elements.
- Validate link and image source schemes.
- Disallow arbitrary styles unless needed by the product.
- Sanitize at the boundary prior to storage or prior to rendering per the chosen architecture; avoid permanently labeling uncleaned data as "safe" if policies may change.
- Do not reuse sanitized content in other contexts such as JavaScript, CSS, or URLs.
- Test the sanitizer when upgrading libraries and configurations.

If user-supplied HTML is not needed, the safer and simpler choice is storing data as plain text and rendering with output encoding.

## 12. Template Engines and Server-Side Rendering

Template engines typically provide auto-escaping mechanisms, though exact behavior depends on engine, configuration, and data position. A template may auto-escape HTML text yet remain unsafe if data enters JavaScript, CSS, or URLs.

During review:

- Verify auto-escape is enabled for actual templates and files.
- Search for escaping-bypass APIs such as `safe`, `raw`, `unsafeHTML`, or equivalents.
- Do not mark request data as "trusted HTML" merely to avoid display glitches.
- Use context-appropriate helpers rather than applying one HTML escape function to all sinks.
- Inspect shared layouts, partials, components, email templates, and error pages.
- Ensure upstream messages or exceptions are never inserted directly into templates.
- Test both SSR pages and content hydrated/modified after JavaScript runs.

For multilingual applications, error messages and localized strings must also be treated as output. Translation strings can contain placeholders; ensure substituted values are escaped at render time rather than concatenating HTML prior to translation.

## 13. Security Headers and Defense in Depth

Context-aware output encoding is the primary control preventing data from being interpreted as code. Security headers add a mitigation layer if an output path is missed.

### 13.1. Content Security Policy (CSP)

CSP lets a website declare which sources of scripts, styles, images, frames, and other resources are permitted to load or execute. A strict CSP can reduce the impact of certain XSS flaws, especially when using nonces or hashes for approved scripts and avoiding `unsafe-inline`/`unsafe-eval`.

Illustrative example of a policy to tailor per application:

```http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; script-src 'self' 'nonce-{RANDOM_PER_RESPONSE}'
```

Nonces must be randomly generated per response, bound to approved scripts, and never statically reused. The example above omits directives that many applications require; `connect-src`, `img-src`, `style-src`, `form-action`, or an appropriate frame policy may be needed. Deploy in Report-Only mode to observe violations before enforcing if the application has many integrations.

CSP does not replace output encoding, sanitization, or DOM sink controls. Avoid `unsafe-inline` and `unsafe-eval` without evaluated justification; those exceptions substantially weaken policy effectiveness.

### 13.2. Related Headers

| Header | Purpose |
|---|---|
| `Content-Type` | Declares the accurate content type, e.g., `text/html; charset=utf-8` or `application/json` |
| `X-Content-Type-Options: nosniff` | Restricts browsers from MIME-sniffing content types in supported situations |
| `Content-Security-Policy` | Limits browser resource sources and execution |
| `Referrer-Policy` | Restricts URL details sent in `Referer` |
| `Strict-Transport-Security` | Instructs the browser to use HTTPS for the host over the policy duration |
| `frame-ancestors` in CSP | Controls which websites can embed the page in a frame |

The `X-XSS-Protection` header is a legacy mechanism and should not be relied upon as a modern protection. Several browsers have dropped support or no longer recommend it. Focus on output encoding, CSP, Trusted Types where appropriate, and removing unsafe DOM sinks.

### 13.3. Trusted Types

Trusted Types is a browser mechanism helping control passing strings into certain sensitive DOM sinks through policies generating trusted data types. When supported and enforced appropriately, it helps detect or block uncontrolled string flows entering sinks like `innerHTML`.

Trusted Types does not sanitize content automatically. Policies must use a reliable sanitizer and must never create a policy that "trusts any string." Evaluate browser support, libraries, and existing components before enabling enforcement.

## 14. Controlled Verification of Reflected Output

Reviews should begin by identifying reflection points and contexts, then inspecting how the browser parses responses. Conduct testing only on authorized applications and environments; prefer staging, test accounts, and non-sensitive data.

### 14.1. Review Process

1. **Define scope:** hostnames, routes, templates, APIs, and environments in scope.
2. **Inventory sources:** queries, paths, bodies, headers, cookies, upstream data, and DOM sources.
3. **Trace data flows:** locate where values are read, decoded, normalized, concatenated, rendered, and inserted into the DOM.
4. **Identify contexts:** HTML text, attribute, URL, JavaScript, CSS, JSON, or rich HTML.
5. **Check encoding/sanitization:** verify the right function for the right context, auto-escape, and any disabled protection points.
6. **Check client-side sinks:** `innerHTML`, `document.write`, `eval`, `location`, `postMessage`, and raw HTML components.
7. **Check headers:** Content-Type, charset, CSP, Referrer-Policy, nosniff, and Trusted Types if used.
8. **Safe testing:** use harmless markers containing special characters to determine how data is echoed and parsed; never use payloads stealing cookies or performing real actions.
9. **Assess impact:** which users can be affected, origin privileges, accessible data, and reachable actions.
10. **Remediate and re-verify:** apply context-appropriate encoding/sanitization, eliminate dangerous sinks, and test valid functionality as well.

### 14.2. Evidence to Collect

- Sample requests with authentication credentials stripped.
- Response headers and relevant response snippets redacted.
- Data sources and paths to sinks.
- Parser context and observed DOM behavior.
- Framework/template engine, escaping configuration, and library versions.
- Effective security headers on the response.
- Test account, environment, timestamp, and test results.
- Route/template owner and remediation status.

Do not store URLs containing real tokens, cookies, session IDs, or personal data in reports. Never send test links containing executable content to users or out-of-scope systems.

## 15. Example: Search Page Reflecting a Query Parameter

Suppose an application has a `/search` page receiving parameter `q` and displaying the heading "Results for: ...". If the server concatenates `q` directly into the HTML response, data can be parsed by the browser as markup. If the page uses template auto-escaping properly, the value displays as plain text.

Safe example:

```html
<h1>Results for: {{ query }}</h1>
<input name="q" value="{{ query }}">
```

To be safe, the template engine must escape separately for HTML text and HTML attributes according to context. Do not use raw HTML helpers. If the page uses JavaScript to update the heading after receiving JSON, assign `textContent` rather than `innerHTML`.

Client-side example:

```javascript
const params = new URLSearchParams(window.location.search);
const query = params.get("q") ?? "";

document.querySelector("#search-heading").textContent = `Results for: ${query}`;
```

Here the query string is read in the browser and placed into a text node. If the same value is used for a URL, HTML attribute, or rich text, validate and process it for the new context; do not reuse output processed for a different context.

## 16. Inventorying the Reflected Output Surface

The inventory should connect data sources with responses and sinks. A record can use the following fields:

| Field | Information to record |
|---|---|
| Surface ID | Route, template, or component identifier |
| Application/owner | Application and responsible team |
| Source | Query, path, body, header, cookie, upstream, or DOM source |
| Endpoint/view | Route, page, component, or API response |
| Output context | HTML text, attribute, URL, JavaScript, CSS, JSON, or rich HTML |
| Sink | Template variable, DOM API, redirect, script, or style insertion |
| Protection | Auto-escape, context encoder, sanitizer, allowlist, or Trusted Types |
| Client behavior | Framework, hydration, DOM manipulation, and third-party scripts |
| Headers | Content-Type, CSP, nosniff, Referrer-Policy, and related policies |
| Authentication | Users/roles able to access the page and origin privileges |
| Data sensitivity | Whether reflected data contains personal info, tokens, or internal data |
| Evidence | Redacted request/response, source code reference, and test result |
| Remediation | Action, owner, status, and re-verification date |

Do not record cookie values, sessions, tokens, or sensitive payloads in the inventory. Storing field names, contexts, code paths, and redacted evidence is sufficient for traceability in most cases.

## 17. Handling Discovered Reflected XSS

When confirming an unsafe reflection path:

- Identify the exact source, route, template/DOM sink, and browser context.
- Determine who can send the request and which user groups can be impacted.
- Eliminate concatenating untrusted data into HTML/script/style; use text nodes or template auto-escaping.
- For intentional HTML content, apply a dedicated allowlist-based sanitizer.
- For URLs, validate scheme/host/redirect destination and attribute-encode for the context.
- Audit all copies of templates/helpers/components sharing the sink.
- Deploy CSP and appropriate headers as an added mitigation layer.
- Inspect logs, error reports, and telemetry to check whether tokens or sensitive data were exposed.
- Add regression tests for special characters, unknown fields, and relevant contexts.
- Update the inventory, owner, and post-remediation evidence.

If there is evidence that XSS was exploited, handle via the incident response process: assess affected sessions and accounts, revoke at-risk sessions/tokens, check for anomalous actions, and notify per organizational policy. CSP does not replace this investigation step.

## 18. Common Pitfalls

- **Validating input only and assuming output is safe:** format-valid data can still contain dangerous structural characters in another context.
- **Using one encoding function for every context:** HTML, attribute, URL, JavaScript, and CSS follow different rules.
- **Trusting template engines to escape in all cases:** raw helpers, custom components, or script contexts can bypass auto-escape.
- **Using `innerHTML` to display text:** causes the browser to parse data as markup.
- **Assuming JSON responses are always safe:** the client may pass JSON fields into dangerous DOM sinks.
- **Encoding URLs without validating scheme/host:** executable URLs or off-domain redirects can still be accepted.
- **Writing custom HTML sanitizers with regex:** fails to handle full HTML syntax and parser rules.
- **Relying on `HttpOnly` or CSP instead of output encoding:** these are different defense layers and do not fix every reflection path.
- **Forgetting headers, error pages, and admin UIs:** less-noticed display paths can still reflect data.
- **Checking only server responses:** DOM-based sinks can appear after JavaScript processes data.
- **Neglecting third-party libraries:** embedded widgets, analytics, or components can introduce additional DOM sinks.
- **Skipping testing after upgrading frameworks/sanitizers:** configuration changes can drop auto-escaping or alter behavior.

## 19. Self-Check

1. How does reflected output differ from reflected XSS? Why is not every reflected value a vulnerability?
2. Why cannot HTML text encoding be used in place of JavaScript or URL encoding?
3. How does passing a query string value into `innerHTML` differ from passing it into `textContent`?
4. When placing a URL into `href`, which properties must be verified beyond HTML attribute encoding?
5. Why is `JSON.stringify` alone not always enough when embedding data inside a `<script>` tag?
6. When is HTML sanitization required instead of output encoding? Why should you not write a regex-based sanitizer?
7. How do CSP and Trusted Types complement output encoding, and what are their limitations?
8. What information should a reflected output inventory record to connect source, context, and sink?

When you can answer these questions, you can identify reflected data in responses, distinguish XSS types, determine the context the browser will parse, and select appropriate encoding or sanitization controls. Maintaining a source-to-sink inventory, controlling DOM APIs, and applying security headers help reduce the browser attack surface as applications, templates, and integrations change.
