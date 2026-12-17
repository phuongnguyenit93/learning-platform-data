# Context-sensitive output encoding

## Objectives and scope

Cross-site scripting (XSS) occurs when a browser interprets untrusted data as HTML, JavaScript, or a construct capable of executing or modifying the page. A value may be valid for business rules yet still contain characters that carry syntactic meaning in the rendering location. For example, a display name might contain `<`, quotes, or a string resembling an HTML tag; if concatenated directly into markup, the browser may interpret it as an element or attribute.

Context-sensitive output encoding transforms data into a safe representation for the exact syntactic position where it is inserted. The same string requires different handling when placed inside an HTML text node, HTML attribute, URL component, JavaScript, CSS, or JSON. There is no single `escape()` function suitable for every context.

This lesson belongs to the **Cross-site scripting** chapter of the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** domain. This domain guides the design of controls for untrusted data entering and leaving an application, distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, or JSON contexts. The focus here is choosing the right encoder or safe API at each sink so the browser continues treating data as data rather than syntax.

Core principles:

- Encode at the output point, immediately before placing the value into the sink.
- Identify the exact parser/context handling that location; HTML text, attributes, URLs, JavaScript, and CSS have different grammars.
- Prefer DOM APIs and template engines with context-appropriate auto-escaping over manual string concatenation of markup or source code.
- If a value sits inside nested contexts, handle each layer in the proper order—for example, URL component first, HTML attribute second.
- Do not store business data pre-HTML-escaped for reuse across all locations.

## 1. Why encoding must depend on context

The browser does not treat all output as plain text. It may parse HTML, and then parse URLs, JavaScript, CSS, or SVG according to separate rules. Characters that are special in one context may be harmless in another.

Example with the same value `A&B`:

| Usage location | Appropriate representation | Reason |
| --- | --- | --- |
| HTML text | `A&amp;B` in HTML source, or assigned via `textContent` | `&` has special meaning in HTML character references. |
| Query parameter | `A%26B` or serialized automatically by the `URL` API | `&` separates query parameters. |
| JSON string | Valid string produced by a JSON serializer | JSON has its own escaping rules. |
| SQL value | Parameterized query | SQL parsers have their own grammar; never use HTML encoding. |
| Log field | Structured logger with control-character handling | Log records have their own boundaries; HTML entities do not protect logs. |

Encoding for the wrong context can corrupt content or fail to prevent XSS. For instance, HTML-escaping a string before placing it into a JavaScript string does not guarantee safety for the JavaScript parser. Likewise, percent-encoding a URL does not prove that its scheme or host is trustworthy.

### 1.1. Identify the sink before choosing an encoder

Before rendering, trace the data flow and answer:

1. Is the data placed into HTML text, an attribute, a URL, a script, a style, SVG, or a DOM API?
2. Is the value nested inside another context, such as a URL inside an `href` attribute?
3. Does the template engine/framework already encode automatically at that position?
4. Is the value rich text permitted to contain HTML, or is it plain text?
5. After encoding, does any layer decode or reinterpret the data?

Do not select an encoder based on the field name or data source. A `description` field may be rendered as HTML text on one page, placed in a query parameter on another, and serialized into JSON in an API. The sink dictates how to encode.

### 1.2. Validation, sanitization, and encoding serve different roles

| Technique | Purpose | Example |
| --- | --- | --- |
| Input validation | Accept values matching schema, type, and business rules | Well-formed ID, status within enum. |
| Canonicalization | Normalize equivalent representations before comparison | Normalize Unicode or parse URLs per standard rules. |
| Sanitization | Retain an allowed subset of structure when the product intentionally supports structured content | Allowlist HTML sanitizer for rich text. |
| Output encoding | Keep data in data form within the target sink's grammar | HTML-escape when rendering text; encode URL components. |

Validation does not replace output encoding. A product name with valid length and valid Unicode can still contain `<` or quotes. Sanitization is likewise not a general-purpose encoder; use it only when intentionally permitting a structure such as HTML.

## 2. HTML text nodes

An HTML text node is text positioned between tags, for example:

```html
<p>Displayed value goes here</p>
```

