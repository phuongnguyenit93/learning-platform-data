# Reflected XSS: when request data is reflected as executable code in the browser

> **Chapter:** XSS and HTML injection  
> **Lesson:** Reflected XSS  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — learn about injection vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax. The module covers SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection; core techniques include parameterization, output encoding, testing, and context-aware defense.

## Learning objectives

After this lesson, learners will be able to:

1. Explain the mechanism of **reflected Cross-Site Scripting (reflected XSS)**, data sources, HTML sinks, and the conditions under which a browser interprets data as code.
2. Distinguish **reflected XSS**, **stored XSS**, **DOM-based XSS**, and **HTML injection without JavaScript** without conflating them.
3. Identify common input reflection points: query string, path, form body, search results, error pages, redirects/notifications, headers, or information returned by upstream services.
4. Select **context-appropriate output encoding**: HTML text, HTML attribute, JavaScript string, URL attribute, CSS, and DOM API.
5. Use template engines/frameworks to keep data in variable positions; avoid raw HTML APIs such as `innerHTML`, `dangerouslySetInnerHTML`, or `th:utext` with external data.
6. Understand the role and limitations of HTML sanitization, Content Security Policy (CSP), Trusted Types, cookie flags, and SameSite.
7. Write unit, integration, and browser tests to verify **no unintended execution**, while distinguishing false positive/false negative errors.
8. Apply threat modeling, least privilege, authorization, and response procedures when reflected XSS is discovered in a product.

## 1. What is Reflected XSS?

**Reflected XSS** is a type of Cross-Site Scripting in which data supplied by a user or another source via a **request** is **immediately included in the response** by the application without establishing a proper boundary between data and browser syntax. If the response places part of the data in an executable HTML/JavaScript position, the browser may interpret it as markup or code.

For example, a search page might display:

```text
You are searching for: laptop
```

If a developer builds HTML by directly concatenating `q` from the URL into the response, characters such as `<`, `>`, quotes, or tokens of an embedded language may be understood by the browser as **structure**, not merely as a search keyword.

The name **reflected** emphasizes that the payload travels from the **current request into the current response**, without necessarily needing to be stored in a database. A user can be led to a link containing unintended input, and their browser loads the response served by the trusted website.

**Key point:** XSS typically executes within the **origin and browsing session of the vulnerable website**, not on the server like SQLi or server-side template injection. Depending on the configuration and application, consequences can include reading page content, manipulating the DOM, performing actions with the session's permissions, spoofing the UI, or accessing application data that scripts in the origin are allowed to reach.

## 2. The source → reflection → browser sink model

```text
User's browser
       |
       | URL, query, path, form body, headers
       v
Server route/controller
       |
       | Read q, message, error, or other data
       v
Build HTTP response
       |
       +--------------------------+
       |                          |
       v                          v
Concatenate input into HTML Template/response API
or JavaScript source       places input as data
       |                          |
       v                          v
HTTP response has          Data is encoded
syntax created by input    per output context
       |                          |
       +-------------+------------+
                     |
                     v
              Browser parser
           HTML / JS / URL / CSS
                     |
           +---------+----------+
           |                    |
           v                    v
        Can execute         Displays data
           code             not as code
```

A typical reflected XSS has all of these elements:

1. **Untrusted source:** for example, parameter `q` from the URL.
2. **Dataflow:** the server receives and passes/transforms the value.
3. **Sink:** an output position in HTML, attribute, script, URL, or a string parsed by the browser as markup.
4. **Missing context-aware defense:** output is placed verbatim or encoded for the wrong context.
5. **Execution condition:** the browser encounters active syntax and active protection policies still permit that behavior.

**Reflection alone does not prove XSS.** A page that renders `<b>test</b>` verbatim as text reflects data, yet can be safe. To draw a conclusion, one must inspect **the position in the response and how the browser interprets it**.

## 3. How does Reflected XSS differ from other types of XSS?

| Type | Where does data travel to the sink? | When it occurs | Inspection point |
|---|---|---|---|
| **Reflected XSS** | Current request → current response | When the URL/form is visited/submitted | Server-side output context |
| **Stored XSS** | Input → DB/cache/queue → later response | When others view the saved record | Storage location and rendering location |
| **DOM-based XSS** | Client-side JavaScript reads sources like URL/hash and assigns to a DOM sink | When client script manipulates the DOM | Source/sink in the browser |
| **HTML injection** | Data becomes unintended markup | When the browser parses HTML | May lack script execution yet still corrupt UI |
| **SSTI** | Data becomes template engine syntax on the server | When the server compiles/renders source | Template source vs context data |

These categories are **not mutually exclusive**:

- The server may reflect a string into HTML and then client JavaScript passes that string through `innerHTML`.
- Data may have come via a request and then been saved in a database; when displayed later, that path is stored XSS.
- A server template engine with SSTI can generate HTML containing XSS; those are two interpreters and two different trust boundaries.

In this lesson, **reflected XSS** is the focus, while DOM XSS and stored XSS are used to point out adjacent boundaries that must be tested.

## 4. The browser is an interpreter, not just a plain text viewer

An HTTP response can be analyzed by the browser through multiple parsers:

- **HTML parser:** tags, attributes, entities, and DOM structure.
- **JavaScript parser:** `<script>` content, event handlers, code source received by a script loader.
- **URL parser:** values of `href`, `src`, `action`, and URL-related attributes.
- **CSS parser:** style attributes, stylesheets, selectors, and URL references.
- **SVG/MathML/HTML foreign content:** has its own grammar and behavior.
- **DOM APIs:** `innerHTML` and other APIs can cause a string to be parsed again as markup.

A value `<` that is safe inside a JavaScript string may not be safe if placed in HTML text. A string already escaped for HTML text may not be safe enough when embedded into a JavaScript literal or URL attribute.

**Defense must be placed at the output sink, matching the context**, not by merely calling a `sanitize(input)` function on receiving the request and using that string everywhere.

## 5. First example: a search page concatenating HTML directly

Suppose Node.js/Express has a search endpoint:

```javascript
app.get("/search", (req, res) => {
  const q = req.query.q || "";
  res.type("html").send(
    "<h1>Search results</h1>" +
    "<p>You are searching for: " + q + "</p>"
  );
});
```

