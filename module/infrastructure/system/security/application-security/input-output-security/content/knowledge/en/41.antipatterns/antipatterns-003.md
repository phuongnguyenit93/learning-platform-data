# Believing Input Validation Eliminates the Need for Output Encoding

This lesson belongs to the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** module, in the **Anti-pattern** chapter. It examines a common misconception: assuming that data that has passed input validation can be placed directly into HTML, JavaScript, URLs, CSS, or the DOM without output encoding. Validation and output encoding solve two different problems. Validation checks whether data satisfies the input contract and business rules; output encoding ensures data is safely represented in the rendering context instead of becoming syntax or executable code.

A business-valid string can still contain special characters. Display names, titles, descriptions, addresses, search queries, or filenames may contain quotes, angle brackets, slashes, or Unicode characters. Such values are not necessarily invalid input, yet they can alter HTML or JavaScript structure if concatenated unsafely into output. Therefore, keep validation at input boundaries and apply context-specific encoding at output points.

## 1. Anti-pattern: Validate Once and Trust Data Everywhere

A common processing flow:

1. An API receives a string from the user.
2. A validator checks length, format, or allowed characters.
3. The application stores the string in the database.
4. An HTML page retrieves that string for display.
5. The developer assumes the string is already valid and concatenates it directly into HTML.

Step 5 is wrong. Validation can prove a string meets certain business rules, but it does not prove the string is safe in every output context.

For example, a display name like **An & Bình** may be completely valid. When placed in an HTML text node, the ampersand must be encoded so the browser displays the character accurately. If the same string is placed into a JavaScript string, escaping rules differ. If placed into a URL query parameter, per-component URL encoding is required. No single validation check or single encoding function fits every position.

Treat validation and output encoding as two independent checkpoints in the data flow:

- Input validation: does the data match the required type, structure, value domain, and business rules?
- Output encoding: is the data safely represented in the target context?
- Authorization: does the principal have permission to view or act on the resource?
- Sanitization: if a subset of active content is allowed, have dangerous parts been removed per policy?

Never skip any checkpoint merely because another checkpoint has already run.

## 2. Validation Is Not a Complete Defense Against XSS

Input validation typically checks:

- Data types and schemas.
- Minimum/maximum lengths.
- Numeric ranges or enums.
- Formats for emails, dates, and identifiers.
- Permitted values per business rules.
- Cross-field relationships.
- Element counts, nesting depth, and size limits.

These checks are critical for rejecting malformed data, reducing parser attack surface, and protecting business invariants. However, they do not dictate how a browser parses a string when placed into HTML, attributes, scripts, URLs, or CSS.

For example, a display name field may permit letters, spaces, apostrophes, and hyphens. Even after passing validation, the value must still be encoded when rendered. A description field may allow broad Unicode text; that does not make it safe to concatenate into HTML.

Do not expand validation into a character blacklist such as "forbid all angle brackets" just to mitigate XSS. This corrupts legitimate data, fails to cover every context, and is easily bypassed through encoding or parser behavior. Validate for business rules, then encode properly at the sink.

## 3. The Same Data Has Multiple Output Contexts

A single value may flow through multiple components and be rendered in several places:

| Context | Example location | Appropriate control |
|---|---|---|
| HTML text | Content between two tags | HTML text encoding or safe text binding. |
| HTML attribute | Attribute value inside a tag | Attribute encoding and quoted attributes; avoid dangerous attributes. |
| URL component | A query parameter or path segment | URL component encoding; check scheme/host when building URLs. |
| JavaScript | Data inside a script | Avoid inline data; use a proper serializer or pass data via safe DOM/API. |
| CSS | Value in style attribute or stylesheet | Avoid arbitrary string concatenation; use property/value allowlists and proper APIs. |
| JSON | API response | JSON serializer; when embedded in HTML, still handle HTML context. |
| Rich HTML | User-formatted content | Allowlist-based HTML sanitizer, then render per policy. |

A string encoded for HTML text is not automatically safe in JavaScript, URLs, or CSS. Nor can you encode once upon receiving the request and store the encoded result for use everywhere. The output context is only known when the application decides where to render the data.

## 4. Failure Example: Validation Passes Yet HTML Structure Breaks

Suppose the application only checks that the display name is non-empty and at most 80 characters:

~~~java
public record ProfileRequest(
    @NotBlank
    @Size(max = 80)
    String displayName
) {}
~~~

This validation fits the data contract. However, if the page is built by string concatenation:

~~~java
String html = "<p>Hello " + profile.displayName() + "</p>";
~~~

then the data can be parsed by the browser as markup. A length limit does not block characters with HTML syntactic meaning. Even a very short payload can modify the DOM or create active elements.

The right approach is using a template engine with auto-escaping and safe output binding:

~~~html
<p th:text="${profile.displayName}">Display Name</p>
~~~

In a real template, the Thymeleaf expression must reference the model variable according to the framework's syntax. The `th:text` attribute renders the value as text and applies appropriate escaping. Do not substitute `th:utext` for untrusted data, as it renders raw HTML. If the product requires rich text, a dedicated sanitizer with a clear tag/attribute allowlist is needed.

## 5. HTML Text Context vs. Attribute Context

The HTML parser distinguishes text nodes from attributes. Each position has different syntax rules.

HTML text:

~~~html
<p>Hello USER_VALUE</p>
~~~

Attribute:

~~~html
<input value="USER_VALUE">
~~~

For text nodes, the encoder must encode significant characters such as ampersands and angle brackets. For attributes, in addition to encoding, place the value inside quotes and avoid placing data into event handlers, `style`, `srcdoc`, or attributes with execution semantics.

Do not invent an encoder by manually replacing a few characters. Use a context-aware encoding library or a properly configured template engine. The encoder must match the parser context and be applied at render time.

A quoted `title` or `value` attribute still requires attribute encoding. Quotes do not make an untrusted string safe. In particular, never place data into event attributes such as `onclick`, `onerror`, or `onload`; those positions create a JavaScript context.

## 6. JavaScript Context: Avoid Embedding Input Directly into Scripts

A frequent mistake is concatenating validated data into inline JavaScript:

~~~html
<script>
  const displayName = "USER_VALUE";
</script>
~~~

If the data contains quotes, backslashes, or script-terminating sequences, it can break the intended syntax. The HTML parser handles the `<script>` tag with its own rules; escaping only for JavaScript strings may not protect the HTML boundary.

Prefer not embedding dynamic data into inline scripts. Safer alternatives:

- Load data through a JSON-returning API and parse with a JSON parser.
- Attach data to the DOM via text nodes or safe properties.
- Use `data-*` attributes encoded by the template engine for HTML attribute context, then read via DOM APIs.
- If embedding JSON into HTML is unavoidable, use a dedicated serializer and template mechanism designed to protect both the script and HTML boundaries; never manually concatenate JSON strings.

DOM example:

~~~javascript
const nameNode = document.querySelector("#profile-name");
nameNode.textContent = profile.displayName;
~~~

`textContent` creates a text node and does not parse the string as HTML. `innerHTML` parses markup and is therefore unsuitable for untrusted text data.

## 7. URL Context: Encode Components and Check Destinations

A URL consists of scheme, authority, path, query, and fragment. When user data becomes part of a URL, encode the specific component rather than blindly encoding the entire URL.

Example creating a query parameter in Java:

~~~java
String query = URLEncoder.encode(searchTerm, StandardCharsets.UTF_8);
URI uri = URI.create("https://search.example.test/results?q=" + query);
~~~

This example illustrates a query component. For path segments, fragments, or complex URIs, use dedicated APIs to build each part. `URLEncoder` in Java implements form encoding for query-style data; do not treat it as a universal encoder for all URL contexts.

Encoding does not verify whether a URL is safe to navigate to. If the user supplies a target URL, parse and check scheme, hostname, port, and redirect policy. For instance, `javascript:` can be a dangerous scheme in certain sinks; a syntactically valid URL does not mean navigation is permitted.

When placing a URL into an HTML attribute like `href`, two layers apply: validate the URL/scheme per policy and attribute-encode when rendering. URL-encoding a query component alone is not enough to place the full URL into HTML.

## 8. CSS Context: Do Not Concatenate Strings into Styles

Untrusted data can end up in `style` attributes, `<style>` tags, or dynamic stylesheets. CSS has its own syntax, URL functions, and ways of altering the UI.

Do not do this:

~~~html
<div style="color: USER_VALUE">Content</div>
~~~

Even if the string is length-bounded or restricted to a wide character set, arbitrary CSS concatenation remains hard to control. If the application lets users pick a color, use an enum or a color-code allowlist in a defined format; assign via a property API or safe template binding.

Example:

~~~javascript
const allowedColors = new Set(["navy", "teal", "gray"]);
const color = allowedColors.has(userChoice) ? userChoice : "gray";
element.style.color = color;
~~~

