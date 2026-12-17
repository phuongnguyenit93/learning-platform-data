# Reflected XSS from request directly into response

## Objectives

Reflected cross-site scripting (reflected XSS) occurs when an application receives untrusted data from a request and includes that data in the response within the same processing flow, causing the browser to interpret the content as HTML, JavaScript, or executable syntax. The data typically comes from a query string, path, form field, or header; a user can be lured to a crafted URL to trigger the flaw when opening the page.

After this lesson, you will be able to:

- Describe the data flow from request source to response sink in reflected XSS.
- Identify common reflection points in search pages, error messages, login pages, and confirmation pages.
- Choose output encoding or safe APIs appropriate for HTML, attribute, URL, JavaScript, and CSS contexts.
- Distinguish reflected XSS from stored XSS and DOM-based XSS.
- Test data paths and apply CSP along with defense-in-depth layers.

## 1. How does reflected XSS occur?

A request may contain data controlled by the caller. If the server inserts that data into the response without context-sensitive encoding, the browser may parse it as HTML elements or executable code rather than plain text.

Basic flow:

```text
Untrusted request
  query / path / form / header
          |
          v
Application reads and processes value
          |
          v
Value is reflected into response
          |
          v
Browser parses HTML / JavaScript
          |
          v
Unintended content executes in the application's origin
```

For example, a search page receives `q` from the query string and displays the search query back. If the template concatenates the value directly into HTML, a user can craft a URL containing markup or event handlers. When a victim opens the URL in a browser, the response from the trusted website may contain content that the browser interprets as code.

A key characteristic of reflected XSS is that the data generally does not need to be stored persistently in a database. The request carries the data, and the response reflects that data almost immediately. The flaw can still appear in search pages, error pages, login pages, confirmation pages, preview pages, or pages displaying redirect parameters.

## 2. Commonly reflected data sources

The query string is not the only untrusted source. Any request component that the caller can control or influence must be considered:

| Request source | Example usage in application | Risk when reflected |
| --- | --- | --- |
| Query parameter | Search keyword, filter, status message | Content is placed into an HTML heading or message |
| Path segment | Slug, resource name, route not found | Value appears in a breadcrumb or 404 page |
| Form field | Username, email, confirmation data | Invalid value is re-displayed in a form or validation error |
| HTTP header | `User-Agent`, `Referer`, `Host`, or custom header | Header is placed into a debug page, email, or error page |
| Cookie | Custom value or session data | Cookie is displayed in a response or admin page |
| Proxy-forwarded value | `X-Forwarded-*` headers if unfiltered by proxy | Untrusted host or scheme is used to construct links |

Do not assume headers are trusted data because they are sent by a browser. Clients can craft requests directly, and proxies and gateways can forward headers depending on configuration. For headers trusted only when arriving from a trusted proxy, configure an explicit proxy list and override rules.

## 3. Example flaw in a search page

Suppose an endpoint receives the query parameter `q` and displays search results:

```javascript
const query = request.query.q || "";
response.send("<h1>Results for: " + query + "</h1>");
```

This snippet concatenates request data directly into HTML. If `query` contains HTML syntax, the browser may create elements instead of rendering the string as text. When the URL is sent to a victim, the data is reflected in the response of the website itself.

A safer pattern is to use a template engine with auto-escaping:

```html
<h1>Results for: {{ query }}</h1>
```

The template must escape the variable for the HTML text context. Do not use `raw`, `safe`, `html` helpers, or mechanisms that disable auto-escaping for request values. If the framework does not auto-escape, use a reliable HTML text encoder at the exact output point.

Another option is to create a DOM node and assign text:

```javascript
const heading = document.createElement("h1");
heading.textContent = `Results for: ${query}`;
container.append(heading);
```

`textContent` instructs the browser to treat the content as text. Do not use `innerHTML` when only displaying text is needed.

## 4. The sink determines the protection

There is no single encoder that works for every location. Trace the data to its final sink and determine which context the parser will interpret it in.

| Location in response | Primary control | What to avoid |
| --- | --- | --- |
| HTML text node | Template auto-escaping or HTML text encoding | Direct concatenation into markup or using raw HTML |
| HTML attribute | Attribute encoding, quoted values, fixed attribute names | Placing data into event handlers or uncontrolled attributes |
| `href` / `src` | Parse URL, allowlist scheme/host per policy, then attribute-encode | Only HTML-escaping and accepting arbitrary URLs |
| JavaScript | Do not embed request data in code; pass via JSON/API | String concatenation into script, `eval`, or inline event handlers |
| CSS / `style` | Use fixed classes or type-checked values | Concatenating data into stylesheets, selectors, or arbitrary CSS values |
| JSON response | JSON serializer and `application/json` | Concatenating JSON strings or using an HTML encoder instead of a JSON serializer |

HTML encoding does not protect JavaScript. JSON serialization does not make inserting JSON into `innerHTML` safe. URL encoding does not validate the scheme. If a value passes through nested contexts, apply policies for each layer according to its structure—for example, validate the URL first and then attribute-encode when placing the URL into HTML.

## 5. Contexts that commonly cause reflected XSS

### 5.1. HTML text

