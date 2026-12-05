# Allowed HTTP Methods List

## 1. Why must the firewall also inspect the HTTP method?

In the **Servlet Firewall** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, learners have already seen that `HttpFirewall` helps protect requests **before Spring Security selects a security chain**. In addition to checking unnormalized URLs, encoded separators, and abnormal characters, `StrictHttpFirewall` also manages the **list of accepted HTTP methods**.

An HTTP request consists of a **method**, **request-target**, headers, and body. For example:

```http
DELETE /api/orders/42 HTTP/1.1
Host: app.example.test
Authorization: Bearer example-token
```

The fact that a method is a valid HTTP string **does not mean** the application needs to allow it. Most web apps do not need `TRACE`, `CONNECT`, or extension methods not designed into the API. Unexpected methods can cause:

- Selecting the wrong route or security rule when layers interpret the method differently.
- HTTP verb tampering: using an unexpected method to bypass a security constraint.
- Cross-Site Tracing (XST) involving `TRACE` on carelessly configured systems.
- Disruption in CORS preflight, CSRF, reverse proxies, caching, or request logging.
- Unnecessary attack surface if a method can affect state while the application lacks a corresponding policy.

`StrictHttpFirewall` uses an **HTTP methods allowlist** to reject methods outside policy, rather than letting all methods enter the security chain hoping controllers return an error on their own.

**However, three distinct questions must be separated:**

1. **Firewall:** is this method permitted to proceed into security matching?
2. **Routing/handler:** does the application have an endpoint supporting this method on the specific URL?
3. **Authorization/CSRF:** does the principal have permission to perform the action and satisfy state-changing protections?

A method can pass the firewall yet still receive `405 Method Not Allowed`, `401`, `403`, or a business error. That is not a contradiction; each layer holds a distinct responsibility.

### Learning Outcomes

Upon completing this lesson, you can:

1. List and explain the **seven default methods** of `StrictHttpFirewall` in current Spring Security Servlet versions.
2. Distinguish the HTTP method allowlist from `@GetMapping`/`@PostMapping`, `requestMatchers(HttpMethod...)`, and CSRF matchers.
3. Understand why `TRACE` and unexpected methods are normally rejected before the security chain.
4. Use `setAllowedHttpMethods(Collection<String>)` safely, and recognize the risks of `setUnsafeAllowAnyHttpMethod(true)`.
5. Explain why `HEAD` and `OPTIONS` often need consideration even when an API primarily uses `GET`/`POST`.
6. Test the firewall with JUnit/`MockHttpServletRequest`, chains with MockMvc, and real HTTP servers.
7. Diagnose CORS, CSRF, authentication, and method override issues without relaxing the firewall or disabling unrelated defenses.
8. Compare with Reactive/WebFlux so Servlet APIs are not placed into the wrong stack.

## 2. Position of the HTTP method allowlist in Servlet architecture

In Spring Security Servlet, the basic flow is:

```mermaid
flowchart TD
    A["Client sends METHOD /path"] --> B["Gateway / reverse proxy"]
    B --> C["Servlet HTTP parser / container"]
    C --> D["DelegatingFilterProxy"]
    D --> E["FilterChainProxy"]
    E --> F["StrictHttpFirewall checks method + URL + request"]
    F --> G{"Method and request accepted?"}
    G -->|No| R["RequestRejectedException / rejection handling"]
    G -->|Yes| H["FirewalledRequest"]
    H --> I["Select SecurityFilterChain"]
    I --> J["CORS / CSRF / authentication / authorization"]
    J --> K["Spring MVC HandlerMapping"]
    K --> L["Controller or resource handler"]
    R --> M["Error HTTP response per handling layer"]
    L --> N["Business HTTP response"]
```

Core point: `HttpFirewall` sits **inside `FilterChainProxy` processing yet before selecting `SecurityFilterChain`**. A method rejected by the firewall never reaches `SecurityFilterChain` matchers, `AuthorizationFilter`, or MVC handlers.

### 2.1. Inspection layers and status examples

| Layer | Example | Possible outcome |
| --- | --- | --- |
| Gateway/HTTP parser | Invalid method syntax or unsupported request line | `400`, `405`, `501`, or infrastructure-defined response; Java may never receive the request. |
| `StrictHttpFirewall` | `TRACE` method excluded by default allowlist | `RequestRejectedException`; actual status depends on handler. |
| Security chain selection | API path routed to API or WEB chain | A set of filters is selected; does not grant permissions itself. |
| CORS processing | `OPTIONS` preflight from another origin | May accept or return a CORS error. |
| CSRF | `POST` using cookie session without token | Typically `403` when CSRF protection applies. |
| Authentication | Endpoint requires a principal | Typically `401` or login redirect depending on mechanism. |
| Authorization | `DELETE` is in allowlist yet user lacks permissions | `403` or configured response. |
| MVC handler mapping | No matching `@PatchMapping` | Typically `405 Method Not Allowed` if path exists and method unsupported. |
| Business service | User has role yet does not own resource | `403` or business error per policy. |

**Do not assume "HTTP 400 = firewall rejected".** The Servlet container or reverse proxy may reject a method before Spring Security; `RequestRejectedHandler` also varies by version/config.

### 2.2. Method is part of request identity, not merely a Java method name

The HTTP method sits in the request line/pseudo-headers, for example:

```http
PATCH /api/profile HTTP/1.1
Host: app.example.test
Content-Type: application/json
```

It is not a controller method name. A controller may use `@PatchMapping`, yet Spring Security inspects the **request's HTTP method** even if no controller exists for that URL.

With HTTP/2, clients use the `:method` pseudo-header instead of an HTTP/1.1 request-line. When the request reaches Servlet, the container exposes the method via `HttpServletRequest.getMethod()`. The HTTP parser can still reject a method or request-target before Spring Security.

## 3. Seven HTTP methods allowed by default

Current Spring Security documentation and `StrictHttpFirewall` Javadoc define the default list:

```text
DELETE
GET
HEAD
OPTIONS
PATCH
POST
PUT
```

This is a **case-sensitive allowlist**. Methods outside the list, such as `TRACE`, are typically rejected by `StrictHttpFirewall`. This list is the policy of the current implementation, not an exhaustive list of all HTTP methods that can exist under protocol standards.

### 3.1. Semantics table and related security concerns

| Method | Common HTTP semantics | Risks or downstream checks |
| --- | --- | --- |
| `GET` | Retrieve resource representation; should be safe and idempotent in HTTP semantics. | Do not use GET to mutate state; read authorization and cache policy. |
| `HEAD` | Same as GET for headers/metadata without sending response body. | Not public by default just for lacking a body; can leak metadata. |
| `OPTIONS` | Query capabilities; used by browsers for CORS preflight. | CORS policy, auth ordering, handler/server-specific OPTIONS. |
| `POST` | Submit data/perform action per endpoint semantics. | CSRF for cookie sessions, authentication, authorization, validation. |
| `PUT` | Create or replace resource state per interface; semantically idempotent. | CSRF when applicable, write permission, concurrency `If-Match` if needed. |
| `PATCH` | Partial resource update per patch document. | CSRF, data validation, checking which fields may be updated. |
| `DELETE` | Request resource deletion; semantically HTTP idempotent. | Delete permission, CSRF, side effects, and auditing. |

