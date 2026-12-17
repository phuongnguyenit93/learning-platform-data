# HtmlUtils or context-appropriate encoders

In Java applications, data from requests, databases, message queues, or external services may be placed into HTML, attributes, JavaScript, CSS, URLs, or JSON. Each target has different parsing rules. If one generic escaping function is used everywhere, characters may be handled safely in HTML text yet still break JavaScript strings, URLs, or CSS. The outcome can be cross-site scripting (XSS), unsafe navigation, or misinterpreted data.

Within `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, this lesson belongs to the **Java in Practice** chapter and focuses on choosing Spring `HtmlUtils` or a context-specific encoder. The principle is to identify the final sink, apply the encoder built for that context immediately before output, prefer auto-escaping APIs/templates, and use dedicated validation for values with special semantics such as URLs, CSS properties, filenames, or identifiers. `HtmlUtils` is an HTML escaping utility; it is not a general-purpose encoder for every context.

## 1. Distinguishing validation, canonicalization, sanitization, and output encoding

These four mechanisms are often mentioned together, yet they solve different problems:

| Mechanism | Purpose | Examples | Does it replace output encoding? |
|---|---|---|---|
| Input validation | Checks whether data conforms to contract, type, and value range | Valid email format, quantity within range, enum in allowlist | No. |
| Canonicalization | Converts representations into a standard form for consistent inspection and comparison | Decode exactly once, Unicode normalization per contract | No. |
| Sanitization | Removes or transforms disallowed constructs when a subset of markup must be accepted | HTML allowlist sanitizer for rich text | Does not replace encoders for other sinks. |
| Output encoding | Converts data into a safe representation within a specific parser context | HTML text, quoted attribute, JavaScript string, URL component | This is the defense layer at the output point. |

For example, a display name string may pass business validation yet still contain characters significant in HTML. Canonicalization does not make it harmless; an HTML sanitizer is unsuitable for placing it into JavaScript; and output encoding does not verify whether the name is valid per business rules.

A typical pipeline consists of:

1. Receive input and parse according to protocol.
2. Canonicalize exactly once if required by contract.
3. Validate type, length, range, format, and business permissions.
4. Store data in logical/original form per business requirements, not pre-HTML-escaped just for reuse everywhere.
5. At each output sink, encode for that context or use the framework's safe API.

Do not encode early and store escaped data in the database. The same value may be output to HTML text, JSON, email, or logs; each sink requires its own representation. Encoding at the point of use prevents double encoding and context mismatches.

## 2. What is HtmlUtils and when should it be used?

Spring provides `org.springframework.web.util.HtmlUtils` for HTML escaping/unescaping. `htmlEscape` converts special HTML characters into HTML character references/entities so the string renders as content rather than being parsed as markup.

Example:

~~~java
import org.springframework.web.util.HtmlUtils;

String userText = "<script>alert('x')</script>";
String safeHtmlText = HtmlUtils.htmlEscape(userText);
~~~

When `safeHtmlText` is placed into an HTML text node, the browser displays the input string as text. This method is useful in legacy Spring code or when escaping simple HTML text snippets. If a template engine already auto-escapes, do not call `htmlEscape` before passing data to the template, as doing so can cause double encoding.

### 2.1. HtmlUtils is not an encoder for every context

Do not use `HtmlUtils.htmlEscape` as a general solution for:

- JavaScript source or JavaScript strings.
- CSS strings, CSS selectors, or CSS property values.
- Full URLs, URL paths, or query components.
- JSON serialization.
- SQL, shell commands, HTTP headers, or filesystem paths.
- Rich HTML where the product intentionally allows a set of tags/attributes.

HTML entity escaping is designed for HTML parsing contexts. It does not verify URL schemes, does not safely construct JavaScript string literals in all positions, does not validate CSS values, and does not turn untrusted markup into safe rich HTML.

Even within HTML, you must know where the data is placed. HTML text nodes and quoted/unquoted attributes have different syntax. Prefer template auto-escaping; when encoding manually, choose an API that specifies the exact context.

## 3. Context-specific encoders with OWASP Java Encoder

OWASP Java Encoder provides encoding functions tailored to output contexts. In a Java project, add the `org.owasp.encoder:encoder` dependency at an organization-approved version pinned in dependency management/lockfiles. Use the API matching the sink:

| Context | Commonly used API | Location example |
|---|---|---|
| HTML text content | `Encode.forHtmlContent(value)` | Content between two tags. |
| HTML attribute | `Encode.forHtmlAttribute(value)` | Value inside a quoted attribute. |
| HTML unquoted attribute | `Encode.forHtmlUnquotedAttribute(value)` | Only when markup forces unquoted attributes; avoid this design. |
| JavaScript string | `Encode.forJavaScript(value)` | Data value inside a JavaScript string literal. |
| JavaScript attribute | `Encode.forJavaScriptAttribute(value)` | JavaScript inside an HTML attribute context. |
| CSS string | `Encode.forCssString(value)` | String value inside CSS. |
| URI component | `Encode.forUriComponent(value)` | One path/query component, not a full URL. |

API names do not replace context identification. Data can sit inside nested parser contexts, such as JavaScript inside an HTML attribute. In those cases, examine the full structure or eliminate complex nesting by moving data to a separate channel.

### 3.1. HTML text content

For data displayed strictly as text between tags, use the HTML content encoder:

~~~java
import org.owasp.encoder.Encode;

String displayName = request.getParameter("displayName");
String html = "<p>" + Encode.forHtmlContent(displayName) + "</p>";
~~~

This illustrates manual output. In real applications, prefer a template engine with auto-escaping and pass `displayName` as a model value. Do not use raw HTML rendering APIs for plain text data.

### 3.2. Quoted HTML attributes

When data resides inside an attribute, use the attribute encoder and always enclose the value in quotes:

~~~java
String title = request.getParameter("title");
String html = "<input type=\"text\" title=\""
    + Encode.forHtmlAttribute(title)
    + "\">";
~~~

The attribute encoder protects the attribute value position; quotes make markup boundaries clear. Never build attribute names from input, never let input select event-handler attributes like `onclick`, and avoid unquoted attributes in new markup. An encoder does not turn a dangerous attribute into an allowed one.

### 3.3. Never generate HTML tag or attribute names from input

The following snippet is an unsafe design:

~~~java
String attributeName = request.getParameter("attribute");
String value = request.getParameter("value");
String html = "<div " + attributeName + "=\""
    + Encode.forHtmlAttribute(value) + "\">Content</div>";
~~~

`forHtmlAttribute` only handles `value`. It does not validate `attributeName`; an attacker can choose an event handler or alter markup structure. Tag names, attribute names, and HTML structure must be controlled by the application. If display variants must be selected, accept a logical enum and map it to fixed templates/fragments.

## 4. JavaScript context: avoid embedding data into scripts

Both the JavaScript parser and HTML parser are involved when scripts are written directly inside HTML. Using HTML escaping for data inside a JavaScript string is the wrong context. Whenever possible, do not interpolate user data into script source:

- Return data via a JSON API and fetch it.
- Insert data into the DOM via `textContent`.
- Use data attributes encoded properly for the HTML attribute context when data is small and suitable.
- Use event listeners and static modules instead of inline event handlers.

If a case genuinely requires a JavaScript string literal, use a dedicated JavaScript encoder and place the data in an explicitly quoted string position:

~~~java
String label = request.getParameter("label");
String script = "const label = \""
    + Encode.forJavaScript(label)
    + "\";";
~~~

This example illustrates only the JavaScript string context. When a script is embedded directly inside an HTML `script` element, the HTML parser processes the raw-text element before the JavaScript parser; ensure full-document generation handles closing script sequences and never appends untrusted markup. A better design avoids dynamic inline scripts and loads data from a JSON endpoint.

Do not use `Encode.forJavaScript` for HTML attributes such as `onclick`. That attribute is an HTML attribute containing a nested JavaScript context; a JavaScript-only encoder does not fully address the outer HTML parsing context. Eliminate inline event handlers and attach listeners from static JavaScript files.

## 5. CSS context: best not to construct CSS from input

CSS has distinct syntax rules for strings, URLs, identifiers, selectors, and property values. A CSS string encoder does not turn an arbitrary string into a valid CSS value in every position.

If only colors or sizes need to be selected, validate against an allowlist or data type:

~~~java
enum ThemeColor {
    BLUE("#2457A7"),
    GREEN("#237A48"),
    GRAY("#5B6470");

    private final String cssValue;

    ThemeColor(String cssValue) {
        this.cssValue = cssValue;
    }

    public String cssValue() {
        return cssValue;
    }
}
~~~

The API accepts the key `BLUE`, `GREEN`, or `GRAY`, and the server selects a fixed literal. Never accept verbatim CSS such as `background: ...` or selectors from the client. For string data that genuinely belongs in a CSS string context, `Encode.forCssString` may be used; however, never use that encoder for selectors, property names, or URL policies.

Prefer fixed CSS classes:

~~~html
<div class="theme-blue">...</div>
~~~

Instead of:

~~~html
<div style="color: USER_VALUE">...</div>
~~~

Class allowlists are generally simpler than generating dynamic `style` attributes. If numeric style values are needed, parse to a number, bound the range, and append code-controlled units.

## 6. URL context requires both validation and component encoding

URLs must be handled in two distinct steps:

1. **Validate URL semantics:** verify scheme, host, port, userinfo, path, and permitted destinations for the use case.
2. **Encode components:** encode data placed within a URL component such as a query value or path segment.

`Encode.forUriComponent` is suitable for a single URI component. Never apply it to an entire URL because it will encode structural delimiters such as `:`, `/`, `?`, and `&`, altering meaning. Conversely, never concatenate raw input into a query string because `&` or `=` characters can inject extra parameters.

### 6.1. Building query parameters with a URI builder

In Spring, use `UriComponentsBuilder` to add query parameters instead of string concatenation:

~~~java
import java.net.URI;
import org.springframework.web.util.UriComponentsBuilder;

String searchTerm = request.getParameter("q");

URI searchUri = UriComponentsBuilder
    .fromUriString("https://search.example.com/results")
    .queryParam("q", searchTerm)
    .build()
    .encode()
    .toUri();
~~~

This example builds a URI with a fixed host and encodes the component using the builder. If the target URL is chosen by the user, you must still parse and allowlist the scheme/host first; a URI builder does not prevent open redirects or SSRF on its own. For redirects, typically permit only relative paths or trusted configured origins. For backend fetches, inspect DNS/IP resolution and redirect chains under an SSRF policy.

### 6.2. URLs inside HTML attributes

A URL placed inside `href` or `src` sits in an HTML attribute context. Both URL validation and HTML attribute encoding are required:

~~~java
String rawTarget = request.getParameter("target");
URI validatedTarget = validateAllowedRedirect(rawTarget);

String html = "<a href=\""
    + Encode.forHtmlAttribute(validatedTarget.toASCIIString())
    + "\">Open link</a>";
~~~

`validateAllowedRedirect` is mandatory application-defined logic; it must check scheme/origin/path against an allowlist. `forHtmlAttribute` only ensures the representation does not break attribute syntax. If a template engine auto-escapes attributes, pass the validated URL as a model value and do not encode it a second time.

Do not merely check whether the URL starts with `https://trusted.example`. Parse the URL and compare origin/host precisely; watch out for userinfo, ports, IDNs, trailing dots, scheme-relative URLs, and redirects. Never use substrings or `startsWith` as a hostname allowlist.

