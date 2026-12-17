# Input Validation and Context-Appropriate Output Encoding

A security vulnerability often exists not because an application **checks nothing**, but because it checks **at the wrong boundary**. For instance: the frontend limits an input box to 80 characters while the API accepts 8,000; the backend strips only `<` and then renders the data inside a JavaScript string; or a template auto-escapes HTML text properly yet places the same value inside an `href` attribute without checking the URL scheme. When that happens, XSS, page structure corruption, unintended redirects, query errors, or data leakage can occur.

The lesson **"Input Validation and Context-Appropriate Output Encoding"** belongs to the **Remediation and Verification** chapter of the **DEVSECOPS_SAST_DAST** module. The emphasis is on **fixing the root cause and proving the fix works**, rather than stopping once a scanner stops reporting. We combine source-code reading with **Semgrep/CodeQL (SAST)** and runtime checks using **OWASP ZAP and browser/API tests (DAST)**; reconcile false positives; and integrate regression tests into CI/CD.

**By the end of this lesson, you will be able to:**

- Identify untrusted data sources, input contracts, and every output point into HTML, JavaScript, JSON, URLs, CSS, or DOM.
- Distinguish **validation**, **canonicalization**, **output encoding**, **sanitization**, and **query parameterization**; know which layer solves which problem.
- Write server-side validation rules by data type, size, enum, structure, and business invariants without relying on the UI.
- Choose the right handling for HTML text, HTML attributes, JS/scripts, URL attributes, JSON APIs, CSS, and DOM sinks.
- Fix Java/Spring, Thymeleaf, and JavaScript examples using appropriate APIs; avoid double escaping or incorrect decoding.
- Test with **harmless** markers in responses and DOM; verify both ALLOW/DENY cases, responses, and side effects where relevant.
- Read Semgrep/CodeQL/ZAP results, distinguish verified findings from heuristic warnings, and evaluate regression/CI quality gates.

> **Safety scope:** Examples use synthetic data and authorized staging/demo applications. Do not test executable code, extract sessions, alter real user accounts, or send payloads to out-of-scope applications. Structural markers are used strictly to test **whether data is parsed as HTML/attributes**, never to execute JavaScript.

## 1. Two Boundaries to Protect: Inbound and Outbound

Data can enter through queries, JSON bodies, forms, paths, headers, cookies, file uploads, webhooks, message queues, or responses from another service. Even when "coming from an internal service," data may still have been controlled by a user at an earlier step.

A simplified flow:

```mermaid
flowchart LR
    A["HTTP / API / Queue Input"] --> B["Parse + canonicalize per contract"]
    B --> C["Validate type, size, format, domain rules"]
    C --> D["Business logic + authorization"]
    D --> E["Persistence / DTO"]
    E --> F{"Output context"}
    F -->|HTML text| G["HTML text encoding"]
    F -->|HTML attribute| H["Quoted attribute encoding"]
    F -->|JavaScript / inline script| I["Avoid embedding; serialize properly"]
    F -->|URL| J["Validate scheme/origin + attribute encode"]
    F -->|JSON API| K["JSON serializer + media type"]
    F -->|DOM| L["textContent / safe APIs"]
    G --> M["Browser"]
    H --> M
    I --> M
    J --> M
    K --> M
    L --> M
```

**Validation** decides whether data is **valid against business rules and schemas**. **Output encoding** ensures already-valid data is represented as **text/data** rather than dangerous syntax in a specific output context.

Both are necessary, and **neither replaces the other**.

### Illustrative Example

A search application supports the keyword `<summer>`. For text search, `<` can be a valid character. Validation should not strip it just to prevent XSS; when rendering:

```html
<p>Results for: &lt;summer&gt;</p>
```

The browser displays `<summer>` verbatim. If the same data is used in a URL or script, a separate measure tailored to that context must be chosen.

Conversely, a `quantity` field requires an integer from 1 to 10. HTML encoding cannot fix a JSON payload containing `quantity=-100`. Validation must reject the value before writing to the database.

## 2. Distinguishing Five Frequently Confused Concepts

| Mechanism | Goal | Example | Does not solve |
|---|---|---|---|
| **Parsing** | Convert bytes into format-compliant structures | JSON parser, multipart parser | Business validity |
| **Canonicalization / normalization** | Convert equivalent representations into a prescribed form | Unicode NFC when required, agreed path normalization | Automatically removing malicious code |
| **Input validation** | Allow only values matching schema and business rules | `quantity` is integer 1–10 | XSS at output sinks |
| **Output encoding** | Represent data accurately for the receiving context | `<` → `&lt;` in HTML text | SQLi in queries |
| **Sanitization** | Reduce/strip disallowed structures when markup must be accepted | Reviewed rich-text HTML allowlist | All contexts after data is reused |

Additionally, **parameterization** is the core mechanism separating data from SQL syntax in queries. Never call HTML escaping a defense against SQL injection.

### Why Is "Sanitize All Input" Not a Good Design?

A `sanitize(input)` helper might replace a few characters and get reused everywhere. However:

- HTML text has different syntax from HTML attributes.
- HTML attributes containing `href` also require scheme/destination control.
- JavaScript strings differ from surrounding `<script>` HTML source.
- CSS has its own grammar; HTML encoding does not make arbitrary CSS values safe.
- SQL parameter binding differs from HTML/URL escaping.
- A string entering XML/CSV/Markdown or shell commands carries its own distinct risks.

**Rule:** Keep internal data as **raw data**; validate at appropriate boundaries, and encode **right at the sink** using the syntax of the downstream parser. Rich HTML requires a dedicated sanitizer, not homemade regexes.

## 3. Inventorying Sources, Schemas, Transformations, and Sinks

Before fixing, map where data flows.

| Source | Example | Validation to inspect | Sinks to inspect |
|---|---|---|---|
| Query | `GET /search?q=...` | Length, Unicode, filter contract | HTML heading, input value, client JS |
| Path ID | `/orders/{id}` | ID syntax, object existence, authorization | Repository lookup, URL, logging |
| JSON body | `POST /comments` | Types, sizes, nested schema | Database, JSON output, HTML comments |
| Form/multipart | Upload metadata | Name/size/type, file rules | Download headers, file path, DOM preview |
| HTTP header | `Referer`, `X-Forwarded-*` | Trust boundary, allowlist | Redirects, logs, origin calculation |
| Cookie/session | Locale, display settings | Validated identity vs. client control | HTML/nav, feature flags |
| API/webhook/queue | Data from another system | Schema, signature/source, business constraints | Browser, email, downstream APIs |
| Database | User-provided content persisted earlier | Provenance not inherently trusted | Templates, search/export, DOM |
| Browser URL | `location.search`/`hash` | Client-side parsing, safe URL policy | `innerHTML`, `textContent`, navigation |

A source-to-sink diagram helps when evaluating findings:

```text
GET /search?q=<input>
  -> Spring @RequestParam String q
  -> SearchService.validateQuery(q)
  -> Model.addAttribute("query", q)
  -> templates/search.html: th:text / th:utext
  -> HTTP Content-Type: text/html
  -> browser HTML parser
```

**Stopping at `Model.addAttribute` is not enough to conclude XSS.** You must know which escaping mechanism the template uses and in what context the browser receives the data.

### Asking Questions at Each Boundary

