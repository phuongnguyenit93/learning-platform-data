# Testing output encoding

> **Chapter:** Output encoding
> **Topic:** Testing encoding
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyze security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms. Practice defending against XSS, CSRF, and clickjacking using CSP, Trusted Types, and security headers, and verify real-world behavior.

## Learning objectives

After this lesson, you will be able to:

1. Plan output encoding testing.
2. Identify output contexts: HTML text, HTML attribute, URL, JavaScript, CSS, and DOM sinks.
3. Select safe payloads to verify that special characters are encoded properly.
4. Distinguish output encoding from input validation, HTML sanitization, and CSP.

## 1. What does output encoding testing verify?

**Output encoding** converts untrusted data into a representation safe for **the exact context where the data will be placed**. The goal is to keep data in the role of data, preventing the browser from interpreting it as markup or executable code.

For example, a user enters:

```html
<img src=x onerror="document.documentElement.dataset.test='executed'">
```

If the application displays this string as text, the browser must render the characters literally. If the application inserts the string into HTML without encoding, the browser can create an image element and execute the event handler. This is a **Cross-Site Scripting (XSS)** vulnerability if untrusted code executes within the application's origin.

No single encoding function fits every context. HTML text, HTML attributes, URLs, JavaScript, and CSS have different rules.

## 2. Identify the context before selecting payloads

| Output context | Example sink | Primary handling |
|---|---|---|
| HTML text node | `p` element containing data | Encode ampersand, less-than, and greater-than |
| HTML attribute | Quoted `input` value | Quote attribute and encode special characters, including quotes |
| URL component | Query parameter | Use `URLSearchParams` or `encodeURIComponent` |
| URL in HTML attribute | Link `href` | Parse/validate URL scheme and destination, then HTML-attribute encode |
| JavaScript data | Value inside script | Avoid direct interpolation; pass JSON separately |
| CSS value | `style` value | Use an allowlist or fixed classes |
| DOM text | Text node | Prefer `textContent` |
| DOM HTML | `innerHTML` | Avoid if HTML is unnecessary; if needed, use an allowlist sanitizer |

### 2.1. HTML text context

```html
<p id="message">USER_VALUE</p>
```

Key structural characters include ampersand as **&amp;**, less-than as **&lt;**, and greater-than as **&gt;**.

### 2.2. HTML attribute context

```html
<input value="USER_VALUE">
```

Attributes must be **wrapped in quotes**. In addition to ampersands and angle brackets, quotes matching the surrounding attribute quote must be encoded. HTML attribute encoding does not determine whether a value is valid inside `href`, `src`, or `action`; URLs must be parsed and checked for scheme/host separately.

### 2.3. URL context

```js
const url = new URL('/search', 'https://app.example.test');
url.searchParams.set('q', userInput);
```

Percent-encoding does not replace URL validation. Schemes like `javascript:` or `data:` do not automatically become safe just because they were encoded.

### 2.4. JavaScript and CSS contexts

Do not concatenate user data directly into inline JavaScript code. The HTML parser can recognize a script closing tag before the JavaScript parser. Prefer JSON endpoints, `response.json()`, and DOM `textContent`; avoid `eval`, `Function`, and inline event handlers.

Do not concatenate untrusted strings into CSS. For colors, sizes, or themes, map values through an allowlist:

```js
const allowedColors = new Set(['red', 'blue', 'black', 'white']);
const color = allowedColors.has(inputColor) ? inputColor : 'black';
element.style.color = color;
```

## 3. Output encoding testing workflow

Testing must trace from the data source to the final sink in the browser, rather than only looking at an escaped string inside a helper.

### Step 1 — Inventory data sources

Find untrusted data that can appear in the UI:

- Query strings and path parameters.
- Form inputs, display names, comments, descriptions, and filenames.
- Data stored in the database and rendered on other pages (stored input).
- API responses, webhooks, or third-party services.
- Import/export contents, error messages, and logs displayed in dashboards.
- Data updated into the DOM by JavaScript after page load.

Do not check an input field only immediately after submission. A value may be persisted and rendered in profiles, admin lists, email previews, or report pages.

### Step 2 — Identify actual sinks and contexts