## 7. JSON: use a serializer, not HtmlUtils

JSON has its own grammar. Use Jackson or the framework's JSON serializer to serialize objects:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper mapper = new ObjectMapper();
String json = mapper.writeValueAsString(responseDto);
~~~

Do not construct JSON via string concatenation or regex quote replacement. The serializer handles quotes, backslashes, and control characters per JSON grammar. Include only publicly permitted fields in the response DTO; serialization does not replace response allowlists or authorization.

Serve JSON with the `application/json` content type and an appropriate charset. Do not call `HtmlUtils.htmlEscape` before serializing JSON; doing so corrupts data and can cause double encoding. Never place raw JSON into an HTML sink as if JSON serialization protects HTML.

### 7.1. JSON embedded inside HTML

JSON placed inside a `script type="application/json"` element still sits within an HTML document parsing context. The browser HTML parser can terminate the `script` element upon encountering a closing tag sequence even when the type is not JavaScript. Therefore, plain JSON serialization does not guarantee safe arbitrary embedding inside HTML.

Prefer a separate JSON endpoint. If architecture requires embedding data, use a framework/template mechanism designed for it and verify how it handles less-than signs, closing script sequences, and Unicode separators. Never concatenate JSON directly into script source and never run `HtmlUtils` over an entire JSON payload while assuming the browser will parse it properly.

