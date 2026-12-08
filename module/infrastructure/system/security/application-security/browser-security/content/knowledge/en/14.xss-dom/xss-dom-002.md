# Reflected XSS: request data executed in the response page

## 1. What is Reflected XSS?

**Reflected Cross-Site Scripting (Reflected XSS)** is a vulnerability that occurs when an application takes untrusted data from a request and places it into the response in a way that causes the browser to interpret it as executable HTML, attributes, or JavaScript. The data is typically reflected immediately in the response to the current request, rather than stored persistently on the server.

For example, a search page accepts a `q` parameter and displays:

```text
GET /search?q=browser HTTP/1.1

Response:
<h1>Search results for: browser</h1>
```

If the application inserts the raw value of `q` into HTML, an attacker can craft a URL containing markup/script and lure a victim into opening it. When the server reflects the data unsafely, the browser parses the response as a document belonging to the application's origin. Malicious code can run with the privileges of that origin.

Reflected XSS is a flaw of **placing untrusted data into the wrong output context**. Simply URL-encoding input or blocking a few suspicious strings does not solve the root cause. The application must identify the context where the data is used and apply appropriate output encoding or sanitization.

This article belongs to the **XSS and DOM** chapter of module **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY**. The content connects Reflected XSS to origin boundaries, cookies, SOP, CORS, CSP, Trusted Types, and web application defense mechanisms.

After this lesson, you can:

- Describe the sequence request → reflection → HTML parsing → script execution.
- Distinguish Reflected XSS from Stored XSS and DOM-based XSS.
- Identify the source, data flow, and vulnerable sink.
- Choose the correct output encoding for HTML text, attribute, URL, JavaScript, and CSS contexts.
- Use safe DOM APIs, template auto-escaping, and sanitizers when HTML is truly needed.
- Understand CSP and Trusted Types as supplemental defense layers.
- Evaluate the impact of XSS on cookies, sessions, data, and user actions.
- Verify the vulnerability in a controlled local environment.

## 2. Mechanism of Reflected XSS

### 2.1. Sequence of events

A typical scenario:

1. The application receives data from a URL, query parameter, path, form field, or header.
2. The server uses that data to construct an HTML response.
3. The data is inserted into the response without context-appropriate encoding/sanitization.
4. The browser parses the response and recognizes part of the data as markup or executable code.
5. The code runs in the origin of the vulnerable page, with the privileges granted to scripts of that origin.

```mermaid
sequenceDiagram
    participant A as Attacker
    participant V as Victim Browser
    participant S as Vulnerable Website

    A->>V: Send link with malicious parameter
    V->>S: GET /search?q=payload
    S->>S: Concatenate q into HTML without encoding
    S-->>V: HTML response containing payload
    V->>V: Parse HTML and execute dangerous content
    Note over V: Script runs in the website's origin
    V->>S: Request under the user's session
```

The key point: the browser does not know the script snippet came from the query string. When the server returns it inside the HTML response, the browser processes it within the document context of the website. Therefore, the Same-Origin Policy does not block this script: the code is already running under the exploited origin itself.

### 2.2. Vulnerable search page example

Suppose the server constructs HTML like this:

```js
const query = requestUrl.searchParams.get("q") ?? "";

const html =
  "<h1>Results for: " + query + "</h1>";
```

If a user enters a normal string like `browser security`, the page displays normally. However, if the query contains HTML, the browser can parse that markup. If the markup contains an event attribute or executable content, the response can produce XSS.

In the hands-on section, we use a harmless payload that only shows an alert dialog on a local server to observe the behavior. Do not test on third-party websites or URLs you are not authorized to test.

### 2.3. Why is it called "reflected"?

The data is reflected in the response of the current request:

```text
Request parameter q
       |
       v
Server reads q
       |
       v
Server inserts q into response HTML
       |
       v
Browser parses response
```

The payload usually does not need to be saved in a database. The victim opens a URL or submits a form containing that data, and the response to that exact request reflects the data. However, some applications may log or save search history; that does not change the basic classification of the vulnerability.

## 3. Distinguishing Reflected, Stored, and DOM-based XSS