For each data flow, document:

1. Is the data rendered in a text node, attribute, URL, script, CSS, or which DOM API?
2. Does the framework/template engine auto-escape?
3. Is any raw/safe/trusted helper bypassing auto-escape?
4. Is the data decoded or concatenated into a string after being encoded?
5. Are there multiple renderers for SSR, hydration, components, or admin pages?

Do not conclude "the framework auto-escapes" and skip testing. Helpers like `raw`/`safe`, `dangerouslySetInnerHTML`, `innerHTML`, or special template helpers can bypass default protection.

### Step 3 — Select the test data set

Start with non-executing canary/marker strings:

```text
OE-CANARY-2026
& < > " ' backtick / % = ; : ( ) [ ]
Vietnamese: Đăng nhập — Đà Nẵng
Unicode: é, é, 😀
```

These values help detect:

- Characters being dropped or reordered.
- Ampersands creating unintended entities.
- Angle brackets creating markup.
- Quotes breaking out of attributes.
- Percent signs or Unicode being encoded/decoded incorrectly.
- Double encoding such as `&amp;lt;` instead of `&lt;`.

Next, use structural payloads in an authorized test environment:

```text
"><svg onload="document.documentElement.dataset.oe='executed'"></svg>
</textarea><svg onload="document.documentElement.dataset.oe='executed'"></svg>
</script><script>document.documentElement.dataset.oe='executed'</script>
javascript:document.documentElement.dataset.oe='executed'
```

This is a **non-destructive canary**: it only sets the `data-oe` attribute on `document` if executed. Use it only on local/staging applications you are authorized to test; never send payloads to third-party systems or live user data.

### Step 4 — Inspect results in the browser

For each payload:

1. Submit the data through the actual product flow (form, query, API, or persisted data).
2. Open DevTools → Elements and locate the marker.
3. Verify whether the data sits inside a text node or created a new element/attribute.
4. Open Console and inspect `document.documentElement.dataset.oe`; the value must not be set by the payload.
5. Inspect Network to see whether the server returns a raw, encoded, or already decoded string.
6. Repeat after refreshing, navigating, opening admin pages, and triggering dynamic DOM updates.

Do not merely search for `%3C` or `&lt;` in View Source. The browser parses HTML entities into characters inside DOM text nodes; what must be verified is that the data stays in a data context and does not create unintended structures or code execution.

### Step 5 — Regression and cross-browser testing

Repeat tests across critical rendering flows and product-supported browsers. Check:

- SSR and client-side rendering/hydration.
- Newly submitted data and previously persisted data.
- Empty strings, Unicode, emojis, and long strings within application limits.
- Single-encoded, single-decoded cases, and data already encoded from another source.
- Standard templates and templates using `raw`/`safe` helpers.

## 4. Per-context test suite

| Context | Payload to try | Expected safe result |
|---|---|---|
| HTML text | `<b>` tag with marker | Displayed literally; no `b` element created |
| HTML attribute | Quotes and string creating an event attribute | Value remains inside a single quoted attribute; no new attribute created |
| URL query | Value containing ampersand and equals sign | Remains one query value; no new parameter created |
| URL destination | `javascript` or `data` scheme | URL rejected or replaced with a safe destination per policy |
| JavaScript block | Data containing script closing sequence | Does not terminate the script element or create a new script |
| CSS value | Data containing semicolon and another declaration | Only allowlisted values accepted |
| DOM text | Markup passed via `textContent` | Displayed only as text; no new nodes created |
| DOM HTML | Untrusted markup passed to `innerHTML` | Not used directly; if HTML is required, must sanitize and test allowlist |

One passing test does not mean the entire application is safe. Inventory all sinks and test every context in use.

## 5. Encode exactly once and avoid double encoding

Output encoding must happen at the rendering point according to context. If you encode too early and store the encoded value in the database, other pages may encode it again:

```text
Input:                 <b>Hi</b>
1st HTML encode:       &lt;b&gt;Hi&lt;/b&gt;
2nd HTML encode:       &amp;lt;b&amp;gt;Hi&amp;lt;/b&amp;gt;
```

