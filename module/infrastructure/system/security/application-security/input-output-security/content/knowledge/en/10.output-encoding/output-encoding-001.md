# Encoding Turns Untrusted Data into Safe Text

This lesson belongs to the `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY` scope, in the **Output encoding** chapter. This scope designs controls for untrusted data entering and leaving the application; distinguishing input validation, canonicalization, sanitization, and output encoding by HTML, JavaScript, URL, or JSON context. These controls help prevent injection and XSS, handle dangerous files, and limit data leakage through logs, APIs, and the shell.

When an application displays names, comments, profile content, or data from an API, the receiving interpreter may interpret certain characters as delimiters or syntax. If the application concatenates untrusted strings directly into HTML, JavaScript, or a URL, the data can be interpreted as structure or actions. **Output encoding transforms characters that have syntactic meaning in a specific context into representations that the target parser treats as data.** The goal is to keep user values as text, preventing them from becoming markup, executable code, or control attributes.

> **Core rule:** identify the exact sink and context before encoding. There is no single escape function that is safe for every location. HTML text, HTML attributes, JavaScript, URLs, and JSON have different syntax rules; use an encoder or API appropriate for each context.

## 1. Where does output encoding sit in the data flow?

An application often receives data from forms, URLs, cookies, webhooks, uploaded files, message queues, or third-party services. Data may be stored in a database and then displayed in another request. Therefore, "already stored" or "already passed through the frontend" data can still be untrusted.

A safe processing flow typically includes the following stages:

1. **Parsing and limits:** read data using an appropriate parser, enforce size limits, and reject malformed structures.
2. **Canonicalization:** convert data to a canonical representation when business logic requires consistent comparison or processing.
3. **Input validation:** check types, value ranges, lengths, formats, and business rules.
4. **Authorization:** verify whether the user has permission to perform the action or view the data field.
5. **Processing:** store and compute using APIs that separate data from syntax, such as parameterized queries.
6. **Output encoding or serialization:** at the point of data output, convert it into a form matching the target parser's context.

Output encoding is typically performed close to the point of display or data transmission. You should not encode too early when storing data in a database, because a single value may be used across multiple different contexts. If pre-escaped HTML text is stored and later placed into JSON or an HTML attribute, the application may double-encode it or use the wrong encoder.

## 2. Distinguishing encoding from validation, canonicalization, and sanitization

| Technique | Purpose | Example | Does not replace |
|---|---|---|---|
| Input validation | Decide whether data conforms to the contract and business rules | Display name up to 80 characters; role belongs to an allowlist | Output encoding |
| Canonicalization | Unify representations before comparison or checking | Unicode NFC normalization; parsing URLs with a URL parser | Validation or encoding |
| Sanitization | Retain an allowed subset of structure when formatted content is required | Allow certain HTML tags using an HTML sanitizer | Encoding for JavaScript, URL, SQL, or shell |
| Output encoding | Prevent the target parser from interpreting data as syntax | Encode a string when placing it into an HTML text node | Authorization, validation, or parameterized queries |

For example, double quotes can be valid data in a username. Validation does not necessarily have to remove quotes. When displaying that name in an HTML attribute, the HTML attribute encoder must handle quotes according to its syntax. When displaying it in an HTML text node, an encoder for HTML text is needed. The same source value may require different encoding depending on the sink.

Sanitization is only necessary when the product allows users to provide structured content, such as rich text. If only displaying plain text, using text APIs or a template engine's auto-escaping is simpler and safer. The output of an HTML sanitizer is not safe data to place into JavaScript, CSS, arbitrary URLs, SQL, or the shell.

## 3. Identify the context before outputting data

The target parser determines how data is interpreted. You must identify both the document type and the position within the document:

- HTML text node: content located between tags.
- HTML attribute: the value of an attribute, which should typically be enclosed in quotes.
- JavaScript: strings or values inside JavaScript code.
- URL: path segments, query parameters, or fragments.
- JSON: values within a JSON document transmitted to an API or client.
- CSS, SVG, templates, or nested contexts: require dedicated APIs/encoders; it is best to avoid placing untrusted data into dynamic syntax.