**An allowlist does not authorize actions.** `DELETE` being in the default list **does not mean** users may delete accounts, and `GET` being in the default list **does not mean** every document is public.

### 3.2. HTTP safe and idempotent are not security authorization

In HTTP semantics:

- **Safe methods** are defined so clients do not request state changes (typically `GET`, `HEAD`, and `OPTIONS`).
- **Idempotent methods** have semantics allowing repeated requests with equivalent intended effect, such as `PUT` and `DELETE`, in addition to safe methods.
- `POST` is typically not idempotent by default; `PATCH` is also not always idempotent.

These are **protocol semantics**, not a conclusion that "it can be called without authentication". A `GET /admin/export` can still hold highly sensitive data, and a `HEAD /private/report` can reveal resource existence or metadata.

### 3.3. The list does not change per request because a user has privileges

`StrictHttpFirewall` does not check user roles when evaluating allowed HTTP methods. It operates **before authentication and authorization**. Thus an admin has no privilege to bypass the method allowlist: if the app disallows `TRACE`, both admin and anonymous users are rejected at the firewall when a request actually reaches this layer.

Conversely, if the app allows `DELETE` at the firewall, every DELETE request still must pass subsequent security rules.

## 4. Methods outside the allowlist: TRACE, TRACK, CONNECT, and custom extensions

### 4.1. TRACE and Cross-Site Tracing

HTTP `TRACE` tests the request path through a loop-back mechanism per HTTP semantics. A server enabling TRACE carelessly can reflect request details, contributing to Cross-Site Tracing (XST) in historical contexts and browser behaviors.

`StrictHttpFirewall` omits `TRACE` from the allowed list by default. This reduces the attack surface of an HTTP method most web applications do not need.

**Yet Spring Security cannot guarantee blocking TRACE at every layer:** the server/proxy might respond to TRACE **before the request reaches Servlet filters**. When testing production, verify gateway/HTTP connector config, not only `StrictHttpFirewall` unit tests.

### 4.2. TRACK and non-standard methods

`TRACK` was supported by some HTTP servers as a tracing-related verb yet is not a standard REST API method. It is not in the default allowlist.

Example:

```http
TRACK / HTTP/1.1
Host: app.example.test
```

If forwarded to an unrelaxed `StrictHttpFirewall`, the request may be rejected. Never enable `TRACK` just because an old scanning/testing tool attempts it.

### 4.3. CONNECT

`CONNECT` typically relates to requesting a tunnel through a proxy. It is not a method a normal Spring MVC controller needs to serve REST resources.

If an application is genuinely an HTTP proxy or dedicated gateway, that is a different architecture with its own trust boundaries, authentication, and logging. Never use `setUnsafeAllowAnyHttpMethod(true)` to make a web app accept arbitrary CONNECT requests.

### 4.4. WebDAV and extension methods

WebDAV systems may use `PROPFIND`, `PROPPATCH`, `MKCOL`, `COPY`, `MOVE`, `LOCK`, and `UNLOCK`. These methods **are not in the default allowlist** in Spring Security Servlet.

If an application has a legitimate WebDAV endpoint, before modifying the firewall verify:

1. Do the HTTP server/proxy support and forward these methods?
2. Does the Servlet/handler genuinely implement their semantics?
3. What are authentication, authorization, and resource-level permissions for each operation?
4. Does CSRF apply given the client's authentication type?
5. How are conditional requests, locks, and concurrency handled?
6. How are endpoint isolation, logging/rate limits, and edge policies configured?
7. Are separate policies needed between the ordinary web app and the WebDAV service?

An explicitly reviewed custom allowlist can suit a dedicated application, yet **opening WebDAV methods globally just for a secondary endpoint is discouraged**. Consider separating services and security boundaries.

## 5. Distinguishing method allowlist, method authorization, and handler mapping

Consider three code layers:

```java
// Layer 1: firewall in FilterChainProxy, before chain selection.
firewall.setAllowedHttpMethods(
    List.of("GET", "HEAD", "OPTIONS", "POST"));

// Layer 2: authorization rules inside a SecurityFilterChain.
http.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.GET, "/admin/reports").hasRole("READER")
    .requestMatchers(HttpMethod.POST, "/admin/reports").hasRole("EDITOR")
    .anyRequest().denyAll());

// Layer 3: controller method mapping.
@GetMapping("/admin/reports")
public String listReports() { return "reports"; }
```

These are illustrative snippets belonging to **different configuration layers**, not a complete standalone Java class. With the policy above:

- `GET /admin/reports` passes the firewall; requires READER role; GET controller exists.
- `POST /admin/reports` passes the firewall; requires EDITOR role and CSRF if applicable; however, if the controller only has `@GetMapping`, the handler may return `405`.
- `DELETE /admin/reports` is rejected by the firewall before matchers/authorization run.
- `TRACE /admin/reports` is rejected by the firewall regardless of role.
- `GET /unknown` passes the firewall yet is blocked by `denyAll` or lacks a route.

### 5.1. Illustrative decision matrix

| Request | Firewall allowing only GET/HEAD/OPTIONS/POST | Authorization | Handler |
| --- | --- | --- | --- |
| `GET /admin/reports`, READER | Accept | Permit | GET handler exists; can return `200`. |
| `GET /admin/reports`, USER | Accept | Deny | Handler never runs. |
| `POST /admin/reports`, EDITOR, valid CSRF | Accept | Permit | May return `405` if no POST handler exists. |
| `DELETE /admin/reports`, ADMIN | Reject | Never ran | Never ran. |
| `TRACE /admin/reports` | Reject | Never ran | Never ran. |
| `GET /unknown` | Accept | Fallback `denyAll` | Usually never reaches handler. |

Do not confuse final status with the handling layer. Proper logging/tracing and dedicated tests are needed to know which steps a request passed.

### 5.2. Why can an API with `@DeleteMapping` still be blocked by the firewall?

`@DeleteMapping` only tells Spring MVC it can handle DELETE on that route. If `StrictHttpFirewall` was customized to accept only GET/HEAD/OPTIONS/POST, DELETE requests are rejected **before MVC ever has a chance to match the handler**.

Conversely, if the firewall keeps DELETE allowed by default while SecurityFilterChain has `anyRequest().denyAll()`, DELETE may be blocked by authorization rather than the firewall.

### 5.3. Why does `405` not mean "the firewall already protected it"?

`405 Method Not Allowed` typically appears when MVC sees an existing path that does not support the submitted method. For MVC to decide this, the request had to pass earlier layers. If a URL is rejected by the HTTP parser or firewall, the status depends on that layer.

Do not use a `405` status alone as proof that Spring Security's method allowlist is configured properly.

## 6. CORS preflight: why is `OPTIONS` so important?

A frontend on another origin calling an API with `POST`, JSON, or custom headers can cause the browser to send a **CORS preflight**:

```http
OPTIONS /api/orders HTTP/1.1
Origin: https://ui.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type
```

The browser asks the server whether a cross-origin POST with those headers is permitted. The processing sequence is:

1. The `OPTIONS` request must be accepted by the HTTP parser, proxy, and firewall.
2. Spring Security/the CORS processor evaluates origin, requested method/headers, and credentials.
3. If preflight succeeds, the browser may send the **actual** `POST` request.
4. The POST request must still pass authentication, authorization, validation, and CSRF per applicable mechanisms.

**Allowing OPTIONS in the firewall does not mean CORS allows every origin.** These are two separate layers.

### 6.1. A common mistake when narrowing the allowlist

A team wants "GET/POST only":

```java
firewall.setAllowedHttpMethods(List.of("GET", "POST"));
```

After deployment, the frontend reports CORS errors. The cause may be that **OPTIONS preflight was rejected by the firewall before the CORS processor ran**, even though the POST API endpoint and CORS config did not change.

Never fix this by adding a wildcard `Access-Control-Allow-Origin: *` header. In particular, wildcards with credentials/cookies are incompatible with many browser CORS rules. Distinguish an OPTIONS request blocked at the firewall from a CORS response rejected by origin policy.

### 6.2. Example combining allowlist and CORS configuration

Standalone example with Spring Security Servlet 6.x / Spring MVC:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.web.firewall.StrictHttpFirewall;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class CorsAndMethodFirewallConfig {

    @Bean
    StrictHttpFirewall httpFirewall() {
        var firewall = new StrictHttpFirewall();

        // Includes GET and POST, while keeping HEAD and OPTIONS when needed.
        firewall.setAllowedHttpMethods(
            List.of("GET", "HEAD", "OPTIONS", "POST"));
        return firewall;
    }

    @Bean
    UrlBasedCorsConfigurationSource corsConfigurationSource() {
        var config = new CorsConfiguration();
        config.setAllowedOrigins(List.of("https://ui.example.test"));
        config.setAllowedMethods(List.of("GET", "POST"));
        config.setAllowedHeaders(
            List.of("Content-Type", "Authorization", "X-CSRF-TOKEN"));
        config.setAllowCredentials(true);

        var source = new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", config);
        return source;
    }
}
```

Here the firewall's **HTTP method allowlist** includes `OPTIONS` so preflight enters the pipeline, while **CORS allowed methods** only lists the methods the frontend may invoke after preflight (`GET` and `POST`). The two lists **do not have to be identical**.

For a Spring Security chain to integrate CORS, configure `http.cors(Customizer.withDefaults())` or the mechanism fitting your environment/version and `CorsConfigurationSource`. Never create conflicting CORS sources across MVC, Spring Security, and the gateway.

### 6.3. Testing CORS preflight is not just sending a bare `OPTIONS`

An `OPTIONS /api/orders` request **without `Origin` and `Access-Control-Request-Method`** is not a full browser preflight. It can hit Spring MVC or container OPTIONS handling and yield a different result.

Preflight tests must send the actual headers browsers use, then verify `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers`, and status. Never use a single HEAD or bare OPTIONS request to conclude CORS is working properly.

## 7. `HEAD`: no response body does not mean no protection needed

`HEAD` is used to fetch metadata similar to GET without receiving a representation body. In many frameworks, HEAD can be served via a matching GET handler or dedicated handling.

### 7.1. Why is HEAD usually in the default allowlist?

Clients, monitoring, caches, and HTTP tools use HEAD to inspect resources or response headers like `Content-Type`, `ETag`, and `Last-Modified`.

If the firewall is narrowed to:

```java
firewall.setAllowedHttpMethods(List.of("GET", "POST"));
```

HEAD will be rejected at the firewall even though the application can generate HEAD responses via GET mappings. That can break monitoring or metadata-only clients.

### 7.2. HEAD can still leak sensitive metadata

`HEAD /admin/reports/42` has no body yet can expose status, size, ETag, or resource existence. It still needs appropriate authentication/authorization.

Never write a rule:

```java
// ANTI-PATTERN: do not let HEAD bypass admin just because there is no body.
.requestMatchers(HttpMethod.HEAD, "/admin/**").permitAll()
```

when GET on the same resource requires ADMIN permissions. Test HEAD with under-privileged principals just like GET if the backend supports HEAD.

### 7.3. `curl -I` does not replace testing GET

`curl -I` sends HEAD, whereas `curl -D - -o /dev/null` with GET inspects GET headers. The two methods may be handled differently by the gateway, CDN, or servlet. When diagnosing security headers or method policies, state clearly whether you are testing **HEAD or GET**, and never use one method's result to infer the other's.

## 8. CSRF: a method allowed by the firewall is not necessarily allowed to mutate state

Spring Security CSRF protection defines rules for **safe HTTP methods**. In the common default configuration, the CSRF matcher **does not require a token** for `GET`, `HEAD`, `TRACE`, and `OPTIONS`; other methods can require a token.

This easily causes confusion:

- `TRACE` may be classified by the CSRF matcher as not needing a token, **yet the default firewall still rejects TRACE**.
- `POST` may pass the firewall, **yet CsrfFilter still rejects** requests lacking a valid token when CSRF is enabled.
- `OPTIONS` may pass the firewall, yet the CORS processor still rejects disallowed origins/methods/headers.
- `DELETE` is accepted by the default firewall, which does not mean CSRF tokens or delete permissions are skipped.

### 8.1. Form/cookie session example

A user logged in via session cookie sends:

```http
POST /settings/email HTTP/1.1
Content-Type: application/x-www-form-urlencoded
Cookie: JSESSIONID=example
```

If the CSRF token is missing, Spring Security may return `403`. This is **correct protective behavior**, not a method allowlist bug.

Do not "fix" it with:

```java
// ANTI-PATTERN: disabling CSRF to "fix" a failing POST request.
// http.csrf(csrf -> csrf.disable());
```

Inspect the CSRF token, session context, and request type per your security design. For APIs using bearer tokens independent of automatic browser credentials, the CSRF threat model differs; enabling/disabling must still follow the actual authentication mechanism.

### 8.2. Method spoofing and CSRF

An ordinary HTML form only supports GET/POST, yet frameworks may have mechanisms turning a `POST` with parameter `_method=DELETE` into a DELETE method for the controller. If the firewall, CSRF matcher, authorization matcher, and handler **do not see the same effective method**, wrong policies may be applied.

Therefore, when using method override, understand **filter ordering** and the actual wrapped request method at each step. Never evaluate permissions on `_method` before the framework processes it or vice versa.

## 9. HTTP method override and verb tampering

An HTTP method can be "overridden" in applications or gateways supporting mechanisms like:

- Form parameter `_method=PUT` or `_method=DELETE`.
- Non-standard header `X-HTTP-Method-Override`.
- Method-changing rewrite rules in a proxy.
- A filter or framework adapter wrapping `HttpServletRequest` and overriding `getMethod()`.

**Spring Security does not automatically trust arbitrary method override headers.** Such behavior appears only when an application/infrastructure component is explicitly configured to perform it.

### 9.1. Why must ordering be watched?

```mermaid
flowchart TD
    A["Client sends POST /items/42 with _method=DELETE"] --> B{"Method converter present?"}
    B -->|No| C["Layers see method POST"]
    B -->|Yes, before security| D["Security may see effective method DELETE"]
    B -->|Yes, after security| E["Security may see POST"]
    D --> F["Firewall / CSRF / matcher / authorization per effective method"]
    E --> G["Handler may see DELETE after security"]
    G --> H["Policy mismatch risk if misconfigured"]
