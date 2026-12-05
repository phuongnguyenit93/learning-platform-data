# Allowed HTML Content and the Need for Data Sanitization

In the `SPRING_SECURITY_HTTP_PROTECTION` module, Spring Security implements HTTP and browser protection layers such as CSRF, CORS, security headers, Content Security Policy (CSP), HSTS, HTTP firewall, and session protection. However, an application can still suffer from **Cross-Site Scripting (XSS)** if it lets users compose HTML and renders it back onto a page as executable markup without proper controls.

This lesson belongs to the **Protection Boundaries** chapter and explores the problem of **allowing users to enter a restricted subset of HTML**: product descriptions, internal articles, rich-text comments, support docs, or WYSIWYG editor content. Unlike a display-name field that must stay plain text, permitted HTML input is data that the application *intentionally* wants the browser to parse into tags like `<p>`, `<strong>`, `<ul>`, and `<a>`. Consequently, HTML-escaping everything destroys formatting, while rendering verbatim creates XSS risk.

The solution is designing an **HTML allowlist policy**, running a **dedicated HTML sanitizer** on untrusted input, and rendering the result only inside the right **HTML fragment context**. Spring Security adds CSP, request-forgery protection, and access control; it **does not choose which HTML tags are allowed or sanitize your application's business data**.

This lesson uses **Spring MVC/Servlet** and **Spring WebFlux/Reactive** examples, testing the sanitizer, rendered HTML, CSRF/authorization, and browser behavior. Code follows Spring Boot 3.x, Spring Security 6.x, and Java 17+ conventions. Verify exact APIs and library versions before production use.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish **plain-text** fields that should be output-encoded from **rich HTML** fields that require a sanitizer.
- Define an explicit allowlist for **elements**, **attributes**, **URL protocols**, media sources, and forbidden content types.
- Explain why regexes, stripping `<script>` alone, or checking only `javascript:` are insufficient to sanitize HTML.
- Use **OWASP Java HTML Sanitizer** to clean rich text before rendering with Thymeleaf.
- Design an auditable pipeline: input → validation/quotas → sanitization → storage with provenance → context-appropriate rendering.
- Understand the trade-offs between **storing raw HTML** and **storing sanitized HTML**, plus managing policy versions and legacy data.
- Distinguish a **sanitized HTML fragment** from strings safe for **JavaScript, URLs, CSS, HTML attributes**, and file downloads.
- Protect HTML save/edit requests with CSRF, authentication, and owner authorization without confusing those layers with sanitization.
- Write unit tests for the allowlist, MockMvc/Reactive tests, and browser/E2E tests verifying stripped content never reappears in the DOM.
- Diagnose mismatches between editor preview and server output, double encoding, altered links, post-sanitization mutations, and CSP conflicts.

## 2. When Must HTML Be Sanitized vs. Just Output-Encoded?

An **article title** form field does not need HTML markup:

```text
Article title: <img src=x onerror=alert(1)>
```

If the product should display the exact characters, use template HTML escaping or DOM `textContent`. With Thymeleaf:

```html
<h1 th:text="${article.title}">Title</h1>
```

The browser displays the string as text and creates no image tag. **No HTML sanitizer is needed** merely to allow `<` characters in plain text.

Conversely, an editor user may need:

```html
<p>Deployed the <strong>update</strong> for the team.</p>
<ul>
  <li>Fixed form CSRF bug</li>
  <li>Verified CSP</li>
</ul>
<p>See the <a href="https://docs.example.test/guide">guide</a>.</p>
```

With such content, full HTML escaping makes viewers see literal `<p>` and `<strong>` instead of formatted paragraphs. Yet accepting arbitrary tags and attributes lets malicious payloads reach the HTML parser. This is when **allowlist-based sanitization** is required.

| Field Type | Display Expectation | Primary Strategy |
| --- | --- | --- |
| Names, titles, product codes, plain-text comments | Preserve literal characters, no markup | Business validation then output encoding; `th:text` or `textContent`. |
| Simple formatted articles | Paragraphs, bold/italic, lists, links | Sanitize HTML against an allowlist; render in a dedicated HTML fragment area. |
| Full WYSIWYG editor | Tables, images, video embeds… | Feature-by-feature policy design; separate media/URL pipelines, never "allow all." |
| HTML/JS code in technical docs | Show code verbatim as examples | Encode as text or use a safe code renderer; never execute user code. |
| Developer-deployed templates | Reviewed markup/code in source control | Keep separate from user-authored HTML; never turn user input into template source. |
| User-uploaded HTML/SVG files | May contain active content | Separate file-type policy, serving/download handling, and isolation; not equivalent to rich-text fragments. |

### 2.1. A Single Payload Can Trigger Multiple Forms of XSS

- **Stored XSS:** User A saves rich HTML; User B opens the article and dangerous payload executes.
- **Reflected XSS:** A query or unsaved preview is injected into HTML and returned immediately.
- **DOM-based XSS:** Server/API returns JSON, and the frontend inserts the string into `innerHTML` or an unsafe DOM HTML sink.

Sanitizing only on the article view screen is insufficient if **previews, notifications, HTML emails, admin panels, revision history**, or a React/Vue frontend render the data differently. Map **every output point** and choose the strategy for each sink.

### 2.2. XSS Is Not Just the Script Tag

A list of payloads to consider:

```html
<script>alert(1)</script>

<img src="bad" onerror="alert(1)">

<a href="javascript:alert(1)">Open document</a>

<iframe srcdoc="<script>alert(1)</script>"></iframe>

<svg onload="alert(1)"></svg>

<p style="position:fixed;inset:0;z-index:9999">Overlay UI</p>
```

These are **test payloads for isolated environments**, not valid editor features in this lesson. They show why searching only for `script` is inadequate: event handlers, protocols, HTML namespaces, iframes, and CSS each introduce distinct attack surfaces.

Beyond JavaScript execution, syntactically "valid" HTML can also **obscure content, spoof a login UI, insert phishing links, track viewers**, or trigger unwanted external resource loads. A sanitizer does not solve all phishing or visual-spoofing risks; policy and UX controls are still needed.

## 3. Design the Allowlist Before Writing the Sanitizer

**An allowlist is a content contract**, not a random list of tags that "look safe." Explicitly document what editor features are permitted and what viewers genuinely need.

For example, an internal product allows only:

- Paragraphs and line breaks: `p`, `br`.
- Emphasis: `strong`, `em`.
- Lists: `ul`, `ol`, `li`.
- Blockquotes: `blockquote`.
- Links: `a` with `href` using the **HTTPS** protocol.
- Normal text inside those elements.

**Disallow** `script`, `style`, `iframe`, `object`, `embed`, `form`, `input`, `button`, `svg`, `math`, `img`; disallow `on*` event handlers, `style`, `srcdoc`, `target`, and any unapproved attributes.

| Group | Allowed in Sample Policy? | Rationale |
| --- | --- | --- |
| `p`, `br`, `strong`, `em`, `ul`, `ol`, `li`, `blockquote` | Yes | Supports basic document formatting. |
| `a[href]` | Yes, HTTPS | Links outward without allowing JavaScript URL schemes. |
| `a[target]` | No in example | No need to open new tabs; reduces navigation surface and `window.opener` rules. |
| `onclick`, `onerror`, other `on*` | No | Attributes containing executable event code. |
| `script`, `iframe`, `srcdoc`, `object`, `embed` | No | Can create execution or embedding contexts. |
| `style`, inline CSS | No | Unneeded for basic rich text; reduces UI spoofing, resource URLs, and parser complexity. |
| `img`, `video`, `audio` | No by default | Needs dedicated media pipeline, origin rules, sizing, tracking controls, and quotas. |
| SVG/MathML | No by default | Namespaces and parser behavior are far more complex than minimal rich text. |
| Form elements/inputs/buttons | No | Prevents articles from creating fake forms or business UI controls. |
| Arbitrary `id`, `class` | No by default | Prevents content from interfering with host page DOM selectors, CSS, or JS. |

### 3.1. Control Elements, Attributes, and URL Protocols Together

Allowing the `a` tag **does not automatically mean** allowing all attributes on `a`. For instance:

```html
<a href="javascript:alert(1)" onclick="doSomething()">View</a>
```

A solid policy handles **two separate dimensions**:

1. Is `href` allowed, and which URL protocols are permitted?
2. Is `onclick` allowed? In this example: no.

Merely HTML-encoding quotes or turning `<` into an entity in the wrong spot does not block URL schemes. The sanitizer must understand markup and URL protocols, not just perform character replacement.

### 3.2. No Guarantee of Preserving Exact Input Markup

A sanitizer may normalize tags, strip attributes, drop forbidden elements, or repair malformed HTML into a different fragment. Example input:

```html
<p>Hello <strong>team</strong>
<img src="x" onerror="alert(1)">
<a href="javascript:alert(1)">click</a>
</p>
```

After sanitization, text and allowed formatting remain, while the image tag and dangerous `href` must be absent from output. **Do not rely on one "canonical output string" across all sanitizers or versions.** Test **structural invariants**: no `img`, no event handlers, no dangerous link schemes, and allowed tags still work.

### 3.3. Broader Policies Carry Higher Review Costs

Adding tables, media, inline CSS, or arbitrary attributes may be real requirements, yet each demands its own review:

- **Tables:** row/column limits, layout/pagination, nested structures, content length.
- **Images:** accept only uploaded/scanned asset IDs; disallow `data:` URLs or loading images from arbitrary hosts.
- **Links:** external HTTPS or internal domains only; add `rel` and navigation warnings?
- **CSS:** if unavoidable, allow only specific properties/values rather than arbitrary `style`.
- **Embeds:** prefer application-built components from validated metadata rather than raw iframe HTML.