A single location may involve multiple layers of syntax. For example, a URL inside an HTML `href` attribute is subject to both URL rules and HTML attribute rules. Each layer must be handled in the correct order: build the URL and encode URL components, validate the scheme/host, and then let the template engine encode the HTML attribute value. Simply URL-encoding the entire string does not protect HTML syntax; simply HTML-encoding does not prevent a URL with a dangerous scheme.

## 4. HTML text: displaying strings as text

When displaying data in page content, use a template engine with auto-escaping or a DOM API that sets text. In the browser, `textContent` creates a text node; the string is rendered as text rather than being parsed as HTML:

```js
const comment = getUntrustedComment();
commentElement.textContent = comment;
```

If `comment` contains `<`, `>`, or `&` characters, the browser displays them as text content. Do not use `innerHTML` for untrusted text:

```js
// Unsafe: the browser parses the string as markup.
commentElement.innerHTML = getUntrustedComment();

// Safer for plain text:
commentElement.textContent = getUntrustedComment();
```

In server-side templates, keep auto-escaping enabled and place variables in normal text regions. Template syntax depends on the framework; confirm that the framework encodes HTML text by default and do not use "raw", "safe", or "unescaped" syntax for untrusted data.

There is no need to manually HTML-encode a string before passing it to `textContent`. `textContent` takes the raw string and treats it as text. If you manually replace `<` with `&lt;` before assigning to `textContent`, the user may literally see `&lt;` because the entity string itself is treated as text.

## 5. HTML attribute: properly encode attribute values

When placing data inside an HTML attribute, use a fixed attribute name, enclose the value in quotes, and use the template engine's attribute-context encoding. Do not construct attribute names from untrusted data, do not insert data into event handlers such as `onclick` or `onerror`, and do not manually concatenate markup.

Example with DOM API:

```js
const displayName = getUntrustedDisplayName();
profileLink.setAttribute("title", displayName);
```

Here, the attribute name `title` is fixed and controlled by the application. Avoid creating arbitrary attributes via string concatenation. With HTML templates, an illustrative form:

```html
<span title="{{ displayName }}">{{ displayName }}</span>
```

The template engine must support auto-escaping for both HTML text and attributes. Do not use a raw HTML mechanism to render variables. Do not place data into sensitive attributes such as `style`, `srcdoc`, or event attributes. For `href` and `src`, in addition to attribute encoding, URL policy checks must also be performed.

## 6. JavaScript: avoid concatenating data into executable code

JavaScript content has its own syntax and often resides inside HTML. The safest approach is not to put untrusted data into inline JavaScript code. Load data via a JSON API, parse it into values, and manipulate the DOM using safe APIs:

```js
const response = await fetch("/api/profile");
if (!response.ok) {
  throw new Error("Failed to load profile");
}

const profile = await response.json();
nameElement.textContent = profile.displayName;
```

Do not do the following:

```js
// Unsafe: data is concatenated directly into JavaScript code.
const script = "const displayName = '" + untrustedName + "';";
```

A quote or crafted string can alter the code structure. Using `JSON.stringify()` produces a valid JSON representation for a value, but it does not automatically make every way of embedding the result into HTML safe. When JSON is inserted inside `<script>`, the HTML parser still has its own rules for closing the script element; a string containing `</script>` can terminate the element at the HTML layer. Therefore, prefer external JSON APIs rather than embedding untrusted data inside scripts.

If the architecture strictly requires embedding data into a script block, use a serializer specifically designed and tested for the HTML-script context that handles characters capable of terminating the script element. Do not combine `JSON.stringify()` with ad-hoc replacements and treat it as a general-purpose encoder. Also do not use `eval`, `Function()`, or `setTimeout(string)` to turn data into executable code.

## 7. URL: encode individual components and validate destinations

A URL has multiple components: scheme, host, path, query, and fragment. Each component has its own rules. When constructing query parameters, use a URL API instead of string concatenation or encoding the entire URL with a function that does not distinguish components:

```js
const target = new URL("/search", window.location.origin);
target.searchParams.set("q", userSearchTerm);
searchLink.href = target.toString();
```

The `URLSearchParams` API encodes query parameter values according to the appropriate rules. For user-supplied path segments, encode each segment individually and avoid letting delimiters in data create extra segments. Do not encode an entire URL as a single string, as doing so can break the scheme, host, or valid delimiters.