```

This is a **risk model**, not a fixed description of filter ordering across every Spring Boot app. Some setups place `HiddenHttpMethodFilter` before Spring Security; others do not enable it at all. Inspect actual ordering, versions, and filter registrations in your system.

### 9.2. Proper design when method override is truly needed

1. Determine whether method override is **genuinely needed**.
2. Accept only values from an approved set; never let clients invent arbitrary methods.
3. Ensure firewall, CSRF, authorization, and handlers share a consistent view of the **effective method**.
4. Never allow a client-supplied header to switch the method after security has already authorized a different method.
5. Write tests for plain POST, POST with override, missing token, and under-privileged users.
6. With gateway method rewrites, verify both the **upstream request method** and what Java receives.
7. Never use method override to bypass firewall checks on a disallowed method.

### 9.3. Why does allowing all methods not solve verb tampering?

If an application has flawed authorization logic tied to methods or filter ordering, enabling `setUnsafeAllowAnyHttpMethod(true)` only expands the number of problematic paths. Instead, fix method/route consistency and narrow the attack surface.

## 10. Default configuration: minimal changes are usually best

In many Spring Security Servlet applications, default `StrictHttpFirewall` already allows the seven common methods. **You do not need to re-declare the list just to use ordinary GET/POST/PUT/DELETE**.

When you need to state the configuration explicitly, you can register a firewall bean like this:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.web.firewall.StrictHttpFirewall;

@Configuration
class ExplicitMethodFirewallConfig {

    @Bean
    StrictHttpFirewall httpFirewall() {
        var firewall = new StrictHttpFirewall();

        firewall.setAllowedHttpMethods(List.of(
            "DELETE", "GET", "HEAD", "OPTIONS",
            "PATCH", "POST", "PUT"));

        return firewall;
    }
}
```

**Meaning:** this snippet restates the default allowlist of `StrictHttpFirewall` per current Spring Security Javadoc. In real applications, only add it when intentionally customizing; avoid duplicate firewall beans conflicting with other configs.

### 10.1. Configuring via `WebSecurityCustomizer`

Another approach in Spring Security Servlet:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.configuration.WebSecurityCustomizer;
import org.springframework.security.web.firewall.StrictHttpFirewall;

@Configuration
class RestrictedFirewallCustomizerConfig {

    @Bean
    WebSecurityCustomizer firewallCustomizer() {
        return web -> {
            StrictHttpFirewall firewall = new StrictHttpFirewall();

            // Example read-only service with CORS preflight.
            firewall.setAllowedHttpMethods(
                List.of("GET", "HEAD", "OPTIONS"));

            web.httpFirewall(firewall);
        };
    }
}
```

**Do not register both** a competing firewall bean and customizer and guess which one `FilterChainProxy` picks. Attach policy cleanly to the application's existing configuration and verify via integration tests.

The GET/HEAD/OPTIONS configuration here is an **example of a truly read-only service**, inapplicable to apps with POST logins, form submissions, write APIs, or health tooling using other methods.

### 10.2. Do not configure the firewall via `HttpSecurity.addFilterBefore(...)`

`HttpSecurity.addFilterBefore(...)` inserts a filter **after `SecurityFilterChain` has been selected**. `HttpFirewall` inside `FilterChainProxy` stands **before chain selection**, so the two are not equivalent.

If a custom filter checks `request.getMethod()` itself inside a fallback chain, a request matching a different chain might never pass through that filter. `StrictHttpFirewall` keeps method checking at Spring Security's pre-chain boundary.

### 10.3. Choosing an allowlist by service responsibility

| Application type | Methods likely needed | What to check before narrowing |
| --- | --- | --- |
| Public read-only catalog | GET/HEAD, possibly OPTIONS for CORS | Monitoring HEAD, browser preflight, static assets. |
| Session-based web forms | GET/HEAD/POST, possibly OPTIONS | Login/logout forms, CSRF, redirects. |
| CRUD REST API | GET/HEAD/OPTIONS/POST/PUT/PATCH/DELETE | CORS, method authorization, CSRF if using cookies. |
| Internal admin console | Typically GET/HEAD/POST and genuinely used methods | Admin privileges, CSRF, sessions, monitoring. |
| WebDAV service | Specific intentional extension methods | Endpoint isolation, proxy support, auth/resource permissions. |
| HTTP proxy/tunnel server | Dedicated semantics, possibly CONNECT | Separate architecture from ordinary Servlet web apps; needs own threat model. |

This is **not a mandatory list**. Change the allowlist only when knowing actual HTTP clients and backed by regression tests.

## 11. `setUnsafeAllowAnyHttpMethod(true)` should not be used broadly

Spring Security Javadoc documents:

```java
StrictHttpFirewall firewall = new StrictHttpFirewall();

// ANTI-PATTERN in ordinary web applications:
firewall.setUnsafeAllowAnyHttpMethod(true);
```

When enabled, the firewall **performs no HTTP method allowlist check**. The word `Unsafe` in the API name is an explicit warning.

### 11.1. What changes when enabled?

- Methods outside the default allowlist are no longer blocked **by the firewall's method rule**.
- Other firewall constraints such as URL normalization **do not vanish** just because methods were relaxed.
- The container/proxy may still reject the method early.
- Security chain matchers and MVC handlers may still not support that method.
- Authorization/CSRF must still be configured accurately for the actual method.

**Do not conclude** enabling unsafe methods guarantees `TRACE` succeeds in the application; Tomcat/nginx may reject it or no controller handles it. Yet enabling it weakens a useful defense layer without clear business justification.

### 11.2. Why is `setAllowedHttpMethods(...)` better?

If a server legitimately needs an extension method, an **explicit allowlist** can be reviewed and tested. For example, a dedicated service might evaluate `PROPFIND` without opening `TRACK` or `CONNECT`.

```java
import java.util.List;

StrictHttpFirewall firewall = new StrictHttpFirewall();

firewall.setAllowedHttpMethods(List.of(
    "GET", "HEAD", "OPTIONS", "PROPFIND"));
