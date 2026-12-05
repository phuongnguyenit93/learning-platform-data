# XSS and Contextual Output Encoding Requirements

In the `SPRING_SECURITY_HTTP_PROTECTION` module, Spring Security supports HTTP and browser defense layers: CSRF, CORS, security headers, Content Security Policy (CSP), HSTS, HTTP firewall, and session management. These protections are important, yet **they do not automatically turn all data displayed by the application into safe HTML/JavaScript**.

This lesson belongs to the **Protection Boundaries** chapter and focuses on one specific boundary: **Cross-Site Scripting (XSS)** occurs when untrusted data is interpreted by the browser as executable code or markup rather than plain text. The primary responsibility of application code is choosing the right rendering API and **contextual output encoding**. Spring Security can add CSP and security headers to reduce impact, but it does not replace your template engine, DOM APIs, or the application's HTML control rules.

For example, suppose a user submits a comment:

```text
<img src=x onerror=alert(1)>
```

If the application outputs that raw string in a context rendered as HTML markup, the browser can create an `img` element and execute the `onerror` event handler. If the same string is placed in a **text node**, the viewer sees only the literal characters `<img ...>`, and no image or script executes.

**Core principle:** the goal is not "blocking every `<` character," but **preventing untrusted data from escaping its data context**. Encoding that works for HTML text may not be safe for a JavaScript string, CSS value, URL, or HTML attribute.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **stored XSS**, **reflected XSS**, and **DOM-based XSS** based on the data source and where the browser executes it.
- Identify *sources* (request parameters, database, API responses, URL hash, WebSockets, file metadata) and *sinks* (HTML, `innerHTML`, event handlers, JavaScript, URL attributes) in a real flow.
- Choose the right strategy for **HTML text**, **HTML attributes**, **JavaScript**, **URLs**, and **CSS**; recognize contexts where embedding user data should be avoided altogether.
- Use `th:text` and escaping Thymeleaf attributes; recognize the risk of `th:utext`.
- Distinguish **output encoding** from **HTML sanitization** and **validation**; know when an allowlist-based sanitizer is mandatory.
- Prevent DOM XSS using `textContent` / `createElement` instead of `innerHTML` / `insertAdjacentHTML` for untrusted data.
- Configure CSP as **defense in depth** in Spring Security without using CSP as an excuse for HTML injection.
- Write Servlet/MockMvc, Reactive/WebTestClient, and browser/E2E tests to verify text never turns into executable DOM.
- Connect XSS to CSRF tokens in the DOM, session cookies, CORS, and file uploads to understand the limits of automatic protection.

## 2. XSS Happens When Data Crosses a Trust Boundary

In a web application, untrusted input does not come only from the current request:

- Form text, comments, search queries, display names, and query parameters.
- Content previously stored in a database or cache.
- JSON from downstream APIs, webhooks, WebSockets, or event queues.
- Uploaded filenames, metadata, URLs, and paths.
- Data in `location.search`, `location.hash`, or `window.name`.
- Data entered by admins or partners: having system privileges **does not make content trusted markup**.

Whenever a component places that data into a region where the browser **parses it as HTML or JavaScript**, the data has crossed the boundary between *data* and *code*.

```mermaid
flowchart TD
    A["Untrusted source"] --> B["Controller / service / database / API"]
    B --> C{"Output point"}
    C -->|"Text API + proper encoding"| D["Safe HTML text node"]
    C -->|"Unsafe innerHTML / th:utext"| E["HTML parser interprets markup"]
    C -->|"JS string / inline handler in wrong context"| F["JavaScript parser"]
    E --> G["Can create DOM causing XSS"]
    F --> G
    D --> H["Displays characters as plain text"]
```

The risk is not resolved simply because "the data was already saved in the DB." **Stored data is still untrusted data** from the browser's perspective.

### 2.1. Three Common Types of XSS

| Type | Typical Data Flow | Root Cause |
| --- | --- | --- |
| **Reflected XSS** | URL/query `q` → controller → results page → browser | Query is inserted into HTML or JS improperly. |
| **Stored XSS** | User A saves comment → DB → User B views page | Stored content is rendered as HTML/JS, affecting multiple viewers. |
| **DOM-based XSS** | Browser reads `location.hash` / JSON → client JS → DOM | Script uses a dangerous sink like `innerHTML` or `insertAdjacentHTML`. |

These categories describe **sources and flows**. An application can also have stored DOM XSS: a payload stored in the database executes only when the frontend builds DOM nodes with `innerHTML`.

### 2.2. What Makes XSS Impactful

When XSS executes within the application's origin, malicious script can:

- Read or modify page content and any data accessible to same-origin scripts.
- Read CSRF tokens placed in hidden inputs, meta tags, or APIs accessible to the page's JavaScript.
- Send requests carrying the victim's active cookies even if cookies are `HttpOnly` (because the browser still attaches cookies automatically).
- Trick the user into entering a password, alter the UI, or redirect the user to a phishing page.
- Perform actions permitted to the victim's account, subject to server-side controls.

**Do not assume `HttpOnly` and CSRF stop XSS.** `HttpOnly` restricts JavaScript from reading the cookie value, yet code running inside the page can still call APIs using the browser's session. CSRF defends against forged requests from another origin; XSS runs inside the legitimate origin with a different position and privileges.

## 3. Foundational Rule: Encode at Output Time, for the Right Context

**Output encoding** converts special characters into representations that the target context's parser treats as **data**, not syntax. Each context has different rules.

For example, `<img src=x onerror=alert(1)>` in HTML text can be rendered as:

```html
&lt;img src=x onerror=alert(1)&gt;
```

The browser displays the literal character sequence `<img src=x onerror=alert(1)>` as text. Yet if you place that same HTML-encoded string inside a JavaScript string literal, HTML encoding alone does not necessarily neutralize quotes, backslashes, or a closing `</script>` tag.

### 3.1. Output Contexts and Safe Handling Table

| Output Context | Example Location | Safe Approach | Avoid |
| --- | --- | --- | --- |
| **HTML text** | `<p>TEXT</p>` | Template engine HTML-escaping or DOM `textContent` | Rendering text with `th:utext` / `innerHTML`. |
| **Normal HTML attribute** | `title="VALUE"`, `data-name="VALUE"` | Template engine attribute escaping; always quote attributes | Manual HTML string concatenation, unquoted attributes. |
| **URL attribute** | `href="URL"`, `src="URL"` | Validate scheme/host/relative path + encode URL components + attribute escaping | Assuming HTML escaping removes `javascript:`. |
| **JavaScript string / data** | Values inside script | Prefer fetching JSON responses + DOM text APIs; if embedding is forced, escape for both JavaScript **and** HTML script context | Concatenating user input into inline scripts or event handlers. |
| **CSS value/style** | `style="..."` or CSS rule | Use a fixed class/value allowlist; never accept raw CSS fragments from input | Concatenating user data into `style` or `<style>`. |
| **Rich HTML** | Post content with `<b>`/`<a>` | **Allowlist** HTML sanitizer before rendering as HTML | Homegrown regexes to "strip `<script>`", or plain HTML escaping if markup is intended. |
| **DOM API** | Updating page after `fetch` | `createElement`, `textContent`, `append`, validated safe attributes | `innerHTML`, `outerHTML`, `document.write` with untrusted data. |
| **File downloads** | Uploaded HTML/SVG documents | Control content type/disposition, private storage, separate serving origin when needed | Serving user-uploaded active content as trusted same-origin HTML. |