Encoding is not navigation policy validation. If the application receives a destination URL from a user, parse the URL into its structure and validate the scheme, hostname, or origin against an allowlist. For example, a syntactically valid URL can still use a disallowed scheme or redirect outside trusted domains. For links in HTML, after constructing and validating the URL, the template engine must still encode the value when placing it into the `href` attribute.

Example of validating a URL before use:

```js
function allowedExternalLink(input) {
  if (typeof input !== "string" || input.length > 2048) {
    throw new Error("Invalid URL");
  }

  const url = new URL(input);
  const allowedHosts = new Set(["docs.example.com", "support.example.com"]);

  if (url.protocol !== "https:" || !allowedHosts.has(url.hostname)) {
    throw new Error("Destination URL is not allowed");
  }

  return url;
}
```

This snippet only illustrates a host allowlist and HTTPS; the application must decide whether to allow ports, credentials, subdomains, or intermediate redirects. Do not use string checks like `startsWith("https://trusted.example")` to validate a hostname because the string could contain a different hostname later in the URL.

## 8. JSON: serialize data, do not concatenate strings manually

When returning a JSON API response, use the framework's serializer or a standard library. Do not construct JSON manually via string concatenation because quotes, backslashes, control characters, and Unicode have specific escaping rules:

```js
res
  .status(200)
  .type("application/json")
  .json({
    displayName: profile.displayName,
    description: profile.description
  });
```

A JSON serializer converts objects into valid JSON syntax. Set the appropriate `Content-Type: application/json; charset=utf-8` on the response and do not serve JSON as `text/html`. The client should parse it using `response.json()` or an equivalent JSON parser, then render string fields using appropriate APIs such as `textContent`.

JSON serialization is not universal output encoding. A valid JSON value can still lead to XSS if the client takes a field and assigns it to `innerHTML`. Safety depends on both how the server serializes data and how the client uses the values.

Do not return entire ORM objects or internal records. Create a DTO/response schema containing only allowed fields; check read permissions for each field and strip out tokens, passwords, internal keys, personal data, or unnecessary operational details. This control mitigates data leakage via APIs, complementing serialization.

## 9. Nested contexts: encode each layer in the proper order

Some sinks involve multiple nested parsers. A URL inside an HTML attribute is a common example:

1. Construct the URL using a URL API.
2. Encode query or path components using the corresponding API.
3. Validate the scheme and destination against an allowlist.
4. Place the URL into a fixed `href` attribute via an auto-escaping template engine or an appropriate DOM API.

Similarly, JSON embedded in an HTML script requires a serializer intended for the HTML-script context. JSON serialization alone does not address the outer HTML parser. Whenever possible, pass data through a separate JSON endpoint to avoid nested contexts.

Do not reorder steps arbitrarily and do not encode repeatedly multiple times. An encoder for the outer layer may transform characters of the inner layer into another form, but it does not replace a dedicated encoder for the inner layer. Use structural builder APIs rather than manual nested string concatenation.

## 10. CSS, SVG, and locations that should not receive dynamic data

CSS can contain URLs, strings, selectors, and values with special meaning. Do not concatenate untrusted data into `<style>`, the `style` attribute, selectors, or CSS property names. If appearance must change based on data, use a validated set of values and assign specific DOM properties—for example, selecting a fixed class from an allowlist.

SVG can contain XML structures, links, and features with active behavior depending on the environment. Do not treat user-uploaded SVGs as harmless images merely because of their file extension. Parse them using an appropriate library, enforce upload and file-serving policies; consider rasterizing them or serving them from a separate origin. Do not pass untrusted SVG strings into `innerHTML`.

For event handlers, script URLs, `srcdoc`, CSS, or executable sinks, the best choice is not to place untrusted data into them at all. Encoding should only be used when an encoder designed for that exact context exists and the requirement is genuinely necessary.

## 11. Common mistakes

