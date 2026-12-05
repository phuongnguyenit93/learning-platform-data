# Parameter Name, Parameter Value, and Validity Constraints

## 1. Why does Spring Security's firewall also inspect request parameters?

In the **Servlet Firewall** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, we are examining the defense layers for an HTTP request before it reaches the controller: `HttpFirewall`, CSRF, CORS, authentication, authorization, and session protection. Layers like security headers, CSP, and HSTS protect on the response/browser side, yet cannot replace proper handling of client input.

A request can carry parameters via the query string or form content:

```http
GET /api/search?q=spring&tag=security&tag=servlet HTTP/1.1
Host: app.example.test
Accept: application/json
```

Or:

```http
POST /account/preferences HTTP/1.1
Host: app.example.test
Content-Type: application/x-www-form-urlencoded
Cookie: JSESSIONID=example

theme=dark&language=en
```

`q`, `tag`, `theme`, and `language` are **parameter names**. `spring`, `security`, `servlet`, `dark`, and `en` are **parameter values**. Both data categories are client-controlled and require appropriate checks.

On the Servlet stack, `StrictHttpFirewall` provides these APIs:

- `setAllowedParameterNames(Predicate<String>)`.
- `setAllowedParameterValues(Predicate<String>)`.

**The most important point of this lesson:** by default, `StrictHttpFirewall` **rejects parameter names containing ISO control characters or unassigned Unicode characters**, yet **permits all parameter values at the default predicate level**. This is not a misconfiguration; the firewall is not designed to replace per-parameter business validation. A string value passing the firewall can still hold domain-invalid data, an overly long string, or an ID the user is unauthorized to access.

This lesson focuses on distinguishing **firewall-level validity constraints**, **how Servlet parses parameters**, **data validation at the controller/service**, and **authorization on the selected resource**.

### Learning Outcomes

After this lesson, the learner can:

1. Distinguish parameter names/values from path variables, request headers, JSON bodies, and multipart files.
2. Explain `StrictHttpFirewall`'s default `ALLOWED_PARAMETER_NAMES` and `ALLOWED_PARAMETER_VALUES`.
3. Analyze when checks occur upon calling `getParameter`, `getParameterValues`, `getParameterNames`, and `getParameterMap`.
4. Understand form encoding, percent decoding, the `+` character, duplicate keys, and multi-value parameters.
5. Configure `setAllowedParameterNames` and `setAllowedParameterValues` without breaking valid forms/logins/CSRF.
6. Distinguish firewall-accepted characters from schema-valid data or authorized data.
7. Write unit tests, MockMvc tests, and end-to-end checks aligned with Servlet container/proxy boundaries.
8. Diagnose errors caused by parsers, firewall, data binding, CSRF, authentication, or authorization.
9. Compare with Reactive/WebFlux mechanisms without misusing Servlet APIs.

## 2. HTTP request parameters are not everything inside a request

The word "parameter" in web apps is sometimes used loosely, yet `HttpServletRequest.getParameter...` has a specific scope.

| Data source | Example | Typical API | Goes through Servlet parameter API by default? |
| --- | --- | --- | --- |
| Query string | `?q=java&page=2` | `getParameter("q")`, `@RequestParam` | Yes in ordinary Servlet cases. |
| Form body | `theme=dark&lang=en`, content type `application/x-www-form-urlencoded` | `getParameter("theme")`, `@ModelAttribute` | Yes per Servlet/form parsing rules. |
| Multipart form fields | A `description` text field in `multipart/form-data` | Multipart resolver, `@RequestParam` | Depends on Servlet multipart configuration and framework integration. |
| Multipart file | Binary file in a form | `Part`, `MultipartFile` | File bytes are not a String value of a parameter predicate. |
| JSON request body | `{"name":"Alice"}` | `@RequestBody` / JSON deserializer | **No**; a JSON field `name` does not make it a Servlet parameter. |
| Path variable | `/users/42` | `@PathVariable("id")` | **No**; handled by URI/path matching. |
| Matrix variable | `/cars;color=red` | `@MatrixVariable` | Not identical to form/query parameters. |
| Request header | `X-Request-Id: abc` | `getHeader`, `@RequestHeader` | No; governed by header-name/value predicates. |
| Cookie | `Cookie: sid=abc` | `getCookies()`, session API | Not identical to Servlet form/query parameters. |
| Server attribute | `request.setAttribute("role", ...)` | `getAttribute` | No; attributes are not client parameters. |

Consequently, `setAllowedParameterValues` **is not a scanner for the entire request body**. In particular, it cannot validate JSON schemas, virus-scan uploaded files, or verify JWTs.

### 2.1. Query string and form body can be combined

Suppose a client sends:

```http
POST /api/search?q=java HTTP/1.1
Content-Type: application/x-www-form-urlencoded

q=spring&tag=security
```

Servlet parameter APIs may return **multiple values** under the same name `q`. Ordering and parsing limits depend on Servlet rules and request configuration; never build security logic assuming "query always overrides body" or vice versa unless explicitly specified.

**When a sensitive field should appear only once**, clearly define its source, data type, and duplicate-handling policy. Do not just call `getParameter("q")` assuming the request holds exactly one value.

### 2.2. Raw query string differs from decoded parameter values

`getQueryString()` returns the query portion provided by the Servlet container; `getParameter("q")` returns the value processed per parameter-decoding rules.

Example:

```text
Raw query:  q=hello%20world&tag=red%2Bblue
Parameter:  q = "hello world"
Parameter:  tag = "red+blue"
```

Never mix raw query strings and decoded parameter values when verifying signatures or granting permissions unless your protocol specifies the canonical representation.

### 2.3. Form encoding and the `+` sign

In `application/x-www-form-urlencoded`, `+` typically represents a space:

```text
q=hello+world     -> "hello world"
q=hello%2Bworld   -> "hello+world"
```

In URI paths generally, `+` does not automatically share those exact semantics. Thus applying `java.net.URLDecoder` to an **entire URI path** is not the right way to determine routes or permissions.

**Rule:** let the Servlet/MVC parser decode request parameters under a clear contract; never decode repeatedly after validating or authorizing a resource.

## 3. StrictHttpFirewall defaults: names constrained, values unconstrained by predicate

Current Spring Security source/Javadoc describe the primary default predicates:

```java
public static final Predicate<String> ALLOWED_PARAMETER_NAMES = ...;

public static final Predicate<String> ALLOWED_PARAMETER_VALUES =
    value -> true;
```

This is a **logical illustration**, not a full source copy. Specifically:

| Component | `StrictHttpFirewall` default policy | What must not be inferred |
| --- | --- | --- |
| `ALLOWED_PARAMETER_NAMES` | Allows assigned Unicode characters that are not ISO control characters per the common predicate. | Not an "alphanumeric-only names" rule, nor does it confirm a name has business meaning. |
| `ALLOWED_PARAMETER_VALUES` | `value -> true` — **allows all values at the predicate level**. | Does not mean values are safe for SQL, HTML, filesystems, redirects, or authorization. |
| `ALLOWED_HEADER_NAMES` | Checks header name characters via its own default predicate. | Does not replace the container's RFC HTTP token parser. |
| `ALLOWED_HEADER_VALUES` | Generally rejects control/unassigned code points (with HTAB details per version). | Must not be confused with the permissive default for **parameter values**. |

**Difference to remember:** header values and parameter values **do not share the same default rule**. Parameter values may contain newlines, control characters, or Unicode content valid or invalid for a field depending on context; the application must validate parsed data itself.

### 3.1. Why does the default for values return `true`?

A form/query value can be:

- Multi-line text in a textarea.
- Unicode, punctuation, spaces, and special characters.
- A user-entered filter/search query.
- A CSRF token with its own encoding.
- An OAuth `state` or `redirect_uri` field.
- Data signed/encoded differently across systems.

A global rule banning all control characters across **all** parameter values would break valid inputs like textareas containing line breaks. Spring Security lets you customize if a genuine global policy exists, yet leaves field-specific constraints to business validation by default.

### 3.2. Default name predicate is not a project field allowlist

`ALLOWED_PARAMETER_NAMES` does not list `q`, `page`, `username`, or `_csrf`. It is a **character predicate**, not a registry of valid field names for every endpoint.

This matters for login, OAuth/OIDC, CSRF forms, libraries, and configuration-generated fields. Never replace the default with a narrow allowlist of three arbitrary names when an application serves diverse controllers or protocols.

### 3.3. Predicates do not replace the Servlet parser

Even when a Java String `name` or `value` passes a predicate:

- The query/form may already be rejected by the parser for invalid encoding/syntax.
- The container may cap the maximum number of request parameters.
- The reverse proxy may cap URI length/body size.
- MVC conversion can fail turning `page=abc` into an `int`.
- Bean Validation can reject strings outside bounds.
- Authorization can deny access to the resource referenced by `id`.

Hence a request passing the firewall **does not mean it passed data validation**.

## 4. When does parameter checking happen?

`StrictHttpFirewall` is applied by `FilterChainProxy` before selecting `SecurityFilterChain`. For parameters, however, the implementation uses a `FirewalledRequest` wrapper and **runs checks when code accesses Servlet parameter APIs**.

```mermaid
flowchart TD
    A["HTTP request via proxy/container"] --> B["HttpServletRequest"]
    B --> C["FilterChainProxy → StrictHttpFirewall"]
    C --> D{"Method/path/host accepted?"}
    D -->|No| R["RequestRejectedException"]
    D -->|Yes| E["FirewalledRequest"]
    E --> F["SecurityFilterChain matcher"]
    F --> G["Security filters: CORS/CSRF/auth/authorization"]
    G --> H["MVC argument binding / controller"]
    F --> P{"Does code access parameter?"}
    G --> P
    H --> P
    P -->|Yes| I["getParameter* → name/value predicates"]
    I -->|Invalid| R
    I -->|Valid| J["Type conversion + business validation"]
    P -->|No| K["Do not conclude all params were checked"]
    J --> L["Resource authorization and handling"]
```

The diagram highlights **lazy checking**; it does not claim every filter/controller execution always follows a single simple branch, because CSRF and authentication filters can also invoke `getParameter` before the controller.

### 4.1. Behavior of the four getter groups

In modern `StrictHttpFirewall` source, the wrapper implements:

| API on `FirewalledRequest` | Check performed |
| --- | --- |
| `getParameter(name)` | Checks the **requested name** (if non-null), retrieves one value, and checks that value if present. |
| `getParameterValues(name)` | Checks the requested name; checks **all values** in the returned array if present. |
| `getParameterNames()` | Returns an Enumeration; **each name is checked when `nextElement()` is called**. |
| `getParameterMap()` | Obtains the map and **iterates all entries and all values** to check before returning the map. |
| `getQueryString()` | Returns the query string via Servlet API; **does not replace `getParameter*` predicates**. |
| `getInputStream()` / `getReader()` | Reads raw body per Servlet semantics; **does not trigger value predicates for JSON bodies**. |

Design invariant: **successfully creating `FirewalledRequest` does not prove every parameter name/value was checked**. No getter may have been called along that request path yet.

### 4.2. Why does `getParameterMap()` differ from `getParameter("q")`?

`getParameter("q")` normally fetches **one value**, while `getParameterMap()` scans all names/values supplied by the Servlet parser.

If a request contains:

```text
q=java
q=spring
```

and the application defines a custom value predicate to reject certain values, calling `getParameter("q")` does not prove all duplicate-name values passed the predicate. `getParameterValues("q")` or `getParameterMap()` checks the full corresponding set.

This matters especially when different layers pick the **first value**, **last value**, or **merge multiple values** inconsistently.

### 4.3. Checks can trigger inside security filters

`CsrfFilter` can read the CSRF token from a request parameter; form-based authentication can read `username`/`password`; custom request matchers can also call `getParameter`.

In those cases, `RequestRejectedException` can occur **before the MVC controller runs**, yet still **after the wrapper was created**. Do not automatically blame every `RequestRejectedException` on URL normalization; inspect the cause and which getter ran.

### 4.4. If parameters are never read, no exception may fire

Suppose a controller returns a static response without calling `getParameter*`, and security filters do not touch those parameters either. An invalid parameter name might never be checked by the wrapper on that code path, although the HTTP parser could reject earlier.

Therefore, **never use `StrictHttpFirewall` as a substitute for full input validation**. Whenever an endpoint relies on parameters, the controller/service must parse, validate, and authorize the exact data it uses.

## 5. Parameter names: which characters pass by default?

In many modern Spring Security Servlet releases, the default `ALLOWED_PARAMETER_NAMES` corresponds to a pattern over Java Unicode character classes rejecting **ISO control** and **unassigned characters**.

Conceptual examples:

| Parameter name | Default predicate assessment | What to watch |
| --- | --- | --- |
| `q`, `page`, `orderId` | Ordinary characters accepted. | Application still must know whether the name is meaningful. |
| `_csrf`, `redirect_uri` | Characters typically accepted. | Global allowlists must not be so narrow as to break protocols. |
| `tags[]` | Characters may pass character predicate. | MVC/data binding handles array/list syntax per framework rules. |
| `user.name` | Period is not an ISO control char. | Data binder may interpret nested property; needs mass-assignment protection. |
| `user[0]` | Brackets can pass predicate. | Binder needs bounds on indices/allowed fields. |
| `tên` | Assigned Unicode can pass predicate. | Does not mean every API accepts Unicode field names. |
| Name with `\n` or `\u0000` | Default predicate typically rejects **when name is read**. | HTTP parser and parameter decoding may also block earlier. |
| Name with unassigned Unicode code point | Default predicate typically rejects. | Outcome depends on Java/version Unicode tables. |
| Empty name | Character predicate does not ensure meaningfulness. | Check endpoint schema; do not assume all empty names are rejected by firewall. |

**Do not read this table as guaranteed HTTP client statuses across every container.** Servlet parameter parsing and encoding occur before `FirewalledRequest` checks names.

### 5.1. A character-valid name can still be invalid for the API

Suppose a search endpoint accepts only `q`, `page`, and `size`, yet a request also sends `admin=true`. The name `admin` uses ordinary characters so the firewall accepts it. That is no reason to grant admin privileges.

The application may reject unknown fields, ignore them per contract, or record a validation error. Whichever approach is chosen, specify it **at the endpoint level**, not via a system-wide allowlist when endpoints have diverse fields.

### 5.2. Do not blindly lowercase all parameter names

Unlike HTTP header field names, **form/query parameter names usually carry application-defined semantics** and can be **case-sensitive**.

`userId` and `userid` are not necessarily the same name. If a gateway alters casing while the backend does not, a query key can be misread. Never canonicalize parameter names after validation and use the altered name for authorization.

### 5.3. Unicode and normalization of parameter names

Two Unicode strings can look identical yet have different code points. The default predicate primarily checks **assigned/control**, without computing canonical identities across field names.

For critical field names, publish an explicit ASCII name set in the API schema, use standard parsers/binders, and avoid ad-hoc Unicode normalization between security checks and business logic.

## 6. Parameter values: what does allowing all values by default mean?