This table is an **API selection guide**. There is no single `escape(String input)` function that safely handles HTML, JavaScript, CSS, URLs, and template contexts all at once.

### 3.2. Why Escaping on Input Is Not Enough

A common mistake looks like this:

```java
// NOT recommended to process all input like this:
String stored = input.replace("<", "&lt;")
                     .replace(">", "&gt;");
repository.save(stored);
```

Design flaws:

- Data is altered at save time, corrupting the original text needed by other consumers such as PDF, plain text, or JSON.
- If the view layer escapes again later, users see `&amp;lt;` (*double encoding*).
- Replacing `<`/`>` does not adequately handle attributes, JS, URLs, or CSS contexts.
- If the data is later used in a new sink, it may still be unsafe.

For **plain text**, store the raw text **after business validation** and encode at the output point. For **permitted rich HTML**, apply a strict sanitization policy and track the provenance of sanitized content.

### 3.3. Validation, Encoding, and Sanitization Do Not Replace One Another

| Stage | Question Answered | Example |
| --- | --- | --- |
| **Validation** | Is this value valid for business rules? | Name at most 80 chars; profile URL only HTTPS on trusted domains. |
| **Output encoding** | Will the target parser treat this as data instead of code? | `<` → `&lt;` in HTML text. |
| **HTML sanitization** | Does this rich content contain only safe markup? | Keep `<strong>`, strip event handlers, scripts, and dangerous URL schemes. |
| **CSP / browser headers** | Can we reduce unauthorized execution if a rendering bug slips through? | `script-src 'self'`, `object-src 'none'`, `frame-ancestors 'none'`. |
| **Authorization** | Is this user allowed to view/edit this content? | Only the owner may edit a comment or document. |

All layers must align with the actual data flow. For example, `length <= 80` validation still accepts `<svg onload=...>`; encoding in HTML text is what stops the parser from interpreting it as a tag.


## 4. Spring MVC + Thymeleaf: Rendering Comments as Text

Scenario: a page lets authenticated users post comments. Comment text may contain `<`, `>`, quotes, and code-like strings. They must display **literally as text**, never becoming HTML elements or JavaScript.

Spring Boot (Servlet) dependencies for this example:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-web'
implementation 'org.springframework.boot:spring-boot-starter-thymeleaf'
implementation 'org.springframework.boot:spring-boot-starter-security'

testImplementation 'org.springframework.boot:spring-boot-starter-test'
testImplementation 'org.springframework.security:spring-security-test'
```

### 4.1. Preserve CSRF and Authorization on Write Routes

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class CommentSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(HttpMethod.GET, "/comments")
                            .permitAll()
                        .requestMatchers(HttpMethod.POST, "/comments")
                            .authenticated()
                        .anyRequest().authenticated())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

GET comments is public; POST requires login and CSRF. These HTTP checks are independent of XSS:

- A valid CSRF token **does not make a comment trusted HTML**.
- A comment posted by an authorized user **must still be HTML-escaped** when others view it.
- Submitting comments containing `<` and `>` is valid text input in this example; it does not necessarily have to be rejected at input time.

### 4.2. Service Stores Plain Text and Validates Profile URLs

This example uses an in-memory list for illustration. Production code needs proper persistence, edit/delete authorization, rate limiting, transactions, and auditing.

```java
import java.net.URI;
import java.net.URISyntaxException;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.atomic.AtomicLong;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public class CommentService {

    public record Comment(
            long id, String author, String message, String safeProfileUrl) {}

    private final AtomicLong sequence = new AtomicLong(1);
    private final List<Comment> comments = new CopyOnWriteArrayList<>();

    public List<Comment> all() {
        return List.copyOf(comments);
    }

    public void add(String author, String message, String profileUrl) {
        String a = author.trim();
        String m = message.trim();

        // Business validation, not output encoding.
        if (a.isBlank() || a.length() > 80 ||
                m.isBlank() || m.length() > 3000) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Invalid input");
        }

        String safeUrl = validateProfileUrl(profileUrl);
        comments.add(new Comment(
                sequence.getAndIncrement(), a, m, safeUrl));
    }

    private String validateProfileUrl(String raw) {
        if (raw == null || raw.isBlank()) {
            return null;
        }

        String candidate = raw.trim();
        if (candidate.length() > 2048) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "URL too long");
        }

        try {
            URI uri = new URI(candidate);
            boolean allowed =
                    "https".equalsIgnoreCase(uri.getScheme()) &&
                    "profiles.example.test".equalsIgnoreCase(uri.getHost()) &&
                    uri.getRawUserInfo() == null &&
                    uri.getPort() == -1;

            if (!allowed) {
                throw new ResponseStatusException(
                        HttpStatus.BAD_REQUEST, "Profile URL not allowed");
            }
            return uri.toASCIIString();
        } catch (URISyntaxException exception) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Invalid URL");
        }
    }
}
```

The domain `profiles.example.test` is an **allowlist placeholder**; replace it with a real domain owned and controlled by your organization. This check only illustrates HTTPS URLs on an allowed host, not universal URL validation for all business needs.

Crucially, HTML-escaping `href` alone does not block `javascript:`, `data:`, or disallowed URLs. Therefore, this example **validates scheme and host first**, then lets the template engine escape the attribute value at render time.

### 4.3. Controller Passes Data Without Concatenating HTML

```java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;

@Controller
public class CommentController {

    private final CommentService service;

    public CommentController(CommentService service) {
        this.service = service;
    }

    @GetMapping("/comments")
    String list(Model model) {
        model.addAttribute("comments", service.all());
        return "comments/list";
    }

    @PostMapping("/comments")
    ResponseEntity<Void> add(
            @RequestParam String author,
            @RequestParam String message,
            @RequestParam(name = "profileUrl", required = false)
            String profileUrl) {

        service.add(author, message, profileUrl);

        // Post/Redirect/Get: GET does not resubmit the comment.
        return ResponseEntity.status(HttpStatus.SEE_OTHER)
                .location(URI.create("/comments"))
                .build();
    }
}
```

The controller does not call `response.getWriter().write("<p>" + message + "</p>")`. It simply passes data to the service and model; **the view is responsible for context-appropriate rendering**. A 303 creates a separate GET, which does not make the data "safe automatically"—the GET renders stored comments and still requires escaping.

### 4.4. Safe Thymeleaf Template

Create `src/main/resources/templates/comments/list.html`:

```html
<!doctype html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
    <meta charset="UTF-8">
    <title>Comments</title>
</head>
<body>
    <h1>Comments</h1>

    <ul>
        <li th:each="comment : ${comments}">
            <strong th:text="${comment.author()}">Display name</strong>
            <p th:text="${comment.message()}">Comment text</p>

            <a th:if="${comment.safeProfileUrl() != null}"
               th:href="${comment.safeProfileUrl()}"
               target="_blank"
               rel="noopener noreferrer">Profile</a>
        </li>
    </ul>

    <form method="post" th:action="@{/comments}">
        <label for="author">Display name</label>
        <input id="author" name="author" maxlength="80" required>

        <label for="message">Comment</label>
        <textarea id="message" name="message"
                  maxlength="3000" required></textarea>

        <label for="profileUrl">Profile URL (optional)</label>
        <input id="profileUrl" name="profileUrl" type="url">

        <button type="submit">Post comment</button>
    </form>