The three terms describe how malicious data enters and is processed; they can overlap in complex applications.

| XSS type | Where data comes from | When payload reaches the victim | Example |
|---|---|---|---|
| **Reflected XSS** | Current request such as query, path, form, or header | When the victim sends a request/opens a URL and the server reflects the data in the response | Search page inserts query into HTML |
| **Stored XSS** | Data stored in database, comment, profile, ticket, or post | When users open a page displaying the stored data | Malicious comment rendered for many users |
| **DOM-based XSS** | Data read by client-side JavaScript from URL, fragment, storage, or message | When client-side script puts data into a dangerous DOM sink | Script reads location.hash and assigns it to innerHTML |

A single page can suffer from multiple forms at once. For instance, the server reflects a query into HTML, and then a script on the page reads the value and assigns it to `innerHTML`; each data flow must be traced to identify everything completely.

### 3.1. Reflected XSS is not synonymous with DOM-based XSS

If the server returns an HTML response already containing the dangerous payload, that is a server-side reflected path. If the initial response is safe, but JavaScript on the page reads data from `location.hash` and passes it into a dangerous sink, that is a DOM-based path.

The fragment after `#` is not sent in normal HTTP requests. Thus, a payload residing only in the fragment usually cannot be reflected by the server via query parameters; yet client-side JavaScript can still read the fragment and cause DOM XSS.

## 4. Source, data flow, and sink

To find Reflected XSS, identify three points:

- **Source:** where untrusted data enters the application.
- **Data flow:** the steps of transformation, temporary storage, string concatenation, and data passing.
- **Sink:** where data is interpreted as HTML, JavaScript, a URL, or an executable context.

### 4.1. Common sources

| Source | Examples |
|---|---|
| Query parameter | `?q=hello`, `?returnTo=...` |
| Path segment | `/search/keyword` |
| Form body | Search field or display name |
| HTTP header | User-Agent, Referer, or custom application header |
| Cookie | Cookie value reflected onto the page |
| Upstream data | External API or service data placed into the response |

Not every source is attacker-controlled in every application. You need to verify who can set the value, which request methods are used, and whether the data is constrained at another layer.

### 4.2. Dangerous sinks

| Sink / context | Examples | Risk |
|---|---|---|
| HTML parser | `innerHTML`, `outerHTML`, `document.write` | Strings are parsed into markup |
| Event handler attribute | `onclick`, `onerror` | Can execute JavaScript |
| JavaScript source | Strings concatenated into inline scripts | Can break out of string/context |
| URL attribute | `href`, `src`, `action` | Can use disallowed schemes/destinations |
| CSS context | Style attribute or string-concatenated stylesheet | Can alter UI or trigger unintended behavior |
| Template raw HTML | Helpers that bypass auto-escaping | Data is inserted into raw markup |

Different sinks do not share the same encoding rules. Escaping HTML text is insufficient to protect a JavaScript string, CSS, or URL. You must encode according to the exact final context.

## 5. Output context determines the defense

### 5.1. HTML text context

If data only needs to be displayed as text inside an HTML element, encode at minimum the structural characters:

| Character | HTML entity form |
|---|---|
| `&` | `&amp;` |
| `<` | `&lt;` |
| `>` | `&gt;` |
| `"` | `&quot;` |
| `'` | `&#39;` |

Illustrative escape function example:

```js
function escapeHtmlText(value) {
  const replacements = {
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  };

  return String(value).replace(/[&<>"']/g, (char) => replacements[char]);
}

const userInput = '<img src=x onerror=alert("xss")>';
const html = "<p>Result: " + escapeHtmlText(userInput) + "</p>";
```

After encoding, the string displays as text instead of being parsed into an `img` element. In real-world applications, prefer a template engine with properly configured auto-escaping; do not hand-roll an encoder when the framework already provides a standard solution.

### 5.2. HTML attribute context

If data is placed into an HTML attribute, the attribute must be **quoted** and encoded according to HTML attribute rules:

```html
<input value="ENCODED_DATA">
```