The default `ALLOWED_PARAMETER_VALUES` is a predicate **always returning true**. Thus a String value produced by the Servlet parser **is not rejected by `StrictHttpFirewall` solely for containing line breaks, spaces, or punctuation**, unless you configure a custom predicate.

Example valid value for a textarea:

```text
message=Hello%0AWorld
```

After form/query decoding, `getParameter("message")` can return a string containing LF. Default `StrictHttpFirewall` does not treat that as a reason to reject a parameter value.

**However, "allowed by the firewall" does not mean:**

- The value is short enough to store in the database.
- The value fits data types or business rules.
- The value is safe to pass directly into HTML/SQL/commands/filepaths.
- The user has permission to access the referenced ID, tenant, or file.
- A client-suggested redirect URL is trusted.
- The content is safe against XSS, SSRF, path traversal, or injection.

### 6.1. Proper per-field validation

| Parameter | Business checks to consider |
| --- | --- |
| `page` | Positive or non-negative integer with maximum bound. |
| `size` | Integer within pagination limits, protecting server resources. |
| `q` | Length, Unicode policy, search handling, and output encoding. |
| `email` | Acceptable format, real domain/verification checks. |
| `returnUrl` | Redirect target allowlist or safe relative URL. |
| `tenantId` | ID schema and user/tenant authorization. |
| `fileId` | Opaque ID, ownership, storage mapping, and safe resolution. |
| `sort` | Enum/allowlist of sortable fields; never inject raw SQL. |
| `role` | Never accept privilege elevation from client input. |
| `_csrf` | Verified by CSRF token repository/handler, not just character predicates. |

### 6.2. XSS and output encoding

If a value is `<script>...`, the default parameter-value predicate **is not designed as an HTML sanitizer**. When rendering data, use a template engine that escapes contextually, avoiding concatenating raw input into HTML/JavaScript/attributes without proper encoding.

Never treat a global "ban every `<` character" rule as an XSS solution: textareas, technical docs, or code inputs may need `<`, and XSS depends on **output context**.

### 6.3. SQL injection and command injection

`StrictHttpFirewall` does not replace prepared statements/parameterized queries, query builders, command-execution policies, or data-access-layer validation.

Flawed mindset example:

```java
// ANTI-PATTERN: never concatenate parameter strings directly into SQL.
String sql = "SELECT * FROM products WHERE name = '" + q + "'";
```

Use parameter binding in JDBC/JPA instead. If `sort` selects a column name, use a server-side field-name allowlist instead of concatenating a client-controlled `ORDER BY` value directly.

### 6.4. A value with newlines differs from CRLF in an HTTP header

An HTTP header value containing CR/LF can violate protocol grammar. Meanwhile, a **form textarea body** is legitimately allowed to hold newlines per the field's contract. That is one reason `ALLOWED_HEADER_VALUES` and `ALLOWED_PARAMETER_VALUES` **do not share the same default**.

## 7. Percent-encoding, query parsers, and cross-layer differences

An HTTP request:

```http
GET /api/search?q=a%26b&tag=red%2Bblue HTTP/1.1
Host: app.example.test
```

can be decoded to:

```text
q   = "a&b"
tag = "red+blue"
```

If an application parses raw queries by splitting on `&` **after decoding the entire string**, it can alter the count of parameter keys and values. For instance, `%26` in `a%26b` decoded into `a&b` before splitting gets mistaken for a new delimiter.

### 7.1. Do not hand-roll a query parser with `split("&")`

Anti-pattern:

```java
// Do not use as a safe query parser.
String decoded = java.net.URLDecoder.decode(
    request.getQueryString(), java.nio.charset.StandardCharsets.UTF_8);

String[] pieces = decoded.split("&");
```

This ordering turns `%26` into `&` before splitting components, changing the meaning of client data. Use Servlet parameter APIs or context-appropriate framework URI parsers; if signing/canonicalizing queries for a specific protocol, follow that protocol's spec.

### 7.2. Multi-layer encoding

`%2526` after one decode becomes `%26`, and after another decode becomes `&`. One security layer validating on one representation while a handler decodes again creates a parser mismatch.

Never write loops that "decode until no `%` remains". Establish explicit decoding rules and **authorize on resource identity after consistent parsing**.

### 7.3. Charset affects decoded names/values

For non-ASCII parameters, UTF-8 encoding, request character encoding, and parser support all matter. An environment with a different request encoding can yield different Strings from identical HTTP wire bytes.

When investigating:

- Check client percent-encoding and `Content-Type` charset if applicable.
- Check Servlet container/form request decoding settings.
- Check framework character encoding filters and processing order.
- Test Unicode names/values on a real HTTP server.
- Never assume a String decoded accurately just because it passed `ALLOWED_PARAMETER_NAMES`.

## 8. Duplicate parameters and HTTP Parameter Pollution

**HTTP Parameter Pollution (HPP)** refers to scenarios where a request supplies **multiple values or multiple sources for the same parameter name**, while layers select/combine them differently.

Example:

```http
GET /api/orders?orderId=42&orderId=99 HTTP/1.1
Host: app.example.test
```

One code path calls `getParameter("orderId")`, another calls `getParameterValues("orderId")`, a gateway picks the last value, or a validation layer inspects only the first value. If authorization checks ID 42 while the downstream handler acts on 99, the risk becomes severe.

**Not every duplicate parameter is an attack.** `tag=red&tag=blue` is a legitimate multi-value filter when specified by the API. The danger lies in **semantic inconsistency**.

### 8.1. Defining single-valued vs. multi-valued fields

| Field | Recommended contract | Behavior on duplicate names |
| --- | --- | --- |
| `orderId` | Exactly one ID | Reject requests with multiple values. |
| `tenantId` | Exactly one tenant/clear trusted source | Reject duplicates and authorize selected tenant. |
| `page` | One integer | Reject duplicates/malformed values. |
| `tag` | List of 0..N tags | Allow multiple values; validate each tag and total count. |
| `sort` | One enum or list with dedicated grammar | Follow schema; never silently pick first/last. |
| `_csrf` | Token per `CsrfTokenRequestHandler`/repository | Never arbitrarily pick one token to skip checks. |

### 8.2. What do Servlet APIs return?

```java
String first = request.getParameter("tag");
String[] all = request.getParameterValues("tag");
Map<String, String[]> parameters = request.getParameterMap();
```

- `getParameter` usually suits single-valued fields **after confirming no duplicates exist**, or when the endpoint explicitly specifies selecting one value by contract.
- `getParameterValues` suits multi-valued fields, letting you inspect every element.
- `getParameterMap` provides comprehensive access yet needs caps on key count, value count, and field-specific validation.
- `getParameterNames` returns an Enumeration of names; you must iterate to list them.

### 8.3. Do not use `getParameter("id")` for both validation and authorization

Code like:

```java
// Error-prone if the route allows multiple values for the same name.
String checkedId = request.getParameter("orderId");

if (accessPolicy.canRead(authentication, checkedId)) {
    // Another component may pick a value from a different source.
}
```

should be replaced with **parse once → reject out-of-contract duplicates → resolve canonical resource → check permissions → operate on that exact resource**. Never let DAOs/storage independently pick another ID from the same request.

## 9. Constraining parameter count and size

By default, the parameter-value predicate imposes no length limit. Yet a request with thousands of keys or huge values can still exhaust server resources.

Important limits:

- URI and query string length at gateway/container.
- Total bytes of `application/x-www-form-urlencoded` body.
- Maximum number of form/query parameters.
- Size of each value or total decoded value lengths.
- Number of items in a list parameter.
- Depth/index bounds when using data binding/nested properties.
- Timeouts, memory, and request-body limits.
- Dedicated file upload limits for multipart requests.

