# HTML encoding: safely placing untrusted data into HTML

> **Chapter:** Output encoding  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyze security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms; practice defending against XSS, CSRF, and clickjacking using CSP, Trusted Types, and security headers, and verify real-world behavior.

HTML encoding is the technique of converting characters with special meaning in HTML into **character references** so that the browser renders them as data rather than interpreting them as syntax. It is a foundational measure for preventing Cross-Site Scripting (XSS) when an application displays user-supplied text.

However, no single encoding transformation is safe for every position in an HTML document. Text inside text nodes, attribute values, URLs, JavaScript, CSS, and permitted HTML all have different parsing rules. To prevent XSS properly, you must identify the **output context**, use the corresponding API or encoder, and keep the original data intact until output time.

## Learning objectives

After this lesson, the learner will be able to:

1. Explain why the HTML parser can turn input data into executable elements or attributes.
2. Distinguish HTML text context from quoted attribute context, URL attributes, JavaScript, CSS, and raw-text elements.
3. Properly encode critical HTML characters such as `&`, `<`, `>`, double quotes, and single quotes.
4. Choose `textContent`, DOM APIs, and template auto-escaping instead of dangerous HTML sinks.
5. Distinguish output encoding from input validation, URL validation, and HTML sanitization.
6. Identify double encoding bugs, wrong-context encoding, and arbitrarily marking data as safe.
7. Use CSP and Trusted Types as complementary defense layers.
8. Practice observing HTML encoding with Node.js on localhost.

## 1. Why is HTML encoding needed?

### 1.1 The browser does not know which data is trustworthy

A browser receives an HTML document and runs the HTML parser. The parser cannot tell which characters were written by the developer and which were entered by a user. If the application concatenates data directly into HTML, the parser processes special characters according to HTML syntax.

For example, the application wants to display a user's name:

~~~js
const name = '<strong>Admin</strong>';
container.innerHTML = '<p>Hello ' + name + '</p>';
~~~

The browser does not display the string `<strong>Admin</strong>` as text. It creates a real `<strong>` element and displays the word Admin in bold.

If the data contains dangerous markup, the same mechanism can create elements, event handlers, or script-triggering URLs. The bug occurs because **data entered a parser sink as HTML syntax**.

### 1.2 HTML encoding changes how the parser interprets characters

Commonly used character references:

| Character | Encoded form |
|---|---|
| `&` | `&amp;` |
| `<` | `&lt;` |
| `>` | `&gt;` |
| `"` | `&quot;` |
| `'` | `&#x27;` |

Example:

~~~text
Original data:
<strong>Admin & user</strong>

After HTML encoding:
&lt;strong&gt;Admin &amp; user&lt;/strong&gt;
~~~

When the parser processes HTML, character references are decoded back into characters for display. However, they are not interpreted as tag-opening delimiters or attribute delimiters at the original position.

The displayed result is:

~~~text
<strong>Admin & user</strong>
~~~

The text above is presented as plain text on the page, without creating a `strong` element from the input data.

### 1.3 Encoding must be performed at the point of output

You should not pre-store HTML-encoded text in the database as if it were the original data. The same content may be used in HTML text, JSON, email, CSV, or URLs; each context requires its own handling.

Appropriate model:

~~~text
Untrusted input
       ↓
Validate against business rules
       ↓
Store original/canonical data
       ↓
When rendering: identify output context
       ↓
Encode for the right context or use a safe API
       ↓
Browser parses and displays
~~~

**Output encoding is a contextual measure at the point of use.** It does not replace validation, authorization, sanitization, or URL checking.

## 2. The HTML parser has multiple contexts

### 2.1 Text node context

Example:

~~~html
<p>Hello USER_INPUT</p>
~~~

If `USER_INPUT` is untrusted text, characters that can open markup must be encoded. In an HTML text context, `&` and `<` must be handled at minimum; general-purpose encoders typically also handle `>`, double quotes, and single quotes for safe reuse in quoted attribute contexts.

Example:

~~~js
const encoded = escapeHtml(userInput);
container.innerHTML = '<p>' + encoded + '</p>';
~~~