Double encoding typically causes content to display incorrectly, while "fixing" it by decoding before rendering can introduce vulnerabilities if the data enters a different context.

Rules:

- Store data in its original form validated against business rules, not HTML-escaped just for one screen.
- Encode at the output point per context.
- Never decode untrusted data just to make the UI look nicer.
- Document clearly which context each helper function handles.
- If data passes through multiple layers, establish which layer is responsible for encoding and avoid duplicate encoding.

### 5.1. Distinguish output encoding from HTML sanitization

**Output encoding** converts characters with syntactic meaning into data representations. For example, less-than becomes `&lt;`, causing the browser to display that character.

**HTML sanitization** parses markup and removes disallowed elements, attributes, or URLs while retaining a subset of valid HTML. Sanitization is only needed when the product genuinely allows users to input rich text/HTML.

Do not write custom regexes to "remove scripts." HTML has complex parsers, namespaces, attributes, and varied representations; use a maintained sanitizer configured with a minimal allowlist and test the output after sanitization.

If the product only needs plain text, no sanitizer is needed: display using text nodes/`textContent` and encode for the right context.

## 6. Testing nested URLs and attributes

A URL placed inside an HTML attribute passes through **two layers**:

1. Check that the URL has an allowed scheme/host.
2. Encode the URL value when inserting into the HTML attribute.

Example:

```js
function allowedLink(raw) {
  let url;
  try {
    url = new URL(raw, 'https://app.example.test');
  } catch {
    return null;
  }
  if (url.protocol !== 'https:' && url.protocol !== 'http:') return null;
  if (url.origin !== 'https://app.example.test') return null;
  return url.href;
}
```

Then render:

```js
const href = allowedLink(userSuppliedUrl);
if (href !== null) {
  linkElement.setAttribute('href', href);
  linkElement.textContent = 'Open link';
} else {
  linkElement.removeAttribute('href');
}
```

In this DOM example, `setAttribute` receives the parsed and validated value; `textContent` renders the label as text. If rendering via an HTML string, the validated URL must be HTML-attribute-encoded. Do not call `encodeURIComponent` on the entire URL because it will encode delimiters and corrupt the structure.

Test these cases:

- Relative URLs within the application.
- Valid HTTPS URLs in the allowlist.
- HTTP URLs if policy disallows them.
- `javascript:` and `data:` schemes.
- URLs with userinfo such as `https://trusted.example@attacker.test/`.
- Spoofed hosts via suffix such as `app.example.test.attacker.test`.
- Quotes, ampersands, and Unicode in the query string.

## 7. Testing DOM sinks and frameworks

### 7.1. Preferred DOM APIs

When only displaying data:

```js
const message = new URLSearchParams(location.search).get('message') || '';
document.querySelector('#message').textContent = message;
```

Sinks to audit carefully:

- `innerHTML`, `outerHTML`, `insertAdjacentHTML`.
- `document.write`.
- `eval`, `Function`, `setTimeout`/`setInterval` accepting code strings.
- Event handler attributes such as `onclick` built from strings.
- `href`, `src`, `action`, `formaction` receiving unvalidated URLs.
- CSS text or style declarations concatenated from data.

Not every call to `setAttribute` is safe. Attribute name, attribute type, and value still require validation, especially for event handlers and URL-bearing attributes.

### 7.2. Testing template engine auto-escaping

For template engines, verify:

1. Do ordinary expressions auto-escape in the right context?
2. Are any `raw`/`safe` helpers disabling escaping?
3. Are HTML attributes quoted and encoded properly?
4. Does data placed in `script`/`style` blocks use a dedicated serializer?
5. When templates are rendered via partials/components, does the context change?

A template engine may auto-escape HTML text yet still fail to ensure a URL in `href` has a safe scheme. Auto-escaping is a helpful layer, not a replacement for URL validation or DOM sink testing.

### 7.3. Trusted Types and CSP as defense-in-depth

**Trusted Types** help control passing strings into certain dangerous DOM sinks in supporting browsers. Mandatory enforcement can be enabled via CSP:

```http
Content-Security-Policy: require-trusted-types-for 'script'
```

When deployed, the application needs controlled Trusted Types policies and must refactor legitimate sinks. Do not create a default policy that accepts any string and calls `createHTML` without sanitizing.