When manually generating HTML source, the minimum characters that must be encoded include `&`, `<`, and `>`. Standard HTML encoders typically also handle quotes per library policy. Using a template engine with auto-escaping or a DOM API such as `textContent` is safer and easier to maintain.

### 2.1. Using `textContent`

```js
const message = document.createElement("p");
message.textContent = userSuppliedMessage;
container.append(message);
```

`textContent` creates text content. The browser does not parse the string as HTML tags. If the user enters `<img src=x onerror=...>`, that string is rendered as text instead of creating an image element.

This is generally the best choice when displaying plain text in client-side code. Do not switch to `innerHTML` solely to render punctuation or entities.

### 2.2. Using template engine auto-escaping

```html
<p>{{ displayName }}</p>
```

This example assumes the template engine's `{{ ... }}` syntax has HTML auto-escaping enabled. Values must be passed as data, and the engine encodes at render time. Verify the engine configuration, template type, and raw syntax; not all template engines or all interpolation syntaxes auto-escape.

If you encode manually before passing data into an auto-escaping template, the data may be double-encoded. Choose a single layer responsible for HTML encoding and keep business data unencoded.

## 3. HTML attribute context

Attributes have their own syntax. Values should be enclosed in quotes and encoded appropriately for the HTML attribute context. Attribute names must be fixed and controlled by the application.

Example using DOM API:

```js
const input = document.createElement("input");
input.setAttribute("value", userSuppliedName);
```

Template example:

```html
<input type="text" value="{{ displayName }}">
```

The template engine must perform attribute encoding. Do not concatenate input into markup and do not let data determine attribute names.

### 3.1. Do not place data into event handler attributes

Avoid locations such as:

```html
<button onclick="...">
<img onerror="...">
```

These are JavaScript execution contexts nested inside HTML attributes. Plain HTML attribute encoding is not a safe way to embed a JavaScript expression. Use event listeners in static code:

```js
button.addEventListener("click", () => {
  submitForm();
});
```

If values must be passed to a handler, keep them in an object or DOM property/data field and read them from static code. Do not construct source code from input.

### 3.2. Attribute names and markup structure must be fixed

Do not use input as an attribute name, tag name, or markup fragment. For example, `setAttribute(attributeName, value)` is safe only when `attributeName` is selected from an appropriate allowlist; a name like `onclick` has executable semantics. Better yet, map client choices to a fixed set of attribute names and permit only attributes that are truly needed.

HTML attribute encoding protects the value inside the chosen attribute. It does not turn a dangerous attribute into a safe one, nor does it validate a URL in `href` or `src`.

## 4. URLs in HTML and URL components

URLs commonly appear in `href`, `src`, `action`, or navigation properties. Two grammar layers must be handled:

1. URL parser: scheme, host, port, path, query, and fragment must be structurally valid; navigation targets must obey the application's allowlist.
2. HTML parser: if a URL is placed inside an HTML attribute, the entire attribute value must be encoded for the HTML attribute context.

Example:

```js
const url = new URL("/search", "https://app.example");
url.searchParams.set("q", userSearchTerm);
const href = url.toString();
link.setAttribute("href", href);
```

The `URL` API handles the query component; the DOM API sets the attribute value. If using a template, the template engine must still HTML-escape `href` as an attribute. These are two steps protecting two different contexts, not repeating the same encoder.

### 4.1. Validate scheme and host

Percent encoding or HTML attribute encoding does not prevent open redirects or `javascript:` URLs. If a user can supply a URL:

- Parse using a standard URL library.
- Allow only required schemes, usually `https` (and `http` if business rules genuinely require it).
- For redirects or links to internal systems, check `hostname`/`origin`/`port` against an exact allowlist.
- Prefer internal destination codes mapped to server-managed URLs over accepting arbitrary absolute URLs.
- Reject unparseable URLs, unusual userinfo, or unsupported components.

Do not use simple hostname suffix checks such as `endsWith("example.com")` because they can accept `attackerexample.com`. Compare parsed hostnames using domain/subdomain rules with clear boundaries.

### 4.2. Encode each URL component

Query values and path segments must be encoded at the component level. Use `URLSearchParams` for queries; use a URL builder or `encodeURIComponent()` for a path segment when appropriate. Do not encode an entire URL with a component encoder because it breaks structural delimiters.