This approach can be safe for a text node if `escapeHtml` is implemented properly and the string is placed strictly in a text context. Using `textContent` remains simpler and less error-prone:

~~~js
const paragraph = document.createElement('p');
paragraph.textContent = userInput;
container.replaceChildren(paragraph);
~~~

`textContent` creates a text node; the browser does not parse the data as HTML.

### 2.2 Quoted attribute context

Example:

~~~html
<input type="text" value="USER_INPUT">
~~~

Data resides inside an attribute value enclosed in double quotes. If the data contains an unencoded double quote, it can terminate the attribute and create a new one:

~~~text
" autofocus onfocus="alert(1)
~~~

Use an encoder appropriate for **quoted HTML attribute values** and always wrap the value in quotes:

~~~js
const value = escapeHtmlAttribute(userInput);
const html = '<input type="text" value="' + value + '">';
~~~

An attribute encoder must handle at minimum `&`, `<`, `>`, double quotes, and single quotes according to the library's rules. In practice, use DOM APIs:

~~~js
const input = document.createElement('input');
input.type = 'text';
input.value = userInput;
container.replaceChildren(input);
~~~

There is no need to manually construct HTML strings or encode attributes yourself.

### 2.3 Unquoted attribute context

Example:

~~~html
<input value=USER_INPUT>
~~~

An unquoted value is easily broken by whitespace, `=`, backticks, quotes, and many other characters. Encoding rules for unquoted attributes are complex and error-prone.

**Do not create dynamic unquoted attributes.** Always use quoted attributes in templates or DOM properties/APIs.

### 2.4 Attribute names and event handlers

Untrusted data must not be used to construct attribute names:

~~~js
// Unsafe: an attacker can control the attribute name.
element.setAttribute(userSuppliedName, userSuppliedValue);
~~~

Even if the value is HTML-encoded, a dangerous attribute such as `onerror` or `onclick` can still execute JavaScript when assigned appropriately.

Do not insert data into event handler attributes:

~~~html
<button onclick="USER_INPUT">Click</button>
~~~

HTML encoding is not JavaScript encoding. Use `addEventListener()` with a fixed function in source code, then pass data as arguments or read it safely from the DOM.

### 2.5 URL attributes are a distinct context

Example:

~~~html
<a href="USER_INPUT">Open link</a>
~~~

HTML attribute encoding prevents data from breaking out of quotes, but **does not make the URL safe**. A value like `javascript:...` remains a dangerous URL scheme in navigation contexts, even when placed inside an encoded attribute.

You must combine:

1. Parse the URL with a standard parser.
2. Specify allowed schemes, typically only `https:` and possibly `http:` as required.
3. If business rules allow only certain websites, compare the origin against an exact allowlist.
4. Assign to the `href`/`src` property or encode the attribute for the exact context when rendering HTML.
5. Do not let users control attribute names or create event handlers.

Example:

~~~js
function safeExternalLink(raw) {
  const url = new URL(raw, location.origin);

  if (url.protocol !== 'https:') {
    throw new Error('Only HTTPS links are allowed');
  }

  return url.href;
}

const link = document.createElement('a');
link.textContent = 'Documentation';
link.href = safeExternalLink(userInput);
container.replaceChildren(link);
~~~

This snippet restricts the scheme to HTTPS. If only specific domains are permitted, add an allowlist check on `url.origin`. If internal URLs are allowed, compare against `location.origin` and validate routes according to business logic.

### 2.6 JavaScript context is not HTML text context

Dangerous example:

~~~html
<script>
  const displayName = 'USER_INPUT';
</script>
~~~

HTML encoding is not sufficient to protect data inserted into a JavaScript string. The HTML parser processes the contents of a script element using raw-text rules; the sequence `</script>` can close the script element before the JavaScript parser processes the string.

Do not concatenate untrusted data into inline scripts. Prefer:

- Fetching data from a same-origin JSON endpoint.
- Reading data from the DOM using `textContent` or an appropriate property.
- Attaching event handlers via `addEventListener`.
- If embedding JSON in HTML is unavoidable, use a serializer designed for the HTML script context and escape `<` to `\u003c` to prevent `</script>` from terminating the element. Do not just call `JSON.stringify()` and concatenate directly into a script.

