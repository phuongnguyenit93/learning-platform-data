# Reflected XSS and Response Context Comparison

A search endpoint accepts a `q` parameter and displays “Results for: ...”. If the application places the `q` value directly into HTML content, tag attributes, JavaScript snippets, or URLs without applying context-appropriate protection, caller-supplied data can be **interpreted by the browser as code or behavior**, rather than plain text. This is the classic scenario of **reflected cross-site scripting (reflected XSS)**. However, the mere appearance of a test string in an HTTP response is not sufficient to conclude the application has XSS: you must examine **which context it is placed into, how it is transformed/encoded, and how the browser actually processes it**.

This lesson belongs to the **Browser Security** chapter of the **DEVSECOPS_SAST_DAST** module. The goal is to properly verify the boundary between untrusted data and browser rendering contexts, compare **SAST results using Semgrep/CodeQL** with **DAST using OWASP ZAP**, handle false positives, and integrate safe tests into **CI/CD**.

**After this lesson, you will be able to:**

- Distinguish reflected XSS from stored XSS, DOM-based XSS, and responses containing only properly encoded text.
- Trace the path **source → transformation → output sink → browser context** for data coming from query parameters, path segments, request bodies, headers, or application errors.
- Identify HTML text, HTML attribute, JavaScript, JSON, URL, CSS, and DOM contexts; choose appropriate protections instead of relying on a single generic escape function.
- Build verification checks on staging using **harmless markers**, compare raw responses with the rendered DOM, and avoid drawing conclusions solely from the presence or absence of a scanner alert.
- Fix issues in Spring/Thymeleaf templates, DOM APIs, and HTTP responses; evaluate CSP, Trusted Types, and defense-in-depth measures.
- Create regression tests per context and design a quality gate that distinguishes confirmed findings, false positives, and insufficient scan coverage.

> **Practice principle:** Only test authorized applications, preferring an isolated staging environment with synthetic accounts and data. The markers in this lesson do not execute JavaScript and do not access user information. Do not use payloads that steal cookies, exfiltrate data, or escalate privileges to prove a rendering flaw. If a path capable of script execution is discovered, stop at sufficient verification evidence within the authorized scope.

## 1. What Is Reflected XSS and How Does It Differ from Other Types?

**Reflected XSS** occurs when an application takes data from the **current request** and returns it in the response in a way that allows the browser to interpret it as active content within the application's origin. Input data typically resides in query parameters, paths, forms, headers, fragments processed by JavaScript, or error messages.

For example, a user requests the search page:

```http
GET /search?q=Quarterly HTTP/1.1
Host: staging.example.test
Accept: text/html
```

If the response returns:

```html
<h1>Results for: Quarterly</h1>
```

that is **normal functionality**. The risk arises if input from `q` is **concatenated into HTML/JavaScript code** without context-appropriate protection; a string with special characters can alter page structure or execute according to browser semantics.

| XSS Type | Data Source | Key Characteristic | Appropriate Verification |
|---|---|---|---|
| **Reflected XSS** | Current request: query, body, header, path | Value is reflected within the same processing cycle | Compare input against response/DOM and context |
| **Stored XSS** | Data saved and later viewed by others: comment, profile, ticket | Involves a storage step and subsequent playback | Inspect storage → retrieval flow, multiple sessions |
| **DOM-based XSS** | DOM sources such as `location.search`, `location.hash`, `postMessage` | Client-side JavaScript passes data to a dangerous DOM sink | Trace JS runtime execution and DOM mutations |
| **Reflected DOM XSS** | Request affects data immediately received by JS, or URL read by JS | Can be simultaneously reflected and DOM-based | Inspect both server response and client-side sink |

These labels are not mutually exclusive: a flaw may **reflect data from a request** and only execute when client-side JavaScript processes it. The purpose of classification is to identify the **data path and remediation**, not merely to assign a label.

**Related CWE:** CWE-79 is commonly used for XSS variants. Concluding a specific case requires documenting the context, data source, how the browser interprets it, and its impact; an alert tagged with CWE-79 does not by itself guarantee a verified vulnerability.

## 2. Conditions for Reflected Data to Become XSS

A high-quality XSS finding must answer four questions:

1. **Does the caller control the data?** For example, `q` is received over HTTP without being constrained to a trusted value.
2. **Does the data reach a response/DOM interpreted by a browser?** A string written to a server log, CSV file, or JSON returned to another service-to-service consumer does not automatically create XSS on an HTML page.
3. **Does the context allow the input to alter structure or active behavior?** HTML text, attributes, JavaScript, URLs, and CSS have different parsing rules.
4. **Is the protection applied correctly at the output point?** HTML encoding does not automatically neutralize JavaScript strings, URL schemes, or event-handler values. CSP can reduce impact, but it does not replace output encoding.

```mermaid
flowchart LR
    A["HTTP q / path / header / body"] --> B["Controller / view model"]
    B --> C["Template / JSON / script / DOM"]
    C --> D{"Response context"}
    D -->|HTML text| E["Encode for HTML text"]
    D -->|HTML attribute| F["Quote + attribute encoding"]
    D -->|JavaScript| G["Proper JS/JSON serialization; prefer avoiding inline"]
    D -->|URL| H["Scheme allowlist + URL validation + attribute encode"]
    D -->|DOM| I["textContent / non-HTML-parsing API"]
    E --> J["Browser render"]
    F --> J
    G --> J
    H --> J
    I --> J
```

**Important:** a data path that appears “sanitized” is not proof of safety unless you know **which context it was sanitized for**. A function that strips angle brackets or quotes may be inappropriate for where the output is actually used.

### Three Phenomena to Distinguish

- **Controlled reflection:** the user enters `<em>demo</em>`, the response contains `&lt;em&gt;demo&lt;/em&gt;`, and the DOM displays the exact input string as text. This is reflection **that does not alter DOM structure** in an HTML-text context.
- **HTML injection:** the same input creates an actual `<em>` element in the DOM. This proves input can modify HTML structure at the probe point and is a defect needing remediation; it does not by itself prove JavaScript execution.
- **Verified XSS:** there is evidence in an authorized environment that untrusted data enters an executable/code-controlling context; executing harmful behavior is not strictly necessary to confirm the risk.

## 3. Mapping Data Sources and Reflection Points

An application may reflect input in many places beyond search results.

| Source | Example | Reflection Location | Questions to Check |
|---|---|---|---|
| Query string | `/search?q=...` | Result heading, title, filter URL | HTML text or attribute value? |
| Path segment | `/products/{slug}` | Breadcrumb, 404 message, `canonical` link | Are there multiple decode/encode layers? |
| Form body | `name`, `message` | Form validation error, preview, confirmation | Is it rendered as HTML? |
| Header | `User-Agent`, `Referer`, locale header | Debug page, error message | Is the header client-controlled and rendered in the view? |
| Cookie or session metadata | `displayName`, locale | Banner, navbar, login error | Is it server-verified and encoded? |
| API error message | `error.detail` | Toast, dialog, error page | Does the client use `innerHTML` or `textContent`? |
| Server response from internal API | Field previously written by user | Dashboard, widgets | Stored/second-order or reflected? |
| Browser location | `location.search/hash` | Client-side routing and DOM update | Which DOM-based sink receives the value? |