This validates against a specific CSS value domain. Other properties need corresponding policies. Do not let users supply arbitrary CSS blocks unless a dedicated sanitizer and isolation environment are in place.

## 9. JSON Serialization Does Not Replace HTML Encoding

APIs commonly return JSON:

~~~java
return ResponseEntity.ok(profileResponse);
~~~

Spring/Jackson serializes objects to JSON, handling quotes, backslashes, and control characters according to JSON syntax. This is required for the client to parse the data properly.

However, if the frontend receives JSON and assigns a field into `innerHTML`, JSON serialization does not protect the HTML sink. The data is still a string and can become markup when interpreted by the DOM parser.

Example:

~~~javascript
const response = await fetch("/api/profile");
const profile = await response.json();

document.querySelector("#profile-name").textContent =
  profile.displayName;
~~~

This uses a JSON parser for the response and a text sink for the DOM. Replacing `textContent` with `innerHTML` switches contexts and requires a different design; you cannot rely on the API returning `application/json` to claim safety.

JSON encoding protects JSON syntax. HTML encoding protects HTML contexts. Safe DOM sinks avoid parsing strings as markup. These three cannot substitute for one another.

## 10. Encode at the Sink, Not Early on Input

Avoid storing HTML-encoded values in the database and reusing them everywhere. That data may need to appear in JSON, email, CSV, HTML text, attributes, or URLs. Early encoding mutates data for an unknown context and can introduce double encoding.

For example, the user enters **A & B**. If HTML-encoded before saving, the database stores **A &amp; B**. When rendered in a text context, the template engine encodes the ampersand again, and the browser may show literal entity strings instead of the intended text. When returned in JSON, the value is no longer the original data either.

Rules:

1. Validate input against schema and business rules.
2. Store normalized data according to the canonical data model if needed.
3. When writing to a sink, identify the specific context.
4. Encode or use a safe API appropriate for that context.
5. Avoid multi-round decode/encode cycles and do not trust data merely because it was encoded elsewhere.

Canonicalization and output encoding serve different purposes. Canonicalization brings data representation to a standard form for comparison/checking; output encoding represents data safely for the target parser. Never use one step in place of the other.

## 11. There Is No Single Escape Function for All Contexts

Function names like `escape`, `sanitize`, `encode`, or `safeString` are often overly generic. An HTML escape function cannot substitute for a URL component encoder or a JavaScript encoder.

Flawed design example:

~~~java
String safe = escape(userInput);
html.append("<a href=\"" + safe + "\">Open</a>");
script.append("const value = '" + safe + "';");
~~~

It is unclear which context `escape` encodes for, and the same output is used across two distinct parsers. This signals an unsafe abstraction.

Name APIs after their exact context and purpose, or better yet, use template engine/DOM APIs that handle binding automatically:

- HTML text output.
- HTML attribute output.
- URL query/path component.
- JavaScript data serialization.
- CSS property allowlist.
- JSON serialization.
- Rich HTML sanitization.

Do not create a generic wrapper returning a `SafeString` type unless the type specifies which context it is safe for. If a framework provides safe types, understand the trust boundary and how they are applied.

## 12. Sanitization Differs from Validation and Output Encoding

Sanitization is typically applied when a product wants to accept a subset of active content, such as rich text with bolding, links, or lists. A sanitizer parses HTML via a DOM/tokenizer model and strips tags, attributes, schemes, or structures outside an allowlist.

Comparison:

| Control | Goal | Example |
|---|---|---|
| Validation | Accept data satisfying schema/business rules | Email matches format, name within length limit. |
| Canonicalization | Normalize representation before comparison or policy check | Normalize Unicode to the chosen form. |
| Sanitization | Preserve a subset of permitted structure | Allow only `p`, `strong`, `em`, `a` and safe attributes. |
| Output encoding | Prevent data from becoming syntax in a parser context | Encode strings before rendering into HTML text. |

If a field is only plain text, no HTML sanitizer is needed; use a text sink and output encoding. If a field is permitted to hold rich HTML, use a maintained sanitizer with an explicit allowlist, and still render in the proper context.

Do not use regex to strip tag-like strings. HTML has complex parser states, entities, attributes, and namespaces; simple regexes do not replace an HTML sanitizer.

## 13. Rich HTML: Sanitize by Allowlist and Preserve Context