### 2.7 CSS context also has its own rules

Unsafe example:

~~~html
<div style="color: USER_INPUT">Text</div>
~~~

HTML attribute encoding only protects attribute syntax. It does not guarantee that the CSS value contains no unintended syntax or URLs.

Do not concatenate untrusted data into CSS, `style` attributes, selectors, or stylesheets. Prefer fixed CSS classes:

~~~js
const allowedThemes = new Set(['light', 'dark']);
const theme = allowedThemes.has(userTheme) ? userTheme : 'light';

document.documentElement.classList.toggle(
  'theme-dark',
  theme === 'dark'
);
~~~

If dynamic style values are required, validate against a narrow set of business values (such as a number within an allowed range) and assign via the appropriate CSS property. Do not use an HTML encoder in place of CSS validation/encoding.

### 2.8 Raw-text, RCDATA, and special regions

Some HTML elements have different parsing rules:

| Location | Rule | Recommendation |
|---|---|---|
| `<script>` | Raw text; the end tag `</script>` is significant to the HTML parser | Do not embed input directly; use a JSON endpoint or a script-context-safe serializer |
| `<style>` | Raw text; the CSS parser processes the content | Do not concatenate CSS from input |
| `<textarea>` | RCDATA; character references are processed, end tag remains significant | Use `.value`/`textContent` or a context-appropriate encoder |
| `<title>` | RCDATA | Encode text data and do not create markup |
| HTML comment | Has its own comment-closing syntax | Do not insert untrusted data into comments |
| SVG/XML | Has its own rules and sinks | Do not assume an HTML encoder can be reused in all cases |

When unsure which parser context a sink belongs to, avoid HTML string concatenation and switch to DOM APIs or a template engine with context-aware auto-escaping.

## 3. Implementing an HTML encoder

### 3.1 Encoder for text and quoted attributes

A minimal encoder for HTML text and quoted attributes can handle the following characters:

~~~js
function escapeHtml(value) {
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#x27;');
}
~~~

Order matters: replace `&` first so that newly created ampersands from `&lt;` or `&amp;` are not encoded again in the same pass.

Example:

~~~js
const input = '<img src=x alt="demo">';
console.log(escapeHtml(input));
// &lt;img src=x alt=&quot;demo&quot;&gt;
~~~

This is an illustrative encoder for **HTML text and quoted attribute values**. It is not an HTML sanitizer, does not validate URL schemes, does not protect JavaScript/CSS contexts, and should not be used for every kind of markup.

In production, prefer the framework's or a vetted library's encoder. Do not write a custom complex encoder if the platform already provides a standard solution.

### 3.2 Why must ampersand be encoded first?

Suppose an encoder replaces `<` first, producing the string `&lt;`. If the encoder then replaces `&`, the newly generated entity becomes `&amp;lt;` and displays incorrectly as the literal text `&lt;`.

Proper order:

1. `&` to `&amp;`.
2. `<` to `&lt;`.
3. `>` to `&gt;`.
4. `"` to `&quot;`.
5. `'` to `&#x27;`.

Do not call the encoder repeatedly on the same value. Double encoding can cause broken display and mask data-flow bugs.

### 3.3 Do not arbitrarily decode already-encoded data to "fix" display

If the database contains `&lt;script&gt;` because an earlier layer encoded it, do not arbitrarily decode it and pass it into `innerHTML`. Establish the data source and storage contract:

- Original data should be stored in canonical, non-HTML-encoded form.
- The output layer encodes for the right context on each render.
- If legacy data was stored encoded, perform a controlled migration to restore the original data or explicitly mark its format.
- Do not attempt repeated decoding until a string "looks normal."

## 4. Safe DOM APIs and HTML sinks

### 4.1 Prefer textContent

For plain text:

~~~js
message.textContent = userInput;
~~~

`textContent` creates or updates a text node; a string like `<img>` is rendered as text. This is the preferred choice when users do not need to submit rich HTML.

