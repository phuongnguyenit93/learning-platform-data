# Find reflection input — tracing reflected input flows in code review

> **Chapter:** Code review  
> **Topic:** Find reflection input  
> **Module:** Application Security — Injection Prevention  
> **Focus:** Tracing untrusted data from requests or external data to responses, the DOM, and interpreters; determining **the context in which input is reflected**, whether it is interpreted as syntax, and which controls actually take effect.

## Learning objectives

After this lesson, you can:

1. Explain what **reflected input** is and distinguish **reflected XSS**, **DOM-based reflection**, **stored/second-order injection**, and **runtime reflection** in a language.
2. Locate **sources** controllable by attackers: query, route parameters, body, headers, cookies, fragments, postMessage, webhooks, and data fetched from DBs/APIs.
3. Locate **sinks** that turn input into HTML/JavaScript/CSS/URL/HTTP headers, SQL/NoSQL, shell, templates, LDAP/XPath, CSV/logs, or tool instructions.
4. Trace **source → transformations → sink** across middleware, helpers, serializers, templates, ORMs, SPA state, and async jobs.
5. Distinguish **safely reflected data** from **input interpreted as code/markup** using output contexts and safe APIs.
6. Find patterns via code search, call graphs, data-flow/taint analysis, and false-positive verification.
7. Review by framework: Express/React, Vue/Angular, Python/Jinja/Django, Java/Spring, ASP.NET Razor, Go, and DOM APIs.
8. Design regression tests combining **response assertions**, DOM inspection, taint/provenance instrumentation, permissions, and sink behavior.
9. Write evidence-backed findings, fix at the proper boundary, and avoid “fixing” with a regex or wrong-context encoding.
10. Identify cases with **insufficient evidence** and document hypotheses/next checks instead of assuming XSS or injection.

## 1. What does “Reflection input” mean?

In web application review, **reflected input** is data from an input source that is echoed back into an output within the same request or an immediate response flow, typically an HTTP response or the DOM.

Example of a lookup API taking `q`:

```text
GET /search?q=apple
      ↓
Server reads query.q
      ↓
Results page displays: “Results for apple”
```

This **by itself is not a vulnerability**. The issue lies in how `q` is inserted into the result: safe text, or uncontrolled markup/script/URL/command source?

An error-prone server snippet:

```javascript
app.get("/search", (req, res) => {
  const q = String(req.query.q ?? "");
  res.type("html").send("<h1>Results for " + q + "</h1>");
});
```

Because `q` is concatenated directly into **HTML source**, the browser can interpret part of the input as markup rather than text. With the exact same value rendered via a properly autoescaped template, it can be safe.

**The goal of “Find reflection input” is to locate and classify paths from input to where it is interpreted**, not merely to search for attack-like strings.

## 2. Distinguishing four easily confused terms

| Term | Description | Example |
| --- | --- | --- |
| **Input reflection** | Value from an external source reappears in output | Query `q` in search results |
| **Reflected XSS** | Request input reflected as HTML/JS executable by a browser | Server concatenates `q` into HTML |
| **DOM-based XSS** | Client JS takes untrusted URL/state/messages and feeds a dangerous DOM sink | `location.hash → innerHTML` |
| **Stored/second-order injection** | Data stored/passed through intermediaries and later interpreted | Comment saved to DB then put in HTML; saved filter concatenated into SQL |
| **Runtime reflection** | APIs like `Class.forName`, `getattr`, or dynamic method lookup | Class/method name chosen by client |

**Runtime reflection** is not synonymous with **reflected XSS**. However, if untrusted input controls the class/method name to invoke, runtime reflection can be a **dynamic-dispatch/injection-like sink** needing separate review.

## 3. Why is “finding reflected sources” important to injection prevention?

Many injection bugs do not start at the execution function; they start with **failing to identify untrusted data**.

Dangerous assumptions:

- “This value was read from the query by the API and returned, so it is just text.”
- “The data passed through JSON serialization, so it can go straight into HTML.”
- “The field is stored in the database, so it is already clean.”
- “A middleware escaped it once, so every subsequent component is safe.”
- “This is an admin page, so encoding is unnecessary.”
- “The input is displayed in logs, not on the website.”
- “The value passed length validation, so it cannot become JavaScript/SQL.”
- “The code uses an autoescaping framework, so raw escape hatches are safe too.”

Code review must establish **the exact transformation order, the final interpreter, and whether the source is authorized**. Data reflection becomes a vulnerability when data is granted authority to become unintended syntax.

## 4. The source → transform → sink model

```mermaid
flowchart LR
    A[Untrusted source] --> B[Parse / decode]
    B --> C[Validate / normalize]
    C --> D[Service / state / storage]
    D --> E{Output sink}
    E --> F[HTML / DOM]
    E --> G[URL / header / CSS / JS]
    E --> H[SQL / NoSQL / shell]
    E --> I[Template / LDAP / XPath]
    E --> J[CSV / log / AI tool]
    K[Trust/provenance + AuthZ] --> C
    L[Context-specific encoding / safe APIs] --> E
```

**Source** is any value an attacker can control or influence.

**Transformation** is parsing, decoding, validation, conversion, sanitization, business logic, or combining values.

**Sink** is an API/context capable of interpreting a value as another language, or emitting it beyond a trust boundary.

**Controls** can sit at input, at the sink, or both. Safety assessments must verify **controls protecting the exact sink**, not merely the presence of a function named `sanitize` or `escape` somewhere.

## 5. Source inventory on an HTTP server

A common input checklist:

| Source | Framework example | Risk when reflected |
| --- | --- | --- |
| Query params | `req.query.q` | Search/results/debug pages |
| Route/path params | `req.params.slug` | Titles, breadcrumbs, redirects |
| JSON body | `req.body.message` | Validation errors, previews |
| Form fields | `request.form["name"]` | Form re-render after error |
| Cookies | `req.cookies.theme` | HTML class/URL/client state |
| HTTP headers | `User-Agent`, `Referer` | Error pages, logs, audit dashboards |
| Client-provided IDs | `X-Request-ID` | Header reflection, DOM IDs, trace joins |
| Uploaded filename | `originalname` | Download names, notifications, HTML |
| Webhook content | JSON/XML fields | Emails, support/admin previews |
| GraphQL variables | `variables.search` | Errors, custom resolvers |
| Multipart metadata | `filename`, field names | Storage keys, log messages |
| URL fragment | `location.hash` | Client-only DOM-based reflection |
| Window messages | `message.data` | Cross-origin DOM and tool actions |

**Never treat a header as trusted just because browsers send it.** Clients can craft requests directly; proxy headers require trusted proxy-chain configuration and clear provenance.

## 6. Source inventory in client-side JavaScript

Beyond server-returned data, frontends have sources such as:

```javascript
const query = new URLSearchParams(location.search).get("q");
const fragment = location.hash;
const referrer = document.referrer;
const incomingMessage = event.data; // Inside message event handler.
const responseBody = await fetch("/api/search").then(r => r.json());
```

Untrusted sources can arrive from:

- URLs/queries/hashes, including deep links.
- Local/session storage if previously written by external data or other scripts.
- Cross-window `postMessage` (must check `event.origin` and protocol/schema).
- API responses containing data entered by another tenant.
- WebSocket/SSE messages.
- Browser extensions/content scripts in certain environments.
- External widgets or analytics integrations.
- DOM attributes such as `data-*` after the browser decodes entity references.

**The source need not belong to the current request.** For instance, a DB comment is a **stored source** even though the frontend receives it as JSON from an “internal API”.

## 7. Reflection indicators frequently sit inside error handling

A validation error can accidentally echo data:

```javascript
// UNSAFE if the client renders raw content as HTML.
res.status(400).type("html").send(
  "<p>Invalid value: " + req.query.sort + "</p>"
);
```

Even when returning JSON:

```javascript
res.status(400).json({
  code: "INVALID_SORT",
  rejectedValue: req.query.sort
});
```

JSON serialization **is not XSS by itself**, yet `rejectedValue` remains untrusted. If the client displays it via `innerHTML`, DOM XSS can result.

A better design:

```javascript
res.status(400).json({
  code: "INVALID_SORT",
  field: "sort",
  allowedValues: ["created_at", "updated_at"]
});
```

Avoid echoing raw input unnecessarily, preventing PII leaks and reducing downstream data paths requiring encoding.

## 8. Reflection through redirects, headers, and file downloads

Sinks exist outside HTML bodies too.

| Reflection target | Input reaching it | Risk |
| --- | --- | --- |
| `Location` | `next`, `returnUrl` | Open redirect, URL scheme/protocol confusion |
| `Content-Disposition` | Download filename | Invalid header/CRLF, filename grammar |
| Custom response headers | Client-provided diagnostics | Header injection if unguarded by framework/API |
| `Set-Cookie` | Theme/session metadata | Cookie value policy, scope, trust |
| Cache headers/keys | Path/query | Cache poisoning and resource separation |
| Report/export name | Search/filter term | CSV/sheet/file naming risk |
| HTML link attributes | Redirect URL, `href` | Unsafe scheme, phishing, XSS |

**HTML escaping does not protect `Location` or server-side HTTP clients.** URLs must be parsed/canonicalized and checked against scheme/host/path policies. Headers must be written via framework APIs with field-specific validation.

## 9. Direct string reflection is not automatically XSS

A JSON API:

```javascript
res.json({ query: req.query.q ?? "" });
```

If served with proper `Content-Type: application/json` and consumed solely as JSON data, there is no HTML interpretation in this response. However:

- Another browser/frontend view might pass that value to `innerHTML`.
- An API gateway might embed the body into an error page.
- JSON might be embedded improperly into HTML/JS initial state.
- Content sniffing or serving JSON with the wrong `Content-Type` creates environment-specific risk.
- Log/export viewers might send the string through another interpreter.