**Trust boundary:** data from an internal API or database is not automatically safe. If an attacker can control the content at an earlier step, it must still be treated as untrusted data when output to the browser.

When tracing with SAST, document the **exact transformation chain**: input → URL decoding → normalization → validation → view model → template/serializer → output sink. Transformation steps can change behavior; for example, encoding once in the controller and having the template escape again causes double encoding, or a template using “raw HTML” bypasses the control.

### Combining API and Browser Analysis

If an endpoint returns `application/json`, you must determine **how the client consumes it**: using `textContent`, assigning input to a safe property, or passing it to `innerHTML`/a template engine? Valid JSON does not become XSS by itself if treated strictly as data; however, the same JSON string can become dangerous when embedded into an inline script or converted into unsafe HTML.

## 4. Response Context Determines the Prevention Strategy

This table is the core of the lesson. A marker with identical characters can lead to different conclusions depending on where it appears.

| Context | Example Output Point | Preferred Protection | Common Mistake |
|---|---|---|---|
| **HTML text node** | `<p>...</p>` | HTML text encoding; template auto-escape | Concatenating raw input into response |
| **Quoted HTML attribute** | `<input value="...">` | Quote attribute and apply attribute encoding | Leaving unquoted or only escaping `<` |
| **Event-handler HTML attribute** | `onclick="..."` | **Do not insert data into event-handler code**; use separate listeners | Applying HTML escaping and assuming it is safe for JS |
| **JavaScript string/script** | Inline `<script>...` | Avoid inline; if unavoidable, proper serialization for both HTML-script and JS contexts | Using HTML encoding as JS escaping; forgetting `</script>` |
| **JSON response** | `Content-Type: application/json` | Standard JSON serializer + accurate content type | Manual JSON string concatenation, or client passing JSON field to `innerHTML` |
| **URL attribute** | `href`, `src`, `action` | URL/scheme allowlist + attribute encoding | Only HTML-escaping while allowing active schemes |
| **CSS context** | `style` or style tag | Avoid user-supplied CSS; allowlist properties/values | Assuming HTML escaping covers CSS grammar |
| **DOM text** | `textContent` | Use text APIs | Switching to `innerHTML` to “support formatting” |
| **DOM markup** | `innerHTML`, `insertAdjacentHTML` | Avoid; if rich HTML is required, use a trusted sanitizer with strict policy | Writing custom regex to strip a few tags |
| **HTML inside SVG/MathML** | Embedded markup | Do not pass untrusted markup directly; use appropriate sanitizer | Testing only standard HTML tags |

**There is no single “XSS escape” valid for every context.** Verification must explicitly record **which syntax ultimately parses the input**: HTML, JS, URL, CSS, or a processing pipeline spanning multiple syntaxes.

### Nested Contexts

For example, a value placed inside a **URL within an HTML attribute**: first validate that the URL and scheme are permitted, then encode to place the value inside a quoted HTML attribute. If a value lies inside a **JavaScript string within an HTML script element**, you must account for both HTML parsing and JavaScript parsing; you cannot simply call `replaceAll("'", "\\'")` and assume it is safe.

## 5. HTML Text: Distinguishing Plain Text from Real Markup

A Spring controller receives a search keyword:

```java
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;

@Controller
class SearchPageController {
    @GetMapping("/search")
    String search(
        @RequestParam(defaultValue = "") String q,
        Model model
    ) {
        model.addAttribute("query", q);
        return "search";
    }
}
```

The controller **only places data into the model**. Calling `model.addAttribute` does not by itself determine whether XSS exists; how the template renders `query` into the response is the decisive factor.

With **Thymeleaf**, the safer way to insert a value into an HTML text node is to use the engine's escaping mechanism:

```html
<!-- templates/search.html: safe example for text region -->
<!doctype html>
<html lang="vi" xmlns:th="http://www.thymeleaf.org">
<head>
  <meta charset="utf-8">
  <title>Search</title>
</head>
<body>
  <h1>Kết quả cho:
    <span data-testid="search-query" th:text="${query}">Từ khóa</span>
  </h1>
</body>
</html>
```

**Key idea:** `th:text="${query}"` reads the value from the model and escapes it when placing it into **HTML text**, preventing input from becoming a new tag at that position. Escaping behavior must still be verified against the project's actual templates and Thymeleaf version.

**Pattern requiring caution:**

```html
<!-- DO NOT use with untrusted input unless sanitized with a strict policy. -->
<span th:utext="${query}"></span>
```

`th:utext` outputs **unescaped text**; it is a high-priority review point when the source is user input. However, you cannot conclude every `th:utext` is XSS: if the value is static server-controlled markup or HTML sanitized under a strict policy, the verdict and risk level differ. You must trace the source back and verify.

### Two Non-Script-Executing Test Markers

Use `MARKER_REFLECT_001` to confirm reflection. Then use a **harmless** structural marker:

```text
<em data-xss-probe="1">MARKER_REFLECT_001</em>
```

For areas intended to display **plain text**:

- The raw response may contain HTML entities such as `&lt;em data-xss-probe=...&gt;`. The browser DOM will have `textContent` equal to the exact string entered by the user.
- The DOM **must not contain an element** `em[data-xss-probe="1"]` created by the input.
- If a new `<em>` element appears in the DOM, the input is affecting HTML structure. This is **HTML injection** in the tested context, requiring triage and remediation; it is not yet proof of JavaScript execution.

Findings must be checked against the **UI contract**. If that field is allowed to render sanitized rich HTML, a test asserting “no `em` element allowed” could be a **test false positive**; you need an explicit markup allowlist policy and tests for disallowed active structures.

## 6. HTML Attributes: Quoting and Attribute-Specific Encoding

A search field may reflect the keyword in `value`:

```html
<input type="text" name="q" value="TEXT_FROM_REQUEST">
```

If the value is inserted raw into a quoted attribute, quote characters can terminate the attribute value and alter tag structure. Proper HTML attribute encoding ensures special characters remain **attribute content**, not syntax that creates another attribute.

Test using a non-executing marker:

```text
" data-xss-probe="marker-attr-001
```

If the input element gains an extra `data-xss-probe` attribute after rendering, that indicates the **attribute boundary was broken**. If the marker stays strictly inside the `value` as text without creating a new attribute, that is the expected result for this output point.

### Thymeleaf Attribute Example

```html
<!-- Query is attribute data handled by the template engine. -->
<input type="text" name="q" th:value="${query}">
```

Even when the engine escapes values, **always quote attributes in the HTML source** and verify exact syntax. Do not use string concatenation to build an entire HTML tag from input and pass it to `th:utext`.

