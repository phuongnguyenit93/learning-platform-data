# HTML body text and entity encoding

In the `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY` module, output encoding must match the context into which data is inserted. When displaying untrusted data as text inside an HTML body (HTML body text node), the application must ensure the HTML parser treats that data as text characters, not markup syntax. HTML entity encoding (encoding HTML character references) is one way to accomplish this when constructing HTML as strings. If the application constructs the DOM directly, APIs such as `textContent` or `createTextNode` are usually a simpler and safer choice.

HTML body text is a specific context: content located between standard HTML tags, such as `<p>...</p>` or `<div>...</div>`. Its rules differ from HTML attributes, JavaScript, CSS, and URLs. An encoding function suitable for text nodes is not automatically safe when used inside `href`, `onclick`, `<script>`, or CSS. You must identify the final sink before choosing an encoder.

## 1. How the HTML parser distinguishes markup from text

The browser does not display HTML source verbatim. It runs an HTML parser to convert the source into a DOM tree. In the body text context, certain characters have syntactic meaning:

- The less-than sign `<` starts a tag or markup construct.
- The ampersand `&` starts a character reference, such as `&amp;` or `&#x26;`.
- The greater-than sign `>` is normally processed as a text character in the text state, but can be encoded for policy consistency or to avoid special sequences in certain related contexts.

For example, if an application concatenates a display name directly into HTML:

```javascript
const html = `<p>Hello ${displayName}</p>`;
container.innerHTML = html;
```

When `displayName` contains characters with HTML syntax, the parser may create nodes or attributes instead of displaying it literally. If the data is properly encoded for the HTML text context before constructing HTML, special characters are represented as character references and the parser creates a text node.

```html
<p>Hello &lt;img src=x onerror=alert(1)&gt;</p>
```

In the example above, `&lt;` and `&gt;` are converted by the parser into the characters `<` and `>` inside the text node content. Those characters are emitted as text data; they are not rescanned as a new opening tag. Therefore, the browser renders the markup-like string as text instead of creating an `img` element.

## 2. Character references and characters that must be encoded

HTML has two common forms of character references:

- **Named character reference:** uses a predefined name, such as `&amp;`, `&lt;`, `&gt;`, `&quot;`.
- **Numeric character reference:** represents a decimal or hexadecimal code point, such as `&#39;` or `&#x27;`.

Common mappings:

| Data character | Common HTML reference | Reason in HTML body text |
|---|---|---|
| `&` | `&amp;` | Prevents unintentionally starting a character reference |
| `<` | `&lt;` | Prevents data from opening a tag/markup |
| `>` | `&gt;` | Commonly encoded alongside `<` for a consistent policy; in the normal text state it is not an independent tag-closing character |
| `"` | `&quot;` | Not strictly required for plain text nodes, though general-purpose HTML encoders may encode it as well |
| `'` | `&#39;` or `&apos;` | Not strictly required for plain text nodes; encoders may encode it to apply a broader policy |

For HTML body text, `&` and `<` must be handled properly at a minimum; many standard HTML encoders also encode `>` and quotes. Use a battle-tested library or framework rather than writing your own encoding function with a few replace operations. If you must implement one yourself in a very constrained environment, follow the full HTML character reference rules and test edge cases; do not rely on simple regexes.

Example input data:

```text
R&D <Support Team> said: "hello" and 'thank you'
```

A safe HTML representation for a text node can be:

```html
R&amp;D &lt;Support Team&gt; said: &quot;hello&quot; and &#39;thank you&#39;
```

The browser renders the original characters back as text. Encoding is not meant to alter what the user sees; it is meant to preserve the data's role within HTML grammar.

## 3. Output encode at the point of display

Input validation and output encoding serve different purposes. Validation determines whether data conforms to the expected type, length, format, and business rules. Output encoding ensures data is not interpreted as syntax at a specific sink.

For example, the comment `I like using <b>bold</b>` may be valid text if the product allows users to enter free-form content. It is not strictly necessary to strip `<` on input. When displaying it as text, encode for the HTML text context or use a DOM text API. If the product wants to support rich text formatting, that is a separate feature requiring a dedicated HTML sanitizer with a tag/attribute/protocol allowlist; entity-encoding everything would cause markup to display as literal text.

Do not HTML-encode data before storing it just to "clean" it. That approach mixes domain data with a single presentation format, which can lead to double encoding when rendered elsewhere or incorrect display in JSON, emails, logs, and mobile apps. Typically, you should store data according to its semantics, validate at the appropriate boundary, and encode right before inserting into an HTML text node.

## 4. Safe ways to display text in the DOM

If you only need to display text, use a DOM API that does not parse strings as HTML:

```javascript
const paragraph = document.createElement("p");
paragraph.textContent = untrustedComment;
container.appendChild(paragraph);
```

`textContent` creates text content; the browser does not interpret the `untrustedComment` string as markup. Similarly, you can use `document.createTextNode`:

```javascript
const textNode = document.createTextNode(untrustedComment);
paragraph.appendChild(textNode);
```