### 9.1. Why do String-length predicates not replace byte limits?

`setAllowedParameterValues` receives a Java `String`. `value.length()` counts UTF-16 code units, **not** wire HTTP request bytes. A Unicode value can have very different character length and byte length.

Enforce request size/count limits at the HTTP server, proxy, and Servlet form parser, then enforce **per-field semantic limits** at the controller/service. Never rely on a single predicate as your sole defense against resource exhaustion.

### 9.2. Framework data binding and indexed property names

A form containing names like:

```text
items[0].name
items[1].name
profile.address.city
```

may be character-valid yet trigger **nested/indexed data binding**. Use DTOs with explicit fields, cap element counts, and configure allowed fields when mass assignment is a risk.

A character predicate cannot decide whether a user is permitted to modify `isAdmin`, `ownerId`, or `price` in a DTO. Those fields must be governed by contracts, DTO/server-owned fields, and authorization.

## 10. Configuring `setAllowedParameterNames` safely

In most applications, keeping the default is the most sensible choice. When a genuine **system-wide** requirement exists, compose additional predicates onto the default.

### 10.1. Example limiting parameter name length

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.web.firewall.StrictHttpFirewall;

@Configuration
class ParameterNameFirewallConfig {

    @Bean
    StrictHttpFirewall httpFirewall() {
        StrictHttpFirewall firewall = new StrictHttpFirewall();

        firewall.setAllowedParameterNames(
            StrictHttpFirewall.ALLOWED_PARAMETER_NAMES.and(
                name -> name.length() <= 128));

        return firewall;
    }
}
```

The snippet above is a **constraint-tightening example**, not a mandatory default:

- The default predicate still rejects control/unassigned Unicode.
- Adds a **128 UTF-16 code-unit** limit on parsed names.
- Some frameworks generate long or indexed/nested field names; test compatibility.
- Parameter values **keep their existing policy**.
- The HTTP server/proxy still requires request size/count limits.

Current Javadoc exposes `ALLOWED_PARAMETER_NAMES`. If a project uses an older version without that public constant, verify the running API and prefer keeping defaults over writing a brittle custom Unicode parser.

### 10.2. Why not allow only a few fixed names at the firewall?

Anti-pattern:

```java
// EASILY BREAKS APPS with multiple endpoints/forms/protocols.
firewall.setAllowedParameterNames(name ->
    name.equals("q") || name.equals("page"));
```

This rule can reject `username`, `password`, `_csrf`, `state`, `code`, `redirect_uri`, `tag`, and other valid fields whenever Servlet parameter APIs read them.

If one endpoint supports only `q` and `page`, validate allowed fields **at that endpoint**, not via a global firewall name allowlist across the whole app.

### 10.3. The predicate receives *name*, not the full request

`setAllowedParameterNames(Predicate<String>)` receives no HTTP method, URL, principal, or controller name. It lacks context to directly express rules like "only `/api/search` may use key `q`".

Do not try to cram endpoint authorization into a contextless predicate using static/thread-local variables or shared mutable state. Route-specific policies belong in `SecurityFilterChain`/controllers/services with explicit tests.

## 11. Configuring `setAllowedParameterValues`: understanding global risks

Default is:

```java
StrictHttpFirewall firewall = new StrictHttpFirewall();

// By default parameter values are allowed at the predicate level.
// No setter call needed unless there is a global policy.
```

If an organization requires capping **the length of every value** and has confirmed every endpoint fits within that cap:

```java
firewall.setAllowedParameterValues(
    StrictHttpFirewall.ALLOWED_PARAMETER_VALUES.and(
        value -> value != null && value.length() <= 8_192));
```

This is an **illustrative pattern**. Default `ALLOWED_PARAMETER_VALUES` simply returns true, so the composed condition is what enforces length. 8,192 is not recommended universally; long text, SAML/OAuth parameters, tokens, or large forms can exceed it.

### 11.1. Global value predicates do not know the field name

`Predicate<String>` sees only **one value**, without knowing whether it is:

- `page`, expected to be numeric.
- `q`, allowing punctuation.
- `message`, allowing multiple lines.
- `tenantId`, requiring access permissions.
- `_csrf`, verified by the CSRF token handler.
- `redirect_uri`, needing URL validation.

Hence the following examples are anti-patterns:

```java
// Do not force every form field to be "digits only".
firewall.setAllowedParameterValues(v -> v.matches("[0-9]+"));

// Do not ban spaces/newlines across all parameter values.
firewall.setAllowedParameterValues(
    v -> !v.contains(" ") && !v.contains("\n"));
```

An app letting users enter addresses or notes cannot function under such policies. Give each field schema-appropriate validation rather than turning the firewall into a global business validator.

### 11.2. Do not take default `true` as proof of safety

Because the default value predicate allows any value, tests must still confirm that the controller/service:

- Converts `page`/`size` to proper types.
- Blocks unknown sort fields.
- Caps list sizes.
- Rejects invalid redirect targets.
- Verifies resource ownership.
- Escapes output to prevent XSS.
- Uses parameterized queries to prevent SQL injection.
- Enforces CSRF/authentication/authorization properly per request.

The right defense model is **defense in depth**, not "anything passing the firewall is clean".

## 12. An illustrative search API: parsing and validating by contract

Below is a Spring MVC Servlet example using `@RequestParam` and `MultiValueMap`. It does **not** customize firewall values because validation lives at the endpoint itself.

```java
import java.util.List;
import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.util.MultiValueMap;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
class SearchController {

    @GetMapping("/api/search")
    Map<String, Object> search(
            @RequestParam MultiValueMap<String, String> params) {

        // Accept only keys published for this endpoint.
        for (String key : params.keySet()) {
            if (!List.of("q", "tag").contains(key)) {
                throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Unknown parameter");
            }
        }

        List<String> qValues = params.getOrDefault("q", List.of());
        if (qValues.size() > 1) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "q must be single-valued");
        }

        String q = qValues.isEmpty() ? "" : qValues.get(0);
        if (q == null || q.codePointCount(0, q.length()) > 100) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "q is too long");
        }

        List<String> tags = params.getOrDefault("tag", List.of());
        if (tags.size() > 10 ||
                tags.stream().anyMatch(tag ->
                    tag == null || tag.isBlank() || tag.length() > 30)) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid tags");
        }

        // Demo returns metadata only; business services must
        // validate and authorize resources when accessing real data.
        return Map.of(
            "query", q,
            "tagCount", tags.size());
    }
}
```

This example intentionally demonstrates validating **endpoint-allowed names** and **multi-value semantics**. `MultiValueMap` holds framework-bound values from the request; it is not a hand-rolled query-string parser.

**Illustrative limits:** the method does not implement actual search, Unicode normalization, rate limits, pagination, or private-data access control. For endpoints accepting form POSTs or JSON bodies, design corresponding DTOs/schemas.

### 12.1. Why not use `@RequestParam String q` for every scenario?

A simple endpoint can certainly declare:

```java
@GetMapping("/api/search-simple")
String simple(@RequestParam("q") String q) {
    return q;
}
```

However, if policy requires `q` to appear **only once**, that signature does not verify the absence of duplicates. In real code, you must also govern response encoding and avoid reflecting sensitive data. For sensitive fields, explicitly verify the value count before picking one value.

### 12.2. Object-level authorization requires separate checks

Example:

```text
GET /api/reports?reportId=42&tenantId=other
```

Even when both names have valid characters and values match expected formats, the user may still **lack permission** to view report `42`. The service must fetch the record by validated ID and verify principal/tenant ownership before returning data.

Never treat `tenantId=admin`, `role=OWNER`, or `isAdmin=true` in a request parameter as proof of client privileges.

## 13. Form login, CSRF, OAuth, and "special" fields

A web app may rely on parameters read by framework components beyond your own controllers.

### 13.1. Form login

Spring Security form login typically uses parameter names `username` and `password` (customizable). If a global firewall allows only `q`/`page`, login will throw `RequestRejectedException` when the authentication filter reads the form.

Character-valid names **do not authenticate** accounts. Passwords must go through authentication providers/encoders and TLS; never log credentials when debugging parameter rejections.

### 13.2. CSRF token parameter `_csrf`

Example form submission:

```http
POST /account/preferences HTTP/1.1
Content-Type: application/x-www-form-urlencoded