If `q` is a string, the server concatenates it into an **HTML text context** without encoding. For example, in a test environment:

```text
/search?q=%3Cb%3Eprobe%3C%2Fb%3E
```

After decoding, the data has the form `<b>probe</b>`. An unsafe response can create a real `<b>` element instead of displaying literal `<b>probe</b>`.

This is a useful **HTML injection signal** to identify the data/markup boundary. It **does not by itself prove JavaScript execution**. During review, if the browser can still interpret an event-handler or script-capable markup created by the input, the impact can escalate to XSS.

A script-like value should only use a **harmless probe in an authorized local/staging environment**, with no need to implement behavior that reads cookies, sends requests to external parties, or modifies real resources.

### 5.1. Correct version for HTML text context

```javascript
const escapeHtml = require("escape-html");

app.get("/search", (req, res) => {
  const q = req.query.q;

  if (typeof q !== "string" || q.length > 200) {
    return res.status(400).json({
      error: "Invalid search query"
    });
  }

  const safeText = escapeHtml(q);

  res.type("html").send(
    "<h1>Search results</h1>" +
    "<p>You are searching for: " + safeText + "</p>"
  );
});
```

Here `escape-html` is an example of a library specialized for encoding **HTML text**. For a real application, prefer a **template engine/framework with default escaping** rather than manually concatenating HTML strings.

After encoding, the input `<b>probe</b>` can appear in HTML source as `&lt;b&gt;probe&lt;/b&gt;` and be displayed as **text**. The browser will not create a `b` element from that value in a normal text position.

**Important:** the encoding function above is not a universal solution for JavaScript source, URL schemes, CSS, or other DOM sinks.

## 6. Common sources of reflected input

Some sources receive less attention than query parameters:

| Source | Example in an application | Common mistake |
|---|---|---|
| **Query string** | `?q=...`, `?sort=...`, `?message=...` | Rendering raw search/filter values |
| **Path parameter** | `/products/:slug`, `/users/:name` | Inserting slug into title or breadcrumb |
| **Form body** | Form/validation error pages | Re-printing user-entered values unencoded |
| **HTTP headers** | User-Agent, Referer, forwarded headers | Debug page, admin console, log viewer echoing headers |
| **Error message** | Internal error code, failed request detail | Embedding message/raw exception into HTML |
| **Redirect status page** | “Redirecting to …” | Displaying destination URL unencoded/without allowlist |
| **Proxy/upstream content** | Filename, metadata returned by a service | Assigning wrong trust level to upstream data |
| **Localization placeholder** | Substituting keyword into translation | Concatenating raw HTML into template/i18n output |
| **Import/config** | Report name sent via request | Reading back and rendering directly |

A seemingly “internal” source can still contain content originating from a user or external system. The trust boundary lies in the **trustworthiness of the value with respect to the sink**, not just the variable name or whether the data passed through another service.

## 7. What conditions turn reflection into XSS?

A reflected string must satisfy several conditions before concluding XSS:

1. Data actually reaches a **response or DOM** parsed by the browser.
2. The data's position allows it to affect **HTML/JS syntax**, not only text.
3. Output escaping/sanitization fails to prevent that syntax.
4. The browser and active policies (such as CSP) allow the relevant behavior.
5. The attack path and target user can reach the request/response under the threat model.

For example:

- A response with `Content-Type: text/plain` and data as plain text generally has different handling from `text/html`; however, one must check the actual MIME type and sniffing behavior.
- If HTML has escaped `<` to `&lt;` in a text context, the string is no longer a tag.
- If input is assigned via `textContent`, the browser creates a text node rather than parsing markup.
- If input goes into `innerHTML`, the browser will parse markup; whether JS executes depends on how markup is created and browser policies, yet it remains an unsafe sink for external data.

**Do not use an HTTP `200` response or the mere presence of the word `script` in the response as sufficient proof of XSS.** You must examine how the parser actually processes that position.

## 8. Context 1: HTML text node

Example:

```html
<p>Keyword: USER_VALUE</p>
```

If `USER_VALUE` is untrusted data, characters such as `&`, `<`, `>`, and quotes as needed must be encoded by an appropriate library so unintended markup is not created.

Correct pattern in Jinja2:

```jinja2
<p>Keyword: {{ query }}</p>
```

When **HTML autoescape** is properly enabled, `query` is placed into the text context as data.

Pattern to avoid:

```jinja2
<p>Keyword: {{ query | safe }}</p>
```

The `safe` filter in Jinja2/MarkupSafe marks content as trusted safe HTML; if `query` comes from a user, it can **bypass encoding**. Running a template on the server does not automatically guarantee safe input reflection.

Good pattern with the DOM:

```javascript
const target = document.querySelector("#search-term");
target.textContent = queryFromUser;
```

`textContent` represents a string as text in the DOM. It differs from `innerHTML`:

```javascript
// Do not use with external data that has not passed an HTML sanitization policy.
target.innerHTML = queryFromUser;
```

**When the requirement is only to display text, using a text API is the clearest choice.**

## 9. Context 2: HTML attribute value

A page may reflect a query into a `value` attribute:

```html
<input name="q" value="USER_VALUE">
```

If a developer concatenates input into markup unencoded, a double-quote character can **terminate the attribute value** and shift the remainder into a new attribute structure. That is an **attribute breakout** scenario.

In HTML templates, do the following:

- Place attributes inside quotes.
- Use template engine **appropriate attribute encoding** (at minimum handling `&`, `<`, and appropriate quotes).
- Do not construct **attribute names** from user input.
- Do not build event-handler attributes `onclick`, `onerror`, etc., from external data.
- Do not pass raw HTML strings into an HTML parser when you only want to change a value.

Jinja2:

```jinja2
<form action="/search">
  <input type="search" name="q" value="{{ query }}">
</form>
```

In the browser, when an element already exists:

```javascript
const input = document.querySelector('input[name="q"]');
input.value = queryFromUser;
```

Here `value` is a **DOM property holding data**, not HTML source text. Setting the appropriate property usually avoids manual quote escaping.

**Do not use strings in HTML like `<div USER_VALUE>` and escape for text context**, because input in an **attribute name/structure** position is not a safely encoded attribute value. Structure must be allowlisted.

## 10. Context 3: URLs in href, src, and action

Some pages reflect URLs:

```html
<a href="USER_URL">View results</a>
```

HTML attribute encoding only prevents the value from **breaking out of quotes**; it **does not validate that the URL has a safe scheme/destination**. A URL may use a scheme or destination disallowed by the product.

Example policy for an internal link:

- Allow only relative paths within the application per contract.
- Or allow only `https:` with a hostname on a trusted allowlist, without blindly accepting arbitrary redirect URLs.
- Validate the URL using an **appropriate URL parser**, not just substring checks or simple regex.
- If linking to an external site, address open redirect, phishing, and corresponding `rel` attributes when opening a new tab.
- The HTML attribute value must still be encoded or set using an appropriate DOM API.

Node.js example allowing only an internal catalog path by numeric ID:

```javascript
function productHref(rawId) {
  if (!/^[0-9]{1,12}$/.test(rawId)) {
    throw new Error("Invalid product ID");
  }

  return "/products/" + encodeURIComponent(rawId);
}
```

Because the target path is chosen by the server, the user cannot switch to another scheme. This is business **validation + URL construction**, not a substitute for HTML attribute encoding if the URL is later inserted into HTML source.

**Use `encodeURIComponent` to build individual URL components**, not as HTML encoding or as a way to fix an untrusted full URL.

## 11. Context 4: JavaScript embedded in HTML

Incorrect pattern:

```html
<script>
  const query = 'USER_VALUE';
</script>
```

Data is placed directly into a **JavaScript string literal** while simultaneously residing inside an **HTML script element**. Two parsers are involved: the HTML parser determines the `<script>` boundary, then the JavaScript parser processes the content.

An unsafe solution is replacing quotes manually and assuming it suffices. Even if the JavaScript literal has proper escaping, if the data produces a closing `</script>` sequence in the HTML source, the HTML parser can still terminate the script element according to its own grammar.

**Prefer not embedding request data directly into executable JavaScript source.** Instead:

- Render data in encoded HTML text/attributes and read it via DOM APIs.
- Or send data as JSON from a separate endpoint with `Content-Type: application/json` and process it with JS after fetching.
- If JSON must be embedded in `<script>`, use **serialization and escaping suitable for both the HTML script context**, not plain `JSON.stringify` alone.

Example HTML page rendered by a template engine:

```html
<div id="search-term" data-query="TEMPLATE_ESCAPED_VALUE"></div>
```

JS:

```javascript
const el = document.getElementById("search-term");
const query = el.dataset.query;
document.getElementById("label").textContent = query;
```

In the example, `TEMPLATE_ESCAPED_VALUE` is a placeholder **encoded by the engine as an HTML attribute value**. `dataset` lets JS read data without evaluating it.

**Do not use `eval` or `new Function` to parse data**, as that creates an unintended interpreter/capability.

## 12. Context 5: JSON responses and client rendering

A backend API might return:

```json
{
  "query": "<b>probe</b>",
  "results": []
}
```

If the body is served with an appropriate JSON content type, it is **JSON data**, not automatically HTML/XSS. However, when the client does:

```javascript
const data = await response.json();
document.getElementById("query").innerHTML = data.query;
```

then the data enters the **DOM HTML parser** and can create HTML injection or DOM XSS. This is why dataflow must be traced **all the way to the final sink**.

Correct pattern:

```javascript
const data = await response.json();
document.getElementById("query").textContent = data.query;
```

Layers to use together:

- The API validates data types/sizes and returns JSON with the right content type.
- The client sets text with `textContent`/framework escaping.
- Restrict raw HTML APIs and code paths that mark data as trusted.
- User authentication and authorization on API results are independent of XSS prevention.

JSON encoding validates data according to JSON grammar. **JSON data does not imply safety when later passed to `innerHTML`, script source, CSS, or a URL sink.**

## 13. Context 6: CSS and styles

Example of what not to concatenate input into:

```html
<div style="color: USER_COLOR">Content</div>
```

CSS has its own grammar. A CSS value can affect URL references, loaded resources, layout, and UI overlay capabilities depending on the property/browser. CSS injection does not mean JavaScript executes in every case on modern browsers, but it can still cause harm or open another sink.

If the product lets users pick a color, **use an allowlist/narrow data type**:

```javascript
const COLORS = Object.freeze({
  red: "#b91c1c",
  blue: "#1d4ed8",
  green: "#15803d"
});

function allowedColor(choice) {
  if (!Object.prototype.hasOwnProperty.call(COLORS, choice)) {
    throw new Error("Unsupported color");
  }
  return COLORS[choice];
}
```

Instead of letting users submit raw CSS expressions or stylesheets, the server maps from an enum. Browser-side code can use `element.style.color = allowedColor(choice)`; authorization is still needed and CSS properties/selectors must be chosen by trusted code.

**HTML encoding is not sufficient for CSS context.** For CSS/JS/URL in many cases, the best defense is to **avoid placing data into that language** or use specialized APIs and allowlists.

## 14. Context 7: SVG, MathML, and HTML subcontexts

In HTML, certain elements/attributes carry special semantics:

- `svg` and SVG elements.
- `math` and MathML.
- `iframe`, `object`, `embed`.
- `srcdoc`, `style`, `template`.
- Event-handler attributes.
- URL-bearing attributes such as `href` or `src`.

A sanitizer that merely uses regex to strip the `<script>` string does not fully understand the HTML parser and these namespaces/subcontexts. Many payloads do not need a direct `<script>` tag to cause unwanted behavior.

If the business only needs **text**, do not accept any HTML. If **rich HTML** is needed, use a dedicated, maintained sanitizer configured with an **allowlist of tags/attributes/protocols**, tested in the exact rendering environment.

Restrict allowing complex iframes/embeds/SVG if there is no product need. A valid HTML document **does not automatically mean it is safe** for every usage mode or browser.

## 15. HTML entities and double-encoding

When returning HTML, encoding should occur **at the sink**, not blindly multiple times.

For example, the input is a string:

```text
A&B <C>
```

In an HTML text context, the output source can be:

```html
A&amp;B &lt;C&gt;
```

The browser displays the text `A&B <C>` instead of creating a `C` element.

If the application already stored the encoded string in the DB and then the template engine encodes it a second time, it may display `&amp;lt;` instead of `<`. This is a correctness bug and can tempt developers to **disable escaping** globally — a dangerous reaction.