Do not widen the allowlist just to preserve every tag generated by a third-party editor. Editors often add classes or styles for authoring UI that viewers do not need.

## 4. Sanitization, Validation, and Output Encoding Are Three Distinct Tasks

| Mechanism | What Does It Check? | Example |
| --- | --- | --- |
| **Input validation** | Size, bounds, data type, authoring permission | Reject HTML longer than 20,000 chars; only editors may write posts. |
| **HTML sanitization** | Which HTML structures may remain in the fragment? | Keep `p`/`strong`; strip `script`, `onerror`, `javascript:`. |
| **Contextual output encoding** | Will the target parser treat a variable as code? | Use `th:text` for plain-text titles; apply attribute escaping for attributes. |
| **Authorization** | Who may save, view, and edit data? | Only the owner or `ROLE_EDITOR` may update a post. |
| **CSP and headers** | Which scripts/resources may the browser execute or load? | `script-src 'self'`, `object-src 'none'`. |
| **File/content controls** | Are uploads clean and safe to serve? | File scanning, private storage, download isolation. |

A **sanitized fragment** is suitable for rendering **inside an HTML body** rich-content sink, yet **must never be treated as safe for concatenation into JavaScript, CSS, URLs, HTML attributes, or SQL**. When the context changes, choose the API and encoding for the new context.

### 4.1. Why Not Use Regexes or Blocklists?

HTML parsers have complex edge cases: entities, case folding, comments, malformed tags, namespaces, DOM mutations, URL encoding, attribute parsing, and browser differences.

Example string replacement:

```java
// Unsafe: this is not an HTML sanitizer.
String cleaned = html.replace("<script>", "")
                     .replace("</script>", "");
```

This misses event handlers, SVG/MathML, `javascript:` URLs, inline CSS, and alternative encodings. Even very long regexes are not equivalent to a maintained HTML parser plus policy engine.

### 4.2. Why "Just Escape on Save" Is Also Wrong

If you store `&lt;strong&gt;` instead of `<strong>`, viewers see literal tags rather than rich formatting. If passed through an HTML encoder again, content gets **double encoded** into `&amp;lt;strong&amp;gt;`.

Sanitizing HTML where markup is permitted is distinct from escaping plain text. Storage and rendering need **clear data types and provenance** so you know which fields hold raw input and which hold sanitized HTML fragments.


## 5. Implementing a Policy with OWASP Java HTML Sanitizer

**OWASP Java HTML Sanitizer** is a parser- and policy-driven library that turns untrusted HTML into an allowlisted fragment safe to embed in page content. Instead of accepting all HTML and hunting for bad tags, you build a **`PolicyFactory`** from what business rules explicitly allow.

Illustrative Gradle dependencies (choose a version approved by your security dependency process and pin it in your project):

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-thymeleaf'

    // Example published version; track advisories and keep updated.
    implementation 'com.googlecode.owasp-java-html-sanitizer:owasp-java-html-sanitizer:20261103.2'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

Never treat an example version as permanently current. Use your project's dependency lock/catalog and upgrade process, and avoid copying old configurations blindly when APIs or policies change.

### 5.1. Minimal Preset Policy: Formatting and Links

OWASP provides prebuilt policies that can be combined:

```java
import org.owasp.html.PolicyFactory;
import org.owasp.html.Sanitizers;

PolicyFactory policy =
        Sanitizers.FORMATTING.and(Sanitizers.LINKS);

String clean = policy.sanitize(untrustedHtml);
```

This is a starting point to experiment, **not a guarantee it matches your business rules**. Prebuilt policies may allow more elements or URLs than an internal page requires. Inspect allowed elements, links, attributes, protocols, and how the output is used.

### 5.2. Custom Policy Restricted to Actual Needs

The example below allows only paragraphs, emphasis, lists, blockquotes, and **HTTPS links to a fixed host**. It intentionally **forbids images, CSS, iframes, and event handlers**.

```java
import java.net.URI;
import org.owasp.html.HtmlPolicyBuilder;
import org.owasp.html.PolicyFactory;
import org.springframework.stereotype.Component;

@Component
public final class RichHtmlPolicy {

    public static final String VERSION = "rich-v1";

    private static final PolicyFactory POLICY =
            new HtmlPolicyBuilder()
                    .allowElements(
                            "p", "br", "strong", "em",
                            "ul", "ol", "li", "blockquote", "a")
                    .allowUrlProtocols("https")
                    .allowAttributes("href")
                    .matching((elementName, attributeName, value) -> {
                        // AttributePolicy: URL value provided by the parser.
                        try {
                            URI url = URI.create(value);

                            boolean accepted =
                                    "https".equalsIgnoreCase(url.getScheme())
                                    && "docs.example.test".equalsIgnoreCase(
                                            url.getHost())
                                    && url.getRawUserInfo() == null
                                    && url.getPort() == -1;

                            return accepted ? url.toASCIIString() : null;
                        } catch (IllegalArgumentException ex) {
                            return null;
                        }
                    })
                    .onElements("a")
                    .requireRelNofollowOnLinks()
                    .toFactory();

    public String sanitize(String rawHtml) {
        if (rawHtml == null) {
            return "";
        }
        return POLICY.sanitize(rawHtml);
    }
}
```

**Decision-by-decision explanation:**

1. `allowElements(...)` sets the tags allowed in output; any disallowed tag is handled/stripped by the policy.
2. `allowAttributes("href").onElements("a")` permits only `href` on `a`, leaving `onclick`, `onerror`, `style`, and `srcdoc` disallowed.
3. `allowUrlProtocols("https")` filters out URLs with disallowed protocols.
4. `matching(...)` also **enforces an absolute URL** using HTTPS and host `docs.example.test`, disallowing relative or protocol-relative URLs in this sample. `URI.getHost()` is verified by **parsed host equality**, never `contains("docs.example.test")`.
5. `requireRelNofollowOnLinks()` adds `nofollow` to links; it does not replace link target validation.
6. `toFactory()` builds a reusable factory. **`HtmlPolicyBuilder` should not be used as a concurrently mutated singleton**, whereas the resulting `PolicyFactory` can be shared across requests.
7. `VERSION` tracks which policy produced stored data to support future migrations.

**Important detail:** `allowUrlProtocols("https")` **alone does not necessarily require an absolute URL**; under the library's API, scheme-less values may still pass through. That is why the code adds `matching(...)` to verify `getScheme()` and `getHost()`. If business rules require relative links, design a dedicated policy (e.g., based on `allowOnlyRelativeUrls()` in supported versions), test slashes/backslashes, and handle base URLs explicitly. Never open `javascript` or `data` schemes just to make links "work."

### 5.3. If the Product Allows HTTPS Links to Any Host

You can require only HTTPS without restricting hosts, accepting the risk of external phishing or tracking links. For external links:

- Add `rel="nofollow"` and consider `noopener noreferrer` depending on tab-opening behavior.
- Never allow `target="_blank"` from user input directly.
- Consider an interstitial warning page when leaving your origin and domain allow/deny rules.
- Validate URL normalization, userinfo, host, and redirects if using a link proxy.
- Never confuse `rel=nofollow` with anti-phishing, XSS prevention, or origin safety.

### 5.4. Allowing HTML Is a Choice About Components and Resource Origins

A policy restricted to basic tags will strip images and iframes from WYSIWYG content upon sanitization. That can be the **correct behavior**: constrain the editor's features rather than forcing the sanitizer to accept elements outside the business contract.

If product requirements explicitly call for images or iframes, add a dedicated media/embedding pipeline after threat modeling rather than simply calling `allowElements("img", "iframe")` and accepting any `src`.

## 6. Separate Raw HTML from Sanitized HTML via Types and Provenance

A major hazard is having multiple `String` fields in an application:

```java
String rawHtml;
String sanitizedHtml;
String title;
String previewHtml;
```

It is easy for a developer to pass `rawHtml` into `th:utext` by mistake because everything is a `String`. A wrapper type makes **trust level** explicit:

```java
public record SanitizedRichHtml(
        String markup,
        String policyVersion) {
}
```

Every `SanitizedRichHtml` instance must be created only through a controlled service/policy. The record **does not enforce safety on its own** if arbitrary code can call `new SanitizedRichHtml(userInput, "rich-v1")`; to tighten guardrails, restrict constructor visibility or enforce module/package boundaries with a factory.

### 6.1. Principle: There Is No "HTML Safe Everywhere"

`SanitizedRichHtml.markup` is valid only for its designated **HTML fragment region**, such as `<article class="rich-content">...`. It is not automatically safe when:

- Concatenated into `onclick` or inline JavaScript.
- Placed inside `style` or a CSS value.
- Embedded as an entire URL or HTML attribute.
- Returned in JSON and then altered by the client, concatenated unsafely, or parsed by a custom renderer.
- Used as a template source for Thymeleaf or an expression evaluator.

When displaying **HTML source code**, do not render a fragment; use `th:text` or `textContent` so it stays plain text.

### 6.2. Where Sanitization Sits in the Pipeline

A standard flow:

```mermaid
flowchart TD
   A["Browser WYSIWYG or API POST"] --> B["Auth + CSRF + route authorization"]
   B --> C["Input length / size / quota validation"]
   C --> D["HTML sanitizer per allowlist v1"]
   D --> E["Save sanitizedHtml + policyVersion + owner"]
   E --> F["GET view, check owner"]
   F --> G["Thymeleaf rich HTML fragment sink"]
   G --> H["Browser parses controlled fragment"]
   A -. "Client preview only for UX" .-> I["Client sanitizer, matching policy intent"]
   I -. "Never final trust source" .-> C
```