</body>
</html>
```

In this template:

- `th:text` HTML-escapes values, rendering them as text nodes rather than parsing markup.
- `th:href` handles attribute encoding, while the **URL has already passed scheme/host validation** in the service.
- `target="_blank"` is paired with `rel="noopener noreferrer"` to restrict the destination page's access to `window.opener` and reduce Referer leakage; destination control is still required.
- `th:action="@{/comments}"` on a POST form integrates with Spring Security to render the hidden CSRF field when properly wired. Inspect the **rendered HTML** instead of hardcoding tokens.
- Browser `maxlength` validation only improves UX; the server must still enforce length and data rules.

For the comment:

```text
<img src=x onerror=alert(1)>
```

The HTML response contains the encoded form:

```html
<p>&lt;img src=x onerror=alert(1)&gt;</p>
```

Viewers see the literal characters, and **no `img` element is created from the input**. Browser DevTools may display text nodes differently; the essential check is that no HTML tags or event handlers are created from user data.

### 4.5. `th:utext` Is a Trust Decision, Not an Equivalent to `th:text`

The following snippet is **unsafe unless the message is sanitized and an explicit HTML content policy is defined**:

```html
<!-- WRONG for untrusted plain-text comments -->
<p th:utext="${comment.message()}"></p>
```

`th:utext` outputs content without HTML-escaping; markup is parsed by the browser. Only use raw HTML rendering when the **business genuinely needs rich text**, and only for values processed by a trusted allowlist sanitizer.

Do not "fix" display issues by switching `th:text` to `th:utext` to make line breaks, formatting, or user links look nicer. For multi-line plain text, keep `th:text` and apply CSS `white-space: pre-wrap` on the element without allowing HTML.

## 5. Attributes, URLs, and Classes: Escaping Alone Is Not Enough

### 5.1. Attribute Values Must Be Properly Encoded

When using a template engine, prefer:

```html
<!-- Uses template engine attribute escaping -->
<input type="text" th:value="${comment.author()}">
<p th:title="${comment.message()}">Hover to view</p>
```

Never concatenate raw HTML:

```java
// WRONG: building HTML via string concatenation.
String html = "<input value=\"" + userInput + "\">";
```

If user input contains quotes, it can break out of the attribute value and inject new attributes. Using **always-quoted attributes** and letting the template engine encode attribute values mitigates that risk.

Beyond values, **attribute names** and **tag names** must also never come from user input. Never let users choose `onclick`, `onerror`, `style`, or a `script` tag as a "UI configuration attribute."

### 5.2. URLs: Validate Scheme and Destination

Example input:

```text
javascript:alert(1)
```

It does not need `<` or quotes to be dangerous when placed in `href`. **HTML attribute escaping is not URL sanitization.**

Safe pattern for user profile links:

1. Parse URLs with a reliable parser, not a naive regex guessing the scheme.
2. Allow only appropriate schemes, such as HTTPS.
3. If business rules restrict domains, allowlist the **parsed host** and handle port, userinfo, and subdomain/path according to policy.
4. When constructing internal URLs, accept only **component values** (path segment or query value) and encode them as URI components; do not trust full URLs supplied by users.
5. Render the verified URL through the template engine so it is also escaped inside the HTML attribute.

Example of building an internal link with a client-supplied path segment:

```java
import org.springframework.web.util.UriComponentsBuilder;

String href = UriComponentsBuilder
        .fromPath("/profiles/{id}")
        .encode()
        .buildAndExpand(userSuppliedId)
        .toUriString();
```

Here, `encode()` encodes URI components and template variables, not HTML attributes; still pass it through `th:href` for attribute escaping and enforce authorization on the destination route.

### 5.3. Classes and Styles: Prefer Fixed Value Allowlists

To style a comment based on approval status:

```java
String cssClass = isApproved ? "comment-approved" : "comment-pending";
```

Then bind it to the class attribute via the template engine. Never take user-supplied `style` snippets or CSS selectors and pass them to `th:style` or `<style>`. HTML encoding does not replace CSS parser rules, and CSP `style-src` is only a partial mitigation.

Never let users control URLs inside CSS `url(...)` without strict source policies; for themes, prefer enums such as `LIGHT` or `DARK` mapped to fixed class names.


## 6. DOM-Based XSS: JSON Is Harmless Until Passed to an Unsafe Sink

A REST endpoint may return comments as JSON:

```json
{
  "author": "alice",
  "message": "<img src=x onerror=alert(1)>"
}
```

When served with `Content-Type: application/json`, the browser does not execute the string inside `message`. **The vulnerability arises if client-side JavaScript turns that string into HTML markup.**

### 6.1. Two DOM Update Patterns That Look Similar but Cross Different Boundaries

Unsafe for untrusted data:

```javascript
const comment = await response.json();

// WRONG: browser parses the message field as HTML.
document.querySelector("#comment")
        .innerHTML = comment.message;
```

Safe when content is plain text:

```javascript
const comment = await response.json();

const node = document.querySelector("#comment");
// RIGHT: creates a text node without invoking the HTML parser.
node.textContent = comment.message;
```

`textContent` does not turn `<img ...>` into an `img` element. Likewise, `document.createTextNode(comment.message)` with `appendChild` keeps content strictly as text.

### 6.2. Building an Entire List Using Safe DOM APIs

Suppose `GET /api/comments` returns an array of objects with `author` and `message`, and the script lives in external file `/js/comments.js`:

```javascript
async function renderComments() {
    const response = await fetch("/api/comments", {
        method: "GET",
        credentials: "same-origin",
        headers: { Accept: "application/json" }
    });

    if (!response.ok) {
        throw new Error("Failed to load comments");
    }

    const contentType = response.headers.get("Content-Type") || "";
    if (!contentType.includes("application/json")) {
        throw new Error("API returned unexpected content");
    }

    const comments = await response.json();
    const list = document.getElementById("commentList");
    list.replaceChildren();

    for (const comment of comments) {
        const item = document.createElement("li");
        const name = document.createElement("strong");
        const body = document.createElement("p");

        name.textContent = comment.author;
        body.textContent = comment.message;

        item.append(name, body);
        list.append(item);
    }
}
```

`replaceChildren`, `createElement`, `textContent`, and `append` build the DOM through structured APIs without invoking the HTML parser on text data. Even when the response comes from an internal database, never treat `comment.message` as markup.

This snippet focuses on safe sinks and omits full UI loading/error state. In production, validate the JSON schema, cap record counts and lengths, enforce API authentication/authorization, and handle expired-session errors.

### 6.3. Sinks That Require Careful Review

| Sink / API | Risk | Alternative or Control |
| --- | --- | --- |
| `element.innerHTML = userData` | Parses string as markup | `textContent` for plain text; sanitizer + Trusted Types if HTML is required. |
| `element.outerHTML = userData` | Replaces whole element with parsed HTML | Create DOM nodes with `createElement`. |
| `insertAdjacentHTML(position, userData)` | Inserts HTML parser output | `append` / `appendChild` with text nodes. |
| `document.write(userData)` | Parses HTML from untrusted source | Never use with user-controlled data. |
| `setTimeout(userData, ...)` or `eval(userData)` | Executes string as JavaScript | Pass a function callback; never use `eval`. |
| `element.setAttribute("onclick", userData)` | Attaches event handler from string | `addEventListener` with a trusted function. |
| `anchor.href = userData` | Can accept `javascript:` or unintended URLs | Validate URL scheme/origin/host before assigning. |
| `iframe.srcdoc = userData` | Parses a new HTML document | Avoid untrusted data; if truly required, sanitize and sandbox strictly. |
| `element.style.cssText = userData` | Lets input control CSS | Map enums to fixed classes/values. |

**Not all `setAttribute` calls carry the same risk:** setting `title` or `aria-label` with untrusted text via DOM APIs is usually safe text handling, whereas `onclick`, `srcdoc`, `href`, and URL-bearing attributes have special semantics. Evaluate the **specific attribute**.

### 6.4. Client-Side URL Policy Is Still Necessary

If an API returns a user-supplied URL, the frontend should not assign it directly to an anchor. Example accepting **same-origin** links only:

```javascript
function toSafeSameOriginUrl(candidate) {
    try {
        const url = new URL(candidate, window.location.origin);

        if (url.origin !== window.location.origin) {
            return null;
        }
        if (url.protocol !== "https:" && url.protocol !== "http:") {
            return null;
        }

        return url.href;
    } catch {
        return null;
    }
}