theme=dark&_csrf=example-token
```

CSRF protection may read the token from a form parameter or header depending on configuration. Default `StrictHttpFirewall` accepts `_csrf` as a name and any value at the predicate level, **yet `CsrfFilter` still verifies that the token is valid and bound to the request/session**.

Thus a `403` on POST can stem from a missing/invalid CSRF token, not firewall parameter name/value rules.

### 13.3. OAuth/OIDC protocol parameters

Flows using `state`, `code`, `client_id`, `redirect_uri`, `scope`, or other fields carry dedicated semantics. An overly narrow global parameter whitelist can break the protocol.

`redirect_uri` cannot be treated as a trusted URL merely because its String value passed a predicate. Client registration, exact redirect URI matching, state/nonce verification, and PKCE when applicable are separate mechanisms.

### 13.4. Method override parameter `_method`

Some apps support form POSTs with `_method=PUT` or `_method=DELETE` via a dedicated filter. Ordering of the method-override filter relative to Spring Security affects the effective method seen by CSRF/authorization/handlers.

When using this mechanism, test the method before/after the wrapper and ensure clients cannot switch to a higher-privilege method after security makes its decision. `StrictHttpFirewall`'s parameter-name predicate alone does not prevent method spoofing.

## 14. Multipart, JSON, and scope limits of the parameter firewall

### 14.1. Multipart form text fields

`multipart/form-data` can contain both files and text fields. Depending on Servlet multipart configuration and Spring MVC `MultipartResolver`, text fields may enter parameter binding; file contents are not inspected by a parameter-value `Predicate<String>`.

Example controller:

```java
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

@RestController
class UploadController {

    @PostMapping("/api/upload")
    String upload(
            @RequestParam("category") String category,
            @RequestParam("file") MultipartFile file) {

        // Illustrates binding only; production requires:
        // auth, CSRF (if session), file limits, type checks,
        // safe storage names, and content scanning when appropriate.
        return "received";
    }
}
```

Never assume `setAllowedParameterValues` scans viruses, validates filenames, or checks file bytes or MIME types. Those are distinct business/infrastructure steps.

### 14.2. JSON request body

`@RequestBody` uses JSON deserialization:

```java
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

record CreateOrderRequest(String itemId, int quantity) {}

@RestController
class OrderController {

    @PostMapping("/api/orders")
    String create(@RequestBody CreateOrderRequest body) {
        return "accepted";
    }
}
```

JSON keys `itemId`/`quantity` **do not go through `getParameterNames()`**. You still need DTO/Bean Validation, quantity bounds, item/resource authorization, and CSRF if required by the authentication model.

This snippet only illustrates the parsing boundary, not a complete secure order-creation endpoint.

### 14.3. Form parameter parsing can consume the request body

In Servlet, calling `getParameterMap()` can trigger form body parsing. If an earlier filter reads raw `getInputStream()` or other code consumes the stream incompatibly, parameter parsing may change or fail.

Do not add a "scan all parameters" filter without accounting for ordering, HTTP methods, content types, request sizes, and multipart compatibility. Only test getters along code paths that genuinely need them.

## 15. Spring Security Servlet configuration: keep defaults when possible

In most cases, there is no need to define a custom firewall bean just so the app can read `q` or `page`. Spring Security already configures an appropriate `HttpFirewall` for Servlet requests.

If an approved global policy exists, apply it via `WebSecurityCustomizer`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.configuration.WebSecurityCustomizer;
import org.springframework.security.web.firewall.StrictHttpFirewall;

@Configuration
class CustomParameterFirewallConfiguration {

    @Bean
    WebSecurityCustomizer firewallCustomizer() {
        return web -> {
            StrictHttpFirewall firewall = new StrictHttpFirewall();

            // Illustrates a system-wide name length limit only.
            firewall.setAllowedParameterNames(
                StrictHttpFirewall.ALLOWED_PARAMETER_NAMES.and(
                    name -> name.length() <= 128));

            // Do not change the default parameter-value predicate
            // without a verified system-wide requirement.
            web.httpFirewall(firewall);
        };
    }
}
```

Do not register multiple competing firewall beans/customizers and guess which one takes effect. Verify that `FilterChainProxy` receives the policy, and keep default restrictions on URLs, HTTP methods, headers, and hosts unless changes are approved.

### 15.1. `addFilterBefore` does not replace `HttpFirewall`

A custom filter added inside `SecurityFilterChain` via `HttpSecurity.addFilterBefore(...)` runs **after chain selection**. `HttpFirewall` is applied by `FilterChainProxy` **before chain selection**.

A business-field validation filter can be useful, yet it is not an `HttpFirewall` implementation and does not replace URL/method checks at the pre-chain-matching boundary.

### 15.2. Do not use exception handling to mask a bad policy

If a custom predicate breaks login or OAuth callbacks, never catch `RequestRejectedException` and return `200` or skip request validation. Fix the predicate for its intended scope, or move **field-specific** rules into controllers/services.

### 15.3. Changing predicates has broad scope

The setters accept global predicates across all request parameters read through the wrapper, without route or principal arguments.

A seemingly small change like "only allow parameter names starting with `x_`" can break login, CSRF, form submissions, pagination, and third-party protocols. Service-wide regression tests are required.

## 16. Unit testing with `MockHttpServletRequest`: verifying default names

Examples use JUnit 5, Spring Test, and Spring Security Servlet 6.x/7.x. To avoid unrelated failures, construct mocks with valid HTTP methods and paths.

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.firewall.FirewalledRequest;
import org.springframework.security.web.firewall.RequestRejectedException;
import org.springframework.security.web.firewall.StrictHttpFirewall;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ParameterFirewallDefaultsTest {

    private final StrictHttpFirewall firewall = new StrictHttpFirewall();

    private MockHttpServletRequest request() {
        var request = new MockHttpServletRequest("GET", "/api/search");
        request.setServletPath("/api/search");
        return request;
    }

    @Test
    void ordinaryParameterNameAndValueAreAccepted() {
        var request = request();
        request.setParameter("q", "spring");

        FirewalledRequest safe =
            firewall.getFirewalledRequest(request);

        assertEquals("spring", safe.getParameter("q"));
        safe.reset();
    }

    @Test
    void rejectsControlCharacterInParameterNameWhenRead() {
        var request = request();
        request.setParameter("bad\nname", "value");

        FirewalledRequest safe =
            firewall.getFirewalledRequest(request);

        assertThrows(RequestRejectedException.class,
            () -> safe.getParameter("bad\nname"));

        safe.reset();
    }

    @Test
    void defaultValuePredicateIsNotCharacterSanitization() {
        var request = request();
        request.setParameter("message", "line1\nline2");

        FirewalledRequest safe =
            firewall.getFirewalledRequest(request);

        assertEquals("line1\nline2", safe.getParameter("message"));
        safe.reset();
    }
}
```

**Takeaway from the third test:** a newline in a **parameter value** passes default `ALLOWED_PARAMETER_VALUES`. Never copy that value into response headers/logs/HTML without appropriate encoding/validation.

**Limitation:** `MockHttpServletRequest` sets parameter Strings directly without running HTTP connector parsers or percent decoding. It proves the firewall contract for a constructed request object, not that all malformed bytes pass over the wire.

### 16.1. Test check-on-access, not just wrapper creation

This alone is insufficient:

```java
// Insufficient to confirm parameter names were inspected.
var safe = firewall.getFirewalledRequest(request);
```

For parameter validation, actually invoke the getter:

```java
assertThrows(RequestRejectedException.class,
    () -> safe.getParameter("bad\nname"));