**An important distinction:** never use untrusted input as an **attribute name**, tag name, or event-handler body. For instance, `onclick` and `onerror` have JavaScript semantics, so “HTML-escaped” does not resolve the risk if the application intentionally places input into executable code. Use `addEventListener` with fixed logic, passing data via properly encoded data attributes or appropriate DOM APIs.

## 7. URLs: HTML Encoding Is Insufficient for Dangerous Schemes

A link may contain user input as follows:

```html
<a href="USER_SUPPLIED_URL">View link</a>
```

Protecting solely with HTML attribute encoding preserves tag structure, but **does not determine whether the target URL is safe**. A URL with an active or disallowed scheme can be handled differently by the browser than a standard HTTP URL. To reduce risk:

1. Specify whether links may point only to **internal paths**, or to a specific scheme/host allowlist required by business logic.
2. Parse the URL using an appropriate API and check scheme, origin/host, redirects, path, and encoding; do not simply check for `"http"` at the start of the string.
3. Normalize and constrain according to policy, including relative and protocol-relative URL forms where applicable.
4. Insert the **approved** URL into a quoted attribute using attribute encoding.
5. For links opening in a new tab, apply `rel="noopener noreferrer"` where appropriate and control `target` by design; this is link hardening, not a substitute for URL validation.

### Do Not Equate URL Validation with HTML Escaping

- `href` requires URL type/scheme validation.
- `src` on images or media has a different resource policy than navigation links.
- `form action` determines where data is submitted, which can leak input if arbitrary URLs are permitted.
- `iframe src` and `srcdoc` carry distinct risks; `srcdoc` contains HTML and cannot be handled like a normal URL.

A page with a strict **CSP** may restrict certain execution behaviors, but CSP is no reason to allow untrusted input to become an arbitrary URL.

## 8. JavaScript and JSON: Two Different Parser Layers

### Avoid Embedding Data in Inline Scripts

Error-prone example:

```html
<script>
  const searchQuery = "USER_INPUT_INSERTED_HERE";
</script>
```

Here, data must be safe not only under **JavaScript string grammar** but also under the **HTML parser** surrounding `<script>`. In HTML, the HTML parser can process a script-closing sequence before the JavaScript parser treats the content as a string. Therefore, do not hand-roll a few quote replacements to cover the entire context.

**Preferred solution:** avoid inline scripts containing user data. Serve data from a JSON API via a standard JSON serializer, fetch it on the client with `fetch()`, and attach it to the DOM using `textContent` or an appropriate property.

```javascript
async function renderSearchSummary() {
  const response = await fetch("/api/search-summary", {
    credentials: "same-origin"
  });
  if (!response.ok) throw new Error("Failed to load data");

  const data = await response.json();
  document.querySelector("#search-summary").textContent =
    String(data.query ?? "");
}
```

In this example, **the string from JSON is not parsed as HTML** at the DOM insertion point. The API itself still requires authentication/authorization checks and proper response content types; `textContent` does not prevent flaws if the same value is reused in another dangerous sink.

### What Does a Proper JSON Response Require?

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff

{"query":"<em data-xss-probe=\"1\">MARKER_REFLECT_001</em>"}
```

A string containing `<` inside **valid JSON** does not automatically prove XSS: the browser does not turn API JSON data into HTML elements on another page by itself. You must examine whether the client uses `textContent`, `innerHTML`, a template renderer, or another library.

**Do not construct JSON via string concatenation**; use a standard serializer to properly escape strings and data types. Exercise caution when embedding serialized JSON **directly into an HTML `<script>` tag**, because HTML script parsing applies; prefer avoiding this design or using context-appropriate escaping supported by the framework.

### JavaScript Context Differs from HTML Text

Operations requiring review:

- Inserting input into string literals, template literals, or code source.
- Using `eval` or `new Function` with input.
- Using `setTimeout`/`setInterval` with string code arguments.
- Inserting input into inline event handlers.
- Assigning raw HTML into the DOM instead of text.

Do not assume every string operation in JavaScript is XSS; risk depends on whether the **sink interprets it as code/HTML or merely stores/displays it as text**.

## 9. DOM-Based Reflected XSS: When the Server Response Does Not Contain Input

An SPA can return a fixed HTML shell and let JavaScript read URL parameters:

```javascript
const params = new URLSearchParams(window.location.search);
const query = params.get("q") ?? "";

// Risky example: query can be parsed as HTML markup.
document.querySelector("#summary").innerHTML = query;
```

This path may not reflect input in the **server's HTTP response bytes**. If DAST only searches for markers in `response.text()`, it will easily miss this flaw. You must observe the **DOM after scripts execute**, confirming that input comes from `location.search` and flows into `innerHTML`.

Fix when only plain text is needed:

```javascript
const params = new URLSearchParams(window.location.search);
const query = params.get("q") ?? "";

// The string is treated as text, not HTML.
document.querySelector("#summary").textContent = query;
```

If business logic requires formatted rich text, define an allowed markup set, use a **maintained sanitizer** suited to the context, and enforce the policy upon DOM insertion. Do not write ad-hoc regexes to strip tags or only remove `<script>`: HTML has many syntaxes, attributes, namespaces, and execution mechanisms.

### DOM Sinks to Audit

| Sink/API | Behavior | Remediation Direction |
|---|---|---|
| `element.textContent` | Sets text content | Preferred for untrusted text |
| `document.createTextNode` | Creates a text node | Preferred when building DOM incrementally |
| `element.setAttribute("title", text)` | Sets attribute data | Suitable for non-executable attributes; choose attribute names carefully |
| `element.innerHTML` | Parses string as HTML | Avoid with untrusted input; sanitize if rich HTML is required |
| `element.outerHTML` / `insertAdjacentHTML` | Replaces/inserts browser-parsed markup | Audit as an HTML sink |
| `document.write` | Writes markup into document | Avoid in new code, especially with input |
| `eval` / `Function` | Interprets string as JavaScript | Never pass untrusted input here |
| `location.href` / `window.open` | Navigation | Validate URL/scheme/origin; do not treat as a text sink |
| `setAttribute("on...", value)` | Assigns handler in some cases | Never use external data for handler code |

**Nuance:** `setAttribute` is relatively safe for harmless data attributes, not as a universal sanitizer. Attribute name and content determine semantics: `title` differs from `href` and from `onclick`.

### DOM XSS and CSP/Trusted Types

CSP can restrict script execution in many situations. **Trusted Types** (in supporting browsers, primarily Chromium-based) can enforce policies requiring certain DOM sinks to receive values produced through a controlled mechanism. However, both are **defense-in-depth**; they do not fix context-mismatched rendering, missing URL validation, or browsers without full support.

## 10. Context-Based Response Verification Workflow

A reflected XSS finding should be verified with **evidence of both data flow and response context**, not solely because a scanner located a marker.

### Step 1 — Record Input and Execution Conditions

Record the method, route template, parameter, content type, user/role, login state, locale, feature flag, and artifact version. Example:

```text
Method: GET
Route: /search
Input: q
Role: anonymous
Expected context: HTML text in #search-query
Test data: MARKER_REFLECT_001
Artifact: staging commit/image digest (recorded at runtime)
```

### Step 2 — Send a Neutral Marker

First use a markup-free string like `MARKER_REFLECT_001`. Check whether the response reflects it, where, how many times, and whether a redirect or another API handles rendering.

**Failure to find the marker** may occur because input was normalized, the app changed routes, the response was cached, auth failed, a branch was inactive, or only **client-side reflection** occurred. Absence of a marker in a single response does not prove “no XSS”.

### Step 3 — Choose a Harmless Context-Specific Marker

| Suspected Location | Non-Executing Marker | What to Verify |
|---|---|---|
| HTML text | `<em data-xss-probe="1">MARKER</em>` | Does it create a new element or display as text? |
| Quoted HTML attribute | `" data-xss-probe="marker` | Does it create an unintended attribute? |
| JS string | String containing quotes/backslashes per test fixture | Is it serialized as data or does it alter script syntax? |
| JSON | String containing `<`, `"`, newline per fixture | Does response remain valid JSON and does client treat it as data? |
| URL attribute | Allowlisted test URL and invalid scheme variants | Which scheme/origin is accepted, is there a redirect? |
| DOM source | Marker in `location.search` | Does post-render DOM contain new nodes or hit an HTML sink? |