A product such as an article editor may need to allow certain HTML formatting. In that case, output-encoding everything would display markup as literal text and lose formatting. Yet rendering raw HTML is dangerous.

Proper design:

1. Parse content with an appropriate HTML sanitizer.
2. Allowlist required tags, such as `p`, `strong`, `em`, `ul`, `ol`, `li`, `blockquote`.
3. Allowlist minimal attributes, such as validated `href`.
4. Block event handlers, arbitrary styles, `script`, `iframe`, `object`, `embed`, and disallowed URL schemes.
5. Enforce a separate policy for URLs in attributes.
6. Update the sanitizer and tests across version upgrades.
7. Do not pass sanitized content into JavaScript, CSS, or other attributes as if it were safe everywhere.

An HTML sanitizer returns a representation permitted to render as HTML under the chosen policy. It does not make content safe for every parser context.

## 14. Template Engines: Auto-Escaping Has Context Limits

Modern template engines typically offer auto-escaping for certain positions, but developers must understand the engine and syntax in use.

Thymeleaf example:

~~~html
<p th:text="${profile.displayName}">Name</p>
~~~

In a real template, the Thymeleaf expression must reference the model variable using framework syntax. The `th:text` attribute renders the value as text. Conversely, `th:utext` renders HTML unescaped. Do not use it for user content unless it has passed through a properly configured HTML sanitizer.

Some template engines distinguish HTML, JavaScript, and CSS template modes. Auto-escaping in HTML text mode does not mean a variable is properly encoded when inserted into inline scripts or styles. Check engine documentation, template mode, context, and version. Avoid disabling escaping globally or using raw/unescaped syntax just to fix display issues.

Do not build templates via string concatenation outside the engine and assume auto-escaping still applies.

## 15. React and the DOM: Choose Safe Sinks

Frontend frameworks typically provide APIs that render strings as text by default. React example:

~~~jsx
function ProfileName({ name }) {
  return <p>{name}</p>;
}
~~~

JSX text interpolation is rendered by React as text, so strings do not automatically become HTML. However, APIs that actively render raw HTML such as `dangerouslySetInnerHTML` require a dedicated sanitizer and policy.

In plain DOM manipulation, prefer:

~~~javascript
element.textContent = untrustedValue;
input.value = untrustedValue;
element.setAttribute("title", untrustedValue);
~~~

For attributes, still verify the attribute name and avoid dangerous sinks such as event handlers or `srcdoc`. Do not call `setAttribute` with an arbitrary attribute name controlled by the user.

Avoid:

~~~javascript
element.innerHTML = untrustedValue;
document.write(untrustedValue);
eval(untrustedValue);
new Function(untrustedValue);
~~~

These APIs can parse or execute content. If rich HTML insertion is needed, use a sanitizer and an API designed to accept sanitized fragments; never pass raw strings directly into the sink.

## 16. Output Encoding Does Not Replace Authorization

A page can be perfectly encoded and still return data to the wrong person. Output encoding prevents data from altering syntax or executing code; authorization determines whether the principal is allowed to see the data.

Example of an API returning another user's profile:

- The JSON serializer encodes the response properly.
- The frontend renders it with `textContent`.
- There is no XSS from the displayed string.
- Yet if the server fails to check profile access permissions, the data is still exposed.

Therefore, check resource permissions before building the response. Then serialize and encode for the right context. Never treat "already encoded" as proof that data is authorized for disclosure.

## 17. Output Encoding Does Not Replace Input Validation

The reverse also holds. Output encoding does not verify whether data is valid under business rules. A string can be safely HTML-encoded yet still contain an invalid email, a negative amount, an out-of-range ID, or an invalid filename.

For instance, if a user submits an amount as a string, HTML encoding does not ensure the number parses cleanly, stays within bounds, or avoids business logic errors. Validate types and value domains on input, then encode on output.

Do not skip validation on the grounds that the template engine escapes output. Auto-escaping only handles rendering; it does not enforce schemas, authorization, or business invariants.

## 18. Stored XSS: Valid Data Today Can Be Dangerous in Another Sink

Stored XSS happens when data is saved and later displayed to users. Validation usually occurs at write time, yet data may be rendered across multiple pages and contexts.

Examples:

- A display name is saved and rendered in HTML text.
- A description is rendered on an admin page.
- A search query is embedded into an analytics script.
- A filename is placed in a title or download link.
- A field is exported to an HTML email or dashboard.

The same field may be consumed by different sinks. Encoding at write time cannot guarantee every consumer shares the same context. Store canonical data; each consumer encodes at its output point.