```

If checking all names, iterate `getParameterNames()` or call `getParameterMap()` rather than assuming one getter touched every parameter.

### 16.2. Testing lazy iteration in `getParameterNames()`

```java
@Test
void enumerationChecksEachParameterName() {
    var request = request();
    request.setParameter("normal", "x");
    request.setParameter("bad\nname", "y");

    var safe = firewall.getFirewalledRequest(request);
    var names = safe.getParameterNames();

    assertThrows(RequestRejectedException.class, () -> {
        while (names.hasMoreElements()) {
            names.nextElement();
        }
    });

    safe.reset();
}
```

Names are rejected when the Enumeration yields elements; `hasMoreElements()` must not be treated as validating every name upfront. Avoid relying on enumeration ordering for determinism; assert that exhausting the enumeration hits the bad name and throws.

## 17. Unit testing custom parameter-value predicates and multi-value semantics

A custom global value predicate illustrating an 8-character string cap. **Do not ship this limit verbatim to production**; it is purely a test policy to observe the getters.

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.firewall.RequestRejectedException;
import org.springframework.security.web.firewall.StrictHttpFirewall;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ParameterValuePolicyTest {

    private StrictHttpFirewall shortValuesOnly() {
        var firewall = new StrictHttpFirewall();

        firewall.setAllowedParameterValues(
            StrictHttpFirewall.ALLOWED_PARAMETER_VALUES.and(
                value -> value != null && value.length() <= 8));

        return firewall;
    }

    private MockHttpServletRequest request() {
        var request = new MockHttpServletRequest("GET", "/api/search");
        request.setServletPath("/api/search");
        return request;
    }

    @Test
    void getParameterChecksTheReturnedValue() {
        var request = request();
        request.setParameter("q", "very-long-value");

        var safe = shortValuesOnly().getFirewalledRequest(request);

        assertThrows(RequestRejectedException.class,
            () -> safe.getParameter("q"));

        safe.reset();
    }

    @Test
    void getParameterValuesChecksEveryValue() {
        var request = request();
        request.setParameter("tag", "ok", "too-long-value");

        var safe = shortValuesOnly().getFirewalledRequest(request);

        assertThrows(RequestRejectedException.class,
            () -> safe.getParameterValues("tag"));

        safe.reset();
    }

    @Test
    void getParameterMapChecksEveryEntry() {
        var request = request();
        request.setParameter("q", "ok");
        request.setParameter("tag", "too-long-value");

        var safe = shortValuesOnly().getFirewalledRequest(request);

        assertThrows(RequestRejectedException.class,
            safe::getParameterMap);

        safe.reset();
    }

    @Test
    void anAllowedValueIsReturned() {
        var request = request();
        request.setParameter("q", "spring");

        var safe = shortValuesOnly().getFirewalledRequest(request);

        assertEquals("spring", safe.getParameter("q"));
        safe.reset();
    }
}
```

The code illustrates why **using `getParameterMap()` or `getParameterValues()` has different coverage than `getParameter()`**. Still, business validation should not depend solely on which getter ran; parse an explicit DTO/schema.

### 17.1. Why not use `value -> value.matches("[a-z]+")`?

A global predicate allowing only lowercase letters breaks:

- Passwords containing special characters.
- CSRF tokens containing `-` or `_`.
- Emails containing `@`.
- Search queries containing spaces.
- Multiline textareas.
- Signed parameters/OAuth state.
- Monetary values, dates, or JSON-in-form.

Place regexes/`@Pattern` constraints on **individual fields**, not on every parameter value across all endpoints.

### 17.2. `getParameterMap()` does not make request data immutable

The firewall iterates and checks the map at call time. Do not assume the returned Java Map or `String[]` arrays are deep-copied/immutable. For security-sensitive logic, extract validated data into application-managed DTOs/records so another component cannot mutate the container map away from what was validated.

## 18. MockMvc: testing parameter binding and input validation

Using `SearchController` from section 12 with appropriate Spring Security Servlet config.

Illustrative security chain:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SearchSecurityConfig {

    @Bean
    SecurityFilterChain securityChain(HttpSecurity http)
            throws Exception {

        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/search").permitAll()
                .anyRequest().authenticated())
            .httpBasic(Customizer.withDefaults());

        // Do not disable CSRF or response security headers.
        return http.build();
    }
}
```

### 18.1. Testing valid fields and duplicates

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class SearchParametersMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void acceptsTwoTagsAsAnExplicitMultiValueField() throws Exception {
        mvc.perform(get("/api/search")
                .param("q", "spring")
                .param("tag", "security", "servlet"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.query").value("spring"))
            .andExpect(jsonPath("$.tagCount").value(2));
    }

    @Test
    void rejectsDuplicateSingleValuedQuery() throws Exception {
        mvc.perform(get("/api/search")
                .param("q", "spring", "java"))
            .andExpect(status().isBadRequest());
    }

    @Test
    void rejectsUnknownParameter() throws Exception {
        mvc.perform(get("/api/search")
                .param("admin", "true"))
            .andExpect(status().isBadRequest());
    }

    @Test
    void rejectsOversizedTag() throws Exception {
        mvc.perform(get("/api/search")
                .param("tag",
                    "a-value-longer-than-thirty-characters-for-demo"))
            .andExpect(status().isBadRequest());
    }
}
```

These tests verify the **controller's contract**, not that the default firewall value predicate restricts content. `@AutoConfigureMockMvc`/`@SpringBootTest` follow common Spring Boot 3.x conventions; verify imports/packages if using Boot 4.x or a different test setup.

### 18.2. Testing CSRF on form POSTs independently of value predicates

Example test pattern for a form endpoint with real CSRF protection:

```java
// When the app has a real POST handler and session-based CSRF:
mvc.perform(post("/account/preferences")
        .param("theme", "dark")
        .with(user("alice").roles("USER")))
    .andExpect(status().isForbidden());

mvc.perform(post("/account/preferences")
        .param("theme", "dark")
        .with(user("alice").roles("USER"))
        .with(csrf()))
    .andExpect(status().isOk());
```

This is a **test skeleton**, not a standalone test class: it needs `post`, `user`, `csrf` imports from MockMvc/`spring-security-test` and a POST controller in the test context returning `200` when valid. If the endpoint uses bearer tokens/stateless auth or another CSRF policy, assertions must match the real threat model.

### 18.3. Do not hardcode HTTP 400 for every firewall rejection

In direct unit tests, `RequestRejectedException` is a Java exception. In MockMvc/HTTP servers, `RequestRejectedHandler` may turn it into a response per configuration, or the exception may bubble into the test harness. The Servlet parser can also return `400` before the firewall.

Separate **predicate unit tests** from **real HTTP status integration tests**; never alter framework config just to make an `isBadRequest()` assertion pass.

## 19. Testing real HTTP through a Servlet container and gateway

MockMvc does not simulate all query/form parsing, byte limits, or URI normalization of a reverse proxy/Servlet connector. For percent-encoded URLs or Unicode POST forms, run tests on a **real server**.

### 19.1. Safe query parameters on staging