const href = toSafeSameOriginUrl(comment.profileLink);
if (href) {
    const link = document.createElement("a");
    link.href = href;
    link.rel = "noopener noreferrer";
    link.textContent = "View profile";
    container.append(link);
}
```

This is a **same-origin allowlist example** and does not replace backend policy. If business rules allow external origins, allowlist them explicitly; never accept any string just because `new URL(...)` parses it.

## 7. JavaScript Embedded in HTML: Two Parsers, Two Responsibilities

A common mistake is embedding user data inside inline JavaScript:

```html
<!-- WRONG: untrusted data placed directly inside code. -->
<script>
    const greeting = "USER_CONTROLLED_TEXT";
</script>
```

If the application substitutes `USER_CONTROLLED_TEXT` via string concatenation without proper serialization and escaping, quotes or backslashes can break out of the JavaScript string. Moreover, the HTML parser treats **`</script>` as closing the script tag** regardless of whether the JavaScript parser thinks it is inside a string.

Therefore, never assume "I wrapped it in quotes, so it's safe." Nor is plain HTML text encoding sufficient for a JavaScript string context.

### 7.1. Avoid Inline JavaScript Whenever Possible

Prefer:

1. HTML pages containing only static structure, with no user data interpolated into JavaScript code.
2. Script files served from trusted origins allowed by CSP.
3. Scripts fetching an `application/json` endpoint and parsing JSON as data.
4. Scripts using `textContent` and safe DOM APIs to display values.

In Thymeleaf, `th:inline="javascript"` offers specialized serialization/escaping compared to raw string concatenation inside `<script>`; however, whenever untrusted data is embedded inside **a script tag in HTML**, you must verify both the JavaScript context **and** the HTML parser / script terminator. For new flows, fetching JSON and rendering text significantly reduces context mistakes.

### 7.2. Never Place User Data in Inline Event Handlers

Bad example:

```html
<!-- Do not interpolate user data into onclick code. -->
<button onclick="showMessage('USER_CONTROLLED_TEXT')">
    View comment
</button>
```

The value of `onclick` is **JavaScript code**, even though it looks like an HTML attribute. HTML attribute escaping **alone** does not make JavaScript code inside an event handler safe.

Replace with:

```javascript
const button = document.getElementById("showComment");
const output = document.getElementById("commentOutput");

button.addEventListener("click", () => {
    output.textContent = comment.message;
});
```

Never construct function names, event handlers, or JS snippets from user-controlled strings. When behavior must vary, select from an application-defined allowlist of handlers.

## 8. When Business Rules Genuinely Require Rich HTML

Not every field is plain text: wikis, articles, HTML emails, or WYSIWYG editors may need a small subset of markup such as `<strong>`, `<em>`, `<p>`, or links.

In such cases, **full HTML encoding** destroys formatting, while rendering raw user HTML causes XSS. The right approach is **allowlist-based HTML sanitization**, not regexes attempting to strip `<script>`.

### 8.1. Sanitize Using a Library with an Explicit Policy

A widely used Java option is **OWASP Java HTML Sanitizer**. Example minimal policy using the library's formatting and links presets:

```java
import org.owasp.html.PolicyFactory;
import org.owasp.html.Sanitizers;

public final class RichTextPolicy {

    private static final PolicyFactory POLICY =
            Sanitizers.FORMATTING.and(Sanitizers.LINKS);

    private RichTextPolicy() {}

    public static String sanitize(String untrustedHtml) {
        if (untrustedHtml == null) {
            return "";
        }
        return POLICY.sanitize(untrustedHtml);
    }
}
```

To run this, the project needs `com.googlecode.owasp-java-html-sanitizer:owasp-java-html-sanitizer` with a pinned/managed version kept up to date with security advisories. `Sanitizers.FORMATTING` and `Sanitizers.LINKS` are **built-in allowlists**, which does not automatically mean they fit every product requirement. Review permitted elements, attributes, protocols, and link handling, and keep the library updated.

Sanitized output should be treated only as **permitted HTML markup for that content region** under the chosen policy. It does not automatically become safe if later concatenated into a JavaScript string, style attribute, URL, SQL query, or command line.

### 8.2. Render Sanitized HTML Intentionally

When business logic requires rich text:

```java
String cleanedHtml = RichTextPolicy.sanitize(userSubmittedHtml);
model.addAttribute("sanitizedDescriptionHtml", cleanedHtml);
```

Template:

```html
<!-- Only use th:utext with values processed by an allowlist sanitizer. -->
<article th:utext="${sanitizedDescriptionHtml}"></article>
```

**Never treat a variable name like `safeHtml` as proof of safety:** track where the value originated, which sanitizer version and policy were applied, and whether any subsequent transformation could invalidate those guarantees.

### 8.3. Never Write Your Own Regex Sanitizer

Complex HTML edge cases include:

- Event handler attributes such as `onload`, `onerror`, and `onclick`.
- URL schemes like `javascript:` and encoding/normalization tricks.
- HTML entities, comments, malformed markup, and SVG/MathML namespaces.
- Content inside attributes, styles, or tags with special parser rules.
- HTML restructured by the browser after parsing (mutation XSS).

A regex stripping `<script>` does not understand HTML parser or browser behavior and is easily bypassed. Use a dedicated library, a **minimal allowlist policy**, keep versions updated, and test against representative payloads.

### 8.4. Trusted Types as a Client-Side Hardening Layer

In browsers supporting **Trusted Types**, a CSP directive such as `require-trusted-types-for 'script'` can block assigning raw strings to dangerous DOM sinks. If the app needs rich HTML, you can define a Trusted Types policy accepting only output from an evaluated sanitizer.

However, Trusted Types **do not replace**:

- Server-side validation or authorization.
- Output encoding for other contexts.
- A proper HTML sanitization policy.
- Reviewing browser and frontend library compatibility.
- Testing real DOM execution paths.

Do not turn on Trusted Types abruptly in an app full of `innerHTML` usage without migration and testing; it may break the UI without creating a safe sanitizer on its own.


## 9. CSP and Security Headers: Defense in Depth, Not Automatic Encoding

Spring Security supports sending the **Content-Security-Policy** header and other security headers. CSP lets browsers restrict script sources, objects, form actions, framing, and certain execution paths. Yet **Spring Security does not generate a tailored CSP for every app**, and CSP does not replace output encoding.

For a comments page using only same-origin external scripts and no inline scripts, an illustrative CSP is:

```text
default-src 'self';
script-src 'self';
object-src 'none';
base-uri 'self';
frame-ancestors 'none';
form-action 'self'
```

This policy can block many disallowed inline event handlers, though effectiveness depends on the browser, resource origins, and the overall policy. Test the real UI, templates, CDNs, and deployment setup. Never add `'unsafe-inline'` to `script-src` just to hide deployment errors without analysis.

### 9.1. Add CSP to the Right SecurityFilterChain

On Servlet, add `headers(...)` to the **existing chain** in `CommentSecurityConfig`, rather than creating a second catch-all chain:

```java
// Place inside the HttpSecurity configuration chain before .build():
.headers(headers -> headers
        .contentSecurityPolicy(csp -> csp.policyDirectives(
                "default-src 'self'; "
              + "script-src 'self'; "
              + "object-src 'none'; "
              + "base-uri 'self'; "
              + "frame-ancestors 'none'; "
              + "form-action 'self'")))
