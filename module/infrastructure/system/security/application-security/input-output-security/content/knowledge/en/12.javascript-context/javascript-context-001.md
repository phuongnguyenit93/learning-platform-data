# Do Not Insert Input into Inline Scripts

An inline script is a JavaScript snippet placed directly inside an HTML document, typically between script tags or inside an event attribute such as `onclick`. When user-controlled data is concatenated into these locations, the browser must parse the same content through multiple syntax layers: HTML first, then JavaScript. A string that is valid according to the application's schema can still break out of a JavaScript string or terminate the script element in HTML and produce unintended code.

The safe design approach is to keep data separate from code. Prefer loading data via a JSON API or using a framework's dedicated data-passing mechanism. If embedding data into HTML is unavoidable, it must be serialized and encoded specifically for the HTML script context, rather than concatenated manually or passed through a generic escape function.

## Learning Outcomes

After this lesson, you can:

- Explain why untrusted data must not be concatenated directly into inline scripts or event attributes.
- Distinguish between HTML, JavaScript, and JSON syntax when a browser parses a page.
- Choose safe ways to pass data via JSON APIs, data attributes, or JSON data blocks in HTML.
- Understand why `JSON.stringify` alone is not safe enough when the output is embedded in a script tag.
- Use template engines, DOM APIs, and Content Security Policy in their proper roles.
- Design tests for quotes, slashes, newlines, script closing sequences, and special Unicode characters.

## 1. Why Inline Scripts Are a Sensitive Context

The browser does not view the entire HTML document as a JavaScript string. The HTML parser first identifies elements, attributes, and the boundaries of the `script` tag. Only after that is the content inside the `script` element passed to the JavaScript parser.

For example, a page contains a script block:

~~~html
<script>
  const pageTitle = "Welcome";
</script>
~~~

In this snippet, the HTML parser treats the content between the opening and closing `script` tags as the raw text of the `script` element. The JavaScript parser then interprets that content as code. If the server replaces `Welcome` with user data without handling both layers properly, the data can alter the JavaScript structure or the HTML boundaries.

There are two classes of vulnerabilities to avoid:

- **JavaScript string injection:** Data breaks out of a JavaScript string, object literal, or expression and modifies the executed code.
- **HTML script termination:** Data contains a sequence that terminates the `script` element, causing the HTML parser to close the tag before the JavaScript parser processes the remainder.

The key point is that the JavaScript parser is not the first parser to see the content. Therefore, escaping quotes according to JavaScript syntax alone is not enough to protect the HTML boundary.

### Validation Does Not Solve This Problem

A name field might be validated as a string of at most 80 characters. The data can still contain quotes, slashes, line breaks, or strings that look like HTML tags. Those characters may be valid for a display name or free-form content, yet become dangerous if concatenated into code.

Validation verifies whether data conforms to the business contract. It does not turn data into safe JavaScript code. Keep validation and output encoding as two separate layers.

## 2. How Direct Input Insertion Causes Failures

### Concatenating Strings into JavaScript Literals

A server template might render a page like this:

~~~html
<script>
  const displayName = 'USER_VALUE';
  renderGreeting(displayName);
</script>
~~~

If `USER_VALUE` is replaced with a string containing a single quote, newline, or JavaScript syntax, it can close the literal and append a new expression. Limiting the length or rejecting a few characters is not a reliable fix; JavaScript strings have many escaping rules and ways to combine syntax.

Do not build literals by string concatenation. Do not use an HTML escape function to handle JavaScript strings. The two contexts have different rule sets.

### Using JSON.stringify and Concatenating Directly into a Script

A seemingly better approach is to serialize the data:

~~~html
<script>
  const bootstrapData = SERVER_SERIALIZED_JSON;
</script>
~~~

In this example, `SERVER_SERIALIZED_JSON` is a placeholder replaced by the server with the JSON serialization output. Quotes and slashes inside JSON strings are handled by the serializer. However, `JSON.stringify` does not automatically protect all HTML boundaries when the output is placed inside a `script` element.