```bash
# Use only environments you own or are authorized to test.
curl -sS --get -D - -o /dev/null \
  'https://staging.example.test/api/search' \
  --data-urlencode 'q=Spring Security' \
  --data-urlencode 'tag=servlet' \
  --data-urlencode 'tag=firewall'
```

Depending on your shell, use `curl.exe` on PowerShell and `-o NUL` instead of `/dev/null`. `--data-urlencode` lets the client encode query values per form semantics, avoiding manually concatenating special characters into raw URLs.

### 19.2. Form body

```bash
curl -sS -D - -o /dev/null \
  'https://staging.example.test/account/preferences' \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'theme=dark' \
  --data-urlencode 'language=en'
```

Run POST commands only on staging with a matching endpoint and authorization. An app using CSRF/sessions will require an authenticated request and valid token; do not treat a missing-CSRF failure from this command as evidence of broken form security.

### 19.3. Testing unexpected variants

For cases such as parameter names containing encoded control characters, duplicate keys, or very large form bodies, test within an authorized environment with rate/size controls. Earlier layers may reject before `StrictHttpFirewall`.

The goal is not building attack payloads, but determining:

1. What did the HTTP client send?
2. How did the gateway rewrite/cache/rate-limit?
3. Which charset did the Servlet container use to parse query/form?
4. Was `FirewalledRequest` created?
5. Which getter read the parameter?
6. Did the controller/data binder validate properly?
7. Which identity drove final resource authorization?
8. What status/headers did the client see?

### 19.4. Status codes and error origins

| Observation | Possible source | Do not conclude |
| --- | --- | --- |
| `400` from gateway | Bad query/form parse/size/encoding | Do not assume firewall by default. |
| `RequestRejectedException` on `getParameterNames` | Default/custom name predicate | Do not assume all values were checked. |
| `RequestRejectedException` on `getParameterValues` | Name or custom value predicate | Check which reason and value triggered it. |
| `400` from MVC | Type conversion/Bean Validation/contract | Not necessarily the firewall. |
| `401` | Missing/invalid authentication | Parameter syntax may be valid. |
| `403` | CSRF or authorization | Not proof the value predicate rejected it. |
| `404` | No matching route | Query may not be involved in routing. |
| `413` | Body/payload exceeds limit | Typically HTTP server/parser or app config. |
| `431` | Request headers too large | Not inherently related to form-body parameter values. |
| `502`/`503` | Gateway/upstream issue | Backend may not have handled the request. |

### 19.5. Error responses and security headers

If a request is rejected by the parser/firewall before `HeaderWriterFilter`, the HTTP error response may lack CSP, HSTS, `X-Frame-Options`, or `X-Content-Type-Options` added by the backend. When baseline headers are required on all public error responses, identify the **response-emitting layer** and configure consistent policies across gateway/container/app without duplicates/conflicts.

## 20. Common confusions and how to diagnose them

| Symptom | Hypothesis | Specific check |
| --- | --- | --- |
| Parameter name with `\n` rejected | `ALLOWED_PARAMETER_NAMES` rejects ISO control chars | Unit test `getParameter`/`getParameterNames` through wrapper. |
| Value with newline still accepted | Default `ALLOWED_PARAMETER_VALUES = true` | Validate per field; do not treat firewall as a sanitizer. |
| `getParameterMap` throws while `getParameter("q")` passes | Map checks all names/values; single getter checks one field | Identify which field is invalid and inspect predicate config. |
| Form login fails after global allowlist | `username`/`password` blocked | Keep defaults; enforce allowed fields per endpoint. |
| POST gets `403` after changing parameter policy | CSRF token or authorization | Test token, principal, and rejecting layer. |
| `_csrf` name valid yet token still fails | Character predicate differs from CSRF validation | Inspect `CsrfTokenRepository`/handler. |
| `page=abc` passes firewall yet MVC returns `400` | Integer type conversion failed | Adjust field validation and error response. |
| JSON body with invalid field passes firewall | JSON is not a Servlet parameter map | Use DTO/Bean Validation for `@RequestBody`. |
| Uploaded file unchecked by value predicate | Multipart file bytes differ from text fields | Dedicated size/type/content validation. |
| Query has duplicate IDs and business picks wrong ID | HTTP Parameter Pollution or missing contract | Reject duplicates on single-valued fields. |
| `+` turns into space after parse | Form encoding semantics | Use `%2B` when a literal plus is needed. |
| Unicode values display corrupted | Charset/decoding mismatch | Check request encoding and container settings. |
| Oversized value causes parser error | Body/query/request limits | Configure gateway/container budgets. |
| Nested field `user.role` bound despite firewall | Mass assignment/data binder | Use DTOs/allowed fields; keep roles server-owned. |
| `returnUrl` points externally | Open redirect risk | Enforce allowlists/relative redirects. |
| CORS preflight fails | OPTIONS/Origin/CORS policy | Do not fix via value predicates; inspect preflight. |
| URL with `;` rejected by firewall | Semicolon in **path**, distinct from field values | Locate where the semicolon appears. |
| Logs contain secrets after rejection | Error logging prints parameter values | Log event type/request ID, never raw values. |
| Default name predicate tests pass yet public `400` | Proxy/HTTP parser rejects before Java | HTTP integration test to pinpoint layer. |
| Custom predicate breaks OAuth callbacks | Protocol fields blocked globally | Test `state`/`code`/`redirect_uri` and auth flow. |

### Seven-step resolution process

1. **Identify input type:** query, form, multipart text/file, JSON, path variable, header, or cookie.
2. **Identify raw and decoded representations:** request-target/body bytes, charset, values via Servlet API.
3. **Identify the exact getter:** `getParameter`, `getParameterValues`, `getParameterNames`, `getParameterMap`.
4. **Identify firewall policy:** default/custom predicates and `RequestRejectedException` if present.
5. **Identify controller/data binder:** schema, conversion, duplicates, unknown fields, and bounds.
6. **Identify downstream security layers:** CSRF, CORS, authentication, authorization on the real resource.
7. **Fix the smallest root cause, add regression tests, and re-measure on HTTP server/proxy**.

## 21. Servlet and Reactive/WebFlux: same need, different APIs

The **SPRING_SECURITY_HTTP_PROTECTION** service teaches both Servlet and Reactive. However, `StrictHttpFirewall` in this lesson processes **`HttpServletRequest`**, not WebFlux `ServerWebExchange`.

| Topic | Servlet | Reactive/WebFlux |
| --- | --- | --- |
| Request model | `HttpServletRequest` | `ServerWebExchange` / `ServerHttpRequest` |
| Parameter APIs | `getParameter`, `getParameterValues`, `getParameterMap` | `exchange.getRequest().getQueryParams()`, form/multipart access via Reactive APIs |
| Security chain | `SecurityFilterChain` / `FilterChainProxy` | `SecurityWebFilterChain` / `WebFilterChainProxy` |
| Firewall | `HttpFirewall` / `StrictHttpFirewall` | `ServerWebExchangeFirewall` / `StrictServerWebExchangeFirewall` |
| Name predicate | `setAllowedParameterNames(Predicate<String>)` | Corresponding Reactive API per version |
| Value predicate | `setAllowedParameterValues(Predicate<String>)` | Corresponding Reactive API per version |
| Body/form parsing | Servlet parameter parser and MVC binder | Reactive `getFormData()`/`getMultipartData()` and codecs |
| Tests | JUnit/MockMvc/Servlet HTTP server | WebTestClient/Reactive HTTP server |

**Do not copy code using `MockHttpServletRequest` or `getParameterMap` into WebFlux.** Reactive form/query handling has different access methods and publisher lifecycles; use stack-appropriate APIs, verify firewall semantics/behavior for your running version, and test with a Reactive HTTP server.