This is the simplest case: data is placed between HTML tags. Use the template's default auto-escaping or an HTML text encoder. For the DOM, use `textContent` or `createTextNode`.

```html
<p>Value you entered: {{ submittedValue }}</p>
```

There is no need to strip all special characters from input data just to display text. Keep the data in its business form and encode on output.

### 5.2. HTML attribute

A page may reflect data into `value`, `title`, or `data-*`:

```html
<input name="email" value="{{ email }}">
```

Use attribute encoding and enclose the value in quotes. Attribute names should be fixed in the template. Do not place data into event attributes such as `onclick`, `onerror`, or `onload`, because these locations are interpreted as JavaScript.

If the value is inside `href` or `src`, parse and validate the URL separately. Attribute encoding only protects HTML syntax boundaries; it does not block `javascript:` or out-of-policy URLs.

### 5.3. JavaScript context

A common mistake is embedding request parameters directly into a script:

```html
<script>
  const searchTerm = "{{ query }}";
</script>
```

HTML auto-escaping is not necessarily safe for JavaScript strings or script positions. Quotes, backslashes, newlines, and sequences that can terminate the script element must be handled according to the rules of that context.

Prefer not embedding request data into JavaScript code. Load the data via a JSON API and process it as data:

```javascript
const response = await fetch("/api/search?q=" + encodeURIComponent(query));
const result = await response.json();
document.querySelector("#search-term").textContent = result.query;
```

If initial state needs to be passed into the page, use a framework mechanism designed for serializing data into HTML/JavaScript. Ordinary JSON serialization is not inherently safe when the result is inserted directly into `<script>`; follow the framework's escaping mechanism for the HTML script context.

### 5.4. URL context

If a request value is used to build a link, parse the URL with a standard library and allow only appropriate schemes, hosts, or origins. Then, when placing the URL into `href`, attribute encoding is still required.

Do not use request data to construct `href` or `src` via unvalidated string concatenation. Avoid executable schemes like `javascript:` and disallowed embedded content like `data:` at sinks that do not need them.

### 5.5. CSS context

Do not concatenate request data into `style`, `<style>`, or selectors. If the user selects a UI state, map it to a fixed class. If numbers or colors are needed, parse and validate them against a value domain and assign them through a specific DOM style property.

```javascript
const themes = new Map([
  ["light", "theme--light"],
  ["dark", "theme--dark"]
]);

const themeClass = themes.get(requestedTheme);
if (!themeClass) {
  throw new Error("Unsupported theme");
}
document.body.classList.add(themeClass);
```

## 6. Do not arbitrarily reflect requests into error pages

Error pages are an often overlooked source of reflected XSS. For example, a not-found route may display the requested path; an authentication page may display an incorrect username; a reverse proxy may include headers or URLs in a debug page.

Principles to apply:

- Use fixed error messages or error codes instead of inserting the raw request into HTML.
- If user-submitted values must be shown, use template auto-escaping in the appropriate context.
- Do not reflect `Host`, `Referer`, `User-Agent`, or `X-Forwarded-*` headers into HTML without verifying trusted sources and encoding.
- Disable debug pages, stack traces, and detailed exception pages in production environments.
- Do not include the full request or tokens in error messages or logs merely for debugging convenience.

A 404 page may display the path as escaped text. Do not attempt to reconstruct a link from that path without parsing and validating it against the URL policy.

## 7. Distinguishing reflected XSS, stored XSS, and DOM-based XSS

| Type | Data source | When reflected/placed into sink | Example |
| --- | --- | --- | --- |
| Reflected XSS | Data in the current request | Server places data into that request's response | Search query appears on the results page |
| Stored XSS | Data that has been persisted | A later request reads the data and renders it to others | Stored comment appears on an admin page |
| DOM-based XSS | Data readable by client-side JavaScript | JavaScript puts data into an unsafe DOM sink | Script reads `location.hash` and assigns it to `innerHTML` |

The three types can overlap in an application. A request can trigger the server to reflect data, or client-side JavaScript can read request data and insert it into the DOM. If a URL fragment (`#...`) is read by JavaScript and placed into the DOM, the fragment is not sent in normal HTTP requests; this case is typically classified as DOM-based XSS rather than server-reflected XSS.

What they share is the need to identify the data source, propagation flow, and sink. Do not only look for query parameters or only inspect server-side templates; an application can have many different output paths.

## 8. Validation and output encoding have different roles

Input validation confirms that data conforms to the business contract: type, length, format, range, and permissions. It is useful for rejecting invalid requests, but it does not replace output encoding. A valid search keyword can still contain characters that must be encoded when displayed in HTML.

| Control | Role | Example |
| --- | --- | --- |
| Input validation | Restrict data per business requirements | Limit search query to 200 characters |
| Canonicalization | Convert equivalent representations to a consistent form before checks | Normalize Unicode or URLs per policy |
| Sanitization | Restrict structured content to an allowed subset | HTML sanitizer when product allows rich text |
| Output encoding | Keep data as data in the target context | HTML-escape query when rendered in a text node |

Do not pre-store HTML-escaped values as the canonical data form. A single field may be used in HTML, JSON, email, or logs; each sink has its own rules. Keep data in its business form and encode at the output point.

