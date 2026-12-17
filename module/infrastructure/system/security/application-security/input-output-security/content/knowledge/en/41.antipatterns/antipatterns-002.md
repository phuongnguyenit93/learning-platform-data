# HTML-Encoding and Reusing the Same Value in JavaScript or URLs

## Goal and Scope

A common design mistake is calling an HTML-escaping function on input as soon as it is received, storing that result as the canonical value, and reusing it everywhere: HTML pages, JavaScript, URLs, JSON, or logs. This approach confuses domain data with how that data is represented in a single output context. HTML encoding only protects specific positions within HTML; it is not a universal transformation for JavaScript, URLs, or any other sink.

For example, the string `A&B` may need to be HTML-encoded as `A&amp;B` when placed in HTML text or an attribute. However, if that same string is placed into a JavaScript string, `&amp;` are literal characters in the script context and do not automatically revert to `&`. If placed into a URL query value, HTML entities do not replace percent-encoding either; the `&` character acts as a parameter separator in URLs. Conversely, URL percent-encoding does not automatically protect an HTML attribute.

This lesson belongs to the **Anti-pattern** chapter of the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** domain. This domain guides controlling untrusted data entering and leaving an application, distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, or JSON contexts. The goal is to keep domain data in a meaningful form, then generate a separate context-appropriate representation at each output sink.

Core principles:

- Do not HTML-encode input as a global cleaning step, and do not store HTML entities as domain values.
- Identify the exact context: HTML text, HTML attribute, JavaScript, URL component, JSON, CSS, log, or HTTP header.
- Data flowing into multiple sinks must be encoded/serialized independently for each sink.
- For JavaScript, prefer passing data via JSON/API or safe DOM APIs; avoid interpolating input into source code.
- For URLs, parse the URL, validate scheme/origin, and percent-encode each component; do not use HTML escaping as a substitute.
- When a URL is placed inside an HTML attribute, handle both layers: URL semantics first, then HTML attribute encoding at the outer context.
- Encode exactly once at the output boundary; avoid double encoding and avoid ad-hoc decoding to fix improperly encoded data.

## 1. Distinguishing Data from Representation

Domain data is the value the application understands in business terms, such as the display name `A&B`, the title `Summer "Story"`, or the search term `red & blue`. Representation is how that value is serialized for a specific parser/sink.

The same value can have multiple valid representations:

| Domain value | HTML text | JavaScript/JSON data | URL query component |
| --- | --- | --- | --- |
| `A&B` | `A&amp;B` | JSON string `"A&B"` | `A%26B` |
| `Tom's book` | Apostrophe can remain in HTML text | JSON string `"Tom's book"` | `Tom's%20book` or corresponding form encoding |
| `x=y&z` | `x=y&amp;z` | JSON string preserved as-is | `x%3Dy%26z` |
| `café` | UTF-8 text per response charset | JSON Unicode/UTF-8 per serializer | Percent-encoded UTF-8 bytes in component |

No single representation is safe for every column. HTML entities, JavaScript escapes, and percent-encoding solve different grammars.

### 1.1. Do Not Store HTML-Encoded Values as Canonical Data

Suppose a user enters `Tom & Jerry`. If the application stores `Tom &amp; Jerry` in the database as the domain value, other consumers reading it back may display literal entities, fail to match searches, or have to decode manually. If an HTML encoder later runs a second time, the result can become `Tom &amp;amp; Jerry`.

Proper design:

1. Parse and validate input against the schema/field policy.
2. Store the domain value in its canonical business form, not an HTML-specific representation.
3. When rendering HTML, HTML-encode for the exact context.
4. When producing JSON, use a JSON serializer.
5. When building URLs, parse the URL and encode the necessary components.
6. When writing logs or headers, use a dedicated serializer/API and policy.

Do not decode all entities before use. If the database already contains legacy HTML-encoded data, run a migration with clear knowledge of its origin and semantics; blind decoding can turn literal data into markup.

### 1.2. Encode at the Output Boundary

Output encoding should live close to where data enters the target parser. This allows developers to see the sink and choose the matching encoder. Encoding too early means the context at input time may differ from the context used later; encoding too late after concatenating into source code means the structure may already be altered.