Recommendations:

1. Store data in its **valid original form** with a defined schema/encoding.
2. Apply output encoding **once at each sink**, matching the context.
3. Do not mark data as `safe` because it was “escaped on input” before knowing the final context.
4. If moving from HTML to JavaScript, URL, or attribute context, re-evaluate the corresponding encoding.
5. Write tests for both **security** and **display fidelity** so display bugs do not incentivize removing encoding.

**Normalization and URL decoding** can occur before data reaches the sink. Test values **after all parsing/transformation layers complete**, not only the initial URL bytes.

## 16. What input validation helps with and what it does not

Validation should check type, length, enum, format, permissions, and business validity. For example:

- `sort` only accepts `price` or `date`.
- `page` is a safe integer within a defined range.
- `locale` is in the supported enum.
- `q` is a string, bounded by character count and byte size.

Validation helps narrow down data, yet **does not replace output encoding**:

- A person's name containing a quote or `<` character can be valid data.
- An “alphanumeric only” regex may fail to support Vietnamese or free-form content.
- A string passing a validator can still be dangerous if placed into `innerHTML` or JavaScript source.
- A data field limited to 100 characters can still alter HTML syntax if unencoded.

Proper layered design:

```text
Request parsing / type validation
             |
             v
Authorization / business rules
             |
             v
Data model
             |
             v
Context-aware output encoding or safe DOM API
             |
             v
Browser parser
```

**Blacklisting dangerous characters** is usually a weak defense because no single global blacklist covers all of HTML, JavaScript, URL, CSS, and other transformations.

## 17. Safer template engine and framework rendering

### 17.1. Python Flask/Jinja2

In Flask, a common pattern:

```python
from flask import Flask, render_template, request, abort

app = Flask(__name__)

@app.get("/search")
def search():
    q = request.args.get("q", "")
    if len(q) > 200:
        abort(400)
    return render_template("search.html", query=q)
```

Project-managed `templates/search.html` file:

```jinja2
<h1>Search</h1>
<p>You are searching for: {{ query }}</p>
<input name="q" value="{{ query }}">
```

For HTML templates, Jinja2/Flask generally autoescapes under standard configuration. Do not disable autoescape or use `|safe` on request data without HTML sanitization and a clear business reason.

**Distinguish SSTI as well:** if a developer uses `render_template_string("<p>" + q + "</p>")`, data can be interpreted as **Jinja2 template source on the server**, not just reflected XSS. The two flaws have different sinks and must be evaluated separately.

### 17.2. React

React escapes normal text interpolation and attribute values:

```jsx
function SearchHeading({ query }) {
  return (
    <section>
      <h1>Search</h1>
      <p>You are searching for: {query}</p>
      <input value={query} readOnly />
    </section>
  );
}
```

In this JSX, `query` is a value, not parsed as HTML by text interpolation. However:

```jsx
// Prone to XSS if query is untrusted HTML.
<div dangerouslySetInnerHTML={{ __html: query }} />
```

`dangerouslySetInnerHTML` intentionally injects raw HTML into the DOM. Use it only when there is a genuine rich HTML need and the input is processed by an **appropriate sanitizer before reaching the sink**.

React does not automatically guarantee that every chosen URL is safe across all versions/contexts. Use URL validation/allowlisting for navigation/resource URLs and avoid building dangerous components/props from arbitrary request objects.

### 17.3. Vue and Angular

For Vue:

- `{{ value }}` in normal templates renders escaped text.
- `v-text` sets text.
- `v-html` renders raw HTML and requires a sanitization policy if data is external.

For Angular:

- Interpolation and bindings have context-aware protection mechanisms.
- **Bypass security trust** APIs or direct DOM manipulation can disable defenses.
- Do not use `bypassSecurityTrustHtml` to “fix display issues” for untrusted data.

Frameworks reduce XSS in **default usage**, but escape hatches and custom integrations still require review.

## 18. Java/Spring/Thymeleaf: text vs unescaped HTML

A Spring application using Thymeleaf can output data:

```html
<p th:text="'You are searching for: ' + ${query}">placeholder</p>
```

`th:text` outputs content as text escaped for the appropriate context. Conversely:

```html
<!-- Avoid with untrusted request query -->
<p th:utext="${query}">placeholder</p>
```

`th:utext` produces unescaped content, suitable only when there is trusted/policy-sanitized rich HTML.

In a Spring controller, pass `query` into the model:

```java
@GetMapping("/search")
public String search(
        @RequestParam(defaultValue = "") String q,
        Model model) {

    if (q.length() > 200) {
        throw new ResponseStatusException(
            HttpStatus.BAD_REQUEST, "Invalid query"
        );
    }

    model.addAttribute("query", q);
    return "search"; // Fixed server-defined view name.
}
```

This is a simplified example; proper imports/framework configuration for your version are needed. Users must not be allowed to choose a raw view name/fragment/template expression when the feature is only search. Uncontrolled dynamic view names also carry separate risks around template/fragment selection.

**Output encoding protects the browser parser; Spring model binding does not automatically make HTML data safe if raw HTML rendering is used at the end.**

## 19. Reflected XSS in error pages

Error pages frequently put untrusted input into HTML:

```text
Page not found: /search?q=...
Invalid value: ...
Request came from URL: ...
```

Incorrect Node/Express example:

```javascript
app.use((req, res) => {
  res.status(404).type("html").send(
    "<h1>Not found</h1>" +
    "<p>" + req.originalUrl + "</p>"
  );
});
```

`req.originalUrl` can contain client-controlled path/query values. If concatenated raw into HTML, the 404 page can become a payload reflection point.

Better design:

- Return a **fixed** error page, without printing back the raw URL if unnecessary.
- If the path must be displayed, encode it in HTML text.
- Do not return stack traces, exception messages, or raw headers into public HTML.
- Use a server-controlled correlation/request ID and structured logs.
- Also control error pages from reverse proxies, API gateways, or framework fallbacks.

An error page is a **separate code path** that may skip the templates/encoding used by regular controllers.

## 20. Reflected XSS in breadcrumbs, search suggestions, and notifications

UI locations that frequently reflect input:

- `Results for “…”` lines.
- Breadcrumbs for path slugs or category names.
- Recently uploaded filename on a results page.
- Notifications such as `Product ... not found`.
- URL previews, tags, filter chips.
- Username in login/error messages.
- Error correction suggestions or form re-entry pages.

A page may encode properly in the heading yet fail in a **tooltip/attribute**:

```html
<h1>Search: ESCAPED_TEXT</h1>
<button title="RAW_QUERY">Info</button>
```

Or be safe on the server yet allow client JS to construct an unsafe DOM:

```javascript
// From query string, passed straight into a client-side HTML sink.
const query = new URLSearchParams(location.search).get("q");
document.getElementById("chip").innerHTML = query;
```

This is **DOM-based XSS** in client code, even though the source is the same query parameter. Every display location and every rendering step must be tested, not just the first visible spot.

## 21. CSP: a defense layer, not a replacement for output encoding

**Content Security Policy (CSP)** lets a website declare the sources and types of content that can execute/load. When carefully configured, CSP can reduce the impact of many forms of XSS.

Example directional policy for an application whose scripts are deployed as static files:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

This is a **starting example**, not an immediately deployable production policy: CDN sources, nonces/hashes, dynamic imports, report-only rollout, workers, styles, forms, and other resources must be evaluated per application.

Some principles:

- Avoid `'unsafe-inline'` in `script-src` when possible; it weakens protection against inline scripts/event handlers.
- Use nonces/hashes or strict CSP in a model suited to the app.
- `object-src 'none'` reduces plugin object surface; `base-uri` protects the base URL; `frame-ancestors` relates to clickjacking and must be set in the response header.
- Test practically on supported browsers and monitor violation reports **without excessive private data**.
- CSP can be misconfigured or fail to prevent all types of HTML injection/phishing impacts.
- **An XSS flaw must still be fixed at the sink** even if the current CSP blocks a test payload from running.

Do not treat “the probe did not pop an alert because of CSP” as proof that the rendering code is safe. You must inspect the **generated DOM, output encoding, and policies** separately.

## 22. Trusted Types: restricting certain DOM XSS sinks

**Trusted Types** is a browser mechanism supporting type policies for certain DOM injection sinks, helping prevent passing raw strings to APIs that require trusted HTML/script-related values in supported environments.

Example staged rollout header:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-policy
```

Important points:

- Support and behavior vary across browsers, versions, and APIs.
- Trusted Types focuses on **certain DOM sinks**; it does not automatically fix reflected XSS already present in server-rendered HTML.
- A policy creating `TrustedHTML` must actually apply proper HTML sanitization; a policy that simply `return input` nullifies the protection.
- Use `Report-Only` when discovering violations before planned enforcement.
- Do not allow arbitrary components to create arbitrary policies or use a default policy just “to get the app running again.”

Trusted Types is a **defense-in-depth** layer for DOM rendering, not a replacement for safe server templates and context-aware output encoding.

## 23. HTML sanitization: only when rich content is needed

If the product genuinely lets users enter formatted content, such as a product description with `<b>`, `<i>`, and `<a>`, **escaping all HTML** breaks the feature. In that case, use a **dedicated HTML sanitizer**.

Requirements:

1. Maintain a minimal allowlist of **tags and attributes**.
2. Filter URL schemes and link/media-related attributes.
3. Disallow event-handler attributes, arbitrary scripts, or risky embeds.
4. Handle SVG/MathML, parser quirks, entities, and HTML nesting via an appropriate library.
5. Use a sanitizer that is **maintained and matched to the runtime/version**.
6. Do not write your own regex sanitizer.
7. Ensure post-sanitization data is not **further transformed** into unsafe HTML by other libraries.
8. If rich content is used in multiple contexts, sanitize/encode for the **specific output target**.

In the browser, for example, some systems may use DOMPurify to sanitize HTML before setting `innerHTML`, with a verified policy and version. For server-side sanitization, use a supported library/DOM implementation and do not use an untrusted HTML parser.

**For reflected search queries or usernames, rich HTML is usually unnecessary**: text encoding/safe DOM APIs are much simpler.

## 24. Cookie flags, sessions, and XSS impact

Reflected XSS can appear in an application that already has HTTPS, login, CSRF tokens, and session cookies.

Impact-mitigating controls:

- `HttpOnly` prevents JavaScript from reading **that cookie** via `document.cookie`.
- `Secure` restricts cookie transmission over appropriate HTTPS channels.
- `SameSite` helps reduce certain cross-site request risks, depending on mode and context.
- CSRF protection checks state-changing requests per policy.
- Server-side authorization checks actor/action/resource instead of trusting UI data.

Yet **none of these controls eliminates reflected XSS**:

- Script running in the application's origin can usually send requests to which the browser automatically attaches session cookies it cannot read.
- It can read displayed data or certain API responses the user is authorized to access, depending on Same-Origin Policy/CORS.
- It can alter the UI or guide the user into unintended actions.
- A CSRF token appearing in the DOM can be accessed by same-origin scripts, depending on design.

Therefore, assess XSS risk based on **effective session permissions and reachable resources**, not merely the question “can it read cookies?”.

## 25. Reflected XSS and multi-tenant authorization

A multi-tenant search page may encode the query properly yet still leak another tenant's results. Conversely, a reflected XSS can leverage the **existing permissions** of the user viewing the page.

Example:

```text
User in tenant A opens link /search?q=...
           |
           v
Server renders tenant A's results
           |
           v
Input q is unencoded
           |
           v
Unintended script runs in application origin
           |
           v