### 4.2 Use DOM properties and APIs for attributes

Example creating a form control:

~~~js
const label = document.createElement('label');
label.textContent = 'Display name';

const input = document.createElement('input');
input.type = 'text';
input.value = userInput;

label.append(input);
container.replaceChildren(label);
~~~

Properties such as `value`, `title`, `alt`, and `textContent` are more appropriate than concatenating HTML strings. For URL properties such as `href` and `src`, you must still validate the scheme/destination against business rules.

### 4.3 HTML sinks requiring careful review

The following APIs can cause the browser to parse strings into HTML:

- `innerHTML`
- `outerHTML`
- `insertAdjacentHTML()`
- `document.write()` / `document.writeln()`
- `Range.createContextualFragment()`
- Certain template or framework APIs with a "raw HTML" mode

Not every usage is automatically a vulnerability. Risk arises when untrusted data enters a sink without context-appropriate handling. Trace source-to-sink: where does the data come from, how is it validated/encoded/sanitized, and what is the final sink?

### 4.4 When is rendering rich HTML needed?

If a product allows users to write formatted content such as paragraphs, links, lists, or images, encoding all HTML would display markup as literal text. That case calls for an allowlist-based **HTML sanitizer**, not arbitrarily disabling encoding.

A sanitizer must:

- Allow only necessary tags.
- Allow only safe attributes per tag.
- Strip event handlers such as `onclick`, `onerror`.
- Validate URLs in `href`, `src`, and related attributes.
- Strip or tightly restrict `style`, SVG, MathML, and complex namespaces unless genuinely required.
- Be updated regularly and use a proper version.
- Never sanitize using simple regexes.

Conceptual example:

~~~js
// Assumes DOMPurify is installed and configured properly.
const clean = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: ['p', 'strong', 'em', 'ul', 'ol', 'li', 'a'],
  ALLOWED_ATTR: ['href', 'title']
});

container.innerHTML = clean;
~~~

Production configurations must specify URL protocols, `target`/`rel` for links, and sanitizer options matching the version in use. If only plain text is needed, `textContent` is simpler and safer.

## 5. Template engines and auto-escaping

### 5.1 Auto-escaping reduces manual errors

Many template engines provide auto-escaping by default. Illustrative syntax:

~~~html
<p>{{ user.displayName }}</p>
~~~

In an engine with HTML auto-escaping, values are typically encoded when rendered into a text context. However, not every template construct is automatically safe; behavior depends on the engine, configuration, and context.

Verify:

- Does the engine enable auto-escape by default?
- Is the expression inside HTML text or inside an attribute, script, or style?
- Are `raw`, `safe`, `unsafe` filters/helpers or escaping bypasses being used?
- Is a sanitized HTML string or an unprocessed string being passed?
- Does the template construct event handlers or URL attributes from data?

### 5.2 "Safe HTML" is a risky assertion

Helpers such as `safe`, `raw`, and `dangerouslySetInnerHTML` typically bypass auto-escaping or insert HTML directly into a sink. Use them only when the data has been sanitized by a trusted pipeline with a clear allowlist matching the final context.

Do not mark data as safe solely because it came from the database, internal users, a CMS, or a company API. Data may have been poisoned from another source.

### 5.3 Encode in the right place, exactly once

A common mistake is encoding in the controller and having the template engine auto-escape again, resulting in double encoding. Another mistake is disabling auto-escape because "the data is already encoded," only for another use case to place that data into an attribute or JavaScript context.

Establish a clear contract:

- The controller passes raw canonical data or an explicitly sanitized data type.
- The template engine auto-escapes for supported contexts.
- Use raw HTML only at controlled points with an appropriate sanitizer.
- Do not conflate "encoded," "sanitized," and "trusted" into one ambiguous state.

## 6. HTML encoding and other defense layers

### 6.1 Encoding is not input validation

Validation determines whether data is valid according to business rules, such as a display name having a maximum length of 80 characters. Encoding ensures that data is interpreted correctly in the output context.

For instance, a name string may be business-valid yet contain `<` or `&`. It does not necessarily have to be rejected; it can be displayed safely using text encoding.

