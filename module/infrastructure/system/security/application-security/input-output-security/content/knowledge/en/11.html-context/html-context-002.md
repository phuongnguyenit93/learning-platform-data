# Quoted attributes and attribute encoding

HTML attributes are a distinct output context. When an application inserts untrusted data into an attribute value, the browser parses the string according to HTML tokenizer rules. If the value is not enclosed in quotes or the delimiting quote is not encoded, data can break out of the current attribute and inject additional attributes or new elements. This is a common pathway to HTML injection and cross-site scripting (XSS).

Within the scope of `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, this lesson belongs to the **HTML context** chapter and explains why dynamic values should always be placed inside quoted attributes, how to properly encode for quoted attributes, and the limitations of this measure. Attribute encoding protects HTML syntax boundaries; it does not validate that a URL is safe, does not render a JavaScript event handler harmless, and does not replace business validation.

## 1. How are HTML attributes parsed by the browser?

An HTML element has a tag name, attribute names, and attribute values. For example:

~~~html
<input type="text" name="displayName" value="Nguyen Van A">
~~~

In this example, `type`, `name`, and `value` are attribute names defined by the document; the corresponding strings are values. When a value is generated dynamically from a request, database, or external service, it must still be treated as untrusted data. The fact that data was stored in a database does not make it safe for HTML.

HTML supports three ways to write attribute values:

~~~html
<input value="value with double quotes">
<input value='value with single quotes'>
<input value=value_without_spaces>
~~~

The first two forms are quoted attributes: the value is delimited by double or single quotes. The last form is an unquoted attribute: the value has no quotes and terminates upon encountering whitespace or certain special characters according to HTML syntax. The unquoted form is far more error-prone when data contains spaces, quotes, equals signs, or structurally significant characters.

**Design rule: always use quoted attributes for dynamic values, typically choosing double quotes, and encode properly according to the quote style in use.** Do not rely on data currently being "alphanumeric only"; data sources or contents can change over time.

## 2. Why must attribute values be quoted?

Suppose an application builds HTML by concatenating a username into an attribute:

~~~js
const html = '<input value="' + userDisplayName + '">';
~~~

If the value contains a double quote, the browser may interpret that quote as the end of the attribute. The remainder of the string can be parsed as a new attribute or other markup. For example, data structured like:

~~~text
An" disabled="disabled
~~~

When concatenated directly into the template above, the quote can terminate `value` and alter the element structure. If the application uses an event handler attribute or another dangerous attribute, the consequence can be code execution in the browser.

Quoted attributes clearly define the start and end of a value, but quoting alone is not enough. The closing quote must be encoded so the browser does not treat it as the attribute delimiter. Characters such as ampersand (`&`) and less-than (`<`) must also be handled per HTML rules to prevent unintended entity or markup interpretation.

### 2.1. Quoted vs. unquoted attributes

| Syntax form | Risk with dynamic data | Recommendation |
|---|---|---|
| Double-quoted | Double quotes can terminate the value if unencoded; special characters can affect parsing. | Use consistently and HTML-encode for the double-quoted attribute context. |
| Single-quoted | Single quotes can terminate the value if unencoded. | Acceptable if the encoder matches the delimiter; standardize on one convention across templates. |
| Unquoted | Whitespace, quotes, equals signs, less-than signs, and delimiters can terminate or alter the value. | Avoid for dynamic data. |

Do not try to construct a string that is "safe for all attribute forms". Pick a fixed quoted attribute style in templates and let the framework/template engine perform auto-escaping. If manual encoding is unavoidable, the encoder must be chosen to match that exact delimiter and position.

## 3. What is attribute encoding?

Attribute encoding converts syntactically significant HTML characters into character references so they are kept as data inside the attribute value. For double-quoted attributes, the characters that typically need encoding include:

| Character | Example encoded form | Reason |
|---|---|---|
| & | &amp; | Prevents the string from being interpreted as another character reference. |
| " | &quot; | Prevents terminating a double-quoted attribute. |
| < | &lt; | Avoids creating unintended markup syntax. |
| > | &gt; | Maintains consistent representation and avoids parser/context dependencies. |
| ' | &#x27; | Useful when using a shared encoder supporting both quote styles. |

In a quoted attribute, the quote character used as the delimiter is the most critical character to encode to prevent breakout. A good HTML attribute encoder typically handles both quote types, ampersand, and angle brackets so it can be used consistently across supported quoted attributes. Do not write your own encoder by replacing only quotes while omitting ampersand; replacement order also matters because if ampersand is encoded last, newly created entities will be encoded a second time.

An example of a minimal encoder for quoted HTML attributes might look like:

~~~js
const htmlAttributeEntities = {
  "&": "&amp;",
  '"': "&quot;",
  "'": "&#x27;",
  "<": "&lt;",
  ">": "&gt;"
};

function encodeHtmlAttribute(value) {
  return String(value).replace(/[&"'<>]/g, (character) => {
    return htmlAttributeEntities[character];
  });
}
~~~

The function above illustrates encoding five characters within an attribute value. In real applications, prefer a battle-tested encoder provided by your framework or template engine. This function is not an HTML sanitizer, does not validate URLs, does not encode JavaScript/CSS, and does not handle every policy regarding control characters or business data. Only use it for values of quoted HTML attributes with static attribute names.

## 4. Prefer template auto-escaping

Template engines with auto-escaping typically know where data is being inserted and can encode according to the HTML context. Use the engine's default escaping syntax rather than raw HTML output mode.

Illustrative template example:

~~~html
<input
  type="text"
  name="displayName"
  value="{{ displayName }}">
~~~

Assuming the template engine's `{{ ... }}` syntax has HTML auto-escaping enabled for attributes, the `displayName` value will be encoded before being placed inside the quoted attribute. Actual syntax and auto-escaping scope vary between engines; verify the framework documentation and do not assume all templates escape automatically.

Avoid mechanisms that disable escaping or mark data as safe HTML when values come from users. Types or helpers such as `SafeHtml`, `raw`, `unescaped`, or `dangerouslySetInnerHTML` bypass default protections. Only output raw HTML when content has been processed by a dedicated sanitizer with an explicit allowlist and the use case genuinely requires rich text.

### 4.1. DOM APIs instead of HTML string concatenation

If creating elements in JavaScript, prefer creating nodes and setting values via DOM APIs:

~~~js
const input = document.createElement("input");
input.type = "text";
input.name = "displayName";
input.value = userDisplayName;
container.append(input);
~~~

This keeps `userDisplayName` in the property/attribute value role instead of concatenating it into a markup string to be re-parsed by the parser. For an ordinary attribute, `setAttribute` also sets the attribute value through the DOM API:

~~~js
const element = document.createElement("div");
element.setAttribute("title", userDescription);
~~~

However, DOM APIs do not automatically validate the semantics of every attribute. Setting `href` still requires URL validation; setting `onclick` can create an event handler; setting `style` can inject data into CSS; setting `srcdoc` can create a nested HTML document. Do not use user-controlled attribute names, and do not pass data into executable or syntax-interpreting attribute groups without dedicated design controls.

## 5. Attribute encoding does not replace validation by attribute type

Not every attribute is a container for plain text. The same quoted attribute syntax can carry different semantics depending on the attribute name. HTML encoding prevents data from breaking attribute syntax, but does not determine whether the value itself is permitted.

| Attribute group | Examples | Additional controls |
|---|---|---|
| Plain text | title, alt, placeholder, value | Encode for quoted attribute context; enforce length limits and business checks. |
| URL | href, src, action, formaction | Parse URL, allowlist scheme/host/path per business rules, then place into an escaped attribute. |
| Event handler | onclick, onerror, onload | Do not insert data; do not build inline event handlers from strings. Use `addEventListener` with defined functions. |
| CSS | style | Avoid CSS string concatenation; set styles via APIs with allowlisted properties and values. |
| Nested HTML | srcdoc | Avoid passing untrusted data; if an HTML document is needed, enforce an appropriate sanitizer workflow and sandbox. |
| Control attribute names/values | type, target, rel, role | Fixed attribute names; values governed by an appropriate enum/allowlist. |

### 5.1. URL attributes require two layers of protection

For example, a URL value placed in `href` needs:

1. Parse and validate the URL against policy: permitted scheme, matching host, no embedded credentials if unnecessary, and compliance with redirect rules.
2. Render the accepted URL into a quoted HTML attribute using template auto-escaping or a DOM API.

HTML attribute encoding does not turn `javascript:` into a safe URL. Likewise, URL encoding does not prevent quotes from breaking out of an attribute if the result is concatenated into unescaped HTML. The two steps address two different contexts.

~~~js
function createSafeLink(rawUrl, label) {
  const target = new URL(rawUrl);
  const allowedHosts = new Set(["docs.example.com"]);

  if (target.protocol !== "https:" || !allowedHosts.has(target.hostname)) {
    throw new Error("URL is not allowed");
  }

  const link = document.createElement("a");
  link.href = target.href;
  link.textContent = label;
  return link;
}
~~~

This example only accepts absolute HTTPS URLs to allowlisted hosts. If the application supports relative URLs or other hosts, you must define a base URL and corresponding policy. When rendering via a template, an already validated URL must still be HTML-escaped inside the attribute.

### 5.2. Do not pass data into event handlers

An attribute like `onclick` can contain JavaScript code. Even if the value is quoted and HTML-encoded, its content is still interpreted as JavaScript when the event fires. HTML attribute encoding only protects the outer HTML syntax layer; it is not JavaScript string encoding and does not make untrusted code safe.

Do not do the following:

~~~js
element.setAttribute("onclick", userSuppliedCode);
~~~

Attach an application-defined function instead:

~~~js
element.addEventListener("click", () => {
  handleSelectedRecord(recordId);
});
~~~

In this example, `recordId` still needs contract and authorization checks on the server if sent to an API. Using an event listener eliminates the need to turn input strings into JavaScript code.

## 6. Attribute encoding differs from text-node encoding and URL encoding

Different HTML contexts have different rules. An encoder for HTML text nodes should not be treated as an encoder for all attributes or for URLs:

| Context | Appropriate handling | Common mistake |
|---|---|---|
| HTML text node | Template auto-escape or `textContent`. | Using a JavaScript or URL encoder. |
| Double-quoted attribute | Template auto-escape or appropriate HTML attribute encoder. | Encoding only `<` while omitting quotes and `&`. |
| Single-quoted attribute | Encoder matching delimiter or general HTML attribute encoder. | Using an encoder that only escapes double quotes. |
| Unquoted attribute | Avoid; if forced, use a dedicated encoder and control full syntax. | Replacing only quotes while ignoring whitespace and delimiters. |
| URL component | URL API/`URLSearchParams` to encode each component. | Using an HTML attribute encoder to construct query strings. |
| JavaScript | Avoid interpolation; use JSON/API data or appropriate serializer. | Thinking HTML attribute encoding also protects JavaScript. |

A URL inside `href` is a nested context: URL semantics sit inside an HTML attribute. First validate the URL; then HTML-escape the value when rendering in the attribute. If data resides in a query parameter, use a URL builder to encode the query component before constructing the URL. Do not encode an entire HTML document with a URL encoder or a URL with an HTML encoder while skipping the remaining step.

## 7. Double encoding and wrong-layer decoding

Double encoding occurs when an already encoded value is encoded again. For example, an ampersand is encoded as `&amp;`; if the encoded string is treated as raw data and encoded a second time, users may see `&amp;` instead of an ampersand. This problem commonly appears when an application stores HTML-encoded values and the template engine auto-escapes again.

The solution is to store business values in canonical form, not pre-HTML-encoded for reuse. Each output point applies the encoder exactly once. If a field is output in multiple places, encode separately for each context.

Do not try to fix double encoding by decoding entities on untrusted data before rendering. HTML entity decoding can turn strings into syntactically significant characters; if subsequently passed to a sink without re-encoding, the application may introduce a vulnerability. Trace the data source, number of transformations, and output points, and maintain a clear convention: business values are unencoded; encoders run at the sink.

## 8. Common implementation mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Concatenating data into unquoted attributes | Data can terminate the value or inject new attributes. | Always quote dynamic values and use auto-escaping. |
| Quoting without encoding the delimiter | Quotes can close the attribute. | Encode quotes for the quoted attribute context. |
| Escaping only quotes | Ampersands or angle brackets can cause unexpected parsing. | Use a verified HTML attribute encoder. |
| Using an encoder for the wrong delimiter | A double-quote encoder does not protect single-quoted values and vice versa. | Standardize on one quote convention and matching encoder. |
| Letting users choose attribute names | Can create event handlers or dangerous attributes. | Attribute names must be constants or application-managed allowlists. |
| HTML-escaping URLs without validating scheme | Disallowed URLs can still trigger navigation. | Validate URL semantics first, then HTML-escape. |
| HTML-escaping data for event handlers | Content is still parsed as JavaScript. | Do not construct inline event handlers from data. |
| Arbitrary use of raw/unescaped templates | Bypasses default output encoding. | Output raw HTML only after a dedicated sanitizer. |
| Encoding before storage then encoding again | Double encoding and sink-coupled data. | Store canonical values, encode at output time. |

## 9. Testing quoted attributes

Testing must verify the result in the DOM after the browser parses the HTML, not merely compare generated HTML strings. For server-side templates, inspect the output and parse it using browser tests or a corresponding HTML parser.

| Test category | Data | Expected result |
|---|---|---|
| Quote delimiter | Double quotes in double-quoted value; single quotes in single-quoted value. | Value stays inside a single attribute; no new attributes created. |
| HTML metacharacters | `&`, `<`, `>`, quotes, and character-reference-like strings. | Displays/reads back exact data value; no markup created. |
| Whitespace | Space, tab, CR, and LF. | Does not alter attribute structure; validation applies per business rules. |
| Unquoted attribute | Data containing spaces, `=`, quotes, or backticks. | Templates do not emit unquoted dynamic attributes; if encountered, reject or handle via dedicated encoder. |
| URL attribute | Disallowed schemes, lookalike hostnames, userinfo, ports, and relative URLs. | Only URLs matching the allowlist are assigned. |
| Event handler | Data submitted into `on*` fields. | Application rejects or ignores; no event handlers created from input. |
| Template behavior | Auto-escape on/off, raw helpers, nested templates. | Default paths escape; raw paths are restricted and controlled. |
| Double encoding | Raw values and values containing pre-encoded entities. | No unintended double encoding; no arbitrary decoding before rendering. |
| DOM verification | Parse output and inspect actual attributes/nodes. | No nodes, attributes, or handlers generated outside the expected template. |

Add regression tests for every template with dynamic data. Also test error rendering paths, HTML emails, admin pages, notifications, and reusable components; XSS frequently surfaces in overlooked sinks rather than only on main forms.

## 10. Review checklist

1. Are dynamic values always placed inside quoted attributes?
2. Is the delimiter a double or single quote, and does the encoder match that context?
3. Does the framework/template engine auto-escape at the exact attribute position?
4. Are attribute names fixed or allowlisted by the application?
5. Is data passed into `on*`, `style`, `srcdoc`, or attributes with special semantics?
6. For `href`, `src`, `action`, and `formaction`, are URLs parsed and checked for scheme/host before rendering?
7. Are DOM APIs used instead of HTML string concatenation when creating dynamic elements?
8. Is business data stored without output encoding and encoded exactly once at the sink?
9. Are there tests with quotes, ampersands, angle brackets, whitespace, entities, and disallowed URLs?
10. Do tests verify the actual DOM as well as secondary templates/components?

Quoted attributes establish clear boundaries for dynamic values, while attribute encoding ensures data characters cannot terminate or alter the syntax of those boundaries. To stay safe, always quote values, use auto-escaping or a context-appropriate encoder, keep attribute names under application control, and validate specific semantics for URLs, JavaScript, CSS, or nested HTML.