Do not place data into unquoted attributes or into event handlers. The following example is dangerous:

```js
const html = '<input value="' + userInput + '">';
```

Use template auto-escaping or DOM APIs:

```js
const input = document.createElement("input");
input.value = userInput;
container.append(input);
```

Using property APIs lets the browser assign the attribute value according to its data type rather than parsing a manually constructed HTML string.

### 5.3. URL attribute context

If a user supplies a URL to be placed into `href` or `src`, you must validate the scheme and destination first, and only then place the value into a quoted/encoded attribute.

Example accepting only HTTPS links:

```js
function parseSafeLink(value) {
  const url = new URL(value);

  if (url.protocol !== "https:") {
    throw new TypeError("Only HTTPS is allowed");
  }

  if (url.username || url.password) {
    throw new TypeError("Userinfo is not accepted");
  }

  return url;
}

const link = document.createElement("a");
link.href = parseSafeLink(userInput).href;
link.textContent = "Open link";
container.append(link);
```

If only specific websites are allowed, compare `url.origin` against an exact allowlist. Successful URL parsing does not mean the scheme or host is safe. URL encoding also does not replace scheme validation.

### 5.4. JavaScript context

Avoid inserting user data directly into JavaScript source:

```js
// Unsafe: data can break out of the string and script syntax.
const script = "<script>const name = '" + userInput + "';</script>";
```

Prefer passing data as safe JSON via a separate response or attaching it to the DOM using property/text APIs. If serializing data into HTML is unavoidable, use the framework's serialization mechanism designed for the HTML/script context; plain `JSON.stringify` does not automatically handle every hazard when embedding JSON inside an HTML script tag.

### 5.5. CSS context

Do not concatenate untrusted input into CSS, selectors, style strings, or URLs inside CSS. Instead, select from a fixed list of tokens:

```js
const allowedThemes = new Set(["light", "dark", "contrast"]);
const theme = allowedThemes.has(userChoice) ? userChoice : "light";

document.documentElement.dataset.theme = theme;
```

CSS escaping and HTML escaping follow different rules. When a value only needs to choose a color, size, or theme, an enum allowlist is generally safer and easier to control.

### 5.6. HTML rich text requires sanitization

If a product must allow users to enter formatted HTML content (such as an article editor), encoding everything destroys the formatting. In this case, a proven **HTML sanitizer** using an appropriate tag/attribute/protocol allowlist is required.

Sanitization must strip scripts, event handlers, dangerous URL schemes, and structures that can produce executable markup. Do not write a custom regex filter to sanitize HTML. Sanitizer configurations must stay aligned with the library and threat model; after sanitizing, the output must still go into the right sink.

## 6. Why does URL encoding not prevent Reflected XSS?

URL encoding and HTML output encoding solve two different problems:

- **URL/percent-encoding:** represents characters within a URL component, such as encoding a space as `%20`.
- **HTML output encoding:** prevents data characters from being interpreted as markup or HTML syntax.
- **JavaScript encoding/serialization:** handles data when placed in a JavaScript context.
- **URL validation:** determines whether the scheme, host, and destination are permitted by business rules.

For example, a query string can contain `%3Cscript%3E...`. When the server parses the query, the data is decoded into `<script>` characters. If the server inserts the decoded string into HTML without re-encoding for the HTML context, the payload can still execute.

**Rule:** parse requests properly, keep data as data, and encode at the point of output according to context. Do not treat percent-encoding as an XSS countermeasure.

## 7. Local Reflected XSS demo

The following experiment creates two local routes: `/vulnerable` reflects the query directly into HTML; `/safe` encodes the query before displaying it. The payload only runs on the local server you start yourself.

### 7.1. Create the demo server

Create a file named `reflected-xss-lab.mjs`:

```js
import http from "node:http";

function escapeHtml(value) {
  const map = {
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  };

  return String(value).replace(/[&<>"']/g, (char) => map[char]);
}

const server = http.createServer((req, res) => {
  const requestUrl = new URL(req.url, "http://127.0.0.1:8080");
  const query = requestUrl.searchParams.get("q") ?? "";
  const safeRoute = requestUrl.pathname === "/safe";
  const vulnerableRoute = requestUrl.pathname === "/vulnerable";

  if (!safeRoute && !vulnerableRoute) {
    res.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" });
    res.end("Try /vulnerable or /safe");
    return;
  }

  const displayedQuery = safeRoute ? escapeHtml(query) : query;
  const html =
    "<!doctype html><html lang='en'><meta charset='utf-8'>" +
    "<title>Reflected XSS lab</title><body>" +
    "<h1>Search results</h1><p>" + displayedQuery + "</p>" +
    "<p>Route: " + (safeRoute ? "safe" : "vulnerable") + "</p>" +
    "</body></html>";

  const headers = {
    "Content-Type": "text/html; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff",
  };

  if (safeRoute) {
    headers["Content-Security-Policy"] =
      "default-src 'none'; base-uri 'none'; object-src 'none'; " +
      "frame-ancestors 'none'; script-src 'none'";
  }

  res.writeHead(200, headers);
  res.end(html);
});

server.listen(8080, "127.0.0.1", () => {
  console.log("Open http://127.0.0.1:8080/vulnerable?q=hello");
});
```

Start it:

```bash
node reflected-xss-lab.mjs
```

Open `http://127.0.0.1:8080/vulnerable?q=hello` and `http://127.0.0.1:8080/safe?q=hello`. Both routes display identical results for normal input.

### 7.2. Craft a harmless payload to observe

In the DevTools Console of the local page, create a URL containing a payload that only shows an alert:

```js
const target = new URL("http://127.0.0.1:8080/vulnerable");
target.searchParams.set("q", '<img src=x onerror=alert("Reflected XSS demo")>');
console.log(target.href);
```

Open the printed URL. The browser receives a response containing an `img` with an event handler, and the dialog appears when loading the image fails. Try changing the pathname to `/safe` and reopening. The content will display as text without creating an `img` element that executes an event handler.

This payload is strictly for verification in a local environment. Do not send URLs containing test code to users or websites you do not have permission to test.

### 7.3. Observe Network and DOM

In DevTools:

1. Open the **Network** tab and select the `/vulnerable` request.
2. View **Query String Parameters** to see the `q` value sent by the browser.
3. View **Response** to see the data reflected into HTML.
4. Open the **Elements** tab to observe that the browser created an `img` element in the DOM.
5. Run `document.querySelector("img")` to confirm the element exists.
6. Open the `/safe` route and repeat; the data displays as text without creating an `img`.

Key takeaway: the payload does not need to be saved in a database. The server simply reflecting the request into the response inside an unsafe HTML context is enough.

## 8. How to fix Reflected XSS in an application

### 8.1. Encode at the output point

For example, with an auto-escaping template engine, pass data as a regular text variable:

```html
<h1>Results for: {{ query }}</h1>
```

Exact syntax depends on the template engine. Verify that the engine enables auto-escaping by default, do not use raw/unescaped helpers for untrusted data, and do not pass data through another rendering step that strips escaping.

Do not encode input once and store it permanently as safe HTML. Data may be used across multiple contexts; encoding too early or multiple times easily causes display bugs and can still be wrong for another context.

### 8.2. Use textContent instead of innerHTML

If JavaScript needs to update search results:

```js
const output = document.querySelector("#search-result");
const params = new URLSearchParams(location.search);
const query = params.get("q") ?? "";

output.textContent = query;
```

`textContent` creates text content. Conversely:

```js
output.innerHTML = query;
```

instructs the browser to parse the string as HTML. Use `innerHTML` only when markup is genuinely required and the content has been sanitized by a trusted library with an explicit allowlist.

### 8.3. Avoid unsafe DOM sinks

Sinks that require review include:

- `innerHTML`, `outerHTML`, `insertAdjacentHTML`.
- `document.write` and `document.writeln`.
- `eval`, `Function`, `setTimeout(string)`, and `setInterval(string)`.
- Event handler attributes like `onclick` or `onerror`.
- Template helpers or framework escape hatches such as raw HTML.