**Content Security Policy (CSP)** with nonces/hashes and script-source restrictions helps reduce XSS impact, but does not replace output encoding. A payload can still create dangerous markup even if CSP happens to block execution in a specific browser; the encoding bug still needs to be fixed.

During testing, verify:

- Is CSP sent as an HTTP response header?
- Does Console show violation reports when testing payloads?
- Do legitimate inline scripts carry valid nonces/hashes?
- Are `unsafe-inline` or `unsafe-eval` weakening the policy?
- Does Trusted Types block unauthorized sinks, or is a policy passing every string through?

## 8. Hands-on: output encoding lab with Node.js

This lab builds a page displaying a query parameter in HTML text and attributes. The server uses an HTML escape function for both contexts and validates the URL before rendering a link. We use built-in Node.js with no external packages.

### Step 1 — Create `output-encoding-lab.cjs`

```js
const http = require('node:http');

function escapeHtml(value) {
  const replacements = {
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;',
  };
  return String(value).replace(/[&<>"']/g, (char) => replacements[char]);
}

function allowedLink(raw) {
  let url;
  try {
    url = new URL(raw, 'http://localhost:3000');
  } catch {
    return null;
  }
  if (url.protocol !== 'http:' && url.protocol !== 'https:') return null;
  if (url.origin !== 'http://localhost:3000') return null;
  return url.href;
}

function pageFor(query, rawLink) {
  const safeQuery = escapeHtml(query);
  const safeLink = allowedLink(rawLink);
  const linkMarkup = safeLink
    ? '<a id="user-link" href="' + escapeHtml(safeLink) +
      '" rel="noopener">Open verified internal URL</a>'
    : '<span id="link-rejected">URL rejected</span>';

  return [
    '<!doctype html>',
    '<html lang="en"><head><meta charset="utf-8">',
    '<meta name="viewport" content="width=device-width, initial-scale=1">',
    '<title>Output encoding lab</title></head><body>',
    '<h1>Output encoding testing</h1>',
    '<form action="/render" method="GET">',
    '<label>Query <input name="q" value="' + safeQuery + '"></label>',
    '<label>URL <input name="link" value="' + escapeHtml(rawLink) + '"></label>',
    '<button type="submit">Render</button></form>',
    '<h2>HTML text context</h2>',
    '<p id="result">' + safeQuery + '</p>',
    '<h2>HTML attribute context</h2>',
    '<p id="attribute-value" data-value="' + safeQuery + '">Attribute is quoted and escaped</p>',
    '<h2>URL context</h2>',
    linkMarkup,
    '</body></html>',
  ].join('\n');
}

if (require.main === module) {
  http.createServer((req, res) => {
    const url = new URL(req.url, 'http://localhost:3000');
    if (url.pathname !== '/' && url.pathname !== '/render') {
      res.writeHead(404);
      return res.end('Not found');
    }
    const query = url.searchParams.get('q') || '';
    const rawLink = url.searchParams.get('link') || '/';
    const html = pageFor(query, rawLink);
    res.writeHead(200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
      'X-Content-Type-Options': 'nosniff',
      'Content-Security-Policy': "default-src 'none'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'",
    });
    res.end(html);
  }).listen(3000, () => {
    console.log('Open http://localhost:3000');
  });
}

module.exports = { escapeHtml, allowedLink, pageFor };
```

Run:

```sh
node output-encoding-lab.cjs
```

Open localhost port 3000 and launch Developer Tools → Elements, Console, and Network.

### Step 2 — Test HTML text and attributes

Enter into the Query field:

```text
OE-CANARY-2026 <b>bold</b> "double" 'single' & extra
```

Click Render and verify:

- In the HTML text section, the `<b>` tag string displays literally without creating a `b` node.
- The `data-value` attribute preserves the original data after the browser parses HTML entities.
- Quotes do not create additional attributes.
- The DOM contains no new elements or event handlers created by the payload.

Next, try the payload:

```text
"><svg onload="document.documentElement.dataset.oe='executed'"></svg>
```

