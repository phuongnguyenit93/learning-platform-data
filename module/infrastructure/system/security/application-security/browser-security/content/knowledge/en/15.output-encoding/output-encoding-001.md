# Contextual output encoding: encoding data according to the output context

## 1. Why must output be encoded contextually?

A web application typically receives data from users, URLs, external APIs, storage systems, or integrated services. That data may be stored safely in a database and still become dangerous when inserted into HTML, attributes, JavaScript, CSS, or URLs without context-appropriate handling.

For example, an application displays a user's name:

```javascript
const name = new URLSearchParams(location.search).get("name");
document.querySelector("#greeting").innerHTML = "Hello " + name;
```

If `name` contains a string with HTML syntax, the browser can parse it into elements instead of text. When the data contains executable markup, this bug can lead to **Cross-Site Scripting (XSS)**. Malicious code running in the application's origin can manipulate the DOM, call APIs using the current session, or retrieve data that the user is authorized to access.

**Contextual output encoding** is the technique of converting untrusted data into a form that the browser interprets as plain data in the exact context where it is inserted. Each context has different syntax and parsing rules, so there is no single escape function that is safe for every location.

In the browser security module, this technique is the foundational defense layer for XSS, complementing CSP, Trusted Types, SOP, and security headers. The goal is to prevent data from altering the structure or meaning of the output document.

After this lesson, you will be able to:

- Distinguish HTML text, HTML attribute, URL, JavaScript, and CSS contexts.
- Choose the appropriate encoding for the location where data is inserted.
- Use safe DOM APIs and template engines with auto-escaping.
- Identify dangerous sinks such as `innerHTML`, `document.write`, and inline event handlers.
- Know when HTML sanitization is needed instead of encoding.
- Test output to confirm that payloads are rendered as data, not interpreted as code.

## 2. Core principle: context determines how to encode

Treat an untrusted string as data. The goal of encoding is to prevent the parser at the output location from interpreting that string as control syntax.

| Context | Example location | Primary handling |
| --- | --- | --- |
| HTML text node | `<p>USER_DATA</p>` | HTML entity encoding or using `textContent`. |
| Quoted HTML attribute | `<input value="USER_DATA">` | Attribute encoding, always quote the value, and choose a safe attribute. |
| URL component | `?q=USER_DATA` | URL component encoding, e.g. `URLSearchParams`. |
| URL in HTML attribute | `<a href="...">` | Validate the URL/scheme first, then encode for the HTML attribute. |
| JavaScript string/code | `<script>...</script>` | Avoid interpolation; pass data via safe JSON or DOM APIs. |
| CSS value/selector | `style="..."` or stylesheet | Avoid interpolation; use CSSOM and value allowlists. |
| HTML rich text | Content allowing a subset of markup | Use an allowlist-based sanitizer; encoding would display markup as literal text. |

**Do not take one encoder and use it for every context.** HTML entity encoding does not automatically protect a string placed into a JavaScript string; URL encoding does not automatically protect an HTML attribute; CSS escaping does not turn a dangerous URL into a safe one.

A safe workflow typically consists of:

1. Identifying the data source and business data type.
2. Identifying the exact parser/context that will receive the data.
3. Using an API or encoder dedicated to that context.
4. Additionally validating values with special semantics, such as URLs, attribute names, or CSS values.
5. Inspecting the resulting HTML/DOM and browser behavior.

## 3. How encoding, validation, and sanitization differ

These three techniques are related but solve different problems:

| Technique | Goal | Example |
| --- | --- | --- |
| **Validation** | Check whether data matches the expected format/business rules. | Email must match the valid format; order status belongs to an allowed enum. |
| **Output encoding** | Keep data as text within the output context. | Convert the `<` character to `&lt;` in HTML text. |
| **Sanitization** | Remove or normalize dangerous constructs in content allowed to contain markup. | Allow `<strong>` and `<a>` while stripping event handlers and scripts. |

For example, if a user submits a display name, the application should validate length and characters according to business rules, then output-encode it when rendering in HTML. There is no need to allow HTML in a name.