**Reviewers must separate “value is echoed” from “value is executed”.** A finding report should claim only that the sink can interpret input and document the exact conditions causing the flaw.

## 10. HTML text and attribute contexts

Safe example with framework autoescaping:

```html
<p>Search: {{ query }}</p>
```

In a template engine with HTML autoescaping enabled, `query` is encoded for HTML text. Yet the same placeholder in other contexts can require additional handling.

**Text context** is generally protected by HTML text escaping.

**Quoted attribute context** needs attribute-value encoding and application-controlled attribute names:

```html
<input value="{{ query }}">
```

Contexts that generic HTML encoding alone cannot protect:

- Event handler attributes like `onclick`.
- URL attributes `href`/`src`/`formaction` (require URL policies).
- CSS `style` attributes (require property/value policies).
- `srcdoc` (an inner HTML document).
- Raw script or style blocks.
- Dynamic tag names/attribute names.
- Raw HTML fragments intentionally left unencoded.

**The right encoder must match the exact parser that interprets it**, not just the programming language in use.

## 11. Sink table for reviewing input reflection

| Sink / context | Common API or pattern | What to verify |
| --- | --- | --- |
| HTML text | Template interpolation, `textContent` | Autoescaping/text node |
| HTML raw markup | `innerHTML`, `Html.Raw`, `|safe` | Trusted source or sanitizer |
| HTML attribute | `setAttribute`, template attributes | Fixed attribute names, attribute/URL semantics |
| JavaScript source | Inline `<script>`, `eval` | Never concatenate user strings into code |
| CSS source | `style` string, stylesheet builder | Property enum/value grammar |
| URL | `href`, redirects, fetch destinations | Scheme/host/port/path/redirect policy |
| HTTP header | `Location`, `Content-Disposition` | Header syntax and CRLF |
| SQL | Raw string queries, dynamic identifiers | Bound values, allowlisted structure |
| NoSQL | Query objects, operator keys | Typed schema, operator allowlist |
| OS process | Shell commands, dynamic argv | Fixed executable, argv, option allowlist |
| LDAP/XPath | Filter/expression concat | Contextual encoding/binding |
| Template | `render_string`/compile-source | Trusted template source |
| CSV/XLSX | Cell values | CSV encoding + spreadsheet formula policy |
| Log viewer | Text logs/HTML dashboards | Structured logs, safe DOM rendering |
| AI tools | Prompt/retrieval/tool invocation | Data/instruction separation + backend AuthZ |
| Runtime reflection | `getattr`/`Class.forName` | Constant dispatch map and permissions |

A sink can appear **several storage layers later**. Searching for reflected input does not stop at `res.send`.

## 12. Building an evidence-backed source-to-sink trace

A reviewer needs to document:

```text
Source:
  GET /search?q=...
  req.query.q

Transformations:
  String(...)
  trim()
  service.search(...)
  template locals: searchTerm

Sink:
  HTML template interpolation

Security controls:
  framework autoescape: enabled?
  raw HTML escape hatch present?
  output context: HTML text, not JS/URL?

Conclusion:
  Reflected data exists; XSS only if escaping is absent/bypassed.
```

You must demonstrate an **executable path reaching the sink**. A dangerous API sitting next to a source does not prove they are connected.

### Concise review record

| Item | What to record |
| --- | --- |
| Entry point | Route, HTTP method, field |
| Data owner | User/tenant/external integration |
| Parse/normalization | String/JSON/URL decode, Unicode |
| Propagation | Functions, state, queues, DB |
| Sink | API, parser context, and line |
| Guardrails | Validation, serializer, sanitizer, AuthZ |
| Reachability | Preconditions, role, feature flag |
| Expected behavior | How data should display/be used |
| Actual behavior | Actual DOM/query/response |
| Impact/evidence | Unauthorized action or harmless reflection |
| Regression | Test preventing recurrence |

## 13. Taint: the “untrusted” label does not vanish on variable assignment

Example:

```javascript
const raw = req.query.name;
const displayName = String(raw ?? "").trim();
const context = { title: displayName };
res.render("profile", context);
```

`String` and `trim` do not make `displayName` trusted markup. Taint can propagate across:

- Assignments, destructuring, object spreads.
- String concatenation and template interpolation.
- JSON encode/decode.
- Array mapping/filtering.
- Function return values.
- Promises/async callbacks.
- State management/stores.
- Database/cache/queue readbacks.
- Third-party SDK wrappers.

Some transforms **reduce risk for one specific context**, e.g., an HTML encoder for HTML text. Yet that safety **does not transfer to SQL/URL/JS/shell** and can be undone by subsequent decoding/re-parsing.

## 14. Classifying transformations: conversion, validation, encoding, sanitization

| Type | Examples | Clears taint universally? |
| --- | --- | --- |
| Cast/coerce | `String(v)`, `Number(v)` | No; types can narrow specific risks |
| Trim/lowercase | `trim()`, `toLowerCase()` | No |
| Decode | `decodeURIComponent`, HTML entity decoder | No; can introduce new syntax |
| Normalization | NFC, casefold | No; verify consistency |
| Input validation | Allowlist token grammar | Useful within grammar scope, not for all sinks |
| Contextual encoding | HTML text/attribute encoder | Protects the matching output context |
| Parameter binding | SQL prepared query | Keeps query values from becoming SQL syntax |
| Sanitization | Allowlist rich HTML sanitizer | Permits a policy-defined markup subset |
| Authorization | Verified principal/resource access | Decides who can do what, does not turn text into code |
| Logging | Structured JSON | Protects JSON framing, not HTML viewers |
| Storage | `INSERT`/`SELECT` | Does not change value trust |

**Reviewers must verify what the function actually does**, rather than inferring from names like `sanitizeInput`, `clean`, `escape`, or `safeValue`.

## 15. Reflected, stored, and DOM paths in one diagram

```mermaid
flowchart TD
    A[HTTP query/body] --> B[Server handler]
    B --> C[HTML response]
    C --> D[Browser parser]
    A --> E[Database / queue]
    E --> F[Admin / email / report]
    F --> D
    G[URL hash/postMessage] --> H[Client JS]
    H --> I[DOM sink]
    I --> D
    J[JSON API] --> H
    B --> J
    K[Contextual safe API] --> C
    K --> F
    K --> I
```

**Reflected XSS:** request data is typically returned immediately in an executable response.

**Stored XSS:** data is persisted before appearing in an executable output.

**DOM XSS:** client code reads input and feeds a DOM sink, possibly without any direct server echo.

These categories are not mutually exclusive. A query echoed by the server into JSON and then inserted by the frontend into `innerHTML` is a path from **server reflection** to **DOM-based XSS**.

## 16. Express: identifying string-concatenated reflected HTML

A short route suffices to illustrate the issue:

```javascript
import express from "express";
const app = express();

app.get("/hello", (req, res) => {
  const name = String(req.query.name ?? "guest");
  res.type("html").send("<p>Hello " + name + "</p>");
});
```

**Source:** `req.query.name`. **Transform:** `String(...)`. **Sink:** HTML string via `res.send`. `String` is not an HTML encoder; the browser can interpret input as markup.

### When only text is needed

Use a template engine with HTML autoescaping, such as EJS:

```ejs
<p>Hello <%= name %></p>
```

EJS `<%= ... %>` performs escaped interpolation, while `<%- ... %>` inserts raw/unescaped markup. Verify engine version, template type, and configuration.

Or use a JSON API:

```javascript
app.get("/api/hello", (req, res) => {
  res.json({ name: String(req.query.name ?? "guest") });
});
```

However, the frontend consuming JSON **must still render it as text**, never via `innerHTML`.

Do not fix by regex-replacing `<script>`. HTML has too many contexts, special characters, and parser error-recovery quirks; **change how the data is emitted**.

## 17. Express: error handlers can be accidental reflection sinks

The business path may reject invalid input properly, while the error path reflects it dangerously:

```javascript
app.get("/reports", (req, res) => {
  const rawSort = req.query.sort;

  if (!["created_at", "updated_at"].includes(rawSort)) {
    return res.status(400).type("html").send(
      "<h2>Invalid sort: " + rawSort + "</h2>"
    );
  }

  return res.json({ ok: true });
});
```

The rejected value never reaches the DB yet still enters HTML. A better API error:

```javascript
if (!["created_at", "updated_at"].includes(rawSort)) {
  return res.status(422).json({
    code: "INVALID_SORT",
    field: "sort",
    allowedValues: ["created_at", "updated_at"]
  });
}
```

Additional checklist:

- Does `errorHandler` print `err.message`/`stack` to HTML?
- Are development/debug error pages publicly exposed?
- Do parser errors echo raw JSON/XML fragments?
- Do reverse proxies/custom error templates inject raw URLs?
- Does the client rendering JSON errors pass them into `innerHTML`?
- Do log viewers/incident emails render raw exception text?

**Error paths must be reviewed as independent source→sink flows**, rather than verifying only the happy path.

## 18. React: JSX text differs from `dangerouslySetInnerHTML`

Standard interpolation:

```jsx
function SearchHeading({ query }) {
  return <h2>Results for {query}</h2>;
}
```

React renders the `query` string as text, without parsing raw HTML. Do not pre-HTML-encode before JSX text interpolation; pre-encoding causes literal entity strings to appear in the UI.

Conversely:

```jsx
function UnsafeHeading({ query }) {
  return <div dangerouslySetInnerHTML={{ __html: query }} />;
}
```

When encountering `dangerouslySetInnerHTML`:

1. Trace the source of `__html`: constant HTML or user data?
2. If rich HTML, which sanitizer and allowlist?
3. Is raw user text concatenated **after sanitization**?
4. Are there URL-bearing attributes, SVG/MathML, iframes, or CSS?
5. Does the output appear in admin UIs or other tenants?
6. Are DOM structure and allowed markup tested?

