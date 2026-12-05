# Unnormalized Paths and Differences Across Containers

## 1. Problem statement: one URL can have multiple interpretations

In the **Servlet Firewall** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, we need to protect the system from the moment an HTTP request is received until the right security chain is applied. This service also covers CSRF, CORS, security headers, CSP, HSTS, and session defenses; all of them depend on the request being routed and authorized accurately.

An application might define:

```text
/public/**  -> allow public viewing
/admin/**   -> ROLE_ADMIN only
```

With `GET /admin/reports`, policy selection is straightforward. Yet representations such as:

```text
/public/../admin/reports
/public/%2e%2e/admin/reports
/admin//reports
/admin;mode=view/reports
/admin%2Freports
/admin\reports
```

can raise a difficult question: **Do the Servlet container, reverse proxy, Spring Security matcher, and Spring MVC handler see the same path?**

If the protection layer identifies this as a request for `/public/**` while the downstream routing layer receives it as `/admin/**`, the authorization policy can be applied to **the wrong resource**. This is a class of *path interpretation mismatch* risk, not merely "special characters can be used in URLs".

Spring Security Servlet's `HttpFirewall`, particularly `StrictHttpFirewall` used by default in many modern versions, reduces this risk by **inspecting and rejecting unacceptable request representations before selecting `SecurityFilterChain`**.

This lesson focuses on **unnormalized paths and differences across Servlet containers**. Do not assume every URL variant in examples produces the same result across all versions of Tomcat, Jetty, Undertow, or NGINX. Distinguish **the path that actually reaches Java** from **the path the client typed**.

### Learning Outcomes

After this lesson, the learner can:

1. Distinguish HTTP request-target, `requestURI`, `contextPath`, `servletPath`, and `pathInfo`.
2. Recognize sources of ambiguity from dot segments, `//`, semicolons, encoded slashes, encoded dots, backslashes, and multi-layer decoding.
3. Explain why behavior can differ across Servlet containers, connector settings, and proxies/CDNs.
4. Describe how `FilterChainProxy` uses `HttpFirewall` before selecting a security chain, and the limits of normalization.
5. Design clearer URL rules instead of indiscriminately relaxing the firewall.
6. Write `StrictHttpFirewall` unit tests, MockMvc integration tests, and controlled checks through a real HTTP server.
7. Diagnose `400`, `401`, `403`, and `404` status discrepancies across environments without confusing them with CSRF, CORS, or header writer errors.

## 2. Five path representations to distinguish

In HTTP/1.1, the request-line contains the **request-target**, for example:

```http
GET /portal/admin/reports?year=2026 HTTP/1.1
Host: app.example.test
```

In HTTP/2/HTTP/3, the path is typically represented via `:path` and corresponding pseudo-headers/protocol structures rather than an HTTP/1.1 request-line. Regardless of protocol differences, upon reaching the Servlet container, the application observes the request through the Servlet API.

Important methods:

| API or concept | Example in app mounted under `/portal` | Meaning |
| --- | --- | --- |
| Request-target path | `/portal/admin/reports` | Path at the HTTP level intended by the client; may have been rewritten by a proxy before backend. |
| `request.getRequestURI()` | `/portal/admin/reports` | URI path representation provided by the Servlet container, **excluding query string**. |
| `request.getContextPath()` | `/portal` | Prefix where the web application is mounted. |
| `request.getServletPath()` | `/admin/reports` | Path portion corresponding to the servlet mapping; example assumes DispatcherServlet uses an appropriate mapping. |
| `request.getPathInfo()` | May be `null` | Additional portion after the servlet path if produced by the servlet mapping. |
| `request.getQueryString()` | `year=2026` | Query portion, separated from the path. |

The values above are **illustrative examples**, not a universal law that `servletPath` always equals "`requestURI` minus `contextPath`". Results also depend on Servlet mappings, how the container handles path parameters, and decoding.

### 2.1. `getRequestURI()` is not `getRequestURL()`

`getRequestURI()` gives the URI path from the request, excluding protocol, hostname, or query. `getRequestURL()` constructs a full URL based on the scheme, hostname, port, and request URI seen by the container.

When a reverse proxy or forwarded headers are present, the full URL reconstructed by Java may differ from the public URL. Do not use `getRequestURL()` as the "sole proof" of the original request-target before the proxy.

### 2.2. `getServletPath()` and `getPathInfo()` are affected by mappings

In Servlet, path splitting depends on mappings such as exact mapping, path-prefix mapping, or "/" mapping. A `DispatcherServlet` and another servlet can produce different `servletPath`/`pathInfo` pairs for identically shaped requests.

Illustrative example:

```text
Request URI:       /portal/api/orders/17
Context path:      /portal
Servlet mapping:   /api/*
Servlet path:      /api
Path info:         /orders/17
```

With "/" mapping in a typical Spring MVC application, the split can differ. Therefore, do not build authorization rules by **manually concatenating** path components without understanding the container's mapping.

### 2.3. Query differs from path

`/admin/report?file=a%2Fb` is not equivalent to `/admin/report/a%2Fb`.

- `%2F` in a **query value** can represent text data.
- `%2F` in a **path segment** can alter segment boundaries if decoded into `/`.

For data containing slashes, using a validated body or query parameter usually yields a more stable contract than trying to keep encoded slashes inside a path variable.

## 3. Normalization, decoding, and canonicalization are not the same thing

These three terms are often used interchangeably, yet must be distinguished:

- **Decoding**: converting percent-encoded representations into corresponding characters or bytes, such as `%2F` into slash under a defined rule.
- **Path normalization**: processing constructs like `.`, `..`, or repeated slashes to yield a consistent representation, or **rejecting** them as non-standard.
- **Canonicalization**: choosing a standard representation agreed upon by the application and system for a resource, accounting for encoding, Unicode, separator characters, case-sensitivity, and routing.