If an application has a rich text editor and needs to preserve formatting such as paragraphs, lists, or links, encoding all output would cause the markup to appear as literal text. In that case, a dedicated sanitizer with an allowlist of tags, attributes, and URL schemes is needed; do not write custom regexes to "strip scripts."

**Input validation does not replace output encoding.** A business-valid string can still contain characters with syntactic meaning in HTML or JavaScript. Data from a database must also be treated as untrusted when rendering, because it may originate from users, imports, or external integrations.

## 4. HTML text context

An HTML text context is data located between two tags:

```html
<p class="message">USER_DATA</p>
```

Special characters typically need to be encoded into HTML entities:

| Character | Common entity form |
| --- | --- |
| `&` | `&amp;` |
| `<` | `&lt;` |
| `>` | `&gt;` |
| `"` | `&quot;` |
| `'` | `&#x27;` |

Example input data:

```text
<img src=x onerror=alert(1)>
```

When properly encoded for HTML text, the browser displays the exact string as text. It does not create an `img` element and does not register an event handler.

### 4.1 Prefer textContent over innerHTML

If you only need to display text, use a DOM API:

```javascript
const userMessage = "<img src=x onerror=alert(1)>";
const output = document.querySelector("#message");

output.textContent = userMessage;
```

`textContent` creates text content; the browser does not parse the string as HTML. Similarly, you can create a text node:

```javascript
const node = document.createTextNode(userMessage);
document.querySelector("#message").append(node);
```

Conversely:

```javascript
// Do not use with untrusted data:
output.innerHTML = userMessage;
```

`innerHTML` instructs the browser to parse the string as markup. If the data contains dangerous HTML syntax, it can create unintended DOM nodes. Some XSS payloads can execute immediately when the parser creates an element or when an event is triggered.

### 4.2 Entity encoding is not "data encryption"

HTML entity encoding is a way to represent characters in HTML syntax, not secret encryption. After the parser processes it, the DOM text normally contains the original characters again. For example, `&lt;` in the HTML source becomes the `<` character in the text node, but it remains text and is not re-parsed as a tag a second time.

Do not encode multiple times. If you encode an already encoded string, users may see `&amp;lt;` instead of `&lt;`. Clearly define where encoding is responsible and do not arbitrarily decode data before passing it to a dangerous HTML sink.

## 5. HTML attribute context

Data inside attributes has its own syntax:

```html
<input value="USER_DATA">
<div title="USER_DATA">...</div>
```

If an attribute is unquoted or its value is not properly encoded, the data can terminate the current attribute and create a new attribute. Therefore:

- Always use quoted attributes.
- Use a template engine or encoder that supports the HTML attribute context.
- Do not concatenate strings manually when a DOM API can be used.
- Do not place untrusted data into attribute names.

Example with the DOM:

```javascript
const input = document.querySelector("#display-name");
input.setAttribute("value", userName);
```

Whether assigning a value to an attribute is safe depends on the **specific attribute**. `setAttribute("value", ...)` or `setAttribute("title", ...)` is normally used to set data; however, do not use the same approach with event handlers:

```javascript
// Unsafe:
element.setAttribute("onclick", userControlledCode);
```

Attribute names like `onclick` and `onerror` are event-handler attributes; their values can be interpreted as JavaScript. Avoid creating event handlers via strings; use `addEventListener` with a controlled callback.

### 5.1 Attribute encoding does not make every attribute safe

Even when a value is quoted and HTML-attribute-encoded, attributes with special semantics still require separate validation:

- `href` and `src` can contain URLs with dangerous schemes.
- `style` contains CSS, which has its own syntax and ability to load resources.
- `srcdoc` contains an entire HTML document.
- `on*` attributes contain event-handler code.
- `formaction` can change the form submission target.

Encoding protects syntax at the current parser; it does not by itself decide whether a value is business-allowed.

## 6. URL context: encode components and validate schemes