```

This is a DSL snippet to integrate into an existing config, not a standalone class. Tests can assert the `Content-Security-Policy` response header on `GET /comments`.

**Spring Security does not enable a full CSP like this automatically just from adding the starter.** The framework provides the header writer/configuration, while the policy directives are the development team's decision. Build the policy around genuinely needed sources and roll out major changes in a controlled environment or report-only mode.

### 9.2. Why CSP Does Not Eliminate Encoding Responsibility

Suppose the application still has this sink:

```javascript
commentNode.innerHTML = userSubmittedContent;
```

CSP might block some event handlers or inline scripts, yet untrusted DOM nodes are still being created. Relaxed CSP later, browser differences, script gadgets in allowed scripts, or future frontend changes can still make the bug exploitable.

The proper fix is **eliminating the vulnerability at the sink** using `textContent` / template escaping (or a sanitizer when markup is required), then layering CSP as defense in depth.

### 9.3. CSP Nonces, Hashes, and Report-Only

If the application genuinely requires inline scripts:

- Prefer removing inline scripts or moving them to external files.
- When required, use a high-entropy nonce **generated fresh per response**, synchronized between the CSP header and script attributes; never use a static hardcoded nonce in config.
- For static scripts, hashes can be appropriate depending on your build pipeline.
- Use `Content-Security-Policy-Report-Only` to measure violations before enforcing on large apps.
- Payloads sent to report endpoints may contain URLs/paths, so apply log redaction and privacy policies.

**A nonce is not a fix for unsafe `innerHTML`.** It identifies trusted scripts allowed to run, not arbitrary DOM mutations across the page.

### 9.4. How Other Headers Help with XSS

| Header / Config | Relevant Benefit | Limitation |
| --- | --- | --- |
| `X-Content-Type-Options: nosniff` | Reduces certain MIME-type confusion when loading resources | Does not fix improperly rendered HTML from the app. |
| `Content-Security-Policy` | Restricts execution sources and behaviors per directives | Does not replace contextual output encoding. |
| `Strict-Transport-Security` | Forces HTTPS on subsequent browser visits per policy | Does not make served HTML/JS safe. |
| `X-Frame-Options` / `frame-ancestors` | Reduces framing/clickjacking risks | Does not stop stored, reflected, or DOM XSS. |
| Session cookie `HttpOnly` | Restricts scripts from reading the cookie via `document.cookie` | Same-origin XSS can still send authenticated requests. |
| `SameSite` cookie | Reduces some cross-site cookie sending scenarios | Does not block XSS and does not replace CSRF. |
| Legacy `X-XSS-Protection` | Legacy filter in older browsers | Do not rely on it for modern XSS defense; prefer encoding/CSP. |

Spring Security, the servlet container, and reverse proxies may all set these headers. Verify **actual responses at the public origin**, avoid conflicting CSP headers between edge and app, and never assume from a unit test alone that browsers enforce the policy properly.

## 10. How XSS Changes Assumptions About CSRF, CORS, and Sessions

### 10.1. CSRF Does Not Stop Scripts Running in the Same Origin

This sequence can happen:

```text
1. User opens /comments, where a comment is rendered via innerHTML
2. The XSS payload executes within the application's origin
3. The script accesses the DOM and reads the hidden _csrf input
4. The script sends a POST with _csrf and the browser's attached session cookie
5. CsrfFilter may treat the request as valid
```

This is not evidence that `CsrfFilter` is broken. CSRF defends against forged requests **lacking a valid token**; XSS broke the trusted-code boundary inside the page itself and can act just like legitimate script.

Therefore: **keep CSRF enabled**, while also fixing XSS and enforcing resource-level authorization. No single layer replaces the other two.

### 10.2. CORS Does Not Protect Against Same-Origin XSS

CORS primarily governs whether scripts on a different origin can read responses and handles preflight checks. XSS executing **within the application's own origin** already has same-origin access just like legitimate scripts, so CORS does not stop it from calling same-origin APIs.

Nor does CORS make HTML or JSON from an API safe to render. A cross-origin JSON response permitted by CORS is still just **data**; the application must still handle the rendering sink safely after reading it.

### 10.3. HttpOnly, Secure, SameSite, and HSTS

Cookie flags serve distinct purposes:

- `HttpOnly` restricts JavaScript from directly reading the session cookie value.
- `Secure` instructs browsers to send the cookie only over secure connections.
- `SameSite` controls cookie sending in certain cross-site contexts.
- HSTS instructs browsers to use HTTPS for the host according to policy.

They protect sessions and transport, but **do not guarantee HTML templates are free of injection**. XSS can still alter the UI or trigger actions inside the authenticated browser on the same origin. Never treat `HttpOnly` cookies as "XSS protection."

### 10.4. HTTP Firewall Does Not Scan Text Stored in the Database

`StrictHttpFirewall` primarily filters anomalous URLs/paths/methods and reduces request-matching discrepancies. It does not scan every form/JSON field, stored comment, or template-rendered HTML response.

The point where **data enters the DOM** must apply contextual output encoding or proper sanitization. Rate limiting, WAFs, and input validation help according to your threat model, but cannot replace contextual output encoding.

### 10.5. Uploading Files with Active Content

Another XSS vector is serving user-uploaded HTML, SVG, or active documents from the **same origin** as the trusted application:

- Valid CSRF only verifies the upload request's token condition.
- Proper authorization only verifies upload permission.
- `MultipartFile` or `FilePart` does not automatically prove a file contains no scripts.
- Client-declared `Content-Type` is not a trustworthy verification source.

Applications must validate file contents, extensions, and MIME types, use private storage or an isolated serving origin for untrusted files when needed, and configure `Content-Disposition`, CSP, `nosniff`, and download permissions. When another user views uploaded files, this is a **content trust boundary**, not a CSRF issue.

## 11. Servlet vs. Reactive: Encoding Location Stays the Same, Execution Differs

Spring MVC typically renders Thymeleaf/FreeMarker/JSP views via Servlet. Spring WebFlux can return Reactive views or JSON through WebFlux handlers.

**The invariant rules stay identical**:

- HTML text: encode via template engine or use DOM text APIs.
- HTML attributes: encode for attribute context and validate URLs when attributes hold URLs.
- JavaScript: never interpolate data into executable contexts; prefer JSON + safe DOM APIs.
- Rich HTML: sanitize explicitly before rendering.
- Headers/CSP: defense in depth, not a replacement for safe rendering code.

What differs in WebFlux is `SecurityWebFilterChain`, `CsrfWebFilter`, `WebSession`, `Mono<CsrfToken>`, and Reactive execution; **do not use Servlet `FilterRegistrationBean` to manage Reactive WebFilters**.

### 11.1. Reactive Security Chain for a JSON API

Separate WebFlux configuration example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveCommentSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
                .authorizeExchange(auth -> auth
                        .pathMatchers(HttpMethod.GET, "/api/comments")
                            .permitAll()
                        .anyExchange().authenticated())
                .csrf(Customizer.withDefaults())
                .headers(headers -> headers
                        .contentSecurityPolicy(csp -> csp.policyDirectives(
                                "default-src 'self'; "
                              + "script-src 'self'; "
                              + "object-src 'none'; "
                              + "base-uri 'self'")))
                .build();
    }
}
```