For example, the data could contain:

~~~text
</script><script>runUnexpectedCode()</script>
~~~

The HTML parser recognizes the script closing sequence inside raw-text content before the JavaScript parser interprets the JSON string. The `script` element can terminate prematurely, turning the rest of the data into new markup. The fact that the string is inside JavaScript quotes or inside a `script` with `type="application/json"` does not disable this HTML parsing rule.

### Inline Event Attributes

Attributes such as `onclick`, `onerror`, or `onload` contain JavaScript code compiled and executed by the browser in an event context. For example:

~~~html
<button onclick="showMessage('USER_VALUE')">Open</button>
~~~

Here, the data passes through HTML attribute syntax and then through the event handler's JavaScript syntax. HTML attribute encoding alone does not make the string a safe JavaScript string. Avoid placing data in event attributes; register handlers from JavaScript files and pass data using DOM APIs.

## 3. Prefer Separating Data from Code

### Loading Data via a JSON API

This is usually the clearest option. HTML contains static UI markup; JavaScript calls an API to fetch data, parses the JSON using the browser's library, and uses the values via DOM APIs:

~~~javascript
const response = await fetch("/api/profile", {
  headers: { "Accept": "application/json" }
});

if (!response.ok) {
  throw new Error("Unable to load profile");
}

const profile = await response.json();

document.querySelector("#display-name").textContent =
  profile.displayName;
~~~

The API returns JSON using a standard serializer and declares an appropriate `Content-Type`, typically `application/json; charset=utf-8`. The client receives the values as data. `textContent` renders the content as plain text instead of asking the browser to parse the string as HTML.

This approach also establishes a clear boundary between data endpoints and UI code. Still, every subsequent point of use must be handled according to its context. If `profile.displayName` is later passed into `innerHTML`, XSS risk still arises.

### Using Data Attributes for Simple Values

For a few small values that need to be available in the DOM, `data-*` attributes can be used:

~~~html
<div
  id="profile"
  data-user-id="{{ userId }}"
  data-display-name="{{ displayName }}">
</div>
~~~

This is only safe if the template engine encodes properly for the HTML attribute context and the values are placed inside quoted attributes. Do not disable auto-escaping or use raw syntax. When reading the data, use `dataset`:

~~~javascript
const profileElement = document.querySelector("#profile");
const userId = profileElement.dataset.userId;
const displayName = profileElement.dataset.displayName;

document.querySelector("#display-name").textContent = displayName;
~~~

Do not use data attributes to hold code snippets, arbitrary HTML, or large objects. Values still require schema validation and server-side authorization. When placing a value into a URL, check the scheme/host against policy; when rendering, continue using appropriate DOM APIs.

### Using a Dedicated JSON Data Block When Bootstrapping Is Truly Needed

Some applications need to send initial data along with the HTML to avoid an extra request. A `script` element with `type="application/json"` can be used as a data container:

~~~html
<script id="bootstrap-data" type="application/json">
  SAFE_JSON_DATA
</script>
~~~

JavaScript reads the content as text and then parses it:

~~~javascript
const dataElement = document.getElementById("bootstrap-data");
const bootstrapData = JSON.parse(dataElement.textContent);
~~~

This element does not execute its content as JavaScript, but the HTML parser still applies raw-text rules to the `script` element. A `script` closing sequence can still terminate the element before `JSON.parse` is called. Therefore, `SAFE_JSON_DATA` must be produced by a serializer dedicated to JSON embedded in HTML, which handles characters significant to the HTML parser.

Do not replace `SAFE_JSON_DATA` with plain `JSON.stringify` and assume `type="application/json"` is safe enough.

## 4. If Embedding JSON in an HTML Script Is Unavoidable