A URL has multiple components: scheme, host, path, query, and fragment. When untrusted data is placed into a URL, you must identify which component it occupies.

### 6.1 Query parameter

Use `URLSearchParams` to build a query string:

```javascript
const query = new URLSearchParams({
  q: userSearchText,
  page: "1"
});

const url = "/search?" + query.toString();
```

This API encodes query component values appropriately. Do not manually concatenate data into a query string:

```javascript
// Prone to errors when userSearchText contains &, =, #, or special characters.
const url = "/search?q=" + userSearchText;
```

### 6.2 Path segment

If the data is a path segment, you can use `encodeURIComponent`:

```javascript
const userId = "team/a?b";
const path = "/users/" + encodeURIComponent(userId);
```

Do not confuse `encodeURIComponent` with `encodeURI`. `encodeURIComponent` is meant for a single data component; `encodeURI` preserves many characters that act as URL delimiters and is generally unsuitable for encoding arbitrary data inserted into a component.

### 6.3 URLs placed in href

Suppose an application wants to display a user-supplied link. URL-encoding alone is not enough; you must check the scheme and destination:

```javascript
function safeHttpUrl(input) {
  try {
    const url = new URL(input, location.origin);
    if (url.protocol !== "https:" && url.protocol !== "http:") {
      return null;
    }
    return url.href;
  } catch {
    return null;
  }
}

const target = safeHttpUrl(userProvidedUrl);
const link = document.querySelector("#external-link");

if (target) {
  link.href = target;
  link.textContent = "Open link";
} else {
  link.removeAttribute("href");
  link.textContent = "Invalid link";
}
```

In a real application, you may need to allowlist hosts, block URLs pointing to internal networks, or allow only relative URLs. `new URL` helps parse and normalize; an allowlist decides which destinations are permitted.

Schemes like `javascript:` must not be allowed as ordinary link targets. `data:` can also create active content and should not be accepted generally. Do not rely on simple string checks like `startsWith("https")` without parsing the URL first; crafted strings can bypass weak checks.

### 6.4 A URL inside an HTML attribute is a nested context

When generating:

```html
<a href="URL_FROM_USER">Open</a>
```

two steps are required:

1. Parse/validate the URL and scheme against policy.
2. Encode the approved URL for the HTML attribute context, or assign it via the DOM property `link.href`.

Do not reverse the order by only HTML-encoding the URL and assuming the destination is safe.

## 7. JavaScript context: avoid interpolating data into code

Inserting data into inline JavaScript is one of the hardest contexts to handle properly:

```html
<script>
  const displayName = "USER_DATA";
</script>
```

If you only escape quotes without considering both HTML parser and JavaScript parser rules, a string can break out of the string literal or the script tag. In particular, the HTML parser recognizes the closing sequence `</script>` even when it appears inside a JavaScript string literal. Therefore, simply calling `JSON.stringify` and concatenating directly into an inline script is not necessarily safe.

### 7.1 Prefer not putting data into JavaScript source

The best approach is to load data via a JSON endpoint or place data into the DOM using an appropriate mechanism, then have an external script read it:

```html
<p id="welcome" data-display-name="Lan"></p>
<script src="/assets/profile.js" defer></script>
```

Script:

```javascript
const welcome = document.querySelector("#welcome");
const displayName = welcome.dataset.displayName;
welcome.textContent = "Hello " + displayName;
```

In a server-side template, the value of `data-display-name` must still be properly encoded for the HTML attribute context.

### 7.2 Receiving JSON data from an API

```javascript
const response = await fetch("/api/profile");
if (!response.ok) throw new Error("Failed to load profile");

const profile = await response.json();
document.querySelector("#name").textContent = profile.displayName;
```

A JSON response should have an appropriate content type such as `application/json`. Once the data has been parsed into an object, it still needs to be handled safely according to the display context. JSON does not automatically become safe HTML.

### 7.3 If embedding JSON in HTML is unavoidable