Do not put an `escapeAll()` function in input middleware and treat all downstream values as safe. Use clearly named data types/DTOs if you need to distinguish raw domain values, sanitized rich HTML, and serialized outputs.

## 2. HTML Encoding Is Only for HTML Contexts

The HTML parser has distinct contexts, including text nodes, quoted attributes, URL-valued attributes, raw-text elements like `script`/`style`, and special structures. The encoder must match the specific position.

### 2.1. HTML Text Nodes

When displaying a string as text in HTML, characters with markup significance must be encoded, or an auto-escaping template engine must be used:

```html
<p class="profile-name">{{ displayName }}</p>
```

This template is safe when the engine truly auto-escapes HTML text and raw/unescaped output syntax is not used. In the DOM API, the straightforward approach is:

```js
const nameNode = document.querySelector("#profile-name");
nameNode.textContent = displayName;
```

`textContent` creates a text node; it does not parse the string as HTML. Do not substitute `innerHTML` for untrusted data.

### 2.2. HTML Attributes

Dynamic values in attributes must be quoted and encoded for the HTML attribute context:

```html
<input type="text" value="{{ displayName }}">
```

The template engine must perform proper attribute encoding. Avoid unquoted attributes, manual HTML string concatenation, or raw interpolation.

HTML attribute encoding still does not verify whether a URL is safe. For example, `href` is a URL-valued attribute; after constructing the URL, you must validate scheme/origin and encode URL components before the attribute encoder handles the final representation.

### 2.3. HTML Encoding Is Not HTML Sanitization

Encoding makes data display as text; sanitization preserves a product-permitted subset of markup. If an editor needs rich HTML, use a dedicated HTML parser/sanitizer with an allowlist of elements, attributes, and URL schemes. Do not HTML-encode all rich content and then decode it to render, and do not use regex to strip tags.

Sanitized HTML may only be used in the defined HTML sink/policy. It does not automatically become JavaScript-safe, URL-safe, or SQL-safe.

## 3. Why HTML-Encoding Before Passing to JavaScript Is Wrong

The HTML `script` element is parsed with raw-text behavior. Inside script content, HTML character references like `&quot;` or `&amp;` are not decoded as in normal text nodes before the JavaScript engine processes the source. Therefore, HTML entities are not JavaScript string escapes.

Anti-pattern example:

```java
String htmlEncoded = htmlEscape(userDisplayName);
String page = "<script>const displayName = '"
        + htmlEncoded + "';</script>";
```

This snippet uses one language's encoder to construct source code for another language. It can corrupt displayed data because JS receives literal `&...;` characters; at the same time, it does not guarantee that the rules of JavaScript strings, template literals, or HTML script parsing are met.

### 3.1. The Script Element Adds Another Parser Layer

Even when a string sits inside a JavaScript string literal, the HTML parser processes the `<script>` boundary before the JavaScript parser runs. A string containing a closing-script sequence can terminate the raw-text element before the JavaScript parser interprets the quotes as the developer intended. Hence, JavaScript string escaping alone is insufficient for arbitrary inline script embedding.

The safest rule is not to embed untrusted data into JavaScript source. Keep code static in external files and fetch data via an API or the DOM.

### 3.2. Wrong Example with Event Handler Attributes

An event handler such as `onclick` is an HTML attribute containing JavaScript source. The browser parses the HTML attribute and decodes character references in the attribute value before executing the handler as code. Therefore, HTML attribute encoding does not replace JavaScript context handling inside the handler.

Anti-pattern:

```java
String htmlEncoded = htmlAttributeEscape(userValue);
String markup = "<button onclick=\"show('"
        + htmlEncoded + "')\">Open</button>";
```

This involves nested contexts: an HTML attribute wrapping a JavaScript handler, which in turn contains a JavaScript string. A single encoder does not solve all layers. Avoid inline event handlers; use static button markup and `addEventListener()` in a JavaScript file.

## 4. Passing Data to JavaScript Safely

### 4.1. Prefer a Dedicated API/JSON Endpoint

Static code can fetch data via a JSON endpoint:

```js
const response = await fetch("/api/profile", {
  headers: { Accept: "application/json" }
});

if (!response.ok) {
  throw new Error("profile_load_failed");
}

const profile = await response.json();
document.querySelector("#profile-name").textContent = profile.displayName;
```

The server uses a JSON serializer to produce the response. The client parses JSON into data, then inserts values into the DOM using safe APIs. If the data flows into another sink, sink-specific controls must still be applied.

### 4.2. Bootstrap Data in HTML

Sometimes an application needs to embed a small amount of bootstrap data in the page. Prefer a framework serializer with a script-context-safe mode. If using `<script type="application/json">`, remember that the content still resides inside an HTML script element and a `</script>` sequence can affect the HTML parser before the JSON parser runs.

Requirements for the serializer:

- Serialize using a JSON library; do not concatenate JSON strings manually.
- Escape `<` to a Unicode escape such as `\u003C` so data cannot form a literal closing-script sequence in HTML source.
- Handle special characters as required by the framework/browser, including U+2028/U+2029 if needed by the serializer/runtime.
- Do not place raw user input into JavaScript source or expressions.
- Parse data using `JSON.parse()` or the framework mechanism, then validate the schema.

Structure example:

```html
<script id="bootstrap-data" type="application/json">
{"displayName":"...JSON_SAFE_SERIALIZER_OUTPUT..."}
</script>
<script src="/assets/app.js" defer></script>
```

```js
const node = document.getElementById("bootstrap-data");
const bootstrap = JSON.parse(node.textContent);
renderProfile(bootstrap);
```

The placeholder in the example must be produced by a serializer that handles script-element termination as described, not plain `JSON.stringify()` pasted arbitrarily into HTML. If the framework provides a dedicated API to serialize bootstrap state safely, prefer that API.

### 4.3. Avoid Dynamic Code Generation

Do not pass data into `eval()`, `new Function()`, string timers, or template sources. JSON parsing is not code execution; use `JSON.parse()` for JSON and run schema validation after parsing.

Do not use HTML entities to escape JavaScript strings. If an exceptional case forces you to emit a JavaScript literal, use a serializer/encoder built specifically for JavaScript context and still control the outer HTML script context. Such cases require careful review; never hand-roll an encoder using string replacement.

## 5. Why HTML-Encoding Before Passing to a URL Is Wrong

A URL has a distinct structure: scheme, authority, host, port, path, query, and fragment. Query parameter values may contain characters like `&`, `=`, `#`, `?`, or `%` that carry structural meaning. HTML entity encoding only serves the HTML parser; it does not encode URL components.

Example:

- Domain search value: `red & blue`.
- If placed raw into the query: `?q=red & blue`, the `&` can be interpreted as a parameter separator.
- HTML-encoding it to `red &amp; blue` and concatenating into a URL does not solve query semantics; when the browser parses an HTML attribute, the entity can be decoded back to `&` before the URL is used.
- The right approach is to encode the query component value, such as `red%20%26%20blue` or the corresponding form encoding, and then serialize the URL.

### 5.1. Encode Components, Not the Whole URL Arbitrarily

JavaScript example:

```js
const url = new URL("/search", window.location.origin);
url.searchParams.set("q", searchTerm);
url.searchParams.set("page", String(pageNumber));

window.location.assign(url);
```

`URLSearchParams` handles query components according to form URL encoding rules. Do not manually concatenate `?q=` with raw input. If dynamic path segments are needed, encode each segment using the appropriate API; do not encode the entire URL because doing so breaks separators like `/`, `?`, and `&`.

### 5.2. HTML Attribute Is the Outer Layer

Once a URL is properly constructed and placed into `href`, the output must still be safe in the HTML attribute context:

```html
<a href="{{ validatedUrl }}">Open results</a>
```

The template engine must attribute-encode the final URL value. Conceptual order:

1. Parse/validate the URL against policy.
2. Encode each path/query component with a URL API.
3. Serialize the complete URL.
4. If inserting into HTML, HTML-attribute-encode the serialized URL.

Do not skip URL validation just because the template engine HTML-escapes attributes. A `javascript:` URL can still be syntactically valid as an HTML attribute value while violating application policy.

