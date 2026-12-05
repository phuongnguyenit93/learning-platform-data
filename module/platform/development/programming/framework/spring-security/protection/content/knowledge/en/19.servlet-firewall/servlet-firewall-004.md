# contextPath, servletPath, pathInfo, and Data Used for Matching

## 1. Why must we distinguish the path components of a Servlet request?

In the **Servlet Firewall** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, we learn how Spring Security processes an HTTP request before applying defense layers such as authentication, authorization, CSRF, CORS, security headers, CSP, HSTS, and session protection. A critical security decision is **selecting the right `SecurityFilterChain` and `RequestMatcher` for the resource the application will handle**.

Consider a simple HTTP request:

```http
GET /portal/admin/reports/2026?format=pdf HTTP/1.1
Host: app.example.test
```

Here, `/portal` could be the application's **context path**, while `/admin/reports/2026` could be the path portion used for routing and permission checks. Yet that is only one **possibility**: the actual outcome depends on servlet mappings and any transformations performed by the gateway/Servlet container.

If a team writes the rule:

```java
.requestMatchers("/portal/admin/**").hasRole("ADMIN")
```

thinking it must match the full URL visible in the browser, the rule may **fail to match** in an application where the matcher evaluates the path **inside the application, excluding the context path**. When an overly broad fallback rule like `permitAll` exists, this mistake can compromise authorization.

Conversely, if a dedicated servlet is mounted at `/api/*`, `servletPath` and `pathInfo` can be two separate parts. A matcher inspecting only `servletPath` while ignoring `pathInfo` may fail to distinguish `/api/public` from `/api/admin` if every request carries `servletPath=/api`.

**Goal of this lesson:** understand precisely which path components the Servlet API provides, what data Spring Security matchers read, and the role of `HttpFirewall` in providing a sufficiently consistent view before selecting a security chain.

### Learning Outcomes

After this lesson, you can:

1. Distinguish `getRequestURI()`, `getContextPath()`, `getServletPath()`, `getPathInfo()`, and `getQueryString()`.
2. Explain why the context path should not be arbitrarily prepended to security patterns when matchers operate on in-application paths.
3. Predict how servlet mappings such as `/`, `/api/*`, or a specific servlet mapping affect `servletPath` and `pathInfo`.
4. Distinguish the behavior of matchers such as `AntPathRequestMatcher`, `MvcRequestMatcher`, and `PathPattern`-based matchers depending on version.
5. Understand the role of `StrictHttpFirewall`/`FirewalledRequest` in rejecting ambiguous paths before matching.
6. Write unit tests and MockMvc tests to verify chain selection, authorization, and Servlet path attributes.
7. Diagnose discrepancies caused by reverse proxies, context roots, servlet mappings, containers, encoding, and dispatcher types.
8. Recognize which parts belong to Servlet and which require a different approach when a system uses Reactive/WebFlux.

## 2. Five concepts that must be kept separate

The HTTP client sends a **request-target**. The Servlet container parses that request and exposes values via `HttpServletRequest`.

Suppose the application is deployed at context path `/portal`, a servlet has mapping `/api/*`, and the client sends:

```http
GET /portal/api/orders/42?expand=items HTTP/1.1
Host: app.example.test
```

An illustrative set of values could be:

| Value | Example | Role |
| --- | --- | --- |
| HTTP request-target | `/portal/api/orders/42?expand=items` | Request target string at the HTTP/1.1 layer; includes query. |
| `getRequestURI()` | `/portal/api/orders/42` | URI path provided by the container; **does not** contain the query string. |
| `getContextPath()` | `/portal` | Prefix where the Servlet application is mounted. |
| `getServletPath()` | `/api` | Path portion matching servlet mapping `/api/*` in the example. |
| `getPathInfo()` | `/orders/42` | Remaining path portion after the servlet mapping, per the Servlet API. |
| `getQueryString()` | `expand=items` | Query string, **not** a path segment. |

This is **an example for a specific mapping**, not a fixed formula for every servlet. If `DispatcherServlet` uses the `/` mapping, `servletPath` typically reflects the longer application path and `pathInfo` may be `null`.

### 2.1. The `contextPath` field

`getContextPath()` represents the application's location within the Servlet container:

- An application at the root context typically has an **empty string** `""` as `contextPath`, not `"/"`.
- An application deployed under `/portal` has `contextPath` `"/portal"`.
- A container invoked via a reverse proxy may not know about an external public URL prefix added by the gateway.

The context path **does not automatically mean "route inside the application"**. Many Spring Security path matchers evaluate paths **relative to the context root**, so a rule `/admin/**` is usually what should be written even when the public URL is `/portal/admin/**`.

However, **do not assume every `RequestMatcher` shares the same contract**: a custom matcher can read `getRequestURI()` and handle context path its own way. Always identify which matcher implementation is in use.

### 2.2. The `servletPath` field

`getServletPath()` relates to how the Servlet container maps the request to a servlet. It does not simply always equal `getRequestURI().substring(getContextPath().length())`.

If the application uses a Servlet mapping like `/api/*`, in many situations:

```text
requestURI  = /portal/api/orders/42
contextPath = /portal
servletPath = /api
pathInfo    = /orders/42
```

Yet with DispatcherServlet's `/` Servlet mapping in a typical MVC application, a request may appear as:

```text
requestURI  = /portal/api/orders/42
contextPath = /portal
servletPath = /api/orders/42
pathInfo    = null
```

Two sets of values share the exact same **client URL** yet differ by **servlet mapping**. This is essential to know before writing custom matchers.

### 2.3. The `pathInfo` field

`getPathInfo()` is the extra path portion following the servlet path for the corresponding mapping type. It **can be `null`**, not always an empty string.

A common mistake:

```java
// Error-prone: pathInfo can be null.
boolean looksPublic = request.getPathInfo().startsWith("/public/");
```

This risks both a `NullPointerException` and ignoring `servletPath` for servlets where path info only holds the trailing portion. For security matching, prefer framework-supported matchers aligned with the servlet mapping rather than concatenating path parts with unclear semantics.

### 2.4. The `requestURI` field

