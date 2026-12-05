# HttpFirewall and Its Position Before Security Chain Selection

## 1. Why does Spring Security need a firewall right before the filter chain selection step?

In the **Servlet Firewall** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, the goal is not merely configuring a URL check layer. Spring Security must ensure that **how the application decides to protect a request** matches **how the HTTP server and the application interpret that request**. This is the foundation for the other HTTP defense layers of the module: CSRF, CORS, security headers, CSP, HSTS, and session protection.

Imagine an application with two rules:

- The URL `/admin/**` must be authenticated and accessible only to administrators.
- The URL `/public/**` allows unauthenticated users.

A request with an ambiguously represented path can be **interpreted differently** by different layers. If a security matcher treats the request as a public path while the servlet container or framework ultimately routes it to an administrative resource, the system risks **applying the wrong protection policy**.

`HttpFirewall` exists to narrow this kind of discrepancy. It sits within the processing of **`FilterChainProxy`**, positioned **before selecting a `SecurityFilterChain`**. With the default strict implementation in many modern Spring Security versions, it rejects requests that fail validation rules for paths, methods, and certain other parts of the HTTP request.

This is an important distinction:

> **The HTTP firewall is not just another filter running at the end of the security chain.** It is the request inspection/wrapping step that `FilterChainProxy` uses before deciding which chain is responsible for protecting that request.

### Learning Objectives

After studying this lesson, you can:

1. Draw the exact position of `HttpFirewall` in the Servlet flow: container → `DelegatingFilterProxy` → `FilterChainProxy` → firewall → chain selection → security filters.
2. Explain why a URL must be normalized/validated **before** `RequestMatcher` decides the chain.
3. Distinguish between `StrictHttpFirewall`, `DefaultHttpFirewall`, `FirewalledRequest`, and `RequestRejectedException`.
4. Analyze path cases involving semicolons, encoded slashes, backslashes, `..` segments, and disallowed HTTP methods.
5. Configure the firewall intentionally without expanding the attack surface just to make an unusual URL work.
6. Test with mocks at the firewall unit level, MockMvc at Servlet integration, and HTTP clients through a container/proxy.
7. Distinguish the firewall's role from authentication, authorization, CSRF, CORS, security headers, HSTS, and Reactive/WebFlux defenses.

## 2. Exact Position: `FilterChainProxy` calls the firewall before evaluating matchers

A Servlet application with Spring Security typically receives a request along this path:

```mermaid
flowchart TD
    A[HTTP client / browser] --> B[Reverse proxy or CDN if present]
    B --> C[Servlet container: Tomcat, Jetty...]
    C --> D[DelegatingFilterProxy]
    D --> E[FilterChainProxy]
    E --> F[HttpFirewall inspects and wraps request]
    F --> G{Request valid?}
    G -->|No| X[RequestRejectedException / rejection handling]
    G -->|Yes| H[Select SecurityFilterChain via RequestMatcher]
    H --> I[Security filters: auth, CSRF, headers, authorization...]
    I --> J[DispatcherServlet / controller]
    J --> K[HTTP response]
    X --> L[Error response depending on handler and processing layer]
```

**Core ordering:** `HttpFirewall` inspects and creates a request wrapper, then `FilterChainProxy` uses the inspected/wrapped request to find the matching `SecurityFilterChain`. **A URL rejected by the firewall may never even be evaluated by the chains' matchers**.

### 2.1. Distinguishing three easily confused components

| Component | Primary responsibility | When does it run? |
| --- | --- | --- |
| `DelegatingFilterProxy` | Bridge from the container's Servlet filter registration to a Filter bean in the Spring context. | When the request enters the corresponding filter mapping. |
| `FilterChainProxy` | Manages multiple `SecurityFilterChain` instances, coordinates the HTTP firewall, and selects which security filters will run. | After the request has passed through the Servlet/Spring bridge. |
| `HttpFirewall` | Inspects/wraps the request and response for safe handling, and can reject abnormal requests. | **Before selecting the security chain** inside `FilterChainProxy`. |

Note: `HttpFirewall` is not the same as a **WAF** at the edge. A Web Application Firewall typically operates at a reverse proxy/gateway with traffic, signature, or network policy rules. Spring Security's `HttpFirewall` has a narrower, practical goal: reducing Servlet request ambiguity for the security matching mechanism and rejecting HTTP request characteristics deemed dangerous.

### 2.2. Conceptual call outline

```java
// PSEUDOCODE illustrating the FilterChainProxy flow, not original source code.
void process(HttpServletRequest request, HttpServletResponse response) {
    FirewalledRequest safeRequest = firewall.getFirewalledRequest(request);
    HttpServletResponse safeResponse = firewall.getFirewalledResponse(response);

    List<Filter> filters = selectMatchingSecurityChain(safeRequest);

    runSelectedFilters(filters, safeRequest, safeResponse);
    // After leaving the security chain, there is a step to restore the appropriate path view.
}
```

The actual steps include exception handling, filter-chain decoration, request wrappers, reset, and Servlet chain forwarding; details vary by version. What you must remember from the pseudocode is that **the firewall stands before `selectMatchingSecurityChain(...)`**.

## 3. Why is selecting the security chain before the firewall risky?

Servlet containers, proxies, and frameworks do not always return the same path representation. A URL can contain:

- `;` and path parameter/matrix parameter content.
- URL-encoded separator or dot characters, such as `%2F` or `%2e`.
- Double slashes `//`, or mixed slashes and backslashes.
- `.`, `..` segments, or unnormalized path variants.
- Control characters or invalid characters in the URL.