Not every use of these APIs creates XSS, but untrusted data flowing into them must be strictly scrutinized. Prefer APIs that create nodes, set text, and assign typed properties and attributes.

### 8.4. Input validation does not replace output encoding

Validation is useful for checking business rules: length, type, value sets, email format, or page numbers. However, validation does not replace output encoding. A business-valid string can still contain special characters when placed into HTML.

For example, a display name may contain quotes, less-than signs, or Unicode characters. If the product allows those characters, encode them properly for the context when rendering instead of banning them arbitrarily.

## 9. CSP: a supplemental defense layer

**Content Security Policy (CSP)** lets a website restrict sources of scripts, objects, frames, and certain resource types. CSP can reduce the exploitability of XSS when output encoding has gaps, but does not replace fixing the sink.

Example of a tight starting policy:

```http
Content-Security-Policy: default-src 'self'; script-src 'nonce-{RANDOM_NONCE}' 'strict-dynamic'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'
```

`{RANDOM_NONCE}` is a cryptographically random nonce, freshly generated for each response and attached to legitimate scripts. Do not use a fixed or predictable nonce. With an appropriate script architecture, hashes and `strict-dynamic` can be used; test compatibility before deploying.

### 9.1. What CSP helps with and what it does not

- Restricts inline scripts lacking a valid nonce/hash and scripts from sources outside the allowlist.
- Blocks legacy objects/plugins via `object-src 'none'`.
- `base-uri` restricts injected `base` tags from changing relative URL targets.
- `frame-ancestors` controls who may embed the page, helping defend against clickjacking.
- CSP does not turn unsafe HTML data into text.
- CSP can be configured too broadly—for example, allowing `'unsafe-inline'`—which significantly weakens XSS protection.
- CSP does not automatically prevent all forms of DOM injection or application logic abuse.

Deploy `Content-Security-Policy-Report-Only` first to observe violations, tune legitimate sources, and only then enforce the policy. Do not log real nonces or reuse them across responses.

## 10. Trusted Types and DOM XSS

**Trusted Types** is a browser mechanism (supported in Chromium-based browsers; check compatibility for target browsers) designed to force certain DOM injection sinks to accept trusted typed objects rather than arbitrary strings.

CSP can require Trusted Types for sinks:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html dompurify
```

Illustrative example when the application genuinely needs to render HTML rich text and integrates a trusted sanitizer such as DOMPurify:

```js
const htmlPolicy = trustedTypes.createPolicy("app-html", {
  createHTML(input) {
    return DOMPurify.sanitize(input, {
      USE_PROFILES: { html: true },
      RETURN_TRUSTED_TYPE: false,
    });
  },
});