Executing JavaScript is unnecessary to detect an unescaped HTML text field. A structural marker **that only produces a harmless element** is sufficient to prove **HTML injection** in that context; classifying it as XSS requires evaluating reachability to an active context and actual filtering policies.

### Step 4 — Compare Raw Response with Parsed DOM

Compare **two layers**:

1. **HTTP response bytes:** `Content-Type`, `charset`, `X-Content-Type-Options`, body, redirects, HTTP status; how were characters encoded?
2. **Runtime DOM:** nodes, attributes, `textContent`, JavaScript-generated mutations, DOM structure in the browser under active CSP.

Example for an HTML-text context:

| Input | Expected Raw Response | Expected DOM |
|---|---|---|
| `MARKER_REFLECT_001` | Marker present in text | Text node displays marker |
| `<em>MARKER</em>` | `&lt;em&gt;MARKER&lt;/em&gt;` or equivalent encoding | Displays literal `<em>MARKER</em>`, no `em` created |
| `" data-xss-probe="x` in `value` | Quotes appropriately encoded | Still a single `value` attribute, no new attribute created |

**Do not compare raw responses against a single hardcoded string** if the framework may use equivalent entities or different Unicode normalization. When checking attributes, DOM APIs and parsers reflect browser behavior more accurately than string matching. When checking a JavaScript context, evaluate **how the browser parses the HTML script block**, not just the final string value.

### Step 5 — Check Variants That Alter Context

- Is the same input reflected simultaneously in the **heading, input value, page title, script, and link**?
- Does the response differ between `Accept: text/html` and `Accept: application/json`?
- Do 404 or validation error pages use a separate template that omits escaping applied on the success page?
- Are there desktop/mobile modes, other locales, feature flags, or A/B variants using different renderers?
- Does a response cache/CDN/proxy alter `Content-Type` or inject headers/templates?
- After a redirect, does the input appear in the `Location` header or target page?

An endpoint can be **safe at the first reflection point** yet vulnerable at the second. Evaluate each **sink × context**, rather than collapsing the entire page into a single verdict.

## 11. Spring/Thymeleaf Example: The Real Bug Lives in the Template

The same controller puts `q` into the model, yet three template implementations can exist:

```html
<!-- Approach A: escape as HTML text -->
<p>Search: <span th:text="${query}"></span></p>

<!-- Approach B: output unescaped markup, requires reviewing source/sanitizer -->
<p>Search: <span th:utext="${query}"></span></p>

<!-- Approach C: render value inside an attribute via engine -->
<input type="search" th:value="${query}">
```

In the example above, `${query}` is a Thymeleaf model expression. For **A** and **C**, the engine applies escaping at the corresponding output region per contract; for **B**, unescaped output is a dedicated review point. If `th:utext` is still required for rich HTML, you must prove a **trusted sanitizer protects the entire data path**.

### Why “Input Sanitization” Alone May Not Suffice

Suppose the controller runs `escapeHtml(q)` and stores the result in the model. If the template encodes it again, users may see `&amp;lt;` due to **double encoding**. If the value is later used in a JavaScript context, HTML escaping in the controller may be inadequate. Therefore, the design should keep **data as raw data** in the model and apply **output encoding at the sink**, using the appropriate template engine/API for the display context.

Input validation is still needed to constrain length, schema, value type, and search semantics, but it **does not replace output encoding**. Legitimate users can enter `<`, `>`, quotes, or names containing apostrophes.

### When Response HTML Is Constructed Manually

A Java Servlet or handler might write directly to the output:

```java
// UNSAFE CODE: example to identify raw reflection.
String q = request.getParameter("q");
response.setContentType("text/html; charset=UTF-8");
response.getWriter().write("<p>Search: " + q + "</p>");
```

Data `q` goes directly into an **HTML text** region without encoding. The fix is to use an auto-escaping template engine, or a maintained encoder **specific to the HTML text context** at write time. Do not use that same encoder to emit JavaScript strings, URL schemes, or CSS.

If a simple API only needs to return plain data, `text/plain` with the proper MIME type may be more appropriate; however, changing response content types must follow the client contract and verify that no other place feeds that text into an HTML sink.

## 12. Playwright Example: Safely Verifying Reflection via the DOM

A browser-based test for `/search` can verify that markup-like input is displayed **literally as text**. There is no need to load external files, create event handlers, or execute script from input.

```typescript
// tests/security/reflected-xss.spec.ts
import { test, expect } from '@playwright/test';

test('search query remains text, not HTML markup', async ({ page }) => {
  const baseUrl = process.env.DAST_STAGING_BASE_URL;
  const approvedHost = process.env.DAST_APPROVED_HOST;

  if (!baseUrl || !approvedHost) {
    throw new Error('Missing approved staging URL/host');
  }

  const origin = new URL(baseUrl);
  if (origin.protocol !== 'https:' || origin.hostname !== approvedHost) {
    throw new Error('Do not run against hosts outside staging scope');
  }

  const marker = 'MARKER_REFLECT_001';
  const probe = '<em data-xss-probe="1">' + marker + '</em>';

  const target = new URL('/search', origin);
  target.searchParams.set('q', probe);

  const response = await page.goto(target.toString(), {
    waitUntil: 'domcontentloaded'
  });

  expect(response).not.toBeNull();
  expect(response!.status()).toBe(200);

  // This endpoint's contract is HTML.
  const contentType = response!.headers()['content-type'] ?? '';
  expect(contentType).toContain('text/html');

  const value = page.locator('[data-testid="search-query"]');
  await expect(value).toHaveText(probe);

  // Ensure user-supplied string does not create an actual <em> tag in the DOM.
  await expect(page.locator('em[data-xss-probe="1"]')).toHaveCount(0);
});
```