These sequences can cause differences between **the path seen by the security matcher** and **the path interpreted by the container, servlet mapping, or handler**. The goal is to prevent requests with multiple interpretations from bypassing the protection rule selection step.

### 3.1. Model example: ambiguous path and `/admin/**` rule

Suppose the team defines:

```text
/admin/**  -> requires login and ADMIN role
/public/** -> publicly accessible
```

If the security matcher sees one path representation while the servlet container later maps the request to a different representation, the decision of "which route is /admin" can be inconsistent.

`HttpFirewall` helps prevent/reduce this by **inspecting the request before matchers run**, using a wrapper that provides a more consistent view for the security chain selection step.

**Do not assume every URL containing encoding is an attack.** URL encoding is a normal part of HTTP. The issue is **unsafe representations or those incompatible with the framework's strict policy**. The testing goal is to detect ambiguity, not to ban every URL containing a `%` character.

### 3.2. Path patterns to recognize

| Illustrative example | Potential architectural issue | Handling approach |
| --- | --- | --- |
| `/admin/report` | Normal path, easy to determine matcher. | Expect the firewall to allow it if other parts of the request are valid. |
| `/admin;mode=edit/report` | Semicolon can represent a path parameter; container/framework may parse it differently. | Check the firewall's semicolon policy; only relax it with a real reason. |
| `/admin//report` | Repeated separators can be normalized differently. | Do not rely on two interpretations of a path for authorization. |
| `/admin/%2Freport` | Encoded slash may be decoded at the proxy/container at different times. | Prefer canonical URLs; avoid allowing encoded slashes without compatibility analysis. |
| `/public/../admin/report` | Dot segment can lead to different interpretations across layers. | Do not assume this is a public route; let the inspection layers handle it per policy. |
| `/admin\report` | Backslash may be treated as a separator by some infrastructure. | Do not allow backslashes unless there is dedicated design and testing. |
| `TRACE` method | This method is usually unnecessary for web APIs. | Only allow methods the application actually uses. |

The table presents **scenarios to test**, not a guarantee that a URL is always rejected by the same component across every container and Spring Security version. Some requests are already rejected by the HTTP server/proxy before reaching the firewall; some may be decoded or normalized by the container before Java sees them.

## 4. The `HttpFirewall` interface and the `FirewalledRequest` lifecycle

Spring Security's Servlet API defines the `HttpFirewall` contract with the following main operations:

```java
package org.springframework.security.web.firewall;

public interface HttpFirewall {
    FirewalledRequest getFirewalledRequest(
        jakarta.servlet.http.HttpServletRequest request);

    jakarta.servlet.http.HttpServletResponse getFirewalledResponse(
        jakarta.servlet.http.HttpServletResponse response);
}
```

This is a **signature for learning** based on Jakarta Servlet in Spring Security 6.x. In Spring Security 5.x, Servlet packages are typically `javax.servlet.*`. When `getFirewalledRequest` is called, an implementation can:

1. Inspect the request properties governed by the firewall.
2. Throw `RequestRejectedException` if the request is not allowed.
3. Return a `FirewalledRequest` wrapper for chain selection and subsequent processing.

`FirewalledRequest` is a wrapper for a Servlet request capable of restoring/`reset()`ting necessary parts when leaving the security matching scope. It is not an independent copy of the entire HTTP request.

### 4.1. Why is there a reset step?

Some firewall behaviors exist specifically for **matching** rather than silently altering the URL the controller should receive. In implementations that adjust the path view for matching, leaving the security chain can **restore the original path view**.

This underscores the boundary of responsibility:

- **Security matching:** must use a sufficiently safe and consistent representation for selecting `SecurityFilterChain`.
- **Application resource handling:** should process a request that has passed input validation, according to defined Servlet/container semantics.

Do not rely on the firewall "automatically cleaning up every non-standard URL" and skip input normalization in routing, validation, and storage. `StrictHttpFirewall` generally favors **rejecting** requests that fail rules, rather than turning every abnormal URL into a valid one.

### 4.2. Where does RequestRejectedException occur?

```mermaid
sequenceDiagram
    participant C as Client
    participant P as FilterChainProxy
    participant W as HttpFirewall
    participant M as SecurityFilterChain matchers
    participant F as Security filters
    participant H as Handler
    C->>P: HTTP request
    P->>W: getFirewalledRequest(request)
    alt Request rejected
        W--xP: RequestRejectedException
        Note over P,M: Security chain not selected yet
        P-->>C: Result depends on RequestRejectedHandler / container
    else Request valid
        W-->>P: FirewalledRequest
        P->>M: Find chain matching inspected request
        M-->>P: Selected filters
        P->>F: Execute security filters
        F->>H: Forward to handler if permitted
        H-->>C: Response
    end
```

When a request is rejected at the firewall, do not assume `ExceptionTranslationFilter`, the authentication entry point, or `HeaderWriterFilter` has run. Therefore, **there is no guarantee that an early rejection response has the same complete security headers as a 200 response**.

## 5. `StrictHttpFirewall`: an important default defense layer

`StrictHttpFirewall` is a conservative implementation used by default in many modern Spring Security versions. It rejects requests that do not satisfy allowed rules for paths, methods, and certain request components.

Several inspection groups to understand:

| Group | Risk mitigated | What must be evaluated |
| --- | --- | --- |
| Unnormalized paths | Security matcher and container disagree on the URL. | Dot segments, repeated slashes, encoded separators. |
| Semicolons in URLs | Path parameters/matrix variables can skew security matching. | Are semicolons genuinely needed in routing? |
| Encoded slash/backslash and certain encodings | Decoding differences between proxy, server, and framework. | Do not relax just to make an endpoint with an unusual URL work. |
| Control/invalid characters | Inconsistent HTTP parsing, logging, and matching. | Test against the exact version/container. |
| HTTP method | Blocks methods not on the allowlist. | Does the application need `PATCH`, `OPTIONS`, or custom methods? |
| Invalid headers/parameters | Certain values/names can cause unsafe behavior. | Do not turn an allowlist into "accept everything". |

The exact list and supported setters **depend on the version**. When you need to determine whether a specific string is blocked, consult the `StrictHttpFirewall` Javadoc and release notes for the exact `spring-security-web` version in use, then test through the application's actual Servlet container/ingress.

### 5.1. HTTP method policy

In many Spring Security 6.x releases, `StrictHttpFirewall` by default allows common HTTP methods such as `GET`, `HEAD`, `POST`, `PUT`, `PATCH`, `DELETE`, `OPTIONS`. Unusual or unapproved methods can be rejected before entering the chain.

HTTP method checking at the firewall **does not replace authorization**. For example, even if the firewall allows `DELETE`, the `DELETE /accounts/123` endpoint must still enforce permissions, CSRF depending on the authentication type, and data validation.

### 5.2. Semicolons: why is it an architectural decision?

The `;` character in a path can be used for **matrix variables** or path parameters, but it is also a source of ambiguity if proxies, servlet containers, and matchers handle it differently.

Spring Security has an option related to accepting semicolons on `StrictHttpFirewall`. **Do not enable `setAllowSemicolon(true)` just because you hit a 400 error on a URL containing a semicolon.** First:

1. Determine whether the feature truly needs matrix variables.
2. Understand how the container, framework, and reverse proxy handle semicolons.
3. Verify the security chain matcher and authorization after path processing.
4. Evaluate whether path parameter splitting can alter the intended route.
5. Write tests for both normal URLs and ambiguous representations.
6. Only relax within an approved scope, for the specific framework version.

If there is no genuine need, **keeping strict rules** is usually safer and easier to operate.

### 5.3. Encoded slash is not a default routing solution

Some APIs want to pass a string containing `/` inside a path variable and try sending `%2F`. However, an encoded slash passing through a proxy/container may be **preserved, decoded, rejected, or normalized** depending on configuration.

Instead of rushing to allow encoded slashes at the firewall, consider a cleaner API design: place complex content in a validated request body/query parameter, or use an ID without separators in the path. A change at the firewall cannot guarantee that every proxy/container along the path interprets `%2F` consistently.

## 6. How does `DefaultHttpFirewall` differ from `StrictHttpFirewall`?

Spring Security includes both `DefaultHttpFirewall` and `StrictHttpFirewall`. The two names should not be read as "default is modern, strict is optional": **which implementation is used by default depends on the version and configuration**, and many modern versions use `StrictHttpFirewall`.

| Criterion | `StrictHttpFirewall` | `DefaultHttpFirewall` |
| --- | --- | --- |
| Philosophy | Rejects many request representations considered unsafe or non-standard. | Has historical/path-normalization behaviors for security matching. |
| Ambiguous URL handling | Generally prefers rejection over accepting and transforming. | May handle differently; check the Javadoc for the exact version. |
| Compatibility | A URL that "used to work" may be blocked on version upgrade. | Not inherently safer just because of the name "Default". |
| Recommendation | Keep strict unless there is an evaluated technical requirement. | Do not switch implementations just to bypass rejections. |

Switching firewalls can change **trust boundaries and chain selection**. It must be evaluated from an application security perspective, not solely by whether a URL returns `200` again.

### 6.1. HttpFirewall does not replace other protection layers

- **Authentication:** verifies who is sending the request.
- **Authorization:** verifies what that actor is allowed to do with a resource.
- **CSRF:** protects state-changing operations when using automatic authentication mechanisms like cookie sessions.
- **CORS:** instructs the browser on the conditions under which JavaScript from another origin may read a response.
- **Security headers/CSP/HSTS:** control corresponding browser and HTTPS behaviors.
- **HttpFirewall:** inspects/wraps requests before security chain matching to reduce ambiguity and eliminate requests failing rules.

A request passing the firewall successfully **does not prove** it is authenticated or authorized. Conversely, a request rejected by the firewall may not have reached the CSRF/authorization step yet.

## 7. Configuring the firewall in Servlet in a controlled manner

In many applications, there is no need to manually create a firewall bean: Spring Security already configures a default firewall. When there is a genuine requirement to change the method list or refine behavior, register it at the **`WebSecurity`/`FilterChainProxy` level**, rather than placing a filter after `AuthorizationFilter` and calling it a "pre-chain HTTP firewall".

Illustrative example of a clearly defined method policy:

```java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.configuration.WebSecurityCustomizer;
import org.springframework.security.web.firewall.StrictHttpFirewall;

@Configuration
class ServletFirewallPolicyConfig {

    @Bean
    WebSecurityCustomizer firewallCustomizer() {
        return web -> {
            StrictHttpFirewall firewall = new StrictHttpFirewall();

            // Illustrative only: specify methods approved by the application.
            firewall.setAllowedHttpMethods(List.of(
                "GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"
            ));

            // Keep other strict rules; do not enable allowSemicolon/encodedSlash.
            web.httpFirewall(firewall);
        };
    }
}
```