### 5.3. Validate Scheme and Destination

Percent-encoding does not verify that a destination is trustworthy. For redirects or links:

- Parse the URL with a standard library.
- Allowlist the scheme, typically only `https` or relative URLs as needed.
- Check origin/host/port if navigation is restricted within the system.
- Handle protocol-relative URLs, userinfo, redirect chains, and hostname canonicalization per policy.
- Disallow `javascript:`, `data:`, or other schemes unless explicitly required and risk-assessed.
- Do not use client-supplied URLs as server-side fetch targets without SSRF controls.

Neither HTML-encoding nor percent-encoding replaces a destination allowlist.

## 6. Nested Contexts Must Be Handled in Order

Output can sit inside multiple grammars at once. For example, a URL placed in an HTML attribute; a JavaScript handler inside an HTML attribute; JSON bootstrap inside a script element. Handle inner semantics first, then outer syntax.

| Sink example | Inner layer | Outer layer |
| --- | --- | --- |
| URL in `href` | URL parsing, scheme/origin validation, component encoding | HTML attribute encoding |
| JSON bootstrap in script element | JSON serialization safe for script elements | HTML raw-text/script-element constraints |
| JavaScript handler in attribute | JavaScript code/string context | HTML attribute parsing/encoding |
| CSS value in style attribute | CSS value grammar/allowlist | HTML attribute encoding |

Exact ordering depends on the API/template. Do not chain multiple escape functions by guesswork; use a framework with context-aware APIs and test how the browser parses the output.

### 6.1. Example of a URL in HTML

Query values are encoded before the full URL is built; then the URL is attribute-encoded:

```js
const target = new URL("/search", "https://app.example");
target.searchParams.set("q", searchTerm);
const href = target.toString();
```

```html
<a href="{{ htmlAttributeEncode(href) }}">Search</a>
```

`htmlAttributeEncode` here illustrates the API; in practice, prefer template engine auto-escaping to avoid double encoding. The URL must still be validated against scheme/origin policy before rendering.

### 6.2. Do Not Use One Context's Output in Another Context

Do not place `htmlEncodedName` into JavaScript, `urlEncodedName` into HTML text, or `jsonEncodedName` into SQL. Variable names should clearly indicate the representation so code review catches misuse, though it is even better to generate the representation right before the sink and keep types/abstractions distinct.

## 7. Double Encoding and Decoding at the Wrong Time

Double encoding occurs when one context's output representation is encoded again as if it were raw domain data. Example:

```text
Domain value:       A&B
HTML encoding:      A&amp;B
2nd HTML encode:    A&amp;amp;B
```

The browser displays literal `A&amp;B` instead of `A&B`. This bug commonly arises when storing HTML-encoded values and then letting the template engine auto-escape them again.

### 7.1. Do Not Blindly Decode to Fix Double Encoding

Do not call `htmlUnescape()` repeatedly on every input before rendering. A literal string `&lt;` might be actual data the user wanted to store. Blind decoding can turn representations into markup or alter data meaning.

Determine the source and semantics of legacy data before migrating. If a column is known to be stored in a specific encoding, migration must be scoped, backed up, tested, and governed by clear rules; do not add ad-hoc decoding to every request.

### 7.2. Encode Exactly Once per Sink

The same domain value may be rendered in multiple places:

```text
Raw domain value
   ├── HTML template → HTML text/attribute encoder
   ├── JSON API       → JSON serializer
   ├── URL query      → URLSearchParams/component encoder
   ├── JavaScript     → data channel/JS-context serializer if truly needed
   └── Log            → structured logger + redaction/limits
```

Each branch produces an independent representation. Do not take HTML-encoded output from the HTML branch and feed it into the URL or JavaScript branch.

## 8. Validation, Canonicalization, and Encoding Do Not Replace Each Other

Encoding for the right context does not prove a value is valid in business terms; validation does not automatically make output safe either.

Example of a `redirectUrl`:

1. Parse with a URL parser.
2. Canonicalize host/port per parser semantics and policy.
3. Validate scheme and origin against an allowlist.
4. Use a URL API to build query/path components.
5. When placing in `Location`, use the framework header API and check control characters.