container.innerHTML = htmlPolicy.createHTML(untrustedMarkup);
```

Trusted Types does not sanitize data on its own. The policy creating `TrustedHTML` must perform proper sanitization; if the policy simply returns the raw input unchanged, the protection is defeated. The example above permits the application policy `app-html` and the internal policy `dompurify`; the internal policy name should be verified against the DOMPurify version and configuration options in use. Prefer `textContent` when HTML is not needed.

## 11. Impact of Reflected XSS on cookies and sessions

If Reflected XSS runs in the application's origin, the script can operate within the privileges of that origin.

### 11.1. HttpOnly reduces cookie reading risk but does not stop all actions

Session cookies should carry appropriate attributes, for example:

```http
Set-Cookie: __Host-session=OPAQUE_ID; Path=/; Secure; HttpOnly; SameSite=Lax
```

`HttpOnly` prevents JavaScript from reading the cookie value via `document.cookie`. However, the browser can still automatically send the cookie in same-origin requests when other conditions match. An XSS script can call APIs under the victim's session and read responses that same-origin scripts are permitted to read.

Therefore:

- `HttpOnly` reduces the risk of direct session ID theft.
- `Secure` restricts sending cookies over insecure channels.
- `SameSite` reduces certain cookie-bearing requests from cross-site contexts.
- None of these attributes replace output encoding, CSP, Trusted Types, or server-side authorization checks.

### 11.2. SOP and CORS cannot save an origin suffering from XSS

SOP prevents scripts from other origins from reading the application's DOM/data. But in Reflected XSS, the script runs **directly inside the application's origin**, so it has the same privileges as a legitimate script on the page.

CORS is also not a defense against same-origin XSS. Same-origin requests do not require CORS permission for a script to read responses. If an endpoint has overly broad permissions or lacks business checks, XSS can invoke that endpoint under the current session.

### 11.3. Data can leak through URLs

If a payload resides in a query string, the URL may appear in browser history, server/proxy access logs, analytics, screenshots, or `Referer` headers depending on `Referrer-Policy` and navigation context. Avoid putting tokens, passwords, or personal data in URLs. For pages receiving sensitive data, consider `Referrer-Policy: no-referrer` or a less-disclosing policy suited to the product.

## 12. Detecting and testing Reflected XSS

### 12.1. Review workflow

1. Identify routes that receive data from requests.
2. Find parameters reflected into the response.
3. Determine the exact context: HTML text, attribute, URL, script, CSS, or DOM.
4. Check whether an encoder/sanitizer is applied in the correct context.
5. Inspect the raw response in Network and the DOM after browser parsing.
6. Check CSP and Trusted Types as supplemental defense layers.
7. Verify the fix with normal input, special characters, and test payloads in an authorized environment.

Do not search only for the keyword `<script>`. XSS payloads take many forms and target different sinks; reviewing data flow from source to sink is far more reliable.

### 12.2. Use a non-executing marker first

During initial reconnaissance, use a simple marker string such as:

```text
REFLECT_TEST_<tag>&"'
```

Observe whether the characters are returned as text or create markup/attributes. A marker identifies reflection points without executing code. If execution verification is needed, use only harmless payloads in a controlled test environment.

### 12.3. Check multiple contexts

A single parameter may be used in multiple places within the same response. Check:

- Inside HTML elements.
- Inside quoted attribute values.
- Inside `href`/`src` after URL validation.
- Inside inline scripts or embedded JSON.
- Inside CSS or `style` attributes.
- Inside client-side JavaScript reading queries/fragments and inserting into the DOM.

A fix in an HTML text template does not automatically protect other uses of the same data.

## 13. Common defense mistakes

| Wrong approach | Why it is insufficient | Right approach |
|---|---|---|
| Only blocking the string `<script>` | XSS does not rely only on script tags | Context-appropriate encoding and eliminating dangerous sinks |
| URL-encoding the query and calling it safe | The server may decode before rendering HTML | Output-encode at the sink |
| Only validating input | Valid data still contains special characters | Validation + output encoding |
| Using HTML escaping inside JavaScript/CSS | Each context has different rules | Avoid embedding; use context-appropriate serializers/APIs |
| Using `innerHTML` for text | Browser parses the string into markup | `textContent` |
| Filtering HTML with custom regex | HTML parsing is complex and has many variants | Dedicated allowlist-based sanitizer |
| Only enabling CSP and ignoring sinks | CSP can be misconfigured or fail to cover all cases | Fix data flows; CSP is defense in depth |
| Thinking HttpOnly prevents XSS completely | Scripts can still send requests using the session cookie | Prevent XSS; restrict permissions and confirm sensitive actions |
| Thinking SOP blocks XSS scripts in the origin | The script runs under the vulnerable page's origin | Fix server/client vulnerabilities and check authorization |
| Trusting any percent-encoded URL | Encoding does not verify scheme or host | Parse URL, validate destination, encode for output context |

## 14. Reflected XSS defense checklist

Before shipping a route that handles user data to production, check:

1. **Source:** Have reflected queries, paths, forms, headers, cookies, and upstream data been inventoried?
2. **Data flow:** Does data pass through multiple decode steps, string concatenation, or raw templates?
3. **Sink:** Have HTML, attribute, URL, JavaScript, CSS, and DOM sinks been accurately identified?
4. **Output encoding:** Is the appropriate encoder applied at the point of output?
5. **Template:** Is auto-escaping enabled and not bypassed with raw/unescaped helpers?
6. **DOM API:** Are `textContent`, `createElement`, and property APIs used when only text is needed?
7. **Rich HTML:** If HTML is needed, is there a dedicated sanitizer with an explicit allowlist?
8. **URL:** Are scheme/host validated before setting `href`/`src`/`action`?
9. **CSP:** Are there tight `script-src`, nonces/hashes, `object-src`, and `base-uri`?
10. **Trusted Types:** Can it be enforced on DOM sinks in target browsers?
11. **Session:** Do cookies have appropriate `Secure`, `HttpOnly`, and `SameSite`; does the server verify permissions on every request?
12. **Cache/Referer:** Could URLs with sensitive data leak via history, logs, or `Referer`?
13. **Testing:** Have raw responses, actual DOM, and various contexts been tested?
14. **Regression:** Are there automated tests for special characters and previously vulnerable data flows?

## 15. Review questions

1. How does Reflected XSS differ from Stored XSS in how data reaches the victim?
2. Why can a browser execute a payload inside a response from a trusted website?
3. Why does SOP not block a script reflected within the page's own origin?
4. Distinguish source and sink in a search page accepting a query parameter.
5. Why does URL percent-encoding not replace HTML output encoding?
6. When should `textContent` be used instead of `innerHTML`?
7. Why is HTML escaping insufficient when data is embedded inside a JavaScript string?
8. How can CSP reduce XSS risk, and why does it not replace output encoding?
9. What does Trusted Types do, and what must a policy guarantee?
10. Does `HttpOnly` stop an XSS script from calling APIs with the session cookie?
11. Why must the same input be encoded differently in HTML, URL, and CSS contexts?
12. How is using a non-executing marker helpful during initial testing?

**Guided answers:** (1) Reflected takes data from the current request and reflects it into the response; Stored reads saved data. (2) Because the browser parses the response as a document of the origin returning it. (3) The script runs under that origin, so SOP does not consider it cross-origin. (4) The source is the query; the sink is the HTML/DOM location where the data is interpreted. (5) The server may decode the query and insert characters into HTML; the two encodings serve different contexts. (6) When plain text needs to be displayed. (7) HTML and JavaScript rules differ; a string can break script syntax. (8) CSP limits which scripts are allowed to run, but a policy can be misconfigured or fail to cover every sink. (9) Trusted Types requires sinks to accept trusted types; the policy must sanitize/validate before creating `TrustedHTML`. (10) No; the browser still attaches cookies automatically. (11) Each parser has its own delimiters and syntax. (12) It identifies reflection locations without executing a payload.

## 16. References

- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): Output encoding, HTML sanitization, and XSS prevention.
- [OWASP — Reflected XSS](https://owasp.org/www-community/attacks/xss/): Overview of XSS types and how untrusted data executes.
- [MDN — Cross-site scripting (XSS)](https://developer.mozilla.org/en-US/docs/Web/Security/Attacks/XSS): XSS concepts, contexts, and defenses.
- [MDN — innerHTML](https://developer.mozilla.org/en-US/docs/Web/API/Element/innerHTML): Risks of parsing untrusted HTML strings.
- [MDN — textContent](https://developer.mozilla.org/en-US/docs/Web/API/Node/textContent): API for rendering data as text.
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP): CSP and script protection directives.
- [MDN — Trusted Types API](https://developer.mozilla.org/en-US/docs/Web/API/Trusted_Types_API): Mechanism for protecting DOM injection sinks.
- [OWASP — DOM based XSS Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/DOM_based_XSS_Prevention_Cheat_Sheet.html): Sources, sinks, and safe DOM APIs.
- [WHATWG HTML Standard — Cookies](https://html.spec.whatwg.org/multipage/dom.html#cookies): Cookies in the web platform.

**Connection to the web security model:** Reflected XSS turns request data into code running in the application's origin when the server reflects it into a response in the wrong context. `HttpOnly` cookies, SOP, and CORS cannot fix this flaw; they only restrict other capabilities. The core defense is controlling data flows, encoding at output by context, using safe DOM APIs, and sanitizing when HTML is required; CSP and Trusted Types add defense layers to reduce exploitability.