### 6.2 Encoding is not URL validation

A URL can be properly HTML-encoded and still use a disallowed scheme. URL checking must parse scheme/origin components and apply an allowlist. For external links, typically only HTTPS is permitted; for internal links, restrict to the same origin and valid routes.

### 6.3 Encoding is not a sanitizer

- **Encoding:** converts data into safe text within a specific context.
- **Sanitization:** parses structured HTML and strips disallowed elements/attributes to retain a safe subset of markup.
- **Validation:** checks whether data satisfies business rules.
- **Trusted Types:** controls passing strings into certain DOM XSS sinks.
- **CSP:** restricts script/resource sources and behaviors in the browser.

These layers complement one another. No single layer makes all untrusted data safe in every context.

### 6.4 CSP helps reduce XSS impact

Example response headers:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-RANDOM_PER_RESPONSE'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
~~~

CSP restricts which scripts and resources are allowed to load. The nonce must be randomly generated per response and attached only to trusted scripts. Avoid `'unsafe-inline'` if the goal is to reduce inline script execution.

CSP is defense-in-depth. If output encoding is wrong, CSP may reduce exploitability, but it does not fix data that entered the wrong context.

### 6.5 Trusted Types help control HTML sinks

In supporting browsers, Trusted Types can require sinks such as `innerHTML` to accept `TrustedHTML` instead of arbitrary strings.

Illustrative policy example:

~~~js
const policy = trustedTypes.createPolicy('app-html', {
  createHTML(input) {
    return DOMPurify.sanitize(input);
  }
});

container.innerHTML = policy.createHTML(untrustedHtml);
~~~

A policy must use a properly configured sanitizer. Do not create a pass-through policy that returns the input unmodified, as that merely turns a dangerous string into `TrustedHTML` without filtering anything.

Response headers can enforce Trusted Types:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
~~~

Trusted Types do not replace HTML encoding in text contexts, URL validation, server-side authorization, or a full CSP. They are an additional mechanism that centralizes control over dangerous DOM sinks.

## 7. Common HTML encoding mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Concatenating input into `innerHTML` | Browser parses data as markup | Use `textContent` or encode for the right HTML context |
| Encoding `<` but forgetting `&` | Input entities may be interpreted unintentionally | Encode `&` first, then the other characters |
| Using a text encoder for URLs | `javascript:` scheme can still be dangerous | Parse and allowlist scheme/origin |
| Using an HTML encoder for JavaScript strings | Can break out of strings or close `script` | Do not embed input in inline JS; use a JSON endpoint or context-appropriate serializer |
| Using an HTML encoder for CSS | Does not prevent CSS injection | Avoid dynamic CSS; validate values via allowlist |
| Placing dynamic unquoted attributes | Whitespace/delimiters break structure | Always use quoted attributes or DOM APIs |
| Putting input into `onclick` | JavaScript can be executed | Use `addEventListener` with static code |
| Double encoding | Displays `&lt;` instead of `<` | Encode exactly once at output |
| Bypassing auto-escape with `safe/raw` | Untrusted HTML goes straight into sink | Use only after a sanitizer and review |
| Using regex to sanitize HTML | Parsers differ, easy to miss constructs | Use a dedicated HTML sanitizer |
| Assuming database data is trusted | Stored XSS via persisted data | Treat all sources outside the trust boundary as untrusted |
| Assuming CSP/Trusted Types replace encoding | Unprotected sinks/contexts may still exist | Combine layers according to their distinct roles |

## 8. Hands-on: observing HTML encoding with Node.js

This lab uses built-in Node.js with no external packages. The goal is to compare data rendered as text against data parsed as HTML. Run the server only on localhost.

### 8.1 Create `html-encoding-lab.mjs`

~~~js
import { createServer } from 'node:http';

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#x27;');
}