The example above re-declares the common method group used in many versions; **do not add it if the project's default is already appropriate**. When applying to production, you must account for health checks, CORS preflight `OPTIONS`, legitimate clients, and other mechanisms such as reverse proxies.

Do not allow a new method just to satisfy an unusual client if the backend lacks the corresponding endpoint design, authorization, and logging.

### 7.1. Why not configure using `HttpSecurity.addFilterBefore(...)`?

`HttpSecurity.addFilterBefore(...)` inserts a security filter into **an already selected chain**. However, `HttpFirewall` is used **before the chain selection step**. Therefore, a custom filter placed inside a chain does not occupy the same position and cannot replace the pre-matcher inspection function of `HttpFirewall`.

If an HTTP inspection layer is needed at the **Servlet container or edge before `DelegatingFilterProxy`**, that is the responsibility of the container/ingress/WAF and must be implemented separately; it does not eliminate the need for safe chain selection in Spring Security.

### 7.2. Warning about relaxing the firewall

An example that should not be shipped to production without evaluation:

```java
StrictHttpFirewall firewall = new StrictHttpFirewall();

// ANTI-PATTERN if used solely to bypass rejected URL errors:
// firewall.setAllowSemicolon(true);
// firewall.setAllowUrlEncodedSlash(true);
// firewall.setUnsafeAllowAnyHttpMethod(true);
```

The setters above represent changes that can widen the set of accepted requests. Do not use "unsafe" options as a default configuration workaround. If a feature does not work, prioritize **canonical URL design, fixing proxy path rewriting, or proper matcher configuration**, and only then consider exceptions with a security review.

### 7.3. Should a different firewall be configured for each security chain?

`HttpFirewall` is used by `FilterChainProxy` before selecting a chain, so it acts as **shared preprocessing for chain selection**. Do not assume you can attach an independent `HttpFirewall` to each `SecurityFilterChain` and allow the same ambiguous URL to be interpreted in two different ways. If different requirements are needed per endpoint group, redesign the interface/routing, use matchers and authorization at the appropriate steps, or separate applications/HTTP layers with clear boundaries.

## 8. Multiple security chains: the firewall stands before both API and Web chains

Suppose the application has two chains with an explicit order:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.writers.StaticHeadersWriter;

@Configuration
class TwoChainSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/health").permitAll()
                .anyRequest().authenticated())
            .httpBasic(Customizer.withDefaults())
            .headers(headers -> headers.addHeaderWriter(
                new StaticHeadersWriter("X-Lab-Chain", "api")));

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain webChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**").permitAll()
                .anyRequest().authenticated())
            .headers(headers -> headers.addHeaderWriter(
                new StaticHeadersWriter("X-Lab-Chain", "web")));

        return http.build();
    }
}
```

`X-Lab-Chain` is only an **observability header for the lesson**, not a standard security header, and should be removed after debugging. Authentication, CSRF, CORS, and session parts in a real application must be maintained according to design.

A request can take the following paths:

| Illustrative request | First | Next if accepted |
| --- | --- | --- |
| Valid `GET /api/health` | `HttpFirewall` inspects | Matcher selects API chain; may receive `X-Lab-Chain: api`. |
| Valid `GET /public/info` | `HttpFirewall` inspects | API matcher does not match; Web chain may be selected. |
| URL not accepted by firewall | Firewall rejects | **Neither** API nor Web chain is selected. |
| Valid `GET /api/admin`, unauthenticated | Firewall accepts | API chain requires authentication; may receive `401`. |

**Takeaway:** chain order matters, but the firewall **does not wait until a chain matches** to inspect the request. If a request is rejected at the firewall, changing `@Order` or adding `permitAll` inside a chain will not fix the rejection.

### 8.1. What is the difference between `permitAll` and `web.ignoring`?

`permitAll` still lets the request pass through the security chain and appropriate security filters, and then permits access at the authorization step.

A configuration that **ignores security filters** like `web.ignoring()` (in supported versions) can leave the request unprotected by that chain's CSRF, authentication, security headers, and authorization. However, **do not assume `web.ignoring()` always bypasses the `HttpFirewall` step as well**: when the request still passes through `FilterChainProxy`, the firewall is applied before selecting the filter list. If the Servlet filter mapping or infrastructure **bypasses `DelegatingFilterProxy` completely**, that is a different path altogether.

Therefore, distinguish between:

1. A request passing through `FilterChainProxy` but selecting a chain without the usual security filters.
2. A request not going through the Spring Security Servlet filter registration at all.

These two cases do not have the same consequences for the firewall.

## 9. Rejected requests: HTTP status and handler depend on configuration

When `HttpFirewall` does not accept a request, it can throw `RequestRejectedException`. **This exception occurs before the security filters in the selected chain run.**

What happens next?

- Depending on the version and configuration, `FilterChainProxy` may pass the exception to a `RequestRejectedHandler` mechanism.
- One handler may return an HTTP status such as `400 Bad Request`.
- Another configuration may rethrow the exception, leaving it to the container or error-handling layer.
- A reverse proxy or Servlet container may reject the request **earlier** and emit a completely different response.

**Do not claim that every `RequestRejectedException` across all Spring Security versions returns the exact same status**. Check actual application behavior; tests may typically need to assert the exception or error response depending on the configured handler.

### 9.1. Why might a firewall-rejected response lack security headers?

Writers like `HeaderWriterFilter` run inside the selected security chain. However, `RequestRejectedException` can occur **before a chain is selected**, so the error response may not include `X-Frame-Options`, CSP, or caching headers produced by those writers.

That is not simply proof that `HeaderWriterFilter` is "broken". It reflects the firewall's position. If the architecture requires a baseline set of security headers on **every public response**, including errors generated by the gateway/container, design baseline headers at the layers capable of emitting those error responses and test them in practice.

### 9.2. Distinguishing firewall errors from `401`, `403`, and `404`

| Observed result | Potentially responsible component | Meaning to verify |
| --- | --- | --- |
| `RequestRejectedException` | Spring Security `HttpFirewall` | Request failed firewall input inspection. |
| `400` from container | Servlet container/HTTP parser | Request may not have reached Spring Security. |
| `401` | Authentication entry point | Request was handled by authentication mechanism; does not mean firewall rejected it. |
| `403` due to CSRF | `CsrfFilter` | CSRF token missing or invalid; not URL normalization. |
| `403` due to missing permissions | Authorization filter/handler | User is not permitted to access the resource. |
| `404` | MVC handler mapping / container / gateway | Resource not found; may have passed a valid security chain. |
| `502/503` | Proxy/ingress/CDN | Upstream unavailable; backend firewall may not have run. |

A request rejected by the firewall cannot be "fixed" by applying `permitAll` to a route. Conversely, a CSRF `403` should not be "fixed" by relaxing `StrictHttpFirewall`.

## 10. Unit testing `StrictHttpFirewall` with Spring Mock Servlet

Unit tests are best suited to directly prove **whether the firewall accepts or rejects constructed input**. They do not require starting all of Spring Boot.

### 10.1. Normal request is accepted

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.firewall.FirewalledRequest;
import org.springframework.security.web.firewall.StrictHttpFirewall;

import static org.junit.jupiter.api.Assertions.assertEquals;

class StrictHttpFirewallUnitTest {

    private final StrictHttpFirewall firewall = new StrictHttpFirewall();

    @Test
    void permitsOrdinaryServletPath() {
        var request = new MockHttpServletRequest("GET", "/reports/list");
        request.setServletPath("/reports/list");

        FirewalledRequest protectedRequest =
            firewall.getFirewalledRequest(request);

        assertEquals("/reports/list", protectedRequest.getServletPath());

        // When using the wrapper directly in unit tests, restore per contract.
        protectedRequest.reset();
    }
}
```