`getRequestURI()` returns the URI path presented by the container, including the context path. It excludes the query string, yet may retain encoded information or path parameters that differ from how `servletPath`/`pathInfo` are represented by the container.

**Do not use `requestURI.startsWith("/public")` to conclude a request belongs to public policy** if the application is mounted under another context path or receives unnormalized paths.

### 2.5. The `queryString` field

`GET /admin/reports?format=pdf` and `GET /admin/reports?format=csv` are normally **the same path route**, differing only in query parameters.

Many standard path matchers exclude the query string from path matching. However, a custom `RequestMatcher` **can** inspect method, query, headers, or other request properties. If a parameter alters which resource or tenant the user accesses, resource-layer authorization must still validate that parameter.

## 3. Path decomposition diagram

```mermaid
flowchart TD
    R["HTTP request-target: /portal/api/orders/42?expand=items"] --> Q["Strip query for requestURI: /portal/api/orders/42"]
    Q --> C["contextPath: /portal"]
    Q --> S["In-application path portion: /api/orders/42"]
    S --> M{"Which servlet mapping?"}
    M -->|"mapping /api/*"| A["servletPath=/api; pathInfo=/orders/42"]
    M -->|"DispatcherServlet mapping /"| B["servletPath=/api/orders/42; pathInfo=null (common example)"]
    R --> Z["queryString: expand=items"]
```

The diagram helps recall that **one request-target can be represented by multiple servlet path/path info pairs**. Actual splitting is governed by the Servlet container; do not substitute diagrams for tests against your project's mappings.

## 4. Servlet mappings change the data matchers can see

The Servlet API supports several URL mapping styles. In a Java web application, servlets may be registered via `web.xml`, `@WebServlet`, or Spring Boot Servlet registrations.

### 4.1. Spring MVC `/` mapping