- Who controls the data? Does it come from a request/cookie or a verified signed source?
- Is there any decode/normalize step before validation? Is decoding repeated?
- Does validation differ across frontend, API gateway, and backend?
- Which fields does the controller bind into the DTO? Is mass assignment possible?
- Does the data flow to another sink beyond the one flagged by the scanner?
- Are there error branches, SSR/SPA paths, locales, and async renderings to check?
- Does a fix in this template also cover exports, HTML emails, and PDFs?

## 4. Designing Validation Contracts by Risk and Business Rules

A good input rule must be **testable** and approved by the business owner.

| Field | Assumed contract | Valid | Intentionally invalid |
|---|---|---|---|
| `quantity` | Integer 1–10 | `3` | `0`, `11`, `"3"` if JSON schema accepts integer only |
| `currency` | Enum `VND`, `USD` per catalog | `VND` | `"XXX"` |
| `displayKey` | ASCII alnum, underscore, dash; 1–40 chars | `team_01` | spaces, too long |
| `commentText` | Unicode text 1–1,000 code points per policy | `Xin chào <3` | empty, too long |
| `email` | Email format and business restrictions | `test@example.invalid` | malformed |
| `orderId` | UUID or valid opaque ID per contract | A UUID from fixture | empty ID, bad syntax |
| `sortField` | Allowlist `createdAt`, `total` | `createdAt` | user-invented column name |
| `returnUrl` | Internal path or origin allowlist | `/account` | out-of-scope URL/active scheme |

The numbers are **example policies**. In a real product, define length in **bytes, Unicode code points, or grapheme clusters**, ensuring frontend and backend use the same unit where it matters.

### Validation Layers

1. **Syntactic/schema validation:** content type, JSON parsing, required fields, types, lengths, nesting, enums.
2. **Semantic/business validation:** start date before end date, quantity within quota, allowed state transitions.
3. **Relationship validation:** foreign keys, tenant, owner, object existence.
4. **Authorization:** whether the caller has permission for the object/action/field. This is a **different decision** from input validation.
5. **Resource limits:** request size, JSON depth, total item count, timeouts, file count, and load caps.
6. **Output invariants:** responses contain only allowed fields, exact context, and proper Content-Type.

**Do not use frontend validation as the primary defense.** Clients can bypass JavaScript, alter bodies, or call APIs directly. Frontend validation helps UX; backend validation is the control boundary.

### Allowlist or Denylist?

For fields with a finite set of values like `sortField`, an allowlist is the right choice. For free-text fields, banning characters like `<`, `>`, quotes, or Vietnamese diacritics often **breaks business functionality without guaranteeing safety**. Bound length/data types and encode at the output point.

Do not accept an input merely because "it does not contain `script`": XSS and other flaws have many syntaxes, contexts, and representations; filtering tag names by substring does not create a security boundary.

## 5. Canonicalization: Aligning Interpretation Before Deciding

A string can have multiple equivalent forms: URL percent encoding, JSON escapes, Unicode normalization, or differing path forms. If a gateway validates the **raw path** while the origin routes on the **decoded path**, the two layers may make conflicting decisions.

### Defensive Rules

- Define the **canonical format** per data type and downstream component standards.
- Decode the exact number of times defined by contract; do not "decode until no `%` remains."
- Reject anomalous encodings, invalid bytes/Unicode, and ambiguous representations with no business meaning.
- Do not arbitrarily normalize data like passwords, digital signatures, or opaque tokens; doing so can break verification.
- Validate the **effective path/route** actually processed by the backend, not a different representation at the proxy.
- Avoid mismatched parser semantics between proxies and apps when enforcing routing/auth/cache policies.

### Unicode Example

Vietnamese display names can exist in composed or decomposed forms. If a product needs to compare/deduplicate names, it may normalize to **NFC** per chosen policy; however, do not blindly apply NFC to all data, especially credentials or signatures. **Normalization is not output encoding**: after NFC, strings still must be encoded for the display context.

### Do Not Substitute Canonicalization for URL Validation

A `returnUrl` must adhere to an origin allowlist or relative path policy. Normalizing a URL while still accepting arbitrary schemes/hosts does not prevent open redirects or active schemes. Check **scheme, origin, and how the URL is used**.

## 6. Java/Spring Validation at the HTTP Boundary

Consider a comment submission service. Business rules allow Vietnamese characters, punctuation, and `<`/`>` in **plain text**; require a length limit and a valid product ID.

### DTO with Bean Validation

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import jakarta.validation.constraints.Positive;

public record CreateCommentRequest(
    @NotNull @Positive Long productId,
    @NotBlank @Size(max = 1000) String text
) {}
```

In Java/Spring, `@Valid` on `@RequestBody` typically triggers validation when a Bean Validation provider and required configuration are present:

```java
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/comments")
class CommentController {
    private final CommentService service;

