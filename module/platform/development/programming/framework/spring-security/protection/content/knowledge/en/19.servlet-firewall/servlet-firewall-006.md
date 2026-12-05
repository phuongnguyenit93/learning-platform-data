# Encoded Separators, Backslashes, and Invalid Characters

## 1. Context: why can a single character in a URL alter security policy?

In the **Servlet Firewall** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, Spring Security protects requests across multiple layers: inspecting HTTP requests via the firewall, selecting the security chain, authentication, authorization, CSRF, CORS, and session protection. On the response side, the application also manages security headers, CSP, and HSTS to protect browsers. For these layers to coordinate properly, the system must accurately identify **which resource a request targets**.

Suppose an application has the rules:

```text
/public/**        -> publicly accessible
/internal/**      -> requires internal staff
/files/{fileId}   -> must check read permission on fileId
```

A client sends:

```http
GET /files/a%2Fb HTTP/1.1
Host: app.example.test
```

The `%2F` sequence is percent-encoding for the slash `/`. If one component preserves `a%2Fb` as a single path segment, yet another decodes it to `a/b` and treats it as **two segments**, two layers may route to two different resources. Similar situations arise with backslash `\`, double slash `//`, encoded period `%2E`, or encoded percent `%25` decoded further downstream.

When the **security matcher** and **handler/resource resolver** disagree on the path, the application risks selecting the wrong protection policy. Spring Security Servlet's `StrictHttpFirewall` is designed conservatively: rejecting suspicious or unnormalized request representations within its visibility rather than guessing what URL to turn them into.

This lesson clarifies these risk groups:

- **Encoded separators:** `%2F`, encoded double slashes, encoded backslashes, and variants.
- **Backslashes:** raw `\` or `%5C`, which can be interpreted differently across layers.
- **Multi-layer encoding:** `%25` can materialize another percent-encoded sequence after the first decode.
- **Encoded periods and dot segments:** forms that can become `.` or `..` when decoded/normalized.
- **Invalid or control characters:** NUL, CR, LF, control chars, and HTTP parser-dependent handling.
- **Deployment differences:** proxy/CDN, Tomcat, Jetty, Undertow, Spring Security matchers, and controllers.

**Note:** `%` and percent-encoding **are not inherently malicious**. HTTP permits validly encoded characters in URIs. Risk arises when an encoding **alters path structure or request interpretation**, particularly across defense layer boundaries.

### Learning Outcomes

Upon completing this lesson, the learner can:

1. Explain the meaning of encoded separators, backslashes, and invalid characters in URI paths.
2. Describe `StrictHttpFirewall`'s position inside `FilterChainProxy`, before `SecurityFilterChain` is selected.
3. Distinguish the URL sent by the client, the URL forwarded by the gateway, `requestURI`, `servletPath`, `pathInfo`, and the path used by controllers.
4. Understand why options like `setAllowUrlEncodedSlash`, `setAllowBackSlash`, `setAllowUrlEncodedPercent`, or `setAllowUrlEncodedDoubleSlash` are **security decisions**, not troubleshooting tricks.
5. Write firewall unit tests and Servlet integration tests to verify security matching and authorization.
6. Test real responses through an HTTP server/proxy, identifying which layer blocked a request.
7. Design APIs with minimal reliance on encoded separators while keeping CSRF/CORS/CSP/HSTS/session mechanisms in their proper roles.
8. Avoid misapplying Servlet APIs directly to Reactive/WebFlux.

## 2. Distinguishing percent-encoding from literal separators

Percent-encoding represents an octet with `%` and two hexadecimal digits. Hex letters can be uppercase or lowercase: `%2f` and `%2F` both represent the byte of the ASCII slash character.

```text
Character /        -> %2F  or %2f
Character \        -> %5C  or %5c
Character .        -> %2E  or %2e
Character %        -> %25
Character ;        -> %3B  or %3b
NUL                -> %00
Line Feed          -> %0A
Carriage Return    -> %0D
```

With URL `/files/a%2Fb`, the security question is not merely "is `%2F` decoded?". You must determine **when** decoding happens, **who** decodes, and whether **security matching** runs before or after that operation.

### 2.1. Path segments are delimited by slashes

```text
/files/a/b        -> three segments: files, a, b
/files/a%2Fb      -> in the encoded string, two segments: files, a%2Fb
```

If an encoded slash is decoded into a `/` separator, the segment count changes. This matters significantly for:

- Pattern `/files/{fileId}`: is an ID containing a slash still treated as one segment?
- Pattern `/tenants/{tenantId}/files/**`: which portion identifies the tenant?
- API gateways with prefix-path rules.
- Cache keys, rate-limit keys, or authorization rules using paths.
- Resource resolvers mapping paths onto operating system file paths.

Never assume a layer "naturally" preserves encoded separators, because layers differ in versions and URI policies.

### 2.2. Not all percent-encoding must be rejected

For instance, a product name containing spaces, Unicode characters, or percent-encoded text can be valid data if the API is designed properly.

A policy like "reject every URL containing `%`" can break valid functionality unnecessarily. `StrictHttpFirewall` enforces targeted checks rather than concluding every percent-encoded character is an attack.

Distinguish:

| Form | What to examine |
| --- | --- |
| `/products/blue%20shirt` | Encoded space may be slug content; check URI parser and API contract. |
| `/files/a%2Fb` | Encoded slash can alter path segment boundaries. |
| `/files/a%5Cb` | Encoded backslash may be treated as a separator by some layers. |
| `/public/%2E%2E/internal` | Encoded dot segments can change the path after decoding/normalization. |
| `/files/a%252Fb` | Can produce an encoded slash after the first decoding pass. |
| `/images/%00name` | Encoded NUL must be rejected per policy/parser. |
| `/images/%0Aname` | Encoded LF is a control character with parser/logging risks. |

The table lists **questions to check**, without guaranteeing all examples reach `StrictHttpFirewall` across every container.

## 3. Processing flow: the firewall operates before security chain selection

In Spring Security Servlet, `HttpFirewall` is invoked by `FilterChainProxy` before `SecurityFilterChain`'s `RequestMatcher`s decide which chain handles the request.

```mermaid
flowchart TD
    A["Client: GET /files/a%2Fb"] --> B["Gateway / CDN"]
    B --> C["Servlet HTTP parser / container"]
    C --> D["DelegatingFilterProxy"]
    D --> E["FilterChainProxy"]
    E --> F["HttpFirewall: StrictHttpFirewall"]
    F --> G{"Request accepted?"}
    G -->|No| R["RequestRejectedException"]
    G -->|Yes| H["FirewalledRequest"]
    H --> I["RequestMatcher selects SecurityFilterChain"]
    I --> J["CSRF / authentication / authorization / header writers"]
    J --> K["DispatcherServlet / resource handler"]
    K --> L["HTTP response"]
    R --> M["RequestRejectedHandler / error handling"]
    M --> L
```

Important consequences:

- An encoded separator rejected by the firewall **never reaches authorization**.
- Adding `permitAll()` to a route does not "unlock" a firewall-rejected request.
- If Tomcat's, Jetty's, or the proxy's HTTP parser rejects before Spring Security, there will be **no `RequestRejectedException`** in the application.
- An error response emitted before the security chain may lack `X-Content-Type-Options`, CSP, or HSTS from the chain's header writers.
- `HttpFirewall` is only an input-validation layer; passing the firewall **does not mean** the request is authenticated or authorized for a resource.

### 3.1. `HttpFirewall` and `FirewalledRequest`

`HttpFirewall` defines Servlet request inspection/wrapping. When valid, the implementation returns `FirewalledRequest` for Spring Security to use during matching; if invalid, it can throw `RequestRejectedException`.

```java
// PSEUDOCODE illustrating ordering, not actual FilterChainProxy source.
FirewalledRequest checked =
    firewall.getFirewalledRequest(originalRequest);

HttpServletResponse checkedResponse =
    firewall.getFirewalledResponse(originalResponse);

SecurityFilterChain selected =
    findMatchingChain(checked);

// Only then run the matching security filters.
```

`FirewalledRequest` supports a `reset()` mechanism at the appropriate scope for request processing. Do not view it as a service that auto-fixes all URLs or performs business validation.

### 3.2. Safe matching requires consistency

If the security matcher sees `/public/a%2Fb` while the downstream handler receives `/public/a/b`, you cannot determine whether a vulnerability exists without knowing the actual rules and resources. However, **differences in decoding timing** are a clear signal to investigate.

Proper architecture ensures:

1. Gateway, container, and framework share an explicit URL handling contract.
2. The firewall rejects policy-violating representations before chain selection.
3. Authorization applies to the **actual resource** selected by the handler/service.
4. Abnormal URLs cannot evade a stricter chain by changing encoding.

## 4. Encoded forward slash `%2F`

Slash `/` is the segment delimiter in URL paths. `%2F` is the byte encoding of slash, yet nothing guarantees every HTTP component preserves this encoded representation up to the exact same point.

### 4.1. Example of an ID containing a slash

An application has the API:

```text
GET /files/{fileId}
```

A client wants to retrieve ID `customerA/report-42` and sends:

```http
GET /files/customerA%2Freport-42 HTTP/1.1
Host: app.example.test
```

Interpretations can diverge:

| Layer | Possible representation | Impact |
| --- | --- | --- |
| Client | `/files/customerA%2Freport-42` | One path segment after `/files` in the encoded string. |
| Gateway | Preserves or processes `%2F` per config | Can affect upstream routing. |
| Servlet container | Preserves, decodes, or rejects | `getRequestURI()`/`getServletPath()` may differ. |
| `StrictHttpFirewall` | May reject encoded slash under strict policy | Never enters security chain if rejected. |
| Controller | May see a different ID if layers decoded | Resource ID must be validated and authorized. |

Do not claim "Tomcat always rejects, Jetty always accepts" — each product has version- and connector-specific settings.

### 4.2. `StrictHttpFirewall` policy

In many modern Spring Security Servlet releases, **encoded forward slashes are rejected by default**. The API provides setter `setAllowUrlEncodedSlash(boolean)` to alter this decision.

```java
import org.springframework.security.web.firewall.StrictHttpFirewall;

StrictHttpFirewall firewall = new StrictHttpFirewall();

// Do not enable solely because a client uses an ID containing a slash.
// firewall.setAllowUrlEncodedSlash(true);
```

Why not enable it automatically? Because a firewall change **does not guarantee** the gateway, container, matcher, and handler resolve the same resource. Allowing it can also shift the URL space that protection rules must cover.

### 4.3. Alternative API designs

Options that reduce reliance on encoded separators:

- Use **opaque identifiers free of slashes**: `/files/f_7d28c9`.
- Split meaningful parts into **real path segments**: `/customers/{customerId}/reports/{reportId}`.
- Use query parameters if the data is a filter/search string: `/files?key=customerA%2Freport-42`.
- Pass structured data in the request body when method/semantics fit.

These alternatives still require validation, CSRF/authorization, and caching policies. Yet they avoid relying on consistent encoded-separator handling in paths.

## 5. Raw backslash and encoded backslash `%5C`

`\` is a backslash; it is not a standard delimiter like forward slash `/` in ordinary URI paths. However, some systems, filesystem APIs, or intermediaries may interpret backslash like a separator.

```text
/files/team\report.pdf
/files/team%5Creport.pdf
```

One layer may view `team\report.pdf` as a filename containing a backslash; another may convert it to `team/report.pdf`. If authorization checks the path under one representation while storage uses another, the final resource may not match the checked resource.

### 5.1. Why is `StrictHttpFirewall` cautious about backslashes?

Modern versions typically reject **backslashes in URLs** under strict policy. Setter `setAllowBackSlash(true)` relaxes the rule and must be evaluated carefully.

```java
StrictHttpFirewall firewall = new StrictHttpFirewall();

// Avoid opening globally without an evaluated business requirement.
// firewall.setAllowBackSlash(true);
```

Avoid fixes that "replace every backslash with slash" in a custom filter **after** the matcher has already selected a chain. Authorization could then be decided on the old path while the controller accesses a resource using the altered path.

### 5.2. Operating system impact

Windows file paths commonly use backslashes in many APIs. Yet **an HTTP URL path is not a local filesystem path**. An application that takes a URL and directly joins it into a Windows file path can exhibit normalization/authorization differences compared to Linux hosts.

Anti-pattern:

```java
// DO NOT concatenate a client-controlled URI path directly onto the filesystem.
Path target = Path.of(storageRoot, request.getRequestURI());
```

Beyond backslashes, this code also risks context-path mismatches, path traversal, encoded segments, and directory-boundary issues. Resolve resources via validated IDs, look up server-side mappings, verify the canonical path stays inside the allowed root, and check read/write permissions for that resource.

### 5.3. Do not use "lookalike" characters to evade policy

Unicode characters resembling slashes/backslashes are not separators in HTTP grammar, yet downstream code or normalization passes might handle them differently. Never authorize based on "visually similar characters" or strings subjected to uncontrolled case-folding/normalization. For file IDs and tenant IDs, define an explicit, unique character set/format.

## 6. Double slash `//` and encoded double slash

Some URLs contain two consecutive slashes:

```text
/admin//reports
/admin/%2Freports
/admin/%2F%2Freports
```

Depending on structure and encoding, layers may collapse separators, preserve them, or reject them. `StrictHttpFirewall` has specific rules for **double slashes** and **encoded double slashes**; in supported versions, there is setter `setAllowUrlEncodedDoubleSlash(boolean)`.

Key point: **opening one rule does not open all rules**. Allowing certain encoded slash forms does not inherently permit raw double slashes or other normalization-sensitive representations.

### 6.1. Risk during prefix matching

Suppose:

```text
/admin/**  -> ROLE_ADMIN
/**        -> authenticated
```

If a proxy or container collapses `//` differently from the matcher, a request appearing not to match `/admin/**` might still hit an admin handler after normalization.

A defensive test must verify **which chain is selected and which resource is handled**, not just status `200` or `404`. When a fallback exists, keep its policy at least as strict as sensitive routes.

### 6.2. Do not manually call `replace("//", "/")` after matching

```java
// ANTI-PATTERN: ad-hoc normalization after authorization.
String routedPath = request.getRequestURI().replace("//", "/");
```

Simple string replacement fails to handle percent encoding, dot segments, context paths, servlet mappings, backslashes, or runs of multiple separators. Worse, if security rules ran earlier, the request may be classified on a different path than the final one.

Fix URL generators/clients and enforce parsing **at the same pre-matching boundary**, or reject out-of-contract representations.

## 7. Encoded period `%2E`, dot segments, and unnormalized paths

A period `.` can be normal in filenames: `report.pdf`. However, `.` and `..` path segments carry special semantics in URI/path normalization rules.

Examples:

```text
/public/../admin/reports
/public/%2E%2E/admin/reports
/public/%2e%2e/admin/reports
```

If one layer treats encoded dot segments as literal text while another decodes and resolves `..`, the resulting path can point to a different namespace.

### 7.1. `setAllowUrlEncodedPeriod` is not a universal fix

In supported versions, `StrictHttpFirewall` offers a setter related to **URL-encoded periods**. Changing this may be needed for certain legacy URLs, yet its impact on path traversal and normalization must be assessed.

```java
StrictHttpFirewall firewall = new StrictHttpFirewall();

// Do not open encoded periods just to let an odd URL past the firewall.
// firewall.setAllowUrlEncodedPeriod(true);
```

Not every dot in a URL is forbidden; what matters is **encoded representations** and the potential to alter paths through decoding/normalization.

### 7.2. Validate paths before using them as file paths

Do not write:

```java
// ANTI-PATTERN, solely to illustrate an ordering bug.
String userPath = request.getRequestURI();

if (userPath.startsWith("/public/")) {
    String decodedAgain =
        java.net.URLDecoder.decode(
            userPath, java.nio.charset.StandardCharsets.UTF_8);
    // Use decodedAgain to open a file after permissions were already decided.
}
```

`URLDecoder` is designed for form-encoding semantics where `+` becomes a space, unlike standard URI path parsing. **Decoding again after authorization** can change path meaning and create mismatches. Use proper parsers/routers; apply authorization to canonical server-resolved resources.

## 8. Encoded percent `%25` and double-decoding risks

`%25` represents the percent character `%`. Consequently:

```text
Input URL:           /files/a%252Fb
After one decode:    /files/a%2Fb
After another decode:/files/a/b
```

A data value passed through multiple decoding passes can **turn an encoded separator into a real separator** after security matching has already occurred.

`StrictHttpFirewall` has rules around `%25` in common strict versions and setter `setAllowUrlEncodedPercent(boolean)` to adjust it. This configuration requires careful scrutiny because it relates directly to **double encoding**.

### 8.1. Why not simply check for valid percent-encoding?

A `%25` sequence can be valid under URI syntax, yet syntactic validity does not guarantee **all layers decode consistently once**. If the server decodes once and storage decodes again, the actual resource may differ from the representation security checked.

Do not write loops like:

```java
// ANTI-PATTERN: never repeatedly URL-decode until the string stops changing.
while (value.contains("%")) {
    value = java.net.URLDecoder.decode(
        value, java.nio.charset.StandardCharsets.UTF_8);
}
```

This loop does not reflect a safe URL contract; it can corrupt data, throw exceptions on invalid encodings, or unintentionally materialize new delimiter characters.

### 8.2. Clear ID design

If resource IDs might contain special characters, consider mapping to opaque IDs or passing data outside path structure. After parsing, **authorize against the real resource**, such as checking file read permission via validated `fileId` rather than a URI prefix that may not be normalized accurately.

## 9. Control characters and invalid representations

This group includes NUL, carriage return, line feed, and other control characters. In URLs, illustrative percent-encoded forms include:

```text
%00   NUL
%0D   Carriage Return (CR)
%0A   Line Feed (LF)
```

They can cause problems such as:

- Request parser rejection for invalid syntax.
- Corrupted or multi-line logs due to unescaped data.
- Downstream libraries handling strings inconsistently.
- Encoding/control characters altering how data is framed across boundaries.

`StrictHttpFirewall` has mechanisms to reject specific control character representations; **the HTTP server may also reject the request before Java receives it**.

### 9.1. Do not confuse with HTTP request smuggling

CR/LF carry special meaning in traditional HTTP/1.x formats, yet a URI containing `%0D` or `%0A` **does not automatically constitute request smuggling**. Request smuggling typically involves discrepancies when multiple HTTP parsers determine request boundaries or framing (such as `Content-Length` and `Transfer-Encoding`), which can occur before an `HttpServletRequest` even exists.

`StrictHttpFirewall` **does not replace** patching and properly configuring reverse proxies, HTTP servers/connectors, and rejecting malformed protocols. Never claim Spring Security alone can handle every parser flaw in upstream layers.

### 9.2. NUL character

NUL has special history in string APIs across certain languages or native libraries. A modern Java Servlet application must still reject or validate NUL in inputs that could reach filesystems, native libraries, or legacy components.

For instance, `%00` in a URL path rarely has a legitimate business reason as a segment identifier. Yet the exact HTTP outcome — `400` from the container, `RequestRejectedException` in the firewall, or another error — must be measured at the right layer.

### 9.3. Log injection and safe logging

A request containing control characters can break log line structure if the logging pipeline does not escape data. When diagnosing:

- Do not print raw URIs or header values directly into logs without escaping.
- Record request ID, method, status, rejecting layer, and violation type as needed.
- Never log `Authorization`, session cookies, CSRF tokens, or queries containing secrets.
- Limit retention and access permissions for logs of rejected request data.

You may record a string with **escaped control characters**, without turning logs into a display of raw client payloads.

### 9.4. HTTP header and parameter validation is a related topic

Modern `StrictHttpFirewall` versions also inspect certain HTTP header and parameter names/values. Still, you should not generalize a "ban characters in URL paths" rule into "ban all such characters in every HTTP value".

For example, `Content-Type`, `Accept`, and `Authorization` have their own syntax. An overly tight custom global rule can break valid requests; an overly loose rule does not replace business validation. Use version- and goal-appropriate predicates/configs alongside value-specific parsers/validators.

## 10. Summary of StrictHttpFirewall behavior: separate policy per group

The table below is for designing **a policy review**, not an exact immutable list across every Spring Security release.

| Request path group | Examples | Typical strict behavior | When might relaxation be considered? |
| --- | --- | --- | --- |
| Encoded forward slash | `%2F`, `%2f` | Reject | Only when URL contract requires it, all hops handle consistently, and authorization tests exist. |
| Raw/encoded backslash | `\`, `%5C` | Reject | Rarely needed; prefer changing resource ID design. |
| Double slash/encoded double slash | `//`, `%2F%2F` | Reject forms disallowed by policy | Only after path normalization and routing analysis. |
| Encoded percent | `%25` | Typically rejected due to multi-layer decoding risk | Do not relax if downstream decodes again. |
| Encoded period | `%2E` | Checked specifically in strict implementation | Only when certain no dot-segment/path traversal mismatch arises. |
| Semicolon/encoded semicolon | `;`, `%3B` | Typically rejected | Only when matrix variables/path parameters are genuinely needed. |
| NUL, CR, LF | `%00`, `%0D`, `%0A` | Rejected or blocked early by container | Almost never a valid reason in business URL paths. |
| Dot segments or unnormalized paths | `/a/../b` | May be rejected by firewall or upstream layer | Design canonical URLs and check at pre-matching boundary. |

**Technical note:** similarly named setters may apply to **one specific encoded form** without automatically changing other rules. For example, allowing encoded slashes does not imply allowing backslashes, encoded percents, semicolons, or all unnormalized URLs.

### 10.1. APIs to recognize

Configuration methods present across many Spring Security Servlet releases:

```java
StrictHttpFirewall firewall = new StrictHttpFirewall();

// Security-sensitive choices, DO NOT enable in bulk:
// firewall.setAllowUrlEncodedSlash(true);
// firewall.setAllowUrlEncodedDoubleSlash(true);
// firewall.setAllowBackSlash(true);
// firewall.setAllowUrlEncodedPercent(true);
// firewall.setAllowUrlEncodedPeriod(true);
// firewall.setAllowSemicolon(true);
```

Any change must verify **exact API/signatures and behavior for the version** of `spring-security-web` in your application. Some versions add extra options for control characters or other URL encodings. Never copy a list of setters from an old tutorial without checking your dependency.

### 10.2. Do not switch to `DefaultHttpFirewall` just to dodge rejections

`DefaultHttpFirewall` is a different implementation with a different request-handling history/philosophy than `StrictHttpFirewall`. Changing implementations can alter the set of accepted requests, including path representations that strict policy intentionally rejects.

If a URL "worked before upgrading the framework" yet is rejected afterward, the proper process is reviewing **URL contract, container/proxy changes, policies, and regressions**, rather than immediately switching to a looser firewall implementation.

## 11. Differences among Tomcat, Jetty, Undertow, and gateways

Spring Security Servlet sees requests **after the HTTP parser/container has processed them**. Therefore, a raw URL with encoded slashes or control characters might never reach `FilterChainProxy`.

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant G as Gateway / CDN
    participant T as Servlet container
    participant S as StrictHttpFirewall
    participant M as Security matcher
    participant H as MVC handler
    C->>G: GET /files/a%2Fb
    G->>T: Request after routing / rewrite
    alt Container rejects
        T-->>G: 4xx from HTTP parser
    else Container accepts
        T->>S: HttpServletRequest
        alt Firewall rejects
            S-->>T: RequestRejectedException / handler
        else Firewall accepts
            S->>M: FirewalledRequest
            M->>H: Selected chain then handler
            H-->>T: Response
        end
        T-->>G: Backend response
    end
    G-->>C: Final status and headers
```

### 11.1. What should be checked at each layer?

| Layer | Relevant decisions |
| --- | --- |
| Browser/curl | Does the client self-normalize or encode the URL? |
| Gateway/NGINX/Ingress | Preserve raw request target, `$uri`/`$request_uri` rewrites, slash merging, encoded separator decoding, cache keys. |
| Tomcat | Connector URI rules, encoded solidus/backslash handling, version, and Servlet mapping. |
| Jetty | URI compliance/ambiguous path settings, version, and Servlet mapping. |
| Undertow | URL decoding, encoded slash handling, listener/handler options, version. |
| Spring Security | `StrictHttpFirewall` config, `RequestMatcher` type, selected chain. |
| Spring MVC | `PathPatternParser`/handler mapping, path variables, and resource mapping. |
| Service/storage | Canonical resource ID, tenant/owner checks, file resolution, and permissions. |

There is no need to cram every container setting into one Java lesson: **different versions of the same product can change behavior or setting names**. Check documentation for the exact running version and execute staging tests.

### 11.2. `requestURI`, `servletPath`, and `pathInfo` may differ

Example public request:

```text
GET /portal/files/a%2Fb
```

If the backend is deployed under context root `/portal` with DispatcherServlet mapped to `/`, relevant values may be:

```text
requestURI  = /portal/files/a%2Fb
contextPath = /portal
servletPath = /files/...
pathInfo    = null
```

The ellipsis reminds you that the actual `servletPath` **depends on container/URI handling**. With prefix-mapped servlet `/files/*`, `servletPath` may be `/files` while `pathInfo` holds the rest. Do not assume all path APIs reflect the exact same raw encoded string.

With legacy `AntPathRequestMatcher`, matching usually uses `servletPath + pathInfo` (excluding context path). MVC or PathPattern matchers have different semantics; always verify the actual runtime matcher and the path the controller receives.

### 11.3. NGINX: difference between request URI and normalized URI

NGINX commonly distinguishes concepts like `$request_uri` — the original request URI including arguments — and `$uri` — the normalized/current URI that can change across rewrites. Exact details depend on config/rewrite flow.

A gateway using the wrong variable or directive can cause encoded slashes/duplicate slashes to be interpreted differently than on the backend. Never assert that a URL arrived in Java matching the raw browser URL merely because the server logged access. When debugging, record:

- Public request-target.
- Upstream URI after rewrite.
- HTTP method/host/scheme.
- Servlet path APIs on the backend if the request is accepted.
- Selected security chain and actual handler/resource.

### 11.4. HSTS and HTTPS do not solve the URI problem

The browser accesses public HTTPS, the gateway terminates TLS and calls internal HTTP on the backend. HSTS may be emitted by the gateway, while Spring Security on the backend only sees HTTP and does not emit HSTS itself. This is a **response header and secure scheme concern**, not an encoded-separator fix. Conversely, a valid HSTS header does not prove URI paths were matched safely.

## 12. Threat model: which layers can encoded separators impact?

### 12.1. Selecting the wrong security chain

Suppose Spring Security configures:

```text
/admin/**    -> ROLE_ADMIN
/**          -> authenticated
```

If a request with an encoded separator is interpreted differently by the matcher and handler, a URL actually reaching an admin resource might miss the admin chain.

What to verify when a firewall exception exists:

1. Which `securityMatcher` selects the chain?
2. Which `requestMatchers` enforce permissions inside the chain?
3. What is the actual controller/resource mapping?
4. Does the principal hold the right role/permission?
5. Is there a conservative fallback chain for unmatched URLs?

Never "enable allow-encoding, run a GET as ADMIN, and conclude it is safe". Tests must include **under-privileged users**.

### 12.2. Selecting the wrong resource/tenant

`GET /tenants/{tenantId}/files/{fileId}` can pass the authenticated chain yet still expose another tenant's file if the service constructs file paths or tenant IDs from uncanonicalized URI strings.

Authorization should rely on a server-parsed and verified resource ID:

```java
// Business PSEUDOCODE, not a complete API.
FileRecord file = repository.requireById(fileId);

if (!accessPolicy.canRead(authentication, file)) {
    throw new AccessDeniedException("Not allowed");
}

return storage.open(file.storageKey());
```

A canonical path does not replace object-level authorization checks; an encoded separator allowed by the firewall also does not grant file-read permission.

### 12.3. Inconsistent cache keys or route keys

If a CDN caches `/files/a%2Fb` and `/files/a/b` as one URL while the backend treats them as two distinct resources, data can be mis-cached. If resources are user/tenant-specific, ensure cache isolation or proper `no-store`/private policies. `Vary` handles variation by request headers and **does not automatically fix** a gateway collapsing two paths into the same cache key.

### 12.4. File handling and traversal

Path traversal can occur when a handler decodes/normalizes URL strings and joins them onto the filesystem, especially with `..`, slashes/backslashes, or encoded separators.

Additional safeguards:

- Separate resource identifiers from filesystem paths; use server-side mappings.
- Validate identifiers against a strict schema/allowlist.
- Resolve paths relative to a designated storage root, ensuring the real resolved path stays within allowed bounds, accounting for symlinks.
- Check permissions against the resource ID/file record.
- Never perform repeated decoding after authorization.

The firewall is one defense layer and **does not replace** these steps.

## 13. Safe Servlet configuration: prefer keeping default StrictHttpFirewall

In many Spring Security applications, there is no need to define a new `HttpFirewall` bean: the default strict configuration is sufficient.

If a project wants to state an explicit policy in Java config, e.g., Spring Security Servlet:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.configuration.WebSecurityCustomizer;
import org.springframework.security.web.firewall.StrictHttpFirewall;

@Configuration
class ServletFirewallPolicyConfig {

    @Bean
    WebSecurityCustomizer firewallCustomizer() {
        return web -> {
            var firewall = new StrictHttpFirewall();

            // Keep default strict rules for encoded slash,
            // backslash, double slash, and encoded percent.
            web.httpFirewall(firewall);
        };
    }
}
```

This is a **pattern illustrating configuration placement**, not a mandatory step if defaults already fit. In the Spring Security Reference, registering `HttpFirewall` can also be done via a bean/customizer depending on version. If the application already has a custom `WebSecurityCustomizer` or firewall bean, merge policies rather than creating competing configurations.

### 13.1. Do not configure the firewall using `addFilterBefore`

`HttpSecurity.addFilterBefore(...)` inserts a filter **inside a selected `SecurityFilterChain`**. `HttpFirewall` must inspect before chain selection, so it cannot be replaced by a custom filter placed after matching.

A hand-written filter inspecting `request.getRequestURI()` may ignore `servletPath`/`pathInfo` or mishandle encoding relative to container semantics. Prefer the framework firewall and tests over building a bespoke security URI parser without justification.

### 13.2. When relaxing a rule is unavoidable

If a legacy client truly requires encoded slashes in paths and the team has proven all hops handle them consistently, an exception might look like:

```java
StrictHttpFirewall firewall = new StrictHttpFirewall();

// STUDY EXAMPLE, not recommended as production default:
firewall.setAllowUrlEncodedSlash(true);
```

After the change:

- Test encoded slashes on public routes, role-protected routes, and multi-tenant routes.
- Keep backslashes, encoded percents, dot segments, and other rules strict.
- Test both lowercase and uppercase hex (`%2f` and `%2F`).
- Check whether the container accepts the request before the firewall runs.
- Check whether the MVC router and storage resolve the same resource.
- Document a rollback plan and business rationale.

If switching to opaque IDs or query/body works better, **prioritize API redesign**.

## 14. Unit testing `StrictHttpFirewall`: checking policy with mock requests

Unit testing `getFirewalledRequest(...)` directly is very useful for distinguishing **firewall policy** from **container/proxy-generated statuses**.

Spring Security Servlet 6.x example using JUnit 5, `spring-security-web`, and `spring-test`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.firewall.FirewalledRequest;
import org.springframework.security.web.firewall.RequestRejectedException;
import org.springframework.security.web.firewall.StrictHttpFirewall;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class EncodedSeparatorFirewallUnitTest {

    private final StrictHttpFirewall firewall = new StrictHttpFirewall();

    private MockHttpServletRequest get(String path) {
        var request = new MockHttpServletRequest("GET", path);
        request.setServletPath(path);
        return request;
    }

    @Test
    void acceptsNormalCanonicalPath() {
        FirewalledRequest safe =
            firewall.getFirewalledRequest(get("/files/report-42"));

        assertEquals("/files/report-42", safe.getServletPath());
        safe.reset();
    }

    @Test
    void rejectsEncodedForwardSlash() {
        assertThrows(RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(
                get("/files/tenantA%2Freport-42")));
    }

    @Test
    void rejectsEncodedBackslash() {
        assertThrows(RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(
                get("/files/tenantA%5Creport-42")));
    }

    @Test
    void rejectsRawBackslash() {
        assertThrows(RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(
                get("/files/tenantA\\report-42")));
    }

    @Test
    void rejectsEncodedPercentByDefault() {
        assertThrows(RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(
                get("/files/a%252Fb")));
    }
}
```

These expectations assume common `StrictHttpFirewall` defaults. If your dependency/version behaves differently, or the firewall was intentionally relaxed, tests must verify the **actual approved policy**.

**Critical limitation:** `MockHttpServletRequest` lets you set `requestURI` and `servletPath` yourself. It does not run Tomcat/Jetty/Undertow's parser. Unit tests only answer "when the firewall receives an object with this representation, how does it respond?".

### 14.1. Adding tests for double slashes and control characters

You can add these methods to the same class:

```java
@Test
void rejectsDoubleSlash() {
    assertThrows(RequestRejectedException.class,
        () -> firewall.getFirewalledRequest(
            get("/admin//reports")));
}

@Test
void rejectsEncodedNull() {
    assertThrows(RequestRejectedException.class,
        () -> firewall.getFirewalledRequest(
            get("/files/a%00b")));
}

@Test
void rejectsEncodedLineFeed() {
    assertThrows(RequestRejectedException.class,
        () -> firewall.getFirewalledRequest(
            get("/files/a%0Ab")));
}
```

Some HTTP parsers will reject URLs like these **before Java receives the request**, so never treat these unit tests as proof that production browsers/clients will receive `RequestRejectedException` or exactly status `400`.

### 14.2. Testing a scoped exception

A useful test when an encoded-slash exception genuinely exists:

```java
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;

@Test
void allowingEncodedSlashDoesNotOpenEncodedPercent() {
    var customized = new StrictHttpFirewall();
    customized.setAllowUrlEncodedSlash(true);

    FirewalledRequest accepted = assertDoesNotThrow(
        () -> customized.getFirewalledRequest(
            get("/files/a%2Fb")));
    accepted.reset();

    assertThrows(RequestRejectedException.class,
        () -> customized.getFirewalledRequest(
            get("/files/a%252Fb")));
}
```

The goal is not to advocate enabling encoded slashes, but to **confirm each exception affects only the selected rule group**. Where a real container may process the path earlier, the test above must also be paired with integration tests.

### 14.3. Do not test everything with a single status assertion

An `assertThrows(RequestRejectedException.class, ...)` test verifies the firewall contract. Final HTTP responses also depend on `RequestRejectedHandler`, Spring Security version, and the container. If a MockMvc test unexpectedly throws an exception instead of returning `400`, do not declare the firewall broken; inspect the handler in the test context.

## 15. MockMvc: chain selection and authorization come after the firewall

To prove **valid** requests enter the right security chain, use a sample Servlet application:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.writers.StaticHeadersWriter;

@Configuration
class ChainPolicyForFirewallDemo {

    @Bean
    @Order(1)
    SecurityFilterChain adminChain(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/admin/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().hasRole("ADMIN"))
            .httpBasic(Customizer.withDefaults())
            .headers(headers -> headers.addHeaderWriter(
                new StaticHeadersWriter("X-Lab-Chain", "admin")));

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain fallback(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**").permitAll()
                .anyRequest().authenticated())
            .httpBasic(Customizer.withDefaults())
            .headers(headers -> headers.addHeaderWriter(
                new StaticHeadersWriter("X-Lab-Chain", "fallback")));

        return http.build();
    }
}
```

`X-Lab-Chain` is a **test-environment marker**, not a standard security header; remove it once diagnostics are no longer needed. In a real system, authorization, CSRF, CORS, session, and security header configurations must follow business requirements and existing chains.

Sample controller:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class FirewallDemoController {

    @GetMapping("/public/ping")
    String publicPing() {
        return "public-ok";
    }

    @GetMapping("/admin/ping")
    String adminPing() {
        return "admin-ok";
    }
}
```

### 15.1. Testing unauthorized user and ADMIN user

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class FirewallChainIntegrationTest {

    @Autowired MockMvc mvc;

    @Test
    void publicPathGetsFallbackChain() throws Exception {
        mvc.perform(get("/public/ping"))
            .andExpect(status().isOk())
            .andExpect(header().string("X-Lab-Chain", "fallback"));
    }

    @Test
    void adminPathRequiresAdminRole() throws Exception {
        mvc.perform(get("/admin/ping")
                .with(user("reader").roles("USER")))
            .andExpect(status().isForbidden())
            .andExpect(header().string("X-Lab-Chain", "admin"));

        mvc.perform(get("/admin/ping")
                .with(user("owner").roles("ADMIN")))
            .andExpect(status().isOk())
            .andExpect(header().string("X-Lab-Chain", "admin"));
    }
}
```

`user(...)` belongs to `spring-security-test`. This test shows normal routes enter the expected chain and enforce role-based authorization; **it does not test URIs normalized by an HTTP parser**.

### 15.2. When testing abnormal URIs in MockMvc

Example:

```java
// Do not assume the assertion below works across all test contexts:
// mvc.perform(get("/admin%2Fping"))
//     .andExpect(status().isBadRequest());
```

In one configuration, `RequestRejectedException` may be converted into an error status; in another, the exception is thrown directly. Moreover, path APIs mocked by MockMvc can differ from a real servlet container. Use unit tests to test firewall rules, and use a real server to test on-wire HTTP responses.

### 15.3. Negative tests matter more than one `200`

If a system deliberately permits encoded slashes, tests must ensure:

- USER accounts cannot read `/admin/**` under any supported URL representation.
- Fallback chains do not have an overly broad `permitAll` covering sensitive namespaces.
- Another tenant's resources cannot be opened via paths containing encoded separators.
- Abnormal URLs do not accidentally turn into public routes after normalization.
- Security headers/CSRF/CORS/session policies continue functioning normally.

An ADMIN user getting `200` does not prove other users are blocked.

## 16. HTTP integration testing through a real server and proxy

Only when an HTTP request traverses the real **client → gateway → Servlet HTTP server → Spring Security** path do we know how the request-target is transformed along the wire.

### 16.1. Measuring normal requests

```bash
# Use only URLs in a staging environment or that you are authorized to test.
curl -sS -D - -o /dev/null \
  https://staging.example.test/public/ping

curl -sS -D - -o /dev/null \
  https://staging.example.test/admin/ping
```

For a URL containing an encoded slash, run a limited, approved check:

```bash
curl -sS -D - -o /dev/null \
  'https://staging.example.test/files/a%2Fb'
```

The command must not be treated as proof that the exact verbatim request-target reached the backend. The gateway/container may reject or normalize. Avoid sending large batches of abnormal URIs or malformed requests to production/third-party systems.

### 16.2. When is `--path-as-is` used?

Many HTTP clients normalize dot segments themselves before sending. `curl --path-as-is` helps test dot-segment paths **in an authorized environment**, yet still does not disable proxy or container normalization:

```bash
curl --path-as-is -sS -D - -o /dev/null \
  'https://staging.example.test/public/../admin/ping'
```

What matters is recording **what the client actually sent**, the upstream path, the container URI view, and the final response. Do not assume Java saw the exact string from your shell command merely because `curl` was invoked.

### 16.3. Comparing direct backend vs. public URL

```bash
# Public HTTPS:
curl -sS -D - -o /dev/null \
  'https://staging.example.test/files/a%2Fb'

# Internal backend HTTP only when authorized and using the matching upstream path:
curl -sS -D - -o /dev/null \
  'http://127.0.0.1:8080/files/a%2Fb'
```

When comparing, check host, method, context path, proxy rewrites, headers/cookies, authentication, deploy version, and CDN cache state. If two requests are not truly equivalent, different statuses **do not automatically prove** the proxy dropped a security rule.

On PowerShell, use `curl.exe` and `-o NUL` instead of `/dev/null`. Never place real tokens/session cookies into examples or public logs.

### 16.4. Distinguishing observed errors

| Observation | Possible layer? | Next verification step |
| --- | --- | --- |
| `RequestRejectedException` in backend log | `StrictHttpFirewall` | Check policy and actual Servlet input received. |
| Public `400`, no backend log | Gateway or HTTP parser/container | Inspect edge/connector logs and request routing. |
| `404` on encoded URI | Different path mapping or rewrite | Check handler and upstream URI. |
| `401` | Authentication entry point | Check principal, HTTP Basic/Bearer/form login. |
| `403` | Authorization or CSRF | Check role/token; do not arbitrarily relax firewall. |
| `405` | Handler mapping does not support method | Distinguish from firewall method allowlist. |
| `500` | Application exception, possibly parsing bug | Inspect logs/exception handler; do not mask root cause by changing status. |
| `502`/`503` | Gateway cannot reach backend | Check upstream/edge; backend firewall may not have run. |

Never conclude "HTTP 400 = firewall blocked" without knowing whether the request even reached Spring Security.

## 17. Regression matrix to run when changing policy

| Case | Expectation under common strict policy | Additional checks |
| --- | --- | --- |
| `GET /public/ping` | Accept | Correct public route, baseline security headers present. |
| `GET /admin/ping` | Accept request shape | USER denied, ADMIN permitted. |
| `GET /files/a%2Fb` | Typically rejects encoded slash | Identify error-emitting layer; never expose wrong resource. |
| `GET /files/a%2fb` | Lowercase encoding equivalent | Policy does not depend on hex letter case. |
| `GET /files/a%5Cb` | Typically rejects encoded backslash | Check container behavior and resource resolver. |
| `GET /files/a\b` | Typically rejects raw backslash or parser stops early | Do not blame Java if request never arrived. |
| `GET /admin//ping` | Must not normalize in a way that breaks permissions | Firewall unit test and HTTP integration. |
| `GET /public/../admin/ping` | Must not exploit public namespace | Client/proxy may normalize before firewall. |
| `GET /files/a%252Fb` | Typically rejects encoded percent/double decode | Test downstream does not decode twice. |
| `GET /public/%2E%2E/admin` | Must ensure wrong resource is never selected | Encoded dot policy and router. |
| `GET /files/a%00b` | Typically rejected or blocked by parser | Safely escaped logs. |
| `GET /files/a%0Ab` | Typically rejected or blocked by parser | No log injection. |
| `OPTIONS /api/items` | Follows method allowlist, unrelated to encoded slash | Proper CORS preflight. |
| `POST /profile` with cookie session | Valid request shape | CSRF/auth/authorization per policy. |
| Public HTTP `301` to HTTPS | Handled by gateway/app | Do not expect HSTS over plain HTTP. |
| Container `400` error | May bypass security chain | Check edge error headers if required. |

**Not all cases need to be sent across the public Internet**. Unit/MockMvc tests cover many conditions; abnormal URIs over HTTP should only be tested under controlled staging access with explicit authorization. The goal is verifying policy, not generating unnecessary attack-like traffic.

### 17.1. Before and after upgrading Spring Security/containers

Record:

- Spring Security `spring-security-web` version.
- Servlet container and connector version/settings.
- Reverse proxy / ingress rules, URI normalization, cache keys.
- `RequestMatcher` types in security chains.
- Customized setters on `StrictHttpFirewall`.
- Status, rejecting layer, and selected resource/handler.
- Authorization of USER/ADMIN or tenants.
- CORS/CSRF/security headers on both normal and error paths.

Re-run tests when upgrading versions, because both firewall defaults and connector URL handling can change.

## 18. Common mistakes and how to fix them

### Mistake 1 — Treating all percent-encoding as an attack

**Fact:** percent-encoding is a normal part of URIs; only certain representations are dangerous because they alter path structure or violate policy. Fix by defining an accepted URI grammar rather than blindly banning every `%` character.

### Mistake 2 — Enabling all setters to eliminate HTTP 400

**Fact:** every setter widens the set of accepted requests. If the gateway/container still behaves differently, the API may still fail while the security surface has grown. Fix with canonical URI design and reviewed exceptions only.

### Mistake 3 — Adding `permitAll` to get past the firewall

**Fact:** the firewall inspects **before** chain selection; authorization cannot fix `RequestRejectedException`. Fix the input/path/parser root cause rather than loosening permission rules.

### Mistake 4 — Decoding URIs again inside the controller

**Fact:** a second decode can introduce new slashes or dot segments into resource paths. Fix with controlled parsers/routers, canonical resource IDs, and service-layer authorization.

### Mistake 5 — Treating `MockHttpServletRequest` as proof of container behavior

**Fact:** mocks let tests assign `requestURI`/`servletPath` directly without an HTTP parser. Fix with real Servlet container HTTP integration tests when risk lies in cross-layer decoding.

### Mistake 6 — Thinking HSTS/CSP protect URL path matching

**Fact:** HSTS and CSP are response/browser policies. They do not make an encoded slash parse safely, nor do they replace authorization. Keep each module mechanism in its proper role.

### Mistake 7 — Trusting HTTP status without identifying the rejecting layer

**Fact:** `400` can originate from a proxy, container, or firewall handler. Use correlation IDs, safe logs, and direct backend vs. public checks to identify the layer.

### Mistake 8 — Choosing permissions from raw URI prefixes

```java
// ANTI-PATTERN.
boolean publicRoute = request.getRequestURI().startsWith("/public");
```

This code also breaks on `contextPath`, `/publicity`, encoded separators, dot segments, and proxy prefixes. Use framework matchers with properly scoped patterns, conservative fallbacks, and resource-level authorization.

## 19. Quick diagnosis by symptom

| Symptom | Well-founded hypothesis | Resolution approach |
| --- | --- | --- |
| Encoded slash rejected despite controller having path variable | Strict firewall or connector rejects before MVC | Change path ID if possible; inspect layers; relax only with review. |
| Lowercase `%2f` behaves differently from uppercase `%2F` | Inconsistent parser/caching/filter handling | Compare raw/upstream URIs, test both cases, avoid naive custom parsing. |
| Backslash works in dev but fails on staging | Different OS/container/gateway path handling | Never use filesystem separators as URL separators; verify resource identity. |
| `%25` is rejected | Strict encoded percent policy | Check for double decoding; do not open indiscriminately. |
| URI with `..` gives `401` instead of `400` | Client/proxy normalized before firewall saw it | Observe actual request-target and processing chain. |
| MockMvc passes with `%2F` yet Tomcat returns `400` | Container HTTP parser blocks early | Test on a real HTTP server, not just mocks. |
| Servlet logs show no request while gateway returns 400 | Edge/connector blocked before Java | Inspect gateway routing/rejection. |
| CSP header missing on `400` | Error emitted before `HeaderWriterFilter` | Configure header policy at the error-emitting layer if needed. |
| User without ADMIN reaches encoded URL | Wrong chain selected or missing resource-level auth | Restore deny-by-default; add negative tests. |
| CORS preflight fails after firewall change | `OPTIONS` method or path blocked | Test preflight and actual request; never add arbitrary wildcards. |
| POST returns `403` even though firewall lets it pass | CSRF/authorization | Check token/session/role; do not relax firewall. |
| Tenant A's data appears on Tenant B's URL | Broken ID canonicalization or cache key | Audit resource authorization and cache isolation. |
| Logs show malformed request lines breaking formatting | Unescaped control characters | Escape logs, limit captured data, and review parser. |
| Proxy enabled encoded slashes yet Java still rejects | Strict firewall operates independently of proxy | Verify each layer; never assume one layer's setting configures the whole stack. |
| Java allows encoded slashes yet public still returns 400 | Gateway or container rejects earlier | Stop opening more rules; inspect upstream behavior. |
| Switching to `DefaultHttpFirewall` removes error yet auth tests fail | Trust boundary/path matching shifted | Restore conservative policy and analyze root cause. |
| `HEAD`/`GET` produce different responses | Handler/proxy method semantics | Test exact method; do not treat HEAD as an absolute substitute for GET. |

### Eight-step resolution process

1. **Capture the actual request:** URL, HTTP method, scheme, host, status, and environment.
2. **Determine what the client encoded/normalized** before sending.
3. **Determine whether the gateway rewrote/re-parsed the URI** or returned a cached/error response.
4. **Determine whether the Servlet container** accepted the request and what path APIs it provided.
5. **Determine StrictHttpFirewall policy:** implementation, version, enabled setters, and `RequestRejectedException`.
6. **Determine security matcher, chain, and handler** selected when the request is accepted.
7. **Verify the final resource and permissions:** user/role/tenant, CSRF/session, caching.
8. **Apply a narrow fix, run regressions, and re-measure publicly**, without opening encoding rules in bulk.

## 20. Reactive/WebFlux: same URI problems, different APIs

The **SPRING_SECURITY_HTTP_PROTECTION** module covers both Servlet and Reactive, yet `StrictHttpFirewall` in this lesson is a **Servlet API**. WebFlux has **different** request and firewall abstractions that must be checked for your exact version.

| Purpose | Servlet | Reactive/WebFlux |
| --- | --- | --- |
| Request | `HttpServletRequest` | `ServerWebExchange`/`ServerHttpRequest` |
| Security chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Chain manager | `FilterChainProxy` | `WebFilterChainProxy` |
| Firewall API | `HttpFirewall` | `ServerWebExchangeFirewall` |
| Strict firewall | `StrictHttpFirewall` | `StrictServerWebExchangeFirewall` |
| Matcher | `RequestMatcher` | `ServerWebExchangeMatcher` |
| Header writer | `HeaderWriter`/`HeaderWriterFilter` | `ServerHttpHeadersWriter`/`HttpHeaderWriterWebFilter` |
| Testing | MockMvc/Servlet HTTP integration | WebTestClient/Reactive HTTP integration |

Do not use a Servlet `@Bean StrictHttpFirewall` expecting it to inspect requests in WebFlux. The need to reject encoded separators, backslashes, and invalid URIs still exists in the Reactive HTTP server/router, yet configuration and rejection responses must use version-appropriate Reactive APIs. Never assume all setters or defaults match across both stacks.

### 20.1. Reactive mechanisms also do not replace HTTP server validation

A `ServerWebExchange` is only created after Reactor Netty or the Reactive HTTP server processes the request according to its capabilities and config. A malformed request can be rejected before `WebFilterChainProxy`. Therefore mock `WebTestClient` tests do not replace HTTP integration tests through the Reactive server and public gateway.

## 21. Practice exercises

### Exercise A — Encoded slash in file ID

API `/files/{id}` receives `GET /files/teamA%2Freport.pdf`. Local client succeeds yet production returns `400`.

**Hint:** identify whether the proxy, Servlet connector, or firewall rejected it. Prefer IDs without slashes or use an explicit path/query structure. Never enable both `allowUrlEncodedSlash` and `allowUrlEncodedPercent` just for one request.

### Exercise B — Backslash through Windows storage

A handler receives `/files/teamA%5Creport.pdf` and builds a filesystem path directly from the URL string.

**Hint:** backslash can act as a separator on Windows filesystems. Use server-managed canonical resource IDs, verify root/ownership, and never concatenate raw URIs into paths.

### Exercise C — Double decoding

Client sends `/files/a%252Fb`; gateway decodes once, handler decodes again.

**Hint:** after two decodes it can become `/files/a/b`. Maintain one consistent parsing contract, never decode after authorization, and test both gateway and backend layers.

### Exercise D — Double slash in prefix path

`/admin//reports` is rejected by the firewall; the team adds `anyRequest().permitAll()`.

**Hint:** authorization does not run before the firewall. Never loosen permissions to fix a URI; investigate the reason for normalization/rejection.

### Exercise E — Encoded period and traversal

A resource resolver uses a path after decoding `/public/%2E%2E/internal`.

**Hint:** ensure resource identity/authorization cannot shift when dot segments appear. Avoid building filesystem paths directly from URLs and keep strict policies.

### Exercise F — NUL and control characters

A request containing `%00` or `%0A` causes logs to render abnormally.

**Hint:** the request may be rejected by the parser/firewall; log untrusted input with escaping and never log raw control chars or tokens.

### Exercise G — MockMvc differs from public response

Firewall unit test throws `RequestRejectedException`; production HTTP client receives `404` with no Spring Security logs.

**Hint:** different parser/proxy/path rewrite. Verify whether the real URL even reached Java rather than forcing every layer to return the exact same status.

### Exercise H — HSTS is right yet path authorization is wrong

Public HTTPS has full HSTS and CSP, yet an ordinary user can read an admin resource via path encoding.

**Hint:** response headers do not replace URL-based and resource-level authorization. Fix chain/matcher/handler consistency and add negative tests.

### Exercise I — Enabling one setter does not fix proxy 400

A developer enables `setAllowUrlEncodedSlash(true)` in Spring Security, yet NGINX still returns `400`.

**Hint:** the backend firewall cannot process requests rejected earlier by the edge. Inspect the gateway/container and consider redesigning the URI instead of relaxing multiple layers.

### Exercise J — Migrating an application to WebFlux

A team copies a Servlet `StrictHttpFirewall` bean verbatim into a Reactive application.

**Hint:** Reactive uses different APIs such as `ServerWebExchangeFirewall`. Evaluate URI handling and security matching against the actual Reactive HTTP server; never assume 1-to-1 equivalence for every option.

## 22. Production checklist

1. **Define an explicit URI grammar** for path segments, IDs, encoding, and Unicode.
2. **Keep `StrictHttpFirewall` strict by default** when there is no approved use case.
3. **Never place slashes/backslashes inside opaque path IDs** when another identifier works.
4. **Never decode URIs multiple times or decode further after authorization**.
5. **Never apply `URLDecoder` blindly to an entire URI path**.
6. **Do not treat every encoded URL as an attack**, yet evaluate encoded separators/control characters under explicit policies.
7. **Do not enable `setAllow...` in bulk** just to avoid HTTP 400.
8. **Maintain a conservative fallback security chain** and test unauthorized users against sensitive URLs.
9. **Check permissions on resource/tenant identity in the service**, not solely by raw path prefix.
10. **Verify Servlet path APIs, container versions, and proxy rewrites** across differing environments.
11. **Use unit tests for firewall rules**, MockMvc for chain/authorization, and HTTP integration tests for parsers/on-wire behavior.
12. **Monitor `RequestRejectedException` properly**, distinguishing container/gateway errors emitted before Java.
13. **Escape URIs/control characters when logging** and never log sensitive tokens/cookies/queries.
14. **Test CORS preflight, CSRF, sessions, and security headers** separately; they do not replace the firewall.
15. **Verify caching/redirects/HSTS/CSP on public responses** per each layer's ownership.
16. **Distinguish Servlet and Reactive APIs**, never using Servlet `StrictHttpFirewall` on WebFlux.
17. **Run regressions when changing Spring Security, containers, gateways, or URI parsers**, especially encoded slash/backslash/percent.
18. **Document rationale, owner, exception scope, and rollback plan** for every relaxation policy.

### References

- [Spring Security Reference — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html)
- [Spring Security Reference — Servlet Security Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security Javadoc — StrictHttpFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/StrictHttpFirewall.html)
- [Spring Security Javadoc — HttpFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/HttpFirewall.html)
- [Spring Security Javadoc — RequestRejectedException](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/RequestRejectedException.html)
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security Reference — Reactive HTTP Firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html)
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/)
- [RFC 3986 — URI: Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986)
- [OWASP — Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal)
- [Apache Tomcat — HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html)
- [Eclipse Jetty Documentation](https://jetty.org/docs/)
- [Undertow Documentation](https://undertow.io/undertow-docs/)
- [NGINX — ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html)
- [Spring Framework Reference — MockMvc](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-framework.html)