Example of a `displayName`: validate length/Unicode/control characters per business rules, store the domain value, then HTML-encode in the template or use `textContent`. There is no need to strip `<` from a name if it is rendered as text; the encoder ensures the browser does not treat it as markup.

### 8.1. Sanitization Only When Rich Markup Is Needed

If a field is rich HTML, output-encoding the entire string will display markup as text; to render markup, use a parser-based sanitizer with an allowlist. Do not HTML-encode and then decode to try preserving certain tags; that flow is error-prone and creates parser differentials.

Sanitized HTML must only be used in the designated HTML sink. If content is emitted into JavaScript, URLs, or CSS, handle it specifically for that context.

## 9. Java/JSP and JavaScript Examples

### 9.1. JSP/Servlet: HTML Text

```jsp
<p><c:out value="${profile.displayName}" /></p>
```

This example uses JSTL `c:out` with default HTML escaping. Verify tag/library configuration and never enable `escapeXml=false` for untrusted data. Do not reuse the escaped output as a domain value.

### 9.2. Java/JSP: URL Query

In Java, construct query parameters with a URL/form encoder matching the contract. Example illustrating form encoding for a query:

```java
String encodedQuery = URLEncoder.encode(
        searchTerm, StandardCharsets.UTF_8);
String href = "/search?q=" + encodedQuery;
```

`URLEncoder` produces an `application/x-www-form-urlencoded` representation where spaces typically become `+`; this matches query/form component semantics, not path segments or full URLs. After constructing the URL, the template engine must still HTML-attribute-encode it when rendering `href`.

### 9.3. JavaScript: DOM Text

```js
const label = document.createElement("span");
label.textContent = profile.displayName;
container.append(label);
```

Do not HTML-encode before assigning `textContent`; passing HTML-encoded `A&amp;B` to `textContent` shows literal entities to the user. Use the original validated domain value.

### 9.4. JavaScript: URL Query

```js
const url = new URL("/search", window.location.origin);
url.searchParams.set("q", profile.searchTerm);
searchLink.href = url.toString();
```

Here, the URL API handles the query component. If `searchLink` is in the DOM, assigning the property via DOM API does not replace scheme/origin validation if the URL can be absolute or user-controlled. This example constructs a fixed same-origin relative URL.

## 10. Testing the Anti-pattern

Tests must verify that data is preserved in the domain and each sink receives the proper representation.

### 10.1. Fixture Set

Use harmless values containing special characters:

| Fixture | Purpose |
| --- | --- |
| `A&B` | Distinguish HTML entities from URL query separators. |
| `Tom's book` | Check quotes in text and attributes. |
| `red & blue = green` | Check `&`/`=` in query components. |
| `café / 東京` | Check Unicode/UTF-8. |
| `literal &amp; text` | Detect double encoding and improper decoding. |
| `</script> sample` | Check script-element serialization. |
| `a?b#c% d` | Check URL component boundaries. |

Fixtures are purely test data; do not execute code or use destructive payloads.

### 10.2. Assertions for HTML

- HTML text displays the exact domain value without creating new elements.
- Attributes preserve expected values after browser parsing.
- Template auto-escaping is enabled and not bypassed by raw output.
- Rich HTML, if applicable, goes through a dedicated sanitizer and the final DOM only contains permitted elements/attributes.
- No double encoding such as `&amp;amp;` unless the literal input genuinely contained entity text.

### 10.3. Assertions for JavaScript

- Data is not concatenated into executable source.
- Inline event handlers are not generated from input.
- JSON bootstrap is generated by a script-element-safe serializer; closing-script sequences cannot terminate the element.
- `JSON.parse()` reconstructs the exact domain value.
- `textContent` displays literal data; no unintended DOM nodes appear.
- No `eval`, `new Function`, or string timers interpret data.

### 10.4. Assertions for URLs

- Query parameters round-trip to the exact domain value after URL parsing.
- `&`, `=`, `#`, `%`, spaces, and Unicode do not alter parameter structure.
- Scheme/host/origin are validated independently of percent-encoding.
- No redirects to origins outside the allowlist.
- HTML `href` attributes parse to the exact validated URL.
- No full-URL encoding that corrupts separators or double-encodes components.