**Server-side sanitization** is mandatory whenever the server stores data for others to view. A WYSIWYG editor may sanitize in the browser for responsive previews, yet client-side sanitization can be bypassed via curl, API clients, or extensions; **never rely on it as the final security control**.

### 6.3. Sanitize on Write or on Render?

| Strategy | Pros | Trade-offs |
| --- | --- | --- |
| **Sanitize on write, store clean HTML only** | Read paths share controlled output; lowers risk of raw HTML leaking to views | Stripped markup is lost; widening the policy later cannot restore dropped tags. |
| **Store raw HTML and sanitize on render** | Can reapply newer policies; preserves original input for authorized editors | Dangerous raw HTML persists in DB/logs/exports; every read path, cache, and consumer must sanitize; higher CPU cost. |
| **Store both raw and versioned clean HTML** | Supports reprocessing while views read clean output | Needs strict permissions on raw data, backup/retention rules, and never leaking raw to previews/notifications. |
| **Store rich-text AST / structured document** | Enforces explicit node/attribute schemas | Requires a safe HTML serializer and strict converters; an AST is not immune to XSS by default. |

This lesson chooses **storing clean HTML alongside the policy version**. If business rules require keeping raw input, treat raw data as untrusted: isolate storage, restrict read access, never pass it to `th:utext` or logs, and sanitize before any HTML sink.

### 6.4. Policy Changes Are Data Migrations

When an HTML construct that was previously allowed turns out to be unsafe:

1. Update/pin the maintained sanitizer library version.
2. Define a new policy `rich-v2` with stricter rules.
3. Identify records created under older policies via `policyVersion`.
4. Perform controlled **re-sanitization of old records** before serving them, or block/re-sanitize on the read path during migration.
5. Invalidate caches, search snippets, and email-rendering pipelines holding stale sanitized HTML.
6. Verify affected layouts and functionality against the new policy.
7. Track updated record counts, logging **IDs and metrics** rather than sensitive HTML bodies.

If you store only clean HTML from the old policy, re-sanitizing with a stricter policy can strip previously permitted markup. However, restoring markup stripped earlier is impossible unless raw HTML was retained under strict controls.

### 6.5. Never Modify Markup After Sanitization

A severe anti-pattern:

```java
String clean = sanitizer.sanitize(rawHtml);

// WRONG: appending untrusted data after the trust boundary.
String finalHtml = clean + request.getParameter("footerHtml");
```

The final string **no longer carries the sanitizer's guarantees**. Likewise, a frontend library that mutates or re-parses HTML after sanitization can produce structures different from what the sanitizer checked (*mutation XSS*).

Solution: pass the **entire final fragment** through the appropriate sanitizer policy at the end, or keep additional data in **escaped text nodes** instead of concatenating HTML strings. Never use `StringBuilder` or `replaceAll` to inject untrusted markup after sanitization.


## 7. Spring MVC/Servlet: Accepting, Sanitizing, Storing, and Rendering Rich HTML

Now let us build a **rich-HTML notes** example. A user with `ROLE_AUTHOR` creates a note; the server sanitizes the input and saves it with the owner and policy version. GET verifies ownership, then renders the sanitizer-produced fragment.

This is an **in-memory illustrative system**, not a production product. The Java classes below represent separate files within the same application.

### 7.1. SecurityFilterChain Protects the HTTP Boundary

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class RichNoteSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(HttpMethod.GET,
                                "/notes/new", "/notes/*")
                            .authenticated()
                        .requestMatchers(HttpMethod.POST, "/notes")
                            .hasRole("AUTHOR")
                        .anyRequest().denyAll())
                .formLogin(login -> login.permitAll())
                .csrf(Customizer.withDefaults())
                .headers(headers -> headers
                        .contentSecurityPolicy(csp -> csp
                                .policyDirectives(
                                        "default-src 'self'; "
                                      + "script-src 'self'; "
                                      + "object-src 'none'; "
                                      + "base-uri 'self'; "
                                      + "frame-ancestors 'none'; "
                                      + "form-action 'self'; "
                                      + "img-src 'none'")))
                .build();
    }
}
```

In this example:

- POST `/notes` requires a **CSRF token and `ROLE_AUTHOR`**, which does not mean the input HTML is already clean.
- GET `/notes/{id}` requires authentication, yet security does not know who owns the record; the service must verify ownership.
- CSP forbids scripts and embeds outside the policy; it is an **extra layer**, not an excuse to skip the sanitizer.
- `img-src 'none'` fits the sample page that uses no images. If your real layout has a logo, adjust the policy within permitted bounds.

Do not create a second catch-all `SecurityFilterChain` just to add CSP when the app already has a chain; integrate it into the chain handling those URLs.

### 7.2. Service Performs Validation and Sanitization

```java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicLong;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public class RichNoteService {

    public record Note(
            long id,
            String ownerUsername,
            String sanitizedHtml,
            String policyVersion) {}

    private final AtomicLong nextId = new AtomicLong(1);
    private final Map<Long, Note> notes = new ConcurrentHashMap<>();
    private final RichHtmlPolicy htmlPolicy;

    public RichNoteService(RichHtmlPolicy htmlPolicy) {
        this.htmlPolicy = htmlPolicy;
    }

    public Note create(String ownerUsername, String rawHtml) {
        if (rawHtml == null || rawHtml.isBlank()
                || rawHtml.length() > 20_000) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST,
                    "Content is empty or exceeds limit");
        }

        String cleaned = htmlPolicy.sanitize(rawHtml);
        if (cleaned.isBlank()) {
            throw new ResponseStatusException(
                    HttpStatus.UNPROCESSABLE_ENTITY,
                    "No permitted content found");
        }

        Note note = new Note(
                nextId.getAndIncrement(),
                ownerUsername,
                cleaned,
                RichHtmlPolicy.VERSION
        );

        notes.put(note.id(), note);
        return note;
    }

    public Note findOwned(long id, String username) {
        Note note = notes.get(id);
        if (note == null ||
                !note.ownerUsername().equals(username)) {
            throw new ResponseStatusException(
                    HttpStatus.NOT_FOUND, "Note not found");
        }
        return note;
    }

    public int size() {
        return notes.size();
    }
}
```

Here, `cleaned.isBlank()` is only a **minimal illustrative check**. In real applications, HTML such as `<p><br></p>` may contain no meaningful text even though the string is non-blank; check **visible text** length with a reliable HTML parser if required. Also enforce **body size limits at the ingress/container** and limit sanitizer CPU/time: checking `rawHtml.length() <= 20_000` does not protect against huge request bodies already buffered before this method runs.

When implementing edits, verify ownership **inside the same transaction as the update** to prevent race conditions. The in-memory example does not address multi-node concurrency, database constraints, or optimistic locking.

### 7.3. Controller Never Renders Raw HTML

```java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;

@Controller
public class RichNoteController {

    private final RichNoteService service;

    public RichNoteController(RichNoteService service) {
        this.service = service;
    }

    @GetMapping("/notes/new")
    String newNote() {
        return "notes/new";
    }

    @PostMapping("/notes")
    ResponseEntity<Void> create(@RequestParam("html") String rawHtml,
                                Authentication authentication) {
        var note = service.create(
                authentication.getName(), rawHtml);

        return ResponseEntity.status(HttpStatus.SEE_OTHER)
                .location(URI.create("/notes/" + note.id()))
                .build();
    }

    @GetMapping("/notes/{id}")
    String view(@PathVariable long id,
                Authentication authentication,
                Model model) {
        model.addAttribute("note", service.findOwned(
                id, authentication.getName()));
        return "notes/view";
    }
}
```

The controller always calls `service.create(...)` to sanitize; there is no bypass path "so admins can upload raw HTML." GET never builds HTML from raw fields.

### 7.4. Thymeleaf Form for Rich HTML Input

Example `templates/notes/new.html`:

```html
<!doctype html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
    <meta charset="utf-8">
    <title>Create rich-text note</title>
</head>
<body>
    <h1>Create note</h1>

    <form method="post" th:action="@{/notes}">
        <label for="html">Restricted HTML content</label>
        <textarea id="html" name="html"
                  rows="12" maxlength="20000" required></textarea>
        <button type="submit">Save note</button>
    </form>
</body>
</html>
```

Properly integrated Thymeleaf + Spring Security inserts the hidden CSRF input on POST forms using `th:action`; **verify the actual rendered HTML**. `maxlength` is a UX aid and does not replace server validation.

In production, a WYSIWYG editor generates HTML from a toolbar; the editor should expose only features matching the server allowlist. If the editor allows iframes, images, or CSS that the server strips, users will see the saved note differ from their preview.

### 7.5. Rendering the Controlled Fragment

Example `templates/notes/view.html`:

```html
<!doctype html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
    <meta charset="utf-8">
    <title>View note</title>
</head>
<body>
    <h1>Saved note</h1>

    <!-- Owner is rendered as plain text. -->
    <p>Author:
        <span th:text="${note.ownerUsername()}"></span>
    </p>

    <!-- The only intentional use of th:utext in this example:
         data cleaned by the service sanitizer,
         stored with policyVersion, and used solely in an HTML fragment sink. -->
    <article class="rich-content"
             th:utext="${note.sanitizedHtml()}"></article>