With this approach, the application does not need to entity-encode the string manually before assigning `textContent`. If you both entity-encode and assign `textContent`, the user will see literal `&lt;` instead of the `<` they entered. Choose the single right method for the sink:

| Content creation method | How data is handled |
|---|---|
| DOM `textContent` / `createTextNode` | Pass raw text data; the DOM API keeps it in the text role |
| HTML string/template in body text node | Use an HTML text encoder or context-appropriate template auto-escaping |
| Allowed rich HTML | Sanitize using an allowlist with a dedicated library; apply appropriate display rules |
| `innerHTML` with untrusted strings | Avoid; this is an HTML parsing sink |

`innerHTML` can be appropriate when rendering an application-controlled static template or a fragment that has been properly sanitized according to a specific policy. Do not pass user strings directly into it, and do not assume a string that passed validation is safe enough.

## 5. Use template engines with auto-escaping

Modern template engines typically provide context-aware auto-escaping. When using HTML templates, keep the default escaping mode enabled and insert data as a normal value:

```html
<p>{{ comment }}</p>
```

In this hypothetical example, the template syntax `{{ comment }}` must belong to an engine configured to escape the HTML text context. Syntax varies across engines; verify the default mode and do not use "raw", "safe", or "unescaped" syntax, nor mark user data as trusted HTML.

Common misconfigurations include:

- Disabling auto-escaping globally so a single rich text page works.
- Using `safe`/`raw` helpers on unsanitized data.
- Calling an HTML encoder manually before passing data into an auto-escaping template, causing double encoding.
- Reusing a result encoded for an HTML text node inside an attribute or JavaScript context.
- Concatenating template strings or HTML fragments in a controller, bypassing the view layer's escaping mechanism.

Check the framework documentation and write rendering tests to verify that special characters display properly as text without creating unexpected elements or attributes.

## 6. Avoid double encoding and misplaced decoding

HTML entity encoding should be performed exactly once per occurrence in an HTML text context. If data `&lt;script&gt;` is encoded a second time, the `&` becomes `&amp;`, and the browser renders `&lt;script&gt;` instead of `<script>` as originally entered. This is double encoding, which causes display corruption.

| Value before rendering | Processing | Displayed result |
|---|---|---|
| `<b>Hello</b>` | HTML text encoded once | `<b>Hello</b>` displays as text, does not create a bold tag |
| `&lt;` as literal text | Encoded once as `&amp;lt;` | Displays `&lt;` as the user entered |
| `<b>Hello</b>` | Encoded twice | Displays doubly encoded entity string, corrupting content |

Do not try to "fix" double encoding by HTML-decoding data before rendering. Decoding can turn a literal string into markup characters before it enters a sink. Clearly define the stored data format and encode according to the sink at output time. If a legacy system already stored entity-encoded data, perform a controlled migration based on provenance and legacy contracts; do not apply blanket decoding across all records.

If a manual encoder is used, replacement order matters: the ampersand must be processed before replacing `<`, `>`, and quotes so that newly created entities are not encoded again. However, prefer standard HTML encoders because libraries handle character reference and Unicode edge cases better.

## 7. HTML body text differs from other HTML contexts

HTML entity encoding for text nodes is not a universal encoder for every location in a document. The same string can enter different parser states:

| Target location | Example | Appropriate control |
|---|---|---|
| HTML body text node | `<p>USER_TEXT</p>` | HTML text encoding or DOM text API |
| HTML attribute value | `<div title="USER_TEXT">` | Attribute encoding, enclosed in quotes, and static attribute name only |
| URL in attribute | `<a href="USER_URL">` | Parse/validate URL scheme and destination, encode URL components, then encode for attribute context |
| JavaScript | `<script>const x = USER_DATA</script>` | Avoid direct embedding; pass data via JSON/DOM APIs and use context-appropriate handling |
| CSS | `<style>...</style>` or style value | Avoid string concatenation; use APIs/allowlists appropriate for CSS properties |
| HTML comment | `<!-- USER_TEXT -->` | Do not insert untrusted data into comments; use another structure |

For instance, HTML text encoding does not check for `javascript:` in a URL and does not make a dangerous URL safe. Likewise, escaping `<` inside a JavaScript string does not replace JavaScript string encoding. If data appears in multiple contexts, each sink must have its own handling step.

## 8. Plain text vs. rich HTML

The product must explicitly decide whether a field is plain text or rich HTML. The two data types have different policies:

**Plain text:**

- Store content as the parsed text value.
- Validate length, type, and business rules.
- Display using `textContent`, `createTextNode`, or template auto-escaping.
- No need to strip `<`, `>`, or `&` characters merely because they can appear in text.

**Rich HTML:**

- Only enable if the product genuinely needs users to supply markup.
- Use a dedicated, up-to-date HTML parser/sanitizer.
- Define an allowlist for tags, attributes, and URL schemes; strip event handlers and unsupported constructs.
- Do not rely on regexes or a few string replacements to remove `<script>`.
- Handle URLs in links/images under a separate policy; the sanitizer must understand HTML structure.
- When rendering, only use a sink designed for sanitized fragments; do not reuse that fragment as JavaScript, CSS, or a URL.