Prefer a helper maintained by your framework or security library that is specifically designed for embedding JSON in HTML documents. The helper needs to do two things:

1. Serialize the object into valid JSON using a standard serializer.
2. Encode characters that can affect the HTML parser in a raw-text script context, especially the opening character of a script closing sequence.

A common implementation is to convert the less-than character into a JSON Unicode escape; for example, `<` is represented as the six-character sequence `\u003C`. When the HTML parser reads the script content, it no longer encounters the opening character of a closing tag; when `JSON.parse` reads the data, the Unicode escape is restored to the original character.

Example illustrating the processing principle:

~~~javascript
function serializeJsonForHtmlScript(value) {
  return JSON.stringify(value)
    .replace(/</g, "\\u003C")
    .replace(/>/g, "\\u003E")
    .replace(/&/g, "\\u0026")
    .replace(/\u2028/g, "\\u2028")
    .replace(/\u2029/g, "\\u2029");
}
~~~

This is an illustrative example, not a library replacement for a framework's security helper. In real applications, use a serializer designed and tested for the exact context, keep it updated with the framework, and verify browser behavior. Do not extend a single shared escape function across HTML, JavaScript, URLs, and JSON.

If data is placed inside an executable script, avoid constructing code from strings. Pass JSON as separate data and parse it with `JSON.parse`. Whenever possible, loading data from a separate API reduces the complexity of the HTML/script boundary.

### Characters to Watch Out For

- Single and double quotes can close a JavaScript literal.
- Backslashes can alter how the next character is escaped.
- CR, LF, and control characters can break strings or formatting.
- The script closing sequence is case-insensitive under HTML rules and can appear inside JSON values.
- U+2028 and U+2029 previously caused differences between JSON and JavaScript handling in some older runtimes; embedded serializers should handle them as required for compatibility.
- Ampersands and other characters can have special meaning in other HTML contexts, so do not use a single universal escape set.

## 5. Template Engines and Frameworks

Template engines can automatically escape data, but auto-escape modes typically depend on the template context. A value placed in HTML text, an HTML attribute, a JavaScript literal, or a URL requires different rules.

Check your framework documentation for specific helpers for:

- HTML text and attributes.
- JSON serialization for bootstrap data or script elements.
- URLs and query parameters.
- DOM insertion and rich text content.

Avoid protection-disabling features such as `raw`, `safe`, `unescaped`, or `dangerouslySetInnerHTML` when values are still user-controlled. A helper's name alone is not enough to prove safety; you must understand which context it encodes for and test the actual HTML output.

Do not write a helper named `escape()` and use it everywhere. Function names should reflect their target context, such as `serializeJsonForHtmlScript` or `encodeHtmlAttribute`, and should only be used in that corresponding context.

### Do Not Put Data into Event Handlers

Register event listeners from JavaScript code:

~~~javascript
const button = document.querySelector("#open-profile");

button.addEventListener("click", () => {
  openProfile(profileId);
});
~~~

The handler code is static code controlled by the application. The `profileId` value is passed as a data parameter. The server must still authenticate the caller and check permissions on the target profile; passing parameters safely is not authorization.

## 6. DOM Sinks After Receiving Data

Separating data from inline scripts only protects one stage. Once data reaches the client, use the appropriate DOM API:

| Need | Preferred API | Avoid |
|---|---|---|
| Render plain text | `textContent`, `createTextNode` | `innerHTML` with untrusted strings |
| Set input value | `value` | Concatenating HTML strings to build inputs |
| Create elements | `createElement`, `appendChild` | Concatenating markup strings |
| Assign URLs | Parse URL, check scheme/host, then assign `href`/`src` | Trusting user-submitted URLs without validation |
| Rich text HTML | Dedicated allowlist sanitizer before using an HTML sink | Treating JSON or HTML escaping as a sanitizer |