</body>
</html>
```

**`th:utext` is not safe on its own.** It is acceptable here only because the application guarantees `note.sanitizedHtml()` is always produced by the server policy, never directly from request input or an untyped database field. Writing `th:utext="${request.html}"` is a critical vulnerability.

**Do not apply `th:text` to `sanitizedHtml` if you intend to preserve rich formatting**; doing so displays `<p>` and `<strong>` as literal text. For other plain-text fields (title, owner, tags), continue using `th:text`.

### 7.6. End-to-End Request Flow

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as Spring Security
    participant C as Controller
    participant P as RichHtmlPolicy
    participant D as RichNoteService/Storage

    B->>S: POST /notes + _csrf + raw HTML
    S->>S: Verify CSRF, authentication, ROLE_AUTHOR
    S->>C: Allow request
    C->>D: create(actor, rawHtml)
    D->>P: sanitize(rawHtml)
    P-->>D: Allowed HTML fragment
    D->>D: Save owner + cleanHtml + policyVersion
    D-->>C: Saved note id
    C-->>B: 303 Location: /notes/{id}
    B->>S: GET /notes/{id}
    S->>C: Authenticated
    C->>D: findOwned(id, principal)
    D-->>C: Stored sanitized note
    C-->>B: HTML page with fragment only in rich-content
```

Every step has its own responsibility: CSRF/roles at security, validation/sanitization/ownership in the service, output context in the template, and CSP in the browser. If any step is missing, the others do not automatically close the gap.

## 8. Specific Rules for Links, Images, Iframes, CSS, and Files

### 8.1. Links Are Not Just an XSS Concern

An HTTPS link with no JavaScript can still lead to phishing sites or track users. Clarify:

- Must the host belong to your organization's domain?
- Are relative or protocol-relative URLs permitted?
- Are fragments/queries allowed, and how are redirects at the target handled?
- Are `rel="nofollow"`, `noopener`, `noreferrer`, or an external-navigation warning page required?
- Should userinfo, custom ports, or lookalike internal hostnames be rejected?

A **sanitizer URL allowlist** addresses part of this, but does not ensure the URL is trustworthy under every policy. Section 5 intentionally restricts links to `docs.example.test` for easier auditing.

### 8.2. Images Need a Dedicated Media Pipeline

If users genuinely need to embed images:

1. Upload files to a dedicated endpoint protected by CSRF, authentication, owner authorization, and size limits.
2. Validate extension, MIME type, file signature, malware per threat model, pixel dimensions, metadata, and format.
3. Store in private storage or an origin isolated from the application's trusted logic; avoid serving unvetted active HTML/SVG.
4. Return a server-generated asset ID rather than accepting arbitrary filesystem paths or URLs.
5. On render, let the application build the `img` element via template/component with `src` derived from a trusted asset ID and allowlisted attributes.
6. Set an appropriate CSP `img-src` and review tracking/privacy risks.

Avoid allowing `img[src]` with arbitrary URLs because external images can leak request metadata, load third-party payloads, or bypass quotas—beyond active-format risks. `data:` URLs carry distinct rules and risks; do not enable them just to support pasted images in an editor.

### 8.3. Iframes/Embeds Are Not Basic Rich HTML

An `iframe` can embed an entire external website. If business rules require video embeds, prefer a **structured data model**:

```json
{
  "type": "videoEmbed",
  "provider": "approved-provider",
  "videoId": "12345"
}
```

The server/renderer maps an allowlisted `provider` to an embed URL and sets `sandbox`, `allow`, and `referrerpolicy` per policy. **Never accept raw `<iframe ...>` copied by users from arbitrary sites** and assume it is safe merely because an HTML sanitizer permits iframes.

### 8.4. CSS, SVG, and MathML Require Dedicated Review

Inline CSS can spoof UI, trigger resource fetches, or break host layouts. SVG and MathML have distinct namespaces and browser parsing rules. If the product does not require them, **exclude them from the policy**. If genuinely needed, use a parser/sanitizer designed for those content types with dedicated tests rather than opening them via regex or an unreviewed general HTML config.

### 8.5. Rich HTML Is Not Template Source

If a user submits:

```html
<p th:utext="${secret}">Content</p>
```

this is still rich HTML input needing sanitization, and **must never be fed back into the Thymeleaf template engine** as a template source for expression evaluation. The sanitizer must strip disallowed attributes. No step may pass user-supplied content to `TemplateEngine.process(rawUserHtml, ...)` as a trusted template.

## 9. Editor Previews Must Reflect Server Policy

A common UX bug:

```text
Frontend editor:
  allows images, inline styles, colors, iframes
         ↓
Frontend preview:
  renders raw HTML via innerHTML
         ↓
Server sanitizer:
  keeps only p/strong/em/list/a
         ↓
After save:
  images, colors, and iframes disappear
```

This flow has two flaws: **the preview can trigger XSS before saving**, and **users see saved output differ from the preview**.

### 9.1. Two Ways to Design Previews

**Approach A — Preview from the server sanitizer.** The client POSTs content to `/notes/preview` (an unsafe method still requiring CSRF with cookie sessions), and the server returns the sanitized fragment or preview page from the policy. Nothing is saved, though size and rate limits are needed so the sanitizer cannot be abused for DoS.

**Approach B — Client sanitizes for fast UX, server re-sanitizes on save.** The browser uses a trusted, version-pinned sanitizer such as DOMPurify kept aligned with server policy. Even then, **client policy never replaces server policy**, and post-sanitization code must not alter the output into unvetted HTML.

Either way, **the server determines the final accepted HTML**. The UI can inform users which elements were stripped—such as "Embedded images are not supported"—instead of silently accepting and dropping them.

### 9.2. CSP and Trusted Types Constrain HTML Sinks

CSP on a rich-text page can use directives like:

```text
default-src 'self';
script-src 'self';
object-src 'none';
base-uri 'self';
frame-ancestors 'none';
form-action 'self';
img-src 'none'
```

This is an **illustrative policy** matching the sample page. Spring Security adds the CSP header via `HttpSecurity.headers(...)` or the WebFlux equivalent. CSP is not a sanitizer; permissive rules or script gadgets can still leave impact.

In browsers with **Trusted Types**, `require-trusted-types-for 'script'` makes dangerous DOM HTML sinks reject plain strings unless passed through a Trusted Types policy. Yet Trusted Types **does not sanitize automatically**: an overly permissive policy or missing sanitizer defeats its benefit. Check browser support and editor compatibility before enabling enforcement.

### 9.3. Avoid Unintended Double Sanitization with Mismatched Policies

If the client allows `<h3>` while the server allows only `<p>`, preview and saved output diverge. If the server sanitizes and the frontend later applies a different policy, markup may be stripped further or restructured.

Define a single **authoritative decision point** and policy version; use golden fixtures to compare behavior on both sides. Do not force two sanitizers to emit **byte-for-byte identical HTML strings**; compare DOM structure and required product invariants.


## 10. Unit Tests for Policy: Assert DOM Invariants, Not Exact Strings

The sanitizer sits on a trust boundary, so it needs **direct unit tests**. Using an HTML parser in tests verifies post-sanitization DOM structure rather than fragile spacing or quote formatting.

You can add jsoup in test scope:

```groovy
testImplementation 'org.jsoup:jsoup:1.24.1'
```

This dependency is **for DOM assertions in tests**; production code in Section 5 uses OWASP Java HTML Sanitizer. If a project chooses jsoup Cleaner for production sanitization, carefully review/pin its `Safelist` and test it explicitly—never assume a general parser is a sanitizer by default.

### 10.1. Testing Allowed Formatting and Stripped Payloads

```java
import static org.junit.jupiter.api.Assertions.*;

import org.jsoup.Jsoup;
import org.jsoup.nodes.Document;
import org.junit.jupiter.api.Test;

class RichHtmlPolicyTests {

    private final RichHtmlPolicy policy = new RichHtmlPolicy();

    @Test
    void keepsFormattingThatTheProductAllows() {
        String input =
                "<p>Hello <strong>team</strong></p>"
              + "<ul><li>Item A</li><li>Item B</li></ul>";

        String output = policy.sanitize(input);
        Document doc = Jsoup.parseBodyFragment(output);

        assertEquals(1, doc.select("strong").size());
        assertEquals(2, doc.select("ul > li").size());
        assertEquals("Hello team Item A Item B",
                doc.body().text());
    }

    @Test
    void stripsForbiddenTagsAttributesAndEvents() {
        String input =
                "<p>Hi <strong>bold</strong>"
              + "<img src=x onerror=alert(1)>"
              + "<script>alert(1)</script>"
              + "<svg onload=alert(1)></svg>"
              + "<a href='javascript:alert(1)' "
              + "onclick='alert(1)'>link</a></p>";

        String output = policy.sanitize(input);
        Document doc = Jsoup.parseBodyFragment(output);

        assertEquals(1, doc.select("strong").size());
        assertTrue(doc.select(
                "img,script,svg,iframe,object,style,form").isEmpty());
        assertTrue(doc.select(
                "[onload],[onerror],[onclick],[style],[srcdoc]")
                .isEmpty());
        assertTrue(doc.select("a[href^=javascript:]").isEmpty());
    }

    @Test
    void allowsOnlyTheExpectedAbsoluteHttpsHost() {
        String input =
                "<p><a href='https://docs.example.test/guide'>ok</a>"
              + "<a href='https://docs.example.test.evil/'>bad</a>"
              + "<a href='//docs.example.test/guide'>relative-host</a>"
              + "<a href='/local'>relative-path</a>"
              + "<a href='http://docs.example.test/'>http</a>"
              + "</p>";

        String output = policy.sanitize(input);
        Document doc = Jsoup.parseBodyFragment(output);

        var allowedLinks = doc.select("a[href]");
        assertEquals(1, allowedLinks.size());
        assertEquals("https://docs.example.test/guide",
                allowedLinks.first().attr("href"));
    }
}
```