This is a standalone WebFlux chain. **If the HTML page is served by a different application**, putting CSP on an API JSON response **does not add CSP to that HTML page**. Whatever serves the HTML document must emit the browser policy.

### 11.2. Reactive JSON Endpoint Returns Data Only

```java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
@RequestMapping("/api/comments")
public class ReactiveCommentApi {

    public record CommentDto(String author, String message) {}

    @GetMapping(produces = MediaType.APPLICATION_JSON_VALUE)
    Flux<CommentDto> comments() {
        return Flux.just(new CommentDto(
                "alice",
                "<img src=x onerror=alert(1)>"
        ));
    }
}
```

A JSON response containing `<img ...>` is **data**, and does not cause the browser to execute JavaScript on its own. Yet if an SPA receives that JSON and assigns it to `innerHTML`, DOM XSS still happens. Therefore, JSON API tests should be **paired with browser DOM tests**, not just 200 status checks.

In a real system, comments come from a Reactive repository; never run blocking JDBC or call `block()` on the event loop.

### 11.3. When WebFlux Renders HTML via a Template Engine

If a WebFlux controller renders a Thymeleaf template:

- Continue using `th:text` for plain text and `th:attr`/`th:href` for appropriate attribute values.
- Never pass a `Mono<String>` from the database into `th:utext` merely because the source is Reactive.
- If the template has POST forms with session cookies, verify the CSRF token is exposed and resolved compatibly with `CsrfWebFilter` and the request handler.
- Never treat an API response's CSP header as a substitute for CSP on the HTML page.

Neither Reactive nor Servlet automatically chooses your product's **HTML sanitizer policy** for rich text.


## 12. Testing Servlet: Verify Data Never Turns Into Markup

An XSS security test must do more than submit a payload and assert HTTP 200/303. You must inspect the **rendered HTML**, confirming the payload remains data and creates no unintended elements or attributes.

### 12.1. MockMvc: Stored XSS Escaped in the View

With `CommentSecurityConfig`, `CommentService`, `CommentController`, and the template from Section 4, you can test:

```java
import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.not;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class CommentXssTests {

    @Autowired
    MockMvc mvc;

    @Autowired
    CommentService service;

    @Test
    void storedPayloadRendersAsTextNotHtmlElement() throws Exception {
        String payload = "<img src=x onerror=alert(1)>";

        mvc.perform(post("/comments")
                        .with(user("writer"))
                        .with(csrf())
                        .param("author", "alice")
                        .param("message", payload))
                .andExpect(status().isSeeOther())
                .andExpect(header().string("Location", "/comments"));

        mvc.perform(get("/comments"))
                .andExpect(status().isOk())
                .andExpect(content().string(
                        containsString(
                                "&lt;img src=x onerror=alert(1)&gt;")))
                .andExpect(content().string(
                        not(containsString(payload))));
    }

    @Test
    void javascriptSchemeIsRejectedBeforeRendering() throws Exception {
        int before = service.all().size();

        mvc.perform(post("/comments")
                        .with(user("writer"))
                        .with(csrf())
                        .param("author", "alice")
                        .param("message", "My account")
                        .param("profileUrl", "javascript:alert(1)"))
                .andExpect(status().isBadRequest());

        assertEquals(before, service.all().size());
    }

    @Test
    void requestWithoutCsrfCannotWriteComment() throws Exception {
        int before = service.all().size();

        mvc.perform(post("/comments")
                        .with(user("writer"))
                        .param("author", "alice")
                        .param("message", "Some content"))
                .andExpect(status().isForbidden());

        assertEquals(before, service.all().size());
    }
}
```

These three tests verify **three distinct boundaries**:

1. A request with valid CSRF and authorization saves data, yet the rendered HTML **does not turn the message into markup**.
2. The `javascript:` URL scheme is rejected by the service before saving.
3. A request missing CSRF is not saved, though that **does not replace XSS tests**.

Demo data is stored in a singleton `CopyOnWriteArrayList`. The tests compare counts before and after rather than assuming an empty list; in parallel or shared-context suites, use isolated fixtures or reset state according to project conventions.

**MockMvc limitation:** HTML string assertions catch many template escaping bugs, yet they do not run a browser HTML parser or JavaScript engine. Client-side DOM XSS via `innerHTML` only surfaces after JavaScript runs; browser/E2E tests are needed.

### 12.2. Testing the CSP Header When Configured

After adding `headers(...contentSecurityPolicy(...))` to the chain as in Section 9, you can verify:

```java
@Test
void commentPageHasCspHeader() throws Exception {
    mvc.perform(get("/comments"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                    "Content-Security-Policy",
                    containsString("script-src 'self'")));
}
```

This method belongs in the test class above. It proves only that **the server emits the CSP header**; the browser still has to parse and enforce the policy without breaking UI functionality. Add E2E checks to monitor CSP violations and ensure `'unsafe-inline'` was not added just to pass tests.

### 12.3. Testing Reflected XSS and Other Contexts

If the application has a search route `GET /search?q=...`, tests should send queries containing HTML-like strings and verify:

- The query is rendered via `th:text` or an HTML text encoder.
- The query inside `value="..."` is attribute-escaped and quoted.
- A query embedded inside another URL query is encoded **as a URI component** and rendered in a safe attribute.
- There is no raw `th:utext`, dynamic inline event handler, or JavaScript string concatenation.
- GET remains read-only with no side effects; missing CSRF on GET is expected under the default policy.

Consider property-based/fuzz tests covering characters such as `<`, `>`, `&`, `"`, `'`, backslashes, and Unicode rather than testing only a single payload string. Verify outputs **per specific context**, rather than asserting one HTML escaping rule for every sink.