If the product needs users to enter rich text content, use a maintained sanitizer with an allowlist of tags, attributes, and URL schemes. Even after sanitization, treat the content as constrained HTML and inspect every other output location. Do not pass sanitized HTML into a JavaScript or URL context.

## 7. Content Security Policy as an Additional Defense Layer

Content Security Policy (CSP) helps restrict script sources and how scripts execute. A policy with nonces or hashes can allow server-trusted scripts while blocking many unauthorized scripts. However, CSP does not make interpolating input into inline scripts safe.

If a script with a valid nonce already contains untrusted data concatenated as code, the browser can still execute that code with the privileges of the trusted script. A nonce is not an output encoder.

Implementation principles:

- Prefer external scripts with explicit source policies.
- Use per-response random nonces or hashes for static scripts when required by the architecture.
- Avoid `unsafe-inline` and `unsafe-eval` unless there is a clearly evaluated justification.
- Do not rely on CSP as a substitute for safe serialization, output encoding, or DOM APIs.
- Trusted Types can be used to control certain DOM XSS sinks in supported browsers; this is also an additional layer and does not protect against concatenating data into HTML scripts on the server.

CSP is helpful if another bug still occurs, but keeping data separate from code remains the primary control.

## 8. Complete Example: Bootstrapping Profile Data

### Risky Design

The server generates the page by substituting data directly into an inline script:

~~~html
<script>
  const profile = {
    name: 'SERVER_NAME',
    description: 'SERVER_DESCRIPTION'
  };

  renderProfile(profile);
</script>
~~~

This design mixes data with code. Quotes, backslashes, newlines, or script closing sequences can alter how parsers interpret the page. Using a raw template to bypass automatic escaping increases the risk further.

### Preferred Design: JSON API

HTML:

~~~html
<h1 id="profile-name"></h1>
<p id="profile-description"></p>
<script src="/assets/profile-page.js" defer></script>
~~~

External JavaScript:

~~~javascript
async function loadProfile() {
  const response = await fetch("/api/profile");

  if (!response.ok) {
    throw new Error("Unable to load profile");
  }

  const profile = await response.json();

  document.getElementById("profile-name").textContent =
    profile.name;
  document.getElementById("profile-description").textContent =
    profile.description;
}

loadProfile();
~~~

The server serializes the response using a JSON serializer and returns only fields permitted for public exposure. The client receives the object and then displays the fields as plain text using `textContent`. If rich text needs to be displayed, process it with a dedicated sanitizer and a controlled sink.

### Bootstrap Design: Safe JSON Data Block

If data is needed immediately when the HTML loads, the server can render a JSON data block using a dedicated helper:

~~~html
<script id="profile-data" type="application/json">
  SAFE_JSON_FOR_HTML_SCRIPT
</script>
<script src="/assets/profile-page.js" defer></script>
~~~

External JavaScript:

~~~javascript
const node = document.getElementById("profile-data");
const profile = JSON.parse(node.textContent);

document.getElementById("profile-name").textContent = profile.name;
document.getElementById("profile-description").textContent =
  profile.description;
~~~

`SAFE_JSON_FOR_HTML_SCRIPT` must be the output of a serializer dedicated to the HTML script context that handles `script` tag boundaries. Do not use plain `JSON.stringify` or ordinary HTML escaping to generate it. A JSON data block does not execute JavaScript, but it still falls under HTML script raw-text parsing.

## 9. Testing Against Inline Script Injection

Testing must verify both parser layers: the HTML parser does not create unintended elements, and JavaScript receives the exact original data after deserialization.

### Test Payload Suite

Use test data in a testing environment, such as:

- Single and double quotes.
- Backslashes and escape sequences.
- CR, LF, TAB, and other control characters.
- Strings resembling a `script` closing tag in various upper/lower-case combinations.
- Strings containing new `script` tags or event attributes.
- Ampersands, less-than signs, and greater-than signs.
- U+2028 and U+2029.
- Combining Unicode characters, emojis, and RTL characters.
- Empty strings, `null`, long values, and wrong data types.