**Avoid brittle string equality assertions** like `"<a href=...>"` when security is the goal; sanitizers may normalize attribute order, quotes, whitespace, or drop empty tags across versions. Assert what the policy must preserve and what it must remove.

### 10.2. Recommended Test Matrix

| Test Category | Representative Input | Expected Invariant |
| --- | --- | --- |
| Formatting | `p`, `strong`, `em`, `ul/li` | Allowed tags remain and text stays readable. |
| Script/events | `script`, `onerror`, `onclick` | No executable tags or event attributes remain. |
| Link schemes | `javascript:`, `data:`, `http:`, `https:` | Only policy-approved links retain `href`. |
| Host spoofing | `docs.example.test.evil`, URLs with userinfo | No links to off-allowlist hosts. |
| Relative URLs | `/path`, `//host/path`, mixed slashes/backslashes | Matches explicit policy; rejected in this sample. |
| Iframes/embeds | `iframe`, `srcdoc`, `object` | Absent from output fragment. |
| SVG/MathML | Namespaced markup, event attributes | Absent as active markup. |
| CSS | `style`, `style=...` | No arbitrary CSS remains. |
| Malformed HTML | Unclosed tags, odd nesting, entities | Output still contains only allowed tags/attributes. |
| Max length | Near and above 20,000 limit | Accepted/rejected per quota without CPU/RAM exhaustion. |
| Unicode/entities | Quotes, `&amp;`, multilingual text | Text meaning preserved without turning into code. |
| Idempotent re-sanitization | Re-sanitize v1 output | Does not reintroduce banned markup or create dangerous structures. |
| Policy upgrade | v1 vs. v2 on shared fixtures | Intended differences are explicitly verified. |

No sanitizer is proven safe by a single payload. Maintain diverse test fixtures and upgrade dependencies as libraries and browsers evolve.

### 10.3. Re-Sanitizing After a Policy Change

When `rich-v2` is stricter than `rich-v1`, migration tests should cover:

- A v1 fragment using only markup still valid in v2 → remains readable.
- A v1 fragment containing a newly disallowed attribute → v2 strips it.
- Sanitized content whose links are transformed at another layer → invariants still hold afterward.
- Uninvalidated cache → stale output violating the new policy is not served.
- Potential double-encoding → rich fragments are not accidentally turned into literal text.

Write tests against **rules and DOM behavior**, not byte-for-byte comparisons across sanitizer versions.

## 11. MockMvc: Testing CSRF, Owner, and Rendered HTML

Section 7 uses an in-memory `RichNoteService`. The tests below simulate a `ROLE_AUTHOR` user submitting raw HTML and verify **the GET view renders only controlled DOM**.

### 11.1. Create Note with Dangerous Input, Inspect Sanitized Output

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.jsoup.Jsoup;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class RichNoteBoundaryTests {

    @Autowired MockMvc mvc;
    @Autowired RichNoteService service;

    @Test
    void validPostStoresSanitizedMarkupOnly() throws Exception {
        String dirty =
                "<p>Hi <strong>team</strong>"
              + "<img src=x onerror=alert(1)>"
              + "<a href='javascript:alert(1)'>bad</a></p>";

        var saved = mvc.perform(post("/notes")
                        .with(user("alice").roles("AUTHOR"))
                        .with(csrf())
                        .param("html", dirty))
                .andExpect(status().isSeeOther())
                .andReturn();

        String location = saved.getResponse().getHeader("Location");
        assertNotNull(location);

        var viewed = mvc.perform(get(location)
                        .with(user("alice").roles("AUTHOR")))
                .andExpect(status().isOk())
                .andExpect(header().exists("Content-Security-Policy"))
                .andReturn();

        var page = Jsoup.parse(
                viewed.getResponse().getContentAsString());
        var rich = page.selectFirst("article.rich-content");

        assertNotNull(rich);
        assertEquals(1, rich.select("strong").size());
        assertTrue(rich.select("img,script,svg,iframe").isEmpty());
        assertTrue(rich.select("[onerror],[onclick],[style]")
                .isEmpty());
        assertTrue(rich.select("a[href^=javascript:]").isEmpty());
    }

    @Test
    void missingCsrfCannotCreate() throws Exception {
        int before = service.size();

        mvc.perform(post("/notes")
                        .with(user("alice").roles("AUTHOR"))
                        .param("html", "<p>Hello</p>"))
                .andExpect(status().isForbidden());

        assertEquals(before, service.size());
    }

    @Test
    void correctCsrfDoesNotGrantMissingRole() throws Exception {
        int before = service.size();

        mvc.perform(post("/notes")
                        .with(user("viewer").roles("VIEWER"))
                        .with(csrf())
                        .param("html", "<p>Hello</p>"))
                .andExpect(status().isForbidden());

        assertEquals(before, service.size());
    }

    @Test
    void contentOverLimitIsRejected() throws Exception {
        int before = service.size();

        mvc.perform(post("/notes")
                        .with(user("alice").roles("AUTHOR"))
                        .with(csrf())
                        .param("html", "A".repeat(20_001)))
                .andExpect(status().isBadRequest());

        assertEquals(before, service.size());
    }

    @Test
    void ownerCannotBeBypassedWithAnId() throws Exception {
        var saved = mvc.perform(post("/notes")
                        .with(user("alice").roles("AUTHOR"))
                        .with(csrf())
                        .param("html", "<p>Alice only</p>"))
                .andExpect(status().isSeeOther())
                .andReturn();

        String location = saved.getResponse().getHeader("Location");
        assertNotNull(location);

        mvc.perform(get(location)
                        .with(user("bob").roles("AUTHOR")))
                .andExpect(status().isNotFound());
    }
}
```

These tests separate:

- **CSRF:** missing token is rejected before the controller with no write.
- **URL authorization:** valid token without the required role is still rejected.
- **Business authorization:** being authenticated does not grant read access to another user's note ID.
- **Sanitization:** an authorized request may submit untrusted HTML, yet the final HTML strictly conforms to the allowlist.
- **CSP:** the header is present per the sample security chain, though this **is not yet a browser enforcement test**.

These tests use a singleton in-memory store; in real suites, isolate data between tests and avoid races during parallel runs, especially when checking `service.size()`. Never treat counts in parallel tests as deterministic without fixture isolation.

### 11.2. Do Not Confuse `csrf()` with Testing the Form's Hidden Input

`.with(csrf())` in MockMvc supplies a token to the test request; it does not prove the `notes/new.html` template actually rendered `_csrf`.

Add a GET test:

```java
import static org.hamcrest.Matchers.containsString;

@Test
void createFormRendersCsrfHiddenInput() throws Exception {
    mvc.perform(get("/notes/new")
                    .with(user("alice").roles("AUTHOR")))
            .andExpect(status().isOk())
            .andExpect(content().string(
                    containsString("name=\"_csrf\"")));
}
```

This method can live in the test class above. When a page has multiple POST forms (save, delete, logout), verify the token inside **each form**, not merely that `_csrf` appears somewhere on the page.

### 11.3. Limitations of MVC Tests

MockMvc does not execute JavaScript or enforce CSP like a browser. Nor does it prove rich text in other channels (email, mobile apps, PDFs, exports) is handled safely.

Also add:

- Browser tests on the real view page and WYSIWYG preview.
- Tests for URL links, tab-opening, and redirect behavior.
- CSP verification on HTML responses through the real proxy/HTTPS setup.
- Tests for other rich-HTML rendering paths: search results, revision history, email templates, notifications.
- Media upload and file-policy tests if image support is enabled.

## 12. WebFlux/Reactive: Same Policy, Different Request Pipeline

In WebFlux, Spring Security uses `SecurityWebFilterChain`, `CsrfWebFilter`, and a Reactive security context. **The HTML sanitizer still belongs in the application service**, not as an automatic feature of `SecurityWebFilterChain`.

A WebFlux API commonly returns JSON with a `sanitizedHtml` field. That field is **JSON data**, not automatically parsed by the browser as HTML. When the frontend inserts it into the DOM, ensure it genuinely came from the server policy, enters the right HTML fragment sink, and has no raw data concatenated onto it.

### 12.1. Reactive Security Chain for a Cookie-Session JSON API

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveRichNoteSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
                .authorizeExchange(auth -> auth
                        .pathMatchers(HttpMethod.POST, "/api/notes")
                            .hasRole("AUTHOR")
                        .pathMatchers(HttpMethod.GET, "/api/notes/*")
                            .authenticated()
                        .anyExchange().denyAll())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

This configuration is **for a separate WebFlux application**; do not combine it with Servlet `HttpSecurity` in a single runnable app.

Because this API uses session cookies and form login, POST still receives default CSRF protection. If a production app uses purely bearer auth that browsers never attach automatically, evaluate the CSRF threat model for the actual credentials rather than assuming immunity because the URL contains `api`.

### 12.2. Reactive Service Keeps Sanitization Inside the Publisher

```java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicLong;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;
import reactor.core.publisher.Mono;

@Service
public class ReactiveRichNoteService {

    public record Note(
            long id, String ownerUsername,
            String sanitizedHtml, String policyVersion) {}

    private final AtomicLong ids = new AtomicLong(1);
    private final Map<Long, Note> notes = new ConcurrentHashMap<>();
    private final RichHtmlPolicy policy;