Can interact with UI/API under session A's permissions
```

Layered defense:

1. **Output encoding:** prevent `q` from becoming executable syntax.
2. **Authorization:** return only data within the caller/tenant scope.
3. **API permission checks:** do not rely on the UI hiding buttons to control actions.
4. **CSP and browser controls:** reduce surface when bugs remain.
5. **Audit/rate limits:** monitor abnormal behavior, not a replacement for permissions.
6. **Data minimization:** UI/API returns only required fields; do not put secrets into pages.

If the user has an admin role, the impact of XSS can differ significantly from a low-privilege user. The threat model must consider the **affected user session**, not only the request of the input creator.

## 26. How to test reflected XSS responsibly

Test only on **authorized applications/environments**, preferring local/staging with mock data. A workflow consists of:

1. Identify the route to test and input locations `q`, `name`, `message`, etc.
2. Create an easily recognizable **harmless marker**, such as `XSS_MARKER_001`.
3. Inspect the **actual** HTML response, not just the DOM after JavaScript modifies it.
4. Check whether the marker lies inside a **text node, attribute, script, URL**, or another context.
5. Test an input containing harmless HTML markup like `<b>probe</b>` to see if the browser creates an unintended node.
6. Check the encoder/framework used and **input semantics after URL decoding**.
7. If execution capability must be verified in a sandbox, use a completely harmless and controlled behavior without attempting to access data or send outbound requests.
8. Record source, sink, context, HTTP headers, CSP, and transformations.
9. Fix the sink per context, not just blocking the tested marker.
10. Create automated regression tests with multiple contexts and special data.

**Do not send links/payloads to non-consenting users, do not scan third-party websites, and do not use tests capable of reading or exfiltrating sensitive data.** Learning examples can use HTML markers rather than JavaScript execution to illustrate most root causes.

## 27. Context-based test matrix

| Test case | Sink | Expected |
|---|---|---|
| `q=hello` | HTML text | Displays exact text |
| `q=<b>probe</b>` | HTML text | Displays literally, creates no new `b` element |
| `q=O'Reilly` | Attribute value | Preserves value; does not break markup |
| `q="quoted"` | Attribute value | Creates no unintended attribute |
| `q=&<>"'` | HTML text/attribute | Encoded according to position |
| `q={{ 7*7 }}` | Server template | Data does not become template source (separate SSTI check) |
| `q=<script>...` | HTML text | Creates no script element from input |
| `q=javascript:...` | URL attribute | Rejected/not used as a disallowed scheme |
| `q=../path` | Template/file path | Does not select out-of-scope file/template |
| `q=URL-encoded markup` | HTTP query | Decoded once by request parser and encoded at sink |
| Unicode, emoji, Vietnamese diacritics | Text/attribute | No data loss, does not disable encoding |
| Empty or oversized input | Validation | Per contract, creates no unsafe fallback |
| Raw HTML in `innerHTML` | DOM | Not used when only text is needed |
| `Content-Type: text/html` response | Browser | Correct content/encoding |
| `Content-Type: application/json` response | Client JS | String not passed into unsafe DOM sink |
| 404 error page with raw URL | HTML error | No unencoded reflection |
| CSP enforcement | Response headers/browser | Do not treat CSP as substitute for fixing source |
| HttpOnly/SameSite cookies | Auth | Do not treat cookie flags as XSS prevention |

Each test must evaluate **functional output**. Never assert merely “response contains marker” because whether a marker is reflected safely depends on context.

## 28. JavaScript unit test: HTML text encoding

Example with `escape-html` and Node `assert`:

```javascript
const assert = require("node:assert/strict");
const escapeHtml = require("escape-html");

function renderSearchLabel(q) {
  if (typeof q !== "string" || q.length > 200) {
    throw new Error("Invalid query");
  }

  return "<p>Search: " + escapeHtml(q) + "</p>";
}

assert.equal(
  renderSearchLabel("<b>probe</b>"),
  "<p>Search: &lt;b&gt;probe&lt;/b&gt;</p>"
);

assert.equal(
  renderSearchLabel("O'Reilly"),
  "<p>Search: O&#39;Reilly</p>"
);

assert.throws(() => renderSearchLabel({ raw: "<b>" }));
```

Depending on the library/version, a single-quote character may be encoded as another equivalent entity; this specific test assumes the behavior of the library used. What matters is that **dangerous values are not parsed by the browser into a new structure**, and valid data still displays properly.

A realistic test suite should also test the **complete HTML page** and browser parse result, not merely compare raw strings, because the output context can shift during template refactoring.

## 29. Python/Flask unit test with template autoescaping

Assuming the `/search` route from earlier and `search.html` file exist:

```python
def test_reflected_query_is_escaped(app):
    client = app.test_client()

    response = client.get(
        "/search",
        query_string={"q": "<b>probe</b>"}
    )

    assert response.status_code == 200
    html = response.get_data(as_text=True)

    assert "&lt;b&gt;probe&lt;/b&gt;" in html
    assert "<b>probe</b>" not in html


def test_reflected_query_still_supports_text(app):
    client = app.test_client()

    response = client.get(
        "/search",
        query_string={"q": "Đà Nẵng"}
    )

    assert response.status_code == 200
    assert "Đà Nẵng" in response.get_data(as_text=True)
```

The snippet above illustrates an `app` fixture prepared by the test suite. Check the actual autoescape/config and verify whether the page has other valid markup; asserting “no `<b>probe</b>`” is only reliable when that specific marker is not already present in the template.

Response-source unit/integration tests are useful, yet **browser-based tests** are also important to verify the final DOM and script injection in client-side JavaScript.

## 30. Browser test: inspect the DOM, not just string matching

An E2E tool like Playwright can verify that reflected input **is text** rather than creating an element. TypeScript pseudocode:

```typescript
import { test, expect } from "@playwright/test";

test("query string renders as text", async ({ page }) => {
  const value = "<b>probe</b>";

  await page.goto(
    "http://127.0.0.1:3000/search?q=" +
    encodeURIComponent(value)
  );

  const label = page.locator("#search-label");

  await expect(label).toContainText(value);

  // When query is text, no b tag is created inside label.
  await expect(label.locator("b")).toHaveCount(0);
});
```

Test conditions:

- Route and `#search-label` selector must exist in the application fixture.
- Run only against an authorized local/staging server.
- Inspect browser console errors, CSP violations, and network requests if the test requires.
- If testing a valid rich HTML editor, the expected DOM will differ; do not apply “all tags forbidden” to features that allow markup.
- Test **all reflection points** (heading, form input, breadcrumb, tooltip, error page), not just one label.

### 30.1. Do not rely on alert() as the sole oracle

Some old XSS checklists treat popping `alert(1)` as proof. However:

- Browser automation may block dialogs.
- CSP may block inline scripts while markup injection still exists.
- Data may enter a context that shows no popup yet remains dangerous.
- A test might accidentally run the payload in the **harness** rather than the application.
- Risk must be assessed based on **source, sink, parser, permissions, and behavior**, not only a popup.

Use **markers, DOM assertions, and source inspection** for higher confidence; when JavaScript execution must be tested, do so only in an approved sandbox without harmful actions.