**Raw HTML APIs require an explicit trust/sanitization contract.** They can be valid with developer-owned markup; do not conclude based solely on the API name.

## 19. Vue: moustache text differs from `v-html`

Vue text interpolation:

```vue
<template>
  <p>Hello {{ displayName }}</p>
</template>
```

is escaped. `v-html` renders raw HTML:

```vue
<template>
  <!-- NEEDS REVIEW if displayName comes from user -->
  <div v-html="displayName"></div>
</template>
```

Reviewers must:

- Search for `v-html` and custom HTML-building wrappers.
- Trace props from APIs, query params, local/session storage, stores.
- Verify sanitization before raw HTML sinks, including during hydration.
- For `:href`/`:src`, check URL scheme/host policies.
- Never allow user input to choose template source or privileged components.
- Inspect admin panels, email previews, and other output channels.

**Vue's autoescaping does not cover `v-html`.**

## 20. Angular: interpolation, `innerHTML`, and trust bypasses

Angular text interpolation:

```html
<h2>Results for {{ query }}</h2>
```

is escaped. Angular applies sanitization behavior to certain DOM bindings like `[innerHTML]`, though version, policy, and actual data still require review.

In particular:

```typescript
// AVOID with raw user HTML.
const trusted = sanitizer.bypassSecurityTrustHtml(userHtml);
```

`bypassSecurityTrustHtml` marks the value trusted; **it does not sanitize**. Ask:

- Are bypass APIs used for HTML, URLs, resource URLs, scripts, or styles?
- Does input originate from requests, tenants, or the DB?
- Which sanitizer and policy processed the data?
- Are there direct `innerHTML` DOM calls bypassing template checks?
- Do bindings contain navigation URLs or resource loads?

**Framework protections do not hold when the application explicitly bypasses them.**

## 21. DOM APIs: source and sink decide safety

DOM-based reflection example:

```javascript
const q = new URLSearchParams(location.search).get("q") ?? "";

// UNSAFE:
document.querySelector("#result").innerHTML = q;
```

Switch to:

```javascript
const result = document.querySelector("#result");
result.textContent = q;
```

Sinks needing special review: `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, HTML-string APIs, custom renderers, framework raw-HTML escape hatches.

APIs generally suitable for text: `textContent`, `createTextNode`, `createElement` with fixed tags, ordinary framework text interpolation.

**Do not assume every `setAttribute` is safe:** `href`/`src`/`style`/`on...`/`srcdoc` carry distinct parsers/semantics. Attribute names must be code-owned, never arbitrary keys from requests.

## 22. DOM reflection from `location.hash` and `postMessage`

URL fragments (`#...`) are typically not sent to the server; grepping only backend `req.query` will miss this path:

```javascript
const fragment = location.hash.slice(1);
document.querySelector("#preview").innerHTML = fragment;
```

A message event:

```javascript
window.addEventListener("message", event => {
  const value = event.data;
  document.querySelector("#output").innerHTML = value;
});
```

Two **layers of control** are needed:

1. Verify `event.origin`/source and the message schema/type/range.
2. Render using safe DOM APIs/encoders matching the sink.

An allowed origin does not prove the content was not controlled by an end user. **A valid sender does not make raw markup safe.**

## 23. Django templates: autoescape, `safe`, and `mark_safe`

Django HTML templates autoescape by default:

```django
<h2>Results for {{ query }}</h2>
```

However:

```django
{# AVOID with request data #}
<h2>{{ query|safe }}</h2>
```

Or:

```python
from django.utils.safestring import mark_safe
html = mark_safe(request.GET.get("q", ""))
```

`safe`/`mark_safe` mark raw HTML; they do not sanitize.

Usually appropriate:

```python
from django.shortcuts import render

def search(request):
    query = request.GET.get("q", "")
    return render(request, "search.html", {"query": query})
```

Template:

```django
<h2>Results for {{ query }}</h2>
```

For `href`/redirects/SQL queries/permission checks, **other policies** are needed. HTML autoescaping does not replace AuthZ or SQL bind values.

## 24. Flask/Jinja2: template data differs from template source

With a trusted template file:

```python
from flask import Flask, request, render_template

app = Flask(__name__)

@app.get("/search")
def search():
    q = request.args.get("q", "")
    return render_template("search.html", query=q)
```

HTML template with autoescape:

```jinja2
<h2>Results for {{ query }}</h2>
```

Risk when creating **template source** from raw input:

```python
from flask import render_template_string, request

@app.get("/unsafe")
def unsafe():
    q = request.args.get("q", "")
    return render_template_string("<h2>" + q + "</h2>")
```

Here `q` is not merely HTML output; it can be processed by the Jinja interpreter as template syntax. Review template provenance, `|safe`, `Markup(raw)`, autoescaping, helper/function capabilities, and sandboxes when user-authored templates are supported.

**Not every use of `render_template_string` is a bug** if template source is a code-created constant and inputs are strictly parameters. Source-to-sink data flow determines safety.

## 25. Java/Spring: response writers and Thymeleaf `th:text`

Servlet writer example:

```java
String q = request.getParameter("q");

// UNSAFE: HTML source concatenation.
response.setContentType("text/html;charset=UTF-8");
response.getWriter().write("<h2>Search: " + q + "</h2>");
```

With Spring MVC:

```java
@GetMapping("/search")
public String search(@RequestParam(defaultValue = "") String q,
                     Model model) {
    model.addAttribute("query", q);
    return "search";
}
```

In a Thymeleaf template:

```html
<h2>Results for <span th:text="${query}"></span></h2>
```

`th:text` emits escaped text; `th:utext` emits unescaped markup. Verify template source is trusted and URL attributes/SQL have their own policies.

**Spring validation and Thymeleaf autoescaping are separate layers**; if `q` is used in a repository query, prepared queries/typed APIs are still required.

## 26. ASP.NET Core Razor: interpolation and `Html.Raw`

Razor encodes strings by default:

```cshtml
<h2>Results for @Model.SearchTerm</h2>
```

Escape hatch:

```cshtml
@* AVOID with raw query values *@
<h2>@Html.Raw(Model.SearchTerm)</h2>
```

`Html.Raw`/`IHtmlContent` are trusted markup pathways, not sanitizers. For rich HTML, a maintained policy/sanitizer is required.

Do not store HTML-encoded text in the DB and bypass Razor; that causes double encoding or unsafe re-decoding in other renderers. Inline JS/URL/CSS contexts also require context-appropriate syntax/policies rather than assuming “Razor encoded it” covers every context.

## 27. Go: `html/template` differs from `text/template`

Go `html/template` supports contextual escaping for HTML output:

```go
package render

import (
    "html/template"
    "io"
)

type SearchData struct {
    Query string
}

var tmpl = template.Must(
    template.New("search").Parse(
        "<h2>Results for {{.Query}}</h2>",
    ),
)

func RenderSearch(w io.Writer, q string) error {
    return tmpl.Execute(w, SearchData{Query: q})
}
```

`text/template` provides no corresponding HTML contextual escaping guarantees. Review closely:

```go
// AVOID if userSupplied is raw input.
trusted := template.HTML(userSupplied)
```

`template.HTML` is a trust marker, **not a sanitizer**. URL destinations, AuthZ, and file/export contexts still require business policies.

## 28. JSON embedded in HTML involves two parser layers

Some SSR pages generate initial state:

```html
<script type="application/json" id="bootstrap">
  USER_JSON_DATA
</script>
```

Concatenating `JSON.stringify` directly into HTML can be insufficient because the **HTML parser recognizes script end-tags** even when the element has `type="application/json"`.

Review:

1. Is data fetched via a separate JSON API or embedded in HTML?
2. Does the serializer have a contract protecting **HTML-embedded JSON**?
3. Are `<` and script end-tag hazards handled?
4. Is there inline executable JS from raw values?
5. Does initial state contain secrets/fields outside permissions?
6. Does hydration pass values to `innerHTML`/`v-html`?
7. Is CSP enforced and treated strictly as defense-in-depth?

**JSON encoding protects JSON syntax, not the HTML parser or JS source.**

## 29. URL reflection requires a URL policy, not just escaping

A route:

```javascript
app.get("/go", (req, res) => {
  const next = String(req.query.next ?? "/");
  res.redirect(next);
});
```

can be an open redirect or destination-policy violation.

A design allowing only fixed routes:

```javascript
const ALLOWED_NEXT = new Set([
  "/dashboard", "/profile", "/settings"
]);

app.get("/go", (req, res) => {
  const next = String(req.query.next ?? "/dashboard");
  if (!ALLOWED_NEXT.has(next)) {
    return res.status(400).json({ code: "INVALID_DESTINATION" });
  }
  res.redirect(302, next);
});
```

If external URLs are needed, parse and check scheme/host/port/credentials/redirects per policy. Server-side fetches also need SSRF controls at the DNS/IP/network layer. **A validly parsed URL is not necessarily an allowed destination.**

## 30. HTTP header reflection and CRLF

Filenames/redirects/custom headers can reflect input. Risks:

- Quotes and backslashes in `Content-Disposition` breaking header grammar.
- CR/LF enabling header injection if the API does not reject them automatically.
- Unicode filenames requiring standards-compatible encoding.
- Filenames/paths containing disallowed characters or PII.
- Proxies/caches interpreting headers differently from the application.

Use maintained framework header helpers, fixed header names, value validation matching the header contract, safe filename fallbacks, and tests with control characters/quotes/Unicode.

**Header injection, open redirect, and reflected XSS are three distinct bugs** even though all can start from reflected request data.

## 31. How to start code review: find sinks first, then trace sources backward

An efficient workflow in large codebases is **sink-first triage**:

1. List APIs capable of interpreting input as markup/commands/queries.
2. Find where those APIs are called directly or via wrappers.
3. For each callsite, trace arguments backward through helpers/services/state to sources.
4. Verify transformations and guards on **all control-flow branches**.
5. Flag paths from user-controlled sources to dangerous sinks lacking proper controls.
6. Check runtime context using small controlled tests.
7. Record evidence/confidence, prioritizing by reachability and impact.
8. Add regression tests and fix at the right boundary.

Do not just grep `"req.query"` and miss services/helpers receiving a `param` passed through multiple layers. Taint analysis or call graphs help connect these links.

### Triage flowchart

```mermaid
flowchart TD
  A[Identify source and sink catalog] --> B[Search high-risk sinks]
  B --> C[Inspect argument construction]
  C --> D[Trace source through call graph]
  D --> E{Trusted provenance and correct guard?}
  E -->|Yes| F[Record safe justification]
  E -->|Unknown| G[Targeted test / investigate]
  E -->|No| H[Confirm context and reachability]
  H --> I[Finding + minimal repro]
  G --> H
  I --> J[Fix + regression test]
```

## 32. Code search: targeted queries, not just grepping “XSS”

Suggested search strings by language/framework:

| Language / stack | Source/sink candidates |
| --- | --- |
| Node/Express | `req.query`, `req.params`, `req.body`, `res.send`, `res.redirect` |
| JS/TS DOM | `location.search`, `location.hash`, `postMessage`, `innerHTML` |
| React | `dangerouslySetInnerHTML`, dynamic JSX props, URL destinations |
| Vue | `v-html`, dynamic `:href`, components/templates |
| Angular | `bypassSecurityTrust*`, direct DOM, `[innerHTML]` |
| Django | `request.GET`, `request.POST`, `|safe`, `mark_safe` |
| Flask/Jinja | `request.args`, `request.values`, `render_template_string`, `Markup` |
| Java/Spring | `getParameter`, `@RequestParam`, `getWriter`, `th:utext` |
| .NET | `Request.Query`, `Request.Form`, `Html.Raw`, `Content` |
| Go | `r.URL.Query`, `FormValue`, `template.HTML`, `fmt.Fprintf(w, ...)` |
| Cross-stack | `eval`, `exec`, raw SQL builders, shell APIs, dynamic template compilers |

Example commands for finding **candidates** with ripgrep (run at authorized source root):

```bash
rg -n 'innerHTML|outerHTML|insertAdjacentHTML|document\.write' src/
rg -n 'dangerouslySetInnerHTML|v-html|bypassSecurityTrust' src/
rg -n 'Html\.Raw|mark_safe|render_template_string|template\.HTML' src/
rg -n 'req\.(query|params|body)|request\.(GET|POST|args)' src/
rg -n 'res\.(send|redirect)|getWriter|fmt\.Fprintf' src/
```

**Do not apply commands verbatim if the repo layout differs**; this is a candidate-finding strategy, not proof of vulnerabilities. From the hits, read function bodies, aliases, routes, templates, configs, and call chains.

## 33. Searching from source: find where input leaves the handler

In service-oriented codebases, sources get renamed:

```typescript
function routeHandler(req, res) {
  const value = String(req.query.q ?? "");
  return reportService.preview(value).then(html => {
    res.type("html").send(html);
  });
}
```

Suppose `preview` constructs raw HTML:

```typescript
async function preview(value: string) {
  return "<div>" + value + "</div>";
}
```

Source and sink sit in two different files. Searching only `req.query` misses the sink, while searching `res.send` sees a reassuringly named variable `html`.

Reviewers must:

1. Follow the call into `reportService.preview`.
2. Inspect return values/sanitization policies.
3. Verify whether `html` is built from data or trusted fragments.
4. Review exceptions/alternate code paths.
5. Where needed, use a static taint engine for interprocedural flows.

**Variable names like `html`, `safe`, or `sanitized` are not security certifications.**

## 34. Searching by sink: distinguish direct calls, wrappers, and virtual dispatch

A sink can hide inside a helper:

```javascript
function renderHtml(res, fragment) {
  res.type("html").send("<main>" + fragment + "</main>");
}
```

Hundreds of handlers call `renderHtml`, with one handler passing a query value. Searching only `res.send(req.query.q)` misses it.

How to handle:

- Catalog wrapper sinks: `renderHtml`, `setContent`, `unsafeMarkup`, `htmlResponse`.
- Find all callers of the wrapper.
- Distinguish trusted/static HTML fragments from user data.
- Watch for generic helpers accepting both data and markup as the same `string` type.
- Use the type system: keep `PlainText` and `TrustedHtml` separate when architecture permits.
- Define policies for creating trusted HTML, avoiding “just cast raw strings”.
- Check implicit conversions and custom serializers.

**Wrappers do not remove the sink; they merely move where the reviewer must trace.**

## 35. Static analysis: source/sink/sanitizer model

A taint analysis tool typically requires modeling:

```text
Sources:
  HTTP query/body/headers/cookies
  browser URL/hash/message
  external service/storage values

Propagators:
  assignments, String(...), concat, return, map, JSON parse,
  service calls, state, DB readback

Sinks:
  HTML/JS source, raw DOM HTML
  SQL concat, shell string, template compiler
  LDAP/XPath expression, URL/header, log/CSV/AI tool

Guards/sanitizers:
  context-specific encoders
  parameter binding, typed APIs
  allowlist identifiers/options
  trusted source markers with reviewed creation policy
```

An engine must know **which helper encodes for which context**. There is no trustworthy `sanitize(anyString)` for every sink.

### Control-flow matters

```javascript
if (isTrustedHtml(html)) {
  output.innerHTML = html;
} else {
  output.textContent = html;
}
```

Reviewers must verify that `isTrustedHtml` genuinely evaluates provenance/approved policy rather than just checking `typeof html === "string"`. If the guard is a user-controlled boolean, it does not block taint.

## 36. Semgrep: candidate rule for raw HTML sinks

A YAML rule can locate `innerHTML` callsites in JavaScript/TypeScript. Example **candidate rule**—do not assume every match is XSS:

```yaml
rules:
  - id: review-raw-inner-html
    message: "Review HTML source and untrusted data flow at innerHTML."
    languages:
      - javascript
      - typescript
    severity: WARNING
    patterns:
      - pattern: $ELEMENT.innerHTML = $VALUE
```

It may match valid HTML constants and miss aliases/other wrappers. Use results for **manual triage**:

- Is `$VALUE` request-derived or static?
- Is there a policy-appropriate sanitizer for rich content?
- Can HTML text be replaced with `textContent`?
- Does data flow through JSON/DB/helpers/async?
- Are there CSP/Trusted Types constraints (without replacing a real fix)?

A scan returning zero findings **does not prove no reflection exists**. Rules must be tested with positive/negative fixtures and expanded for other framework sinks when needed.

## 37. CodeQL: analyzing data paths and displaying traces

CodeQL can express **taint tracking** queries using language and framework libraries. Implementation depends on pack/API versions; do not copy old API snippets assuming they work unchanged.

A solid workflow:

1. Build CodeQL databases/scans in CI of authorized repositories.
2. Pin trusted query packs and versions.
3. Enable analyzers/queries for XSS, injection, and unsafe output.
4. Inspect **source→sink** data-flow paths rather than just titles/severities.
5. For custom frameworks/wrappers, model additional sources/sinks.
6. Define transformations/sanitizers by **context**, never blanket-disabling taint.
7. Reproduce selected high-confidence paths in tests.
8. Triage false positives and refine queries from evidence.
9. Add regression queries/fixtures when new sinks appear.
10. Keep secrets/user data out of analyzer artifacts.

**CodeQL is a reasoning aid for data flow.** It cannot automatically know all runtime guards, deployment policies, or cross-DB/browser paths unless modeled.

## 38. TypeScript: branded types help distinguish plain text and trusted HTML

An architectural approach is avoiding APIs that accept everything as `string`.

```typescript
type TrustedHtml = string & {
  readonly __trustedHtmlBrand: unique symbol;
};

function renderPlainText(node: Element, value: string): void {
  node.textContent = value;
}

// Only reviewed sanitizer/markup-builder modules
// may construct TrustedHtml.
function renderApprovedHtml(
  node: Element,
  fragment: TrustedHtml
): void {
  node.innerHTML = fragment;
}
```

**Do not treat branded types as a runtime security boundary.** TypeScript types are erased at runtime and can be bypassed with type assertions. They help code review and API design when:

- Construction of `TrustedHtml` is restricted.
- Runtime sanitizers/approved builders have tests.
- No helper exports direct casts from raw strings.
- No alternative raw HTML helper bypasses policy.
- Taint from JSON/DB never becomes a trusted brand automatically.

If the product does not need rich HTML, **removing raw-HTML APIs** and using text bindings is simpler.

## 39. Search form validation: rejected values can still be reflected

Forms often re-display input after errors:

```text
POST /signup
  → validate email/username
  → render form with previous fields
```

Points to review:

- HTML text/attribute encoding on error pages.
- Does `value="..."` use quoted attributes and escaping?
- Are sensitive fields (passwords, OTPs, tokens) echoed?
- Do error messages contain raw invalid values?
- Did the server/framework normalize input before returning it?
- Is a “safe” HTML helper used inside the form component?
- Does the same data enter confirmation emails/admin notifications?
- Could response caching accidentally share form data across users?

**Validation rejection** does not mean the input disappeared; the “re-display for correction” path is often the reflective sink.

## 40. Reflection in search, filtering, and sorting

Search UIs commonly reflect:

- Search queries in headings.
- Filter labels/badges.
- Sort fields in URLs or breadcrumbs.
- Current page titles/descriptions.
- Dynamic chart labels.
- “No results for ...” error text.

These fields can also enter **database queries**.

Separate the two boundaries:

```text
raw query data
  → validate search grammar / length
  → SQL/NoSQL query via typed API
  → returned results (authz scoped)
  → render heading/results as text
```