## 8. Template engines are usually safer than string concatenation

Template engines can automatically encode data by position when used with the right syntax:

| Technology | Typical safe usage | Avoid |
|---|---|---|
| Thymeleaf | `th:text` for text; `th:field`/attribute binding suitable for forms | `th:utext` with untrusted data; concatenating markup manually. |
| JSP/JSTL | `c:out` for text content with escaping configured | Scriptlets producing raw HTML; disabling escaping unnecessarily. |
| Spring MVC + templates | Pass DTO/model values and let the template engine encode by context | Passing manually pre-encoded strings into multiple contexts. |
| JavaScript frontend | `textContent`, DOM APIs, and JSON endpoints | `innerHTML` with untrusted data; inline event handlers. |

Auto-escaping depends on the template engine, syntax, and context. Not all template expressions are equally safe; raw/unescaped modes or template fragments may bypass encoding. Review the actual syntax and write output tests.

Do not pre-encode in the controller and then let the template auto-escape again. For example, `&lt;` may render literally as `&lt;` instead of `<`; this is double encoding. Pick one layer responsible for encoding and document clearly whether model data is raw text or trusted sanitized HTML.

## 9. Rich HTML requires a sanitizer, not just an encoder

If a product allows users to author formatted content such as paragraphs, lists, or links, HTML escaping will display all markup literally as text. When a subset of HTML must be preserved, use a parser-based HTML sanitizer with an explicit tag/attribute/URL allowlist.