| Mistake | Why it is unsafe or incorrect | How to handle it |
|---|---|---|
| Using HTML escaping for JavaScript or URLs | Each parser has different syntax rules | Choose the encoder/API matching the specific context |
| Concatenating strings into `innerHTML` | The browser parses the data as markup | Use `textContent` or template auto-escaping |
| Disabling auto-escaping for convenience | Data can create new tags or attributes | Keep auto-escaping on; only use a sanitizer when rich text is needed |
| Encoding when storing in the database | Values may be used across multiple contexts, causing double encoding | Store validated original data; encode at the sink |
| Encoding a URL without checking scheme/host | The URL can still point to a disallowed destination | Parse and allowlist scheme/origin/host |
| Using `JSON.stringify()` and inserting arbitrarily into `<script>` | The HTML parser has its own script-closing rules | Prefer a JSON API; if embedding is required, use a serializer for HTML-script |
| Allowing a JSON API response to be interpreted by an HTML parser | The client may use the wrong context | Set the proper Content-Type; parse JSON and render via text APIs |
| Encoding twice | Users see entities or corrupted data | Encode strictly once at the corresponding sink |
| Assuming encoding replaces validation or authorization | Encoding does not determine whether data is valid or the user is authorized | Combine validation, authorization, and encoding |

## 12. Testing output encoding

Testing must verify that data still displays accurately as its original content and does not alter the document structure. Use a test dataset containing characters with syntactic meaning, Unicode, quotes, delimiters, control characters, and markup-like strings. Test across all actual sinks, not just a single sample page.

Cases to include:

- HTML text: strings containing `<`, `>`, `&`, quotes, and tag-like markup are displayed literally without creating unexpected nodes.
- HTML attribute: quotes cannot break out of the attribute value; attribute names remain fixed; no event handlers are created from data.
- JavaScript: data arrives via an API or verified serializer; it cannot alter script structure or create executable code.
- URL: query/path components are properly encoded; scheme and host are restricted by policy; the URL is safely placed in an HTML attribute.
- JSON: the response parses cleanly, Content-Type is accurate, extra fields or secrets do not appear; the client renders strings via text APIs.
- Rich text: the sanitizer retains only tags, attributes, and schemes on the allowlist; the result is rendered in the proper HTML context.
- Double encoding: valid strings are not corrupted or rendered with unintended entities.
- Regression: sinks are retested when changing template engines, frameworks, sanitizers, or URL/JSON libraries.

DOM tests can be used to compare node counts and types before/after rendering, inspect actual attributes, and confirm there are no out-of-policy handlers or URLs. For server-side templates, inspect the rendered HTML output in tests and verify that variables are escaped. Do not rely solely on checking whether the response contains `&lt;`; verify the browser's parsing behavior at the exact location.

## 13. Review checklist

- [ ] Every output value has a clearly identified sink and context.
- [ ] HTML text uses `textContent` or template auto-escaping.
- [ ] HTML attributes use fixed attribute names, are quoted, and use a context-appropriate encoder.
- [ ] Untrusted data is not concatenated into JavaScript, event handlers, CSS, or `srcdoc`.
- [ ] JavaScript fetches data via API/JSON and manipulates the DOM using safe APIs.
- [ ] URLs are built using a URL API, with each component encoded and scheme/host/origin validated.
- [ ] JSON is serialized with a standard library, uses the proper Content-Type, and has a minimal response schema.
- [ ] Nested contexts are handled layer by layer using dedicated APIs.
- [ ] Sanitization is used only for rich HTML, and the output is not string-modified after sanitization.
- [ ] Original data is not pre-encoded at storage time; encoding happens close to the sink.
- [ ] There is no double-encoding or decoding back after encoding.
- [ ] Tests exist for every critical sink and context.

## Conclusion

Output encoding keeps untrusted data as text when passing through the receiving parser. The key prerequisite is knowing whether data will be placed into HTML text, an HTML attribute, JavaScript, a URL, or JSON, and selecting the corresponding API or encoder. Validation decides whether data fits the contract; canonicalization standardizes representations; sanitization preserves only allowed structure when rich text is required; encoding protects at the sink. Prefer structural builder APIs and text nodes, avoid concatenating source code strings, serialize JSON with standard libraries, validate URLs against policy, and encode layer by layer in nested contexts. When encoding is performed in the right place, strictly once, and for the right parser, data can be displayed or transmitted without turning into unintended syntax.