Some applications render initial bootstrap data into the page. The safe approach requires using a serializer designed for the **HTML script-data context**, not just a standard JSON serializer. The serializer must handle characters that can terminate the script element, such as escaping the less-than sign to `\u003c` so that `</script>` is not recognized as a closing tag by the HTML parser.

Conceptual example of safe output:

```html
<script type="application/json" id="bootstrap-data">
{"displayName":"Lan \u003c/script\u003e"}
</script>
```

Then read the text and parse the JSON:

```javascript
const raw = document.querySelector("#bootstrap-data").textContent;
const bootstrapData = JSON.parse(raw);
```

In practice, use a serializer/template engine that is clearly documented for this context. Do not write your own JSON/HTML escape function based on a few replacements, and do not place the result into an executable inline script.

## 8. CSS context: do not concatenate data into stylesheets

CSS has its own parser and syntax. Untrusted data concatenated into CSS can alter declarations, selectors, or resource-loading URLs. Therefore, avoid:

```html
<div style="background: USER_VALUE">Content</div>
```

or:

```javascript
// Do not pass untrusted strings into CSS text.
element.style.cssText = userControlledCss;
```

### 8.1 Use CSSOM and value allowlists

If you only need to set a property with constrained values:

```javascript
const allowedColors = new Set(["blue", "green", "gray"]);
const requestedColor = userPreference;

const color = allowedColors.has(requestedColor)
  ? requestedColor
  : "gray";

element.style.color = color;
```

For numeric values, parse and clamp the range:

```javascript
const requestedSize = Number(userPreference);
const fontSize = Number.isFinite(requestedSize)
  ? Math.min(24, Math.max(12, requestedSize))
  : 16;

element.style.fontSize = fontSize + "px";
```

`element.style.color` and specific CSSOM properties are better suited than assigning the entire `cssText`. Still, per-property validation is required; do not pass arbitrary strings into properties that can accept URLs or complex syntax.

### 8.2 CSS.escape is not a CSS value sanitizer

`CSS.escape()` is useful for escaping a string used as a **CSS identifier** in a selector:

```javascript
const id = userProvidedId;
const element = document.querySelector("#" + CSS.escape(id));
```

It is not a general-purpose encoder for all CSS property values, URLs, or entire stylesheets. Distinguish selector identifiers from CSS declaration values.

## 9. DOM-based output and sinks to control

In client-side applications, data can flow from URLs, storage, `postMessage`, or APIs into the DOM. Vulnerabilities occur when untrusted data enters a **DOM sink** capable of parsing or executing it.

### 9.1 Common safe sinks

| API | Typical safe usage | Notes |
| --- | --- | --- |
| `textContent` | Display text. | Does not parse the string as HTML. |
| `createTextNode()` | Create a text node. | Suitable for text content. |
| `value` | Set input/textarea value. | Validate business logic separately. |
| `setAttribute()` | Set data attributes such as `title` or `aria-label`. | Avoid `on*`, `srcdoc`; URL/style require separate validation. |
| `addEventListener()` | Attach a controlled code callback. | Do not construct handlers from strings. |
| Specific CSSOM properties | Set validated CSS values. | Avoid `cssText` with arbitrary data. |

### 9.2 Dangerous sinks

- `innerHTML`, `outerHTML`, `insertAdjacentHTML`.
- `document.write()` and `document.writeln()`.
- `eval()`, `Function()`, and APIs that execute strings as code.
- `setTimeout("...")` or `setInterval("...")` with a string.
- Event-handler attributes such as `onclick`, `onerror`.
- `iframe.srcdoc` with untrusted HTML.
- `element.style.cssText` or stylesheet string concatenation.

Not every use of these sinks creates a vulnerability, but they require strict control over input data and context. If you only need to display text, choose a safe sink so you do not have to manage HTML parsing yourself.

### 9.3 Example of DOM XSS from URL fragment

The URL fragment is not sent to the server in normal HTTP requests, but JavaScript can read it:

```javascript
const fragment = location.hash.slice(1);

// Unsafe: parses the fragment as HTML.
// document.querySelector("#preview").innerHTML = fragment;

// Safer when only displaying text:
document.querySelector("#preview").textContent = fragment;
```