`MockHttpServletRequest` belongs to `spring-test`. The test above checks that a normal request object is accepted; it **does not** prove that the Servlet container/proxy sends the exact same request object for a public URL.

### 10.2. Path containing a semicolon is rejected under strict policy

```java
import org.springframework.security.web.firewall.RequestRejectedException;

import static org.junit.jupiter.api.Assertions.assertThrows;

// Add to StrictHttpFirewallUnitTest class above:
@Test
void rejectsSemicolonInPathByDefault() {
    var request = new MockHttpServletRequest("GET", "/reports;v=1/list");
    request.setServletPath("/reports;v=1/list");

    assertThrows(RequestRejectedException.class,
        () -> firewall.getFirewalledRequest(request));
}
```

This expectation aligns with `StrictHttpFirewall` versions that reject semicolons by default. If a dependency/project has been customized to allow semicolons, test the approved policy rather than forcing code changes just to pass a default test.

### 10.3. HTTP method outside the allowlist

```java
@Test
void rejectsUnexpectedHttpMethod() {
    var request = new MockHttpServletRequest("TRACE", "/reports/list");
    request.setServletPath("/reports/list");

    assertThrows(RequestRejectedException.class,
        () -> firewall.getFirewalledRequest(request));
}
```

This test shows that method filtering at the firewall is not authorization. There is no need to create `@PostMapping` or `@DeleteMapping` to test a rejected method, because the request is blocked before handler mapping.

### 10.4. Rejection and acceptance tests do not prove response status

`assertThrows(RequestRejectedException.class, ...)` only tests the **contract of the firewall implementation**. It does not test the HTTP `400` emitted by `RequestRejectedHandler` or the container. If the application customizes the handler, an integration test at the `FilterChainProxy` or Servlet container layer is needed to observe the actual status result.

Similarly, testing the firewall directly does not verify which API or WEB chain will be selected after the request is accepted.

## 11. Servlet integration testing: combining the firewall and security chains

Suppose the application has the two chains from section 8 and a test controller:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class FirewallDemoController {

    @GetMapping("/api/health")
    String apiHealth() {
        return "api-ok";
    }

    @GetMapping("/public/info")
    String publicInfo() {
        return "public-ok";
    }
}
```

When using `@SpringBootTest` and `@AutoConfigureMockMvc`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ServletFirewallChainIntegrationTest {

    @Autowired MockMvc mvc;

    @Test
    void validApiPathUsesApiSecurityChain() throws Exception {
        mvc.perform(get("/api/health"))
            .andExpect(status().isOk())
            .andExpect(header().string("X-Lab-Chain", "api"))
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"));
    }

    @Test
    void validPublicPathUsesWebChain() throws Exception {
        mvc.perform(get("/public/info"))
            .andExpect(status().isOk())
            .andExpect(header().string("X-Lab-Chain", "web"))
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"));
    }
}
```

This test proves that **valid requests** are routed into the two chains as designed within the test context. A marker header is convenient observational evidence, but it does not replace real authorization testing.