Sanitization and entity encoding solve two different goals. Sanitization preserves an allowed subset of markup; entity encoding turns the entire string into text in the HTML text context. Do not use entity encoding when you want the browser to interpret rich markup, and do not use a sanitizer as a substitute for encoding in another context.

## 9. End-to-end example: displaying user comments

Suppose an API receives comments via JSON and a web page displays a list of comments.

1. **API boundary:** parse JSON using a standard parser, limit body size, and validate that `comment` is a string within allowed length.
2. **Domain/storage:** store the comment text as its parsed value; do not HTML-encode before storing. Check permission to create comments and resource state.
3. **API response:** return a DTO containing the `comment` field and serialize with a JSON serializer. JSON serialization is not HTML encoding.
4. **Browser sink:** when displaying text, create an element and assign `textContent`. If server-rendered as HTML, the template engine must auto-escape in the HTML text context.
5. **Rich text (if applicable):** only for an explicitly designated feature, sanitize with an HTML allowlist before using a sink that renders controlled fragments.
6. **Logging:** log comment ID and necessary status; do not log cookies/tokens or the entire request. If logging content, escape control characters according to the log format.

Browser-side example:

```javascript
function renderComment(container, comment) {
  const item = document.createElement("p");
  item.className = "comment"; // class name controlled by the application
  item.textContent = comment;
  container.appendChild(item);
}
```

If `comment` is `<img src=x onerror=alert(1)>`, the output displays that exact string of characters. No image element or event handler is created from this string.

## 10. Testing HTML text encoding

Tests must verify both properties: content renders accurately and data does not create unintended markup.

Cases to include:

- Strings containing `<`, `>`, `&`, single/double quotes, and slashes.
- Strings with pre-existing entities like `&lt;`, `&amp;`, and `&#x3c;` to detect double encoding.
- Multilingual strings, Vietnamese diacritics, emojis, Unicode combining characters, and non-BMP characters.
- Empty strings, very long strings, newlines, and control characters per input policy.
- Markup-like strings such as `<script>`, `<img ...>`, `</textarea>`, and arbitrary tag names when rendered in a body text node.
- DOM checks: content must be a text node; no elements or attributes created by data may appear.
- Check that template auto-escaping remains enabled; no raw/safe helpers on untrusted fields.
- Check that data rendered multiple times or across multiple pages is not repeatedly encoded.
- Test rich HTML separately from plain text, including tag/attribute/protocol allowlists.

Example DOM test that can verify this:

```javascript
const host = document.createElement("div");
renderComment(host, "<img src=x onerror=alert(1)>");

console.assert(host.querySelector("img") === null);
console.assert(host.textContent === "<img src=x onerror=alert(1)>");
```

This test confirms that data is preserved as text and no `img` element is created. For server-side rendering, parse the HTML output in tests and verify the actual DOM structure and text content.

## 11. Common mistakes

- Concatenating untrusted data into `innerHTML` or HTML strings without proper text-context encoding.
- Assuming length validation or character allowlists can replace output encoding.
- Using an HTML entity encoder for URL, JavaScript, CSS, or HTML attribute contexts without context-specific handling.
- Encoding data before storage, then having template auto-escaping encode it a second time.
- HTML-decoding data before rendering to fix double encoding, inadvertently recreating markup characters.
- Using regexes to strip tags or only stripping `<script>` instead of using a dedicated sanitizer for rich HTML.
- Disabling auto-escaping or marking user content as `safe`/`raw`.
- Using `textContent` with an already entity-encoded string, causing users to see literal entities.
- Assuming JSON serialization or URL encoding also protects HTML body text.
- Testing only by inspecting source strings without checking the DOM after browser parsing.

## 12. Design checklist

- [ ] Verified the sink is an HTML body text node, not confused with attribute, URL, JavaScript, or CSS.
- [ ] Data is stored in its original semantic form; not HTML-encoded on input solely for storage.
- [ ] `textContent`/`createTextNode` is used when only displaying text.
- [ ] If generating HTML strings, a verified HTML text encoder or template auto-escaping is used.
- [ ] Encoder handles ampersand and less-than sign; policy for `>` and quotes is clearly defined.
- [ ] Entities are not decoded or repeatedly encoded to fix data; data state is clearly defined and encoded once at the sink.
- [ ] Untrusted data is not passed into `innerHTML`; rich HTML has a separate allowlist sanitizer.
- [ ] HTML text encoder is not reused for attribute, URL, JavaScript, or CSS contexts.
- [ ] Templates do not disable auto-escaping and do not mark user data as raw/safe.
- [ ] Tests verify accurate display, no unintended DOM nodes created, and no double encoding.
- [ ] Logs do not expose secrets and handle control characters according to log format.

HTML body text and entity encoding are foundational for safely displaying untrusted data in HTML documents. Keep data in its text semantics, choose an appropriate sink such as `textContent` or template auto-escaping, and only entity-encode when constructing HTML text nodes. Clearly distinguish plain text from rich HTML; sanitizers are only for features that permit markup. Every output context requires its own mechanism, because proper encoding in body text does not automatically protect attributes, URLs, JavaScript, or CSS.