Do not assume data from `location.hash`, `localStorage`, `sessionStorage`, `postMessage`, or internal APIs is trustworthy. All of them can be influenced by user input or external sources.

## 10. Template engines and auto-escaping

Modern template engines typically support automatic variable escaping when rendering into HTML text or attribute contexts. Conceptual example:

```text
<p>{{ user.displayName }}</p>
```

When auto-escaping is enabled in the engine, variables are encoded appropriately before being inserted into HTML. However, behavior depends on the engine and template type:

- Some engines only auto-escape in HTML contexts.
- Certain syntax such as `{{{value}}}` or `|safe` can disable escaping.
- Templates in JavaScript, CSS, or URLs may require dedicated mechanisms.
- Manually concatenated template strings on the frontend do not automatically provide auto-escaping.

Do not mark user data as "safe HTML" just to make the UI render as desired. Escaping bypasses such as `raw`, `safe`, triple braces, or equivalents must be restricted to content processed by a trusted sanitizer.

### 10.1 One data source, multiple output contexts

The same display name value may be displayed in multiple places:

- HTML text on the profile page.
- A `title` attribute in a tooltip.
- A search URL query parameter.
- A JSON response for the frontend.

Do not store an "already HTML-encoded" version in the database to reuse across all locations. Store business data in its canonical form, then encode it at the output point according to the exact context. This avoids double encoding and allows the same data to be used safely across multiple formats.

## 11. Nested contexts and order of processing

A value may pass through multiple parsers. When that happens, each layer must be handled in the proper order.

### 11.1 URL inside an HTML attribute

Example:

```html
<a href="USER_URL">Open</a>
```

Workflow:

1. Parse the URL using a standard API.
2. Check scheme, host, and port against the allowlist/business rules.
3. Build the final URL.
4. Encode for the HTML attribute context or assign via the DOM property.

Do not reverse the order by only HTML-encoding the URL and assuming the destination is safe.

### 11.2 JavaScript data inside HTML

Placing a string into inline JavaScript subjects it to both the HTML parser and the JavaScript parser. An escape function for JavaScript strings does not necessarily prevent the HTML parser from closing the script tag. Therefore, the best option is not to embed data directly into executable scripts; use an external script, a JSON endpoint, or attribute-encoded DOM data.

If embedding JSON is mandatory, use a serializer dedicated to the HTML script-data context that handles the less-than sign / script-closing sequence; then read via `textContent` and `JSON.parse`. Do not construct JSON by string concatenation.

### 11.3 URL component in query and attribute

When building a URL with a query:

```javascript
const url = new URL("/search", location.origin);
url.searchParams.set("q", userSearchText);

const link = document.querySelector("#search-link");
link.href = url.href;
```

The URL API handles the query component. If rendering the URL into raw HTML source manually, the result must still be encoded for the attribute. If assigning via the DOM `href` property, the browser handles setting the property; the application must still validate the scheme/destination beforehand.

## 12. HTML sanitization for rich text content

If a product allows users to format content, such as articles with headings, paragraphs, lists, and links, encoding all HTML will strip the formatting. Instead, use a mature allowlist-based sanitizer:

- Allow only necessary elements such as `p`, `strong`, `em`, `ul`, `ol`, `li`.
- Allow only necessary attributes, such as a validated `href`.
- Strip `on*` event handlers, scripts, iframes, or dangerous elements according to policy.
- Validate URL schemes; disallow `javascript:` in links.
- Avoid allowing arbitrary styles unless there is a clear requirement.
- Keep the sanitizer library updated to receive security patches.

Sanitization differs from output encoding: a sanitizer retains a permitted subset of HTML structure; encoding turns all markup into plain text. Do not write custom regexes to strip `<script>` strings, because XSS has many representations and complex parser contexts.

### 12.1 Inserting sanitized HTML into the DOM

When HTML is genuinely needed, the workflow is to sanitize against an allowlist before passing the result to a sink. Illustrative example:

```javascript
// sanitizeRichText must be a wrapper around a maintained
// sanitizer library with a clear allowlist configuration.
const cleanHtml = sanitizeRichText(untrustedRichText);
container.innerHTML = cleanHtml;
```

The function name above is illustrative; it is not a built-in browser function. Do not build your own sanitizer with a few replacements. If the environment supports Trusted Types, you can require HTML sinks to accept `TrustedHTML` from a controlled policy.

## 13. How do CSP and Trusted Types support output encoding?

Context-appropriate output encoding is the primary defense layer. **Content Security Policy (CSP)** and **Trusted Types** help reduce the likelihood of XSS if a bug exists elsewhere.

### 13.1 Content Security Policy

Example CSP with a nonce:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-random-per-response'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

The nonce must be randomly generated per response and attached accurately to allowed scripts. CSP helps restrict script sources and reduce the impact of certain injection bugs; it does not make using `innerHTML` with untrusted data safe.

### 13.2 Trusted Types

In browsers supporting Trusted Types, an application can require DOM XSS sinks to accept only trusted data types:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
```

When the policy is enabled, sinks like `innerHTML` can reject plain strings and require `TrustedHTML` from a registered policy. The policy must invoke a vetted sanitizer; do not create a pass-through policy that returns the input unchanged:

```javascript
// Conceptual illustration; sanitizeRichText must use a trusted sanitizer.
const htmlPolicy = trustedTypes.createPolicy("app-html", {
  createHTML(input) {
    return sanitizeRichText(input);
  }
});

container.innerHTML = htmlPolicy.createHTML(untrustedHtml);
```

Trusted Types do not sanitize data by themselves. If a policy returns the string unmodified, the application still has XSS, merely wrapped in an improperly trusted type. Restrict where policies are created, avoid a catch-all app-wide policy, and inspect every sink.

## 14. Common mistakes in output encoding

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| Using HTML encoding for a JavaScript context | The HTML parser and JS parser have different rules. | Avoid inline JS; use a suitable JSON serializer or DOM API. |
| URL-encoding the entire URL | Can encode scheme/host/path delimiters and break the URL; does not validate scheme. | Encode components, parse the URL, and allowlist destinations. |
| HTML-encoding while still allowing `javascript:` in href | Attribute encoding does not validate schemes. | Validate URL scheme/host before assigning. |
| Using `innerHTML` to display text | The browser parses data as markup. | Use `textContent`. |
| Using `setAttribute` for `onclick` | The value is interpreted as JavaScript. | Use `addEventListener` with a trusted callback. |
| Writing a custom regex sanitizer | Fails to cover full HTML syntax and parser edge cases. | Use a maintained allowlist-based sanitizer. |
| Encoding data before saving to the database | A single encoded version does not fit every output context. | Store canonical data; encode at output time. |
| Encoding multiple times | Causes double encoding and broken display. | Designate one layer responsible for encoding per context. |
| Trusting data from the database/API | The data source may originate from users or external systems. | Treat data as untrusted until properly handled at the sink. |
| Disabling auto-escaping with `safe`/`raw` | Removes the template's default protection. | Use only with sanitized HTML and a clear justification. |

## 15. Testing contextual output encoding

Testing must verify two things: data displays properly to users, and the parser does not create unintended structures or execution.

### 15.1 Test value set

In a lab application, use benign strings to test the parser:

```text
<hello>
Tom & Jerry
"double quote" and 'single quote'
</script>
javascript:alert(1)
line 1
line 2
```

These strings help detect whether:

- HTML text/attributes are terminated prematurely.
- Ampersands corrupt entities.
- Inline JavaScript can be terminated by a closing script sequence.
- URL schemes are validated.
- Newlines break structure or logic.

You do not need to run executable payloads to prove output encoding; inspecting the DOM and rendering is sufficient for many tests.

### 15.2 Testing HTML text

1. Submit the string `<hello>` into a name field.
2. Render it into an element using `textContent` or template auto-escaping.
3. Observe the page: the string must be displayed literally.
4. Inspect Elements: no new `hello` element may be created from the data.

### 15.3 Testing attributes

1. Include double quotes, single quotes, and `<` characters in test values.
2. Render into quoted `title` or `value` attributes.
3. Verify the data does not create extra attributes or alter element structure.
4. Separately test URL attributes with disallowed schemes and confirm they are rejected.

### 15.4 Testing DOM sinks

Look for data-receiving points:

- `innerHTML`, `outerHTML`, `insertAdjacentHTML`.
- `document.write`.
- `eval`, `Function`, string-accepting timers.
- `setAttribute("on...")`.
- `srcdoc`, `style.cssText`.

For each sink, trace the data source and verify whether a sanitizer/Trusted Types or a safe API replacement is in place. A source-to-sink review is more useful than simply searching for the string `innerHTML` because some sinks are called indirectly through frameworks or libraries.

### 15.5 Automated regression testing

You can write tests verifying that data is rendered as text:

```javascript
const payload = "<hello>&\"'";
renderDisplayName(payload);