If `sort` selects SQL `ORDER BY`, parameter binding for values cannot bind identifiers. Map input enums to constants:

```javascript
const SORT_COLUMNS = new Map([
  ["newest", "created_at"],
  ["edited", "updated_at"]
]);

const rawSort = req.query.sort;
const key = typeof rawSort === "string" ? rawSort : "";
const sortColumn = SORT_COLUMNS.get(key) ?? "created_at";
// SQL identifier comes strictly from trusted constants;
// query values must still be parameterized.
```

Use `Map` as shown or check `Object.hasOwn` if using an object to avoid reading inherited/prototype properties; keep key policy explicit. Review both the output heading and the DB sink, not just one side.

## 41. Reflected input at SQL/NoSQL/API query sinks

A value need not appear in HTML to cause injection.

Wrong SQL example:

```javascript
// UNSAFE:
const sql = "SELECT id FROM users WHERE name = '" + req.query.name + "'";
await db.unsafeQuery(sql);
```

Use bound parameters or typed query-builder APIs:

```javascript
const sql = "SELECT id FROM users WHERE name = ?";
await db.execute(sql, [String(req.query.name ?? "")]);
```

Placeholder syntax depends on the driver; this example **illustrates API binding only** and must match the real DB adapter. Add server-side tenant/permission filters.

For NoSQL, a raw object can hold operator keys; schema validation must define permitted field types/operators. **Do not turn all of `req.body` into a query object** assuming the JSON parser cleaned it.

During code review, distinguish:
- **Reflection into response:** data returned to the browser.
- **Propagation into interpreter:** data sent into SQL/NoSQL queries.
- **Shared source:** one field participating in both; review **both sinks** independently.

## 42. Runtime reflection: Java, Python, .NET, and dynamic dispatch

In some texts, “reflection input” refers to **input influencing reflection APIs** rather than “reflected user input”. This is a complementary concern, distinct from reflected XSS.

Python example:

```python
def call_action(handler, action_name, payload):
    # AVOID if action_name is client-chosen:
    operation = getattr(handler, action_name)
    return operation(payload)
```

Java example:

```java
// NEEDS REVIEW if className comes from request:
Class<?> chosen = Class.forName(className);
Object instance = chosen.getDeclaredConstructor().newInstance();
```

Similarly, `Activator.CreateInstance`/.NET reflection, JavaScript dynamic method lookup, and plugin loaders can be influenced by input.

**Risk:** Letting users choose functions/constructors/classes outside the business list, even without shell or SQL injection. Do not assume calling a reflection API is automatically unsafe; the issue is **source authority and target allowlisting**.

### Safer dispatch

```python
ALLOWED_ACTIONS = {
    "preview": lambda service, p: service.preview(p),
    "summary": lambda service, p: service.summary(p),
}

def call_action(service, action_name, payload):
    if action_name not in ALLOWED_ACTIONS:
        raise ValueError("Unsupported action")
    # Authorization for action/resource must still execute.
    return ALLOWED_ACTIONS[action_name](service, payload)
```

Action names are trusted constants. **Authorization remains mandatory**: knowing an action exists does not mean every user may invoke it.

## 43. JavaScript object property lookup is not authorization

This snippet lets users select methods:

```javascript
const handler = service[req.body.action];
await handler(req.body.payload);
```

Even when property lookup creates no new code, attackers can influence **method dispatch**. Dynamic object keys also carry inherited/prototype-property concerns depending on the object.

An explicit design:

```javascript
const ACTIONS = new Map([
  ["preview", async (principal, input) =>
    previewService.runAuthorized(principal, input)],
  ["summary", async (principal, input) =>
    summaryService.runAuthorized(principal, input)]
]);

const rawAction = req.body.action;
if (typeof rawAction !== "string" || !ACTIONS.has(rawAction)) {
  return res.status(422).json({ code: "INVALID_ACTION" });
}

const result = await ACTIONS.get(rawAction)(req.auth, req.body.payload);
return res.json({ result });
```

`runAuthorized` is an application interface that must verify actual principal/tenant/resources. Input payloads still need type/length validation and protection at downstream interpreters. **Allowlist dispatch only limits action names**, not injection inside actions.

## 44. Stored input can be reflected later in an admin UI

A comment:

```text
POST /comments → DB → GET /admin/comments → HTML viewer
```

is not reflected-XSS in the narrow sense when crossing storage; it is a **stored XSS candidate**. Still, the **find reflection input** review method traces the same data flow:

1. Source `req.body.comment`.
2. Schema/length validation.
3. DB column `comment`, without HTML-encoding prior to storage.
4. Service returns JSON or template data.
5. Does the admin UI render with `innerHTML` or text?
6. Is there a sanitizer/rich-text contract?
7. Is tenant/role AuthZ sufficient for viewers to access the record?
8. Is there a secondary email/report/log/CSV consumer?

**An “internal” database field can still hold untrusted external user data**, and admin privileges make stored XSS especially important to review.

## 45. Client hydration can turn safe reflection into a bug

An SSR page with autoescaping:

```html
<div id="preview" data-note="&lt;b&gt;Hello&lt;/b&gt;"></div>
```

When the browser parses HTML, the DOM attribute `data-note` becomes text `<b>Hello</b>`. If the client does:

```javascript
const preview = document.getElementById("preview");
const raw = preview.dataset.note;

// UNSAFE: re-parses into markup.
preview.innerHTML = raw;
```

Replace with:

```javascript
preview.textContent = raw;
```

Review invariant: **Every time a string enters a new interpreter, re-evaluate the sink.** HTML encoding during SSR does not permanently stamp data as “safe HTML”.

The same applies to JSON→DOM, DB→email, log→HTML viewer, Markdown→HTML, and CSV→spreadsheet.

## 46. Logs, CSV, Markdown, and AI are also reflection targets

Input may not enter an immediate HTML response yet appear in:

- Log messages or exceptions.
- Security audit metadata.
- SIEM-generated alerts/tickets.
- CSV/XLSX exports.
- Markdown comments rendered to HTML.
- HTML emails.
- AI prompt contexts or incident summarizers.
- Tool execution plans/job descriptions.

Each has its own interpreter:

| Reuse target | Safe when | Risk when |
| --- | --- | --- |
| Logs | Structured serialization, field allowlist, redaction | Raw CRLF forges entries, leaks tokens |
| CSV | CSV writer + spreadsheet formula policy | Cell text becomes formula |
| Markdown | Parser + sanitization, URL policy | Raw HTML or unsafe links |
| HTML email | Template autoescape, URL policy | Markup/URL injection |
| AI context | Document marked as untrusted data | Text treated as privileged instructions |
| SQL reports | Prepared queries/typed API | Raw text becomes query fragment |
| Shell replay | Fixed executable/argv | Log field becomes shell source |

**Review a field across every place it is reused**, not just where it first enters a DB/API. If a response is safe yet a log viewer uses `innerHTML`, stored/second-order injection still occurs.

## 47. Defending each HTML output context

No single `escapeUserInput` suffices for all sinks.

| Output context | Preferred mechanism | Never assume |
| --- | --- | --- |
| HTML text | Framework autoescape, `textContent` | HTML entity encoders protect JS |
| Quoted HTML attribute text | Attribute binding/encoder | Users can choose attribute names |
| URL attribute | Attribute handling + URL policy | HTML encoding allows all schemes |
| Inline event handler | Never concatenate untrusted input into source | Escaped quotes make JS source safe |
| `<script>` source | Avoid inline source; contextual serializer if needed | `JSON.stringify` alone suffices for HTML |
| CSS style | Fixed properties + typed value validation | `CSS.escape` sanitizes stylesheets |
| `srcdoc` | Treat as separate HTML document, sandbox/policy | Escaping quotes alone suffices |
| HTML comment | Never insert raw untrusted text | Comments lack parser edge cases |
| Raw rich HTML | Allowlist sanitizer, clear trust/provenance | Regex stripping `script` is a sanitizer |

### Picking fixes by requirement

**If only displaying text:** Switch to a safe text sink.

**If the product needs rich formatting:** Use a maintained HTML parser/sanitizer, tag/attribute/URL allowlists, browser tests, and clear markup provenance.

**If the value is a URL:** Parse and check policy before binding the attribute.

**If the value is JavaScript/SQL/template source:** Eliminate **building source from input**, switching to data binding/typed APIs.

### Do not double-encode blindly

Text data should be stored with its original meaning in the DB and encoded on output. Pre-encoding followed by a second autoescape can display `&lt;` instead of `<`; later someone may decode and re-parse it, creating secondary bugs.

## 48. False positives when reviewing reflected input

Some suspicious-looking search hits can be safe:

1. `res.json({q})` with JSON content type and no unsafe downstream sink.
2. React `<h2>{q}</h2>` rendering text.
3. Standard Django template autoescaping without `safe`.
4. `innerHTML` receiving only developer-owned constant markup.
5. HTML fragment produced by a maintained sanitizer with a verified policy.
6. Query `q` bound as an SQL parameter, not controlling query structure.
7. Dynamic method dispatch picking names from a server-owned enum with AuthZ.
8. Structured log serializers encoding control characters, logging no secrets, with safe viewers.
9. Request field rejected prior to any sink, and error paths reflect safely.
10. Taint path existing only in dead/test code unreachable in deployment.

**Do not use “encoder present” as a quick dismissal.** Verify the encoder matches **the exact context**, is not bypassed or re-parsed, and that the route actually executes that path.

### Unclear findings

If you cannot confirm whether template autoescaping is enabled, do not guess `SAFE` or `VULNERABLE`. Record **NEEDS VERIFICATION**, specifying the config/tests to check.

## 49. Prioritizing finding severity

A triage method can use these criteria:

| Criterion | Question |
| --- | --- |
| Reachability | Can attackers actually control the field and call the route? |
| Execution context | HTML text, JS, CSS, URL, SQL, or tool authority? |
| Authentication | Public, logged-in user, privileged operator? |
| Victim scope | Visible only to attacker, or to other users/admins? |
| Defense effectiveness | Correct contextual encoding, CSP, sanitizer, AuthZ? |
| Data scope | Are PII/secrets/tenant data present in the response? |
| Side effects | DOM structure only, or command/database mutation? |
| Exploit prerequisites | Requires specific roles/permissions or user interaction? |
| Reproducibility | Tested in an appropriate environment? |
| Uncertainty | Dynamic feature flags, browser policies, build versions? |

A “reflected” value handled strictly as text is usually not a security finding. A raw DOM sink reachable from untrusted queries can be a security issue; severity depends on victim scope, trigger conditions, and effective mitigations.

**Do not label something Critical just for containing `innerHTML`**, and never use CSP as the sole excuse to skip fixing root causes.

## 50. Writing verifiable code-review finding reports

A good report should include:

```text
Finding ID: INPUT-REFLECT-007
Title: Untrusted search term enters raw HTML response

Source:
  GET /search?q=...
  req.query.q at route handler

Propagation:
  String() → concatenate HTML fragment → res.send()

Sink:
  HTTP 200 text/html, HTML text region

Missing/ineffective control:
  No context-appropriate HTML escaping or safe template

Observed evidence:
  In isolated test, markup-like input creates a DOM element
  instead of being displayed literally as text

Impact statement:
  Reflected HTML injection/XSS candidate, depending on browser
  execution restrictions and triggering conditions

Recommended fix:
  Use autoescaped template or safe text DOM API.
  Add regression test for literal text and no new DOM nodes.

Verification:
  Test route + browser DOM + applicable response headers.
```

**Never include real user records, tokens, or system secrets in reports.** Use synthetic data and minimal repros. When testing different privileges, use only authorized accounts/tenants.

## 51. Vitest/jsdom: proving reflected text creates no DOM nodes

Unit test for a safe DOM sink:

```javascript
// @vitest-environment jsdom
import { describe, expect, it } from "vitest";

function renderSearchTerm(container, query) {
  const heading = document.createElement("h2");
  heading.textContent = "Results for " + query;
  container.replaceChildren(heading);
}

describe("reflected query as text", () => {
  it("keeps HTML-like input as literal text", () => {
    const root = document.createElement("div");
    const query = '<span id="unexpected-node">demo</span>';

    renderSearchTerm(root, query);

    expect(root.textContent).toBe("Results for " + query);
    expect(root.querySelector("#unexpected-node")).toBeNull();
  });

  it("preserves &, quotes, and Unicode", () => {
    const root = document.createElement("div");
    const query = 'Tom & Jerry "friend" 😀';

    renderSearchTerm(root, query);
    expect(root.textContent).toBe("Results for " + query);
  });

  it("entity-like text is not interpreted as markup", () => {
    const root = document.createElement("div");
    const query = "&lt;strong&gt;hello&lt;/strong&gt;";

    renderSearchTerm(root, query);
    expect(root.textContent).toBe("Results for " + query);
    expect(root.querySelector("strong")).toBeNull();
  });
});
```

This test illustrates **`textContent`**. It does not verify backend HTML templates, CSP, or browser integration. E2E tests against the real route remain necessary if the product combines SSR/hydration.

## 52. Supertest: route errors do not echo raw queries in responses

A Node/Express test using an authorized JSON body:

```javascript
import express from "express";
import request from "supertest";
import { describe, expect, it } from "vitest";

function makeApp() {
  const app = express();

  app.get("/reports", (req, res) => {
    const allowed = new Set(["created_at", "updated_at"]);
    const sort = req.query.sort;

    if (typeof sort !== "string" || !allowed.has(sort)) {
      return res.status(422).json({
        code: "INVALID_SORT",
        field: "sort"
      });
    }

    res.json({ sort });
  });

  return app;
}

describe("safe validation reflection", () => {
  it("does not return raw invalid value", async () => {
    const app = makeApp();
    const input = '<span id="user-markup">demo</span>';

    const response = await request(app)
      .get("/reports")
      .query({ sort: input });

    expect(response.status).toBe(422);
    expect(response.body.code).toBe("INVALID_SORT");
    expect(JSON.stringify(response.body)).not.toContain(input);
    expect(response.headers["content-type"])
      .toMatch(/application\/json/);
  });

  it("valid values are returned in JSON", async () => {
    const response = await request(makeApp())
      .get("/reports")
      .query({ sort: "created_at" });

    expect(response.status).toBe(200);
    expect(response.body).toEqual({ sort: "created_at" });
  });
});
```

**Not echoing raw values is an API design choice**, not a rule that every JSON endpoint must omit input in all cases. If the app needs to echo values, protect **downstream sinks**. Tests should run inside the real middleware stack with production-matching error handling/caching.

## 53. Playwright E2E: server reflection and DOM behavior

Fixture test with an HTML route or frontend displaying a query string:

```javascript
import { test, expect } from "@playwright/test";

test("search term remains text in UI", async ({ page }) => {
  const input = '<em id="user-markup">demo</em>';

  await page.goto(
    "/search?q=" + encodeURIComponent(input)
  );

  const heading = page.locator(
    "[data-testid='search-heading']"
  );

  await expect(heading).toContainText(input);
  await expect(page.locator("#user-markup"))
    .toHaveCount(0);
});
```

**E2E tests prioritize observing DOM structure**, rather than merely checking whether a string appears in the response or “no alert popup occurred”.

Supplement where appropriate:

- SSR initial HTML and post-hydration DOM.
- Error routes, redirects, deep links/hashes.
- Modals, notifications, search badges, admin pages.
- Query changes via client-side navigation without full page reloads.
- Browser variants and CSP/Trusted Types policies.
- Console/CSP violations classified by source.
- Data saved by user A and viewed by authorized user B.

All fixtures must use synthetic accounts/resources, never sending payloads to out-of-scope sites.

## 54. Django test client: HTML autoescaping and response bodies

Example assuming a `search` route in `urls.py` returning `search.html` as in section 23.

```python
from django.test import TestCase
from django.urls import reverse

class SearchEscapingTests(TestCase):
    def test_markup_like_input_is_escaped(self):
        raw = '<span id="unsafe-node">demo</span>'
        response = self.client.get(
            reverse("search"), {"q": raw}
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "&lt;span")
        self.assertNotContains(response, '<span id="unsafe-node">')

    def test_ampersand_is_encoded(self):
        response = self.client.get(
            reverse("search"), {"q": "A & B"}
        )

        self.assertContains(response, "A &amp; B")
```

These assertions verify the server HTML output string; **they do not replace browser DOM tests** if client JavaScript processes the response further. The `search` route/URL name/template must exist in the test project.

If the template renders inside an HTML attribute, base conclusions on parser/attribute structure rather than merely checking for `&lt;`.

## 55. Property-based testing: preserving the DOM boundary across many strings

A fitting property when UI renders only text:

```javascript
// @vitest-environment jsdom
import { it, expect } from "vitest";
import fc from "fast-check";

const samples = [
  "a", "<", ">", "&", '"', "'",
  "/", "=", " ", "\n", "é", "😀"
];

it("any bounded input remains text", () => {
  const corpus = fc.array(
    fc.constantFrom(...samples), {
      minLength: 0,
      maxLength: 40
    }
  ).map(parts => parts.join(""));

  fc.assert(
    fc.property(corpus, value => {
      const root = document.createElement("div");
      renderSearchTerm(root, value);

      expect(root.textContent).toBe("Results for " + value);
      expect(root.querySelectorAll("*")).toHaveLength(1);
    }),
    { numRuns: 150 }
  );
});
```

This example requires importing `renderSearchTerm` from the helper in section 51; assertions rely on the helper creating **one `h2` heading**, with raw text creating no extra nodes.

**Fuzzing boundaries:** Use bounded domains and example counts; property tests do not replace backend access-control, template sanitizer, or HTTP header tests.

## 56. Python test: runtime reflection must not call out-of-allowlist methods

For `call_action` in section 42, test dispatch using a test double:

```python
import pytest

class FakeService:
    def __init__(self):
        self.calls = []

    def preview(self, value):
        self.calls.append(("preview", value))
        return {"preview": value}

    def summary(self, value):
        self.calls.append(("summary", value))
        return {"summary": value}

    def privileged_delete(self, value):
        self.calls.append(("privileged_delete", value))
        return {"deleted": True}

def test_allowlisted_action_invokes_only_approved_method():
    service = FakeService()
    result = call_action(service, "preview", {"id": "demo"})

    assert result == {"preview": {"id": "demo"}}
    assert service.calls == [("preview", {"id": "demo"})]

@pytest.mark.parametrize("action", [
    "privileged_delete", "__class__", "__dict__",
    "missing_method", "clear_all"
])
def test_unapproved_action_does_not_run(action):
    service = FakeService()

    with pytest.raises(ValueError):
        call_action(service, action, {"id": "demo"})

    assert service.calls == []
```

**This sample proves action-name allowlisting**, without yet testing AuthZ for permitted actions. If `preview` reads data belonging to another tenant, the method must still check authenticated principal/resource.

Never put arbitrary `getattr`/`Class.forName` sources on security-critical paths simply because a client-side dropdown offers only two choices: clients can send arbitrary requests.

## 57. Redirects and response headers: test the policy, not just strings

For `/go` using the allowlist in section 29, cases to test:

| Input `next` | Expected per sample policy |
| --- | --- |
| `/dashboard` | 302 to `/dashboard` |
| `/profile` | 302 to `/profile` |
| `https://example.test` | 400 |
| `//example.test` | 400 |
| `javascript:...` | 400 |
| `/dashboard?extra=1` | 400 if not in allowlist |
| Other percent-encoded path | Accept/reject per parse contract, do not double-decode |
| String containing CR/LF | Reject or normalize per header API policy, never emit a second header |
| Unicode/long input | Reject or handle per length/format policy |