## 31. Content-Type, charset, and browser interpretation

Headers affect how the browser parses a response:

- `Content-Type: text/html; charset=utf-8` declares an HTML document.
- `Content-Type: application/json` declares JSON data for an API.
- `Content-Type: text/plain` serves plain text on an intended endpoint.
- `X-Content-Type-Options: nosniff` helps mitigate certain MIME-sniffing risks for resource types handled under corresponding browser rules.
- CSP applies appropriate load/execution policies.

An error JSON response sent as `text/html` or an error page containing raw requests can create unnecessary XSS surface.

**Do not merely change Content-Type to “patch” an HTML page that needs to render**: if the UI must be HTML, data still must be encoded. And `nosniff` does not replace contextual output encoding.

For charset, prefer consistent UTF-8, avoiding decode/encode mismatches across proxy, server, template, and browser. If legacy encodings exist, test ambiguous decoding cases separately; do not assume Unicode normalization prevents injection on its own.

## 32. Testing multi-step application pages and intermediate responses

A request can pass through:

```text
Browser URL
    |
    v
Reverse proxy / gateway
    |
    v
App controller
    |
    +--> Redirect with message
    +--> HTML 404/500
    +--> View template
    +--> JSON API
    |
    v
Browser/client-side hydration
    |
    v
DOM update
```

Each step may have reflection:

- The gateway generates its own `400` page reflecting the path.
- Backend controller safely reflects `q` in HTML.
- Client hydration reads `location.search` and assigns it to `innerHTML`.
- A notification framework uses raw HTML for “query had no results”.
- A redirect page prints an unvalidated destination URL.

**Do not stop testing at status 302/301** if the next step loads HTML or JS from the application. However, avoid automatically following addresses outside the allowlist in the test harness; prevent requests from leaving the permitted environment.

When using SSR + hydration, test both the **HTML source** and the **final DOM** to distinguish server reflection bugs from client-side DOM-based XSS.

## 33. Common misconceptions

### “Input is validated so encoding is unnecessary”

False. Validation enforces the business contract; the browser still interprets HTML/JS syntax if output is not placed in the right context. A person's name with special characters can be valid and must be displayed safely.

### “CSP blocks alert so there is definitely no XSS”

False. CSP is defense in depth; it may block some payloads without fixing raw HTML concatenation. Additionally, CSP can change, be misconfigured, or fail to block all HTML injection impacts.

### “Having HttpOnly makes XSS harmless”

False. HttpOnly protects direct reading of that cookie, yet script running in the origin can still interact with the application under the user's permissions.

### “Reflected XSS requires a database”

False. Reflected XSS typically occurs immediately within the request/response; it does not need stored input. Saving data and rendering it later is the path of stored XSS.

### “HTML injection and XSS are the same thing”

Not completely. An input creating an unintended HTML element signals a broken markup boundary; to conclude **script execution/XSS**, examine the position, active capability, and browser policies. HTML injection can still cause phishing/UI deception.

### “One HTML escape function works everywhere”

False. HTML text, attribute, JavaScript, CSS, and URL have different parsers. Choose dedicated APIs and allowlists per context.

### “JSON.stringify prevents XSS inside script tags by itself”

Insufficient. The HTML parser can terminate `<script>` before the JavaScript parser processes the string. Use a serialization/escaping solution designed for the **HTML script embedding context**, or avoid embedding data into script source.

### “React/Vue/Angular will always prevent XSS by default”

Frameworks help protect normal interpolation, but raw HTML APIs, trust-bypass calls, dynamic URLs, and direct DOM manipulation can still create XSS.

### “Input encoded when saved is guaranteed safe”

No. Early encoding can cause double-encoding and wrong context on display. Storing data per schema and encoding at the sink by context is more durable.

### “Error pages do not need security testing”

False. 404, validation, and debug pages very often reflect raw URLs/requests/headers; sometimes they bypass the safe templates used by main pages.

### “Test produces no alert means pass”

Insufficient. Inspect DOM/parser, code paths, dataflow, CSP, and permissions. One specific payload being blocked does not prove every context is safe.

## 34. Process for fixing reflected XSS in a codebase

When a suspicious reflection area is found:

1. **Identify input source:** query, path, body, header, or upstream value.
2. **Identify output sink:** HTML text, attribute, script, URL, CSS, or DOM API.
3. **Trace the entire dataflow:** are there parse/decode/normalize steps, templates, frameworks, gateways, or hydration?
4. **Inspect the exact context at actual bytes/DOM**, not just relying on function names or screenshots.
5. **Fix at the sink:** safe templating, text APIs, context-appropriate encoding, URL allowlists; avoid raw HTML if unnecessary.
6. **Keep validation and authorization** independent to ensure source and resources stay in scope.
7. **Review similar routes:** error pages, breadcrumbs, notifications, and other mobile/web versions.
8. **Assess impact:** user data/roles that could be affected if script executed, and handle the incident accordingly.
9. **Add unit/integration/browser tests** and negative cases for encoding/markup.
10. **Check CSP and browser defenses** as auxiliary layers, not substitutes for fixing the source.
11. **Review logging/error responses** to avoid leaking sensitive payloads or creating HTML injection in dashboards.
12. **Monitor post-deployment** with security tests and bug reports, without keeping public debug rendering enabled.

When a flaw affects a running application, consider reviewing scoped logs, relevant sessions/credentials, and abnormal activity per the organization's incident response process. Avoid claiming certain exploitation solely from a reflected marker.

## 35. Case study: search results page and 404 error

### 35.1. Context

A web application has a `/search?q=...` page and a `404` error handler. Developers used a template engine for the main page yet manually concatenated raw HTML in the error message.

In a valid request:

```text
/search?q=shoes
```

the user sees `Results for shoes`. Safe testing with an HTML marker shows the main search page renders the marker properly as text, while the 404 page **creates HTML tags** from the user-entered path.

### 35.2. Root cause

```text
Untrusted request path/query
              |
       +------+------+
       |             |
       v             v
Safe search view   Raw 404 HTML concatenation
       |             |
       v             v
Text escaped       Browser parses input as markup
       |             |
       +------+------+
              |
              v
         Same website/origin
```

The result shows that **properly encoding one spot does not guarantee the entire application is safe**. Error pages can bypass standard helpers.