Do not pre-encode a query value before passing it to `URLSearchParams.set()`. That API takes raw values and serializes them itself; pre-encoding can cause `%` signs to be encoded a second time.

## 5. JavaScript context

JavaScript has its own grammar and can execute code. The safest principle is not to embed untrusted data directly into JavaScript source.

### 5.1. Avoid concatenating input into scripts

Do not build inline scripts with string concatenation or template literals containing input:

```js
// Unsafe: data becomes part of the JavaScript source.
const script = "showMessage('" + userInput + "')";
```

Quotes, backslashes, newlines, comment markers, and sequences that can terminate the script element make manual escaping error-prone. The HTML parser can also recognize `</script>` before the JavaScript parser processes the content.

Prefer passing data through a separate JSON endpoint and calling functions from static code:

```js
const response = await fetch("/api/page-data");
const pageData = await response.json();
showMessage(pageData.message);
```

When placing `pageData.message` onto the page, use `textContent` or template auto-escaping. JSON parsing does not make a value safe for `innerHTML`.

### 5.2. If data must be embedded in a script

If the architecture requires bootstrapping data in HTML, use a serializer dedicated to the JavaScript/HTML script context. A common pattern is serializing an object to JSON and then escaping `<` as `\u003C` (optionally also escaping `>`, `&`, U+2028, and U+2029 using a vetted helper). This ensures `</script>` never appears literally in the HTML source.

Do not simply call `JSON.stringify()` and insert the result directly into `<script>`. A JSON serializer guarantees JSON syntax, but the HTML parser can still terminate the script element when it encounters an end tag. Even with `<script type="application/json">`, the content still sits inside a script element and also requires script-safe serialization.

The client should read the data block via `textContent` and parse it with `JSON.parse()`. Do not take that content and pass it into `innerHTML` or compile it as JavaScript.

### 5.3. JavaScript strings and JSON are not the same context

JSON string escaping and JavaScript source escaping share similarities, but should not automatically be treated as interchangeable in every position. JSON serialization fits transmitting data under a JSON contract; script-safe JSON serialization requires extra handling so the HTML parser does not recognize a closing script tag. For JavaScript source, prefer eliminating data embedding rather than writing a custom encoder.

Do not place data into inline event handlers, `eval`, `Function`, `setTimeout(string)`, or `setInterval(string)`. Use callbacks/function references written in code and pass values as arguments.

## 6. CSS context

CSS is also a language with its own syntax. Untrusted data placed into selectors, properties, CSS URLs, or style blocks can alter styling and in some environments cause unintended behavior.

Prefer not placing input directly into CSS source:

- Map UI choices to fixed classes or an allowlisted enum.
- Use DOM style properties for values validated by specific type and range, such as pixel numbers within a reasonable bound.
- Do not concatenate input into selectors, property names, `style` attributes, or `<style>` blocks.
- Do not let client data control `url(...)` in CSS.

Example:

```js
const allowedSizes = new Set(["small", "medium", "large"]);
const requestedSize = formData.size;

if (!allowedSizes.has(requestedSize)) {
  throw new Error("Unsupported size");
}

panel.classList.add(`panel-${requestedSize}`);
```

Here input merely selects a class already defined by the application. No CSS source is built from arbitrary strings.

CSS escaping is not a general solution for HTML, JavaScript, or URLs. Unless there is a genuine requirement to generate dynamic CSS, avoid inserting data into CSS grammar altogether.

## 7. SVG, MathML, and special contexts

SVG embedded in HTML can contain elements, attributes, and URL references; certain constructs can trigger scripts or load resources depending on the environment and embedding method. Do not treat SVG as a harmless image simply because the file ends in `.svg`.

If user-uploaded SVGs must be displayed:

- Prefer rasterizing or serving as a file download with appropriate media type and headers if SVG interactivity is not required.
- If SVG must be inlined, use a dedicated, maintained sanitizer with element/attribute/URL allowlists and verify its configuration.
- Do not concatenate SVG source directly into HTML or assign it to `innerHTML`.
- Strip scripts, event handlers, external resources, and unnecessary constructs per policy.