### 10.5. Source and Regression Checks

- Search for generic helpers like `htmlEscapeInput`, `sanitizeAll`, `escapeForEverywhere` and inspect call sites.
- Search for places storing values with `&amp;`, `&#...;`, or output representations in the database.
- Search for raw interpolation inside `<script>`, event handlers, URLs, and HTML attributes.
- Verify the encoder is called exactly once at each sink.
- Test the same domain field rendered in at least two distinct contexts.
- Verify framework upgrades do not unexpectedly alter auto-escaping/serialization behavior.

## 11. Common Implementation Mistakes

| Mistake | Impact | Fix |
| --- | --- | --- |
| HTML-encoding input on receipt | Stores one sink's representation as domain data; distorts data. | Validate input and store the domain value. |
| Placing `&quot;`/`&#39;` into JavaScript source | HTML entities are not JavaScript escaping in script raw text. | Avoid inline source; use JSON/API or a context-appropriate serializer. |
| HTML-encoding before building a URL query | Fails to encode URL separators/components; browser may decode entities during attribute parsing. | URL parser/URLSearchParams or component encoder. |
| Percent-encoding the entire URL | Breaks scheme/path/query separators. | Encode each component individually. |
| Using URL component encoding for HTML attributes | Does not handle HTML attribute grammar. | After URL construction, attribute-encode in the outer HTML context. |
| Passing an HTML-encoded value to `innerHTML` | Prone to double encoding or parser mismatches; encoded data is not a sanitizer. | `textContent` or a sanitizer for rich HTML. |
| Using `JSON.stringify` and pasting arbitrarily into `<script>` | `</script>` can affect the HTML parser before JSON parsing. | Script-element-safe serializer or a separate API. |
| Decoding entities to fix display bugs | Can turn literal data into markup or change meaning. | Fix storage/encoding based on identified source; controlled migration. |
| Using one `safeValue` variable across all sinks | Impossible to know which context it is safe for. | Keep domain values and create per-sink representations. |
| Relying on validation instead of encoding | Valid values can still break output context syntax. | Validation and encoding are two separate controls. |

## 12. Review Checklist

- [ ] Domain values are stored in business form, not HTML/JS/URL-encoded representations.
- [ ] Every output field has a clear sink/context.
- [ ] HTML text and attributes use context-appropriate auto-escaping/encoders.
- [ ] HTML entities are never used as JavaScript string escapes.
- [ ] JavaScript data flows via JSON/API/DOM data channels; input is not concatenated into source code.
- [ ] JSON embedded in a script element uses a serializer that safely handles closing-script sequences.
- [ ] No event handler attributes or `eval`/`new Function` with input.
- [ ] URLs are parsed and scheme/origin validated; query/path components are encoded individually.
- [ ] URLs in HTML attributes are HTML-attribute-encoded after URL semantics are handled.
- [ ] Percent-encoding is not used in place of HTML encoding or vice versa.
- [ ] Rich HTML uses a parser-based sanitizer; do not encode then decode to keep markup.
- [ ] No double encoding; no blind decoding of legacy data.
- [ ] The same domain value used across multiple sinks is encoded/serialized independently.
- [ ] Tests cover ampersands, quotes, Unicode, entity-like text, `</script>`, and URL delimiters.
- [ ] Browser/round-trip tests confirm displayed data and URLs preserve exact semantics.

## Conclusion

HTML-encoding a value and then feeding it into JavaScript or a URL is an anti-pattern because each parser has its own grammar. HTML entities are neither JavaScript string escapes nor URL component encodings; misusing them corrupts data, introduces double encoding, or leaves injection paths open. Keep domain data in canonical form, validate per field, serialize JavaScript/JSON through appropriate mechanisms, parse URLs and encode each component, and only then HTML-attribute-encode if the URL is rendered in markup. Every sink must have its own control and be tested against the actual parser. Never reuse one encoded variable across multiple contexts, never blindly decode to fix data, and never allow input to become source code.