### 11.1. Why not hardcode `400` for every firewall-rejected request?

`RequestRejectedException` handling in MockMvc can differ from a real container and across `RequestRejectedHandler` configurations. A test like:

```java
// Illustrates the idea; DO NOT assert it always returns 400 on every configuration.
// mvc.perform(get("/reports;v=1/list"))
//     .andExpect(status().isBadRequest());
```

may fail if the exception is thrown and has not been converted into a response in the test context. First check **which handler mechanism is actually installed**, then write assertions for the status/error body according to the chosen API contract.

If you need to test **firewall rules**, the `assertThrows(RequestRejectedException>` unit test in section 10 is usually clearer. If you need to test **what the client receives**, run an integration test against a real HTTP server and measure status/headers.

### 11.2. Does a request after normalization select the right chain?

If the application accepts URL path parameters or uses reverse proxy rewriting, add matcher tests on the actually accepted paths. A request path rejected pre-matcher is a very different outcome from a request accepted and routed to the wrong chain by a matcher.

Do not arbitrarily enable `setAllowSemicolon(true)` and only check `200 OK`. Tests must confirm that the route gets **the right protection chain**, authorization is accurate, CSRF/CORS are not bypassed, and the path received by the controller does not cause unintended side effects.

## 12. Along the wire: reverse proxy and Servlet container can reject before the firewall

A request from a browser typically travels through:

```text
Browser -- HTTPS --> Gateway / CDN -- HTTP or internal HTTPS --> Servlet container
                                                      |
                                                      v
                                      Spring Security FilterChainProxy
                                                      |
                                                      v
                                                 HttpFirewall
```

This has several consequences:

- A proxy can **decode or normalize the path**, making the URL `HttpFirewall` sees differ from the public URL.
- A proxy can reject the request before forwarding; Java never receives the request.
- The container can block invalid HTTP requests at the parser/connector level.
- The container can restrict encoded slashes, header size, request-line, and URI syntax.
- Spring Security only inspects the request **after it actually reaches `FilterChainProxy`**.

### 12.1. Comparing HTTP clients with mock tests

```bash
# Example in a test environment; change domain to a host you are authorized to test.
curl -sS -D - -o /dev/null https://app.example.test/api/health

# Direct to backend, only when permitted.
curl -sS -D - -o /dev/null http://127.0.0.1:8080/api/health
```

On Windows PowerShell, use `curl.exe` and `-o NUL` instead of `/dev/null`. These commands inspect the **observed** response, without guaranteeing that the exact same raw request URL is received by both proxy and backend. To analyze a rejected URL, verify the path, method, host, redirects, and the request actually forwarded.

**Do not test abnormal requests on production without authorization and a test plan.** Scenarios with matrix parameters, encoded slashes, or malformed URLs should be tested in an authorized staging environment to avoid unnecessary logs/alerts or traffic impact.

### 12.2. Distinguishing where `400` comes from

| Observation | What to verify |
| --- | --- |
| `RequestRejectedException` log present from Spring Security | `HttpFirewall` likely rejected it; identify version/policy. |
| Container returns `400` with no application request log | HTTP parser/connector may have rejected it before filter registration. |
| Public HTTPS returns `400`, direct backend accepts valid URL | Gateway may apply different validation/rewriting. |
| Public returns `404`, backend returns `200` | Proxy path rewrite/routing may differ; do not assume firewall by default. |
| Backend reports `401` after firewall allows it through | Authentication entry point was invoked, not a firewall rejection. |
| Browser reports CORS error | Could be preflight/auth/CORS, not necessarily the firewall. |

When correlation is needed, use a request ID and safe logging across authorized layers. Avoid logging raw cookies, `Authorization`, CSRF tokens, and request data containing personal information.

## 13. Firewall and response security headers: two different checkpoints

`HttpFirewall` is called **before chain selection**; Servlet `HeaderWriterFilter` is a **security filter inside the selected chain**. That is why an early-rejected response may lack certain security headers that a 200 response normally has.

```mermaid
flowchart TD
    A[Request arrives at FilterChainProxy] --> B{HttpFirewall accepts?}
    B -->|No| C[RequestRejectedException / error path]
    B -->|Yes| D[Select SecurityFilterChain]
    D --> E[HeaderWriterFilter and other filters if configured]
    E --> F[Response has security headers per policy]
    C --> G[Error response does not necessarily pass through HeaderWriterFilter]
```

With Spring Security 6.x, security headers typically include `X-Content-Type-Options: nosniff`, cache headers, and `X-Frame-Options` per default config; HSTS is conditional on HTTPS. CSP usually must be configured explicitly by the application because script/style/API source policies cannot be guessed automatically.

**Do not misinterpret:** missing CSP/HSTS on a firewall-rejected request does not mean the firewall let a malicious request through. Conversely, a response with clean security headers does not prove the firewall checked the URI properly, nor does it prove authorization/CSRF are working.

If business requirements demand baseline security headers on **every public response**, including `400`/`502` errors generated by the server/gateway, configure the policy at the layer capable of emitting those responses — while avoiding conflicting CSP/HSTS/XFO between the backend and proxy.

## 14. Comparing with Reactive/WebFlux to avoid using the wrong API

The **SPRING_SECURITY_HTTP_PROTECTION** service covers both Servlet and Reactive, but **`HttpFirewall` in this lesson is a Spring Security Servlet API**. Do not carry `HttpFirewall` or `FirewalledRequest` verbatim into WebFlux.

