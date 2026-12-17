# Thymeleaf auto-escaping and raw HTML tags

## Objectives

Thymeleaf is a template engine commonly used in Java/Spring applications for server-side HTML rendering. When inserting data from requests, databases, or other services into a page, how the template engine writes values into HTML determines whether data stays as text or gets parsed by the browser as markup. Thymeleaf provides expressions with default escaping such as **th:text** and mechanisms for writing raw HTML such as **th:utext**.

Using raw HTML for untrusted data can introduce stored XSS or reflected XSS. Relying solely on the fact that a value passed validation or came from the database still leaves the vulnerability open because data can contain HTML/JavaScript syntax. You must understand the exact boundary between auto-escaping, HTML sanitization, and intentional markup rendering.

After this lesson, you will be able to:

- Distinguish **th:text** from **th:utext** and escaped/unescaped inline expressions.
- Choose safe rendering approaches for plain text data in Thymeleaf.
- Identify cases that genuinely require rich HTML display and apply an allowlist sanitizer.
- Understand why HTML escaping does not replace URL validation or JavaScript encoding.
- Avoid mistakes when using template fragments, attributes, and JavaScript inlining.
- Write tests verifying that the HTML response and final DOM do not produce XSS.

## 1. Where does Thymeleaf render data in the processing flow?

In a Spring MVC application, the controller typically retrieves data from requests, services, or databases and puts it into the model. Thymeleaf reads the template and replaces expressions with corresponding values to generate the HTML response.

~~~text
Request / database / other service
             |
             v
Controller and service
             |
             v
Model containing data
             |
             v
Thymeleaf processes template
             |
             v
HTML response
             |
             v
Browser parses and renders DOM
~~~

Values in the model are not automatically trustworthy just because a controller accepted them or a database stored them. User-generated content can be persisted long-term and later displayed to many other users; this is a common path leading to stored XSS.

Output encoding must be applied at the point where data enters a specific HTML context. For ordinary text, use Thymeleaf's default escaping mechanism. Only use raw HTML when business requirements genuinely permit markup and the content has been sanitized under an appropriate policy.

## 2. th:text automatically escapes HTML

**th:text** places the expression value into the text content of an element and escapes characters that have special meaning in HTML. Example:

~~~html
<h2 th:text="${profile.displayName}">Display Name</h2>
<p th:text="${comment.body}">Comment Body</p>
~~~

If `displayName` contains `<`, `>`, or `&`, Thymeleaf writes them as HTML entities so the browser renders them as text. The browser does not create HTML elements from those characters.

This is the default choice for:

- User names, titles, descriptions, and notifications.
- Comments or notes that only need to be displayed as plain text.
- Values from databases, queues, or other services where the product does not actively support HTML.
- Error messages and data reflected from requests.

Do not manually escape strings before placing them into the model if the template already uses `th:text`. Keep data in its original form and let Thymeleaf escape at the sink. Escaping beforehand in the controller and escaping again in the template can cause double encoding, making users see entity strings instead of the intended characters.

## 3. th:utext writes unescaped content

**th:utext** stands for unescaped text. The value is inserted into the response as HTML markup:

~~~html
<div class="article-body" th:utext="${article.htmlContent}"></div>
~~~

If `article.htmlContent` contains HTML tags, the browser will parse them and create DOM nodes. This is necessary for certain rich-text features, but very dangerous if the content can be controlled by users.

**th:utext**:

- Is not an HTML sanitizer.
- Does not check allowed tags or attributes.
- Does not strip event handlers.
- Does not check URL schemes in `href` or `src`.
- Does not guarantee safety merely because the content was fetched from a database.

For example, a comment stored in the database remains untrusted data if users can submit or edit it. If rendered with `th:utext`, the content can introduce unintended markup or attributes.

Use `th:utext` only when the value has passed through a trusted sanitization process or when the content is static markup controlled by developers. Never use it for names, emails, titles, notifications, or ordinary text data.

## 4. Comparing th:text, th:utext, and inline expressions

| Syntax | Behavior | Usage |
| --- | --- | --- |
| `th:text="${value}"` | Escapes the value for HTML text context | Default for text |
| `th:utext="${value}"` | Inserts the value as raw HTML | Only for sanitized HTML or controlled static markup |
| `[[${value}]]` | Escaped inlining in appropriate template text modes | Use when escaped text interpolation is needed |
| `[(${value})]` | Unescaped inlining | Avoid with untrusted data; use only with clear justification and policy |

Example:

~~~html
<p>Hello, [[${profile.displayName}]]</p>
<div>[(${sanitizedArticleHtml})]</div>
~~~

The **[[...]]** expression is escaped according to the corresponding template mode/context. The **[(...)]** expression is unescaped and carries risks similar to `th:utext` when used to insert raw markup into HTML.

Do not choose syntax simply because the output "looks right" in a few tests. Determine whether the data is plain text or rich HTML, what template mode is active, and how the browser parser will interpret the result.

## 5. Stored XSS example when using raw HTML

Suppose a user submits a comment body. The controller saves it verbatim:

~~~java
@PostMapping("/comments")
public String createComment(@RequestParam String body) {
    commentService.save(body);
    return "redirect:/comments";
}
~~~

If the listing page renders:

~~~html
<div th:each="comment : ${comments}"
     th:utext="${comment.body}"></div>
~~~

then stored data can turn into markup when others open the page. Checking length or stripping a few characters on input does not replace output encoding. Pre-existing stored data, imported data, or data synced from another service can also carry unsafe content.

If comments only need to display plain text, fix the template:

~~~html
<div th:each="comment : ${comments}"
     th:text="${comment.body}"></div>
~~~

The controller can preserve the original data; the template performs escaping at the output sink. There is no need to maintain a separate HTML-escaped copy in the database.

## 6. When is rendering rich HTML permitted?

Some products need to allow formatting such as paragraphs, bold text, lists, or links. In such cases, `th:text` alone cannot be used because users would see markup as literal text. The appropriate approach is:

1. Define the exact tags and attributes required by the feature.
2. Use a maintained HTML sanitizer with a proper parser and a minimal allowlist.
3. Validate URLs in attributes capable of loading resources or navigating.
4. Store processing metadata and sanitizer/policy version if content is persisted long-term.
5. Pass the sanitized result into `th:utext` at the exact HTML sink.
6. Never concatenate or alter content with untrusted data after the final sanitization pass.

For example, a rich-text policy might allow `p`, `strong`, `em`, `ul`, `ol`, `li`, and `a[href]`; and strip `script`, event handlers, `style`, `iframe`, `object`, SVG, and unnecessary elements.

Never write your own sanitizer with regular expressions. HTML has nested syntax, entities, namespaces, and malformed markup recovery rules; regexes or simple string replacements cannot replace a dedicated parser and sanitizer.

## 7. Example of sanitizing in Java before using th:utext

Java applications can use OWASP Java HTML Sanitizer to define an allowlist policy. Example:

~~~java
import org.owasp.html.HtmlPolicyBuilder;
import org.owasp.html.PolicyFactory;

public final class RichHtmlSanitizer {
    private static final PolicyFactory POLICY =
        new HtmlPolicyBuilder()
            .allowElements("p", "strong", "em", "ul", "ol", "li", "a")
            .allowAttributes("href").onElements("a")
            .allowAttributes("title").onElements("a")
            .allowUrlProtocols("https")
            .toFactory();

    public String sanitize(String untrustedHtml) {
        return POLICY.sanitize(untrustedHtml);
    }
}
~~~

In the service:

~~~java
String safeHtml = richHtmlSanitizer.sanitize(untrustedHtml);
model.addAttribute("sanitizedArticleHtml", safeHtml);
~~~

In the template:

~~~html
<article th:utext="${sanitizedArticleHtml}"></article>
~~~

This is a basic configuration example. Check the API of the library version in use, add only tags/attributes required by business logic, and test the URL policy. For instance, this allows only HTTPS; if the application needs relative links or specific hosts, design the URL policy accordingly rather than opening all schemes.

Do not allow `style`, `on*` event attributes, or URL schemes like `javascript` merely to preserve user markup. If images, tables, or other formatting are needed, add each component only after risk review and write tests for them.

## 8. HTML escaping does not replace URL validation

Thymeleaf can escape values placed into attributes, but escaping HTML syntax does not prove a URL is safe. Example:

~~~html
<a th:href="${profile.website}">Website</a>
~~~

Attribute escaping keeps the value from breaking out of the HTML attribute boundary. However, the URL still must be parsed and checked for scheme, host, or destination according to intent. A URL with an inappropriate scheme can still be dangerous even when properly quoted inside an attribute.

For a feature allowing only HTTPS links to a set of hosts, use a URL parser and allowlist:

~~~java
URI uri = URI.create(input);

if (!"https".equalsIgnoreCase(uri.getScheme())) {
    throw new IllegalArgumentException("Unsupported URL scheme");
}

if (!allowedHosts.contains(uri.getHost())) {
    throw new IllegalArgumentException("Host is not allowed");
}
~~~

This illustrative snippet needs additional handling for malformed URIs, null hostnames, ports, user-info, IDNs, and canonicalization rules suited to the product. Never check hosts via substring matching. After validation, still let Thymeleaf handle attribute escaping.

Similarly, `th:src` does not replace image URL validation, `th:action` does not replace form target validation, and `th:formaction` does not automatically enforce a safe redirect policy.

## 9. JavaScript inlining in Thymeleaf

Never inject untrusted data into JavaScript using unescaped inlining or string concatenation inside inline scripts:

~~~html
<script th:inline="javascript">
    const displayName = [(${profile.displayName})];
</script>
~~~

This snippet uses unescaped inlining syntax: the value is inserted directly into a JavaScript expression and can become executable code. JavaScript string contexts have their own escaping rules; plain HTML escaping is not a general way to encode JavaScript.

If JavaScript inlining is needed, use the syntax supported by Thymeleaf in JavaScript template mode:

~~~html
<script th:inline="javascript">
    const displayName = [[${profile.displayName}]];
    const settings = [[${pageSettings}]];
</script>
~~~