With `DispatcherServlet` mapped to `/`, a request arrives at a controller:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ReportController {
    @GetMapping("/admin/reports")
    String reports() {
        return "private-report";
    }
}
```

If the context path is `/portal`, the external URL is:

```text
GET /portal/admin/reports
```

Typically the controller mapping `/admin/reports` and security path matcher focus on the path **inside the application**, rather than adding `/portal` to every pattern.

### 4.2. `/api/*`-style mapping

Suppose there is another servlet:

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

@WebServlet("/api/*")
public class ApiServlet extends HttpServlet {
    // Can override doGet/doPost as needed; this is only a mapping example.
}
```

With URL `/portal/api/orders/42`:

```text
getContextPath() = "/portal"
getServletPath() = "/api"
getPathInfo()    = "/orders/42"
```

This is an illustrative example of prefix mapping. A matcher checking only `getServletPath().equals("/api")` will match **everything under `/api/*`** and will not distinguish `/orders/public` from `/orders/admin`.

### 4.3. Exact mapping and extension mapping

An exact path Servlet mapping like `/health` or extension mapping like `*.do` can yield different `servletPath`/`pathInfo` values than prefix mappings.

Therefore:

- Do not guess `pathInfo` based on the URL shown in the browser.
- Do not assume every servlet splits paths the same way DispatcherServlet does.
- When multiple servlet registrations exist, document **which mapping belongs to Spring MVC** and which belongs to another servlet.

### 4.4. Illustrative observation table

| Context | Servlet mapping | Request URI | Common `servletPath` | Common `pathInfo` |
| --- | --- | --- | --- | --- |
| Root `""` | `/` | `/admin/reports` | `/admin/reports` | `null` |
| `/portal` | `/` | `/portal/admin/reports` | `/admin/reports` | `null` |
| `/portal` | `/api/*` | `/portal/api/orders/42` | `/api` | `/orders/42` |
| Root `""` | `/api/*` | `/api/health` | `/api` | `/health` |
| `/portal` | Exact `/health` | `/portal/health` | `/health` | Typically `null` |

The table shows **common outcomes by mapping**, not a substitute for the Servlet specification or testing on a specific container. Requests with path parameters, encoded separators, or forwards can introduce additional details requiring verification.

## 5. What data does Spring Security pull for matching?

There is no single answer across all `RequestMatcher` types. Distinguish:

1. **Matcher selecting `SecurityFilterChain`** — configured via `http.securityMatcher(...)` or an equivalent mechanism.
2. **Matcher in authorization rules** — configured via `authorizeHttpRequests(...requestMatchers(...))`.
3. **Other specialized matchers** — such as matchers for CSRF exclusions or conditional header writers.
4. **Custom matchers** — can read whatever request attributes you choose.

### 5.1. `FilterChainProxy` runs `HttpFirewall` before matchers

```mermaid
flowchart LR
    A[Servlet container] --> B[DelegatingFilterProxy]
    B --> C[FilterChainProxy]
    C --> D[HttpFirewall inspects and wraps request]
    D --> E{Select SecurityFilterChain via matcher}
    E --> F[Auth/CSRF/HeaderWriter/Authorization filters]
    F --> G[Handler]
    D -->|Request rejected| X[RequestRejectedException]
```

Thus, when we say "the matcher sees `servletPath`", remember the matcher is normally working on **`FirewalledRequest`**, not directly on the raw request sent by an HTTP client.

A request rejected by `StrictHttpFirewall` due to an unnormalized path **is not selected into any security chain**. `permitAll` does not cure this rejection.

### 5.2. `AntPathRequestMatcher`: `servletPath` + `pathInfo`

In Spring Security Servlet 6.x's historical `AntPathRequestMatcher`, the matched path is essentially **`servletPath + pathInfo`**, while the query string does not decide path matching. When `pathInfo` is `null`, the matcher does not treat the literal string `"null"` as part of the path.

For example, if a Servlet request has:

```text
requestURI  = /portal/api/orders/42
contextPath = /portal
servletPath = /api
pathInfo    = /orders/42
```

then the matcher `/api/orders/**` can match. The pattern `/portal/api/orders/**` will not match automatically just because that is the full client URI.

**Version note:** `AntPathRequestMatcher` is a legacy API, deprecated/slated for replacement in some modern Spring Security versions. Use it to **understand semantics and test existing projects**, not as a mandatory choice for every new project.

### 5.3. `MvcRequestMatcher`: establishing the right MVC context

`MvcRequestMatcher` uses `HandlerMappingIntrospector` to match the way Spring MVC does. Consequently, MVC security rules stay aligned with how MVC processes paths rather than reimplementing controller router logic manually.

When the Spring MVC servlet **is not mapped at `/`**, for instance DispatcherServlet at `/mvc/*`, you may need to explicitly specify `servletPath` on `MvcRequestMatcher`. Otherwise, the matcher may interpret patterns under an unexpected context.

Illustrative Spring Security 6.x example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.servlet.util.matcher.MvcRequestMatcher;
import org.springframework.web.servlet.handler.HandlerMappingIntrospector;

@Bean
SecurityFilterChain mvcChain(
        HttpSecurity http,
        HandlerMappingIntrospector introspector) throws Exception {

    MvcRequestMatcher.Builder mvc =
        new MvcRequestMatcher.Builder(introspector)
            .servletPath("/mvc");

    http.authorizeHttpRequests(auth -> auth
        .requestMatchers(mvc.pattern("/admin/**"))
            .hasRole("ADMIN")
        .requestMatchers(mvc.pattern("/public/**"))
            .permitAll()
        .anyRequest().authenticated());

    return http.build();
}
```

This example assumes **DispatcherServlet is actually mapped at `/mvc/*`**, Spring MVC provides an appropriate `HandlerMappingIntrospector`, and the project's policy protects MVC routes beneath that servlet. It is not a universal configuration for all servlets, nor is it an immutable API across all Spring Security releases.

**Key point:** `servletPath("/mvc")` on the builder serves to specify the **Servlet mapping**. It is not where you write `contextPath="/portal"`.

### 5.4. `PathPattern`-based matchers

Newer Spring Security/Spring Framework versions include matchers based on `PathPattern`, such as `PathPatternRequestMatcher` depending on the API supported in the corresponding version. Pattern matching over parsed paths has different semantics from Ant-style string matchers, particularly regarding segments and encoding.

Do not migrate from Ant/MVC matchers to PathPattern matchers by **copying all patterns verbatim without testing**. Verify:

- Is the pattern relative to the context root or does it have a dedicated base/servlet path?
- At what step does the framework parse/decode path segments?
- Does the servlet mapping involve multiple servlets?
- Are there gateway rewrites or different context roots across environments?
- Have sensitive routes been tested with the new matcher?

### 5.5. Which custom matchers easily introduce vulnerabilities?

Anti-pattern:

```java
// Do not use as an authorization rule for sensitive resources.
RequestMatcher unsafePublic = request ->
    request.getRequestURI().startsWith("/public/");
```

This rule ignores differences in context path and path representation, and easily breaks if the application is deployed at `/portal`. It also bypasses URL normalization, servlet mapping, and cross-layer differences.

If you must write a custom matcher, explicitly define which layer's path is read, how the path was checked by the firewall, segment semantics, case/encoding, and test both valid and ambiguous requests.

## 6. `securityMatcher` and `requestMatchers` do not share the same responsibility

Suppose an application has both an API and a web UI:

```java
@Bean
@Order(1)
SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/health").permitAll()
            .anyRequest().authenticated())
        .httpBasic(Customizer.withDefaults());

    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain webChain(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/public/**").permitAll()
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults());

    return http.build();
}
```

These are two illustrative methods in a `@Configuration` class, with appropriate imports for `Bean`, `Order`, `HttpSecurity`, `SecurityFilterChain`, and `Customizer`. The example should not be used verbatim to replace production config; login URLs, CSRF, CORS, and sessions still need full design.

Distinguish:

- `securityMatcher("/api/**")`: **whether the API chain claims this request**.
- `requestMatchers("/api/health").permitAll()`: **once inside the API chain**, whether this endpoint is publicly accessible.
- `anyRequest().authenticated()`: fallback **inside the selected chain**, not automatically applied to requests that do not enter that chain.

A dangerous mistake is using `securityMatcher("/admin/**")` to build an ADMIN chain, and then giving the fallback chain an overly broad `permitAll()`. If the ADMIN chain's path matching fails due to confusing context path/`servletPath`, admin resources can fall into an unintended fallback. **Always keep a conservative fallback policy and test chain selection against real Servlet mappings.**

## 7. Example table of data matchers use to decide

| Client/backend URI | Servlet mapping | `contextPath` | `servletPath` | `pathInfo` | For Servlet Ant-style paths, the path to match is typically |
| --- | --- | --- | --- | --- | --- |
| `/admin/reports` | `/` | `""` | `/admin/reports` | `null` | `/admin/reports` |
| `/portal/admin/reports` | `/` | `/portal` | `/admin/reports` | `null` | `/admin/reports` |
| `/portal/api/orders/42` | `/api/*` | `/portal` | `/api` | `/orders/42` | `/api/orders/42` |
| `/portal/api/public/items` | `/api/*` | `/portal` | `/api` | `/public/items` | `/api/public/items` |
| `/portal/api/health?verbose=true` | `/api/*` | `/portal` | `/api` | `/health` | `/api/health` |
| `/portal/health` | Exact `/health` | `/portal` | `/health` | `null` | `/health` |

**Table assumptions:** the HTTP request has passed the container and firewall, path values are ordinary, and mappings produce the illustrated results. When using `MvcRequestMatcher` or `PathPatternRequestMatcher`, verify the exact matcher API rather than assuming it concatenates strings identically to Ant matchers in all cases.

## 8. Unit testing: directly observing `contextPath`, `servletPath`, and `pathInfo`

Spring Test's `MockHttpServletRequest` lets you populate each field and test matchers against known inputs. This is a good way to learn semantics without running a real HTTP server.

### 8.1. A request in the root context

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

class ServletPathComponentsTest {

    @Test
    void defaultServletMappingAtRootContext() {
        var request = new MockHttpServletRequest(
            "GET", "/admin/reports");

        request.setContextPath("");
        request.setServletPath("/admin/reports");

        assertEquals("/admin/reports", request.getRequestURI());
        assertEquals("", request.getContextPath());
        assertEquals("/admin/reports", request.getServletPath());
        assertNull(request.getPathInfo());
    }
}
```

This is a **test-constructed request object**. `MockHttpServletRequest` does not run Tomcat/Jetty's Servlet mapping algorithm; we declared `servletPath` manually.

### 8.2. A request in context `/portal` with mapping `/api/*`

```java
@Test
void prefixMappedServletSeparatesServletPathAndPathInfo() {
    var request = new MockHttpServletRequest(
        "GET", "/portal/api/orders/42");

    request.setContextPath("/portal");
    request.setServletPath("/api");
    request.setPathInfo("/orders/42");
    request.setQueryString("expand=items");

    assertEquals("/portal/api/orders/42", request.getRequestURI());
    assertEquals("/portal", request.getContextPath());
    assertEquals("/api", request.getServletPath());
    assertEquals("/orders/42", request.getPathInfo());
    assertEquals("expand=items", request.getQueryString());
}
```

This test shows why you should not take only `servletPath` to represent the entire `/api/orders/42` route in a prefix-mapped servlet.

### 8.3. Testing Ant matcher according to the semantics of the version in use

In applications still using `AntPathRequestMatcher` in Spring Security 6.x:

```java
import org.springframework.security.web.util.matcher.AntPathRequestMatcher;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Test
void antMatcherSeesServletPathPlusPathInfoButNotContextPath() {
    var request = new MockHttpServletRequest(
        "GET", "/portal/api/orders/42");

    request.setContextPath("/portal");
    request.setServletPath("/api");
    request.setPathInfo("/orders/42");

    assertTrue(new AntPathRequestMatcher(
        "/api/orders/**").matches(request));

    assertFalse(new AntPathRequestMatcher(
        "/portal/api/orders/**").matches(request));
}
```

**Limitation:** this test proves **`AntPathRequestMatcher` of the tested version** handles the constructed mock object as shown. It does not prove that every matcher automatically chosen from the DSL string `requestMatchers(...)` uses the exact same implementation.

### 8.4. Testing that query does not alter path matching

```java
@Test
void queryStringIsNotPartOfAntPath() {
    var request = new MockHttpServletRequest(
        "GET", "/portal/api/orders/42");

    request.setContextPath("/portal");
    request.setServletPath("/api");
    request.setPathInfo("/orders/42");
    request.setQueryString("admin=true");

    assertTrue(new AntPathRequestMatcher(
        "/api/orders/**").matches(request));
}
```

Even so, `admin=true` can impact **business logic or resource selection** if a controller reads it; the query not deciding the path matcher **does not mean the query is always safe**.

## 9. Unit testing `StrictHttpFirewall`: inspecting inputs before matching

When a request has an abnormal path, `HttpFirewall` processes it before chain matchers. Example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.firewall.FirewalledRequest;
import org.springframework.security.web.firewall.RequestRejectedException;
import org.springframework.security.web.firewall.StrictHttpFirewall;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ServletPathFirewallUnitTest {

    private final StrictHttpFirewall firewall = new StrictHttpFirewall();

    private MockHttpServletRequest request(String uri, String servletPath) {
        var request = new MockHttpServletRequest("GET", uri);
        request.setServletPath(servletPath);
        return request;
    }

    @Test
    void acceptsCanonicalPath() {
        FirewalledRequest safe =
            firewall.getFirewalledRequest(
                request("/admin/reports", "/admin/reports"));

        assertEquals("/admin/reports", safe.getServletPath());
        safe.reset();
    }

    @Test
    void rejectsSemicolonByDefault() {
        assertThrows(RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(
                request("/admin;v=1/reports",
                        "/admin;v=1/reports")));
    }

    @Test
    void rejectsUnnormalizedPath() {
        assertThrows(RequestRejectedException.class,
            () -> firewall.getFirewalledRequest(
                request("/public/../admin/reports",
                        "/public/../admin/reports")));
    }
}
```

Expected results follow default `StrictHttpFirewall` behavior in many modern Spring Security versions. If a version differs or relaxing options were enabled, verify actual behavior instead of altering test URLs to force a "pass".

### 9.1. Important limitation of mocks

`MockHttpServletRequest` **does not simulate HTTP connector URL parsing**. Tomcat/Jetty/Undertow or a reverse proxy may reject or rewrite a URL **before** Spring Security ever sees it.

Therefore, the `RequestRejectedException` tests above only prove the firewall rejects the constructed request object. To evaluate which status, chain, and resource a production application produces for an abnormal URI, test against a **real Servlet HTTP server**.

### 9.2. When does `RequestRejectedException` become HTTP 400?

That depends on `RequestRejectedHandler` and how error handling is configured in Spring Security/the container. An `assertThrows(...)` unit test alone does not prove HTTP clients always receive `400`. If the container rejects a request before filters run, Spring Security may have **no rejection log at all**.

## 10. MockMvc: testing context path in security rules

Suppose `ReportController` has `@GetMapping("/admin/reports")`, plus a public endpoint:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class DemoResourceController {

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

Illustrative security configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class DemoWebSecurityConfig {

    @Bean
    SecurityFilterChain webChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())
            .httpBasic(Customizer.withDefaults());

        return http.build();
    }
}
```

Rules specify **in-application paths**, without adding context path `/portal` to patterns when the project's matcher follows those semantics. This is a Servlet Spring Security 6.x example in an application using standard MVC mappings; verify the matcher type used by the DSL at runtime.

### 10.1. Testing context path without accidentally granting access

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ServletContextPathSecurityTest {

    @Autowired MockMvc mvc;

    @Test
    void publicRouteWorksInsidePortalContext() throws Exception {
        mvc.perform(get("/portal/public/info")
                .contextPath("/portal")
                .servletPath("/public/info"))
            .andExpect(status().isOk());
    }

    @Test
    void adminRouteRequiresAdminInsidePortalContext() throws Exception {
        mvc.perform(get("/portal/admin/reports")
                .contextPath("/portal")
                .servletPath("/admin/reports")
                .with(user("reader").roles("USER")))
            .andExpect(status().isForbidden());

        mvc.perform(get("/portal/admin/reports")
                .contextPath("/portal")
                .servletPath("/admin/reports")
                .with(user("owner").roles("ADMIN")))
            .andExpect(status().isOk());
    }
}
```

`user(...)` requires `spring-security-test`. The test configuration must load the security chain and controller properly; `MockMvc` does not become an HTTP server with TLS/proxy. `servletPath(...)` is set explicitly so the example aligns with the API paths; in a real app, it comes from the container's Servlet mapping.

**Most important result:** admin requests under `/portal` still require the ADMIN role. If tests only check `200` for ADMIN without a `403` case for USER, misconfigured authorization can go undetected.

### 10.2. Errors that can be masked by an overly broad fallback

Anti-pattern:

```java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/portal/admin/**").hasRole("ADMIN")
    .anyRequest().permitAll());
```

In a system where matchers evaluate paths relative to the context root, a pattern containing `/portal` may fail to match `/admin/reports`; `anyRequest().permitAll()` can then expose admin routes publicly.

**Avoid a `permitAll` fallback** in applications holding sensitive resources. In systems with multiple security chains, also ensure there is an appropriate fallback chain when specialized `securityMatcher`s do not match.

## 11. Observing paths via a controller to verify mappings

In test/staging environments, you can create an endpoint **solely for diagnosing** Servlet path values:

```java
import java.util.LinkedHashMap;
import java.util.Map;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ServletPathDiagnosticController {

    @GetMapping("/demo/path")
    Map<String, Object> path(HttpServletRequest request) {
        var values = new LinkedHashMap<String, Object>();

        values.put("requestURI", request.getRequestURI());
        values.put("contextPath", request.getContextPath());
        values.put("servletPath", request.getServletPath());
        values.put("pathInfo", request.getPathInfo());
        values.put("queryString", request.getQueryString());

        return values;
    }
}
```

This helps understand container mapping, yet **should not be exposed publicly in production**; paths can contain sensitive information in the URI/query. Keep the endpoint in a test profile, restrict access, and avoid logging tokens or unnecessary request headers.

For `GET /portal/demo/path?x=1` when DispatcherServlet maps `/`, an illustrative response might contain:

```json
{
  "requestURI": "/portal/demo/path",
  "contextPath": "/portal",
  "servletPath": "/demo/path",
  "pathInfo": null,
  "queryString": "x=1"
}
```

If the servlet mapping differs, treat observed real results **as data**, without forcing output to match assumptions.

### 11.1. Why not debug by writing raw URIs to every log?

URLs/queries can contain personal identifiers, misplaced embedded tokens, or control characters intended to corrupt logs. When `requestURI` observation is needed, use a protected test endpoint with escaping/correlation IDs and limited retention. Do not log `Authorization`, session cookies, or CSRF tokens in study logs.

## 12. Multiple servlets: risk of mistaking `servletPath` for a route prefix

A Spring Boot app can run both an MVC `DispatcherServlet` and register another servlet, such as an admin console, a legacy servlet, or a third-party library.

Example:

```text
DispatcherServlet  -> mapping /
LegacyReportServlet -> mapping /legacy/*
```

Request `/legacy/reports/42` can have:

```text
servletPath = /legacy
pathInfo    = /reports/42
```

If a custom matcher compares `servletPath` against `/legacy/reports/42`, it will not match, because `/reports/42` lives in `pathInfo`.

Conversely, a matcher designed for Spring MVC does not automatically protect a non-MVC servlet in the exact same way as MVC route mappings. With multiple servlet registrations, you should:

1. Explicitly document each component's servlet mapping.
2. Choose appropriate matchers for **MVC routes** and for **non-MVC servlets**.
3. Ensure `SecurityFilterChain` protects the entire sensitive URI, not merely the servlet prefix.
4. Maintain a conservative fallback policy for requests not matching a specialized chain.
5. Verify resource-level authorization inside the final servlet/handler.
6. Test real requests through the container, not just mock path objects.

### 12.1. Illustrating a matcher that inspects both `servletPath` and `pathInfo`

In a legacy app using `AntPathRequestMatcher`:

```java
RequestMatcher legacyOrders = new AntPathRequestMatcher(
    "/legacy/reports/**");

boolean matched = legacyOrders.matches(request);
```

With `servletPath="/legacy"` and `pathInfo="/reports/42"`, the matcher can match. However, the following code **is not equivalent**:

```java
// Anti-pattern: ignores pathInfo, treating every request to a servlet identically.
boolean matched = request.getServletPath()
    .equals("/legacy/reports/42");
```

The trailing `/reports/42` is not necessarily inside `servletPath`. Test the exact matcher API and version.

## 13. Path parameters, encoded slashes, and data before/after the firewall

Spring Security Servlet's `StrictHttpFirewall` typically rejects several unnormalized path forms or separator characters prone to interpretation discrepancies.

### 13.1. Semicolons and matrix parameters

Example:

```text
/admin;view=compact/reports
```

A container may present the path parameter differently in `requestURI` compared to `servletPath`/`pathInfo`. If the security matcher and handler disagree, string-based path authorization easily fails. That is one reason `StrictHttpFirewall` usually rejects semicolons by default.

Do not enable `setAllowSemicolon(true)` merely to make a URL with `;` return `200`. When matrix variables are genuinely required, perform a threat model and test every sensitive route.

### 13.2. Encoded slashes and double decoding

```text
/api/files/a%2Fb
/api/files/a%252Fb
```

`%2F` may be preserved, decoded, or rejected at the gateway/container depending on config. With `%252F`, one decoding pass can produce `%2F` and a later pass decodes it to a slash. This changes **segment boundaries**.

If an authorization check inspects the raw URI while a file/storage step decodes again, a discrepancy arises between the authorized resource and the accessed resource.

**Recommended solution:** use opaque IDs without slashes or move slash-containing data into a validated body/query. If a protocol requires encoded slashes, verify the entire pipeline from proxy to handler and write regression tests per specific container/version.

### 13.3. Dot segments and double slashes

```text
/public/../admin/reports
/admin//reports
```

Never assume a Spring Security matcher sees the exact raw string sent by the client. Clients, proxies, and Servlet containers may normalize before the request reaches `HttpFirewall`. `StrictHttpFirewall` can reject unnormalized requests if it still sees those forms.

`permitAll("/public/**")` cannot fix a firewall rejection; nor should requests with dot segments be permitted merely because a user knows the URL.

### 13.4. Firewall request wrapper and matching

`HttpFirewall` can return `FirewalledRequest`, providing a suitable representation for security matching. Implementations handle path parameters or certain URL forms differently; `StrictHttpFirewall` leans toward rejecting abnormal requests.

**Do not treat `FirewalledRequest` as a safe canonicalization service for all resources.** When a handler uses a file path, tenant ID, or object ID, still validate and authorize the **selected resource** itself rather than relying solely on the request having passed the firewall.

## 14. Impact of the Servlet container and reverse proxy

The same browser URL can go through:

```text
Browser:  https://app.example.test/portal/admin/reports
Gateway:  /portal/admin/reports  -> upstream /admin/reports
Backend:  http://127.0.0.1:8080/admin/reports
```

In this example, `/portal` is a gateway-managed prefix, **not necessarily** the Java app's `contextPath`. The backend may be mounted at root and see:

```text
contextPath = ""
servletPath = /admin/reports
```

If the development team relies on `X-Forwarded-Prefix` assuming `contextPath` is always `/portal`, they may be mistaken: forwarded-prefix handling depends on framework/proxy config and does not necessarily alter every Servlet path API as expected.

### 14.1. Two architectures with the same public URL yet different matchers

| Public URL | Gateway/Backend deployment | Path the matcher usually needs to target |
| --- | --- | --- |
| `/portal/admin/reports` | App truly mounted under context `/portal` | `/admin/reports` in many standard matchers. |
| `/portal/admin/reports` | Gateway strips `/portal`, backend root context `""` | `/admin/reports`. |
| `/portal/admin/reports` | Gateway keeps `/portal`, backend root context and MVC maps `/portal/admin/reports` | Likely `/portal/admin/reports`. |
| `/portal/api/orders` | Gateway rewrites into a servlet mapped `/api/*` | Need to inspect actual `servletPath` + `pathInfo`. |

Do not deduce matcher patterns from the public URL without knowing **upstream URI, servlet mapping, context root, and matcher implementation**.

### 14.2. Containers do not share one immutable behavior

| Component | Factors altering results |
| --- | --- |
| Tomcat | Connector/version, URI encoded slash policy, Servlet mapping, and Spring Boot integration. |
| Jetty | URI compliance/normalization settings, version, Servlet mapping. |
| Undertow | URL decoding, encoded slash options, listener/handler config, and version. |
| NGINX/Ingress | Rewrite rules, URI normalization, encoded path handling, and routing. |
| CDN | Cache key, redirects, normalization, and origin-request policy. |

Never assert things like "Tomcat always decodes `%2F` whereas Jetty always rejects". Measure on the **exact running version and deployment configuration**.

### 14.3. Why can MockMvc not replace on-wire tests?

MockMvc constructs a Servlet request object to run Spring MVC and security filters in a test context. It does not run the Servlet container's full HTTP parser, is not a CDN, and does not prove a proxy forwards the request-target untouched.

For encoded slash, semicolon, or dot-segment bugs, combine:

- **Matcher/firewall unit tests** on constructed request objects.
- **MockMvc integration tests** verifying chain selection and permissions.
- **HTTP integration tests** through a real Servlet container.
- **Staging end-to-end tests** through the proxy/gateway if the system uses one.

## 15. RequestDispatcher, forward, include, and error dispatch

In Servlet, a request can be forwarded/included to another component or pass through an error dispatch. Differences can then emerge between the **original path** and the **current dispatch's path**, along with forward/include/error request attributes defined by the Servlet API.

### 15.1. Why does this matter?

Suppose a handler at `/router` internally forwards to `/admin/reports`. Depending on filter mappings/dispatcher types and Spring Security config, the request may traverse one or more processing phases. Do not assume security filters automatically re-run on every dispatch type.

Another configuration bug is writing authorization based on the initial path while the controller actually dispatches to a sensitive resource. To prevent this, check:

1. Dispatcher types covered by the Spring Security filter registration.
2. Forward/include/error rules in the Servlet container.
3. Final DispatcherServlet/handler mapping.
4. Authorization on the actual target resource.
5. Tests for forward paths if the application uses them.

Do not use internal forwards as a way to "bypass" URL security. For modern REST applications, unnecessary forwards to sensitive resources should generally be avoided.

### 15.2. Error pages do not necessarily carry the same path APIs

When a request goes through an error dispatch, the controller/error handler may receive request attributes related to the original URI and error handling path. When debugging a `404`/`500`, determine the dispatcher type before concluding that a security matcher picked the wrong chain.

## 16. Testing policy against real data, not just a regex

A `"/admin/**"` pattern can protect the admin namespace, yet **is insufficient** to prove every resource inside is valid for the current user.

Example:

```text
GET /api/files/tenant-a/report-42
```

Even with a canonical path, the application must verify:

- Is the principal authenticated?
- Is that user allowed to view `report-42`?
- Which tenant does the resource belong to?
- Can query or body parameters select a different resource?
- If POST/PUT/DELETE uses cookie sessions, is CSRF policy enforced properly?

Authorization should be enforced against the **resource identity resolved by the parser/router** and user identity, rather than checking only a string prefix.

### 16.1. CORS cannot fix wrong path matching

If `OPTIONS` preflight is rejected due to the HTTP method allowlist or invalid path, the browser may report a CORS error. However, CORS is a browser cross-origin mechanism; it does not govern servlet mappings or access permissions for a resource.

Never add `Access-Control-Allow-Origin: *` or disable CSRF to fix `servletPath`/`pathInfo` bugs.

### 16.2. Security headers and HSTS also have different duties

`X-Frame-Options`, CSP, or `Strict-Transport-Security` are response headers. They do not guarantee a request path selected the right chain. HSTS also depends on public HTTPS and does not replace path normalization.

A request rejected early by `HttpFirewall` may not have passed `HeaderWriterFilter`, so error responses can lack headers present on controller 200 responses. Distinguish the response-emitting layer when diagnosing.

## 17. Testing responses for both chain selection and authorization

Merely seeing `X-Demo-Chain: admin` in a response does not prove authorization rules inside the chain are correct. Merely seeing HTTP `200` does not prove the controller returned the right resource.

Sample test matrix:

| Case | In-app path | Expectation |
| --- | --- | --- |
| Anonymous GET public | `/public/info` | `200`, correct public route. |
| User with USER role GET admin | `/admin/reports` | `403`, no data leaked. |
| User with ADMIN role GET admin | `/admin/reports` | `200`, right resource. |
| Same admin under context root `/portal` | Matcher inspects admin route relative to context | Still requires ADMIN. |
| Prefix servlet `/api/*` with `pathInfo=/orders/42` | API orders route | Correct API rules; do not drop pathInfo. |
| Semicolon URI | `/admin;v=1/reports` | Reject per strict policy or handle via reviewed exception; never bypass. |
| Encoded slash | `/files/a%2Fb` | Test per policy/container; no unauthorized resource switching. |
| Double slash/dot segment | `/admin//reports`, `/public/../admin` | Never fall into wrong chain/public rule. |
| Gateway strips prefix | Public `/portal/admin/reports`, backend `/admin/reports` | ADMIN chain and proper authorization. |
| CORS preflight | `OPTIONS /api/orders` | Proper CORS, not mistaken for another resource path. |
| Request rejected by parser | Malformed URI | Identify 4xx-emitting layer; do not blame matchers that never received the request. |

### 17.1. Negative tests matter more than "does it work?" tests

A security configuration must prove **unauthorized actors cannot reach sensitive resources**. Do not stop at ADMIN being able to load the page. Across multiple context paths/servlet mappings, include USER/anonymous tests targeting the admin namespace on each configuration.

### 17.2. Do not omit a security chain fallback

When multiple `SecurityFilterChain`s exist, a request passes only through the matching selected chain. Having a chain for `/api/**` and a chain for `/admin/**` **without a fallback chain** can leave out-of-scope URLs unprotected by Spring Security filters in the way the team intended.

Design fallbacks explicitly and conservatively; even when using `anyRequest().authenticated()` in a fallback chain, verify it actually catches the remaining requests.

## 18. Diagnosing common errors

| Symptom | Hypothesis | Useful check |
| --- | --- | --- |
| Changing context root from `""` to `/portal` exposes admin routes | Pattern mistakenly contains `/portal` or fallback `permitAll`. | Test anonymous/USER on `/portal/admin/**` and check matchers. |
| Controller maps `/api/orders` yet custom matcher checks only `servletPath="/api"` | Ignores `pathInfo` of prefix servlet. | Print path APIs in staging/test and use an appropriate matcher. |
| `MvcRequestMatcher` misses when MVC servlet maps `/mvc/*` | Missing `servletPath` in builder. | Check `HandlerMappingIntrospector` and servlet mapping. |
| Ant matcher test passes, production uses different matcher | DSL chooses another implementation by version/config. | Check runtime matcher and integration test. |
| Public URI has `/portal` while backend contextPath is empty | Gateway strips prefix. | Compare public URL, upstream path, and servlet APIs. |
| `X-Forwarded-Prefix` is sent yet controller still sees empty contextPath | Forwarded header handling does not auto-change all Servlet APIs. | Verify trusted proxy config and actual behavior. |
| `pathInfo` is always null in MVC | DispatcherServlet `/` mapping usually produces this. | Do not force APIs to expect pathInfo; inspect mapping. |
| Encoded slash rejected before Java | HTTP connector/proxy policy. | Compare per-hop logs and container version. |
| Semicolon triggers `RequestRejectedException` | `StrictHttpFirewall` policy. | Do not fix with `permitAll`; evaluate matrix variable need. |
| Request with `..` returns `404` instead of `400` | Client/proxy normalized or handler mapping differs. | Inspect actual request-target and parser. |
| MockMvc sees a different servletPath than Tomcat | Mock sets fields directly without HTTP parsing. | Use embedded server tests. |
| `401` on admin despite having cookie | Invalid authentication/session, not necessarily wrong matcher. | Identify chain, auth entry point, and session. |
| `403` on POST while GET on same URL passes | CSRF or authorization/method policy. | Check token, method, and permission rules. |
| CSP missing on 400 error | Error emitted before `HeaderWriterFilter`. | Find error-emitting layer; check edge policy. |
| Forward to admin handler lacks auth | Dispatcher types, path/resource authorization. | Test forward dispatch and resource-level security. |
| URL with `?admin=true` still hits public path | Query does not alter path matcher, yet can alter business logic. | Authorize resource after parsing query. |
| Spring Security upgrade alters path matching behavior | Matcher API/deprecation, path parsing, defaults. | Run regression across URLs/methods/containers. |

### Seven-step resolution process

1. **Document the actual request:** public URL, upstream URL, method, query, context root, proxy, and timestamp.
2. **Read Servlet path APIs where permitted:** `requestURI`, `contextPath`, `servletPath`, `pathInfo`, and dispatcher type.
3. **Identify servlet mapping:** `/`, `/api/*`, exact, or extension mapping.
4. **Identify the actual matcher used:** Ant/MVC/PathPattern/custom, chain matcher, and authorization matcher.
5. **Check firewall and container:** was the request rejected/normalized before matching?
6. **Test both routing and authorization:** valid/invalid roles, anonymous, fallback, resource identity.
7. **Apply a narrow fix and re-test through HTTP server/proxy**, preserving CSRF, CORS, security headers, HSTS, and sessions.

## 19. Practice exercises

### Exercise A — Context path is not a route prefix

The app runs at `/portal`, `DispatcherServlet` maps `/`, URL `/portal/admin/reports`. One rule specifies `/portal/admin/**` with fallback `permitAll`.

**Hint:** many standard matchers view the in-app path as `/admin/reports`; a rule prefixed with the context path may fail to match. Fix the pattern based on the actual matcher/version and change the fallback to a conservative policy; test anonymously.

### Exercise B — Prefix servlet mapping

Servlet maps `/api/*`; request `/portal/api/orders/42` has `servletPath=/api` and `pathInfo=/orders/42`.

**Hint:** checking only `servletPath` cannot distinguish order paths. An appropriate matcher must inspect the API-defined path, including `pathInfo` when semantics require it.

### Exercise C — Query string and resource-level authorization

`GET /public/data?tenant=other` has a public path while the query specifies a tenant.

**Hint:** query strings normally do not decide path matchers; the controller/service must still enforce permissions on the selected tenant/resource.

### Exercise D — DispatcherServlet mapped `/mvc/*`

MVC controllers under `/mvc/admin/**` do not match `MvcRequestMatcher` as expected.

**Hint:** check the real mapping, `HandlerMappingIntrospector`, and `MvcRequestMatcher.Builder.servletPath("/mvc")` where appropriate; do not confuse `/mvc` with context path.

### Exercise E — Reverse proxy strips prefix

Public URL `/portal/admin/reports`, gateway forwards `/admin/reports` upstream, backend runs at root context.

**Hint:** backend `contextPath=""`, match against the backend path; do not put `/portal` in patterns merely because the public URL has a prefix.

### Exercise F — HTTP parser handles encoded slash

MockMvc accepts a request object with `%2F` while Tomcat on staging returns `400` before entering Spring Security.

**Hint:** mocks have no HTTP parser. Inspect connector/gateway policy and design IDs that do not rely on encoded separators.

### Exercise G — Semicolon and firewall

Request `/admin;v=1/reports` throws `RequestRejectedException`. A developer adds `permitAll("/admin/**")`.

**Hint:** the firewall rejects before chain selection; authorization does not make a URL valid. Evaluate whether semicolons are truly necessary.

### Exercise H — Internal forward

A Servlet handler forwards from `/router` to `/admin/reports`. Security policy only checks the initial request.

**Hint:** verify dispatcher types, error/forward attributes, and target resource authorization; do not rely solely on the initial path when forwards are used.

### Exercise I — Version upgrade changes matcher

After upgrading Spring Security, the team replaces Ant-based matchers with PathPattern-based matchers. Some old patterns no longer match.

**Hint:** semantics differ by implementation; verify the runtime matcher and write tests for both permitted and denied cases on critical routes.

### Exercise J — Nice headers yet leaked resource

A `200` response carries full CSP/HSTS/`nosniff`, yet an ordinary user can still read admin reports due to `anyRequest().permitAll()`.

**Hint:** HTTP response headers do not replace authorization; fix security matchers and fallbacks, and verify role- and resource-based permissions.

## 20. Safe deployment checklist

1. **Know the Servlet context root** of the application and do not confuse it with a gateway-added prefix.
2. **Know Servlet mappings**, especially with multiple servlets or when DispatcherServlet is not mapped at `/`.
3. **Distinguish `requestURI`, `contextPath`, `servletPath`, `pathInfo`, and `queryString`** before writing rules.
4. **Do not concatenate path strings manually to grant access** when a framework matcher handles the right semantics.
5. **Check the runtime matcher type in use**, rather than assuming every DSL string is always an Ant matcher.
6. **Use `MvcRequestMatcher` with the right servletPath** if the MVC servlet mapping requires it.
7. **Let `HttpFirewall` inspect requests before chain matching**; do not relax abnormal URLs just to make a status 200 test pass.
8. **Avoid an overly broad `permitAll` fallback** in applications with sensitive resources.
9. **Test both authorized and unauthorized users**, combining correct routing with resource-level authorization.
10. **Do not decode paths multiple times after authorization** and then select a different resource.
11. **Verify rewrites/normalization at proxies and containers**, not only in MockMvc.
12. **Distinguish forward/error dispatch handling** when the application uses multi-phase Servlet processing.
13. **Keep CSRF, CORS, sessions, and security headers/CSP/HSTS in their own roles**; they do not replace path matching.
14. **Run regressions when changing context root, container, servlet mapping, or Spring Security version**.
15. **Remove debug endpoints/markers before production** and never log raw tokens/cookies/sensitive queries.

## 21. Quick comparison with Reactive/WebFlux

The **SPRING_SECURITY_HTTP_PROTECTION** service covers both Servlet and Reactive. However, `contextPath`, `servletPath`, `pathInfo`, and `StrictHttpFirewall` in this lesson are concepts/APIs specific to the **Servlet stack**.

| Issue | Servlet | Reactive/WebFlux |
| --- | --- | --- |
| Request abstraction | `HttpServletRequest` | `ServerWebExchange` / `ServerHttpRequest` |
| Path decomposition | `contextPath`, `servletPath`, `pathInfo` | Reactive request path abstraction, context path via corresponding APIs |
| Security chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Matcher | `RequestMatcher` | `ServerWebExchangeMatcher` |
| Firewall under review | `HttpFirewall` / `StrictHttpFirewall` | Not the same Servlet `HttpFirewall` API |
| HTTP server | Servlet container such as Tomcat/Jetty/Undertow per deployment | Reactive HTTP server such as Reactor Netty/Jetty per deployment |
| Primary testing | MockMvc and HTTP Servlet integration | WebTestClient and Reactive HTTP integration |

WebFlux still faces risks of proxy path rewrites, encoded separators, and misrouted authorization, yet you must not copy `getServletPath()` or `MvcRequestMatcher` verbatim into WebFlux. Use APIs and tests suited to the Reactive stack.

### References

- [Spring Security Reference — Servlet Security Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security Reference — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html)
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security API — RequestMatcher](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/util/matcher/RequestMatcher.html)
- [Spring Security API — FilterChainProxy](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/FilterChainProxy.html)
- [Spring Security API — StrictHttpFirewall](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/firewall/StrictHttpFirewall.html)
- [Spring Security API — MvcRequestMatcher](https://docs.spring.io/spring-security/site/docs/current/api/org/springframework/security/web/servlet/util/matcher/MvcRequestMatcher.html)
- [Spring Framework Reference — Spring MVC Mapping Requests](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html)
- [Jakarta Servlet API — HttpServletRequest](https://jakarta.ee/specifications/servlet/)
- [RFC 3986 — URI Syntax](https://www.rfc-editor.org/rfc/rfc3986)
- [Spring Framework Reference — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html)