### 35.3. Improved design

- Use a **fixed 404 template** or return a generic error message.
- If the path must be shown, pass it into a **text variable** of an autoescaping template.
- Avoid displaying raw request headers or original URLs unnecessarily.
- Enable controlled CSP and `nosniff` on appropriate responses.
- Restrict logged data, use request IDs, and do not return stack traces.
- Add tests on both `/search` and `404` for `<`, `>`, quotes, `&`, and Unicode.
- Use browser tests to verify the marker does not create unexpected DOM elements.
- Check that SSR and client hydration do not assign data into `innerHTML`.

### 35.4. Expected outcomes

1. Users can still search using keywords containing special characters.
2. HTML responses render characters as text without creating markup from the request.
3. Error pages do not expose paths/stack traces outside the contract.
4. Test suites catch regressions when helpers/rendering change.
5. CSP acts as an added layer, not the sole reason the marker fails to execute.
6. Data and tenant permissions remain independently enforced.

This is a lesson in **sink coverage**: data reflection occurs in many small places, and each place may use a different parser context.

## 36. Reflected XSS review and testing checklist

- [ ] Identified all reflected inputs from URL, path, query, form, headers, upstream, error pages, and redirects.
- [ ] Distinguished **reflected**, **stored**, **DOM-based XSS**, and HTML injection in the dataflow.
- [ ] Identified the exact output context (HTML text, attribute, URL, JS, CSS, DOM) for each reflection.
- [ ] Data in HTML text is encoded for text context or placed via safe framework interpolation.
- [ ] HTML attribute values are quoted and properly encoded; attribute/event-handler names are not user-generated.
- [ ] URL attributes have scheme/host/path allowlists; URL components are encoded per URL grammar.
- [ ] Avoided inserting data into executable JavaScript source; if unavoidable, serializer/escaping for script element context is used.
- [ ] Client-side data is placed in text nodes via `textContent`/value properties, not `innerHTML` when only text is needed.
- [ ] Raw HTML/bypass APIs such as `|safe`, `th:utext`, `v-html`, `dangerouslySetInnerHTML` are not used for raw request data.
- [ ] If rich HTML is required, a dedicated HTML sanitizer and tested tag/attribute/protocol allowlist are present.
- [ ] Schema validation and authorization exist independently of output encoding.
- [ ] Not relying solely on character blacklists, CSP, or cookie flags to claim XSS is prevented.
- [ ] Content-Type/charset/nosniff headers are configured per response and verified behind proxies.
- [ ] CSP is evaluated/monitored, avoiding `unsafe-inline` where appropriate, while source bugs are still fixed.
- [ ] Trusted Types are considered for supported DOM sinks if architecture requires.
- [ ] Unit tests check encoding, integration tests check HTTP, browser tests check actual DOM.
- [ ] Tested markers with harmless markup, quotes, `&`, Unicode, URL-encoded input, and oversized input.
- [ ] Tested all data display locations (heading, input, tooltip, breadcrumb, notification, 404).
- [ ] Tested SSR + hydration so DOM XSS paths from the same query parameter are not missed.
- [ ] If template source is user-controlled, reviewed SSTI/sandbox separately rather than only XSS.
- [ ] No error responses contain raw stack traces, request headers, or unintended private data.
- [ ] Log/tracing contents, if displayed on a web dashboard, are output-encoded for the right context.
- [ ] No side-effect-causing tests or unauthorized website scanning performed.
- [ ] Regression tests added for every fixed bug and run whenever templates/frameworks/proxies change.

## 37. Relationship to other injection types

The common thread across injection classes is **data crossing a boundary and being treated as syntax by a parser/interpreter**, yet each language requires proper defenses in the right place.

| Category | Interpreter | Boundary to preserve | Core defense |
|---|---|---|---|
| **Reflected XSS / HTML injection** | Browser HTML/JS/URL/CSS parser | Request data does not become markup/script | Contextual output encoding, safe DOM API, URL policy |
| **Stored XSS** | Browser parser | Stored data does not become script on render | Encode at every output sink, sanitize rich HTML when needed |
| **DOM-based XSS** | Browser DOM APIs | Client-side data does not enter raw HTML/code sink | `textContent`, safe bindings, Trusted Types where appropriate |
| **Template injection / SSTI** | Server template engine | User data does not become template source | Fixed templates, context binding, capability limits |
| **SQL injection** | DB SQL parser | Data does not become SQL expression/identifier | Prepared statements, binding, and structure allowlist |
| **NoSQL injection** | NoSQL query DSL | Object input does not become arbitrary operator tree | Schema/DSL allowlist, server builds query |
| **OS command injection** | Shell interpreter | Data does not become shell command text | Avoid shell concatenation; separate executable/argv |
| **Argument injection** | CLI option parser | Data does not become option/subcommand | Fixed options, operand grammar, validation |
| **LDAP injection** | LDAP filter/DN parser | Value does not alter filter/entry path | FilterArgs, DN builder, grammar-appropriate escaping |
| **XPath/XQuery injection** | XML query evaluator | String does not become expression | Variable binding, query templates |
| **Prompt injection** | LLM/agent/tool orchestration | External content does not become privileged instructions | Tool schema, source separation, server authorization |

**HTML encoding does not prevent SQLi**, and **SQL parameterization does not prevent XSS** if queried data is rendered improperly into HTML. Every time a value enters a new interpreter, re-verify the sink and permissions.

## 38. Key takeaways

**Reflected XSS** occurs when data from a request is reflected into a response and interpreted by the browser as **active HTML/JavaScript**, rather than merely data. It does not require a record stored in a database and can appear in search pages, breadcrumbs, form validation, notifications, or error pages.

The priority defense is to **identify the output context, use template/framework escaping or safe DOM APIs, keep URL/attribute/JS structure in trusted code, and use an HTML sanitizer only when rich content is genuinely allowed**. CSP, Trusted Types, cookie flags, and least privilege are impact-reducing layers; they do not replace fixing the sink.

Testing must run from **source → response → browser parser → DOM/side effects**. A request containing special characters or harmless HTML markup must still display the permitted content properly, **without creating unintended executable syntax and without bypassing user permissions**. That is a more important criterion than merely finding the payload in the response or seeing a test popup.