Do not check the response text solely by searching for a dangerous substring. Run the page in a browser test or DOM testing environment to verify:

- No new `script` elements or event handlers are created from the data.
- Static JavaScript code executes properly and is not altered by the data.
- Bootstrap JSON parses into a value equivalent to the original data.
- Text is rendered via `textContent` and not interpreted as markup.
- The API rejects invalid data types according to its schema.
- CSP is sent properly and is not the sole line of defense.

### Regression Testing

When changing template engines, serializers, frameworks, or runtime versions, rerun the test cases above. Pay particular attention to testing serializers for JSON embedded in HTML, because a minor escaping change can re-expose the script boundary. Review templates containing raw HTML, inline scripts, and event handlers as sensitive hotspots.

## 10. Common Mistakes and Fixes

| Mistake | Why It Is Unsafe | Fix |
|---|---|---|
| Concatenating input into a JavaScript string | Data can close the literal and alter code | Pass data via an API or dedicated serializer |
| Escaping quotes only | Misses backslashes, newlines, and HTML script termination | Do not build code manually; use safe JSON data transport |
| Using `JSON.stringify` and inserting directly into a script | A JSON serializer does not protect the HTML raw-text boundary | Use a tested JSON-for-HTML-script helper |
| Assuming `type="application/json"` eliminates risk | The HTML parser still recognizes the closing `script` tag | Encode JSON content for the HTML script context |
| Using HTML escape for JavaScript | Escaping for the wrong context | Choose an API/serializer matching the target context |
| Putting input into `onclick` or `onerror` | Attribute content is interpreted as code | Register `addEventListener` from static code |
| Using `innerHTML` after fetching JSON | Data becomes HTML again | Use `textContent`, or an allowlist sanitizer when rich text is needed |
| Relying on CSP nonces to legitimize interpolated scripts | A trusted script can still contain code constructed from input | Keep data separate from code and encode for the proper context |
| Logging raw payloads during tests | Can cause log injection or data leakage | Log request IDs and test outcomes; escape/mask payloads |

## 11. Design and Code Review Checklist

- [ ] Request, database, or partner data is not concatenated directly into inline scripts.
- [ ] Input is not placed into event attributes such as `onclick`, `onerror`, or `onload`.
- [ ] JSON APIs or properly HTML-attribute-encoded data attributes are preferred.
- [ ] If a JSON data block is used, a dedicated serializer handles characters affecting HTML script raw-text parsing.
- [ ] Plain `JSON.stringify` is not treated as sufficient protection for data embedded in scripts.
- [ ] HTML escaping, URL encoding, and JavaScript escaping are not used interchangeably.
- [ ] The template engine keeps auto-escaping enabled; raw/unsafe points are reviewed individually.
- [ ] Data received on the client is inserted into the DOM using `textContent` or safe APIs.
- [ ] URLs are parsed and checked against policy before assigning `href`/`src`.
- [ ] Rich text is only passed to an HTML sink after an appropriate allowlist sanitizer.
- [ ] CSP uses nonces/hashes and restrictive policies as an additional defense layer.
- [ ] Tests cover quotes, backslashes, newlines, script closing sequences, U+2028/U+2029, and Unicode.
- [ ] Browser tests confirm no unintended scripts, event handlers, or markup are created.
- [ ] Test logs do not store sensitive payloads or raw control sequences.

## Conclusion

Not inserting input into inline scripts directly reduces XSS and script injection risks caused by mixing data with code. Prefer loading data via JSON APIs, using properly context-encoded data attributes, or relying on a framework's safe bootstrapping mechanism. If embedding JSON into an HTML script is necessary, use a dedicated serializer that protects the HTML raw-text boundary; `JSON.stringify` alone is not enough. Continue applying safe DOM APIs, schema validation, server-side authorization, and CSP as additional layers of defense.