In Elements, check whether an unintended `svg` element was created. In Console, read `document.documentElement.dataset.oe`. The expected result is `undefined`. Because the lab escapes HTML text and attributes, the payload must display as data. CSP in the lab is an extra layer; do not treat CSP blocking an event as sole proof that output encoding is correct.

### Step 3 — Test URL validation

Enter each of the following values into the URL field:

| Value | Expected result |
|---|---|
| `/help` | Internal URL accepted |
| `http://localhost:3000/help` | Accepted |
| `https://localhost:3000/help` | Rejected because origin differs in scheme |
| `javascript:document.documentElement.dataset.oe='executed'` | Rejected |
| `data:text/html,<h1>test</h1>` | Rejected |
| `http://localhost:3000.evil.test/` | Rejected |
| `http://attacker.test/` | Rejected |

The lab permits only the exact origin `http://localhost:3000`. When a URL is rejected, the page displays a rejection message and renders no link with `href`.

### Step 4 — Automated testing with Node.js

Create `output-encoding.test.cjs` alongside the lab file:

```js
const test = require('node:test');
const assert = require('node:assert/strict');
const { escapeHtml, allowedLink, pageFor } =
  require('./output-encoding-lab.cjs');

test('escapeHtml encodes structural HTML characters', () => {
  assert.equal(
    escapeHtml("<tag attr=\"x\" data-y='z'>&"),
    '&lt;tag attr=&quot;x&quot; data-y=&#39;z&#39;&gt;&amp;'
  );
});

test('escapeHtml preserves Unicode', () => {
  assert.equal(escapeHtml('Đà Nẵng 😀'), 'Đà Nẵng 😀');
});

test('escapeHtml does not produce markup from input', () => {
  const output = escapeHtml('<svg onload=x></svg>');
  assert.equal(output, '&lt;svg onload=x&gt;&lt;/svg&gt;');
});

test('allowedLink accepts only internal origin and HTTP(S)', () => {
  assert.equal(allowedLink('/help'), 'http://localhost:3000/help');
  assert.equal(allowedLink('javascript:alert(1)'), null);
  assert.equal(allowedLink('data:text/html,test'), null);
  assert.equal(allowedLink('http://attacker.test/'), null);
  assert.equal(allowedLink('http://localhost:3000.evil.test/'), null);
});

test('pageFor escapes data in text and attributes', () => {
  const html = pageFor('<b>marker</b>', '/help');
  assert.match(html, /&lt;b&gt;marker&lt;\/b&gt;/);
  assert.doesNotMatch(html, /<p id="result"><b>marker<\/b><\/p>/);
});

test('pageFor does not render href when URL is invalid', () => {
  const html = pageFor('hello', 'javascript:alert(1)');
  assert.match(html, /id="link-rejected"/);
  assert.doesNotMatch(html, /href="javascript:/i);
});
```

Run tests:

```sh
node --test output-encoding.test.cjs
```

Unit tests verify the escape helper and URL allowlist. They **do not replace browser tests**: HTML parsers, attribute parsing, script contexts, CSS, and DOM APIs must be verified in a browser environment.

## 9. Diagnosing output encoding bugs

When a payload displays incorrectly or creates unintended DOM nodes:

1. **Identify the data source:** query, form, database, API, or JavaScript-generated data?
2. **Find the final sink:** HTML text, attribute, URL, script, style, `innerHTML`, or another DOM API?
3. **Check the right encoder:** is the current function designed for that context?
4. **Check encoding timing:** is there decoding or string concatenation after encoding? Was it encoded before storage and again at render time?
5. **Inspect the actual parser:** use Elements/DOM, not just View Source or raw response strings.
6. **Check all renderers:** SSR, hydration, components, partials, admin dashboards, and views displaying persisted data.
7. **Check defense-in-depth:** are CSP/Trusted Types masking an encoding bug? Still fix the sink even if CSP blocks the payload.
8. **Create regression tests:** keep the offending input as a non-destructive test case to prevent regressions.