**Test conditions and limitations:**

- Selector names and endpoint contracts are examples; replace them with the real staging app. Checking `textContent` follows the text-node contract—do not use this test for areas allowing rich HTML.
- Uses a harmless marker with an `em` tag; creating an element does not itself prove JavaScript execution, but it is evidence that an escaping layer failed for an **HTML-text-only field**.
- The script only sends GET requests to `/search` on a validated staging host; if GET has side effects in the app, impact must still be evaluated before running.
- `response.headers()` does not prove all headers/cookies are safe; its sole purpose here is checking the page's content type.
- Isolate user/role sessions when pages have user-specific content; do not use real cookies or write raw HARs containing tokens into public artifacts.
- If the page builds content from API/JS after load, DOM assertions verify that behavior. If you need to know whether the marker is in the raw response, capture the response body in the test environment and redact/handle it appropriately.
- The test cannot cover every context on the page; separate tests are needed for attributes, URLs, JSON, client-side code, and related error templates.

### Checking Attributes with a Non-Executing Marker

If the page has a search input `<input data-testid="search-input" ...>`, you can pass a harmless input containing quotes. The expectation is that **the entire string stays inside `value`**, without creating an extra attribute:

```typescript
const probe = '" data-xss-probe="marker-attr-001';
const url = new URL('/search', process.env.DAST_STAGING_BASE_URL!);
url.searchParams.set('q', probe);

await page.goto(url.toString());
const input = page.locator('[data-testid="search-input"]');
await expect(input).toHaveValue(probe);
await expect(input).not.toHaveAttribute('data-xss-probe', 'marker-attr-001');
```

This is an **additional test snippet**, assuming `page` is provided in a Playwright test and the staging host was validated beforehand. It only verifies one harmless attribute and does not prove safety for URL/event attributes across all render points.

## 13. Using ZAP to Discover and Compare Response Contexts

**OWASP ZAP** helps discover endpoints, record HTTP history, analyze responses, and inspect input reflection paths. Depending on version/add-ons and policy, ZAP offers passive scanning, active scanning, and browser-based exploration. Distinguish these functions clearly:

- **Spider/browser discovery:** finds URLs, forms, parameters, dynamic routes, and APIs reachable by real users.
- **Passive scan:** analyzes observed traffic without actively generating numerous test requests by default.
- **Active scan:** sends requests with mutated inputs to locate vulnerabilities; can cause side effects or load, and must only run in authorized environments under explicit limits.
- **Manual verification:** uses harmless markers to compare raw responses, DOM, and render locations, reducing confusion between reflection and exploitability.

### ZAP Workflow on Staging

1. **Create context and scope:** include only authorized host/API origins; exclude write/delete endpoints or out-of-scope third parties.
2. **Prepare sessions:** if login is required, create a low-privilege staging account; confirm the scanner actually reaches target pages rather than receiving only the login page.
3. **Capture normal traffic:** request `/search?q=Quarterly` through the browser/ZAP proxy; inspect method, parameter, status, and content type in History.
4. **Run a neutral marker:** replace `q` with `MARKER_REFLECT_001`, locating reflection points in the response and post-render DOM.
5. **Use harmless context-specific markers:** HTML-text marker `<em>...` for text fields; quote-containing attribute marker for input values; no script-executing payloads needed.
6. **Record every reflection point:** heading, input, title, link, script, JSON, and client-rendered DOM; one input can appear in multiple places.
7. **Cross-check against source code:** inspect template escaping, helpers, DOM sinks, or serializers. If code is outside SAST scope, record a gap instead of assuming safety.
8. **Active scan only as authorized:** set request budgets/rate limits, verify inputs cause no side effects; pick appropriate plugins/policies and monitor the environment.
9. **Reproduce and triage:** document context, marker, raw response representation, DOM result, CSP, and conclusion limits.
10. **Sanitize reports:** ZAP history/HARs may contain `Cookie`, `Authorization`, sessions, and PII; do not attach unredacted raw requests/responses.

### How to Read a “Reflected XSS” Alert

A scanner may flag suspicious string reflection. Do not immediately accept or dismiss it:

- Is the **input source** client-controlled and did it reach the target endpoint?
- Is the **response** actually rendered by a browser as HTML/JS, or is it JSON/text/a download?
- Is the **context** a text node, attribute, event handler, script, or URL?
- Is **encoding** correct at the sink or only applied in one branch?
- Is **CSP** blocking a specific probe while the code still fails to encode properly?
- Does the **runtime DOM** receive the value and insert it into a sink?
- Did the **scanner** exceed scope, lack auth, or test an outdated version?

Separate **observed evidence** from **unverified assumptions**. For example, a response containing `&lt;em&gt;` does not confirm XSS; conversely, the absence of a ZAP alert is insufficient to prove the app is free of DOM XSS.

## 14. Semgrep: Finding Paths from Request to Output Sink

SAST can inspect Java/Spring code that takes request data and writes it to a response. Example Semgrep taint rule **for review**, not a detector for every context:

```yaml
rules:
  - id: java-request-to-raw-response-writer-review
    languages: [java]
    mode: taint
    severity: WARNING
    message: HTTP input reaches response writer; verify context and output encoding.
    metadata:
      category: security
      cwe: "CWE-79"
    pattern-sources:
      - pattern: $REQ.getParameter(...)
    pattern-sinks:
      - pattern: $RESP.getWriter().write($DATA)
      - pattern: $RESP.getWriter().print($DATA)

  - id: thymeleaf-unescaped-output-review
    languages: [generic]
    severity: WARNING
    message: Thymeleaf th:utext may output raw markup; verify data source.
    pattern-regex: 'th:utext\s*='
```

If saved at `rules/xss-response-context.yml`, illustrative scan command:

```bash
semgrep scan --config rules/xss-response-context.yml .
```

**Intentional limitations:**

- The Java rule looks at certain `getParameter` → `getWriter().write/print` calls; it does not cover `@RequestParam`, `Model`/Thymeleaf, JSON serialization, JSP, custom templates, async renderers, or client-side DOM JavaScript.
- The presence of an output writer **does not prove XSS**; the response may be `text/plain`, JSON, or properly encoded values.
- The generic rule matches every `th:utext`, including trusted static markup; hence it is an **inventory/review** rule, not a confirmed vulnerability.
- Do not designate an `htmlEscape` function as a global sanitizer for JavaScript, CSS, or URLs; sanitizers must be evaluated against the exact **output context**.
- Semgrep engine/version may differ in taint propagation and pattern matching; run fixtures against the exact CI version, and do not claim sample rules cover all inter-file paths.