```

This is a **design illustration for a specialized endpoint**, not a general recommendation. If `PROPFIND` is added, inspect the entire security chain/handler and edge. Never ship it to production without implementing and approving WebDAV semantics.

### 11.3. Method names are case-sensitive

Javadoc notes `setAllowedHttpMethods` takes a **case-sensitive collection**. For example:

```text
GET   -> in the default allowlist
get   -> not equal to GET
Get   -> not equal to GET
```

When integrating a client sending lowercase methods, never add all casing variants for "better compatibility" without checking HTTP standards and upstream behavior. Method tokens have case-sensitive semantics; clients should send the exact method supported by the API.

## 12. Common testing pitfall: `MockHttpServletRequest` lacking a valid method

Spring Security Reference warns: in some Spring Test versions, constructing a mock request with the **no-arg constructor** can leave the method empty `""`. `StrictHttpFirewall` will reject it because the empty method is not in the allowlist.

An example that makes tests fail for the wrong reason:

```java
// Do not rely on the constructor's default method.
MockHttpServletRequest request = new MockHttpServletRequest();
```

Replace with a request carrying an explicit valid method:

```java
MockHttpServletRequest request =
    new MockHttpServletRequest("GET", "/health");

request.setServletPath("/health");
```

**Why does this matter?** A semicolon/encoded-slash firewall test can fail with `RequestRejectedException` due to the **empty method first**, before ever checking the URL the author meant to test. Always set an explicit method so test results reflect the exact rule you are testing.

### 12.1. Empty method in mocks differs from real malformed requests

An HTTP/1.1 request-line lacking a valid method will likely be rejected by the HTTP parser **before Java ever sees an `HttpServletRequest`**. Thus testing an empty method on `MockHttpServletRequest` only illustrates the firewall's rule on a mock object; it does not prove a client can send the same object into production.

## 13. Unit testing `StrictHttpFirewall` with JUnit 5

To test the method allowlist contract, you can invoke `getFirewalledRequest(...)` directly. Since Spring Security Servlet 6.x, the examples below use `jakarta.servlet` internally within the framework; the test class interacts only via Spring Mock Servlet.

### 13.1. Testing default accepted and rejected methods

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.firewall.FirewalledRequest;
import org.springframework.security.web.firewall.RequestRejectedException;
import org.springframework.security.web.firewall.StrictHttpFirewall;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class DefaultHttpMethodFirewallTest {

    private final StrictHttpFirewall firewall = new StrictHttpFirewall();

    private MockHttpServletRequest request(String method) {
        var request = new MockHttpServletRequest(method, "/health");
        request.setServletPath("/health");
        return request;
    }

    @Test
    void getIsAllowedByDefault() {
        FirewalledRequest safe =
            firewall.getFirewalledRequest(request("GET"));

        assertEquals("GET", safe.getMethod());
        safe.reset();
    }

    @Test
    void deleteIsAllowedByMethodRule() {
        FirewalledRequest safe =
            firewall.getFirewalledRequest(request("DELETE"));

        assertEquals("DELETE", safe.getMethod());
        safe.reset();
    }

    @Test
    void traceIsRejectedByDefault() {
        assertThrows(RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(request("TRACE")));
    }

    @Test
    void arbitraryMethodIsRejectedByDefault() {
        assertThrows(RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(request("PROPFIND")));
    }

    @Test
    void lowercaseGetDoesNotMatchUppercaseAllowlist() {
        assertThrows(RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(request("get")));
    }
}
```

The `deleteIsAllowedByMethodRule` test **does not prove** a user has DELETE permissions or a controller has a DELETE mapping. It only shows the mock request's method is in the default firewall allowlist.

### 13.2. Testing a custom allowlist

```java
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertThrows;

class RestrictedHttpMethodFirewallTest {

    private MockHttpServletRequest request(String method) {
        var request = new MockHttpServletRequest(method, "/health");
        request.setServletPath("/health");
        return request;
    }

    @Test
    void restrictedFirewallAcceptsHeadAndOptionsButRejectsPost() {
        var firewall = new StrictHttpFirewall();
        firewall.setAllowedHttpMethods(
            List.of("GET", "HEAD", "OPTIONS"));

        var safeHead = firewall.getFirewalledRequest(request("HEAD"));
        safeHead.reset();

        var safeOptions = firewall.getFirewalledRequest(request("OPTIONS"));
        safeOptions.reset();

        assertThrows(RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(request("POST")));
    }
}
```

Include imports for `Test`, `MockHttpServletRequest`, `StrictHttpFirewall`, and `RequestRejectedException` in the corresponding test class if splitting files. This example is a **read-only policy check**; if the app supports legitimate POSTs, that configuration is inappropriate.

### 13.3. Testing method override by effective method

When an application has a filter changing the method, test **that filter's position relative to `FilterChainProxy`**. Unit tests calling the firewall directly do not simulate filter ordering. Create an integration test with the real filter chain and verify:

- `getMethod()` before Spring Security;
- the method evaluated by authorization matchers;
- the method processed by the MVC handler;
- CSRF token/roles applied according to the real action.

Never treat an isolated `getMethod().equals("DELETE")` test as proof that the entire system is immune to method spoofing.

## 14. Servlet integration testing: method, authorization, CSRF, and controller

An illustrative application with an API to create and read items. The goal is **separating firewall verification** from **controller mapping** and **authorization**.

### 14.1. Sample controller

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ItemController {

    @GetMapping("/api/items")
    String list() {
        return "items";
    }

    @PostMapping("/api/items")
    ResponseEntity<Void> create() {
        return ResponseEntity.status(201).build();
    }
}
```

### 14.2. Sample security chain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ItemSecurityConfig {

    @Bean
    SecurityFilterChain itemChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/items")
                    .hasRole("READER")
                .requestMatchers(HttpMethod.POST, "/api/items")
                    .hasRole("WRITER")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults());

        // Do not disable CSRF to test POST; keep default behavior per design.
        return http.build();
    }
}
```

When paired with the default `StrictHttpFirewall`:

- Both `GET` and `POST` are **accepted by the firewall**.
- GET requires the READER role.
- POST requires the WRITER role **and** a CSRF token if default CSRF config applies.
- `TRACE` is typically rejected by the firewall before the security chain.
- `DELETE` passes the firewall yet is blocked by `anyRequest().denyAll()` absent another rule.
- The controller lacks a DELETE mapping, yet authorization can deny before MVC returns `405`.