MathML and other namespaced markup types also require parsers/sanitizers that understand the format properly. An HTML text encoder is not a sanitizer for SVG/MathML; a general HTML sanitizer may also be insufficient if its configuration does not support those namespaces.

## 8. JSON and safe DOM APIs

A JSON serializer produces valid JSON text. When the server returns standalone JSON, declare `Content-Type: application/json`, serialize through the framework, and have the client call `response.json()`. Do not HTML-escape the entire JSON before serialization.

On the client, choose APIs according to intent:

| Purpose | Appropriate API | Avoid |
| --- | --- | --- |
| Display text | `textContent`, `createTextNode` | `innerHTML` with untrusted strings. |
| Set fixed attribute | `setAttribute()` with code-selected attribute name and validated value | Concatenating HTML strings or client-chosen attribute names. |
| Build link | `URL`/`URLSearchParams`, validate scheme/host, then `setAttribute` | Manual query assembly or trusting client-supplied URLs. |
| Create element | `createElement()` then assign safe properties | Parsing input strings into markup. |
| Handle events | `addEventListener()` with function references | Inline handlers and code strings. |
| Return JSON | JSON serializer and accurate media type | String-concatenated JSON or returning JSON as `text/html`. |

Not every DOM API is inherently safe for every attribute. For example, `setAttribute("href", value)` still requires checking the URL scheme/host; `setAttribute("onclick", value)` still creates an event handler attribute and should not be used. Use fixed attribute names, the right API, and additional validation according to semantics.

## 9. Sanitization for rich text

If a product allows users to author rich text posts containing certain HTML tags, output-encoding the entire content displays markup as text and breaks the feature. In that case, sanitization using a dedicated library—not custom regex—is required.

A sanitizer policy should clearly specify:

- Permitted elements, such as a limited set like `p`, `strong`, `em`, `ul`, `li`.
- Permitted attributes, typically stripping event handlers and unnecessary attributes.
- Permitted URL schemes in `href`/`src`; reject dangerous schemes and inappropriate targets.
- Handling of SVG, MathML, namespaces, CSS, and embedded content; strip by default if unnecessary.
- Library version, policy, and re-sanitization procedure when updating due to disclosed vulnerabilities.

Sanitization and output encoding solve two different goals. After sanitization, HTML content is rendered through an API intended for rich text. If the same content is used as text in email, JSON, or logs, it must be encoded for those respective sinks.

Do not append unsanitized data to a string already marked safe. Do not treat a `SafeHtml` value as safe in URL, JavaScript, or CSS contexts.

## 10. Template engines and auto-escaping responsibilities

Template engines with auto-escaping help reduce mistakes when placing data into HTML text or attributes. However, verify:

- Is auto-escaping enabled for the right template type and loader?
- Which interpolation syntaxes auto-escape, and which bypass escaping such as raw/triple braces/safe filters?
- Does the engine perform context-aware escaping or use only a single generic HTML encoder?
- Are URLs inside attributes validated separately for scheme/host?
- Is data ever placed directly into JavaScript/CSS source contexts?

HTML template example:

```html
<p>{{ displayName }}</p>
<a href="{{ profileUrl }}">Profile</a>
```

Auto-escaping can protect HTML text and attribute syntax, yet `profileUrl` must still be parsed and validated for scheme/host. A template engine cannot deduce whether a URL is valid per business rules or allowed for navigation.

Do not escape manually before passing data into an auto-escaping template. Keep business values unencoded; let exactly one layer own HTML output encoding. For raw HTML, only pass rich text data that has gone through an appropriate sanitizer.

## 11. Sinks not protected by HTML encoding

XSS is the focus of this lesson, yet data frequently continues to other sinks. Never use an HTML encoder in place of sink-specific mechanisms:

| Sink | Control |
| --- | --- |
| SQL | Prepared statements/parameterized queries; allowlist identifiers if needed |
| Shell/process | Avoid shells; use process APIs passing executable and arguments separately |
| Log | Structured logging, escape control characters, and redact secrets |
| HTTP response header | Header-setting APIs, validate values, and reject unauthorized CR/LF |
| File path | Path APIs, canonicalize, and verify residence within the allowed root directory |