When updating frontends or templates, review every place a field is used. Data that previously appeared only as text might later be reused in an attribute or JavaScript.

## 19. Double Encoding and Out-of-Order Decoding

Encoding twice can cause data to display incorrectly. Decoding an already encoded value can reintroduce syntactic characters prior to rendering. Both issues typically emerge when an application does not clearly track data state.

Example:

- Input is HTML-encoded on receipt.
- The template engine automatically encodes it again.
- The UI shows literal entities instead of the expected characters.
- A developer adds a decoding step to fix the display.
- The decoded data is rendered into a sink without encoding.

Avoid alternating encode/decode patterns. Store business data in canonical form, identify the sink, and let the right encoder run once at output. If data comes from a legacy system stored encoded, perform a controlled migration/normalization instead of blindly decoding on every request.

Do not trust markers or variable names like `safeHtml`, `escapedValue`, or `cleanInput` without knowing what created them and which context is guaranteed.

## 20. Encoding Must Follow All Data Transformations

If the application formats, concatenates, truncates, or transforms a value after encoding, that operation can break the safety guarantee.

Unsafe example:

1. Encode a string for HTML.
2. Append a user-supplied fragment.
3. Put the result into HTML without encoding the new part.

Or:

1. Encode a query component.
2. Decode it.
3. Concatenate it into a URL.
4. Put the URL into an HTML attribute without attribute-encoding.

The rule is to perform validation, canonicalization, and business transformations first; finally, right at the sink, encode or use a context-safe API. If any step after output encoding alters content, re-evaluate all guarantees.

## 21. Canonicalization and Validation Do Not Guarantee Safe Output

Canonicalization can normalize Unicode, percent-encoding, path separators, or other representations for consistent policy checks. It prevents checking one representation while processing another.

However, after canonicalization, data may still contain special characters meaningful in HTML/JavaScript/URLs. Canonicalization does not encode data for the target parser.

For instance, accented personal names, Unicode combining characters, or ampersands can remain valid data after normalization. When rendered in HTML text, HTML encoding is still needed. When building a URL, URL component encoding and URL policy are still needed.

General order:

1. Decode once according to the protocol.
2. Canonicalize if required by business/security policy.
3. Validate schema and business rules.
4. Store/transform canonical data.
5. Authorize before disclosing or acting on a resource.
6. Encode or use a safe sink according to output context.

## 22. End-to-End Java Example: Validate on Input, Encode on Render

Input DTO:

~~~java
public record CreateCommentRequest(
    @NotBlank
    @Size(max = 2000)
    String body
) {}
~~~

Controller receiving JSON and saving business data:

~~~java
@PostMapping(
    value = "/api/comments",
    consumes = MediaType.APPLICATION_JSON_VALUE,
    produces = MediaType.APPLICATION_JSON_VALUE
)
CommentResponse create(@Valid @RequestBody CreateCommentRequest request) {
    Comment saved = commentService.create(request.body());
    return CommentResponse.from(saved);
}
~~~

When rendering with a template:

~~~html
<article>
  <p th:text="${comment.body}">Content</p>
</article>
~~~

Validation bounds the content per contract; the template renders it as text and escapes for the HTML context. If the same comment is returned via JSON, use a standard serializer. If the frontend displays JSON, use a text sink. If the product wants to allow rich text, pass it through an allowlist-based HTML sanitizer and separate the rich HTML field from plain text.

Do not encode `body` in the controller before saving. The controller does not know how many sinks or contexts will consume that data in the future.

## 23. Test by Context, Not Only the Validator

A test confirming that a validator rejects bad input does not prove output encoding is correct. You must test the full path from accepted data to the actual sink.

| Test | Data/condition | Expected result |
|---|---|---|
| Valid input with special chars | Name containing ampersand or quotes | Accepted by business rules and rendered as text. |
| HTML text sink | String containing markup characters | Browser creates a text node, no unintended elements. |
| HTML attribute | String containing quotes/control chars | Attribute preserves safe value without breaking out of quotes. |
| JavaScript data | String containing quotes, backslashes, or script-closing chars | Does not break syntax or create executable script. |
| URL component | Query value with spaces, ampersand, Unicode | Component is encoded; URL scheme/host follow policy. |
| CSS value | Value outside enum | Rejected or safe fallback used. |
| JSON response | String containing quotes and control characters | JSON parses cleanly; frontend uses a safe sink. |
| Rich HTML | Non-allowlisted tag/attribute | Sanitizer strips it; permitted structure still works. |
| Stored data | Data stored and rendered on multiple pages | Each sink applies appropriate encoding. |
| Double encoding | Value stored in canonical form | No repeated encode/decode corrupting display. |
| Template raw output | Untrusted field in raw/unescaped template syntax | Forbidden or sanitizer enforced. |