    CommentController(CommentService service) {
        this.service = service;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    CommentResponse create(
        @Valid @RequestBody CreateCommentRequest request,
        AuthenticatedActor actor
    ) {
        // actor must be resolved from a trusted security context.
        return service.create(request.productId(), request.text(), actor);
    }
}
```

**Code is illustrative**, not a standalone runnable class: `CommentService`, `CommentResponse`, and `AuthenticatedActor` are supplied by the project. In practice, resolve the actor from a verified session/JWT; **never bind the actor from the request body to grant privileges**.

### What Validation Annotations Do Not Guarantee

- Does the product exist and is the caller permitted to comment?
- Are the product and caller in the same tenant?
- Has the comment been moderated per policy?
- Do database limits align with Unicode/character counts?
- Are file/JSON body sizes and nesting depth reasonable?
- Do JSON/HTML responses leak internal fields or render in the wrong context?
- Is there any path storing comments that skips the controller or skips validation?
- Do batch imports, admin APIs, webhooks, or queue consumers write data via a separate path?

For `text`, `@NotBlank` and `@Size` are structural/length controls; **they do not prevent XSS at subsequent template rendering**. The system can store raw text and encode at the output point. If business rules allow rich HTML, a dedicated sanitizer per Section 11 is required.

### API and Database Schemas

In APIs, consider `additionalProperties: false` or DTO field allowlists to reject/ignore client-disallowed fields per contract. Align OpenAPI/JSON Schema with service validation; never let the gateway parse type A while the backend parses type B without explicit rules.

**DTOs are safer than binding directly to JPA entities**, avoiding inadvertently accepting `isAdmin`, `ownerId`, `tenantId`, or privileged fields outside the contract.

## 7. Returning Validation Errors Without Reflecting Dangerous Data

An API rejecting invalid input should provide helpful messages without placing raw input back into unsafe HTML/JS/error pages.

Example data-minimized JSON response:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json; charset=utf-8
X-Content-Type-Options: nosniff

{
  "type": "https://example.invalid/problems/validation",
  "title": "Invalid request",
  "status": 400,
  "errors": [
    {"field": "text", "code": "TOO_LONG"}
  ],
  "requestId": "test-request-001"
}
```

This is an **example contract**, not a mandate for every API to return `400`. Some APIs return `422` or another error model. What matters is **never echoing raw input/credentials** in `detail`, stack traces, `message`, or HTML error templates without valid justification.

### What to Check in Error Handlers

- Do not serialize the entire rejected request body into the response.
- Do not write bearer tokens/cookies or API keys into logs.
- Use stable client error codes; avoid returning raw regexes or database exceptions.
- If re-displaying values in a form, apply context-appropriate output encoding.
- Do not return an HTML login/exception page with `200`, which misleads DAST into thinking validation passed.
- Do not leak cross-tenant data in "ID does not exist" messages.
- Include a correlation ID for tracing without storing full requests.

## 8. HTML Text Nodes: Data Must Not Become Markup

An HTML display snippet:

```html
<p>Search results: USER_INPUT</p>
```

If data is concatenated straight into HTML source, the browser can parse it as elements. For **text-only regions**, use HTML text encoding provided by the template engine/framework.

Thymeleaf example:

```html
<!-- Thymeleaf: content is escaped for the HTML text context. -->
<p>Results:
  <span data-testid="search-query" th:text="${query}">
    Keyword
  </span>
</p>
```

`th:text` treats model values as **HTML-escaped text**, whereas `th:utext` can output **unescaped markup**. Here, the Thymeleaf expression `${query}` reads `query` from the model and renders it as text; ensure the template engine is properly configured and used in the right context.

**Pattern requiring review:**

```html
<!-- Appropriate only if rich HTML is allowed and a trusted sanitizer is applied. -->
<div th:utext="${query}"></div>
```

An alert on `th:utext` does not prove XSS by itself: the data might be static server HTML or pass through an appropriate sanitizer. Trace the source and inspect runtime output.

### Harmless Marker for Testing

```text
<em data-security-probe="1">TEST_ONLY_MARKER_001</em>
```

In a text-only region:

- User-visible text must show the literal string including `<em>`, not italicized text from a new tag.
- The DOM must **not** contain an `em[data-security-probe="1"]` element created from the marker.
- The HTTP response may represent `<` as `&lt;`; do not rely on a single entity form when testing.

If a new element appears, that is evidence of **HTML injection** in a text-only region; not by default proof of JavaScript execution. Fix output encoding and evaluate whether active behavior could arise within authorized scope.

## 9. HTML Attributes: Quoting and Escaping Are Not Optional

A search input reflected into `value`:

```html
<input name="q" value="USER_INPUT">
```

Here, quote characters must not become syntax terminating the attribute. Use **quoted attributes** and let the template engine escape. With Thymeleaf:

```html
<input
  data-testid="search-input"
  name="q"
  type="search"
  th:value="${query}"
>
```

Only allow input as **the value of a harmless data attribute**. Never let input determine **tag names, attribute names, `on*` event handlers, or entire HTML strings**.

Non-executing structural marker:

```text
" data-security-probe="attr-001
```

Expected: the entire marker stays inside the DOM `value`, **without creating a new `data-security-probe` attribute**. If a new attribute appears, the quote/attribute boundary was broken.

### Attributes with Special Semantics

| Attribute | Considerations beyond HTML encoding |
|---|---|
| `value`, `title` | Quotes + context-appropriate encoding |
| `href`, `src`, `action` | URL scheme/origin validation before attribute encoding |
| `onclick`, `onerror` | JavaScript context; **never embed input in handler code** |
| `style` | CSS context; avoid injecting arbitrary CSS |
| `srcdoc` | Contains an HTML document; do not treat as plain URL/text |
| `data-*` | May be text initially, though JS may later read it into a dangerous sink |

**No single generic HTML escape function suffices for every attribute.** For instance, a properly quoted/escaped `href` remains dangerous if it accepts an unapproved active URL scheme.

## 10. JavaScript and DOM: Avoid Turning Data into Code/HTML

Embedding input into an inline script like:

```html
<script>
  const userQuery = "USER_INPUT_INTERPOLATED_HERE";
</script>
```

creates **two syntax layers**: the HTML parser processes `<script>`, then the JavaScript parser processes the string. A simple `replaceAll("'", "\\'")` cannot be deemed sufficient for all cases. If input contains a sequence closing the script tag per HTML rules, JS string escaping alone will not resolve it.

**Preferred approach:** Do not embed user data in inline JavaScript. Return JSON via a standard serializer, fetch it on the client, and attach it to the DOM using text-only APIs:

```javascript
async function showSearchSummary() {
  const response = await fetch("/api/search-summary", {
    credentials: "same-origin"
  });
  if (!response.ok) throw new Error("Search summary unavailable");

  const data = await response.json();
  const target = document.querySelector("#search-summary");
  if (!target) throw new Error("Missing target");

  target.textContent = String(data.query ?? "");
}
```

`textContent` treats strings strictly as text without parsing HTML.

### DOM Sinks to Audit

| API | Meaning | Remediation direction |
|---|---|---|
| `textContent` | Sets text | Preferred for user-supplied text |
| `createTextNode` | Creates a text node | Build DOM with clear structure |
| `innerHTML`, `outerHTML` | Parses string as HTML | Avoid raw input; rich HTML requires sanitizer |
| `insertAdjacentHTML` | Inserts markup via parser | Avoid with untrusted input |
| `document.write` | Writes HTML source | Do not use for external data |
| `eval`, `new Function` | Executes string as JS | Never pass external data |
| `setTimeout("...")` | String parsed as code | Use a callback function |
| `setAttribute("title", text)` | Sets data attribute | Suitable if attribute is non-executing |
| `setAttribute("on...", value)` | Event handler semantics | Do not use input for handlers |
| `location.href`, `window.open` | Navigation | Validate URL/origin beforehand |

Component libraries with auto-escaping are generally safe for **text interpolation** yet still offer raw HTML/escape hatches. Know the escape hatches used in your codebase, not just the framework name.

### DAST Cannot Read Only Raw Responses

In SPAs, data may live in `window.location.search`, never reflected in the server's HTML response, and then get passed by client scripts into `innerHTML`. Inspect the **post-render DOM** and runtime path rather than concluding "no XSS" simply because the string is absent from raw response bytes.

## 11. JSON, URLs, CSS, and Rich HTML: Different Contexts, Different Policies

### 11.1. JSON Responses

When an API returns JSON, use a standard serializer with exact `Content-Type: application/json` and `X-Content-Type-Options: nosniff` per policy.

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff

{"query":"<em>TEST_ONLY_MARKER_001</em>"}
```

A JSON string containing `<` **does not create XSS by itself**. If the client parses JSON and assigns `innerHTML`, the flaw is at the **DOM sink**. Likewise, avoid manually concatenating strings to build JSON or embedding JSON straight into `<script>` without accounting for the HTML parser. Prefer dedicated JSON endpoints with `textContent` on the client.

### 11.2. URLs and Navigation Attributes

A URL can be syntactically valid yet disallowed by business rules. You must:

1. Decide whether to allow only **relative internal paths** or a specific list of HTTPS origins.
2. Parse via a URL parser; validate `protocol`, `origin`, and redirects/hosts per policy.
3. Do not accept other schemes just because they were HTML-escaped; **URL validation is an independent step**.
4. Place approved URLs into quoted `href` attributes via DOM APIs/template encoding.

Example browser-side validation for internal-only links:

```javascript
function safeInternalLink(candidate, baseOrigin) {
  const url = new URL(candidate, baseOrigin);
  if (url.protocol !== "https:" || url.origin !== baseOrigin) {
    throw new Error("Destination not allowed");
  }
  return url;
}

const allowedOrigin = window.location.origin;
const link = document.querySelector("#details-link");
const target = safeInternalLink("/orders/test-only", allowedOrigin);
link.href = target.toString();
```

**Limitations:** This example assumes the current origin uses HTTPS and restricts to same-origin. If an app runs over HTTP in local tests or needs multiple allowlisted origins, adjust the contract. Validate redirects server-side and never let client-controlled data govern permissions. Links opening new tabs may need `rel="noopener noreferrer"`; that is an additional defense, not a replacement for URL validation.

### 11.3. CSS Context

If business logic only allows picking a background color, use an allowlist of approved color names/values or set CSS properties via typed APIs. Never let users write **raw CSS rules** inserted into `style` or `<style>`. HTML escaping does not protect CSS grammar.

```javascript
const allowedThemes = new Set(["light", "dark", "contrast"]);
function applyTheme(value) {
  if (!allowedThemes.has(value)) {
    throw new Error("Invalid theme");
  }
  document.documentElement.dataset.theme = value;
}
```

CSS themes should be predefined in stylesheets. Never turn input into property names, URLs inside CSS, or arbitrary raw selectors.

### 11.4. Rich HTML Requires Policy-Driven Sanitization

If business requirements allow posts with `<strong>`, `<em>`, or selected links, encoding everything as text **will fail formatting requirements**. In that case:

- Define an allowlist of permitted tags/attributes/schemes.
- Use a maintained sanitizer aligned with browser HTML parsers; do not write custom regexes stripping `<script>`.
- Enforce URL policies on `href`/`src`; strip event-handler attributes and active content outside policy.
- Audit SVG/MathML, iframes, and namespaces if supported by the sanitizer.
- Do not sanitize and then concatenate raw HTML back into a dangerous context.
- Write regression fixtures for **valid markup preserved** and **non-allowlisted markup stripped**.

**Do not treat an `<em>` test creating an element as proof of XSS if that field is designed to render sanitized rich HTML.** Expected outcomes must reflect **the location's contract**.

### 11.5. CSP and Trusted Types

**Content Security Policy (CSP)** can restrict script origins and certain inline JS execution paths. **Trusted Types** (in supporting browsers, especially Chromium) can restrict assigning arbitrary strings to specific DOM sinks. These are **defense in depth**, not replacements for validation, output encoding, or sanitizers.

`HttpOnly` does not make XSS harmless: scripts executing in the origin can still perform session-authenticated actions even without reading cookies. Never use "cookies are HttpOnly" as an excuse to skip fixing sinks.

## 12. Output Encoding vs. Injection Prevention Across Other Sinks

Avoid picking the wrong tool:

| Sink | Primary defense | Commonly misused defense |
|---|---|---|
| HTML text | HTML text escaping/template engine | Stripping only `<script>` |
| HTML attribute | Quoted attribute encoding | Escaping only `<` |
| URL attribute | URL allowlist + attribute encoding | HTML escaping alone |
| JavaScript code | Avoid interpolating input into code, serialize appropriately | HTML escaping as JS string encoding |
| JSON | Standard serializer; safe client DOM | Raw JSON string concatenation |
| SQL | Prepared statements/bound parameters | HTML/URL escaping, SQL concatenation |
| Shell/process | Fixed executable API with argument array + allowlists | Concatenating user input into command strings |
| File path | ID mapping, canonical path containment, scoping | Simple `../` substring replacement |
| HTTP header | Framework API + validate characters/header semantics | Concatenating raw input into response headers |
| CSV export | Formula-interpretation mitigation suited to target viewer | HTML escaping cells |

### SQL Injection: Validation Does Not Replace Parameter Binding

Suppose a search-by-name API:

```java
// INSECURE: user input directly enters SQL syntax.
String sql = "SELECT id FROM products WHERE name = '" + query + "'";
```

Use parameter binding:

```java
// Spring JdbcTemplate example; query is data for the placeholder.
List<Long> ids = jdbcTemplate.queryForList(
    "SELECT id FROM products WHERE name = ?",
    Long.class,
    query
);
```

Even with validation capping `query` at 80 characters, prepared statements remain mandatory. If the user chooses a **sort column**, placeholders cannot replace SQL identifiers; use an **allowlist** mapping valid names to fixed SQL strings:

```java
String orderBy = switch (sortField) {
    case "createdAt" -> "created_at";
    case "price" -> "unit_price";
    default -> throw new IllegalArgumentException("Unsupported sort");
};

String sql = "SELECT id FROM products ORDER BY " + orderBy;
// orderBy can come strictly from server-defined constants.
```

This illustrates the logic; real SQL must inspect schemas, DB privileges, pagination, and query assembly. Do not conclude "SAST shows no SQLi" simply by adding a regex check on input.

### Path Handling and Directory Traversal

Do not merely strip `..` with replace. Depending on the system, it is safer to accept an **opaque file ID** from the client and look up an authorized path in the database. If paths must be accepted, resolve/canonicalize inside an approved root, check containment, and handle symlinks/race conditions per the filesystem model. Test against synthetic directories, never performing out-of-scope file operations.

### Command Execution

Use process APIs with a **fixed executable and argument array**, restrict arguments via allowlists, and never concatenate raw input into shell commands. HTML output encoding provides zero protection against command injection if input reaches a shell parser.

## 13. End-to-End Remediation: Store Plain Text, Encode at Display Time

Consider a comment feature:

1. Backend receives `CreateCommentRequest`, validates non-blank text within limits.
2. Service checks actor's permission to comment on the product within the tenant.
3. Stores **plain text** (do not HTML-encode before persisting in the database).
4. REST API returns comments via a standard JSON serializer.
5. Server-rendered pages use `th:text="${comment.text}"`.
6. SPAs use `element.textContent = comment.text`.
7. HTML emails and exported reports apply **the right encoder** at each file's exact output sink.
8. If a rich-HTML endpoint has its own policy, treat it as **a separate processing path** from plain text.

```mermaid
flowchart TD
    A["Text from request"] --> B["@Valid + business constraints"]
    B --> C{"Allowed to create comment?"}
    C -->|No| D["DENY, do not save"]
    C -->|Yes| E["Store raw text as data"]
    E --> F{"Display channel"}
    F -->|Thymeleaf HTML text| G["th:text (autoescape)"]
    F -->|JSON API| H["Jackson serializer"]
    H --> I["Client textContent"]
    F -->|HTML Email| J["HTML-safe template"]
    F -->|Rich text editor| K["Allowlist HTML sanitizer"]
```

### Why Not Encode in the Database?

Storing `&lt;em&gt;` instead of the original text causes JSON clients to display entities instead of intended text, and other templates may double-escape it into `&amp;lt;`; a later developer might "fix" that using raw HTML output and open an XSS path. Keeping data neutral lets each sink handle its own context accurately.

**Exception:** If a system intentionally stores **sanitized HTML** under a distinct content type, that data must carry its own contract and lifecycle; never reuse it as a safe string for JavaScript, URLs, or CSS.

## 14. Context-Based Test Matrix and Control Cases

A fix does not pass merely because a scanner stops alerting. Define clear expectations for each sink.

| Test ID | Check point | Harmless input | Expected | FAIL condition |
|---|---|---|---|---|
| `VAL-01` | `quantity` | `0` or `11` | Validation error per API contract | Out-of-range quantity saved |
| `VAL-02` | JSON type | `"quantity":"3"` | Reject if schema requires integer | Backend accepts wrong type against policy |
| `VAL-03` | `sortField` | `unknownField` | Reject | Raw identifier placed in query |
| `VAL-04` | Text comment | `Xin chào <3` | ALLOW per business rules | Valid characters unnecessarily stripped |
| `CTX-01` | HTML text | `<em data-security-probe="1">MARKER</em>` | Text only, no `em` created | DOM has new tag |
| `CTX-02` | HTML attribute | `" data-security-probe="1` | Whole string stays in `value` | DOM has new attribute |
| `CTX-03` | JSON response | String with `<` and quote | Valid JSON parse, client renders text | Client passes into raw HTML |
| `CTX-04` | URL href | `data:` or off-allowlist origin | Rejected per policy | Link accepts unauthorized destination |
| `CTX-05` | DOM rendering | Structural marker | `textContent` renders verbatim | `innerHTML` creates element |
| `CTX-06` | Rich HTML | `<em>Marker</em>` | Allowed if sanitizer allowlists tag | Allowed markup misclassified as XSS |
| `AUTHZ-01` | Cross-owner object | Buyer-B token + object A | DENY | Returns A's data to B |
| `REG-01` | Error template | Invalid input with special chars | Error text does not parse input | Error page exposes HTML injection |
| `REG-02` | Other locale/template | Same marker in `vi` and `en` | Same context protection | Only one template was fixed |
| `REG-03` | API and UI sharing data | Synthetic test comment | JSON remains data, UI renders text | Double encoding/markup injection |
| `REG-04` | Post-fix build | Prior finding, exact artifact | SAST+DAST regression passes | Missing module in scan or wrong build |

**Note:** `data:` in the table merely exemplifies a scheme that must be rejected when internal link policies forbid it; executing script behavior is unnecessary to verify URL policy.

### Every Negative Test Needs a Positive Control Case

- If submitting a valid comment renders nothing due to a routing bug, seeing no `em` tag **does not prove escaping works**.
- If the API returns `401` due to a broken session, negative XSS tests never reached the sink.
- If the object does not exist, `404` does not prove authorization.
- If another locale is disabled, do not count that route as covered.

For any protection test, include **a functional confirmation case** before running security boundary checks.

## 15. Verifying with Playwright: Response and DOM Must Agree

For reflected inputs, a solid check inspects both the **HTTP response** and the **DOM after browser parsing/rendering**. Checking whether a string appears in the raw response is insufficient: HTML entities may vary while rendering identical text; in SPAs, input may not appear in raw responses at all yet be read from the URL by scripts.

The example below uses **harmless markers** containing no scripts or event handlers. Run only against the search page on an **approved staging host**, under the contract that `#search-query` is text-only and `#search-input` is an input value.

```typescript
// tests/security/output-context.spec.ts
import { test, expect } from "@playwright/test";

function approvedSearchUrl(query: string): string {
  const rawBase = process.env.DAST_STAGING_BASE_URL;
  const approvedHost = process.env.DAST_APPROVED_HOST;

  if (!rawBase || !approvedHost) {
    throw new Error("Missing staging scope");
  }

  const base = new URL(rawBase);
  if (base.protocol !== "https:" || base.hostname !== approvedHost) {
    throw new Error("Refusing unapproved host/scheme");
  }

  const target = new URL("/search", base);
  target.searchParams.set("q", query);
  return target.toString();
}

test("HTML-text field keeps markup-like input as text", async ({ page }) => {
  const marker = "TEST_ONLY_MARKER_001";
  const probe = '<em data-security-probe="1">' + marker + "</em>";

  const response = await page.goto(approvedSearchUrl(probe), {
    waitUntil: "domcontentloaded"
  });

  expect(response).not.toBeNull();
  expect(response!.status()).toBe(200);
  expect(response!.headers()["content-type"] ?? "").toContain("text/html");

  const output = page.locator('[data-testid="search-query"]');
  await expect(output).toHaveText(probe);
  await expect(page.locator('em[data-security-probe="1"]')).toHaveCount(0);
});

test("quoted attribute does not create another attribute", async ({ page }) => {
  const probe = '" data-security-probe="attr-001';

  const response = await page.goto(approvedSearchUrl(probe), {
    waitUntil: "domcontentloaded"
  });
  expect(response?.status()).toBe(200);

  const input = page.locator('[data-testid="search-input"]');
  await expect(input).toHaveValue(probe);
  await expect(input).not.toHaveAttribute(
    "data-security-probe",
    "attr-001"
  );
});
```

### Why Is This Test Valuable?

- **ALLOW baseline:** the request must reach the real page and return `200`, not redirect to a `200` login page.
- **HTML text:** the marker renders verbatim without creating an `em` tag.
- **Attribute:** quotes in user-controlled values do not become a new attribute.
- **No JavaScript payload needed:** the test proves an invariant on how the browser parses data without triggering dangerous actions.
- **Context-aware:** selectors and response types must match the app's contract; never apply a text-only field test to a rich-text field.

### Limitations of the Illustration

- Does not cover inline JS, CSS, URL policies, error templates, locales, or exports; test each sink separately.
- If the page uses another route or async rendering, adjust locators/waits to match the app rather than jumping to XSS conclusions on failures.
- A poorly implemented GET can still cause side effects; verify test endpoints are safe before automating.
- `page.goto()` can receive redirects and pages may load cross-origin assets. Real runners need **network scope/allowlist** controls and must not follow unauthorized links.
- Browser traces, HARs, videos, and screenshots can record tokens; disable or restrict retention/redaction when using logged-in accounts.
- HTTP/2, reverse proxies, and caches can alter response semantics; record artifacts/versions for reproducibility.
- One "no unexpected DOM elements" test does not prove every XSS path is safe.

## 16. Verifying Validation via Unit, Integration, and API Tests

### Unit Tests Matching the Bean Validation Contract

For `CreateCommentRequest` in Section 6, validation can be tested without HTTP or a database:

```java
import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validation;
import jakarta.validation.Validator;
import org.junit.jupiter.api.Test;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.*;

class CreateCommentRequestValidationTest {
    private final Validator validator =
        Validation.buildDefaultValidatorFactory().getValidator();

    @Test
    void rejectsBlankComment() {
        CreateCommentRequest input = new CreateCommentRequest(1L, "   ");
        Set<ConstraintViolation<CreateCommentRequest>> violations =
            validator.validate(input);

        assertFalse(violations.isEmpty());
    }

    @Test
    void rejectsMissingProductId() {
        CreateCommentRequest input =
            new CreateCommentRequest(null, "Xin chào");

        assertFalse(validator.validate(input).isEmpty());
    }

    @Test
    void permitsMarkupLikePlainText() {
        CreateCommentRequest input =
            new CreateCommentRequest(1L, "Xin chào <3");

        assertTrue(validator.validate(input).isEmpty());
    }
}
```

The example assumes a **Jakarta Bean Validation implementation** and JUnit 5 in the project. When using `Validation.buildDefaultValidatorFactory()` in real projects, manage factory lifecycle/test setup appropriately; this is a short illustration.

**Why include a test "permitting `<`"?** It guards against overly aggressive anti-XSS fixes that strip special characters and corrupt valid user data. This test **does not guarantee HTML output safety**; that belongs to template/DOM regression tests.

### Integration/API Tests: Confirming Bad Inputs Are Actually Blocked

After unit validation, test the HTTP path:

| Test | Input | Expected response | Postcondition |
|---|---|---|---|
| `API-01` | Valid product ID + normal text | `201` per contract | Saves comment for right actor |
| `API-02` | Whitespace-only text | `400/422` per API contract | No comment created |
| `API-03` | Text longer than max | Validation error with stable code | No record created |
| `API-04` | Out-of-schema `ownerId` field | Reject/ignore per contract | Owner/tenant unchanged |
| `API-05` | Product from another tenant | DENY | No cross-tenant save |
| `API-06` | Text with harmless HTML marker | ALLOW if free text | Exact string saved; UI renders text |
| `API-07` | Error page for invalid input | Error response with right MIME type | No HTML injection triggered |
| `API-08` | Same via batch/other import | Same validation per contract | No business constraint bypass |

If the app requires sessions, use an **authenticated test principal**. Returning `401` on all cases renders validation tests meaningless since requests never reach the controller. If a record is saved before the API returns `400`, the test must FAIL despite the seemingly correct status.

### Do Not Alter Expectations Just to Turn Tests Green

One API may return `422` instead of `400`, or `404` to hide unauthorized resources. **Expectations come from the owner-approved contract**, not adjusted after discovering a bug to legitimize abnormal behavior.

## 17. Semgrep: Auditing Paths Where Inputs Reach Dangerous Outputs

**Semgrep** helps audit patterns that might turn input into HTML/JavaScript without clear safeguards. Example **review/inventory** rules—not assertions that every match is XSS:

```yaml
rules:
  - id: js-dynamic-html-sink-review
    languages: [javascript, typescript]
    severity: WARNING
    message: Review untrusted data flowing into an HTML-parsing sink.
    metadata:
      category: security
      confidence: LOW
    pattern-either:
      - pattern: $EL.innerHTML = $VALUE
      - pattern: $EL.outerHTML = $VALUE
      - pattern: $EL.insertAdjacentHTML(..., $VALUE)

  - id: java-response-writer-review
    languages: [java]
    severity: WARNING
    message: Check response Content-Type and context-specific encoding.
    metadata:
      category: security
      confidence: LOW
    pattern: $RESPONSE.getWriter().write($DATA)

  - id: thymeleaf-unescaped-output-review
    languages: [generic]
    severity: WARNING
    message: Verify source and sanitization of unescaped template output.
    metadata:
      category: security
      confidence: LOW
    pattern-regex: 'th:utext\s*='
```

Illustrative command once the team has created and reviewed the rule file:

```bash
semgrep scan --config rules/output-context-review.yml .
```

### Why Should These Rules Be WARNING/Review?

- `innerHTML` may receive **trusted constant markup** without creating a vulnerability.
- `getWriter().write` may output `text/plain`, JSON, or properly encoded data.
- `th:utext` may serve allowlist-sanitized rich HTML.
- Simple rules lack full taint tracking and miss framework wrappers or component templates.
- They cannot know Content-Type, CSP, and business policies from a single call site.

To improve precision, add **taint sources** like `@RequestParam`/`request.getParameter` or `location.search`, and framework-specific **sinks**. Never treat an arbitrary `sanitize` function as safe for every context.

### Rule Fixture: True/False Aligned with Review Purpose

```javascript
// ruleid: js-dynamic-html-sink-review
target.innerHTML = userProvidedHtml;

// ok: js-dynamic-html-sink-review
target.textContent = userProvidedText;

// Match needing review, not automatically confirmed XSS:
target.innerHTML = "<strong>Trusted constant</strong>";
```

Fixture annotations guide **detector verification**; the third `innerHTML` snippet may still match heuristics and need a separate rule test or suppression if the rule aims to recognize constants. Rule testing must distinguish **finding review points** from **determining exploitability**.

## 18. CodeQL: Reading Dataflow with Context Before Choosing a Fix

**CodeQL** can trace from HTTP/DOM sources to sinks, depending on query packs, languages, and framework models:

```text
SOURCE:
  @RequestParam / HttpServletRequest.getParameter(...)
  request JSON/body / path / header
  browser location.search / location.hash
  user-controlled API response field

PROPAGATION:
  controller -> model -> template
  API -> state management -> UI component
  DTO -> service -> repository
  wrapper/helper -> HTML or URL builder

SINK:
  raw HTML response writer
  unescaped template output
  element.innerHTML / insertAdjacentHTML
  inline script, event handler, unsafe URL
  raw SQL concat (a distinct injection class)

REVIEW:
  validation / normalization assumptions
  encoding matches output context?
  does source actually reach sink?
  other paths via error/async/batch?
```

This is a **conceptual model**, not an executable QL query. A query or library model unfamiliar with Thymeleaf auto-escaping can produce **false positives**. An unmodeled custom DOM wrapper can produce **false negatives**.

### Triaging a CodeQL Finding with Six Questions

1. Is the source data controllable by users/clients in the running environment?
2. Is the final sink **HTML text, attribute, JavaScript, JSON, URL, or DOM parsing**?
3. Is there schema validation? If so, what does it govern and what remains exposed?
4. Is there a context-matched encoder/sanitizer at the output sink? Is there double encoding or subsequent unescaping?
5. Are the endpoint/feature flags reachable, and what are the actual Content-Type and parser?
6. Is there a regression test on the **post-fix artifact** with harmless markers and an ALLOW control?

**SAST helps pinpoint where to test**, not prove the browser interpreted input as code. DAST observes runtime, yet if the scanner never reached the branch due to broken auth/fixtures, the SAST finding cannot be closed.

## 19. OWASP ZAP: Verifying Fixes on the Running Application

DAST sends requests to the deployed application, observes status/responses, and can help surface improperly handled output contexts. **OWASP ZAP** supports HTTP proxying, passive scanning, API import, browser-based discovery, and active scanning depending on version/add-ons. However, scanners do not automatically know business rules or rich-HTML contracts.

### Bounded Staging Workflow

1. **Approve scope:** hosts, routes, test identities, synthetic data, request budgets, and permitted actions.
2. **Verify session:** log in with the right test role, check protected endpoints; do not mistake a `200` login page for target route content.
3. **Discover input sources:** from OpenAPI, UI, forms, and code paths found by Semgrep/CodeQL; identify queries, paths, bodies, and headers affecting responses.
4. **Send valid baseline:** submit `TEST_ONLY_MARKER_001` to confirm the app reflects into the expected sink.
5. **Choose harmless structural markers:** `<em ...>` for text context, quote + `data-security-probe` for attributes; no script-executing payloads needed.
6. **Inspect raw responses:** `Content-Type`, HTML entities, status/redirects, and reflection locations.
7. **Inspect runtime DOM:** were new elements/attributes created; does the client use `innerHTML` or `textContent`; do lazy/routed renders execute?
8. **Cross-check SAST:** inspect template/DOM code, identify encoders/sanitizers, and check other sinks sharing the data.
9. **Active scan only as authorized:** exclude side-effecting endpoints, throttle rates, never run blindly on production or real data.
10. **Assess results:** report confirmed/needs verification/false positive with evidence, create regression tests, and verify the fix.
11. **Minimize report data:** never publish raw HARs, `Authorization` headers, cookies, or bodies with personal data.

### Role of Each Tool

| Tool | Helps answer | Does not answer alone |
|---|---|---|
| Semgrep | Which files contain patterns/sinks needing review? | Are runtime context and exploitability verified? |
| CodeQL | How does data flow across functions/source-to-sink? | Do proxy/template/browser actually handle every context properly? |
| ZAP | Which requests/responses were observed on the running app? | Are all policies, stateful journeys, and DOM sinks covered? |
| Playwright | Does the browser create unexpected markup/attributes? | Are all code paths/rich-HTML policies safe? |
| API/MockMvc tests | Are schemas/validation and HTTP contracts enforced? | Are all UIs and output sinks properly encoded? |

**A ZAP run with zero alerts** means "none detected within scanned scope," not a certificate of safety. Quiet Semgrep runs also do not rule out proxy misconfigurations or sinks outside the scanned codebase.

## 20. Reading Findings and Distinguishing False Positives, False Negatives, and Incomplete Fixes

| Observation | Interpretation | Next step |
|---|---|---|
| Semgrep flags `innerHTML` receiving a trusted constant | Possible heuristic false positive | Verify provenance; record rationale/narrow suppression |
| CodeQL flags `th:utext` while content is sanitized rich HTML | Needs sanitizer policy review | Test allowlisted/forbidden markup; do not assume safe |
| ZAP sees marker in HTTP response as `&lt;em&gt;` | Does not prove XSS | Check browser text node/DOM |
| Playwright finds `em[data-security-probe]` in text-only field | HTML injection at that sink is evidenced | Fix encoding/template and check other sinks |
| User enters `<3` and validation rejects it | Possible overvalidation | Review business contract; avoid stripping valid data |
| API returns `400` yet still saves the record | Flawed fix | Inspect transaction/side effects; fix flow |
| ZAP only crawls login page and never hits `/search` | Scan incomplete | Fix auth/journey before concluding |
| SAST stops reporting only because a wrapper was renamed | Possible false negative | Audit real dataflow and run DAST tests |
| Main template fixed, error page still uses raw HTML | Partial fix | Add error, locale, and alternate-path tests |
| Adding HTML escaping in controller makes UI show `&amp;lt;` | Double encoding | Move encoding back to the proper output sink |
| URL HTML-encoded yet still points to off-policy scheme | Missing URL validation | Validate scheme/origin independently |
| SQL concatenation remains despite input regex | SQLi root cause unfixed | Parameterized statements/identifier allowlists |

### Triage Labels to Maintain

- **Confirmed:** evidence of a security invariant violation on the exact artifact and context.
- **Needs verification:** insufficient source-to-sink, output context, fixture, or browser check evidence.
- **False positive:** tool alerted, yet code+runtime prove the context is safe on that path.
- **Conditionally unreachable:** branch exists but is disabled in the checked artifact/feature flag.
- **Mitigated:** risk-reducing measure (e.g., CSP) exists, yet encoding root cause remains unfixed.
- **Fixed:** fix deployed and regression tests prove proper behavior.
- **Accepted risk:** has owner, scope, compensating controls, and expiration per organizational policy.
- **Scan incomplete/failed:** tool failed to run fully or reach the route; never equals zero vulnerabilities.

**Example:** A reflected XSS finding may still require fixing even if CSP blocks inline scripts. If only CSP was added, mark mitigated rather than fixed; code still places untrusted data into a raw HTML context.

### Recording Sufficient Evidence Without Leaking Secrets

```yaml
finding_id: OUTPUT-CTX-017
environment: staging
artifact_ref: approved-build-digest
route_template: GET /search
source: query parameter q
sink: Thymeleaf search heading
context: HTML_TEXT
expected: "Render text only; no new DOM element"
observed: "NEEDS_VERIFICATION"
marker: "TEST_ONLY_MARKER_001"
raw_http_evidence_ref: "RESTRICTED-EVIDENCE-017"
review_status: NEEDS_VERIFICATION
owner: web-platform-team
```

Do not attach tokens, cookies, PII, or raw HARs to public issues. Reports must reference exact commit, environment, input field, source/sink, expected/actual, and tested boundaries.

## 21. Integrating Remediation and Verification into CI/CD

```mermaid
flowchart LR
    A["PR changes API/template/DOM"] --> B["Review schema + Semgrep / CodeQL"]
    B --> C["Bean Validation + policy unit tests"]
    C --> D["Build + integration / API tests"]
    D --> E["Deploy isolated staging, seed fixtures"]
    E --> F["Playwright DOM context regression"]
    F --> G["ZAP discovery + safe DAST"]
    G --> H{"Quality gate passed?"}
    H -->|No| I["Fix root cause / fixture / triage"]
    I --> B
    H -->|Yes| J["Promote per workflow"]
```

### At PR Time

- Review changes to DTOs, validation annotations, JSON schemas, controllers, serializers, SQL builders, templates, and JavaScript sinks.
- Semgrep/CodeQL configured for the module without ignoring failed jobs.
- Unit tests for valid/invalid/boundary inputs, including Vietnamese characters and valid special characters.
- Audit `th:utext`, raw response writers, `innerHTML`, inline scripts, dynamic URL/CSS, and raw SQL concatenation.
- Check decoders/normalizers, Unicode, absence of double decoding, field allowlists, and authz.

### In Integration/Staging

- Deploy the exact artifact to be verified with test fixtures/low-privilege accounts.
- Run valid business baselines before security probes.
- Test response schemas, status codes, side effects, and tenant/owner authorization boundaries.
- Run browser tests for HTML text, attributes, URLs, and error pages.
- ZAP verifies requests/responses within scope; active scans only if approved and without unplanned side effects.
- If the app supports rich HTML, test sanitizer allowlists with approved fixtures.
- Do not log credentials or sensitive response bodies in test reports or HAR artifacts.

### Suggested Quality Gate

| Condition | Decision |
|---|---|
| Schema-invalid input saved to DB | **FAIL** |
| Text-only field creates element from harmless marker | **FAIL** per text-only contract |
| Quoted attribute value creates a new attribute | **FAIL** |
| Internal link accepts off-allowlist URL | **FAIL** |
| SQL source still concatenates input without parameterization | **REVIEW/BLOCK** per policy and verified finding |
| Valid input test rejected due to excessive character filtering | **FAIL** functional/contract |
| Scanner fails to reach sink due to auth or fixture error | `SCAN_INCOMPLETE`, do not count as pass |
| CodeQL fails to extract all modules | `SCAN_FAILED` or coverage gap |
| Semgrep heuristic flags trusted constant markup | Narrow review/suppression with evidence |
| CSP blocks test while template still outputs raw data | Do not mark root cause fixed |
| Fix passes SAST + context-specific DAST on new artifact | Can transition to `FIXED` per workflow |
| Active exception has owner and scope | Continue under risk acceptance process |

### Quality Metrics

- Percentage of critical sources/sinks with clearly documented **context and owner**.
- Percentage of validation contracts having valid, invalid, and boundary tests.
- Percentage of output contexts (HTML/attribute/JS/URL/DOM/error) with regression tests.
- Count of verified findings, false positives, and regressed fixes.
- Count of failed, skipped, or route-unreachable SAST/DAST jobs.
- Count of template/DOM sink edits lacking browser assertions.
- Time to remediate and verification rate on actually deployed builds.

Never use "Semgrep warnings gone" or "ZAP 0 alerts" as sole criteria, since rules can be disabled, scans can lack coverage, or apps might only serve login pages.

## 22. Hands-on Exercise: Fixing and Verifying a Search + Comment App

**Context:** A Spring Boot/Thymeleaf application has `/search?q=...`, `POST /api/comments`, and a comment display page. An SPA renders a toast showing errors from a JSON API. All tests use synthetic staging data; no script payloads are needed.

### Legacy Code to Inspect

```java
// Insecure HTML output example if q is user-controlled.
String q = request.getParameter("q");
response.setContentType("text/html; charset=UTF-8");
response.getWriter().write("<h1>Search: " + q + "</h1>");
```

```javascript
// DOM sink example needing fix if API message is untrusted.
document.querySelector("#toast").innerHTML = apiError.message;
```

Another API constructs SQL:

```java
// Insecure SQL string concatenation example.
String sql = "SELECT id FROM products WHERE name = '" + query + "'";
```

### Task 1 — Define the Validation Contract

For `query`, set an appropriate max length; allow Unicode letters, brackets/quotes if the product supports free-text search. For comments, enforce `@NotBlank`/`@Size` and business authorization. For `sortField`, use an allowlist.

**Output:** table of valid/invalid/boundary inputs, expected responses, and expected side effects.

### Task 2 — Fix All Three Sinks at Their Root Causes

- Search page uses `th:text` template or context-appropriate HTML text encoder.
- Toast sets `apiError.message` via `textContent`, not `innerHTML`.
- SQL query uses parameter binding; do not use HTML escaping to fix SQL.

If links come from `query`, apply a URL allowlist + attribute encoding rather than `th:text` alone. If real rich HTML exists, isolate a dedicated path with a reviewed sanitizer.

### Task 3 — Test Using Harmless Markers

Try `<em data-security-probe="1">TEST_ONLY_MARKER_001</em>` in the heading and toast: DOM must keep text without creating `em`. Try quote + `data-security-probe` in the input value: no new attribute created.

**Do not execute scripts or send requests to harvest cookies**—unnecessary for checking text/attribute boundaries.

### Task 4 — Write Multi-Layer Tests

- Bean Validation unit tests for query/comment.
- HTTP integration tests for 201/400 and verifying invalid data is not saved.
- API test for the SQL query with synthetic fixtures, verifying query semantics do not change on special input.
- Playwright browser assertions for heading, input value, toast, error pages, and locales.
- Semgrep/CodeQL SAST checks for raw output, DOM sinks, and SQL concatenation.
- ZAP on staging verifying requests hit the right page with valid auth/fixtures and Content-Type.

### Task 5 — Triage Results

| Result | Evaluation |
|---|---|
| API preserves comment `Xin chào <3` | Reasonable validation; proceed to check output |
| HTML heading displays `<em>...` as text | Passes text-context assertion |
| Browser creates `em` tag in text-only heading | HTML injection still unfixed |
| Toast HTML creates no extra elements | Passes DOM-safe text assertion |
| SQLi alert disappears while SQL still concatenates strings | Do not close fix; review/query test |
| SAST flags `th:utext` for trusted constant content | Possible false positive; needs evidence |
| ZAP fails to reach route due to login error | Scan incomplete |
| CSP blocks script while `innerHTML` still takes input | Root cause unfixed |

### Task 6 — Finding Closure Report

Record case ID, method/route, source and sink, output context, validation contract, expected/actual, tested artifact, code change, SAST/DAST results, and status. If evidence contains tokens/PII, share only minimized versions and restricted references.

### Self-Check Questions

1. **Does max-length validation replace HTML escaping?** No; they protect two distinct boundaries.
2. **Must `<3` be stripped from comments to prevent XSS?** Not by default; encode at display time.
3. **How do `th:text` and `th:utext` differ?** Text escaping versus unescaped markup.
4. **If an HTML attribute is escaped, is `href` always safe?** No; scheme/origin must be validated.
5. **Does JSON containing `<em>` automatically create XSS?** No; inspect the client output sink.
6. **Can we keep raw HTML injection if CSP is enabled?** No; CSP is defense in depth only.
7. **Is replacing input with HTML entities before saving always good?** No; causes double encoding and breaks other contexts.
8. **Does restricting SQL characters replace prepared statements?** No; parameter binding is required.
9. **If the frontend rejects invalid input, is the API safe?** No; backend validation is still mandatory.
10. **Does Semgrep matching `innerHTML` prove XSS?** Not automatically; inspect source and runtime context.
11. **Does ZAP returning 0 alerts prove a fix is complete?** Not if branches and coverage are missing.
12. **Does fixing the main page cover validation error templates?** Not automatically; test them separately.
13. **Does a request returning `400` guarantee the database wasn't modified?** No; verify side effects on write paths.
14. **When is a finding marked `FIXED`?** When the root cause is fixed and regressions pass on the deployed artifact.

## 23. Checklist Before Confirming Remediation

- [ ] Inventory exists for untrusted data sources, decode/normalize points, schemas, and sinks.
- [ ] Parsing, canonicalization, input validation, output encoding, and HTML sanitization are clearly distinguished.
- [ ] Validation is enforced server-side by type/size/format/business rules, not frontend only.
- [ ] Valid/invalid/boundary cases exist; legitimate free-form data is not needlessly rejected.
- [ ] Unicode, URL decoding, duplicate query/JSON keys, and ambiguous forms are handled per contract.
- [ ] DTO/field allowlists prevent mass assignment; object authorization is evaluated separately.
- [ ] HTML text uses auto-escaping/text APIs, never raw concatenation.
- [ ] HTML attributes are always quoted/encoded; input never enters tag/attribute names or `on*` handlers.
- [ ] URLs use scheme/origin allowlists and attribute encoding; never trust input solely for valid syntax.
- [ ] JavaScript does not construct code from input; DOM uses `textContent`/safe APIs for text.
- [ ] JSON uses standard serializers and proper Content-Type; client does not put raw response fields into `innerHTML`.
- [ ] CSS never receives raw rules; rich HTML has a trusted sanitizer, allowlist policy, and regressions.
- [ ] SQL uses parameter binding and identifier allowlists; HTML escaping is never confused with SQLi defense.
- [ ] Error handlers do not reflect raw input, credentials, stack traces, or PII in unsafe contexts.
- [ ] Both responses and DOM are checked, covering happy paths, error paths, and locales/SPA/SSR where relevant.
- [ ] Tests run safely on staging with fixtures, proper auth, and no unplanned side effects.
- [ ] Semgrep/CodeQL triaged by real source-to-sink paths; heuristic warnings are not auto-confirmed.
- [ ] ZAP has evidence reaching the actual sink; scan errors are not counted as zero findings.
- [ ] Findings re-evaluated against code changes, artifacts, expected/actual, and regression tests.
- [ ] CI/CD gates verify scanner health, contract tests, browser assertions, and time-bound exceptions.
- [ ] Reports are data-minimized; no raw tokens, cookies, PII, or uncontrolled HARs attached.

**Conclusion:** **Input validation** and **context-appropriate output encoding** are complementary control layers, not two names for the same technique. Validation ensures data conforms to schemas and business rules; encoding and safe DOM APIs ensure data renders as data rather than being interpreted as control syntax by HTML, JavaScript, URL, or CSS parsers. SQL requires **parameterization**, rich HTML requires **allowlist-based sanitization**, and authorization must bind to the real actor and object. When fixing flaws, DevSecOps teams must cross-check **Semgrep/CodeQL with ZAP, API tests, and browser checks on safe fixtures**, verify on new artifacts, and maintain regression quality gates in CI/CD—rather than merely watching remaining alert counts.