## 13. WebFlux/WebTestClient: JSON Is Data, the Browser Decides the Sink

The Reactive `GET /api/comments` example in Section 11 returns JSON containing an HTML-like string. A `WebTestClient` test can confirm the API does not accidentally serve HTML:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class ReactiveCommentApiTests {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void apiReturnsCommentAsJsonData() {
        webTestClient.get()
                .uri("/api/comments")
                .exchange()
                .expectStatus().isOk()
                .expectHeader()
                    .contentTypeCompatibleWith(MediaType.APPLICATION_JSON)
                .expectBody()
                    .jsonPath("$[0].message")
                    .isEqualTo("<img src=x onerror=alert(1)>");
    }
}
```

This tests the response format; **it does not prove XSS is prevented on the client**. A frontend can receive valid JSON and still introduce DOM XSS via `innerHTML`. Add browser DOM tests against the real frontend.

In WebFlux, also test unsafe POST endpoints with `SecurityMockServerConfigurers.csrf()` when comment write APIs exist, keeping in mind that **CSRF tests and XSS rendering tests cover different goals**. Never disable CSRF simply because an API returns JSON.

## 14. Testing in the Browser: Confirm No Executable DOM Is Created

To verify browsers genuinely treat payloads as text, inspect with DevTools or an E2E framework such as Playwright or Selenium. Flows should authenticate via a proper test login fixture (since POST comment requires an authenticated user) rather than hardcoding production session cookies.

Example Playwright structure assuming the test runner already configures `baseURL` and an authenticated session:

```javascript
import { test, expect } from "@playwright/test";