### 14.3. MockMvc integration test

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ItemMethodSecurityTest {

    @Autowired
    MockMvc mvc;

    @Test
    void readerCanGetItems() throws Exception {
        mvc.perform(get("/api/items")
                .with(user("reader").roles("READER")))
            .andExpect(status().isOk());
    }

    @Test
    void writerWithoutCsrfCannotPost() throws Exception {
        mvc.perform(post("/api/items")
                .with(user("writer").roles("WRITER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void writerWithCsrfCanPost() throws Exception {
        mvc.perform(post("/api/items")
                .with(user("writer").roles("WRITER"))
                .with(csrf()))
            .andExpect(status().isCreated());
    }

    @Test
    void readerCannotPostEvenWithCsrf() throws Exception {
        mvc.perform(post("/api/items")
                .with(user("reader").roles("READER"))
                .with(csrf()))
            .andExpect(status().isForbidden());
    }
}
```

`user(...)` and `csrf()` come from `spring-security-test`. Examples follow Spring Boot 3.x/Servlet Security 6.x conventions; when using Boot 4.x or other framework versions, some test auto-configuration packages may differ. Keep the **testing intent** and align imports to actual dependencies.

### 14.4. Testing rejections with MockMvc requires attention to the handler

Example testing TRACE:

```java
// Illustrates invoking the method, without fixing the HTTP status.
// mvc.perform(request(HttpMethod.TRACE, "/api/items"))
//     .andExpect(status().isBadRequest());
```

Do not hardcode that every setup returns `400`: `RequestRejectedException` may be converted to a response by a handler, rethrown to the test layer, or blocked by the container before Java receives it. **Unit tests** in section 13 verify the firewall rule; **HTTP integration tests** verify client-side status/headers.

## 15. CORS preflight integration test when `OPTIONS` is allowed

If the application wants to support the frontend `https://ui.example.test`, design the CORS config and Spring Security method allowlist independently yet compatibly.

### 15.1. Example configuration

Assuming `corsConfigurationSource()` is declared as in section 6, add to the chain's `HttpSecurity`:

```java
http.cors(Customizer.withDefaults());
```

This is an **integration line into an existing chain**, not a replacement security configuration. In applications using cookie sessions, CORS `allowCredentials`, CSRF token exposure, and authentication must be designed per the threat model.

### 15.2. MockMvc sending a browser-like preflight request

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void acceptedPreflightHasCorsResponseHeaders() throws Exception {
    mvc.perform(options("/api/orders")
            .header("Origin", "https://ui.example.test")
            .header("Access-Control-Request-Method", "POST")
            .header("Access-Control-Request-Headers", "content-type"))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "Access-Control-Allow-Origin", "https://ui.example.test"));
}
```

This is an **additional test method** inside a class with `MockMvc mvc` injected and CORS enabled on the chain. If the path is only configured on `/api/items` or the CORS source is not loaded, align the test path/CORS source accordingly.

**Two distinct assertions:**

- The firewall does not reject `OPTIONS`.
- CORS policy accepts the specific origin/method/headers.

If `OPTIONS` passes the firewall yet browsers still report CORS errors, check origin/credentials/allowed headers and the OPTIONS response instead of merely relaxing the method allowlist.

## 16. Testing real HTTP and reverse proxies

`MockHttpServletRequest`/MockMvc do not perform Tomcat/Jetty/Undertow's full HTTP parsing, and do not prove production gateways/CDNs handle all methods identically to the test context.

### 16.1. Controlled curl commands

```bash
# Ordinary GET:
curl -sS -D - -o /dev/null \
  'https://staging.example.test/api/items'

# HEAD, if needed by endpoints/monitoring:
curl -sS -I \
  'https://staging.example.test/api/items'

# CORS preflight: includes Origin and Access-Control-Request-Method.
curl -sS -D - -o /dev/null -X OPTIONS \
  'https://staging.example.test/api/items' \
  -H 'Origin: https://ui.example.test' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type'
```

Note `-I` sends HEAD, unlike GET; never use it as your sole GET check.

To verify an out-of-allowlist method like TRACE on staging **that you own or are authorized to test**, run a small number of approved requests. Never send bursts of unusual HTTP methods to production or third-party systems.

### 16.2. Comparing backend vs. public

```text
Client --HTTPS--> CDN / NGINX --HTTP(S)--> Tomcat / Jetty / Undertow
                                                 |
                                                 v
                                      Spring Security HttpFirewall
```

A method can be rejected at:

- CDN or WAF in front of the gateway.
- Reverse proxy based on a method allowlist.
- Servlet connector or HTTP parser.
- Spring Security `StrictHttpFirewall`.
- CORS, authentication, CSRF, or authorization.
- MVC HandlerMapping.

To identify the error source, compare an authorized request sent to the **direct backend** against the corresponding public request, keeping host, scheme, path, headers, and deploy version consistent. If the backend never saw the request, do not blame the Java firewall.

### 16.3. Response headers on rejected methods

A method rejected by `StrictHttpFirewall` **before chain selection** may not pass through `HeaderWriterFilter`. Thus error responses may lack CSP, HSTS, or `X-Frame-Options` present on controller responses.

If baseline security headers are required even on `400`/`405`/`502` errors at the public edge, identify the **response-emitting layer** and header ownership there. Never emit two conflicting CSP or HSTS headers across the gateway and Spring app.

### 16.4. Methods do not change the URL yet can change cache behavior

CDNs and proxies can treat GET/HEAD/POST differently for caching, body handling, and routing. A `POST` request is typically uncached under standard policies, whereas GET/HEAD may be served from edge cache without calling Java.

Therefore, never conclude `StrictHttpFirewall` did or did not run solely because two methods on the same URL have different headers. Check for cache hits, static assets, or synthetic edge errors.

## 17. Regression test suite when changing the method allowlist

| Case | Objective | Expectation under typical policy |
| --- | --- | --- |
| `GET /health` | Basic availability | Firewall accepts; handler/authorization decides. |
| `HEAD /health` | Client/monitoring metadata | Accepted if HEAD is in allowlist. |
| `OPTIONS /api/items` preflight | CORS | Accepted if OPTIONS is in allowlist; CORS handles next. |
| `POST /api/items` | Create resource | Firewall accepts; CSRF/role/handler checked. |
| `PUT /api/items/42` | Replace semantics | Accepted by default; may be denied/405 if unsupported. |
| `PATCH /api/items/42` | Partial update | Accepted by default; separate validation/authorization. |
| `DELETE /api/items/42` | Delete resource | Accepted by default; delete permission tested independently. |
| `TRACE /api/items` | Unexpected | Default firewall rejects if request reaches it. |
| `TRACK /api/items` | Nonstandard tracing | Default firewall rejects. |
| `CONNECT ...` | Proxy tunneling | Outside default allowlist; parser/proxy may reject early. |
| `PROPFIND /dav/...` | WebDAV | Rejected by default without explicit exception. |
| `get /health` | Lowercase method token | Fails uppercase allowlist. |
| Empty method in mock | Unit test setup | Rejected; fix test constructor. |
| `POST` missing CSRF token | CSRF protection | Can return `403` even though firewall allowed method. |
| `POST` with wrong role | Authorization | `403` per policy, not firewall. |
| `GET` protected resource | Read authorization | Not public when role missing. |
| `HEAD` protected resource | Metadata authorization | Must not bypass role just for lacking a body. |
| POST `_method=DELETE` | Method override | Same effective method across security and handler per design. |
| HTTP `405` from MVC | Handler mapping | Do not automatically attribute to firewall. |
| HTTP `400` from gateway | Edge policy | Java may never have been called. |

### 17.1. Combining low-level and end-to-end tests

A sound workflow:

1. **Firewall unit tests:** `getFirewalledRequest(...)` with explicit methods, verifying acceptance/rejection.
2. **Security chain integration tests:** GET/POST/DELETE matchers and deny-by-default fallback.
3. **CSRF/CORS tests:** form POST with missing/valid token, browser-style OPTIONS.
4. **Authorization tests:** under-privileged users cannot act even when the method is on the allowlist.
5. **Controller tests:** 200/201/405 per route and handler.
6. **HTTP server tests:** verify Tomcat/Jetty/Undertow forwards the method to Java.
7. **Public edge tests:** verify ingress/CDN/WAF, status, headers, and caching behavior.

### 17.2. When upgrading the framework or switching containers

Record the `spring-security-web` version, Servlet container version, and how method-override/CORS filters are registered. A change in filter ordering or HTTP connector policy can cause production behavior to diverge from MockMvc. Run regressions specifically for OPTIONS, HEAD, TRACE, and any intentionally added extension methods.

## 18. Design mistakes to avoid

### Mistake A — "Controllers have no TRACE mapping, so the firewall doesn't need to block it"

A controller not supporting a method does not guarantee the gateway/container will not handle it itself. Keep `StrictHttpFirewall`'s default allowlist and configure the HTTP server/edge to restrict TRACE if needed.

### Mistake B — "Allowing DELETE in the firewall means anyone can delete"

The allowlist only checks the method before the chain. You still need role/resource authorization, CSRF matching the auth model, and side-effect auditing.

### Mistake C — "We only use GET/POST, so drop HEAD/OPTIONS to keep things tidy"

Monitoring clients may use HEAD; browser CORS uses OPTIONS. Narrowing must be grounded in actual clients, not guessed from controller annotations.

### Mistake D — "OPTIONS is allowed, so CORS is properly configured"

CORS also depends on origin, frontend-requested method, allowed headers, and credentials. Test full preflights.

### Mistake E — "POST returned 403, so the firewall rejected the method"

`403` can come from CSRF or authorization after the method already passed the firewall. Identify the layer via tests and logs.

### Mistake F — "Enable unsafe to make WebDAV work"

`setUnsafeAllowAnyHttpMethod(true)` disables method checking and widens the attack surface. Prefer an explicit allowlist, isolation, and a security review.

### Mistake G — "Mock without a method failed because of the URI path"

A mock with an empty method is rejected by the firewall before URL rules are evaluated. Always supply a concrete method.

### Mistake H — "Method override is a controller concern, unrelated to security"

If a filter converts POST into DELETE **after security**, permission/CSRF rules may not see the same effective method. Check filter ordering and align semantics.

### Mistake I — "HTTP 405 definitely comes from the firewall"

`405` typically comes from handler mapping or the HTTP server, not as a signature signal of `StrictHttpFirewall`. Separate causes with safe logging, unit tests, and HTTP integration tests.

## 19. Quick diagnosis by symptom

| Symptom | Possible cause | Resolution direction |
| --- | --- | --- |
| `TRACE` rejected | Default method allowlist | Expected; do not open without a legitimate need. |
| Every unit test throws `RequestRejectedException` | Empty mock method | Construct `MockHttpServletRequest("GET", "/path")` explicitly. |
| OPTIONS preflight returns `400` after deploy | Method removed from allowlist or blocked by proxy | Check OPTIONS at firewall and edge before editing CORS. |
| OPTIONS preflight returns `403` | CORS policy/origin or auth ordering | Read CORS headers, not just status. |
| HEAD blocked while GET works | Custom allowlist omitted HEAD | Confirm client needs, add HEAD if appropriate, and test permissions. |
| DELETE returns `403` | Authorization or CSRF | Check principal/token; do not assume firewall. |
| DELETE returns `405` | MVC lacks handler | Check route mapping and security rules. |
| POST without CSRF rejected | CSRF protection | Preserve tokens and accurate threat model. |
| PATCH rejected by firewall | Custom allowlist missing PATCH | If API supports PATCH, review and add explicitly. |
| WebDAV PROPFIND blocked | Method not in default allowlist | Open only truly needed methods; review endpoint/handler. |
| `get` works at proxy yet rejected by Spring | Method casing handled differently | Clients should send standard `GET`; inspect upstream method. |
| `X-HTTP-Method-Override` makes handler run DELETE | Filter/gateway supports override | Verify method seen by security and CSRF behavior. |
| Public `400` with no app logs | Gateway/container rejected early | Check edge/connector; do not blame Spring. |
| Security headers absent on method errors | Response emitted before `HeaderWriterFilter` | Configure baseline at error-emitting layer if needed. |
| HEAD has no body | Proper HTTP semantics | Check status/headers and metadata permissions. |
| OPTIONS has `Access-Control-Allow-Origin` yet actual POST `403` | CORS passed; CSRF/auth failed | Inspect the actual request independently. |
| Admin URL accessible via another method with wrong permissions | Missing method-specific auth / overly broad fallback | Deny-by-default; test all methods on sensitive routes. |
| Enabled `setUnsafeAllowAnyHttpMethod` then scanner flags TRACE | Method rule disabled | Return to explicit allowlist; audit edge and handlers. |
| Legacy method override stopped working after Boot upgrade | Filter registration/order changed | Inspect effective method at each layer; test end-to-end. |

### Eight-step diagnostic process

1. **Capture the request:** exact method (case-sensitive), URL, scheme/host, headers, and status.
2. **Check the edge:** did the CDN/proxy receive and forward that method?
3. **Check the container:** did the HTTP parser pass the request to Servlet filter registration?
4. **Check the firewall:** `StrictHttpFirewall` config, default vs. custom, is `RequestRejectedException` present?
5. **Check the effective method:** is any filter/header/body method override active?
6. **Check chain/authorization:** which method matcher matched, and is the principal authorized?
7. **Check CORS/CSRF/handler:** preflight, token, `405`, or resource validation.
8. **Apply a narrow fix, test both negative and positive cases, and re-measure on staging**, avoiding opening the entire method surface.

## 20. Comparison with Reactive/WebFlux

The **SPRING_SECURITY_HTTP_PROTECTION** module includes both Servlet and Reactive, yet `StrictHttpFirewall` and `HttpServletRequest` in this lesson are **Servlet** APIs. Spring Security Reactive has an equivalent firewall and method policy targeting a different request type.

| Component | Servlet | Reactive/WebFlux |
| --- | --- | --- |
| Request | `HttpServletRequest` | `ServerWebExchange` / `ServerHttpRequest` |
| Security chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Chain manager | `FilterChainProxy` | `WebFilterChainProxy` |
| Firewall API | `HttpFirewall` | `ServerWebExchangeFirewall` |
| Strict implementation | `StrictHttpFirewall` | `StrictServerWebExchangeFirewall` |
| Allowed method API | `setAllowedHttpMethods(Collection<String>)` | `setAllowedHttpMethods(Collection<HttpMethod>)` |
| Authorization matcher | Servlet `RequestMatcher` | `ServerWebExchangeMatcher` |
| Testing | MockMvc, Servlet server | WebTestClient, Reactive server |

**The data type difference matters:** the Servlet firewall takes a case-sensitive collection of strings; the Reactive strict firewall API takes a collection of `org.springframework.http.HttpMethod` per its Javadoc. Never copy `List<String>` code verbatim into WebFlux APIs.

**Illustrative** Reactive policy snippet, only when a WebFlux app needs customization:

```java
import java.util.List;
import org.springframework.http.HttpMethod;
import org.springframework.security.web.server.firewall.StrictServerWebExchangeFirewall;

StrictServerWebExchangeFirewall firewall =
    new StrictServerWebExchangeFirewall();

firewall.setAllowedHttpMethods(
    List.of(HttpMethod.GET, HttpMethod.HEAD, HttpMethod.OPTIONS));
```

This is a policy instantiation/configuration snippet, **not a complete bean configuration** for a WebFlux application. Integrate through APIs supported in your project's Reactive version; never register a Servlet `StrictHttpFirewall` expecting it to inspect WebFlux exchanges.

### 20.1. WebTestClient does not replace the HTTP parser

Mock `WebTestClient` can submit methods and URIs through Reactive exchanges without simulating full HTTP parsing/gateways. For out-of-allowlist methods or malformed URIs, also test against a real Reactive HTTP server and edge when appropriate.

## 21. Practice scenarios with guided answers

### Scenario 1 — Is TRACE allowed if the user is ADMIN?

A client authenticated with the ADMIN role calls `TRACE /admin/reports` and gets `RequestRejectedException`.

**Guided answer:** `StrictHttpFirewall` checks methods before the security chain, independent of roles. TRACE is not in the default allowlist. Do not open it just because the principal is ADMIN.

### Scenario 2 — OPTIONS preflight breaks after a change

The backend team changes the allowlist to `List.of("GET", "POST")`. The frontend starts reporting CORS errors on JSON POSTs.

**Answer:** browsers send OPTIONS preflight; the firewall may block it before the CORS processor. Add OPTIONS if genuinely needed, and verify CORS origin/method/headers/credentials separately.

### Scenario 3 — GET works yet HEAD fails

A monitoring service uses HEAD on `/health`; after a GET-only config, health checks fail.

**Answer:** HEAD is a separate method despite semantics tied to GET. Review client needs and add HEAD deliberately; never bypass metadata authorization.

### Scenario 4 — DELETE passes firewall yet is denied

`DELETE /items/42` is in the default method list yet the user lacks permission, returning `403`.

**Answer:** the firewall only inspects the request method; authorization or CSRF handles the rest. Do not relax permissions or disable CSRF to "fix the firewall".

### Scenario 5 — DELETE returns 405

The controller only has `@GetMapping` and `@PostMapping` for `/items`; DELETE returns `405`.

**Answer:** handler mapping does not support DELETE. `405` does not prove the firewall rejected it; if policy permits DELETE, it likely passed the firewall.

### Scenario 6 — Mock test rejects every URL

A unit test creates `new MockHttpServletRequest()` and sets only `servletPath`. A semicolon test is rejected, yet after removing the semicolon it is still rejected.

**Answer:** the mock may have an empty method depending on Spring Test version. Construct `new MockHttpServletRequest("GET", "/path")` to separate method rules from path rules.

### Scenario 7 — WebDAV service with PROPFIND

An endpoint genuinely implements WebDAV, yet `PROPFIND` is blocked by the firewall. The team plans to enable unsafe any-method.

**Answer:** review the exact set of WebDAV methods needed and add only those to the allowlist once edge, authorization, and handlers are addressed. Never enable all methods.

### Scenario 8 — Method override after authorization

A client sends POST with `_method=DELETE`; security authorizes POST yet a downstream filter lets the handler process DELETE.

**Answer:** this signals potential method confusion. Unify the effective method before security decisions or redesign; test CSRF/authorization for the actual action.

### Scenario 9 — HSTS/CSP present yet wrong user has permissions

A DELETE response over HTTPS includes HSTS, CSP, and `nosniff`, yet an ordinary user can still delete admin reports.

**Answer:** response headers do not replace authorization. Check `requestMatchers(HttpMethod.DELETE, "/admin/**")`, resource-level permissions, and fallback rules.

### Scenario 10 — Proxy returns 501 for unfamiliar method

The public gateway returns `501` for an extension method; the backend logs no `RequestRejectedException`.

**Answer:** the request may never have reached Java. Check proxy/container support and add methods only when the API truly requires them, rather than claiming the firewall handled it.

### Scenario 11 — OPTIONS succeeds yet POST fails

The browser receives a preflight response with valid CORS headers, then POST returns `403`.

**Answer:** preflight success does not guarantee the actual request passes CSRF, auth, and authorization. Analyze the POST separately.

### Scenario 12 — Lowercase method

A client sends `get /health` and observes different errors across two environments.

**Answer:** method names are checked case-sensitively; send standard uppercase `GET` per API contract and inspect how the proxy/HTTP parser handled it.

## 22. Pre-production checklist

1. **Know the seven default methods**: DELETE, GET, HEAD, OPTIONS, PATCH, POST, PUT.
2. **Keep `StrictHttpFirewall` at defaults** unless there is an approved requirement.
3. **Never use `setUnsafeAllowAnyHttpMethod(true)` as a routine fix.**
4. **Open only methods genuinely required by business logic**, especially for WebDAV or specialized services.
5. **Remember HTTP method names are case-sensitive** in `setAllowedHttpMethods`.
6. **Do not confuse the allowlist with authorization or controller mappings**.
7. **Test HEAD** for metadata/monitoring and equivalent resource access permissions.
8. **Test OPTIONS** for browser CORS preflight, not only GET/POST.
9. **Keep CSRF protection** aligned with cookie sessions and state-changing methods.
10. **Write negative authorization tests** for POST/PUT/PATCH/DELETE on sensitive resources.
11. **Evaluate method override** if `_method`/`X-HTTP-Method-Override` or gateway rewrites exist.
12. **Fix empty mock methods** using request constructors with explicit methods.
13. **Distinguish firewall rejections from MVC `405`, CSRF/auth `403`, and edge errors**.
14. **Measure real HTTP servers and gateways/CDNs** when methods do not reach Spring Security.
15. **Preserve CSP, HSTS, CORS, and session policies** when modifying the firewall; each layer has its own duty.
16. **Never log raw Authorization/Cookies or untrusted data** when debugging method rejections.
17. **Distinguish Servlet and WebFlux allowed-method APIs**, avoiding `List<String>` on Reactive firewalls.
18. **Run regressions after upgrading frameworks, proxies, or filter registrations**, recording owner and rollback plan.
19. **Even for permitted methods, enforce resource identity and side-effect controls**.
20. **Remove lesson debug markers/configs before production** if they are not part of operational design.

### References

- [Spring Security Reference — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html)
- [Spring Security Javadoc — StrictHttpFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/StrictHttpFirewall.html)
- [Spring Security Javadoc — HttpFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/firewall/HttpFirewall.html)
- [Spring Security Reference — Servlet Security Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security Reference — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security Reference — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html)
- [Spring Security Reference — Reactive HTTP Firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html)
- [Spring Security Javadoc — StrictServerWebExchangeFirewall](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/firewall/StrictServerWebExchangeFirewall.html)
- [Spring Framework Reference — Spring MVC Mapping Requests](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html)
- [Spring Framework Reference — MockMvc](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-framework.html)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112)
- [MDN — HTTP Request Methods](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Methods)
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/)