For instance, an HTML-escaped string is still unsafe to concatenate into SQL or a shell command. Output encoding is always tied to a specific grammar; whenever the sink changes, re-evaluate how the data is handled.

## 12. CSP and Trusted Types as defense-in-depth layers

Content Security Policy (CSP) can restrict which scripts are allowed to run. A strict policy with proper nonces or hashes reduces the impact of certain injection bugs. However, CSP does not replace output encoding: malicious markup can still alter the DOM, and policies may be overly broad or contain exceptions.

Trusted Types can help govern DOM injection sinks like `innerHTML` by requiring values to be created through a defined policy. This is a useful control in supported applications, but the policy producing `TrustedHTML` must still sanitize/validate properly; do not blindly convert every string into a trusted type.

Applying these layers:

- Enable CSP tailored to the application architecture; prefer nonces/hashes and avoid `unsafe-inline` where possible.
- Tighten `script-src`, `object-src`, `base-uri`, and related directives to actual needs.
- Deploy Trusted Types in supported browsers/frameworks; inventory sinks before enforcing.
- Monitor reports and fix violations; do not add broad allowlists just to silence warnings.
- Retain output encoding, safe DOM APIs, and sanitizers for rich text.

## 13. End-to-end data flow example

Suppose a user updates a display name and the website needs to render the name in HTML, return JSON, and build a search link:

```ts
async function updateProfile(request, response) {
  const actor = await requireAuthenticatedPrincipal(request);
  const input = validateProfileInput(request.body);
  const profile = await loadProfile(actor.userId);
  await authorize(actor, "profile:update", profile);

  // Store business value, not HTML-escaped.
  profile.displayName = input.displayName;
  await saveProfile(profile);

  const searchUrl = new URL("/search", PUBLIC_BASE_URL);
  searchUrl.searchParams.set("q", input.displayName);

  // Framework's JSON serializer handles the JSON response.
  return response.json({
    displayName: profile.displayName,
    searchUrl: searchUrl.toString()
  });
}
```

On the client:

```js
const result = await response.json();
displayNameNode.textContent = result.displayName;

const link = document.createElement("a");
link.textContent = "Search this name";
link.setAttribute("href", result.searchUrl);
container.append(link);
```

In this flow, validation and authorization happen on the server; data is stored in business form; the `URL` API encodes the query value; the JSON serializer creates the response; `textContent` renders the name; and `href` receives a URL validated against policy. If the server renders HTML directly, the template engine owns context-appropriate HTML encoding.

## 14. Testing context-sensitive output encoding

Tests must verify that the final parser interprets data as intended. Inspecting output strings by eye is insufficient; run DOM or browser tests to confirm no unintended elements, event handlers, or scripts are created.

### 14.1. Test data set

| Input | HTML text | HTML attribute | URL component |
| --- | --- | --- | --- |
| `A&B` | Displays `A&B` as text | Attribute retains value after parsing | `&` is encoded so it does not split parameters |
| `<tag>` | Displays literally, creates no element | Does not break out of attribute | `<` is percent-encoded inside component |
| `"quoted"` | Displays quotes | Does not break out of quoted attribute | Encoded per component rules |
| `</script>` | Displays as text | Creates no markup | Encoded if used as parameter value |
| `javascript:...` | Can be displayed as text | If used as a URL, must be rejected by scheme policy | Percent encoding must not be treated as URL validation |
| `&lt;` (user-entered literal) | Displays exact literal string | Not decoded automatically into `<` | Preserves exact value through round-trip |

### 14.2. Testing per sink

- HTML text: confirm inputs like `<img ...>` create text nodes, not `img` elements.
- HTML attribute: confirm quotes do not break out of attributes and attribute names remain fixed.
- URL: confirm query values round-trip, scheme/host are validated, and no double-encoding occurs.
- JavaScript: confirm input is never concatenated into source, inline handlers, or `eval`.
- CSS: confirm input creates no arbitrary selectors/properties; classes come only from allowlists.
- Rich text: confirm the sanitizer strips out-of-policy elements/attributes/schemes and the library stays updated.
- JSON: confirm the serializer returns valid JSON and the client parses and renders via safe APIs.
- Template: confirm auto-escaping is enabled and raw/safe escape hatches are used only under contract.