Supertest example:

```javascript
import request from "supertest";
import { expect, it } from "vitest";

it("rejects external destination", async () => {
  const response = await request(app)
    .get("/go")
    .query({ next: "https://example.test/" });

  expect(response.status).toBe(400);
  expect(response.headers.location).toBeUndefined();
});

it("redirects to approved route", async () => {
  const response = await request(app)
    .get("/go")
    .query({ next: "/dashboard" });

  expect(response.status).toBe(302);
  expect(response.headers.location).toBe("/dashboard");
});
```

`app` is the Express app exported from the sample route; in real projects, import the app with full middleware/routing.

**Do not treat an out-of-allowlist redirect as reflected XSS by default**; classify open redirect/URL policy issues accurately. If a scheme supports script execution in the browser, assess platform/browser behavior and navigation paths specifically.

## 58. Stored reflection: test both viewer authorization and the DOM sink

A user creates a comment, and later an admin reads it. Tests need two layers:

1. **Authorization:** Admin has permission to read records in tenant/scope; unauthorized users cannot read them.
2. **Output:** Comment content is text, not markup, unless a rich-HTML feature uses a sanitizer.

An integration scenario:

```text
Given tenant-A user can create comment C
And comment body is literal "<em id='foreign-node'>demo</em>"
When authorized tenant-A moderator opens admin comment page
Then rendered text equals original input
And no DOM element id='foreign-node' exists
When tenant-B moderator requests comment C
Then access is denied or hidden per application policy
And tenant-B cannot infer protected content through preview/export
```

**Stored reflection is a distinct chain from direct reflected XSS**, yet uses the same source/sink discovery method. Code reviews must inspect DB field ownership, serializers, HTML rendering, and AuthZ.

### Check other outputs

- Internal notification emails for new comments.
- CSV exports for moderators.
- Audit viewers.
- Search index previews.
- Slack/ticket integrations if present.
- Mobile WebViews.
- CMS/rich-text previews.

Fixing one component does not prove every other display site for the same field is safe.

## 59. CSP and Trusted Types: supplemental layers, not sink replacements

**Content Security Policy (CSP)** can restrict script origins and inline scripts, and emit violation reports when properly configured. **Trusted Types** in supporting browsers can restrict passing raw strings to certain DOM injection sinks.

Reviewers must know:

- CSP `Report-Only` **does not enforce**.
- CSP with `unsafe-inline` or overly broad policies loses effectiveness.
- CSP does not turn `innerHTML = untrusted` into good code review practice.
- Trusted Types do not sanitize automatically: policies creating trusted values must be audited.
- Browser support/feature differences and third-party libraries must be accounted for.
- Escape hatches like `trustedHTML(raw)` can nullify enforcement benefits.
- Other injection types like SQL/OS/LDAP/XPath are not protected by CSP.

### Right review workflow

1. Evaluate data flow and context.
2. Eliminate raw HTML/JS sources whenever possible.
3. If rich markup is required, use a sanitizer/allowlist.
4. Layer CSP/Trusted Types/sandboxing appropriately.
5. Test across browsers/hydration/third-party integrations.

**Defense-in-depth does not replace root-cause fixes.**

## 60. Practical review workflow for a pull request

Suppose a PR modifies a search page; a reviewer can execute:

1. **Scope:** New/changed routes, components, templates, backend and frontend.
2. **List sources:** `q`, `sort`, `next`, error messages, API results.
3. **List sinks:** HTML text, `href`, redirects, SQL search, CSV export, logs.
4. **Find raw escape hatches:** `innerHTML`, `dangerouslySetInnerHTML`, `Html.Raw`, `|safe`.
5. **Trace data flow:** Props, state, helpers, services, typed APIs, storage.
6. **Read configs:** Template autoescape, serializers, CSP, trusted proxies, content types.
7. **Check AuthN/AuthZ:** Who views the page; can cross-tenant data appear?
8. **Check output contexts:** Text, attribute, JS, URL, CSS, HTML fragment?
9. **Check sink APIs:** Parameter binding, argv, safe URL/HTML APIs.
10. **Triage static findings:** Never file bugs from a single grep line alone.
11. **Design minimal tests:** Reflected text, DOM structure, error paths, and redirects.
12. **Record conclusions:** Safe with rationale / needs verification / finding with repro.
13. **Fix properly:** At the sink or contract/trust boundary, never symptom-treating regexes.
14. **Follow downstream consumers:** Admin/export/log/email/AI wherever the field is reused.
15. **Ensure CI regressions:** Automated tests clearly encoding the invariant for future reviewers.

This workflow scales with taint analysis, code ownership, and security review automation, while **never skipping runtime context verification** when confirming a specific vulnerability.

## 61. Case study: search query reflected on the error path

### Legacy design

A search page uses an autoescaping template for normal results, yet when `sort` is invalid the backend builds an HTML error string via concatenation.

```text
Request: GET /search?sort=<untrusted-text>
  ↓
Validation: sort not in allowlist
  ↓
Error path: res.send("<h2>Invalid: " + sort + "</h2>")
  ↓
HTML parser reads raw source
```

### Review finding

- Query `sort` is an untrusted source.
- Validation rejection **does not terminate data flow**.
- Sink sits at `res.send` with HTML content type.
- Missing contextual encoding.
- Happy path code is safe, so tests checking only normal results miss the bug.

### Fix

Return a typed JSON error with field/reason code, or render an error template through autoescaping. Do not echo raw `sort` when unnecessary.

### Regression

- HTML-looking query values must be treated as data.
- Error path creates no new DOM nodes/attributes.
- HTTP status/error codes match the contract.
- No raw query or PII logged.
- Valid routes continue using the query builder with sort-field allowlisting.

**Lesson:** Reflected paths can exist solely inside error branches, and validation-rejected inputs still require safe output handling.

## 62. Case study: safe JSON response, unsafe DOM modal

### Legacy design

Backend returns:

```json
{
  "note": "<strong>Hello</strong>"
}
```

`application/json` is a valid data representation. After fetching, the SPA runs:

```javascript
const note = await fetch("/api/note/1").then(r => r.json());
modal.innerHTML = note.note;
```

### Review finding

- True source is a user note from DB/API.
- JSON serialization is not an HTML sanitizer.
- `modal.innerHTML` is where the browser parses HTML.
- This is **DOM-based, and potentially stored injection** if the note was saved.
- A scanner checking only backend response Content-Type misses the client sink.

### Fix

```javascript
modal.textContent = note.note;
```

If business requirements need formatting, apply a rich HTML policy and sanitizer prior to raw DOM insertion.

### Regression

- API fixture note contains markup-looking text.
- DOM modal displays literal text.
- No unwanted nodes/attributes/handler side effects.
- API authorization remains enforced per resource/tenant.

**Lesson:** Safety of a JSON response does not automatically “carry forward” into DOM HTML parsing.

## 63. Case study: action name using runtime reflection

### Legacy design

An API lets clients send `action` and the backend uses `getattr(service, action)` or `service[action]` to pick a method.

Although the response contains no HTML, request data controls **the execution path**. This is not reflected XSS; it is unsafe dynamic dispatch.

### Review finding

- Source: raw `action` from body.
- Transform: string coercion, no allowlist.
- Sink: dynamic method/class lookup.
- Preconditions: request can reach the route and the target method exists.
- Impact depends on reachable methods and AuthZ.
- Underscore/special method names may cause tests to behave differently than expected.
- WAF/XSS filters are irrelevant.

### Fix

Use a code-owned explicit action→handler map, validate per-action payloads, and enforce AuthZ inside the service. Never expose arbitrary method invocation over an API.

### Regression

Test that approved actions call the exact handler, unapproved names are rejected with zero side effects, and valid actions still check object-level permissions.

**Lesson:** Distinguish **input reflection** (data returned in output) from **runtime reflection** (data choosing executable code).

## 64. Case study: SSR initial state misinterpreted by HTML parser

### Legacy design

A server builds an HTML page by concatenating JSON initial state directly into a script element. The JSON is syntactically valid, yet the embedded HTML parser has its own end-tag rules.

### Review finding

- Source: name/note/metadata from request or DB.
- Transform: `JSON.stringify`.
- Sink: HTML source inside `<script>`.
- Missing contextual serialization contract for HTML embedding.
- Client/hydration can be impacted at HTML parsing before `JSON.parse` runs.
- CSP can limit impact without fixing how HTML is constructed.

### Fix

Prefer a separate JSON API. When SSR hydration is mandatory, use a serializer/framework utility engineered for HTML-embedded JSON and test browser parser behavior. Never concatenate raw JSON into `script` source assuming “JSON already escaped quotes”.

### Regression

- Data containing markup-like and script-closing-like sequences remains data.
- DOM structure has no additions/removals outside the template.
- Initial JSON parses accurately without exposing secrets/unauthorized fields.
- Identical behavior during server rendering and client hydration.
- CSP/Trusted Types policies hold if enabled.

**Lesson:** A string can traverse multiple sequential grammars; review **every parser layer**, not just the first serializer.

## 65. “Find reflection input” review matrix by source and context