## 9. CSP and defense-in-depth layers

Content Security Policy (CSP) can reduce the impact of XSS by restricting script sources and how scripts are allowed to execute. A modern policy typically prefers nonces or hashes for necessary scripts, avoids `unsafe-inline`, and restricts resource origins as needed.

Illustrative example of a CSP header using a nonce:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-{random-per-response}'; object-src 'none'; base-uri 'self'; frame-ancestors 'self'
```

The nonce must be randomly generated per response, sufficiently strong, and consistently attached to the exact permitted script tags. Do not use a static nonce in configuration. Actual policies should be tuned to the application, and violation reports should be monitored before enabling enforcement.

CSP is a defense-in-depth layer. It does not fix reflecting data into HTML, does not replace output encoding, and can be weakened by overly broad configurations or unsafe script sources. Other measures include:

- Session cookies with appropriate `HttpOnly`, `Secure`, and `SameSite` attributes. `HttpOnly` prevents JavaScript from reading cookies, though it does not stop XSS from performing actions on behalf of the user.
- Reducing account privileges and limiting the data accessible to the page.
- Using frameworks/templates with auto-escaping and auditing raw HTML insertion APIs.
- Keeping libraries, frameworks, and HTML-processing components up to date.
- Using Trusted Types in supported browsers to govern certain DOM XSS sinks.

## 10. Testing for reflected XSS

Testing must trace data from request to response and observe how the browser parses the result. Merely searching for a string in the response text is insufficient; determine whether the data appears in a text node, attribute, script, URL, or CSS.

Cases to verify:

| Entry point | Reflection location | Check |
| --- | --- | --- |
| Query `q` | Search results heading | Content is displayed as text |
| Form field | `value` attribute in form after validation error | Attribute is properly quoted and encoded |
| Invalid path | 404 page or breadcrumb | Path does not become markup |
| Custom header | Debug page or error message | Raw header is not reflected; debug disabled in production |
| External URL | `href` or `src` | Scheme/host validated, attribute encoded |
| Script bootstrap | Initialized JavaScript variable | Safe serializer used or JSON loaded separately |
| DOM update | `innerHTML`, `insertAdjacentHTML`, or similar API | Replaced with `textContent`/safe API when only text is needed |

A test suite can use harmless canary strings containing quotes, angle brackets, less-than/greater-than signs, and control characters. Verify that the response encodes them according to the context and does not create unexpected nodes, attributes, or scripts. When testing XSS in authorized environments, use safe test payloads and do not collect real user data.

Additional review checks:

- Locate all places reading `query`, `params`, `body`, `headers`, and cookies.
- Locate rendering APIs such as `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, and raw/safe template helpers.
- Inspect HTML responses, error pages, HTML emails, and admin pages.
- Verify the actual `Content-Type` and CSP headers on responses.
- Test both GET and POST requests; do not assume POST data is always safe.
- Confirm data is not double-encoded or encoded for one context and reused in another.

## 11. Safe handling flow example

Suppose a search page receives query `q`, enforces a length limit, and returns results:

```text
1. Parse the request according to the protocol.
2. Verify that q is a string and does not exceed the length limit.
3. Use q as a bound parameter value in the search query.
4. Generate the response using a template with auto-escaping.
5. Render q inside an HTML text node; do not insert q into script or raw HTML.
6. Set Content-Type: text/html; charset=utf-8.
7. Apply an appropriate CSP as a defense-in-depth layer.
```

Illustrative example:

```javascript
const q = typeof request.query.q === "string"
  ? request.query.q
  : "";

if (q.length > 200) {
  return response.status(400).render("error", {
    message: "Search keyword is too long"
  });
}

const results = await searchRepository.findByTerm(q);
return response.status(200).render("search", {
  query: q,
  results
});
```

The `search` template must auto-escape `query` and all displayed data fields. If the repository uses SQL, `findByTerm` must bind `q` as a parameter; parameterized queries protect SQL, while template auto-escaping protects HTML. These are two distinct boundaries.

## 12. Implementation review checklist

- Have all request sources and response sinks been identified?
- Are request values encoded appropriately for HTML, attribute, URL, JavaScript, or CSS contexts?
- Is template auto-escaping enabled and are raw HTML paths controlled?
- Are `innerHTML`, `document.write`, `eval`, and inline event handlers avoided for untrusted data?
- Are URLs parsed and validated for scheme/host before being placed into `href` or `src`?
- Is input validation performed on the server without being mistaken for a replacement for output encoding?
- Is data stored/kept in business form and encoded right at the sink?
- Do error pages, debug pages, and proxy responses avoid reflecting raw request data?
- Is CSP deployed as a defense-in-depth layer with proper nonces/hashes?
- Do cookies and application permissions limit impact if XSS occurs?
- Does the test suite trace source-to-sink flows and observe actual DOM behavior?

Reflected XSS occurs when data in a request is reflected into a response and the browser interprets it as active content. Identifying sources and sinks, applying context-sensitive output encoding, avoiding executing data, and testing the full response path prevent untrusted data from becoming code in the application's origin.