| Symptom | Common cause | Resolution |
|---|---|---|
| Less-than displays as `&lt;` | Double encoding or data was encoded before storage | Store original data, encode at output for the exact context |
| Quotes break an attribute | Unquoted attribute or encoder misses quotes | Quote attributes and encode quotes |
| `javascript` scheme appears in `href` | HTML-escaped without validating URL scheme | Parse URL, allowlist scheme/host, then attribute-encode |
| HTML text is safe but `innerHTML` still creates nodes | Using an HTML sink for text data | Use `textContent`; sanitize if rich HTML is needed |
| CSP blocks payload yet strange markup still appears | Wrong encoding; CSP only blocks certain execution behaviors | Fix output encoding and inspect the DOM |
| SSR is safe but content changes after hydration | Client-side code uses a different sink or bypasses auto-escape | Audit DOM sinks in client bundle |
| Only some pages have XSS | `raw`/`safe` helpers or inconsistent renderers exist | Find all sinks and standardize policy |
| Broken Unicode or missing characters | Inconsistent encoding/decoding | Use UTF-8 end-to-end and test Unicode |

## 10. Testing checklist

Before concluding an output flow is safe, verify:

- [ ] Identified all untrusted data sources.
- [ ] Identified the final context of each sink.
- [ ] HTML text and attributes are encoded separately for their respective contexts.
- [ ] Attributes are always quoted; no event handlers constructed from data.
- [ ] URLs are parsed and validated for scheme/host before rendering.
- [ ] JavaScript does not interpolate data directly into inline code.
- [ ] CSS is not concatenated from arbitrary strings; values are allowlisted.
- [ ] DOM text uses `textContent`; `innerHTML` has a clear justification and sanitizer if needed.
- [ ] Checked for auto-escape bypasses and `raw`/`safe` helpers.
- [ ] No repeated decoding or encoding altering data meaning.
- [ ] Browser DOM has no unintended nodes/attributes and the canary did not execute.
- [ ] CSP/Trusted Types are used as defense-in-depth, not replacing output encoding.
- [ ] Regression tests exist for tested payloads and contexts.

## 11. Self-check questions

**1.** Why can a single encoding function not be used for HTML, URL, JavaScript, and CSS?  
**Answer:** Each context has different syntax and delimiters. An encoder right for HTML text does not ensure safety for URL schemes, JavaScript strings, or CSS declarations.

**2.** In an HTML text node, what characters must be encoded at minimum to avoid creating markup?  
**Answer:** Ampersand, less-than, and greater-than; when reusing a helper for attributes, quotes must also be handled.

**3.** Why must attributes be quoted even when already encoded?  
**Answer:** Quotes establish clear value boundaries; encoding additionally prevents data from escaping those boundaries.

**4.** Does HTML-attribute encoding make the `javascript` scheme in `href` safe?  
**Answer:** No. You must parse the URL and allowlist scheme/host; only then encode the value for the attribute.

**5.** Why is `JSON.stringify` of a string not necessarily safe when inserted into a script block?  
**Answer:** The HTML parser recognizes the script closing tag before the JavaScript parser, so the string can terminate the script element. It is better to pass JSON separately or use a serializer safe for the script context.

**6.** When is HTML sanitization needed instead of output encoding?  
**Answer:** When the product genuinely needs to permit a subset of HTML/rich text. When only displaying text, use text nodes and output encoding.

**7.** Does CSP blocking a malicious event handler prove output encoding is correct?  
**Answer:** No. CSP is a complementary mitigation layer; markup can still be created in the wrong context and the encoding flaw still needs fixing.

**8.** Why should HTML-escaped strings not be stored in the database?  
**Answer:** Data may be rendered in other contexts or encoded again. Store original data validated against business rules and encode at the output point.

**9.** Are unit tests for an escape function enough to prove an application has no XSS?  
**Answer:** No. You must inspect real sinks, the HTML parser, the rendered DOM, client-side code, and all data paths.

## Summary

Testing output encoding must start by identifying **which context untrusted data enters**. Use HTML encoding for text/attributes, URL parsers and allowlists for URLs, avoid JavaScript/CSS interpolation, prefer safe DOM APIs, and inspect results in the browser. Unit tests keep helper behavior accurate, while browser tests verify real parsers and sinks. CSP, Trusted Types, and sanitization each have distinct roles; they complement output encoding rather than replacing context-appropriate encoding at every render point.
