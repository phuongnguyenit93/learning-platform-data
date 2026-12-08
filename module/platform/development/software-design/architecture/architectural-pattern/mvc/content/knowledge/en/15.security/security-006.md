# Output Encoding and XSS Prevention in the View

In the **MODEL_VIEW_CONTROLLER** module, the View receives data from the Controller or view model and generates HTML, JSON, or other UI content for the user. This data may come from forms, databases, uploaded files, or external services. Even if data is already stored in the system, it may still be untrusted. If the View inserts that data into the page without context-appropriate handling, the browser can interpret it as JavaScript code and execute it instead of displaying it as text.

This vulnerability is commonly known as **Cross-Site Scripting (XSS)**. The essential defense is encoding output according to the exact context where data is inserted, relying on the template engine's auto-escaping mechanisms, and avoiding raw HTML construction APIs. The Controller and Model still must validate data, yet input validation does not substitute for output encoding where data is rendered.

## 1. What Is XSS?

XSS happens when an application places untrusted data into content that the browser interprets as executable code. An attacker can cause a user's browser to execute scripts within the context of the legitimate site. The script can then perform actions under the user's session, read data accessible to JavaScript, or alter page content.

For example, an application displays a username by concatenating strings directly into HTML:

~~~java
String html = "<p>Hello " + userInput + "</p>";
~~~

If the user enters content containing HTML tags and script, the browser may parse that content as markup rather than text. A common illustrative payload is:

~~~html
<img src=x onerror=alert(1)>
~~~

When inserted into HTML unescaped, the browser can create an image element and execute the event handler when loading the image fails. In a real application, an attacker can replace this test snippet with script carrying out malicious behavior.

XSS is an issue at the boundary between data and code. Data can be completely valid under the application's rules and still be dangerous if placed into the wrong HTML or JavaScript context.

## 2. Common Types of XSS

| Type | How It Occurs | Example |
| --- | --- | --- |
| **Stored XSS** | Malicious data is persisted and later shown to others | A comment or display name stored in the database and rendered unescaped |
| **Reflected XSS** | Data in a request is immediately echoed into the response | A search term in a query string injected directly into the results page |
| **DOM-based XSS** | Browser-side JavaScript reads untrusted data and writes it to a dangerous DOM sink | Script reads `location.hash` and assigns it to `innerHTML` |

### Stored XSS

A user submits a comment. The server saves it in the database. When someone else opens the page, the template inserts the content into HTML without escaping. Because the data is persisted, many users can be affected whenever they view that page.

### Reflected XSS

A search page reads a keyword from a query parameter and inserts it into a heading or message. If the application reflects that string as raw HTML, a crafted link can cause the browser to execute unintended content.

### DOM-Based XSS

In this form, the flaw can lie entirely in client-side JavaScript. Example:

~~~javascript
const message = new URLSearchParams(location.search).get("message");
document.querySelector("#message").innerHTML = message;
~~~

`innerHTML` instructs the browser to parse the string as HTML. If `message` is user-controlled, it can become markup or dangerous script. When only plain text is needed, use `textContent`:

~~~javascript
const message = new URLSearchParams(location.search).get("message");
document.querySelector("#message").textContent = message ?? "";
~~~

## 3. Why Must the View Encode Output?

The View is where data turns into content interpreted by the browser. The same string can be safe in one context yet dangerous in another.

Consider the string `A&B`:

- In HTML text content, `&` must be encoded properly so it is not treated as the start of a character reference.
- In an HTML attribute, quotes can terminate the attribute value unless properly encoded.
- In JavaScript, quotes or newlines can alter string or statement structure.
- In a URL, data must be encoded as a URL component and the URL must still have its scheme/destination validated.

Therefore, no single escape function works everywhere. Encoding must be based on the **output context**:

| Context | Handling Approach |
| --- | --- |
| HTML text content | HTML entity encoding |
| HTML attribute value | Attribute encoding and always quote the attribute value |
| URL component | URL component encoding, plus validating scheme and destination |
| String inside JavaScript | Avoid direct interpolation; if unavoidable, use context-appropriate serializer/encoder |
| CSS | Avoid placing untrusted data into CSS; if truly required, use specialized CSS encoding rules |
| User-generated rich HTML | Use an allowlist-based HTML sanitizer before rendering |

## 4. Encoding HTML Text Content

When displaying data such as names, comments, or messages, let the template engine escape content as text. Characters with special meaning in HTML like `&lt;`, `&gt;`, `&amp;`, and quotes must be encoded so the browser does not interpret them as HTML structure.

With Thymeleaf, use `th:text` to render text:

~~~html
<p th:text="${comment.content}">Comment content</p>
~~~

Thymeleaf escapes `th:text` using its default HTML mode. If `comment.content` contains `&lt;img src=x onerror=alert(1)&gt;`, the user sees that string as text instead of the browser creating an image element.

In JSP, you can use JSTL `c:out` with `escapeXml="true"`:

~~~jsp
<c:out value="${comment.content}" escapeXml="true" />
~~~

Do not concatenate HTML strings in the Controller or services to display data. Pass data in the model/view model and let the View render it using safe escaping.

## 5. Encoding HTML Attributes

Data placed inside HTML attributes must also be encoded for the attribute context. Always wrap attribute values in quotes and use escaping template bindings:

~~~html
<input type="text" th:value="${profile.displayName}" />
<div th:attr="data-label=${profile.displayName}"></div>
~~~

If attributes are concatenated manually, a value containing quotes can close the current attribute and inject a new one. Thus, avoid writing:

~~~java
String html = "<input value='" + userInput + "'>";
~~~

For raw HTML or libraries without auto-escaping, use a dedicated HTML attribute encoder. With OWASP Java Encoder:

~~~java
import org.owasp.encoder.Encode;

String safeText = Encode.forHtmlContent(userInput);
String safeAttribute = Encode.forHtmlAttribute(userInput);
~~~

`forHtmlContent` is for HTML body content; `forHtmlAttribute` is for attribute values. Do not use JavaScript or URL encoders in place of an HTML attribute encoder.

## 6. URL Encoding and Scheme Validation

A URL can include user-supplied values such as a search query or ID. URL component encoding keeps special characters from altering URL structure. However, URL encoding alone does not block all dangerous URLs.

For example, a link may receive a user value:

~~~html
<a th:href="@{/search(q=${query})}">View results</a>
~~~

Template engines help build URLs and encode parameters properly. If the user is allowed to supply a full URL, the application must also validate the scheme and destination against an allowlist. Reject executable schemes such as `javascript:` as link or resource targets.

Java example validating that a URL uses HTTPS only:

~~~java
URI uri = URI.create(candidateUrl);
if (!"https".equalsIgnoreCase(uri.getScheme())) {
    throw new IllegalArgumentException("URL scheme is not allowed");
}
~~~

This snippet illustrates basic scheme validation only. Production applications also need to verify host, port, redirects, IDN handling, and allowed-domain policies if URLs are used for navigation or fetching resources. URL encoding alone is not enough to deem a URL safe.

## 7. Avoid Putting Untrusted Data Directly into JavaScript

A common mistake is embedding Model values into inline scripts via string concatenation:

~~~jsp
<script>
  const displayName = '${profile.displayName}';
</script>
~~~

This example shows JSP EL emitted directly into a JavaScript string without JavaScript string encoding. If the data contains quotes, backslashes, or special characters, it can break out of the JavaScript string. Do not treat HTML escaping as JavaScript string encoding; the two contexts have different rules.

Prefer one of these approaches:

- Avoid inline scripts that depend on dynamic data; place data into DOM attributes escaped by the template and read it via DOM APIs.
- Serve data from a JSON endpoint with `Content-Type: application/json` and parse with `JSON.parse`/`response.json()` on the client.
- If embedding JSON in the page is strictly required, use a trusted serializer library and follow the framework's safe placement guidance; never concatenate JSON strings manually.

For example, data can be placed into a `data-*` attribute by the template engine:

~~~html
<div id="profile"
     th:attr="data-display-name=${profile.displayName}"></div>
~~~

JavaScript reads the value as text:

~~~javascript
const profileElement = document.querySelector("#profile");
const displayName = profileElement.dataset.displayName ?? "";
document.querySelector("#welcome").textContent = displayName;
~~~

This keeps user strings out of JavaScript code. Still ensure the template engine escapes the attribute and the value is handled safely after reading.

## 8. Distinguishing HTML Escaping from Sanitization

Escaping and sanitization serve two different purposes:

- **Escaping / output encoding:** turns data into safe text in a specific context. A `&lt;b&gt;` tag renders literally as characters rather than formatting markup.
- **Sanitization:** filters an untrusted HTML fragment to retain only allowed tags, attributes, and protocols. For example, keeping `&lt;strong&gt;` and `&lt;em&gt;` while stripping scripts, event handlers, and dangerous URLs.

If a product only needs plain-text comments, escape and render them as text. Do not allow HTML. If the product genuinely requires rich text, use a well-maintained sanitizer library configured with a minimal allowlist and keep it updated.

Never write custom regexes to strip `&lt;script&gt;` or suspicious strings. XSS has numerous encodings and contexts; naive filters routinely miss variants or corrupt valid content.