createServer((req, res) => {
  const url = new URL(req.url, 'http://localhost:3000');
  const input = url.searchParams.get('q') ?? '';

  const safeText = escapeHtml(input);

  const page = [
    '<!doctype html>',
    '<html lang="en">',
    '<head><meta charset="utf-8"><title>HTML encoding lab</title></head>',
    '<body>',
    '<h1>HTML encoding lab</h1>',
    '<h2>Input displayed with HTML encoding</h2>',
    '<p id="result">' + safeText + '</p>',
    '<h2>Encoded original value in the response</h2>',
    '<pre>' + safeText + '</pre>',
    '<p>Try query q=%3Cstrong%3EHello%3C%2Fstrong%3E</p>',
    '</body></html>'
  ].join('\n');

  res.writeHead(200, {
    'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'no-store',
    'Content-Security-Policy': "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'"
  });
  res.end(page);
}).listen(3000, 'localhost', () => {
  console.log('HTML encoding lab: http://localhost:3000');
});
~~~

### 8.2 Run and test

~~~bash
node html-encoding-lab.mjs
~~~

Open:

~~~text
http://localhost:3000/?q=%3Cstrong%3EHello%3C%2Fstrong%3E
~~~

Expected results:

- The page literally displays `<strong>Hello</strong>`.
- The word Hello is not rendered in bold.
- View Source/Network shows `<` and `>` converted to character references.
- DevTools Elements shows the content inside `<p>` is text, with no `strong` element created by the input.

### 8.3 Compare with an unsafe sink

The snippet below is only for recognizing the bug; **do not add it to the lab server**:

~~~js
// Unsafe if input is untrusted data.
result.innerHTML = input;

// Safer when only displaying text.
result.textContent = input;
~~~

Test with the string:

~~~text
</p><strong>Injected markup</strong><p>
~~~

In the `innerHTML` sink, the browser creates new markup. With `textContent`, the browser displays the string literally. The test does not need to execute script to demonstrate the difference between text and HTML parsing.

### 8.4 Testing quoted attributes

Example creating an input:

~~~js
const field = document.createElement('input');
field.value = '" autofocus data-demo="test';
container.replaceChildren(field);
~~~

The browser places the string into the `value` property without creating a new attribute. Compare with concatenating an unencoded HTML string:

~~~js
// Unsafe: data can close the attribute quote.
container.innerHTML =
  '<input value="' + userInput + '">';
~~~

Use Elements/DOM inspector to inspect attribute structure. There is no need to run payloads with event handlers or scripts in the lab.

## 9. Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| `<b>` displays as literal letters instead of markup | Data was HTML-encoded | Correct if the product only needs to show text; use a sanitizer if rich HTML is needed |
| Text displays `&amp;lt;` | Double encoding | Identify encoding layers; encode only once at the output context |
| Quotes break an attribute | Missing quoted attribute encoding | Use DOM properties or a context-appropriate encoder and quotes |
| Link displays properly but clicking navigates to an unexpected scheme | Only HTML-encoded, URL not validated | Parse URL and allowlist scheme/origin |
| CSP reports an inline script blocked | Policy disallows inline script or missing nonce/hash | Use external scripts/valid nonces; do not relax `unsafe-inline` arbitrarily |
| Trusted Types throws TypeError at `innerHTML` | Sink requires `TrustedHTML` but received a string | Use a reviewed sanitizer policy or safe DOM API |
| Rich HTML text loses formatting | All markup was encoded | Use a controlled allowlist sanitizer |
| XSS still occurs despite encoded text nodes | Data enters another sink such as `href`, `script`, `style`, or a DOM API | Trace source-to-sink and identify the true context |
| Template rendering `safe` executes scripts | Auto-escaping disabled | Remove `safe`/`raw` or sanitize HTML per policy |
| `onclick` attribute still runs even though value is encoded | HTML encoding is not JS sanitization | Do not use event handler attributes; use `addEventListener` |

## 10. Self-check questions

**Q1.** Why must the string `<script>` be encoded when displayed inside an HTML text node?

**Answer:** The `<` character can open a start tag. Encoding it to `&lt;` causes the parser to create text characters rather than a script element.

**Q2.** Why must `&` be encoded before `<`?

**Answer:** Because encoding `<` produces an entity string containing `&`. If `&` is replaced afterward, the newly created entity will be encoded again, causing double encoding.