Sanitizers and encoders play different roles:

- A sanitizer decides which markup is allowed to exist.
- An output encoder handles data for a context at output time.
- A URL validator checks navigation or resource targets.
- CSP adds browser execution restrictions, but does not replace a sanitizer.

Never use `HtmlUtils.htmlUnescape` to "sanitize" data. Unescaping simply converts entities back to their corresponding characters; it can restore dangerous markup or meaningful characters. Never sanitize by using regexes to strip script tags because HTML parsers have complex syntax and mutation behaviors.

Once rich HTML is sanitized, insert it only into the intended HTML sink and do not concatenate raw input after the sanitization step. If content only needs plain display, use text encoding rather than allowing HTML.

## 10. Nested contexts and encoder selection rules

A value can sit inside multiple contexts simultaneously. For example, a URL in `href` involves both URL semantics and HTML attribute syntax; JavaScript in an HTML attribute involves both HTML and JavaScript parsers. No single encoder solves every layer.

| Sink example | Required controls |
|---|---|
| HTML text node | HTML content encoding or template auto-escaping. |
| `title="..."` | HTML attribute encoding and quoted attributes. |
| `href="..."` | Validate URL scheme/origin, then HTML attribute encoding. |
| JavaScript string in script | Avoid inline; if mandatory, JavaScript string encoding and HTML script-element boundary handling. |
| `onclick="..."` | Remove inline handlers; attach event listeners in static scripts. |
| CSS string | Avoid dynamic CSS; if needed, CSS string encoder and property/value validation. |
| CSS selector/property name | Enum allowlist; do not accept arbitrary identifiers. |
| JSON response | JSON serializer and response DTO allowlist. |
| JSON embedded in HTML | Avoid; if mandatory, use a framework mechanism handling HTML parser boundaries. |
| Log line | Structured logger, bounds, and escaping control characters per log sink. |
| HTTP header | Framework header APIs, validation against header grammar; never use an HTML encoder. |

Practical rule: identify which final parser will read the string and at which position; validate semantics if the value carries special meaning; encode for the exact context right before the sink; never decode again after encoding.

## 11. Spring MVC example: passing raw data safely to a template

Controllers should pass data as model values rather than building HTML manually:

~~~java
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;

@Controller
public class ProfileController {

    @GetMapping("/profile")
    public String profile(
            @RequestParam String displayName,
            Model model) {
        if (displayName.length() > 80) {
            throw new IllegalArgumentException("Display name is too long");
        }

        model.addAttribute("displayName", displayName);
        return "profile";
    }
}
~~~

In Thymeleaf, render as text:

~~~html
<p th:text="${displayName}">Display Name</p>
~~~

`th:text` treats data as text and escapes it via Thymeleaf's mechanism. Do not switch it to `th:utext` to display raw values. The controller example illustrates only a length cap; real applications also need Unicode/normalization validation per contract, authorization, and proper error handling.

## 12. Avoiding double encoding and encoding at the wrong time

Double encoding happens when the same data is encoded multiple times in the same context or already-encoded data is treated as raw data in another context. Example:

1. Controller calls `HtmlUtils.htmlEscape(name)`.
2. Template engine auto-escapes again.
3. The browser displays literal entities instead of the intended characters.

Context mismatch is even more dangerous: an HTML-escaped string placed inside a JavaScript string can still be interpreted under different rules by the JavaScript parser.

Manage data state explicitly:

- Domain/service layers hold logical values, independent of HTML.
- Response DTOs hold contract data, free of strings pre-encoded for another sink.
- The view layer is responsible for context-specific encoding.
- Sanitized HTML needs a distinct type/abstraction or reviewed raw template API; avoid reusing the same plain `String` type interchangeably for raw text and trusted markup where possible.

Do not call `htmlUnescape` to patch double encoding on an output path without understanding its origin. Fix the place that encodes wrongly or redundantly; unescaping can restore dangerous payloads.

## 13. Testing encoders in Java

Tests must verify output within the browser/parser context, not merely check whether a string contains entities. An encoder may produce valid output for one context yet be placed into the wrong context.