Thymeleaf example:

~~~html
<!-- Rendered as text, escaped -->
<div th:text="${article.body}"></div>

<!-- Inserts raw HTML; use only when content has passed a trusted sanitizer -->
<div th:utext="${article.sanitizedHtml}"></div>
~~~

`th:utext` does not escape content. Never pass raw user data directly to `th:utext`. When using rich text, naming the property `sanitizedHtml` makes it clear the content was sanitized; enforce and test this boundary rigorously.

## 9. DOM APIs Requiring Caution

XSS can emerge after page load if JavaScript passes untrusted data into APIs capable of interpreting code.

| API or Property | Risk / Usage |
| --- | --- |
| `innerHTML` | Parses strings as HTML; avoid with untrusted data |
| `outerHTML` | Replaces element with HTML; avoid passing untrusted strings |
| `insertAdjacentHTML` | Inserts HTML string; sanitize if data is untrusted |
| `document.write` | Writes HTML into document; avoid with dynamic data |
| `eval`, `Function` | Evaluates strings as code; never pass user data |
| `textContent` | Sets text content; suitable for displaying plain text |
| `createTextNode` | Creates a text node; suitable for plain text content |
| `setAttribute` | Depends on attribute type; event or URL attributes remain risky |

Not every attribute is safe merely because `setAttribute` is used. Setting an untrusted URL on `href` still requires scheme validation; setting a string on `onclick` still injects into a code context.

With frontend frameworks, text rendering usually escapes by default. However, raw HTML APIs such as `dangerouslySetInnerHTML` in React or equivalent directives in other frameworks must be treated as sensitive boundaries and used only with safely processed content.

## 10. Why Doesn't Input Validation Replace Output Encoding?

Input validation determines whether data satisfies business rules, such as a non-empty name or length limits. Output encoding guarantees data is interpreted safely when placed into an output context.

A name like `Alex &lt;Admin&gt;` may be business-valid if the system permits `&lt;` and `&gt;` characters. The application still must escape it when displaying it in HTML. Conversely, a string can be safely HTML-escaped while violating business validation rules.

Apply both in the right places:

- **Validation:** at input boundaries and in use cases/Models for business rules.
- **Authorization:** verify the user has permission to perform the action or view the resource.
- **Output encoding:** right where data enters HTML, attributes, URLs, JavaScript, or CSS.
- **Sanitization:** only when requirements allow user-supplied HTML fragments.

Do not pre-encode data and store HTML-escaped values in the database. Persisted data should keep its original meaning per the business contract; encoding happens at render time per context. Early encoding causes double encoding and complicates reusing the same data in other contexts.

## 11. Content Security Policy and Additional Defenses

**Content Security Policy (CSP)** is an additional browser-enforced defense layer. CSP specifies allowed sources for scripts, styles, images, and other resources. A strict policy reduces XSS exploitability if an output encoding bug remains.

Illustrative policy example:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-{random-per-response}'; object-src 'none'; base-uri 'self'; frame-ancestors 'self'
~~~

The nonce value must be randomly generated per response and attached properly to allowed scripts. This is a directional example and should not be copied verbatim without auditing your application's assets. Start with `Content-Security-Policy-Report-Only` to observe violations, then craft and enforce an appropriate policy. Avoid relying on `unsafe-inline` or `unsafe-eval` whenever possible.

CSP does not replace output encoding or sanitization. It is a defense-in-depth layer; misconfiguration can break pages, and certain XSS flaws can still occur within allowed sources.

Other complementary measures:

- Session cookies should carry `HttpOnly` so JavaScript cannot read cookies directly, `Secure` so they are sent over HTTPS only, and `SameSite` suited to the auth flow.
- Use HTTPS to protect data in transit.
- Set `X-Content-Type-Options: nosniff` to reduce browser MIME-sniffing risks.
- Return accurate `Content-Type` headers, such as `application/json` for JSON and `text/html` for HTML.
- Limit session privileges and lifetimes; provide logout revocation mechanisms.

`HttpOnly` helps deter stealing cookies via JavaScript, yet it does not stop XSS scripts from performing actions inside the open user session. `SameSite` primarily mitigates CSRF risks; it is not an XSS fix.

## 12. Handling Rich Text Safely

Some applications need to let users write formatted content such as headings, links, lists, or bold text. In this scenario, escaping everything strips formatting, while rendering raw HTML introduces risk.

A safe workflow typically includes:

1. Explicitly defining allowed tags, such as `p`, `strong`, `em`, `ul`, `ol`, `li`, and `a`.
2. Permitting only necessary attributes, such as `href` on links.
3. Validating URLs in attributes against a scheme allowlist; stripping `javascript:` and disallowed protocols.
4. Using a dedicated, up-to-date HTML sanitizer library configured with an allowlist.
5. Storing or rendering sanitized output via a clear pipeline; when sanitizer policy changes, consider re-sanitizing older content.
6. Rendering results through a controlled point rather than letting arbitrary templates emit raw HTML.

The sanitizer must parse HTML structurally rather than doing simple string searches. Test event attributes, URLs, SVG/MathML, and nested structures if the library or policy supports those formats.

## 13. Testing XSS Prevention in the View

Tests should verify that untrusted data displays as data and never turns into executable elements or code.

Harmless test payloads:

~~~text
<script>alert(1)</script>
<img src=x onerror=alert(1)>
"'><svg onload=alert(1)>
javascript:alert(1)
~~~

Feed these strings through different data sources such as names, comments, search terms, error messages, and rich text. Verify outcomes in the appropriate contexts:

- Text appears as an escaped string without creating unintended HTML nodes.
- Attribute values cannot break out of quotes to inject new attributes.
- URLs with disallowed schemes or hosts are rejected.
- Data is not executed when passed into JavaScript or the DOM.
- Rich text HTML contains only allowlisted tags and attributes.
- CSP is emitted properly with no unexpected script sources.

Template rendering test example:

~~~java
@WebMvcTest(CommentController.class)
class CommentControllerTest {
    @Autowired
    MockMvc mvc;

    @MockBean
    CommentQuery commentQuery;

    @Test
    void commentIsRenderedAsText() throws Exception {
        given(commentQuery.getComment(1L))
                .willReturn(new CommentViewModel("<img src=x onerror=alert(1)>"));

        mvc.perform(get("/comments/1"))
                .andExpect(status().isOk())
                .andExpect(content().string(
                        org.hamcrest.Matchers.containsString(
                                "&lt;img src=x onerror=alert(1)&gt;"
                        )
                ));
    }
}
~~~

This example illustrates an HTML template that escapes content. Exact output strings can differ depending on template engine and configuration; tests must match real rendering behavior. Beyond HTML string assertions, browser or DOM tests can confirm payloads do not create image elements or event handlers.

## 14. Common Implementation Mistakes

| Mistake | Why It Is Dangerous | Fix |
| --- | --- | --- |
| Using `th:utext` with user content | Inserts raw HTML into the page | Use `th:text`, or sanitize before rendering rich text |
| Concatenating strings to build HTML | No control over context or quotes | Use a template engine and escaping bindings |
| Using one escape function everywhere | Encoding does not match the context | Pick encoders for HTML, attributes, URLs, JS, or CSS |
| Assigning query parameters to `innerHTML` | Browser parses data as HTML | Use `textContent` or safe DOM APIs |
| Injecting data into inline scripts | Can break JavaScript syntax | Avoid interpolation; use JSON serialization or DOM data |
| Relying only on input validation | Valid data can still be dangerous in HTML | Encode at the render point |
| Relying solely on CSP | Policies may miss some exploit paths | Combine encoding, sanitization, and CSP |
| Encoding before saving to database | Causes double encoding and context coupling | Store raw data, encode on output |

## 15. Workflow for Building a Safe View

When creating or modifying an MVC screen, proceed in sequence:

1. List all data sources fed into the View: forms, databases, query parameters, external services, and client-sent data.
2. Identify the exact placement context of each value: text node, attribute, URL, JavaScript, CSS, or rich HTML.
3. Prefer bindings and template engines with auto-escaping; verify active modes and syntax.
4. Avoid raw HTML, inline scripts, and DOM sinks capable of interpreting untrusted strings.
5. If rich text is required, use an allowlist-based sanitizer and control render points.
6. Validate URLs, schemes, and destinations when data serves as links or resource targets.
7. Add CSP and security headers/cookies as defense-in-depth layers.
8. Test payloads per context and verify both HTML responses and rendered DOM.
9. Review new templates whenever fields are added or data presentation changes.

In MVC, the Controller supplies data via a view model; the View uses safe bindings to present it. The Model does not need to store HTML-encoded data, because the same value may be consumed in HTML, JSON, or another context with its own encoding rules.

## Conclusion

XSS occurs when untrusted data is interpreted by the browser as code. The View must encode output according to context, prefer the template engine's auto-escaping, avoid inserting raw HTML/JavaScript, and permit rich text only after allowlist-based sanitization. Validation, authorization, CSP, secure cookies, and payload testing reinforce one another. When data is handled properly at render time, MVC applications reduce the risk of unintended scripts executing in users' browsers.