### Fixture for Testing the Java Rule

```java
class SearchServletExample {
    void unsafe(
        jakarta.servlet.http.HttpServletRequest request,
        jakarta.servlet.http.HttpServletResponse response
    ) throws java.io.IOException {
        String q = request.getParameter("q");
        response.setContentType("text/html; charset=UTF-8");
        // ruleid: java-request-to-raw-response-writer-review
        response.getWriter().write("<p>" + q + "</p>");
    }

    void noReflection(
        jakarta.servlet.http.HttpServletRequest request,
        jakarta.servlet.http.HttpServletResponse response
    ) throws java.io.IOException {
        String q = request.getParameter("q");
        if (q.isBlank()) {
            // ok: java-request-to-raw-response-writer-review
            response.getWriter().write("<p>Empty query</p>");
        }
    }
}
```

This test only verifies the patterns written in the fixture; proving a rule detects bugs in **template views** or **client JS** requires different sources/sinks and fixtures.

## 15. CodeQL: Tracing Sources, Flows, and Distinguishing Sinks

**CodeQL** supports dataflow analysis in Java/Kotlin and JavaScript/TypeScript, depending on query suite, language version, extraction, and library models. When reading an XSS finding:

1. Identify the source: `HttpServletRequest.getParameter`, `@RequestParam`, query/header, or JS `location.search`?
2. Identify transformation steps: decode, normalize, sanitize, mapping to model, serialization?
3. Identify the real sink: `response.getWriter`, template raw output, `innerHTML`, event handler, URL navigation, or JavaScript code generation?
4. Check the **context** of the sink: HTML-text differs from attribute, script, and JSON; does the sanitizer match?
5. Determine runtime reachability: is the endpoint/feature flag enabled, which role can call it, and what is the response content type?
6. For JS, confirm which wrappers/frameworks input passes through and whether the DOM sink is properly modeled.
7. For Java, ensure the database/query covers controllers, services, template rendering helpers, and custom views in the module.
8. Record the code flow, rule ID, and limitations; avoid concluding from function names like `render` or `sanitize` without reading the implementation.

### Context-Aware Dataflow Model (Conceptual)

```text
SOURCE:
  request.getParameter("q")
  @RequestParam String q
  location.search / location.hash
  JSON response field from API if user-controlled

PROPAGATION:
  controller -> view model -> template
  API result -> state store -> DOM render

SINK:
  raw HTML response writer
  Thymeleaf unescaped template output
  element.innerHTML / insertAdjacentHTML
  inline JavaScript code/string interpolation
  URL/event-handler output by context

VALIDATION:
  data source and how browser parses output
  context-appropriate auto-escape/encoding or safe DOM API
```

This is a **conceptual specification**, not runnable QL code. Many frameworks perform engine-level escaping, so a query flagging raw dataflow without understanding the template engine can report **false positives**. Conversely, a model set unfamiliar with custom DOM wrappers can miss sinks and produce **false negatives**.

### Combining Results Across Multiple Tools

| Observation | Interpretation and Action |
|---|---|
| Semgrep flags raw write, CodeQL is silent | Possible missing model, different rule scope, or unrealizable dataflow; read code and test |
| CodeQL flags JS `innerHTML`, ZAP reports nothing | Add a browser journey reaching the sink state; verify runtime DOM |
| ZAP observes element created from marker, SAST is silent | Check templates/generated JS, rendering libraries, scan scope, and code path |
| SAST flags `th:utext`, marker preserved by sanitizer within rich-text allowlist | Review rich-HTML contract and sanitizer; may be a review alert rather than XSS |
| Marker appears encoded in response and DOM shows only text | No evidence of XSS at that sink; record verification scope |
| Neither SAST nor DAST reports anything | Only indicates nothing detected within scanned scope; does not certify the app is secure |

## 16. Cases Where Scanners Misinterpret Context

### 16.1. Double Encoding and Display Bugs

If the controller converts `<` to `&lt;` and the template escapes `&` to `&amp;`, users may see garbled text. This is typically a **display bug**, not automatically XSS. However, another template branch might switch to raw output to “fix” the display bug and inadvertently introduce XSS. Fix the output-encoding design rather than alternating escape/unescape without understanding the sink.

### 16.2. Sanitizer Libraries Allowing Rich HTML

A content editor may permit `<b>`, `<em>`, or HTTP(S) links. An `<em>` tag appearing in the DOM may not violate policy; verify whether the sanitizer blocks **active elements/attributes/schemes** outside the allowlist. Tests need a clear policy and fixtures for both permitted and disallowed markup.

### 16.3. Content Type and Content Sniffing

An API may return JSON with the exact content type and `X-Content-Type-Options: nosniff`. This helps the browser interpret content as expected, but **does not replace** avoiding `innerHTML` on the client or preventing serializers from improperly embedding data in inline scripts. Inspect content negotiation, error-handler responses, and proxy/CDN paths.

### 16.4. CSP Can Mask Symptoms

CSP restricts script sources and can disallow inline scripts. A test observing “no JavaScript executed” under CSP does not prove output code is safe. If CSP is relaxed in another environment or an alternate path exists, the risk persists. Record both the CSP policy and whether output is properly encoded/sanitized.

### 16.5. HTML Parser Fixes Up the DOM

Browsers can auto-correct malformed markup, normalize attributes, entities, and nested tags. Therefore, evaluating solely via `response.includes(input)` or HTML regexes is error-prone. Use a DOM parser/browser assertion for the final result; keep the raw response to understand transformation points.

### 16.6. Authentication, Cache, and Redirects

A page may return login HTML when unauthenticated; the scanner sees the marker in an error message rather than the target page. Caches/CDNs can serve stale responses, or a redirect can carry a marker to an error page. Accurately identify the **request, response chain, role, cache state, `Content-Type`, and target DOM**.

### 16.7. Locales, Template Variants, and Frontend Routing

An app may have different templates for `vi` and `en`, validation errors rendered in modals, an A/B flag, or corresponding SSR and SPA pages. A safe sink on `/vi/search` does not guarantee `/en/search` or a client-side error banner uses the same API. Inventory **reflection locations** by route and context rather than by URL alone.

## 17. Fixing Root Causes and Defense in Depth

### Risk-Reduction Priority Order

1. **Avoid creating dangerous contexts unnecessarily:** avoid constructing HTML/JS from input; use text nodes and view models.
2. **Context-specific output encoding:** HTML text, attributes, JavaScript, URL/CSS must each use appropriate APIs/encoders.
3. **Allowlist URLs and identifiers:** validate scheme/origin before placing into link attributes or navigation actions.
4. **Sanitize rich HTML with explicit intent:** only when business needs require user-supplied HTML, use an updated trusted sanitizer with a specific policy.
5. **Client-side safe DOM APIs:** `textContent`, `createTextNode`, DOM component APIs; avoid raw HTML and string-to-code sinks.
6. **CSP and Trusted Types:** add defense-in-depth and monitoring; do not use them to replace output encoding.
7. **Input bounds and observability:** validate length/types, keep credentials out of logs, monitor errors and test coverage.
8. **Test all output branches:** happy path, validation error, 404, locales, feature flags, mobile/SSR/SPA, and API consumers.