const output = document.querySelector("#display-name");
console.assert(output.textContent === payload);
console.assert(output.querySelector("hello") === null);
```

For rich text sanitizers, test against the allowlist:

- Allowed elements remain intact.
- Event handlers are stripped.
- Dangerous URL schemes are stripped or attributes removed.
- Text content is preserved.
- The regression corpus is re-run whenever upgrading the sanitizer version.

## 16. Implementation checklist

- [ ] Identify the specific context at every data rendering point.
- [ ] Use template auto-escaping or safe DOM APIs for text.
- [ ] Quote all HTML attributes and do not accept arbitrary attribute names.
- [ ] Parse URLs, validate scheme/host, and encode individual components.
- [ ] Do not interpolate untrusted data into JavaScript source or CSS source.
- [ ] Do not use event-handler attributes; use `addEventListener`.
- [ ] Avoid DOM XSS sinks or protect them with a sanitizer/Trusted Types.
- [ ] Sanitize rich text using a maintained library and minimal allowlist.
- [ ] Do not mark unsanitized data as safe/raw.
- [ ] Store canonical data, output-encode at render time, and avoid double encoding.
- [ ] Deploy CSP as defense in depth.
- [ ] Test text, attribute, URL, script-data, and DOM sinks.
- [ ] Check data arriving from databases, APIs, URLs, storage, and `postMessage`.

## 17. Self-check questions

1. Why does HTML entity encoding not protect a JavaScript string context?
2. What steps does data in `href` require beyond HTML attribute encoding?
3. Why is `textContent` safer than `innerHTML` when only displaying text?
4. Why is standard `JSON.stringify` not enough if concatenated directly into an inline `<script>`?
5. Is `CSS.escape()` meant for selector identifiers or all CSS values?
6. When is output encoding appropriate, and when is HTML sanitization needed?
7. Why should you not store HTML-encoded data in the database?
8. Do Trusted Types sanitize strings automatically? What must a policy creating `TrustedHTML` do?
9. Under what circumstances can a template engine with auto-escaping still introduce XSS?
10. Why do CORS, SOP, and CSP not replace contextual output encoding?

## 18. Summary

**Contextual output encoding** keeps untrusted data as data when inserted into HTML, attributes, URLs, JavaScript, or CSS. Each context has its own parser, so you must select an encoder or API matching the exact position; do not use HTML encoding as a universal solution. For text, prefer `textContent` and template auto-escaping. For URLs, parse/validate schemes and destinations, encode components, and properly handle the HTML attribute context. For JavaScript and CSS, avoid interpolating data into source; use JSON/DOM/CSSOM APIs and allowlists.

When rich text is required, use a maintained allowlist-based sanitizer. CSP and Trusted Types are complementary defense layers, not replacements for proper encoding and sanitization. Store data in canonical form, encode at output time, inspect source-to-sink paths, and verify with DOM/DevTools and regression tests. This is the foundation for reducing XSS and preserving the security boundary of the application origin.