### 14.3. Integration testing

Test the entire flow from request to browser:

1. Submit test data through an API or form.
2. Confirm parser and validation return the correct business value.
3. Confirm the database does not store an HTML-escaped version if the field is plain text.
4. Confirm response media type and serializer are correct.
5. Open the page in a browser and inspect the DOM tree, text content, attribute values, and network navigation.
6. Verify CSP/Trusted Types reports if enabled, while confirming encoding still holds when policy does not intervene.

Do not use destructive payloads or execute real commands to test XSS. Harmless canary strings and browser automation suffice to verify context boundaries.

## 15. Common design mistakes

| Mistake | Impact | Remediation |
| --- | --- | --- |
| Using one escape function for all outputs | Wrong grammar for the encoder; can corrupt data or miss XSS. | Choose encoder/API per sink. |
| HTML-escaping before placing into JavaScript | HTML encoding does not protect JavaScript strings/source. | Do not embed input in scripts; use JSON/APIs. |
| Encoding URLs without checking scheme/host | Open redirects or dangerous URLs can remain encoding-valid. | Parse and allowlist URLs independently. |
| Concatenating input into `innerHTML` | Browser parses data as markup. | Use `textContent`, DOM APIs, or a rich-text sanitizer. |
| Assuming auto-escaping protects all contexts | Certain contexts or raw syntaxes are not protected properly. | Verify engine/contexts; avoid JS/CSS source injection. |
| Encoding before saving to database | Data becomes coupled to one sink and may double-encode elsewhere. | Store business values; encode on output. |
| Using regex to sanitize HTML | Misses complex grammar and parser edge cases. | Use a dedicated HTML sanitizer with an allowlist. |
| Letting input determine attribute names or event handlers | Can create event handlers or unintended structures. | Fixed attribute names, DOM APIs, and allowlists. |
| Using CSP instead of encoding | Policies may have exceptions; data can still corrupt the DOM. | CSP is defense in depth, not a replacement for output encoding. |
| Passing data to SQL/shell after HTML encoding | Other sinks still parse under their own grammars. | Parameterized SQL and safe process APIs. |

## 16. Review checklist

- [ ] Every output value has its target sink and parser/context clearly identified.
- [ ] HTML text uses context-appropriate auto-escaping or `textContent`/text node APIs.
- [ ] HTML attributes are quoted, attribute names are fixed, and values are properly encoded.
- [ ] Input is never placed into event handler attributes, tag names, or dynamic attribute names.
- [ ] URLs are parsed and checked for scheme/host; query/path components are encoded separately.
- [ ] JavaScript source is never constructed by concatenating input; bootstrap data uses JSON/API or script-safe serialization.
- [ ] CSS never receives arbitrary source/selectors/properties; style choices go through an enum/allowlist.
- [ ] SVG/MathML/rich text are handled with appropriate sanitizers or untrusted content is not inlined.
- [ ] Template auto-escaping is enabled and raw/safe escape hatches are controlled.
- [ ] Business data is not pre-stored HTML-escaped for reuse across multiple sinks.
- [ ] JSON serializers, SQL parameterization, process APIs, and structured loggers are used for their intended purposes.
- [ ] CSP and Trusted Types are treated as defense-in-depth layers, not replacements for validation/encoding.
- [ ] Tests exist for `<`, `>`, `&`, quotes, `</script>`, URL schemes, Unicode, and literal entity strings.
- [ ] Browser tests confirm data renders as text and creates no unintended elements/events/scripts.

## Conclusion

Context-sensitive output encoding requires choosing protections based on the exact position where data is inserted. HTML text, attributes, URL components, JavaScript, CSS, and JSON each have distinct grammars; an encoder for one context does not substitute for the encoder or API of another. Prefer DOM APIs and template auto-escaping, avoid embedding data into source code, validate URL schemes/hosts, and use a dedicated sanitizer when permitting rich text. Combining input validation, authorization, CSP/Trusted Types, and browser testing mitigates XSS while keeping user content displayed accurately.