**Q3.** Is HTML encoding in `href` sufficient to block `javascript:`?

**Answer:** No. HTML encoding protects attribute structure; you must parse the URL and allowlist schemes/destinations per business rules.

**Q4.** Can an HTML encoder be used for data inside `onclick`?

**Answer:** No. `onclick` is a JavaScript context inside an attribute; HTML encoding does not protect JavaScript syntax. Use an event listener with static code.

**Q5.** Why should you not concatenate input into `<script>` even after calling `JSON.stringify()`?

**Answer:** The HTML parser processes the end tag `</script>` before the JavaScript parser interprets the string. If embedding JSON is necessary, use a serializer for the HTML script context that escapes `<` to `\u003c`, or preferably fetch data via a JSON endpoint.

**Q6.** When is a sanitizer needed instead of HTML encoding?

**Answer:** When the product needs to permit a subset of HTML rich text. A sanitizer parses markup and keeps only allowed tags/attributes; encoding turns all markup into text.

**Q7.** How does `textContent` differ from `innerHTML`?

**Answer:** `textContent` creates a text node; `innerHTML` parses the string as markup. For untrusted text data, prefer `textContent`.

**Q8.** Does a template engine with auto-escaping enabled guarantee every context is safe?

**Answer:** No. You must verify the specific engine and context; JavaScript, CSS, URLs, and raw HTML sinks have their own rules. Avoid `safe/raw` arbitrarily.

**Q9.** Do CSP and Trusted Types replace output encoding?

**Answer:** No. They are defense-in-depth and control specific behaviors/sinks; you must still encode or use safe APIs for the right context.

**Q10.** Can data already stored in the database be considered trusted and passed directly into `innerHTML`?

**Answer:** No. Data may originate from users or other systems and carry stored XSS. It must be handled according to the output context at every rendering point.

## 11. Safe HTML encoding checklist

Before rendering untrusted data, verify:

1. **Identify the sink:** text node, quoted attribute, URL, JavaScript, CSS, HTML parser, or rich text?
2. **Prefer safe APIs:** `textContent`, `createElement`, DOM properties, and `addEventListener`.
3. **Encode for the right context:** use a suitable HTML text/attribute encoder; never use one encoder for JS/CSS/URLs.
4. **Quote attributes:** do not generate dynamic unquoted attributes.
5. **Do not create dynamic event handlers:** avoid `onclick`, `onerror`, and `on*` attributes.
6. **Validate URLs separately:** scheme and origin must be in an allowlist; HTML encoding is not enough.
7. **Sanitize rich HTML:** use a dedicated parser/sanitizer with a tag/attribute allowlist.
8. **Keep auto-escaping:** avoid `safe`, `raw`, `dangerouslySetInnerHTML` without a controlled workflow.
9. **Encode exactly once:** store canonical data, encode at output; avoid double encoding/decoding.
10. **CSP and Trusted Types:** configure as complementary layers, not as replacements for encoding.
11. **UTF-8:** HTML responses declare `charset=utf-8`, using UTF-8 consistently across server, templates, and browser.
12. **Test source-to-sink:** test data with `<`, `&`, quotes, unusual URL schemes, and closing HTML tags in each context.

**Takeaway:** HTML encoding turns characters with syntactic meaning into display data. It only protects **the exact HTML context the encoder was designed for**. Prefer safe DOM APIs and template auto-escaping; validate URLs separately, sanitize when rich HTML is required, and use CSP/Trusted Types to further strengthen XSS defense.

## References

- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html)
- [WHATWG HTML Standard — Parsing HTML documents](https://html.spec.whatwg.org/multipage/parsing.html)
- [MDN — HTML entities](https://developer.mozilla.org/en-US/docs/Glossary/Entity)
- [MDN — textContent](https://developer.mozilla.org/en-US/docs/Web/API/Node/textContent)
- [MDN — innerHTML](https://developer.mozilla.org/en-US/docs/Web/API/Element/innerHTML)
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP)
- [W3C — Trusted Types](https://www.w3.org/TR/trusted-types/)