Not every layer automatically performs all three operations. In particular, **decoding once** and **decoding twice** are not equivalent:

```text
Initial string:     a%252Fb
After one decode:   a%2Fb
After two decodes:  a/b
```

If the gateway decodes only once while a downstream component decodes again, a slash character can appear **later than the security matching step**. This is why permissions should not be determined solely by a path string processed under assumptions.

### 3.1. Dot segments

Conceptually in URI paths, `.` and `..` can indicate segments processed per URI reference rules. However, whether they are stripped, rejected, or preserved at each layer depends on the client, proxy, container, and framework.

Example:

```text
/public/../admin/report
```

One layer may treat this path as unnormalized and return `400`; another layer may normalize it to `/admin/report`. **Never rely on "it starts with /public"** to grant access if a subsequent layer could resolve it to an admin resource.

### 3.2. Repeated slashes

```text
/admin//report
```

`//` may be preserved, collapsed into a single slash, or rejected. For pattern-based matchers, this can affect both **chain selection** and routing in Spring MVC.

A proxy change from "preserve slashes" to "merge slashes" must be treated as a change that can impact URL security, not merely a routing optimization.

### 3.3. Backslashes

```text
/admin\report
/admin%5Creport
```

Backslash is not a standard HTTP URL path segment delimiter like slash, yet some systems or libraries may treat it similarly to slash. Never assume `\` is harmless across every container/proxy. Typically these representations should be rejected unless the service has a thoroughly analyzed legitimate requirement.

## 4. Semicolons: the classic case of Servlet container differences

The `;` character in a path can denote a **path parameter** or **matrix variable**:

```text
/products;color=red/42
```

In practice, Servlet containers/frameworks can differ in how path parameters appear in `requestURI`, `servletPath`, and `pathInfo`. **The Servlet specification and individual container behaviors do not guarantee every security matcher receives the exact same string after semicolon handling**.

Suppose there is a rule:

```text
/admin/** -> require ADMIN
```

and a request:

```text
/admin;view=compact/reports
```

One component might strip `;view=compact` when identifying the segment, while another treats it as part of the segment. If the security chain selection step and the controller disagree, there is a risk of applying the wrong policy.

This is one reason `StrictHttpFirewall` typically **rejects semicolons by default**.

### 4.1. Why are matrix variables not automatically a reason to enable semicolons?

If a project truly needs matrix variables, the solution is not merely:

```java
StrictHttpFirewall firewall = new StrictHttpFirewall();

// Consider only after evaluating the entire request path.
firewall.setAllowSemicolon(true);
```

A setter only changes the firewall policy; it **does not force** the gateway, Servlet container, Spring MVC router, and security matcher to agree on how path parameters are stripped.

Verify:

1. Are matrix variables a clearly documented API requirement?
2. Do those URLs go through reverse proxy rewrites or CDN cache keys?
3. What are the actual `servletPath`/`pathInfo` values on each container?
4. Which security chain matcher applies with semicolons present?
5. Which controller/handler actually processes the request and enforces authorization on which resource?
6. Are there negative test cases to prevent bypassing `/admin/**` rules or accessing out-of-scope resources?

Without a real need, **keeping the default rejection** makes consistency far easier to maintain.

### 4.2. Do not "sanitize" by simply deleting semicolons

Anti-pattern:

```java
// DO NOT use simple string replacement to normalize request paths.
String path = request.getRequestURI().replace(";", "");
```

This example can turn `/admin;view=compact` into `/adminview=compact`, an entirely different resource. "Deleting strange characters" is not safe canonicalization. Define the allowed URI grammar, use compatible parsers/routers, and reject out-of-contract representations.

## 5. Encoded slash: a divergence case between gateway and Servlet container

Suppose a client sends:

```http
GET /files/tenantA%2Freport.pdf HTTP/1.1
Host: app.example.test
```

One layer may keep `%2F` as data within a segment, while another decodes it into a slash:

```text
Representation A: /files/tenantA%2Freport.pdf
Representation B: /files/tenantA/report.pdf
```

These two representations can lead to **two different resource selections**. If app authorization depends on tenant path structure, the discrepancy can be severe.

**There is no durable default lookup table across all versions** like "Tomcat always decodes `%2F`, Jetty always keeps `%2F`, Undertow always rejects". Outcomes vary by version, connector, route, how requests are constructed, and security configuration.

### 5.1. Questions to ask when encountering encoded slashes

| Question | Where to verify |
| --- | --- |
| Does the HTTP client preserve `%2F` in the path? | HTTP trace or controlled client test. |
| Does the gateway forward the raw string or decode/rewrite it? | Gateway configuration and escaped logs. |
| Does the Servlet connector allow or reject encoded slashes? | Documentation/settings for the running container version. |
| What is `getRequestURI()` after the container? | Controlled observation in backend/staging. |
| How are `getServletPath()`/`getPathInfo()` split? | Servlet mapping and real container. |
| Does `StrictHttpFirewall` still see a dangerous representation? | Unit + integration tests per version. |
| Do the security matcher and controller select the same resource? | Integration tests covering authorization and routing. |

If the answers differ across layers, **do not use `setAllowUrlEncodedSlash(true)` as a first fix**.

### 5.2. How should API IDs containing slashes be designed?

An ID that genuinely contains a slash is usually better served by:

- Using an opaque identifier without URL separator characters.
- Using a query parameter or request body with clear validation/schema.
- Splitting the ID's parts into **semantically distinct** path segments, rather than pretending the entire slash-containing string is one segment.

Only use encoded slashes in paths when mandated by a protocol contract and proven **end-to-end** across all infrastructure.

## 6. Double encoding and encoded dots: risks of multi-pass decoding

Suppose the request path contains:

```text
/public/%252e%252e/admin
```

One decoding pass can yield:

```text
/public/%2e%2e/admin
```

A subsequent decoding pass at another layer can become:

```text
/public/../admin
```

At that point, dot-segment normalization can turn the path into a different resource. **The key issue is not the specific payload**, but one layer inspecting a string before another layer materializes special characters.

### 6.1. Do not validate a path first and then decode uncontrolled afterward

Anti-pattern:

```java
// DO NOT treat this as a safe authorization flow.
String raw = request.getRequestURI();

if (raw.startsWith("/public/")) {
    String decodedLater = java.net.URLDecoder.decode(
        raw, java.nio.charset.StandardCharsets.UTF_8);
    // Use decodedLater to route or access files
}
```

`URLDecoder` is designed for `application/x-www-form-urlencoded` rules and should not be applied blindly to an entire URI path: `+` also has different semantics than in ordinary URI paths. The example also violates ordering by **checking permissions first and decoding afterward**.

A safer approach is using a router/framework with defined URI handling and enforcing authorization **on the resource or ID parsed and validated once under a clear contract**. Never decode again manually after the security chain has already made authorization decisions on a different representation.

### 6.2. Unicode normalization is also a boundary

For systems using filenames, slugs, or paths containing Unicode, multiple character sequences can look identical in the UI yet differ in bytes/code points. Alongside URL encoding, storage and service layers may apply their own Unicode normalization or case-folding.

`StrictHttpFirewall` **does not replace** a canonical resource identity strategy. For tenant/user resources, clearly define ID rules, compare identities against server-side data, and avoid granting permissions solely from self-assembled path strings.

## 7. Why can each Servlet container return different results?

Spring Security operates on the **Servlet API**, not directly on raw TCP/TLS bytes. Before reaching Java, an HTTP request has already passed through the container's HTTP connector and parser.

Differences can arise at:

1. **Request parsing:** are unusual characters or invalid percent-encodings accepted in the URI?
2. **Encoded separator policy:** are `%2F` and `%5C` preserved, decoded, or rejected?
3. **Normalization:** at what stage are dot segments, repeated slashes, and path parameters handled?
4. **Servlet mapping:** how `contextPath`, `servletPath`, and `pathInfo` are computed.
5. **Character decoding:** how encodings, invalid characters, or multi-byte sequences are handled.
6. **Request rejection:** do statuses and error bodies produced by the container pass through Spring Security's filter registration?
7. **Configuration/version:** connector options, runtime flags, framework integration, and security patches.

### 7.1. Tomcat, Jetty, Undertow: comparing properly

| Container | Places to inspect | What **not to claim by default** |
| --- | --- | --- |
| **Tomcat** | Connector settings related to URI, encoded solidus/backslash, version/Servlet mapping. | "Tomcat always decodes encoded slash" or "Tomcat always returns 400". |
| **Jetty** | URI compliance mode, normalization, ambiguous path handling, and version. | "Jetty accepts every encoded path" or "Jetty behaves like Tomcat". |
| **Undertow** | URL decoding, encoded slash handling, options on HTTP listener/server, and version. | "Undertow always preserves encoding" or "Undertow replaces the firewall". |
| **Gateway in front of container** | URI rewrite, percent decode, slash merge, routing, WAF, and cache. | "The backend definitely sees the exact URI the browser sent". |

Exact setting names change across product versions and Spring Boot embeddings. Never copy an option from an article for an older version into current production without verifying the documentation of the **running container**.

### 7.2. What does the Servlet specification guarantee and not guarantee?

The Servlet API defines methods for accessing the request path, servlet mapping, and context. However, applications should not assume every HTTP server **preserves the raw request-target string** across all Servlet APIs, especially with path parameters and abnormal URLs.

Portions of path data may already be processed before a Servlet filter gets a chance to read them. Thus **`MockHttpServletRequest` does not fully simulate connector semantics**. Unit tests only prove behavior for the request object you construct yourself.

### 7.3. Differences due to configuration, not just container name

Two environments both running Tomcat, where one enables reverse proxy rewriting or upgrades the connector version, can process URIs differently. Two Spring Boot applications with different dependencies/containers can also react differently even with identical Java security configuration.

When comparing local and staging, gather:

- Container name **and version**.
- Spring Framework / Spring Security version.
- Servlet API version and servlet mappings.
- Relevant HTTP connector settings.
- Gateway/CDN/ingress behavior.
- Actual URL/method, status, and rejection logs.
- Whether `StrictHttpFirewall` configuration has been customized.

## 8. Position of `HttpFirewall` inside `FilterChainProxy`

A request passing through Spring Security Servlet typically follows this diagram:

```mermaid
flowchart TD
    A[HTTP request from container] --> B[DelegatingFilterProxy]
    B --> C[FilterChainProxy]
    C --> D[HttpFirewall.getFirewalledRequest]
    D --> E{Valid?}
    E -->|No| X[RequestRejectedException]
    E -->|Yes| F[FirewalledRequest]
    F --> G[SecurityFilterChain matcher]
    G --> H[Security filters: auth, CSRF, headers, authorization]
    H --> I[DispatcherServlet / handler]
    I --> J[Response]
    X --> K[Request rejection handling]
```

**Architectural invariant:** the firewall inspects the request **before** `SecurityFilterChain` matchers decide the chain.

### 8.1. The firewall generally rejects rather than silently transforming URLs

`StrictHttpFirewall` is intentionally strict toward URLs failing policy; it is not a "URL repair service" converting all ambiguous forms into canonical paths.

Another implementation, `DefaultHttpFirewall`, has different historical behaviors. Do not switch implementations just because Strict rejects a URL valid in business intent; doing so alters the trust boundary and requires careful evaluation.

### 8.2. `FirewalledRequest` and `reset()`

`HttpFirewall.getFirewalledRequest(request)` returns a `FirewalledRequest` when the request is accepted. This wrapper is used during security matching and provides a `reset()` mechanism to restore the request view at the appropriate scope.

Do not assume the wrapper "sanitized" the URI so controllers and storage can skip validation. The goal is **safe, consistent matching**, not replacing application-level resource ID checks.

### 8.3. `permitAll` cannot fix a firewall rejection

If a URL is rejected by the firewall, adding:

```java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/public/**").permitAll());
```

will not let the request pass the firewall; authorization has not even executed. You must identify **why the request is invalid** or why the container/proxy produced an unexpected URI.

## 9. Decision table: which URLs belong in the API contract?

An API should publish a clear URI grammar. For example:

| Category | Recommendation | Rationale |
| --- | --- | --- |
| Identifying path segment | Opaque ID or safe slug, no encoded separators needed. | Matchers, routers, and cache keys stay consistent. |
| Data containing slashes | Use validated query/body or deliberate path segment structure. | Independent of whether `%2F` gets decoded. |
| Matrix variables | Avoid unless needed; if needed, specify and test end-to-end. | `;` can cause path parameter discrepancies. |
| Unicode slugs | Specify encoding and normalization; derive permissions from canonical server-side ID. | Prevents visually identical strings from pointing to different resources. |
| Dot segments | Exclude from published business URLs. | Avoids stacked path normalization steps. |
| Repeated slashes | Normalize in URL generators/clients; test abnormal requests. | Prevents matchers from miscounting segments. |
| User-supplied URLs | Never pass directly into redirect `Location` or file access. | Reduces open redirect and path traversal risks. |
| API behind proxy prefix | Document public path and backend mapping separately. | Ensures security matchers align with the path backend actually receives. |

**Do not solve path confusion by "allowing all URLs and checking in the controller".** Some requests may already enter an **inappropriate** security chain before reaching the controller.

## 10. Spring Security Servlet configuration: do not relax the firewall solely for compatibility

Modern Spring Security usually includes a default firewall. When an intentional change is needed, it can be configured via `WebSecurityCustomizer` at the `WebSecurity` level.

The following example **does not relax semicolons/encoded slashes**, only illustrating where to place policy and a common method allowlist:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.configuration.WebSecurityCustomizer;
import org.springframework.security.web.firewall.StrictHttpFirewall;

@Configuration
class FirewallConfiguration {

    @Bean
    WebSecurityCustomizer webSecurityCustomizer() {
        return web -> {
            StrictHttpFirewall firewall = new StrictHttpFirewall();

            firewall.setAllowedHttpMethods(List.of(
                "GET", "HEAD", "POST", "PUT",
                "PATCH", "DELETE", "OPTIONS"
            ));

            // Do not enable allowSemicolon/allowUrlEncodedSlash
            // unless there is specific design and approval.
            web.httpFirewall(firewall);
        };
    }
}
```

If the version in use already provides this allowlist by default, **there is no need to redefine it**. The configuration above is an illustrative Spring Security 6.x sample. Always verify runtime behavior/version before applying.

### 10.1. Why not use `HttpSecurity.addFilterBefore(...)`?

A filter added with `HttpSecurity.addFilterBefore(...)` sits **inside an already selected security chain**. Meanwhile, `HttpFirewall` participates **before the chain selection step** inside `FilterChainProxy`.

Adding a custom filter after chain selection cannot replace the function of preventing path ambiguity at the **pre-matcher** boundary.

### 10.2. Risks of relaxing setters

```java
StrictHttpFirewall firewall = new StrictHttpFirewall();

// ANTI-PATTERN if the sole purpose is making 400 errors disappear:
// firewall.setAllowSemicolon(true);
// firewall.setAllowUrlEncodedSlash(true);
// firewall.setAllowBackSlash(true);
// firewall.setAllowUrlEncodedDoubleSlash(true);
// firewall.setAllowUrlEncodedPercent(true);
```

These setters in supported versions can broaden accepted requests; **they are not a checklist to enable for every application**. Allowing encoded slashes in Spring Security still does not guarantee the gateway/container accepts or handles them identically.

If there is a requirement for matrix variables, encoded separators, or unusual path syntax, design **a narrow exception** with security review and anti-wrong-chain tests rather than enabling setters in bulk and checking only status 200.

## 11. A two-security-chain example to see the consequences of path mismatch

Suppose an application has one dedicated admin chain and one fallback chain:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.writers.StaticHeadersWriter;

@Configuration
class SecurityChainDemoConfig {

    @Bean
    @Order(1)
    SecurityFilterChain adminChain(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/admin/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().hasRole("ADMIN"))
            .httpBasic(Customizer.withDefaults())
            .headers(headers -> headers.addHeaderWriter(
                new StaticHeadersWriter("X-Demo-Chain", "admin")));
        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain siteChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**").permitAll()
                .anyRequest().authenticated())
            .httpBasic(Customizer.withDefaults())
            .headers(headers -> headers.addHeaderWriter(
                new StaticHeadersWriter("X-Demo-Chain", "site")));
        return http.build();
    }
}
```

`X-Demo-Chain` is a **diagnostic header**, not a standard security header; use it only to observe chain selection in a learning environment and then remove it. Production configurations must preserve CSRF, CORS, session, authentication, and header policies per actual requirements.

### 11.1. What must hold true for normal requests?

| Request | Firewall | Expected chain | Authorization |
| --- | --- | --- | --- |
| `GET /public/info` | Accept | SITE | `permitAll`. |
| `GET /admin/reports` | Accept | ADMIN | Requires ADMIN role. |
| `GET /profile` | Accept | SITE | Requires authentication. |
| `GET /public/../admin/reports` | Must be handled under strict policy; may be rejected at firewall or an earlier layer. | Must never accidentally inherit public permissions. | Do not use status 200 as sufficient proof. |
| `GET /admin;v=1/reports` | Typically rejected by strict policy. | Should not fall into SITE in a way that bypasses checks. | Do not relax semicolons without review. |

For abnormal URLs, the exact status result depends on **container, firewall version, and handler**; what matters is never letting a request be interpreted as a sensitive resource after inheriting a public policy.

### 11.2. Protecting resources requires more than a path prefix

Even when `/admin/**` is properly protected, an API like `GET /files/{id}` still needs to check whether the user is authorized to view that specific file `id`. Path normalization protects chain selection; it **does not replace object-level authorization** or tenant/user ownership checks.

## 12. Unit testing `StrictHttpFirewall` with controlled request objects

Unit tests directly verify the firewall **against the Servlet request representation you construct**, without needing an HTTP connector.

Example using JUnit 5, `spring-test`, and `spring-security-web`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.firewall.FirewalledRequest;
import org.springframework.security.web.firewall.RequestRejectedException;
import org.springframework.security.web.firewall.StrictHttpFirewall;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ServletPathFirewallTest {

    private final StrictHttpFirewall firewall = new StrictHttpFirewall();

    private MockHttpServletRequest request(String uri) {
        var request = new MockHttpServletRequest("GET", uri);
        request.setServletPath(uri);
        return request;
    }

    @Test
    void acceptsCanonicalPath() {
        FirewalledRequest safe =
            firewall.getFirewalledRequest(request("/admin/reports"));

        assertEquals("/admin/reports", safe.getServletPath());
        safe.reset();
    }

    @Test
    void rejectsSemicolonByDefault() {
        assertThrows(RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(
                request("/admin;v=1/reports")));
    }

    @Test
    void rejectsUnnormalizedDotSegment() {
        assertThrows(RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(
                request("/public/../admin/reports")));
    }

    @Test
    void rejectsEncodedSlashUnderStrictPolicy() {
        assertThrows(RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(
                request("/files/a%2Fb")));
    }
}
```

**Explanation of limitations:** Mock requests are created with `requestURI` and `servletPath` set by the test itself. A real container may reject the request before creating an `HttpServletRequest`, or supply a differently processed `servletPath`. If an ambiguous-URL test produces unexpected results after a version upgrade, check the actual `StrictHttpFirewall` policy and the representation constructed by the test.

### 12.1. Independently testing paths with double slashes

An additional test:

```java
@Test
void rejectsDoubleSlashWhenPathIsNotNormalized() {
    assertThrows(RequestRejectedException.class,
        () -> firewall.getFirewalledRequest(
            request("/admin//reports")));
}
```

This matches the expectation under strict policy in commonly used versions. Do not infer from the unit test that an HTTP client will deliver raw `//` unchanged through a proxy or container.

### 12.2. Comparing raw URI and servletPath in mocks

A mock request test helps learners see that path splitting is **part of the input** the firewall receives:

```java
@Test
void canonicalContextPathCanBeAccepted() {
    var request = new MockHttpServletRequest(
        "GET", "/portal/admin/reports");

    request.setContextPath("/portal");
    request.setServletPath("/admin/reports");

    FirewalledRequest safe = firewall.getFirewalledRequest(request);

    assertEquals("/portal/admin/reports", safe.getRequestURI());
    assertEquals("/admin/reports", safe.getServletPath());
    safe.reset();
}
```

This test does not attempt to simulate complex servlet mappings; it illustrates that **context path and servlet path are not the same string**. To see how a real container populates those values, test through the exact Servlet container version.

### 12.3. Do not mix firewall unit tests with HTTP status assertions

`assertThrows(RequestRejectedException.class, ...)` proves the firewall rejects the request object. It **does not prove a real client always receives `400`**. A `RequestRejectedHandler` layer may turn the exception into a response, while a gateway/container may emit an error before Spring Security.

Tests should separate **firewall rules** from **final HTTP endpoint behavior**.

## 13. Integration testing with MockMvc: right chain and right permissions

A test controller:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class SecurityRoutingDemoController {

    @GetMapping("/public/info")
    String publicInfo() {
        return "public-ok";
    }

    @GetMapping("/admin/reports")
    String adminReports() {
        return "admin-ok";
    }
}
```

MockMvc example, assuming `SecurityChainDemoConfig` is loaded in the test context:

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
class SecurityPathRoutingIntegrationTest {

    @Autowired MockMvc mvc;

    @Test
    void publicRequestUsesSiteChain() throws Exception {
        mvc.perform(get("/public/info"))
            .andExpect(status().isOk())
            .andExpect(header().string("X-Demo-Chain", "site"));
    }

    @Test
    void adminRequestNeedsAdminRole() throws Exception {
        mvc.perform(get("/admin/reports")
                .with(user("editor").roles("USER")))
            .andExpect(status().isForbidden())
            .andExpect(header().string("X-Demo-Chain", "admin"));

        mvc.perform(get("/admin/reports")
                .with(user("owner").roles("ADMIN")))
            .andExpect(status().isOk())
            .andExpect(header().string("X-Demo-Chain", "admin"));
    }
}
```

`user(...)` belongs to `spring-security-test`. The test assumes MockMvc is configured with Spring Security filters and the sample controller returns the expected status. If the test context contains other security configurations, results will differ; never add extra chains with overlapping matchers in a production application just to make an example work.

The key is testing all of:

- **Chain selection**: the marker header proves which chain was selected in the test.
- **Authorization**: an under-privileged user cannot access the admin resource.
- **Baseline security headers**: you can add assertions for `nosniff` and appropriate policies.
- **Correct route**: the controller actually receives the protected canonical URL.

### 13.1. Do not hardcode `400` for every rejected URL in MockMvc

`MockMvc` can pass requests through filters without simulating the container's entire HTTP parser; `RequestRejectedException` may also be thrown directly or converted into an HTTP status by a handler depending on configuration.

Therefore a test like:

```java
// Illustrates the idea; NOT a general expectation for every test context.
// mvc.perform(get("/public/../admin/reports"))
//    .andExpect(status().isBadRequest());
```

may fail because the test framework handles the exception differently. **Unit tests verify rejection** at `StrictHttpFirewall`, whereas **HTTP server integration tests** verify on-wire statuses/headers of a real container.

### 13.2. Mock data cannot prove container behavior

A mock test can set `servletPath` however the author likes. Yet a real container might reject an abnormal URL before filter registration or populate a different `servletPath`. Path interpretation bugs caused by **cross-layer mismatch** must be verified using a real HTTP server and proxy matching production/staging configuration.

## 14. Testing through a real Servlet container and gateway

### 14.1. Three points to compare

```mermaid
sequenceDiagram
    participant C as Test HTTP client
    participant G as Gateway / Ingress
    participant T as Tomcat / Jetty / Undertow
    participant S as Spring Security
    C->>G: Public URI chosen for testing
    G->>T: URI after rewrite / normalization
    T->>S: HttpServletRequest (if accepted)
    S->>S: StrictHttpFirewall then select chain
    S-->>T: Response or RequestRejectedException
    T-->>G: Backend response
    G-->>C: Public response
```

A proper test must answer:

1. **Which request-target did the HTTP client send?**
2. **Which upstream path did the gateway forward?**
3. **Did the container accept or reject? If accepted, what do the Servlet path APIs return?**
4. **Did the firewall accept or throw `RequestRejectedException`?**
5. **If accepted, which chain and controller were selected?**
6. **What status and headers did the client finally observe?**

### 14.2. Using curl in a controlled manner

For a normal endpoint:

```bash
curl -sS -D - -o /dev/null \
  https://staging.example.test/admin/reports
```

For a URL containing dot segments, many HTTP clients **normalize it themselves before sending**. `curl` has a `--path-as-is` option to avoid client-side stripping of dot segments; run only against staging **that you own or are authorized to test**, under an approved scenario:

```bash
curl --path-as-is -sS -D - -o /dev/null \
  'https://staging.example.test/public/../admin/reports'
```

The command above is a test for **observing defense policy**, not a guarantee that the request will reach Java in that exact form. The gateway or Servlet container may still alter the URI or reject the request. Do not send bursts of abnormal requests to production or third-party systems.

On Windows PowerShell you can use `curl.exe` and replace `/dev/null` with `NUL`. Never put real session cookies or Authorization tokens into examples or public logs.

### 14.3. Do not look only at the status code

| Observed status | Possibilities to distinguish |
| --- | --- |
| `200` | Request may have reached the right route, **or** been rewritten to another resource. Verify handler/authorization. |
| `301/302/308` | Gateway or app redirected; inspect `Location` and the subsequent request. |
| `400` | Proxy, container parser, `RequestRejectedHandler`, or another component. |
| `401` | Authentication entry point; the firewall may have accepted the request. |
| `403` | Authorization or CSRF, not a firewall rejection by default. |
| `404` | No matching route, or mis-rewritten path; does not prove firewall blocked it. |
| `502/503` | Gateway/upstream error; backend may not have received the request. |

**Having `RequestRejectedException` in backend logs** is stronger evidence of Spring Security firewall rejection than merely observing HTTP `400` on a public URL. However, logging also requires a correlation ID and escaping of untrusted request data.

### 14.4. Checking headers on early rejection errors

`HttpFirewall` runs before chain selection; `HeaderWriterFilter` belongs to the selected chain. Thus very early rejection responses may **not receive full backend CSP/XFO/HSTS**.

If the organization requires baseline security headers on all public error responses, design the policy at the component capable of emitting that error (container, gateway, or edge), avoiding conflicting CSP/HSTS from two layers.

## 15. Changes when switching containers or upgrading Spring Boot

When an application moves from Tomcat to Jetty, from an embedded server to an external container, or upgrades Spring Boot/Spring Security, treat **URI acceptance and path matching** as a security regression area.

### 15.1. Pre- and post-upgrade checklist

| Criterion | Before upgrade | After upgrade |
| --- | --- | --- |
| Servlet container and connector settings | Record version, URI handling config. | Verify new version/behavior. |
| Spring Security firewall | `StrictHttpFirewall` or custom implementation? | Review defaults and changed setters. |
| Security chain selection | Matchers and `@Order` ordering. | Confirm API/WEB/admin still enter the right chains. |
| Servlet mapping | `contextPath`, `servletPath`, `pathInfo`. | Verify on the real container. |
| Encoded slash, semicolon, dot segment | Approved staging test matrix. | Compare status, handler, rejection, and resource identity. |
| Proxy path rewriting | Prefix stripping, URI normalization. | Verify the path arriving at backend did not change unexpectedly. |
| Error responses | `RequestRejectedException`/container `400`. | Track changes in error handler and headers. |
| CSRF/CORS/authorization | Positive and negative tests per policy. | Confirm no bypass via URL representation. |

### 15.2. Do not use "HTTP 200" alone as the success criterion

If after enabling `setAllowSemicolon(true)`, `/admin;v=1/reports` returns `200`, questions still remain:

- Which users can access it?
- Did the ADMIN or SITE chain actually run?
- Which resource did the controller receive?
- Is there any mis-routed proxy/cache entry?
- Do any similar paths accidentally inherit `permitAll`?
- Will another container continue processing it identically on deployment?

Only when those questions are answered with concrete tests is there sufficient basis to evaluate the change.

## 16. How do CORS, CSRF, security headers, and sessions relate?

The URL normalization topic focuses on **request input**; it must not replace other defense layers of the service.

### 16.1. CSRF and authorization

A `POST /admin/report` with a canonical path may pass `StrictHttpFirewall` yet be rejected by `CsrfFilter` for missing a CSRF token. It may also be denied by authorization due to missing roles. Do not relax the firewall to fix CSRF `403`s, and do not disable CSRF to make unnormalized URLs work.

### 16.2. CORS preflight

A browser can send `OPTIONS /api/orders` before a cross-origin POST request. If the service narrows its HTTP method allowlist and omits `OPTIONS`, preflight can be rejected before the CORS processor handles it.

That is **a different failure mode** from encoded slashes: both occur before authorization, but the reason is method policy, not path normalization. Check preflight, Origin, `Access-Control-Request-*`, and CORS configuration instead of arbitrarily adding wildcard CORS.

### 16.3. Response security headers/CSP/HSTS

A `200` response from a controller can receive `X-Content-Type-Options`, CSP, and HSTS if HTTPS applies. A request rejected by the container/firewall before the chain may lack those headers. This alone does not prove the firewall is malfunctioning.

HSTS concerns the **public HTTPS host**, not a mechanism to stop request path traversal. CSP controls certain browser behaviors, not server-side path confusion.

### 16.4. Session and multi-tenant resources

Even with a canonical path, an endpoint `GET /files/{id}` must verify that file `id` belongs to an authorized tenant/user. Session cookies must carry proper attributes (`Secure`, `HttpOnly`, `SameSite`) along with dedicated session fixation/logout handling.

**Do not treat a canonical path as proof of resource ownership.** An authenticated user can still access the wrong resource if object-level authorization is missing.

## 17. Distinguishing Servlet from Reactive/WebFlux

This lesson covers **Servlet containers** and Spring Security Servlet's `StrictHttpFirewall`. Even though the module covers both Servlet and Reactive, never carry Servlet APIs verbatim into WebFlux.

| Topic | Servlet | Reactive/WebFlux |
| --- | --- | --- |
| Request abstraction | `HttpServletRequest` | `ServerWebExchange` / `ServerHttpRequest` |
| Path APIs | `requestURI`, `contextPath`, `servletPath`, `pathInfo` | Reactive path abstractions have no equivalent servlet mapping. |
| Security chain | `SecurityFilterChain` / `FilterChainProxy` | `SecurityWebFilterChain` / `WebFilterChainProxy` |
| Firewall under discussion | `HttpFirewall` / `StrictHttpFirewall` | Not the same Servlet `StrictHttpFirewall` API. |
| Matcher | `RequestMatcher` | `ServerWebExchangeMatcher` |
| HTTP server | Servlet container (Tomcat/Jetty/Undertow depending on runtime) | Reactive server (Reactor Netty/Jetty/etc. depending on runtime) |
| Security header writer | `HeaderWriter` / `HeaderWriterFilter` | `ServerHttpHeadersWriter` / `HttpHeaderWriterWebFilter` |
| Testing | MockMvc + embedded Servlet server | WebTestClient + Reactive server/edge tests |

WebFlux still has to address risks of **URI decoding, divergent routing/path matching across layers, and resource access permissions**. However, do not assume there is a reactive `StrictHttpFirewall` with identical setters/defaults. Use the right model and tools for the stack, and verify URI handling of the actual HTTP server.

## 18. Diagnosing from real-world symptoms

| Symptom | Possible cause | Investigation approach |
| --- | --- | --- |
| URL with `;` returns `400` locally but `404` on staging | Container/gateway treats it differently; firewall may see a different path. | Inspect raw URI and Servlet path APIs in each environment. |
| `%2F` passes on one server, rejected on another | Different connector URI settings/decoder/firewall. | Compare versions and settings; consider redesigning IDs without slashes. |
| `RequestRejectedException` before authorization logs | Firewall rejects before chain selection. | Do not fix with `permitAll`; find the reason for rejection. |
| A URL enters the wrong chain after rewrite | Proxy stripped prefix or decoded path differently. | Observe backend path, matchers, and `@Order`. |
| Encoded slash still returns `400` after enabling setter | Layer before Spring Security rejected it. | Check gateway and Servlet parser before relaxing further. |
| Mock unit test passes, HTTP endpoint behaves differently | Mock sets `servletPath` manually; container normalizes differently. | Test on embedded server/ingress matching the real version. |
| Client reports `404` even though backend has handler | Public path does not map properly after rewrite, or path parameter issue. | Compare client URL, upstream URI, and handler mapping. |
| `GET /admin` gets `401`, while path with `..` returns `400` | Two different layers rejecting. | Distinguish authentication from firewall/parser rejection. |
| `POST` returns `403` yet path is valid | CSRF/authorization. | Check token/permissions; do not change firewall. |
| CORS preflight fails after changing allowed methods | `OPTIONS` removed or wrong CORS config. | Test OPTIONS, origin/method/headers. |
| Security headers missing only on `400` errors | Response created before `HeaderWriterFilter`. | Design error policy at the response-emitting layer if needed. |
| Multiple equivalent URLs lead to multiple cache entries | Gateway/CDN cache key is not canonically consistent. | Define canonical URL/redirect or rejection policy. |
| Unicode slug fails only on one OS/container | Inconsistent normalization/case folding/encoding. | Define canonical ID and test storage/router. |
| Team switches to `DefaultHttpFirewall` to eliminate errors | Trust boundary changed without evaluation. | Revisit API URIs, strict policy, and tests. |
| A URL looks valid in browser yet curl differs | Client normalizes or encodes paths itself. | Check actual request-target, `--path-as-is` on staging, and logs. |
| Logs contain weird URIs breaking multiple lines | Log injection from unescaped input. | Escape/control logs; avoid logging sensitive tokens/queries. |

### Seven-step diagnostic process

1. **Describe the actual request:** URL, method, host, query, scheme, auth context, and client.
2. **Identify status and response-emitting layer:** edge, container, firewall, auth/CSRF, or handler.
3. **Observe the path at each hop:** client request-target, gateway upstream path, Servlet `requestURI`/`contextPath`/`servletPath`/`pathInfo`.
4. **Inspect firewall policy:** implementation, version, which setters are enabled, is `RequestRejectedException` present?
5. **Inspect chain and resource:** which matcher matched, what authorization applied, which resource did the controller access?
6. **Fix the smallest root cause:** URL contract, proxy rewrite, connector config, or a reviewed firewall exception.
7. **Regression test:** both canonical and abnormal inputs, local/staging/real container, auth/CSRF/CORS, and public headers.

## 19. Practice exercises

### Exercise A — requestURI differs from servletPath

`GET /portal/api/orders/17` has context path `/portal`, servlet mapping `/api/*`. Why can `requestURI` be `/portal/api/orders/17` while `servletPath` is only `/api`?

**Hint:** `requestURI` represents the URI path, whereas `servletPath` depends on the servlet mapping; you cannot determine authorization by comparing those two strings without considering `pathInfo` and context path.

### Exercise B — ambiguous public route

A client sends `/public/../admin/reports`. One layer normalizes to `/admin/reports`; another sees the `/public` prefix.

**Hint:** never grant a request public policy solely from a raw URI prefix. Keep strict rejection or ensure an approved canonicalization pipeline runs **before permission selection**.

### Exercise C — semicolon in matrix variables

An application wants to support `/products;color=red/42`. After enabling `setAllowSemicolon(true)`, a `200` test passes.

**Hint:** not sufficient. Test security chain selection, authorization, route identity, proxy path rewrites, and semicolon variants on admin routes.

### Exercise D — encoded slash when switching containers

Tomcat on staging rejects `/files/a%2Fb` while another environment lets it pass.

**Hint:** inspect connector/version and the actual path entering Java. Do not assume fixed behavior by container name; prefer designing IDs without slashes.

### Exercise E — client self-normalizes

A QA calls `https://app.example.test/public/../admin` with an HTTP client and observes `401` instead of `400`.

**Hint:** the client may strip `..` itself before sending. Verify the actual request-target; try `curl --path-as-is` on authorized staging and compare per-hop logs.

### Exercise F — double decoding

The gateway sees `%252e%252e`, and the container/framework materializes `..` at a later step.

**Hint:** prevent checking first and decoding uncontrolled later. Target resources must have canonical identifiers and be protected by server-side authorization.

### Exercise G — unit test and real server differ

A mock test sets `servletPath` to the raw string so the firewall rejects it; the real embedded container returns `400` right from the parser.

**Hint:** both can be right at their respective layers. Unit tests prove firewall behavior for mock inputs, not that the request reached Java through an HTTP server.

### Exercise H — reverse proxy changes prefix

The client calls `/portal/admin/reports`; the proxy forwards `/admin/reports`. Which path should the backend matcher evaluate?

**Hint:** the matcher must evaluate the URI actually received by the backend/framework. However, permissions and resources must still align with public routing to avoid vulnerabilities from prefix rewriting.

### Exercise I — `400` missing CSP

A malformed URL receives `400` from the container without CSP; the application's 200 responses have CSP.

**Hint:** the `400` response may not have passed through the Spring Security header writer. If CSP/HSTS is needed on public error pages, define ownership at the response-emitting layer rather than concluding the firewall is broken.

### Exercise J — with a canonical path, is authorization still needed?

`GET /files/tenantA/secret.pdf` passes the firewall and matcher.

**Hint:** you still must verify that the principal is authorized to view the file and tenantA, enforce session/CSRF where applicable, and not rely solely on valid path formatting.

## 20. Production deployment checklist

1. **Define the service's URI contract:** path segments, encoding, slashes, semicolons, Unicode, and canonical resource identity.
2. **Do not treat the URL typed by the client as the URL Java receives:** verify gateway rewrites, Servlet parser, and servlet mappings.
3. **Do not decode/normalize further after authorization** and then use the new representation to access sensitive resources.
4. **Keep `StrictHttpFirewall` strict by default** unless there is a legitimate use case and security review.
5. **Do not enable `setAllow...` in bulk** just to make an abnormally pathed request return `200`.
6. **Do not confuse `requestURI` with `servletPath`/`pathInfo`**; context path, servlet mapping, and container version all matter.
7. **Select chains based on firewall-checked paths**, testing admin/API/public routes as well as ambiguous path variants.
8. **Enforce authorization on real resources and canonical identities**, not solely on string prefixes.
9. **Maintain other protections:** CSRF, CORS, response headers/CSP/HSTS, session/cookie, authentication, and authorization.
10. **Test the firewall directly with mocks and end-to-end through a real HTTP server**; do not let one test type substitute for all.
11. **Re-test when changing Tomcat/Jetty/Undertow, Spring Security, Spring Boot, or NGINX/CDN**.
12. **Distinguish HTTP `400` from edge/parser/firewall vs. `401`/`403` and `404`**.
13. **Check public HTTPS, error responses, and cache keys** if the gateway normalizes paths differently from the backend.
14. **Log safely with escaping**, avoiding leaking tokens, cookies, or queries containing secrets.
15. **Every normalization exception must have an owner, regression tests, and a rollback plan**.

### References

- [Spring Security Reference — Servlet Security Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security Reference — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html)
- [Spring Security API — HttpFirewall](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/firewall/HttpFirewall.html)
- [Spring Security API — StrictHttpFirewall](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/firewall/StrictHttpFirewall.html)
- [Spring Security API — FirewalledRequest](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/firewall/FirewalledRequest.html)
- [Spring Security API — RequestRejectedException](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/firewall/RequestRejectedException.html)
- [Spring Security API — FilterChainProxy](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/FilterChainProxy.html)
- [Spring Framework Reference — Web MVC Path Matching](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html)
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/)
- [RFC 3986 — Uniform Resource Identifier: Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986)
- [Apache Tomcat Configuration — HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html)
- [Eclipse Jetty Documentation](https://jetty.org/docs/)
- [Undertow Documentation](https://undertow.io/undertow-docs/)
