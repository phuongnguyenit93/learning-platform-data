# Context Encoders Must Match Both the Script and Surrounding HTML

When data is inserted into JavaScript located inside an HTML document, the data passes through at least two parsers: the HTML parser processes the document first, and then the JavaScript parser processes the contents of the `script` element. Therefore, using JavaScript string escaping or `JSON.stringify` alone is not enough to protect an inline script. The data must be safe for both the inner JavaScript context and the surrounding HTML context.

In input/output security design, this is a classic example of nested contexts. A string can be properly escaped for JavaScript syntax yet still contain a script closing sequence that causes the HTML parser to close the element early. The preferred approach is not to embed dynamic data into JavaScript code at all: fetch data through a JSON endpoint, use DOM APIs to render it, or use a serialization mechanism dedicated to embedding JSON in HTML if bootstrap data is truly needed.

## 1. Two Parsers, Two Different Boundaries

Consider an HTML document containing inline JavaScript:

~~~html
<script>
  const displayName = '...';
  renderProfile(displayName);
</script>
~~~

The browser does not hand the entire document to the JavaScript parser immediately. The HTML parser first locates and parses the `script` element, determines its content boundaries, and only then passes the script content to the JavaScript engine.

This has an important consequence: the HTML parser does not understand single or double quotes inside JavaScript expressions. A sequence like `</script>` can terminate the `script` element even when it appears inside a JavaScript string literal. The JavaScript parser never even gets a chance to interpret those quotes.

Risky example:

~~~html
<script>
  const profile = {
    name: 'USER_VALUE'
  };
</script>
~~~

If `USER_VALUE` contains a script closing sequence followed by markup, the HTML parser can terminate the `script` element right there. The remainder is parsed as HTML. A JavaScript string encoder may have protected quotes, yet not necessarily prevented the HTML parser from seeing `</script>`.

Therefore, when data sits inside an inline script, two layers must be considered:

1. **JavaScript context:** Can the data alter a string literal, template literal, expression, or code structure?
2. **HTML script context:** Does the string contain sequences that the HTML parser recognizes as closing the `script` element or altering how the document is parsed?

Protecting one layer does not imply protecting the other.

## 2. Why HTML Escaping and JavaScript Escaping Are Not Interchangeable

Each encoder serves a specific grammar. An HTML text encoder converts characters with markup meaning into display form inside HTML text. An HTML attribute encoder protects attribute values. A JavaScript string encoder protects a literal under JavaScript syntax. A JSON serializer produces valid JSON structures. They cannot be substituted for one another.

| Insertion Point | Parser/Context | Appropriate Control |
|---|---|---|
| Text content between HTML tags | HTML text | `textContent` or HTML text encoding |
| Quoted HTML attribute value | HTML attribute | Attribute encoding and always quoting attribute values |
| JavaScript string in a `.js` file | JavaScript string literal | Avoid code concatenation; if required, use a serializer/encoder matching the literal |
| Inline JavaScript in HTML | HTML script data then JavaScript | Must protect both the HTML script boundary and inner data syntax |
| JSON embedded in a `script` element | HTML script data then JSON parser | JSON serialization safe for the HTML script context |
| Event handlers like `onclick` | HTML attribute then JavaScript handler | Avoid inline handlers; use `addEventListener` |

Inside a `script` element, the HTML parser uses script data parsing mode. HTML character references like `&lt;` are not decoded as they are in ordinary HTML text. Thus, replacing `<` with `&lt;` is not a reliable way to protect script content; it can alter the data received by JavaScript while still failing to resolve the boundary properly.

Similarly, JavaScript escaping alone can turn quotes into escape sequences while leaving the `<` character in `</script>` intact. The HTML parser can recognize the end tag before the JavaScript parser processes the string literal.

## 3. The Best Option: Do Not Embed Data in JavaScript Source

If a page needs profile information, configuration, or API data, load the data as data. A clear pattern is to use a JSON endpoint and static JavaScript in a separate file:

~~~html
<p id="display-name"></p>
<script src="/assets/profile-page.js" defer></script>
~~~

~~~js
// /assets/profile-page.js
const response = await fetch('/api/profile', {
  credentials: 'same-origin'
});

if (!response.ok) {
  throw new Error('Could not load profile');
}

const profile = await response.json();
document.querySelector('#display-name').textContent = profile.displayName;
~~~

The HTML document contains fixed structure. The JavaScript file is also static code, with no user data strings concatenated into source. The JSON parser constructs the data object, and `textContent` displays the name as plain text.

This approach separates three responsibilities: the endpoint returns data as JSON, JavaScript processes the object, and the DOM API sets the content. JSON serialization does not automatically guarantee data is safe at every sink; if `profile.displayName` is later placed into `innerHTML`, XSS risk returns.