    public ReactiveRichNoteService(RichHtmlPolicy policy) {
        this.policy = policy;
    }

    public Mono<Note> create(String owner, String rawHtml) {
        return Mono.fromSupplier(() -> {
            if (rawHtml == null || rawHtml.isBlank()
                    || rawHtml.length() > 20_000) {
                throw new ResponseStatusException(
                        HttpStatus.BAD_REQUEST, "Invalid HTML");
            }

            String clean = policy.sanitize(rawHtml);
            if (clean.isBlank()) {
                throw new ResponseStatusException(
                        HttpStatus.UNPROCESSABLE_ENTITY,
                        "No permitted content found");
            }

            Note saved = new Note(
                    ids.getAndIncrement(), owner,
                    clean, RichHtmlPolicy.VERSION);

            notes.put(saved.id(), saved);
            return saved;
        });
    }

    public Mono<Note> findOwned(long id, String owner) {
        return Mono.defer(() -> {
            Note note = notes.get(id);

            if (note == null ||
                    !note.ownerUsername().equals(owner)) {
                return Mono.error(new ResponseStatusException(
                        HttpStatus.NOT_FOUND,
                        "Note not found"));
            }
            return Mono.just(note);
        });
    }

    public int size() {
        return notes.size();
    }
}
```

Using `Mono.fromSupplier` / `Mono.defer` keeps work inside the Reactive pipeline until subscription. The demo uses an in-memory map and a small input limit without blocking database/file I/O.

Sanitization is **CPU-bound** work; for large HTML payloads or high request rates, enforce size/rate/concurrency budgets and measure latency. Never assume heavy HTML processing is "non-blocking" merely because it sits inside a `Mono`; manage schedulers and backpressure appropriately when needed.

### 12.3. Reactive Controller for POST and GET

```java
import java.security.Principal;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api/notes")
public class ReactiveRichNoteController {

    public record CreateNote(String html) {}
    public record NoteCreated(long id, String policyVersion) {}
    public record NoteView(
            long id, String sanitizedHtml, String policyVersion) {}

    private final ReactiveRichNoteService service;

    public ReactiveRichNoteController(
            ReactiveRichNoteService service) {
        this.service = service;
    }

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    Mono<ResponseEntity<NoteCreated>> create(
            @RequestBody Mono<CreateNote> body,
            Mono<Principal> principal) {

        return Mono.zip(principal, body)
                .flatMap(tuple -> service.create(
                        tuple.getT1().getName(),
                        tuple.getT2().html()))
                .map(note -> ResponseEntity
                        .status(HttpStatus.CREATED)
                        .body(new NoteCreated(
                                note.id(), note.policyVersion())));
    }

    @GetMapping("/{id}")
    Mono<NoteView> view(@PathVariable long id,
                        Mono<Principal> principal) {
        return principal.flatMap(actor -> service.findOwned(
                        id, actor.getName()))
                .map(note -> new NoteView(
                        note.id(),
                        note.sanitizedHtml(),
                        note.policyVersion()));
    }
}
```

GET JSON here returns a **sanitized fragment**, never raw input. Still, the frontend **must not assume every JSON field named `sanitizedHtml` is trustworthy**; know which API produced it, which policy ran, and whether client transformations could invalidate those guarantees.

If a frontend on another origin serves the HTML page, **CSP must be emitted on the HTML page at that origin**; CSP attached to the JSON API response does not apply policies to the frontend page.

### 12.4. WebTestClient Tests for CSRF and Roles

The snippet below sits inside a test method configured with Spring Security-integrated `webTestClient` and an isolated `service` fixture:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;

import org.springframework.http.MediaType;

int before = service.size();

// Missing token: nothing is saved.
webTestClient.mutateWith(mockUser("alice").roles("AUTHOR"))
        .post()
        .uri("/api/notes")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(new ReactiveRichNoteController.CreateNote(
                "<p>Hello</p>"))
        .exchange()
        .expectStatus().isForbidden();

assertEquals(before, service.size());

// Valid token but insufficient role: still not saved.
webTestClient.mutateWith(mockUser("viewer").roles("VIEWER"))
        .mutateWith(csrf())
        .post()
        .uri("/api/notes")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(new ReactiveRichNoteController.CreateNote(
                "<p>Hello</p>"))
        .exchange()
        .expectStatus().isForbidden();

assertEquals(before, service.size());

// Valid token + role: service runs the sanitizer.
webTestClient.mutateWith(mockUser("alice").roles("AUTHOR"))
        .mutateWith(csrf())
        .post()
        .uri("/api/notes")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(new ReactiveRichNoteController.CreateNote(
                "<p><strong>bold</strong>"
              + "<img src=x onerror=alert(1)></p>"))
        .exchange()
        .expectStatus().isCreated();

assertEquals(before + 1, service.size());
```

This tests CSRF/role checks and side effects, **not whether the sanitized HTML is safe in the DOM**. Also call GET as the owner, verify `sanitizedHtml` with an HTML parser/test, and run browser/E2E tests on the real frontend.

In a real test suite, use `spring-security-test` with an appropriately wired `WebTestClient` (`springSecurity()`, `@AutoConfigureWebTestClient`, or a setup registering Security WebFilters). Never write a single test that POSTs JSON and claim WebFlux prevents XSS automatically.

## 13. Client-Side Rendering: Rich HTML Sinks Need Clear Boundaries

If the frontend receives:

```json
{
  "id": 12,
  "sanitizedHtml": "<p>Hello <strong>team</strong></p>",
  "policyVersion": "rich-v1"
}
```

then `sanitizedHtml` is designed to be **intentionally rendered as an HTML fragment**. Even so, it remains a review-sensitive sink because a server bug or another API returning raw HTML can trigger XSS if the client inserts it directly into `innerHTML`.

A safer pattern for multi-source products is:

1. Accept the field only from trusted APIs guaranteed to sanitize server-side.
2. Before writing to an HTML sink, if required by your threat model, run a **client-side** sanitizer with an equal or stricter policy, such as a version-managed DOMPurify setup.
3. Insert sanitizer output only into a dedicated rich-content container; never use it as script, style, SVG, or HTML template source.
4. Use Trusted Types if supported by browsers and the application can enforce covered sinks.
5. Never append raw text or attributes to the fragment after sanitization; use `textContent` on separate nodes when extra text is needed.

### 13.1. Frontend DOMPurify Example

Assuming the project imports and pins a compatible DOMPurify version in its build pipeline:

```javascript
// DOMPurify must be imported from a project-managed dependency.
const allowedTags = [
    "p", "br", "strong", "em",
    "ul", "ol", "li", "blockquote", "a"
];

function renderRichText(container, receivedHtml) {
    const cleaned = DOMPurify.sanitize(receivedHtml, {
        ALLOWED_TAGS: allowedTags,
        ALLOWED_ATTR: ["href"]
    });

    // Use only for rich-HTML regions processed by a sanitizer.
    container.innerHTML = cleaned;
}
```

This is **illustrative** and not strictly equivalent to the Java policy in Section 5: `ALLOWED_ATTR` alone does not restrict `href` to `docs.example.test`; URL protocol and host checks must be added. **Never copy this snippet and assume server and client policies are identical.** With Trusted Types enforcement, you also need an appropriate `TrustedHTML`/policy rather than assigning raw strings.

When displaying plain text only, **do not use a sanitizer + `innerHTML`**; use:

```javascript
container.textContent = rawPlainText;
```

### 13.2. Never Feed Rich HTML Into a Template Engine

Sanitized `<a>` or `<p>` elements are **browser markup**, not Thymeleaf templates, Vue templates, JSX source, or expression language. Never compile or evaluate user content as a new template. An HTML sanitizer is not designed to prevent template injection in another expression engine.

## 14. Browser Testing and Real-World Verification

Sanitizer unit tests verify output structure; MockMvc/WebTestClient verify security boundaries; browser/E2E tests confirm the DOM parser actually interprets the HTML as intended.

### 14.1. Playwright Skeleton for a Rich-Content Page

Assuming the test environment has a logged-in `ROLE_AUTHOR` user and Playwright configured with `baseURL`:

```javascript
import { test, expect } from "@playwright/test";

test("rich HTML keeps formatting and removes active content",
        async ({ page }) => {
    await page.goto("/notes/new");

    const dirty =
        "<p>Hello <strong>team</strong>"
      + "<img src=x onerror=alert(1)>"
      + "<a href='javascript:alert(1)'>link</a></p>";

    await page.locator('textarea[name="html"]').fill(dirty);
    await page.locator('button[type="submit"]').click();

    const rich = page.locator("article.rich-content");

    await expect(rich.locator("strong")).toHaveText("team");
    await expect(rich.locator("img")).toHaveCount(0);
    await expect(rich.locator("script")).toHaveCount(0);
    await expect(rich.locator("[onerror]")).toHaveCount(0);
    await expect(rich.locator('a[href^="javascript:"]'))
            .toHaveCount(0);
});
```

Production suites need user/session fixtures, data resets, and real DOM verification in the test environment. Even if CSP blocks an event handler, that **must not replace assertions on the sanitized DOM**: under the sample policy, the `img` element should not exist in the first place.

### 14.2. Do Not Overlook Secondary Viewing Channels

The same HTML note may appear in:

- The main article view page.
- An unsaved preview screen.
- HTML notification emails.
- Admin dashboards and moderation views.
- Search snippets or version history.
- PDF/HTML exports or internal reports.
- JSON APIs consumed by multiple frontends.