Thymeleaf's JavaScript inlining serializes values into a JavaScript representation more safely than manual string concatenation. However:

- Include only necessary data and keep it strictly as literals/data.
- Never use unescaped `[(${...})]` syntax for untrusted data.
- Never place values into code positions, variable names, expressions, or JavaScript fragments.
- Never use `eval` or the `Function` constructor to interpret data.
- Whenever possible, fetch data from a separate JSON endpoint and manipulate it with safe DOM APIs.

Output encoding for JavaScript is a distinct context. Never take an HTML-escaped string and assume it can be placed into a JavaScript string.

## 10. Attributes and template fragments

### 10.1. Standard attributes

For attributes holding text, use Thymeleaf attribute processors instead of manual HTML string concatenation:

~~~html
<input type="text" th:value="${profile.displayName}">
<div th:attr="data-user-id=${profile.id}"></div>
~~~

Thymeleaf handles escaping according to template mode, yet values still require business validation. For attributes with special semantics such as URLs, CSS, or JavaScript, validate according to the corresponding context.

Never generate attribute names from user data and never let user data choose event handler attributes. Avoid placing raw input into `style`, `srcdoc`, `srcset`, or attributes that cause the browser to interpret content under a different grammar.

### 10.2. Fragments and template selection

Fragments defined in templates are developer-controlled markup. When using `th:insert` or `th:replace`, never allow users to arbitrarily pick template names, fragment paths, or view resolver expressions.

If the product supports multiple layouts, use an enum or fixed mapping from a business selection to known fragments. Never concatenate request parameters into template names or fragment paths. Data rendered inside fragments must still be encoded/sanitized for its respective sink.

## 11. Do not pre-escape data in controllers

A common mistake is escaping data at multiple layers:

~~~java
String escaped = HtmlUtils.htmlEscape(userInput);
model.addAttribute("name", escaped);
~~~

~~~html
<span th:text="${name}"></span>
~~~

If the template escapes again, users may see double-encoded entity strings. A better structure is:

- Keep business values in their original form in the model.
- Select explicit sinks in the template.
- Use `th:text` for plain text.
- Use a sanitizer for rich HTML and only then use `th:utext`.
- Never reuse the same pre-escaped value across different contexts.

Encoding is an output-context operation, not a permanent attribute of a string. A value encoded for HTML text must not be arbitrarily reused in URLs, JavaScript, CSS, or SQL.

## 12. Testing Thymeleaf output

Tests must verify the final HTML response and resulting DOM, not merely assert that the controller returned the expected model. Use integration tests with Spring MVC/`MockMvc` to render templates and inspect responses; for critical flows, also test in a real browser.

| Group | Test data | Expected result |
| --- | --- | --- |
| `th:text` | Strings with `<`, `>`, `&`, and quotes | Rendered as text; creates no elements/attributes |
| `th:utext` | User content containing markup | Never used raw without sanitization |
| Stored content | Comments fetched from database | Still treated as untrusted and escaped/sanitized when rendered |
| Sanitizer | Disallowed tags, event handlers, unexpected URL schemes | Stripped according to policy |
| Post-sanitize mutation | Appending HTML after sanitization | Test detects unchecked new content |
| URL attribute | Out-of-policy scheme/host | Rejected before assignment to `href`/`src` |
| JavaScript inline | Strings with quotes, newlines, or code-like content | Serialized as data; creates no executable code |
| Attribute | Values with quotes and control characters | Does not break HTML structure |
| Fragment selection | Request containing unknown template name | Cannot select arbitrary templates |
| Double encoding | Original data with special characters | Rendered once properly without exposing entity strings |
| Error path | Template rendering error message | Still uses default escaping |
| Browser DOM | Sanitized rich-text content | Final DOM contains only permitted tags/attributes |

You can inspect HTML responses with a parser to verify nodes and attributes. For XSS tests, verify there are no event handlers, out-of-policy URLs, or non-allowlisted nodes in the final DOM. Do not search only for `<script>` strings in responses because XSS can occur through many other markup forms.

## 13. Template review checklist

- Does plain text data use `th:text` or escaped expressions?
- Are `th:utext` or `[(${...})]` used anywhere? If so, what is the content source and sanitizer policy?
- Are databases, caches, and internal services mistakenly treated as trusted sources?
- Does rich HTML enforce a minimal allowlist of tags, attributes, and URL schemes?
- Do any transformations run after the sanitizer and add markup?
- Are URLs in `href`/`src`/`action` parsed and checked against policy?
- Does JavaScript inlining use `th:inline="javascript"` and escaped expressions?
- Is any data concatenated into scripts, event handlers, CSS, or raw HTML?
- Can template fragments or view names be controlled by the request?
- Does the controller pre-escape data, causing double encoding or cross-context misuse?
- Do integration tests inspect the rendered HTML response and browser tests verify the final DOM?

Thymeleaf auto-escaping is an essential default defense when rendering text. `th:utext` and unescaped syntax are appropriate only when markup is genuinely required and the content has been sanitized under an allowlist. Keep data in its original form, choose the right sink, encode per context, and test the HTML the browser actually parses; never treat raw HTML as safe merely because it came from the model or database.