## 4. Passing Data via HTML Attributes When Appropriate

For small pieces of data needed at page load, `data-*` attributes read via `dataset` can be used. The template must auto-escape properly for the HTML attribute context, and the attribute must always be quoted:

~~~html
<div id="profile" data-display-name="{{ displayName }}"></div>
<p id="display-name"></p>
~~~

~~~js
const profileElement = document.querySelector('#profile');
const displayName = profileElement.dataset.displayName;
document.querySelector('#display-name').textContent = displayName;
~~~

The `{{ displayName }}` syntax is illustrative only; confirm your template engine has auto-escaping enabled for HTML attributes. Do not use syntax that marks HTML as safe such as `safe`, `raw`, or triple braces for this data.

Attribute encoding protects the HTML attribute boundary. When reading `dataset`, the browser returns the parsed attribute value; JavaScript receives an ordinary string. Afterward, you must still choose an appropriate sink: use `textContent` for text, validate URLs before assigning `href`, and never pass the data into `innerHTML`.

## 5. When Bootstrapping JSON in an HTML Document Is Necessary

Some applications need to embed initial state in the page to avoid an extra request. JSON can be placed in a `script` element with a data MIME type such as `application/json`, then read with `textContent` and `JSON.parse`.

However, `type="application/json"` does not make the HTML parser ignore `script` tag closing rules. The element is still parsed by the HTML parser as a script element with respect to tag boundaries. If the JSON contains `</script>`, it can still terminate the element early.

Insufficiently safe example:

~~~html
<script id="bootstrap" type="application/json">
  {{ JSON.stringify(initialState) }}
</script>
~~~

`JSON.stringify` creates valid JSON but does not automatically escape characters required by the HTML script context. Never assume valid JSON means safe for direct embedding in HTML.

If JSON must be embedded, use a framework helper or serializer designed specifically for the HTML script context. That serializer must ensure data strings cannot produce a `script` end tag when the HTML parser reads the document. A common technique is representing `<` as the JSON escape `\u003c`; when the JSON is parsed, the original value is restored.

Example illustrating safe serialization for the HTML script context:

~~~js
function serializeJsonForHtmlScript(value) {
  return JSON.stringify(value)
    .replace(/</g, '\\u003c')
    .replace(/>/g, '\\u003e')
    .replace(/&/g, '\\u0026')
    .replace(/\u2028/g, '\\u2028')
    .replace(/\u2029/g, '\\u2029');
}
~~~

Use the serializer's output inside the data element:

~~~html
<script id="bootstrap" type="application/json">
  SAFE_JSON_FROM_SERVER
</script>
~~~

~~~js
const element = document.querySelector('#bootstrap');
const initialState = JSON.parse(element.textContent);
~~~

The code above illustrates the concept; in real applications, prefer an official framework helper or a proven library for embedding JSON in HTML. If you implement a serializer yourself, carefully review escaping, Unicode line separator handling, non-JSON values, and behavior across runtime upgrades. Do not replace it with plain `JSON.stringify` or a generic JavaScript string escape function.

After parsing, the data remains untrusted. Read only required fields, validate the schema, and use safe sinks when rendering.

## 6. Avoid Inline Event Handlers and Hard-to-Control Nested Contexts

An attribute such as `onclick` creates a nested context: the HTML parser first processes the attribute value, and then the browser compiles its content into a JavaScript handler. If data is inserted into the handler string, it must satisfy both HTML attribute rules and JavaScript rules. Manually combining two encoders makes it very easy to get the order wrong or miss a layer.

Example to avoid:

~~~html
<button onclick="showMessage('USER_VALUE')">Open</button>
~~~

Register the handler in JavaScript and pass data through an attribute processed by an HTML attribute encoder or through a safe data structure:

~~~html
<button id="open-profile" data-profile-id="{{ profileId }}">Open</button>
~~~

~~~js
const button = document.querySelector('#open-profile');
button.addEventListener('click', () => {
  openProfile(button.dataset.profileId);
});
~~~

Keeping JavaScript source fixed avoids having to encode data as a code snippet. If `profileId` has a specific format, schema validation is still required; attribute escaping only protects HTML attribute syntax.

Other nested positions also need to be evaluated per parser: URLs inside HTML attributes, CSS inside `style` attributes, JSON inside HTML scripts, or JavaScript generated from templates. Identify the exact order in which parsers process the data and choose an encoder for each boundary. A better approach is usually eliminating one context layer through structured APIs.

## 7. Template Engines and Context-Aware Encoding

Not every template engine automatically selects the right encoder for every position. Some engines default to HTML-escaping only; some support context-aware escaping; some allow disabling escaping via special syntax. You must know the exact engine in use and where data is being inserted.

Principles when using templates:

- Keep auto-escaping enabled and keep template source under application control.
- Do not use `safe`, `raw`, triple braces, or equivalent helpers on untrusted input.
- Do not concatenate data into inline JavaScript content via string concatenation.
- Use a dedicated JSON serialization helper when data must be embedded into a script context.
- For HTML attributes, place values in quotes and apply attribute escaping.
- Avoid inline event handlers; register events from JavaScript.
- If the template engine does not support the required context, change how data is passed instead of guessing with a generic escape function.

Helper names like `escapeJs`, `escapeHtml`, or `json` are not sufficient to conclude safety. You must know which context the helper handles, whether it accounts for the surrounding HTML parser, and whether the framework guarantees the proper rendering order.

## 8. Common Mistakes

| Mistake | Why It Is Unsafe | Remediation |
|---|---|---|
| Using a JS string encoder and embedding into `<script>` | The HTML parser can close the script before the JS parser runs | Avoid inline data; if needed, use a serializer safe for the HTML script context |
| Using `JSON.stringify` and inserting directly into a script | Valid JSON can still contain `</script>` | Use a framework helper built specifically for HTML script embedding |
| HTML-escaping strings inside a script | Script data does not decode HTML character references like ordinary HTML text | Use a context-appropriate JSON/JS serializer |
| Assuming `type="application/json"` eliminates end-tag risk | The HTML parser still recognizes `</script>` | Escape `<` using a script-element-safe serializer |
| Using inline `onclick` with dynamic input | Values pass through both HTML attribute and JavaScript handler parsers | Use `addEventListener` and pass data separately |
| Using template `safe` or raw output | Disabling escaping can turn input into markup/scripts | Keep auto-escaping or sanitize HTML when clearly needed |
| Parsing JSON then passing fields into `innerHTML` | JSON parsing does not make data safe for HTML sinks | Use `textContent`, or a sanitizer if rich HTML is required |
| Testing only the initial page | Data can flow into widgets, modals, or other admin pages | Trace the entire source-to-sink path |

## 9. Testing HTML and JavaScript Boundaries

Testing must run through an actual browser or HTML parser, because checking encoded strings alone does not prove the parser will construct the intended DOM.

Cases to include:

- Strings containing `</script>` and case variants such as `</ScRiPt>`.
- Single quotes, double quotes, backticks, backslashes, and `${...}` when data may enter JavaScript strings or template literals.
- `<`, `>`, `&`, HTML entities, newlines, U+2028, and U+2029.
- JSON containing nested objects/arrays, empty strings, `null`, and Unicode values.
- Data placed in HTML text, quoted attributes, `data-*`, inline scripts, and `application/json` scripts.
- Stored content re-rendered in admin pages, modals, email previews, or widgets.

Verify results across multiple layers: whether the `script` element is closed prematurely, whether the DOM gains unexpected nodes, whether JavaScript runs properly, whether JSON parses back to the exact original values, and whether displayed data remains plain text. Do not merely assert that the response contains one specific escaped string; serializers may have multiple equivalent representations.

In code review, search for `innerHTML`, `document.write`, inline event handlers, template raw outputs, `<script>` tags with interpolation, and helpers marking content as safe. For each location, document which parser runs first, which parser runs next, and which encoder protects each boundary.

## 10. Implementation Checklist

- [ ] Do not embed dynamic data into JavaScript source when it can be passed via a JSON endpoint or DOM data API.
- [ ] Use static JavaScript files and `textContent` when only displaying data.
- [ ] Remember that the HTML parser processes `<script>` boundaries before the JavaScript parser; JS quotes do not protect against HTML end tags.
- [ ] Do not treat JavaScript string escaping, HTML escaping, and JSON serialization as interchangeable.
- [ ] If using `data-*`, enable HTML attribute auto-escaping, quote attribute values, and use safe sinks after reading.
- [ ] If embedding JSON in a script element, use a serializer designed for the HTML script context; do not use `JSON.stringify` alone.
- [ ] Confirm that even `type="application/json"` remains subject to the HTML parser's `script` element termination rules.
- [ ] Avoid inline event handlers; use `addEventListener`.
- [ ] Keep template sources fixed, keep auto-escaping enabled, and avoid `safe/raw` helpers on input.
- [ ] After parsing JSON, validate schemas and continue treating fields as untrusted data.
- [ ] Test script end tags, quotes, backticks, Unicode separators, and nested contexts in a browser.

When data resides inside JavaScript embedded in HTML, both JavaScript syntax and the boundaries recognized by the HTML parser must be protected. The most effective way to reduce bugs is keeping code static, transferring data via structured APIs, and inserting it into the DOM via text APIs. Only when embedding bootstrap data is genuinely required should a serializer dedicated to the HTML script context be used, and the parsed data must still be handled as untrusted input.