Each channel must explicitly decide **how clean HTML fits its context**. For example, email HTML uses a different sanitizer/policy than browser pages, and HTML fragments are not automatically safe for PDF renderers or string templates. **Never treat clean HTML as "safe everywhere downstream without checking."**

### 14.3. Regression Tests After Library Upgrades

Upgrading sanitizer or browser versions can change how malformed HTML is repaired into DOM nodes, how URLs are normalized, or how policies handle attributes. Test suites must catch:

- Any previously forbidden tag or attribute slipping through.
- URL bypasses due to changed encoding or normalization.
- Valid content unexpectedly stripped (UX regression).
- Client previews diverging from server output.
- Old records created under legacy policies being served without re-sanitization.
- CSP breaking the editor or valid rendering after deployment.

Maintain a set of **golden fixtures covering DOM structure and security invariants**, add regression cases from bugs or advisories per internal policy, and keep libraries up to date.

## 15. Resource Protection and Operating a Sanitizer

Sanitization runs on **user-controlled data**. Even with a sound sanitizer, availability and logging controls are still needed.

| Risk | Defense Layer |
| --- | --- |
| Huge HTML input | Request size limits at ingress, length limits in controller/service. |
| Deeply nested HTML, excessive attributes | Limits, timeouts/concurrency caps, CPU/memory metrics, malformed-HTML tests. |
| Repeated preview POSTs | Authentication, CSRF per threat model, rate limiting, user quotas. |
| Raw HTML leaking into logs/error reports | Never log bodies; log correlation ID, size, `policyVersion`, and classification outcome. |
| Cached HTML from an older policy | Cache invalidation or version-based re-sanitization. |
| Editor pasting huge `data:` URI images | Input size caps, separate media uploads, avoid opening `data:` URIs carelessly. |
| Vulnerability in sanitizer library | Track advisories, pin/upgrade dependencies, run regression tests. |
| Multiple workers/nodes running mismatched policies | Roll out version/config uniformly, audit served outputs. |
| Downstream library mutating fragments | Never alter raw HTML after sanitization; review downstream parsers/renderers. |

**Never automatically dump raw HTML into audit logs** for "full debugging" without justification and access controls. If raw payloads truly must be retained for investigation, store them in an isolated channel with strict retention and access policies rather than standard logs.


## 16. Boundaries with Spring Security, CORS, CSP, HSTS, and Sessions

HTML sanitization belongs to **application code**. Spring Security and infrastructure controls retain their own responsibilities:

| Control | What It Helps With in Rich-HTML Flows | What It Does Not Do Automatically |
| --- | --- | --- |
| **CSRF** | Blocks forged cross-site content writes per token policy | Does not inspect HTML for scripts or event handlers. |
| **Authentication** | Confirms which user is acting | Does not prove HTML authored by that user is trustworthy. |
| **Authorization** | Allows only `ROLE_AUTHOR`/owners to create, edit, or view notes | Does not define tag, attribute, or URL allowlists. |
| **CORS** | Controls cross-origin script reads and preflight handling | Does not block same-origin XSS or sanitize JSON/HTML. |
| **CSP** | Restricts script/embed origins and limits impact of rendering bugs | Does not replace sanitizers or make injected markup harmless. |
| **HSTS/HTTPS** | Protects transport and reduces downgrade risk | Does not clean client-supplied HTML. |
| **HTTP firewall** | Filters certain anomalous URLs, paths, and methods | Does not scan HTML fragments in request bodies or databases. |
| **Session cookies** | Holds authentication state and cookie attributes | `HttpOnly` does not stop XSS from sending requests with active cookies. |
| **Rate/body limits** | Mitigates DoS from huge or deeply nested HTML | Does not decide which elements or links are permitted. |
| **File upload scanning** | Inspects attachments, MIME types, and storage | Does not sanitize HTML rendered in page bodies. |

### 16.1. Why XSS Breaks CSRF Assumptions

An XSS script running inside a trusted origin can read the CSRF token from the DOM, call token-issuing GET endpoints (if allowed), and send POSTs using the browser's session cookies. That is not a flaw in the CSRF algorithm: **XSS broke the page's code trust boundary**.

Therefore, never disable CSRF when adding a sanitizer; keep CSRF alongside the sanitizer, owner authorization, and business checks. `HttpOnly` reduces direct cookie reading, yet **does not prevent** XSS scripts from issuing cookie-authenticated requests.

### 16.2. CORS and APIs Returning Sanitized HTML

When the sample WebFlux API returns JSON:

```json
{"sanitizedHtml": "<p><strong>Notice</strong></p>"}
```

frontend JavaScript must **explicitly** turn that value into DOM nodes. CORS governs cross-origin reads under browser rules, not the safety of the JSON payload. If a cross-origin frontend calls a cookie-authenticated API, configure both the CORS allowlist and session cookie policy, and **keep CSRF enabled for unsafe requests per your threat model**.

Because the sanitizer only controls a fragment, **the page hosting that fragment** must also send appropriate CSP and security headers. If the API serves only JSON while HTML lives on a separate frontend origin, CSP must be applied at the **origin serving the HTML page**, not just the API.

### 16.3. CSP Does Not Replace Policy

Start with a strict CSP such as:

```text
default-src 'self'; script-src 'self'; object-src 'none';
base-uri 'self'; frame-ancestors 'none'; form-action 'self'
```

CSP can block many inline scripts, yet evolving frontend configs, allowlisted script gadgets, or uneven browser support can leave exploit paths open. **Never accept raw HTML merely because the response includes CSP.**

When inline scripts are unavoidable, use properly generated nonces or hashes rather than adding `unsafe-inline` just to silence errors. Trusted Types can add DOM sink guardrails in supporting browsers, provided the Trusted Types policy itself invokes a trusted sanitizer rather than marking every string as `TrustedHTML`.

### 16.4. Do Not Let Rich HTML Replace Application Layout

Even JavaScript-free markup can enable **content spoofing**, such as injecting a large banner saying "Enter your password here." Therefore:

- Use a dedicated container like `article.rich-content` with bounded layout and CSS inheritance.
- Disallow forms, inputs, buttons, and arbitrary CSS in user HTML.
- Visually distinguish user-authored content from official system notices.
- In public/community areas, consider showing author attribution and external-link warnings.
- Never allow user HTML to replace trusted UI chrome such as navbars, login forms, or password-reset screens.

A sanitizer is essential against code injection, yet it cannot prevent all social engineering or phishing carried out with permitted markup.

## 17. Rich HTML and Sanitizer Troubleshooting Table

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Users see literal `<strong>` in posts | Everything was HTML-escaped instead of rendering sanitized rich fragments | Separate plain text from rich text; render `sanitizedHtml` in the proper fragment sink. |
| `img`/`iframe` disappears after save | Policy forbids media/embeds | Do not blindly open tags; design a dedicated media feature and align editor UX. |
| `javascript:` still appears in links | Attribute/URL protocol policy too broad or sanitizer bypassed | Inspect `href`, URL guard, host checks, and post-parse DOM; add tests. |
| HTTPS `href` to a spoofed host survives | Checked scheme only, omitted host check | Validate the parsed host without substring matching; check userinfo and port. |
| Relative URLs are stripped | Policy requires absolute HTTPS | Decide whether relative URLs are allowed, handle base/authority explicitly, and test. |
| HTML is sanitized, yet XSS popup still triggers | Fragment mutated/concatenated after sanitization or rendered in another sink | Find post-sanitizer steps, eliminate string concatenation, reapply policy last. |
| Preview looks safe, yet saved view breaks | Client and server policies differ, or view reads raw field | Align policy intent, use server sanitized output for views, and test both. |
| Public view is safe, yet admin preview has XSS | Admin dashboard uses `innerHTML` / `th:utext` on raw data | Audit all sinks; never assume admin views are inherently safe. |
| HTML shows `&amp;lt;` or double escaping | Sanitized/encoded repeatedly without distinguishing types | Track provenance; never encode rich fragments as plain text. |
| User with role edits another user's HTML note | Checked `ROLE_AUTHOR` only, missed owner check | Enforce service/repository authorization, transactions, and IDOR/BOLA tests. |
| CSRF 403 on editor POST | Missing/invalid token, stale session, or handler mismatch | Verify form inputs/headers; never disable CSRF. |
| Valid POST overloads sanitizer CPU | Huge body, deeply nested HTML, unthrottled previews | Enforce ingress size limits, app limits, concurrency budgets, and perf tests. |
| CSP reports violations after adding WYSIWYG | Editor uses inline scripts/styles or unallowlisted sources | Configure editor compatibly without blindly adding `unsafe-inline`. |
| Uploaded SVG runs script when opened | Uploaded file served as same-origin active document | Apply content policy, storage isolation, and proper MIME/disposition/sandbox headers. |
| Unit tests pass while browser builds dangerous DOM | Browser parser or client library alters output or hits another sink | Run browser E2E tests, CSP monitoring, and regression fixtures. |
| Pre-upgrade records still contain legacy markup | Database and caches not migrated/re-sanitized | Track policy versions, re-sanitize on read or via migration, invalidate caches. |

### 17.1. Trace Issues Along Source → Transform → Sink

When investigating a rich-HTML bug, do not just grep for `sanitize`. Trace:

1. **Source:** editor input, raw HTML in the DB, webhook, email parser, or stale cache?
2. **Policy:** which version ran, and which tags/attributes/protocols were allowed?
3. **Post-sanitizer transforms:** any string concatenation, Markdown conversion, editor normalization, or secondary template pass?
4. **Sink:** `th:utext`, `innerHTML`, SVG, URL attribute, HTML email, PDF renderer, or JS string?
5. **Browser DOM:** what elements and attributes exist after parsing?
6. **Security boundary:** did the request pass CSRF and authorization, who owns the record, and which origin serves the HTML?
7. **Infrastructure:** are caches/proxies/CDNs serving stale output or missing response headers?

Only after tracing the entire chain can you fix the root cause without breaking formatting across all articles or disabling CSP/CSRF to mask bugs.

## 18. Production Deployment Checklist

### 18.1. Content Policy

- [ ] Confirmed business rules genuinely require rich HTML; plain-text fields never use raw HTML sinks.
- [ ] Allowlist documents permitted elements, attributes, URL protocols, and link/media sources.
- [ ] Dangerous features such as scripts, event handlers, iframes, styles, and SVG/MathML are rejected unless explicitly controlled.
- [ ] Length, request size, quotas, and rate/concurrency limits protect inputs and previews.
- [ ] HTML sanitizer is a maintained, version-pinned library tracked for security advisories.
- [ ] No homegrown regex acts as a sanitizer.
- [ ] Rich HTML, raw HTML, and plain text are separated by data types and provenance.

### 18.2. Storage and Rendering

- [ ] Server-side sanitization runs at the trust boundary, not solely in the client/editor.
- [ ] Output is saved with `policyVersion` and owner, with a migration/re-sanitization plan.
- [ ] Every read path feeding HTML sinks uses policy-controlled fragments.
- [ ] Raw HTML is never appended or restructured after sanitization without re-running the policy.
- [ ] `th:utext` is used strictly for sanitized rich content; titles, owners, and other fields still use `th:text`.
- [ ] Link URLs validate scheme and host when required by policy, not merely HTML-escaping.
- [ ] Media uses a dedicated storage, authorization, and file-validation pipeline.
- [ ] Emails, admin views, search, exports, and SPAs enforce context-specific output rules instead of blindly reusing one string everywhere.
- [ ] User-supplied HTML is never treated as template source or executable script.

### 18.3. Security and Operations

- [ ] POST/PUT/PATCH/DELETE requests saving or editing HTML enforce CSRF per threat model and proper authorization.
- [ ] Services verify owner/tenant and record state, not just `ROLE_AUTHOR`.
- [ ] CSP and headers are emitted on real HTML pages, verified not to break WYSIWYG functionality.
- [ ] CORS and cookie policies are verified if the editor and API live on different origins.
- [ ] HTTPS/HSTS and proxy forwarding are properly configured without expecting transport security to stop XSS.
- [ ] Sensitive raw HTML, session cookies, and CSRF tokens are excluded from access logs and traces.
- [ ] Caches and search indexes are invalidated on policy updates so stale non-compliant HTML is never served.
- [ ] Unit, MVC/Reactive, and browser regression suites exist alongside a library upgrade cadence.

## 19. Practice Exercise: Minimal Policy-Driven HTML Editor

**Context:** An internal knowledge base lets `ROLE_AUTHOR` users compose content with a WYSIWYG editor, preview it, and publish. Requirements include bold, italic, lists, blockquotes, and links to internal documentation. Previously, the app used `th:utext` directly on raw HTML from the database, and the team discovered that event handlers and `javascript:` links could be injected.

### 19.1. Implementation Steps

1. **Write the formal allowlist.** Allow only `p/br/strong/em/ul/ol/li/blockquote` and `a[href]` pointing to `https://docs.example.test`. Forbid scripts, iframes, styles, SVGs, images, and event handlers.
2. **Add OWASP Java HTML Sanitizer.** Implement `RichHtmlPolicy` with `PolicyFactory`, URL protocol guards, and parsed-host validation. Do not use regexes.
3. **Write unit tests.** Prove allowed formatting survives, dangerous tags/attributes are stripped, and `javascript:`, relative URLs, and spoofed hosts are rejected.
4. **Integrate Spring MVC.** Build a CSRF-protected POST form where the controller calls the service to sanitize and saves clean HTML alongside `policyVersion` and owner. The GET viewer uses `th:utext` strictly on the clean field.
5. **Test authorization.** `ROLE_VIEWER` cannot POST; another user cannot GET or edit the owner's note even with a valid CSRF token.
6. **Test browser DOM.** Render content containing `<img onerror=...>`, confirm no `img` element exists, and confirm `strong` renders properly.
7. **Design preview.** Reuse the server policy to return a sanitized 200 preview, or sanitize client-side for UX and re-sanitize on the server. Explain when outputs could diverge.
8. **Verify CSP.** Add `script-src 'self'`, `object-src 'none'`, and `frame-ancestors 'none'` on HTML pages; do not rely on CSP to accept raw HTML.
9. **Design migration.** Legacy data stored raw must be sanitized before serving. Track versions, handle cache invalidation, and communicate stripped markup.
10. **Compare Servlet and Reactive.** Implement a WebFlux JSON POST API with CSRF/roles and Reactive sanitization, plus a GET JSON endpoint returning the clean fragment while the frontend uses a safe HTML sink.
11. **Plan media extensions.** Assuming the editor will later support images, specify asset IDs, upload scanning, source allowlists, CSP `img-src`, and quotas before permitting `img`.
12. **Write a threat-boundary report.** Document responsibilities across Spring Security, the sanitizer, app authorization, HTML renderer, and infrastructure, naming dedicated tests for each layer.

### 19.2. Grading Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Input has only `p/strong/em/list` | Preserved in output fragment. |
| Input includes `img`, `iframe`, `svg`, `script`, or `onerror` | Stripped completely by the sanitizer. |
| `javascript:` link or spoofed host | Prohibited `href` is removed. |
| Link to allowed HTTPS host | Preserved with policy-configured `rel` attributes. |
| POST missing CSRF | Default 403; no note added. |
| Unauthorized role or non-owner | Rejected accordingly; data unchanged. |
| GET view | Renders rich formatting safely with no executable markup. |
| Frontend preview | Avoids raw HTML sinks; matches server policy behavior. |
| Policy version upgrade | Legacy data migrated/re-sanitized; caches do not serve stale output. |
| WebFlux | Preserves CSRF/owner/sanitizer boundaries without treating JSON as safe HTML. |

**Passing criteria:** you can explain why **intentionally allowing a subset of HTML** demands an explicit policy-driven sanitizer, end-to-end provenance controls across storage and rendering, and layered tests reaching the browser. Enabling Spring Security is essential, yet **never replaces application sanitization code**.

## 20. Summary

Five takeaways to remember:

1. **Output-encode plain text; sanitize rich HTML.** Do not confuse sanitization with full-string escaping.
2. **Allow as little as possible.** Elements, attributes, URL schemes/hosts, CSS, and media are independent decisions; forbid anything without a clear justification.
3. **Sanitizers are context-scoped.** A cleaned HTML fragment is not automatically safe inside JavaScript, URLs, CSS, SVGs, or template sources.
4. **Control the entire lifecycle.** Validate/limit at ingress, sanitize server-side, store with provenance and policy version, render in the right sink, never mutate post-sanitization, and migrate legacy data on policy updates.
5. **Defense in depth.** CSRF, authentication, authorization, CSP, sessions, CORS, HSTS, and firewalls each serve distinct roles; combine them with testing rather than expecting any single control to replace the sanitizer.

A useful review question for every rich-text feature: **"Which tags and attributes did this application intentionally permit, and what evidence proves every rendering path honors that exact contract?"**

## References

- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): contextual encoding, HTML sanitization, safe sinks, and CSP limits.
- [OWASP — Java HTML Sanitizer project](https://owasp.org/projects/java-html-sanitizer): library for policy-controlled HTML sanitization.
- [OWASP Java HTML Sanitizer — README and policy examples](https://github.com/OWASP/java-html-sanitizer/blob/main/README.md): `HtmlPolicyBuilder`, `PolicyFactory`, and built-in policies.
- [OWASP Java HTML Sanitizer — HtmlPolicyBuilder Javadoc](https://javadoc.io/doc/com.googlecode.owasp-java-html-sanitizer/owasp-java-html-sanitizer/latest/org/owasp/html/HtmlPolicyBuilder.html): element, attribute, URL protocol policies, and link `rel` rules.
- [jsoup — Safelist API](https://jsoup.org/apidocs/org/jsoup/safety/Safelist): alternative sanitizer/HTML policy option when using jsoup.
- [jsoup — HTML Parser](https://jsoup.org/): testing HTML DOM and parser behavior.
- [DOMPurify — Documentation](https://github.com/cure53/DOMPurify): client-side sanitization and allowlist configuration.
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): CSRF tokens for editor POST requests.
- [Spring Security — Servlet Security Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): CSP and browser header layers.
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter` and WebSession.
- [Spring Security — Reactive Security Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): CSP/header configuration in WebFlux.
- [Spring Security — Servlet MockMvc CSRF Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html): `csrf()` and invalid tokens.
- [Spring Security — WebFlux CSRF Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html): `WebTestClient` and reactive CSRF.
- [Thymeleaf — Using Thymeleaf](https://www.thymeleaf.org/doc/tutorials/3.1/usingthymeleaf.html): `th:text`, `th:utext`, and attribute rendering.
- [MDN — Element.innerHTML](https://developer.mozilla.org/en-US/docs/Web/API/Element/innerHTML): HTML fragment sink and DOM injection.
- [MDN — Trusted Types API](https://developer.mozilla.org/en-US/docs/Web/API/Trusted_Types_API): additional defense restricting DOM injection sinks.
- [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): file type validation and storage separation.