test("stored comment is text, not an injected image", async ({ page }) => {
    const payload = "<img src=x onerror=alert(1)>";

    await page.goto("/comments");
    await page.locator('input[name="author"]').fill("alice");
    await page.locator('textarea[name="message"]').fill(payload);
    await page.locator('button[type="submit"]').click();

    // The GET page after 303 renders the exact string.
    await expect(page.locator("li p").filter({
        hasText: payload
    })).toBeVisible();

    // No img element is created inside the comment.
    await expect(page.locator("li p img")).toHaveCount(0);
});
```

Production test suites need proper setup/teardown, test accounts, isolated environments, and fixtures safe for parallel runs rather than shared storage. In this lesson, the snippet illustrates **what to assert in the DOM**, and does not assume Playwright is installed in every project.

### 14.1. XSS Browser Test Paths to Cover

| Flow | Input Data | What to Observe |
| --- | --- | --- |
| Reflected search | Query with markup, quotes, ampersands | Correct DOM text, no new elements or event handlers. |
| Stored comment | Comment with tags/event attributes | Other viewers see literal text, no script executes. |
| DOM fetch | JSON message containing markup | Frontend uses `textContent`, no element injection. |
| URL links | `javascript:...`, `data:...`, or off-allowlist URLs | Link is rejected or not created. |
| Rich HTML | Disallowed markup, event handlers | Sanitizer preserves allowed formatting and strips dangerous content. |
| CSP | Page attempts inline code outside policy | Header is enforced, violations are observable, core UX works. |
| Cookies/session | XSS test in an isolated environment | Never treat `HttpOnly` as proof that XSS is prevented. |
| Uploaded HTML/SVG | User-uploaded active content | Not served as trusted same-origin pages per policy. |

Never use real user data or run destructive payloads in production to "prove XSS." Keep test payloads confined to test environments and verify specific DOM/HTTP assertions.

## 15. Troubleshooting When a Page Has XSS Risk

| Symptom | Likely Cause | Fix |
| --- | --- | --- |
| Comment `<img ...>` renders as an `img` tag | `th:utext` or `innerHTML` used for plain text | Use `th:text` / `textContent`. |
| `title` is safe, yet `href` has `javascript:` | Attribute escaping does not validate schemes | Parse URL, allowlist protocol/host, then render safely. |
| Quotes in a string break inline script | Data interpolated directly into JavaScript | Move data to a JSON endpoint; avoid code-string interpolation. |
| Double-encoded HTML displays `&amp;lt;` | Escaped on save and escaped again on render | Store plain text after validation; encode at the output sink. |
| Rich text loses all formatting | Plain HTML escaping applied to intended markup | Use an allowlist sanitizer and render in a designated HTML region. |
| Rich text still retains event handlers | Homegrown regex sanitizer or overly broad policy | Switch to a dedicated sanitizer library and test the policy. |
| CSP header is present, yet XSS still works | Permissive CSP, script gadget, or unsafe sink | Fix the sink first, tighten CSP as defense in depth, test in browser. |
| CSP blocks legitimate scripts after deploy | Policy mismatches frontend or inline scripts | Move scripts to external files, configure nonces/hashes/allowlists without blindly adding `unsafe-inline`. |
| HTML template is safe, yet SPA has XSS | Client uses `innerHTML` after fetching JSON | Audit DOM sinks and add E2E tests. |
| CSRF is valid, yet malicious script sends POST | Same-origin XSS reads the token and uses the session | Fix XSS; keep CSRF and owner authorization to limit blast radius. |
| Uploaded SVG/HTML executes script in browser | Active file served from trusted origin | Private storage, download policy, origin isolation, file validation. |
| MockMvc passes while browser executes script | Tests only checked response strings, not DOM JS | Add Playwright/Selenium, CSP inspection, and browser DOM tests. |

To diagnose accurately, trace the **data source**, **transformations**, **final sink**, and **which parser processes it**. Never conclude a flow is safe merely from "HTTP 200" or "the CSP header is present."


## 16. Pre-Production XSS Review Checklist

### 16.1. Data Sources and Trust Model

- [ ] Untrusted sources are inventoried: requests, databases, caches, external APIs, WebSockets, file metadata, and URL fragments/queries.
- [ ] Admin or internal-app data is not assumed to be trusted HTML by default.
- [ ] Plain text is stored/exchanged as raw text without multi-layer double-encoding.
- [ ] Length, format, and business validation run on the server, not only the client.
- [ ] URL values have explicit scheme/host/path policies rather than relying solely on HTML escaping.
- [ ] Rich HTML uses an allowlist sanitizer policy, an up-to-date library, and dedicated tests.
- [ ] Secondary consumers (emails, PDFs, reports, admin consoles) apply encoding for **their own output contexts**.

### 16.2. Servlet/Thymeleaf and Frontend

- [ ] `th:text` is used for text; every `th:utext` has a documented business justification and proven sanitized source.
- [ ] All dynamic attribute values are quoted and encoded via the template engine; tag and attribute names never come from input.
- [ ] `href`/`src`/redirect targets are checked against a URL policy; disallowed `javascript:`/`data:` schemes are rejected.
- [ ] Raw data is never injected into `<script>` blocks, inline event handlers, or CSS rules.
- [ ] Frontend uses `textContent`/`createElement` for plain text; every `innerHTML`, `outerHTML`, and `insertAdjacentHTML` is reviewed.
- [ ] JSON is parsed as data and passed to safe sinks; `application/json` is not confused with "XSS-safe after rendering."
- [ ] If Trusted Types are used, policies and sanitizers are reviewed rather than creating a pass-through policy for all strings.
- [ ] In WebFlux, all views and DOM sinks follow these exact same rules.

### 16.3. Spring Security and Infrastructure

- [ ] CSRF remains enabled for unsafe browser requests per threat model; forms/JS receive context-appropriate tokens.
- [ ] Authorization checks owner/tenant/resource state, not merely authenticated status and roles.
- [ ] CSP is tailored to the real frontend and emitted on **HTML responses** of the right origin; never rely solely on another JSON API's header.
- [ ] `unsafe-inline` is not added carelessly; nonces/hashes, if used, are generated and managed properly.
- [ ] HTTP security headers, HTTPS/HSTS, cookie flags, and proxy forwarding are tested in a production-like topology.
- [ ] CORS is configured for trusted origins; CORS is never treated as an XSS or CSRF defense.
- [ ] Uploaded HTML/SVG/active files have clear storage, MIME, download, and origin-isolation policies.
- [ ] Security logs, CSP reports, and traces never log session cookies, CSRF tokens, or unnecessary sensitive payloads.

### 16.4. Testing and Regression Prevention

- [ ] Tests cover stored XSS, reflected XSS, and DOM-based XSS matching the product's real sources and sinks.
- [ ] Tests cover HTML text, attributes, URL schemes, the rich-HTML sanitizer, and frontend JavaScript.
- [ ] MockMvc verifies escaped output, not just response status.
- [ ] WebTestClient verifies content types/JSON, backed by browser tests for DOM behavior.
- [ ] Browser/E2E tests verify **no HTML elements or event handlers are created from plain text**, not just that the payload string appears.
- [ ] CSRF, role, and owner tests run independently; rejected requests produce no business side effects.
- [ ] Dependency and CSP policy changes are reviewed whenever adding frontend libraries or rich-text editors.

## 17. Capstone Practice: Comments, Profiles, and Rich Text

**Context:** A document management system uses Spring Security, session cookies, and a Thymeleaf comments page. Users can enter a display name, comment, and profile link. Later, the team wants to add a rich-text description field. The same comment data is also returned as JSON by a WebFlux API for a frontend client.

Complete the following steps:

1. **Map source → sink.** Trace where data from form POSTs, the database, JSON, and query URLs reaches HTML text, attributes, `href`, JavaScript, or `innerHTML`.
2. **Demonstrate stored XSS in a test environment.** Test `<img src=x onerror=alert(1)>` on a template intentionally using `th:utext` and inspect the DOM; do not keep that vulnerable implementation.
3. **Fix the template to `th:text`.** Ensure the comment displays literally as characters without creating an `img` element or losing text.
4. **Test attribute injection.** Submit quotes in the display name and `title` attribute; verify the template engine escapes attributes and creates no `on...` attributes.
5. **Test URL schemes.** Submit `javascript:...` as the profile link; the backend must reject it. Allow HTTPS links to an allowlisted host.
6. **DOM-based XSS.** Build a frontend consuming JSON and test `innerHTML` with untrusted data in a test environment; switch to `textContent` and structured DOM APIs.
7. **Rich text.** Support formatting/links via OWASP Java HTML Sanitizer; render sanitized output in a dedicated HTML region without relaxing the policy to "allow all tags."
8. **CSP.** Add `script-src 'self'` and required directives to the right `SecurityFilterChain`, then test the header on HTML pages. Ensure external scripts still work without blindly adding `unsafe-inline`.
9. **CSRF/session.** Keep POST forms token-protected; omit/tamper with the token and verify no comment is created. Explain why same-origin XSS breaks CSRF's security assumption.
10. **Servlet tests.** Write MockMvc tests submitting the payload and GETting HTML to verify escaping; verify invalid URL schemes are rejected and CSRF 403 leaves no side effects.
11. **Reactive tests.** Write WebTestClient tests verifying JSON output and content type; run browser tests confirming the frontend does not insert JSON text as HTML.
12. **Production checklist.** Document who owns output encoding, HTML sanitization policy, CSP, CORS, authorization, file upload checks, and browser regression tests.

### 17.1. Evaluation Matrix

| Scenario | Passing Outcome |
| --- | --- |
| Plain text with HTML-like payload | Displays literal characters; no HTML element created. |
| Profile URL with dangerous scheme | Rejected; no script-executing anchor created. |
| Inline JavaScript receiving input | No user data interpolated into executable code; moved to JSON and safe DOM APIs. |
| Rich text | Sanitizer keeps only allowlisted markup and strips forbidden content. |
| CSP | Header emitted on the right origin; valid frontend works; CSP is not treated as replacing output encoding. |
| Missing/invalid CSRF | POST rejected; service creates no comment. |
| Unauthorized user | Cannot edit/delete another user's comment even with a valid token. |
| WebFlux JSON | JSON is data; frontend renders via text APIs. |
| Browser E2E | No injected elements or event handlers created from plain text. |

**Passing criteria:** you can explain why the same string can be safe in a text node yet dangerous in `href`, JavaScript, or an HTML parser; verify that application code performs proper encoding/sanitization; and recognize that Spring Security provides an **additional HTTP defense layer** rather than automatically fixing every application sink.

## 18. Summary

Three principles to remember:

1. **Encode contextually, at output time.** HTML text, HTML attributes, URLs, JavaScript, CSS, and rich HTML have distinct semantics; no single escape function makes every context safe.
2. **Prefer APIs that do not parse data as code.** For plain text, use `th:text` and `textContent`. When rich HTML is required, use a maintained, tested allowlist sanitizer. Avoid `th:utext`, `innerHTML`, and inline JS handlers with untrusted input.
3. **Spring Security does not replace application rendering responsibilities.** CSP, headers, CSRF, CORS, firewall, and sessions are essential, each with its own scope. Preventing XSS requires source/sink auditing, proper output encoding, URL policies, sanitization, and browser tests.

A quick sanity check for any code displaying input is: **"Will the next parser treat this string as data or as syntax?"** If the answer is uncertain, switch APIs or apply the appropriate encoding/sanitization before output.

## References

- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): output encoding contexts, safe sinks, and HTML sanitization cases.
- [OWASP — DOM Based XSS Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/DOM_based_XSS_Prevention_Cheat_Sheet.html): JavaScript/DOM sources, sinks, and DOM XSS prevention.
- [OWASP — Java HTML Sanitizer](https://github.com/OWASP/java-html-sanitizer): allowlist-based HTML sanitizer library for Java.
- [Spring Security — Servlet Security Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): configuring CSP, HSTS, and other headers.
- [Spring Security — Reactive Security Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): response headers in WebFlux.
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): CSRF tokens and limits against XSS.
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter` and WebSession CSRF.
- [Thymeleaf — Using Thymeleaf](https://www.thymeleaf.org/doc/tutorials/3.1/usingthymeleaf.html): `th:text`, `th:utext`, and attribute processing.
- [MDN — Node.textContent](https://developer.mozilla.org/en-US/docs/Web/API/Node/textContent): updating the DOM as text.
- [MDN — Element.innerHTML](https://developer.mozilla.org/en-US/docs/Web/API/Element/innerHTML): HTML parsing sink and injection considerations.
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP): browser CSP enforcement.
- [MDN — Trusted Types API](https://developer.mozilla.org/en-US/docs/Web/API/Trusted_Types_API): controlling dangerous DOM injection sinks.
- [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): file content, storage, MIME types, and active file handling.