Use browser integration tests to inspect the DOM after rendering. Assert that values display as text and do not create unintended nodes, event handlers, or navigation. Do not merely compare HTML source strings; the browser parser may process markup differently from simple string checks.

## 24. Safe Testing with Markers and Sinks

Use synthetic markers to test each context. Example:

~~~text
HTML marker: <tag-marker>
Quote marker: " ' &
URL marker: ?a=1&b=2
Unicode marker: é / é
Script boundary marker: </script>
Control marker: tab and newline
~~~

Do not use production payloads or personal data in tests. For each marker, verify:

- The validator accepts/rejects strictly per the business contract.
- The template engine or DOM API produces output appropriate for the context.
- No unexpected elements, attributes, scripts, or navigation appear.
- The JSON parser still reads the data accurately.
- The URL builder preserves components and disallows out-of-policy schemes/hosts.
- The sanitizer retains only allowlisted structures.
- No double encoding or post-encode decoding occurs.

Also test previously stored data, as stored XSS often surfaces when data enters a new consumer rather than at ingestion time.

## 25. Common Mistakes

- **Believing validation eliminates XSS:** validation does not know which parser context the data will enter.
- **Blocking special characters on every field:** corrupts valid data and does not replace output encoding.
- **Using one escape function for HTML, JavaScript, and URLs:** each context has its own rules.
- **HTML-encoding on request receipt and storing in the database:** creates context-coupled data and double-encoding risks.
- **Using JSON serialization to protect an HTML sink:** JSON parsers and HTML parsers follow different rules.
- **Passing validated strings into `innerHTML`:** the browser still parses strings as markup.
- **Using raw/unescaped template output for plain text:** can turn data into HTML.
- **Using regex as an HTML sanitizer:** fails to handle full structures and parser behavior.
- **URL-encoding an entire URL:** can break structure and fails to check scheme/host.
- **Letting users supply arbitrary CSS:** creates a complex parser context and large attack surface.
- **Assuming stored data is trusted because it was validated on write:** data may enter a different sink or policies may change.
- **Decoding already encoded data to fix display:** can reintroduce dangerous syntax.
- **Testing only the validator:** ignores actual rendering behavior in the browser.

## 26. Implementation Checklist

- [ ] Input validation is kept to check schemas, value domains, and business rules.
- [ ] Validation is never treated as output encoding or sanitization.
- [ ] Context identified for each sink: HTML text, attribute, URL, JavaScript, CSS, JSON, or rich HTML.
- [ ] Template engine auto-escaping and safe DOM APIs are preferred.
- [ ] Untrusted data is never passed into `innerHTML`, `document.write`, `eval`, or inline event handlers.
- [ ] HTML attributes are quoted and encoded; input cannot control attribute names.
- [ ] URL components are encoded individually; scheme/host are validated per policy.
- [ ] JavaScript does not receive raw strings via inline scripts; use JSON/API and safe DOM binding.
- [ ] CSS values use enums/allowlists or controlled APIs.
- [ ] JSON uses a standard serializer; the frontend must still choose a safe sink.
- [ ] Rich HTML uses a maintainable sanitizer allowlisting tags/attributes/schemes.
- [ ] Canonicalization and business transformations happen before output encoding.
- [ ] Encoding occurs at the sink, not early for database storage.
- [ ] No decoding after encoding and no reusing encoded values across different contexts.
- [ ] Authorization is checked independently before disclosing data.
- [ ] Browser tests cover HTML, attributes, scripts, URLs, CSS, and stored data.
- [ ] Raw template outputs and all APIs capable of parsing strings as code/markup are audited.

## 27. Conclusion

Input validation and output encoding are two complementary layers, not substitutes for one another. Validation determines whether data conforms to schema and business rules; output encoding or safe sinks ensure data does not become syntax when interpreted by the browser in HTML, attributes, JavaScript, URLs, or CSS. Keep data in canonical form, perform canonicalization and validation first, and then encode at the exact sink. For rich HTML, use an allowlist-based sanitizer; for the DOM, prefer `textContent` and safe APIs. Testing must cover each context and include stored data.