| Source | Sink | Review/test focus | Expected safe outcome |
| --- | --- | --- | --- |
| `req.query.q` | HTML text | Template autoescaping? | Input displays literally |
| `req.query.q` | `res.send` HTML concat | Raw interpolation? | Switch to template/text |
| `req.query.sort` | Error page | Validation reject echoes value? | Typed error, no raw markup |
| `req.params.slug` | Breadcrumb | HTML text/attribute encoding? | Creates no new tags/attributes |
| `req.body.comment` | JSON API | Correct type/content type? | JSON data, no schema bypass |
| JSON note from API | `innerHTML` | Client re-parses HTML? | Use `textContent` |
| URL query | React JSX interpolation | Raw HTML escape hatch? | Text node |
| URL query | React `dangerouslySetInnerHTML` | Sanitizer/provenance? | No raw user HTML |
| Store/props | Vue `v-html` | Rich HTML policy? | No unapproved raw insertion |
| Query/state | Angular trust-bypass APIs | Truly trusted value? | No bypass on raw input |
| URL fragment | DOM `innerHTML` | Never hits server, tainted? | Safe DOM binding |
| `postMessage` data | DOM `innerHTML` | Origin, schema, and sink? | Origin checked + text |
| Django form value | HTML quoted attribute | Autoescape and quotes? | Cannot close attribute early |
| Jinja value | `render_template_string` source | Becomes template grammar? | Constant template source |
| JSP/Servlet param | HTML writer | HTML text encoding? | Data does not become markup |
| Razor model string | `Html.Raw` | Source/sanitizer? | No raw untrusted content |
| Go template value | `template.HTML` | Where is trusted type created? | Never cast raw user values |
| HTTP `next` | `Location` | URL allowlist, redirects? | Approved destinations only |
| Uploaded filename | `Content-Disposition` | Header syntax/CRLF/Unicode? | Safe header builder |
| Search `q` | SQL string builder | Bound values/identifier map? | Fixed query shape |
| JSON filters | NoSQL query object | Operator/type schema? | No raw operator objects |
| User action name | `getattr` / method dispatch | Approved action map + AuthZ? | Never invoke out-of-list methods |
| User template | Template compiler | Source/data boundary? | User text is data or sandboxed |
| Value from log | HTML log viewer | Output encoding? | Text does not become DOM |
| Value from log | CSV export | Formula interpretation policy? | Plain cell text |
| AI tool output | Automation tool | AuthZ and typed args? | Cannot self-execute instructions |
| DB comment | Admin browser | Stored taint + ACL? | No XSS, no cross-tenant leak |
| Escaped `data-*` | `innerHTML` on readback | Decode/re-parse? | Use text sink |
| Initial JSON state | `<script>` HTML source | HTML-embedded serializer? | HTML parser structure intact |
| CSS class/value | `style`/stylesheet | Property/value allowlist? | No raw CSS source input |
| Partner URL | Server-side fetch | Scheme/host/DNS/IP policy? | No SSRF |
| Raw exception text | HTTP error response | Stack/query/PII present? | Minimal error contract |
| Raw header | Security audit | Trusted source identity? | Server-supplied metadata |
| Request resource ID | Lookup/AuthZ | Consistent canonicalization? | Never reads wrong object |

**This matrix is a guide for inspection points, not a list of guaranteed bugs at every callsite.** Reviewers must confirm reachability, source provenance, sink contracts, and observed evidence.

## 66. Complete checklist when reviewing reflection input

### Identifying entry points and data sources

- [ ] Documented endpoint/method/field and authorized callers?
- [ ] Checked query, path params, body, form, cookies, headers, filenames, or GraphQL variables?
- [ ] Checked URL hash, `location.search`, `postMessage`, storage, or WebSocket/SSE sources on frontend?
- [ ] Checked data entered by other tenants/users and read back from DB/APIs?
- [ ] Checked untrusted external APIs/webhooks/logs/prompts/tool outputs?
- [ ] Checked sources inside error handling, debug pages, or audit viewers?
- [ ] Verified `X-Forwarded-For`, tenant/actor/request IDs per trusted context?
- [ ] Distinguished **direct reflection**, DOM-based, and stored data flows?
- [ ] Checked **runtime reflection/dynamic dispatch** when requests supply action/class/method names?

### Tracing through transformations and the codebase

- [ ] Mapped source→transform→sink with exact file/function/callsites?
- [ ] Searched sinks via code search and reviewed wrappers/helpers?
- [ ] Followed aliases, assignments, return values, promises, callbacks, and state?
- [ ] Connected service boundaries, queues/caches/DB, or JSON round-trips?
- [ ] Verified actual autoescape/template engine/configs instead of guessing?
- [ ] Checked actual behavior/context of every function named `sanitize`/`escape`?
- [ ] Checked for decode/normalize/lowercase/re-parse after validation or encoding?
- [ ] Avoided marking taint trusted just because it entered DB or had a source signature?
- [ ] Verified static analysis models framework-specific sources/sinks and sanitizers?
- [ ] Confirmed Semgrep/CodeQL findings via real paths/reachability?
- [ ] Checked alternate paths running only in error branches, feature flags, or admin routes?
- [ ] Checked downstream consumers rendering/exporting the same field missed by scans?

### Output contexts and interpreter defenses

- [ ] HTML text uses autoescaping, JSX/text bindings, or `textContent`?
- [ ] Quoted attributes use safe bindings and fixed attribute names?
- [ ] Never concatenates input into event handlers, inline scripts, or dynamic template source?
- [ ] Never uses `innerHTML`/`outerHTML`/`insertAdjacentHTML` on raw user text?
- [ ] React `dangerouslySetInnerHTML`, Vue `v-html`, Angular bypass APIs all have trust policies?
- [ ] Django `|safe`/`mark_safe`, Jinja `Markup`/`|safe`, Twig `|raw` reviewed?
- [ ] Razor `Html.Raw`, Thymeleaf `th:utext`, and Go `template.HTML` have trusted sources?
- [ ] If rich HTML is supported, does the sanitizer have a parser, allowlist, and URL restrictions?
- [ ] JSON embedded in HTML/`<script>` uses an appropriate contextual serializer?
- [ ] `href`/`src`/`Location` enforce URL scheme/host/redirect policies?
- [ ] `Content-Disposition`/custom headers enforce field grammar and CRLF protection?
- [ ] CSS properties use typed values, never raw user stylesheets?
- [ ] SQL/NoSQL use parameterized/typed APIs with allowlisted dynamic identifiers/operators?
- [ ] Shell/processes use fixed executables, argv, sandboxes, and allowlisted options?
- [ ] LDAP DNs/filters and XPath use grammar-accurate encoders/bindings?
- [ ] CSV/XLSX enforce formula policies beyond delimiter quoting?
- [ ] Log viewers use structured logs and safe DOM rendering?
- [ ] LLM/tool workflows do not derive authority from raw text or reflected instructions?
- [ ] Dynamic class/method lookups use action maps and object-level authorization?
- [ ] CSP/Trusted Types treated as defense-in-depth, not fixes for raw sinks?

### Evidence, permissions, reporting, and regressions

- [ ] Proven whether users/attackers actually control the source?
- [ ] Proven source reaches sink on an executable path?
- [ ] Verified AuthN/AuthZ and tenant/resource scoping?
- [ ] Distinguished “data reflected” from “data interpreted as code/markup”?
- [ ] Verified Content-Type, parser/DOM behavior, and real browsers?
- [ ] Tested error responses, not just happy paths?
- [ ] Tested quotes, `<`, `>`, `&`, entities, Unicode, and newlines?
- [ ] DOM tests prove no unintended nodes/attributes are created?
- [ ] Stored tests verify user A creates data, authorized user B views, and tenant C is blocked?
- [ ] Tested URL redirects/header safety and external destinations?
- [ ] Tested dynamic dispatch rejecting unapproved names without calling privileged methods?
- [ ] Tested auth-aware SQL/NoSQL queries and object-level permissions?
- [ ] Code review findings clearly record path, preconditions, expected/actual, and impact?
- [ ] False positives documented with rationale rather than silently ignored?
- [ ] Cases lacking config/runtime evidence recorded as `NEEDS VERIFICATION`?
- [ ] Reproducers use synthetic data without exposing secrets or PII?
- [ ] Regression tests run in authorized CI/test environments, never out-of-scope production?
- [ ] Fixes eliminate unsafe sinks or apply context-specific policies rather than regex blacklists?
- [ ] Re-inspected other sites using the same field after fixing?

## 67. Key takeaways

**Find reflection input** is a code review technique grounded in **data provenance and where data is consumed**, rather than merely noticing a query parameter appearing in HTML or an API echoing a value.

Ten core principles:

1. **Find real sources:** HTTP queries/bodies/headers, DOM URLs/hashes/messages, DB/external data.
2. **Trace taint:** Assignment, decoding, normalization, helpers, state, APIs, queues, and storage **do not clear trust risks on their own**.
3. **Find real sinks:** Responses, DOM HTML, JavaScript/CSS/URLs, SQL/NoSQL, shells, templates, logs, CSVs, and tools.
4. **Classify reflection properly:** Echoing text is normal behavior; XSS/injection occurs only when data is treated by an interpreter as unintended syntax.
5. **Verify output context:** Context-appropriate autoescaping and safe APIs beat regex blacklists.
6. **Do not overlook error paths:** Rejected inputs can still appear in error pages or log viewers.
7. **Do not blindly trust storage or serialization:** JSON/DB/HTML-encoded text can be re-parsed at another sink.
8. **Recognize runtime reflection separately:** User-driven dynamic class/method dispatch needs explicit allowlists and authorization.
9. **Use tools without dropping reasoning:** Code search, Semgrep, and CodeQL find candidates; path/reachability and browser/sink tests confirm conclusions.
10. **Fix at the root and lock against regressions:** Choose safe text bindings, contextual encoding, policy-driven sanitizers, bound queries, and typed APIs; test DOM, permissions, and side effects.

**Most important invariant:** **Data from requests, browsers, DBs, or any untrusted source may be returned to users as data, but must never become HTML/JS/CSS/SQL/shell/template syntax, privileged method names, or tool instructions. Every time data crosses a parser or authority boundary, reviewers must prove it remains in the proper context and under proper authorization.**