### Header/Browser Controls

| Measure | Benefit | What It Is Not |
|---|---|---|
| `Content-Security-Policy` | Reduces certain script-execution paths, restricts resource origins | A sanitizer or replacement for escaping |
| `require-trusted-types-for 'script'` where supported | Helps restrict passing arbitrary strings to certain DOM sinks | Coverage across all browsers/APIs |
| `X-Content-Type-Options: nosniff` | Mitigates MIME sniffing in applicable contexts | Protection when assigning data into `innerHTML` |
| `HttpOnly` on session cookies | Restricts JS from reading cookies | Prevention against all XSS impacts; scripts can still act within the session |
| `SameSite`/CSRF controls | Reduces certain forged-request risks | An XSS prevention mechanism |
| HTTPS | Protects data in transit between properly connected endpoints | Protection against input being rendered as code |

Do not recommend `X-XSS-Protection` as a primary mitigation: legacy browser XSS filters are not a reliable modern strategy. Use output encoding, safe DOM APIs, and well-designed CSP.

## 18. Finding Triage and Evidence Collection

A finding record should capture complete details:

| Field | Example |
|---|---|
| Finding ID | `XSS-REFLECT-01`, CWE-79 |
| Artifact | Commit SHA, image digest, and staging environment |
| Route + method | `GET /search` |
| Input | Client-controlled query `q` |
| Source → sink | `@RequestParam q` → `Model.query` → template `th:utext` |
| Response context | HTML text in `#search-query` |
| Marker | `<em data-xss-probe="1">MARKER_REFLECT_001</em>` |
| Response evidence | `Content-Type`, output position, response encoding |
| Browser evidence | Text node or actual DOM element created |
| CSP/environment | Policy, role/session, locale, feature flags |
| Expected | Text field must render literally without parsing HTML |
| Actual | What the test observed and whether evidence is sufficient |
| Status | Confirmed / Needs verification / False positive / Fixed |
| Action | Fix template/DOM sink, add regression tests |

### Triage Statuses

**Confirmed security defect:** Caller input enters a context where it can become disallowed markup/code, with evidence and policy-relevant impact. If only an `em` element creation is observed, record accurately as **HTML injection confirmed**; calling it XSS requires verifying reachability to active behavior or other suitable evidence.

**Needs verification:** SAST/DAST alert or reflection exists, but details on context, sanitization policy, DOM behavior, route accessibility, or CSP are missing. Do not close as false positive just to turn the pipeline green.

**False positive:** The rule misidentified source/sink or missed framework context-aware escaping, backed by code and test evidence for that specific path. A `th:utext` printing constant trusted HTML is a candidate that may not be XSS.

**Conditionally unreachable / mitigated:** The endpoint is currently disabled or CSP blocks a behavior that reduces exposure, while raw output code remains. Document the environment/artifact/conditions and do not equate this with “root-cause fixed”.

**Fixed:** Raw output replaced with proper output encoding/DOM API, regression tests pass, and the fix is present in the deployed artifact. Fixing one reflection point while another sink remains on the same page should not close the entire finding.

**Accepted risk:** If accepted under organizational policy, require owner, scope, rationale, compensating controls, and expiration date; do not relabel as false positive.

## 19. Integrating Reflected XSS Checks into CI/CD

Checks should run across multiple layers, from code to a real browser:

```mermaid
flowchart LR
    A["PR modifying controller/view/JS"] --> B["Semgrep + CodeQL SAST"]
    B --> C["Rule fixtures + unit/template tests"]
    C --> D["Build + integration tests"]
    D --> E["Deploy staging with synthetic data"]
    E --> F["Playwright response/DOM probes"]
    F --> G["Scoped ZAP discovery / DAST"]
    G --> H{"Coverage & security gate met?"}
    H -->|No| I["Fix encoding, sink, or tests"]
    I --> B
    H -->|Yes| J["Review/promote release"]
```

### PR Stage: Early Code Checks

- SAST scans for raw output and DOM sinks, unescaped template output, URL/JS context injection, and custom wrappers.
- Unit tests for view models, template escaping, JSON serialization, and HTML sanitizers if used.
- Fixtures for custom Semgrep/CodeQL rules: include positive/negative cases to prevent overly broad suppressions.
- Review new code passing input to `innerHTML`, `th:utext`, `document.write`, or dynamic link schemes.

### Integration Stage: Semantic Checks

- Use the real renderer/template engine to verify text is encoded properly.
- For JSON APIs, verify content type and serializer; test that the client does not feed data into raw HTML sinks.
- Check quoted attributes, URL allowlists, and behavior when input contains quotes, Unicode, or harmless markup.
- Use synthetic data and test accounts; do not print raw cookies/tokens in reports.

### Staging/DAST Stage: Browser Checks

- Deploy the exact artifact/commit with target routes and locales enabled.
- Run Playwright with harmless markers, asserting **response context + DOM behavior**.
- Use ZAP as a proxy to observe requests/responses and supplement discovery for reflection points missing from scripted journeys.
- Run active scans only when authorized, within defined scope and budget; do not arbitrarily crank up intensity just to “find something”.
- Reproduce findings with repeatable tests; prioritize fixing at the sink and verifying alternate output paths.

### Suggested Quality Gate

| Outcome | Action |
|---|---|
| HTML text-only field creates a new element from marker | Fail that contract test; triage and fix escaping |
| Input creates unexpected attribute in HTML output | Fail attribute-context test; fix template/encoding |
| User-controlled URL accepts disallowed scheme | Fail URL policy test |
| SAST flags `innerHTML` with static constant data | Review and document evidence; likely false positive |
| ZAP sees only login page due to session failure | `SCAN_INCOMPLETE`; do not treat as 0 findings |
| Browser test skipped due to missing fixture/route | `TEST_INVALID` or `BLOCKED`; do not report pass |
| SAST/DAST job errors or lacks coverage | `SCAN_FAILED`; do not declare clean |
| Sink fixed, regression tests pass on deployed build | Mark `FIXED` after verifying against artifact |
| Controlled exception | Owner, scope, rationale, expiry, and review process |

**Metrics to track:** number of critical reflection contexts tested, ratio of routes/templates covered, tests catching raw DOM creation, verified findings, tuned false positives, scan health, and untraceable sinks.

Do not use “number of crawled URLs” as a substitute for verifying **each reflection location and context**. A single page URL can contain multiple distinct output points.

## 20. Hands-On Exercise: Verifying a Search Page with Multiple Reflection Points