### 21.1. Reactive query values

A pure WebFlux code fragment:

```java
import org.springframework.http.server.reactive.ServerHttpRequest;
import org.springframework.util.MultiValueMap;

ServerHttpRequest request = exchange.getRequest();
MultiValueMap<String, String> query = request.getQueryParams();

String first = query.getFirst("q");
```

This assumes you are inside a method having `ServerWebExchange exchange`. It illustrates Reactive **query params**; it is not firewall config code and does not indicate whether JSON/form bodies were validated.

### 21.2. Do not assume all lazy-validation details mirror Servlet

The Reactive firewall has its own interfaces/implementations. Even with matching names like `setAllowedParameterNames`/`setAllowedParameterValues`, check how WebFlux handles query/form data, WebFilter ordering, and your exact version. Never assume all getters or default behaviors mirror Servlet wrapper code.

## 22. Practice exercises

### Exercise A — Parameter name containing LF

In a JUnit mock, the request has `"bad\nname" = "x"`. `getFirewalledRequest` returns the wrapper yet `getParameter("bad\nname")` throws `RequestRejectedException`.

**Hint:** the name predicate is evaluated when the getter accesses it. Tests should not stop at wrapper creation.

### Exercise B — Textarea with newlines

`message=line1%0Aline2` is parsed by Servlet into a multi-line String and passes the default value predicate.

**Hint:** this matches default `ALLOWED_PARAMETER_VALUES = true`. If a specific field forbids newlines, validate at the endpoint rather than banning globally when other textareas need them.

### Exercise C — Duplicate `orderId`

Request sends `?orderId=42&orderId=99`. Authorization checks 42 yet the handler uses 99.

**Hint:** HPP/mismatch. Define a single-valued ID, reject duplicates, canonicalize, and authorize the exact final resource.

### Exercise D — Plus signs

A client searches for `C++` by sending `q=C++`, and the server receives spaces.

**Hint:** under query/form-urlencoded semantics, encode `+` as `%2B`. Use proper client/form encoding instead of manually re-decoding.

### Exercise E — JSON body not blocked by parameter predicate

Client POSTs `{"role":"ADMIN"}` and the controller binds `@RequestBody`.

**Hint:** JSON keys do not pass through the Servlet parameter-name predicate. Use DTOs, allowed fields, and server-side role authorization.

### Exercise F — OAuth callback blocked

A team allows only parameter names `q`, `page`; OAuth callbacks send `code`, `state`.

**Hint:** a global firewall name allowlist does not fit here. Keep defaults and validate field names per endpoint/protocol.

### Exercise G — `page=abc` error

The firewall accepts the parameter value yet MVC returns `400`.

**Hint:** type conversion/validation, not the value predicate. Test domain validation independently.

### Exercise H — Multipart upload

Uploaded files are not inspected by `setAllowedParameterValues`.

**Hint:** file bytes are not String parameter values; use multipart file validation, size limits, content checks, safe storage, and write permissions.

### Exercise I — `getParameterMap` rejected

A test adds a bad parameter name never read by the controller. `getParameter("q")` passes, while `getParameterMap()` throws.

**Hint:** single getters and map getters have different coverage. Outcomes depend on which names/values are accessed through the wrapper.

### Exercise J — XSS in search query

`q` contains an HTML fragment; the firewall accepts the value.

**Hint:** the default value predicate is not an HTML sanitizer. Use contextual output encoding and proper validation.

### Exercise K — Method override

A form sends `_method=DELETE` while security sees only POST.

**Hint:** check filter ordering/effective method; never let a wrapper switch methods after authorization in a way that bypasses permission checks.

### Exercise L — Bad CSRF token

A form has `_csrf` with character-valid text yet POST returns `403`.

**Hint:** `CsrfFilter` validates the token/repository/handler, not merely character validity.

### Exercise M — Unicode query across two environments

`tên` and `q` with Unicode values display differently between dev/staging.

**Hint:** compare charsets, percent encoding, and Servlet form parsers rather than assuming firewalls govern Unicode normalization.

### Exercise N — `role=ADMIN` parameter

A controller binds `role` directly onto a user entity and updates it.

**Hint:** mass assignment; use dedicated DTOs, server-owned roles, authorization, and explicit field mapping.

## 23. Production checklist

1. **Distinguish query/form parameters from JSON, path variables, headers, cookies, and files.**
2. **Remember the default difference:** `ALLOWED_PARAMETER_NAMES` rejects control/unassigned Unicode, while `ALLOWED_PARAMETER_VALUES` allows all values by default.
3. **Never treat a predicate accepting a value as validation or authorization**.
4. **Understand parameter checks can be lazy**; creating `FirewalledRequest` does not guarantee all parameters were scanned.
5. **Test the exact getters used**: `getParameter`, `getParameterValues`, `getParameterNames`, `getParameterMap`.
6. **Clearly define single-valued vs. multi-valued fields**, rejecting out-of-contract duplicates.
7. **Never decode queries/bodies multiple times**, especially after security/resource validation.
8. **Configure consistent charsets/encodings** across client, gateway, container, and framework.
9. **Never write query parsers by decoding the whole string and splitting**.
10. **Keep the default name predicate unless a global requirement exists**, avoiding breaking login/CSRF/OAuth.
11. **Never put business regexes onto all firewall parameter values**.
12. **Use DTOs/Bean Validation/field-specific parsers** for type, length, enum, count, and unknown fields.
13. **Use prepared statements, output encoding, and URL allowlists** suited to each data sink.
14. **Verify principal/tenant ownership on the real resource**, never trusting client `role`/`tenantId` inputs.
15. **Cap parameter counts/sizes at the HTTP server/gateway** and domain bounds in the app.
16. **Maintain CSRF for state-changing requests when required by the threat model**, never fixing `403` by disabling protection.
17. **Never assume CORS preflight validates form/query values**.
18. **Never rely on value predicates to scan multipart files or JSON bodies**.
19. **Never log passwords, tokens, Cookies, `_csrf`, or sensitive values**.
20. **Distinguish `RequestRejectedException` from HTTP parser/MVC binding/auth/CSRF errors**.
21. **Test unit, MockMvc, real HTTP server, and public gateway** at boundaries prone to divergence.
22. **Maintain response security headers/CSP/HSTS at response-emitting layers**, including error handling if required.
23. **Compare Servlet and Reactive APIs**, avoiding misusing `StrictHttpFirewall` on WebFlux.
24. **Run regressions when changing containers, Spring Security, filters, or global predicates**.
25. **Every policy exception must have an owner, rationale, test suite, and rollback plan**.

### References

- [Spring Security Reference — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html)
- [Spring Security API — StrictHttpFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/StrictHttpFirewall.html)
- [Spring Security API — HttpFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/HttpFirewall.html)
- [Spring Security API — RequestRejectedException](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/RequestRejectedException.html)
- [Spring Security Source — StrictHttpFirewall.java](https://github.com/spring-projects/spring-security/blob/main/web/src/main/java/org/springframework/security/web/firewall/StrictHttpFirewall.java)
- [Spring Security Reference — Servlet Security Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security Reference — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security Reference — Servlet Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security API — StrictServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/StrictServerWebExchangeFirewall.html)
- [Spring Framework Reference — Request Parameters and Headers](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/requestparam.html)
- [Spring Framework Reference — Validation](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html)
- [Spring Framework Reference — MockMvc](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-framework.html)
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/)
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986)
- [OWASP — HTTP Parameter Pollution](https://owasp.org/www-community/attacks/HTTP_Parameter_Pollution)
- [OWASP — Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html)