| Group | Input/condition | Expected result |
|---|---|---|
| HTML text | `<`, `>`, `&`, quotes, and fake markup | Displayed as text; no elements created. |
| HTML attribute | Quotes, whitespace, `>`, and event-handler-like text | Does not break out of quoted attribute; creates no new attributes. |
| Attribute name | Client sends attribute name or `on...` | Input is never used as an attribute name. |
| JavaScript string | Quotes, backslashes, newlines, closing-tag sequences | Does not escape string or break HTML document; prefer non-inline. |
| JavaScript attribute | Input into inline handler | Design rejected; switched to static listeners. |
| CSS | Delimiters, braces, semicolons, and URL-like values | Only allowlisted values; creates no extra declarations. |
| URL component | `&`, `=`, `?`, `#`, Unicode, and percent signs | Only the component is encoded; URL structure is built by builder. |
| Redirect URL | Unexpected schemes, userinfo, lookalike hosts, different ports | Rejected by URL policy. |
| JSON | Quotes, backslashes, control characters, and Unicode | Serializer produces valid JSON; no manual string concatenation. |
| JSON in HTML | Closing script sequence | Does not break HTML parser; prefer separate JSON endpoint. |
| Template | `th:text` vs `th:utext` | Text is escaped; raw mode receives only controlled sanitized HTML. |
| Double encoding | Already HTML-escaped data passed through template | Test catches literal entities; only one layer encodes. |
| Regression | Upgrading Spring, template engine, or encoder library | Context tests continue passing. |

Write integration tests that fetch actual HTML responses and parse them with browser automation or an appropriate HTML parser. Inspect the final DOM: no disallowed event handlers or elements, attributes remain bounded, and links point only to permitted targets. For JSON, parse with a JSON parser and verify schema/field allowlists.

## 14. Common implementation mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `HtmlUtils.htmlEscape` for every output | Wrong context for JavaScript, CSS, URLs, and JSON. | Pick encoder by sink or use framework APIs. |
| Using `htmlUnescape` as a sanitizer | Can restore dangerous markup. | Use a parser-based HTML sanitizer if rich HTML is needed. |
| HTML-escaping URLs while permitting any scheme | `javascript:` or disallowed targets may still remain. | Validate scheme/origin, encode components and attributes. |
| Using `forUriComponent` on an entire URL | Corrupts structural delimiters or semantics. | Use a URI builder and encode individual components. |
| Using an HTML encoder inside JavaScript strings | JavaScript parser follows different rules. | Use a JS encoder in the right position or avoid inline data. |
| Concatenating JSON manually | Quotes/control characters can break JSON or cause injection. | Use Jackson/framework serializer. |
| Using a sanitizer for every string | Mutates data and fails to protect other sinks. | Sanitize only rich HTML; encode per context elsewhere. |
| Encoding in controller then encoding again in template | Double encoding and display bugs. | Keep raw model data; let the template handle encoding. |
| Letting input construct tag/attribute names | Can create event handlers or arbitrary HTML structure. | Keep markup structure under code control. |
| Trusting template auto-escape in every mode | Raw/unescaped expressions may bypass protection. | Review modes and test actual output. |

## 15. Design and review checklist

1. Is the final sink HTML text, attribute, JavaScript, CSS, URL, JSON, log, or HTTP header?
2. Can an auto-escaping template/API be used or can data be kept out of executable contexts?
3. If using Spring `HtmlUtils`, is the data truly just plain HTML text?
4. If using OWASP Java Encoder, does the method match the exact context?
5. Are URLs parsed and validated for scheme/host/origin before encoding components?
6. Does JSON use Jackson/framework serializers and a response DTO allowlist?
7. Does rich HTML use a parser-based sanitizer with an allowlist and URL policy?
8. Are tags, attribute names, CSS properties, selectors, and executable sources controlled by the application?
9. Is data encoded before storage or encoded twice across controller and template?
10. Is there any decoding after output encoding or canonicalization at the wrong layer?
11. Do tests verify the final DOM/URL/JSON rather than only the string returned by an encoder?
12. Are Spring, template engine, and encoder dependencies pinned and receiving security updates?

`HtmlUtils` fits simple HTML escaping, while OWASP Java Encoder provides more context-specific APIs for HTML, JavaScript, CSS, and URI components. Choose encoders based on the parser that will consume the data, validate semantics separately for URLs/CSS/identifiers, use a JSON serializer for JSON, and use a sanitizer for rich HTML. Prefer template auto-escaping and safe DOM APIs, keep data raw in the domain layer, encode immediately at the sink, and test real output to catch context mismatches or double encoding.