| Topic | Servlet | Reactive/WebFlux |
| --- | --- | --- |
| Request abstraction | `HttpServletRequest` | `ServerWebExchange` / `ServerHttpRequest` |
| Security chain coordinator | `FilterChainProxy` | `WebFilterChainProxy` |
| Firewall discussed in this lesson | `HttpFirewall` / `StrictHttpFirewall` | Not the same Servlet `HttpFirewall` API |
| Chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Matcher | `RequestMatcher` | `ServerWebExchangeMatcher` |
| Header writer | `HeaderWriter` / `HeaderWriterFilter` | `ServerHttpHeadersWriter` / `HttpHeaderWriterWebFilter` |
| HTTP request handling | Servlet container, filters, MVC | Reactive HTTP server, WebFilters, WebFlux handlers |

WebFlux still requires evaluating **URI decoding, path matching, request validation, proxy rewriting, and authorization**. However, do not assume there is a reactive `StrictHttpFirewall` with the same setters/default behavior. URL and request protection layers must be studied according to the APIs of the Reactive server, Spring WebFlux, and the Spring Security version in use.

### 14.1. Why do the API differences matter?

The Servlet filter chain processes `HttpServletRequest` synchronously under the Servlet model (even with async dispatch), whereas WebFlux uses a reactive pipeline. A `FirewalledRequest` wrapper can change how a matcher sees the servlet path; `ServerWebExchange` has its own path/attribute mechanisms. Copying a `MockHttpServletRequest` unit test to `WebTestClient` does not test the same conditions.

In both stacks, ensure that:

1. Requests have path classification consistent with the router and security matchers.
2. Authorization does not rely on unnormalized/unvalidated request data.
3. CSRF and CORS are handled via their dedicated mechanisms.
4. Security headers are emitted on appropriate responses.
5. Proxies/HTTP servers do not introduce unintended divergent interpretations.

## 15. Troubleshooting conflicts during deployment

| Symptom | Possible cause | Investigation and resolution |
| --- | --- | --- |
| Normal `GET /admin` works, URL with `;` is rejected | `StrictHttpFirewall` blocks semicolons; container may also enforce rules. | Identify the rejecting layer; justify matrix variables before considering relaxation. |
| URL with `%2F` works locally but is blocked in staging | Proxy, container, or firewall has a different encoded slash policy. | Compare HTTP requests across each hop; prefer URL designs without encoded separators. |
| `RequestRejectedException` appears before authentication logs | Firewall runs before chain selection. | Do not misinvestigate `AuthenticationEntryPoint` or `AccessDeniedHandler`. |
| Added `permitAll` but request is still rejected | Rejection occurs before authorization. | Check input/path/method and firewall policy; do not relax auth rules. |
| MockMvc throws exception while production returns `400` | Different error handler/Servlet container. | Test the firewall contract and final HTTP response separately. |
| `400` response lacks `nosniff` or CSP | Error may be generated before `HeaderWriterFilter` or at proxy. | Find the response-emitting layer; configure error baseline there if needed. |
| `POST` gets `403` even with normal URL | Missing CSRF token or insufficient permissions. | Check `CsrfFilter`/authorization; do not relax the firewall. |
| Browser reports CORS error on `OPTIONS` preflight | Incorrect CORS config or preflight auth; method could also be blocked if firewall customized. | Test `OPTIONS`, Origin, request headers, credentials, and method allowlist. |
| API does not receive WEB chain marker header | Request belongs to API chain. | Check matcher/`@Order`; do not assume writers merge across chains. |
| Java logs show no request while client receives `502` | Gateway/upstream failure before backend. | Check ingress/CDN and health; do not blame Servlet firewall. |
| HSTS missing on HTTP backend | Backend does not recognize a secure request. | Check public HTTPS and trusted forwarding; HSTS is distinct from firewall. |
| URL is rewritten by proxy before reaching backend | Matcher sees a different backend path than the public path. | Test routes and protection rules against the actual URL received by backend. |
| Allowed encoded slash, still getting 400 | Servlet container/proxy rejects earlier. | Stop blindly relaxing every layer; review URI design and connector settings. |
| Success tests pass but sensitive endpoint still accessed unauthorized | Firewall only checks request shape. | Write dedicated authorization/IDOR, session, and CSRF tests. |
| Static assets bypass security chain | Assets served by server/CDN without hitting backend. | Manage security headers and caching at the asset-serving layer. |

### Seven-step investigation process

1. **Confirm the specific request:** URL, method, query, status, scheme, host, authentication context, and timestamp.
2. **Identify the layer emitting the response:** CDN/gateway, container, or Spring Security backend.
3. **Look for firewall evidence:** is there a `RequestRejectedException`, or did a parser reject before entering Java?
4. **Identify the firewall policy and version:** default `StrictHttpFirewall` or custom `HttpFirewall`/`WebSecurityCustomizer`?
5. **Identify chain and matcher:** if the request was accepted, which chain was selected and what are the authorization rules?
6. **Verify downstream protections:** are CSRF, CORS, authentication, security headers, session/cookie, and caching accurate?
7. **Apply the narrowest fix and add regression tests:** keep request URIs standard; do not relax all strict rules to bypass a functional error.

## 16. Practice scenarios with guided answers

### Scenario A — Allowing an unusual URL with `permitAll`?

The development team hits a `RequestRejectedException` for `/reports;v=1/list` and adds `requestMatchers("/reports/**").permitAll()`.