**Scenario:** A staging application has a controller `GET /search?q=...` and an SPA displaying results. Query `q` can appear in the heading, input value, filter link, and an error toast after an API failure. Two locales `vi` and `en` exist, potentially with different templates. Use only harmless markers and test accounts.

### Task 1 — Build a Context Inventory

Create an output-point table:

| ID | Location | Context | Expected |
|---|---|---|---|
| H1 | Heading `#search-query` | HTML text | Displays literally, creates no markup |
| A1 | `input[value]` | Quoted HTML attribute | Exact string in `value`, no new attributes |
| U1 | Filter `a[href]` | URL + HTML attribute | Scheme/host/route allowlisted, destination unchanged |
| J1 | API `/api/search-summary` | JSON | Valid JSON, client renders as text |
| D1 | SPA error toast | DOM output | No raw HTML sink for API errors |
| E1 | Validation error template | HTML text/attribute | Escaping consistent with happy path |
| L1 | Locale `/en/search` | Potentially distinct template | Do not miss output sinks for this locale |

### Task 2 — Identify Sources and Sinks

Inspect controllers, templates, and JS: where does `q` enter the model/response? Does it use `th:text` or `th:utext`, `innerHTML`, `textContent`, a URL builder, or a JSON serializer? Record the output context for each sink.

### Task 3 — Create Non-Executing Probes

Use `MARKER_REFLECT_001` as baseline, then `<em data-xss-probe="1">MARKER_REFLECT_001</em>` for HTML text. For input value, use the quote/attribute marker from Section 6. Do not use script payloads or URLs reaching external systems.

### Task 4 — Compare Raw Response and DOM

Record response headers and HTML entity representation; check DOM `textContent` and presence/absence of marker-created elements/attributes. For JSON, verify the client attaches data to a text node. If the marker is absent, check routing, auth, lazy loading, or feature flags before concluding.

### Task 5 — Run SAST/DAST and Classify

Use Semgrep review rules and CodeQL if matching queries exist, cross-referencing ZAP history and Playwright. Classify each point as **context-safe reflection**, **HTML injection**, **confirmed XSS**, **needs verification**, or **scan incomplete** based on evidence; do not merge output points into a single verdict.

### Task 6 — Fix and Add to Pipeline

For HTML text, use `th:text` or text DOM APIs. For attributes, quote/encode properly; for URLs, validate scheme/origin. For JSON APIs, use a standard serializer and never pass data to `innerHTML`. Write regression tests for both `vi`/`en` and error paths; add them to CI prior to promotion.

### Sample Result Record

```yaml
finding_id: XSS-REFLECT-SEARCH-01
artifact: "commit/image digest populated at runtime"
route: GET /search
input: q
source: HTTP query parameter
sink: Thymeleaf search heading
context: HTML text
expected: "User input appears as text only"
test_marker: "MARKER_REFLECT_001"
response_observation: "NEEDS_VERIFICATION"
dom_observation: "NEEDS_VERIFICATION"
classification: NEEDS_VERIFICATION
owner: web-platform-team
next_action: "Run controlled DOM test on staging"
```

### Self-Check Questions

1. **Does an input appearing in an HTTP response automatically mean XSS?** No. You must examine context, encoding, and browser interpretation.
2. **Does an `<em>` string creating an element in the DOM prove JavaScript execution?** Not yet. It proves HTML injection in a text-only field; reachability to active behavior must be evaluated before concluding XSS.
3. **How do Thymeleaf `th:text` and `th:utext` differ?** `th:text` escapes content as HTML text, whereas `th:utext` outputs unescaped text requiring source control/sanitization.
4. **Does HTML escaping fully protect a URL attribute?** No. You must validate scheme/destination and encode the attribute.
5. **Is JSON containing `<` an XSS bug?** Not by default. Inspect `Content-Type`, serializer, and client-side sink.
6. **Why might a raw response lack a marker while the DOM contains it?** An SPA may read `location.search` or an API response and insert it into the DOM client-side.
7. **Can output encoding be skipped if CSP is enabled?** No. CSP is only a mitigation layer and has browser limits/differences.
8. **Is Semgrep finding `th:utext` a confirmed finding?** No. You must trace the source and verify sanitizer/contract.
9. **If ZAP reports no issues, can a CodeQL finding be closed?** No, if coverage is lacking or the browser journey never reached the sink.
10. **If one route has four reflection points, is fixing the heading enough?** No. Every sink/context must be verified.
11. **How should a Playwright test creating an unintended harmless tag in a text-only field be evaluated?** Failure of the escaping contract; triage to assess and fix HTML injection/XSS risk.
12. **Why test error pages and alternate locales?** They may use different templates/components or encoding than the happy path.

## 21. Checklist Before Finalizing Reflected XSS Verification

- [ ] Identified controllable input sources: query, path, body, header, or client-side location.
- [ ] Recorded route, method, auth, artifact, locale, feature flag, and response content type.
- [ ] Checked **every reflection location** on the page, not only the first one flagged by a scanner.
- [ ] Each sink has an explicit context: HTML text, attribute, JavaScript, JSON, URL, CSS, or DOM.
- [ ] Used harmless markers to compare **raw response** and **post-render DOM**.
- [ ] Avoided concluding XSS solely because a string appears in the response; avoided concluding safety solely due to no alerts.
- [ ] HTML-text fields use auto-escaping or text APIs, not raw HTML interpolation.
- [ ] HTML attributes are properly quoted/encoded; event handlers do not accept untrusted input.
- [ ] URL attributes validate scheme/origin before encoding; HTML escaping is not used as URL policy.
- [ ] JSON data is properly serialized and inserted into the DOM via non-HTML-parsing APIs.
- [ ] If rich HTML is required, a trusted sanitizer with an explicit allowlist and forbidden-markup tests is in place.
- [ ] CSP, Trusted Types, and browser controls are treated as defense-in-depth, not replacements for fixing sinks.
- [ ] Semgrep/CodeQL rules have TP/TN fixtures and are triaged according to model/engine coverage.
- [ ] ZAP/Playwright run strictly within authorized scope using synthetic accounts/data, without storing tokens in reports.
- [ ] Tests cover happy path, validation errors, 404s, locales, and client-side DOM sinks where applicable.
- [ ] Reports distinguish Confirmed, Needs verification, HTML injection, False positive, Fixed, and Scan incomplete.
- [ ] CI/CD enforces quality gates for scanner health, critical sinks, regression tests, and time-bound exceptions.

**Conclusion:** Reflected XSS is not evaluated by simply asking “does input appear in the response?”, but by examining **the response context and how the browser parses data at the sink**. HTML text, attributes, JavaScript, JSON, URLs, and the DOM each follow distinct rules; therefore, compare harmless markers across raw responses and the DOM, trace dataflow, and remediate with **context-appropriate output encoding or safe DOM APIs**. Semgrep/CodeQL provide a source-to-sink view, ZAP/Playwright verify runtime application behavior, and CI/CD with regression tests keeps these boundaries intact as UIs and templates evolve.