**Guidance:** `permitAll` runs during authorization after a chain has been selected. If the firewall rejects earlier, this change does not address the root cause. Evaluate whether matrix variables are genuinely needed and how the container/matcher handles `;`.

### Scenario B — API matcher selected incorrectly?

A `GET /api/health` request receives `X-Lab-Chain: api` while `GET /public/info` receives `X-Lab-Chain: web`. A URL containing an encoded slash is rejected before both.

**Guidance:** the marker proves which chain is selected for valid requests. A firewall-rejected URL has not selected any chain; do not blame `@Order` without evidence.

### Scenario C — Encoded slash in path variable

An API passes an ID containing `/` via `%2F`. Staging returns `400` while dev localhost works.

**Guidance:** inspect path decoding at the reverse proxy, Servlet container, and firewall. Prefer an ID format that does not need separators in the path or move structured content into a validated body/query. Do not relax both proxy and firewall without a security review.

### Scenario D — POST missing CSRF token

`POST /settings` using a cookie session returns `403`. The request path is valid and the firewall reports no errors.

**Guidance:** CSRF/authorization are independent mechanisms. Inspect the CSRF token and session; do not modify `StrictHttpFirewall` to fix a `403`.

### Scenario E — TRACE method

A client sends a `TRACE` method to the API and gets rejected. The team wants to enable all HTTP methods using the unsafe option.

**Guidance:** accept only methods required by the business logic; an unfamiliar method does not inherently have access rights to endpoints. Do not open the entire allowlist just to make an old testing tool run.

### Scenario F — `400` missing CSP

A malformed request receives a `400` from the container without `Content-Security-Policy`. A valid `GET /health` through Spring Security has CSP.

**Guidance:** the container may reject before `DelegatingFilterProxy`. If baseline security headers are required on public errors, configure them at the response-emitting layer and test that they do not conflict with CSP at the gateway.

### Scenario G — Static assets and `web.ignoring`

One asset skips security filters while still passing through the servlet filter registration; another asset is served directly by a CDN.

**Guidance:** these are two different paths. `web.ignoring` should not be equated with completely bypassing `FilterChainProxy`; CDN assets do not receive headers from the Java backend if the backend is not called.

### Scenario H — Does WebFlux have StrictHttpFirewall?

A learner writes `@Bean StrictHttpFirewall` in a WebFlux application and expects `ServerWebExchangeMatcher` to use it.

**Guidance:** that is a Servlet API; Reactive has its own pipeline and abstractions. Check URI/path policies in WebFlux/Reactive server and write appropriate tests with WebTestClient.

### Scenario I — 403 authorization vs. 400 firewall

`GET /admin` when under-privileged returns `403`; `GET /admin;test=1` throws `RequestRejectedException` before authentication.

**Guidance:** the first case passed request validation and was blocked on permissions; the second case failed input validation conditions. Do not treat both as the same "403 security error".

### Scenario J — Different response through gateway

Direct backend returns `200` for `/api/health`, while the public gateway returns `404` due to wrong path rewriting.

**Guidance:** do not assume HttpFirewall rejected it. Compare the public URL, upstream target, and path received by the backend; if the request never reached the backend, fix gateway routing first.

## 17. Production checklist and safety principles

1. **Understand the position:** Servlet `HttpFirewall` is applied by `FilterChainProxy` **before selecting `SecurityFilterChain`**.
2. **Keep strict by default:** relax rules only with clear requirements, risk assessment, and regression tests.
3. **Do not cure rejections with `permitAll`:** authorization sits after the request validation step.
4. **Do not confuse statuses:** `RequestRejectedException`, container `400`, auth `401`, and CSRF/authorization `403` have different sources.
5. **Check proxy/container:** decoded paths and URL normalization may differ before the request reaches Java.
6. **Use APIs in the right place:** customize `HttpFirewall` in `WebSecurity` configuration, not as a security filter added after chain selection.
7. **Test both valid and abnormal inputs:** unit test firewall; integration test chains; measure HTTP responses through staging/public.
8. **Maintain other defense layers:** CSRF, CORS, security headers/CSP, HSTS, session/cookie, HTTP firewall, and authorization each have distinct responsibilities.
9. **Do not assume all errors have `200`-like security headers:** pre-chain rejections or gateway errors need appropriate layer policies.
10. **Distinguish Servlet from Reactive:** do not apply Servlet `StrictHttpFirewall` directly to WebFlux.
11. **Limit sensitive log data:** avoid logging raw tokens, cookies, Authorization headers, or URIs containing secrets.
12. **After any firewall change, verify chain selection and authorization:** the ultimate goal is not merely returning `200`, but ensuring the right request traverses the right protections.

### References

- [Spring Security Reference — Servlet Architecture / FilterChainProxy](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security Reference — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html)
- [Spring Security API — HttpFirewall](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/firewall/HttpFirewall.html)
- [Spring Security API — StrictHttpFirewall](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/firewall/StrictHttpFirewall.html)
- [Spring Security API — DefaultHttpFirewall](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/firewall/DefaultHttpFirewall.html)
- [Spring Security API — RequestRejectedException](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/firewall/RequestRejectedException.html)
- [Spring Security API — FilterChainProxy](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/FilterChainProxy.html)
- [Spring Security Reference — Servlet HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html)
- [Spring Security Reference — Reactive Security Architecture](https://docs.spring.io/spring-security/reference/reactive/architecture.html)
- [Jakarta Servlet specification](https://jakarta.ee/specifications/servlet/)
