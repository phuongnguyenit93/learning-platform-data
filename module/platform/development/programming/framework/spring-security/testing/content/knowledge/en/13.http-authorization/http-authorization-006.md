# RequestMatcher, Context Path, and Servlet Path in Test Cases

## 1. Why Can the Same URL Match Different Matchers?

A Spring MVC endpoint can run in several deployment setups:

- The application is deployed at the root context: `https://example.test/api/orders`.
- The application is deployed under context path `/shop`: `https://example.test/shop/api/orders`.
- `DispatcherServlet` is mapped to `/mvc/*`: requests arrive at `/shop/mvc/api/orders`.

The controller can still declare the exact same `/api/orders` mapping, yet the request structure observed by the Servlet container differs. If a Spring Security configuration inspects the wrong path segment or a test builds a request that does not reflect how the servlet is mapped, a matcher can fail to match—or match the wrong endpoint.

In the **SPRING_SECURITY_TESTING** module, learners use `spring-security-test` to verify HTTP authentication and authorization on **Servlet** and **Reactive** applications. This lesson focuses on `RequestMatcher`, Servlet path structure, and constructing accurate tests with `MockMvc`. The goal is to confirm that tests exercise **the exact requests the deployed application receives**.

After this lesson, you will be able to:

- Distinguish `requestURI`, `contextPath`, `servletPath`, `pathInfo`, and query strings.
- Understand why context path is normally excluded from authorization patterns.
- Configure matchers using Spring MVC semantics or mapped servlet paths.
- Distinguish `securityMatcher` (selecting the filter chain) from `requestMatchers` (selecting an authorization rule).
- Construct `MockMvc` requests with accurate context path/servlet path, while testing both matching and non-matching cases.
- Recognize failures caused by matchers, servlet mappings, filter chains, routing, or test setup.

## 2. Path Structure in HttpServletRequest

A Servlet request contains several distinct path components. Consider the URL:

```text
https://example.test/shop/mvc/api/orders/42?expand=items
```

Suppose the application is deployed with context path `/shop` and `DispatcherServlet` is mapped to `/mvc/*`:

| Component | Example value | Meaning |
| --- | --- | --- |
| `requestURI` | `/shop/mvc/api/orders/42` | Request URI path, excluding the query string |
| `contextPath` | `/shop` | Prefix identifying where the web application is deployed |
| `servletPath` | `/mvc` | Path portion matching the servlet mapping |
| `pathInfo` | `/api/orders/42` | Remaining path after the servlet path for path-mapped servlets |
| `queryString` | `expand=items` | Query parameters, not part of typical path matchers |

In the more common setup, `DispatcherServlet` is mapped to `/`:

```text
https://example.test/shop/api/orders/42?expand=items

requestURI  = /shop/api/orders/42
contextPath = /shop
servletPath = /api/orders/42
pathInfo    = null
queryString = expand=items
```

Both requests can reach the same controller mapping `/api/orders/{id}`, yet their `servletPath` and `pathInfo` values differ. Therefore, you should not treat all path strings as one concept.

### Context Path Is a Deployment Prefix

`contextPath` identifies where the application is deployed on the server. It may be empty when running at the root context, or `/shop`, `/portal` when deployed under a prefix.

Normally, **do not include the context path in Spring Security patterns**. For an application under `/shop`, the rule can still be:

```java
.requestMatchers("/api/orders/**").authenticated()
```

Do not write `/shop/api/orders/**` merely because the current environment uses `/shop` as its context path. The context path can vary across deployment environments; hardcoding it into matchers makes the configuration fragile when environments change.

### Servlet Path Relates to the Servlet Mapping

`servletPath` depends on how the servlet is mapped:

- `DispatcherServlet` mapped to `/`: the application path normally resides in `servletPath`.
- `DispatcherServlet` mapped to `/mvc/*`: `servletPath` is normally `/mvc`, and the subsequent path resides in `pathInfo`.

When an application uses a non-default servlet mapping, matchers must be configured to understand the path portion handled by Spring MVC. Otherwise, patterns can be matched against the wrong part of the path.

## 3. Distinguishing Filter-Chain Matchers and Authorization Matchers

Spring Security has two matcher levels:

| Level | API | Question answered |
| --- | --- | --- |
| Select filter chain | `HttpSecurity.securityMatcher(...)` | Which `SecurityFilterChain` processes this request? |
| Select rule inside chain | `authorizeHttpRequests(...).requestMatchers(...)` | Within the selected chain, what authority does the request need? |

Example of an application separating a Bearer-token API from session-based web pages:

```java
@Bean
@Order(1)
SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.jwt(Customizer.withDefaults()))
        .build();
}

@Bean
@Order(2)
SecurityFilterChain webChain(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/assets/**").permitAll()
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults())
        .build();
}
```

In this example, `securityMatcher("/api/**")` scopes the first chain. `requestMatchers(HttpMethod.GET, "/api/orders/**")` is only an authorization rule once the request enters that chain. If an API call does not match `securityMatcher`, it may fall through to the next chain and receive a different policy.

With multiple chains, test both aspects: that the request selects the right chain, and that the authorization matcher inside the chain matches the right method/path. A test asserting only the final status code is sometimes insufficient to know which chain handled the request.

## 4. RequestMatcher and Choosing a Matcher

`RequestMatcher` is the abstraction deciding whether an `HttpServletRequest` matches a condition. Conditions can be based on:

- HTTP method and path.
- Servlet path, path info, or Spring MVC pattern.
- Headers, dispatcher type, or other request attributes.
- Combinations using AND/OR/NOT.

In the DSL:

```java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
    .hasAuthority("SCOPE_orders.read")
```

Spring Security creates an appropriate matcher based on the version and application environment. When Spring MVC is present, matcher selection can use MVC semantics; without MVC, pattern interpretation can differ. When you need explicit control over servlet mapping or want to unit-test a matcher independently, you can construct the matcher explicitly.

### Using Matchers with Spring MVC Semantics

In configurations using `MvcRequestMatcher`, create a builder from `HandlerMappingIntrospector`:

```java
@Configuration
class MvcOrderSecurityConfig {
    @Bean
    SecurityFilterChain mvcSecurity(
            HttpSecurity http,
            HandlerMappingIntrospector introspector) throws Exception {

        MvcRequestMatcher.Builder mvc =
            new MvcRequestMatcher.Builder(introspector);
        RequestMatcher orderRead = new AndRequestMatcher(
            mvc.pattern("/api/orders/**"),
            request -> HttpMethod.GET.matches(request.getMethod())
        );

        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(orderRead)
                    .hasAuthority("SCOPE_orders.read")
                .anyRequest().denyAll())
            .build();
    }
}
```

`MvcRequestMatcher` uses path matching aligned with Spring MVC. If `DispatcherServlet` is mapped to `/mvc/*`, configure the servlet path on the builder:

```java
MvcRequestMatcher.Builder mvc =
    new MvcRequestMatcher.Builder(introspector)
        .servletPath("/mvc");

RequestMatcher orderMatcher = mvc.pattern("/api/orders/**");
```

The pattern `/api/orders/**` is the MVC application path after the servlet mapping; `/mvc` is configured separately on the builder. Do not prepend context path `/shop` to the pattern.

Version note: matcher APIs and default selections vary across Spring Security lines. On newer versions providing `PathPatternRequestMatcher`, `basePath` can represent the servlet mapping; projects using `MvcRequestMatcher` can continue using that version's compatible API. Choose the API matching your actual version and do not mix matcher semantics within the same test unintentionally.

### Using PathPatternRequestMatcher with Base Path

In versions providing `PathPatternRequestMatcher`, you can declare a base path matching the servlet mapping:

```java
PathPatternRequestMatcher.Builder mvc =
    PathPatternRequestMatcher.withDefaults()
        .basePath("/mvc");

RequestMatcher orderMatcher =
    mvc.matcher("/api/orders/**");

http.authorizeHttpRequests(auth -> auth
    .requestMatchers(orderMatcher)
        .hasAuthority("SCOPE_orders.read")
    .anyRequest().denyAll());
```

Here `/mvc` is the servlet mapping base path; the pattern passed to the matcher is the application path after that base path. This is useful when a servlet is mapped to a dedicated prefix and the project uses PathPattern semantics. If your current Spring Security version does not yet include this API, use the matcher supported by that version, such as `MvcRequestMatcher.Builder`.

## 5. Context Path Is Not Part of the Pattern

Suppose the application is deployed under `/shop` and the controller maps `/api/orders/{id}`. When the real request is:

```text
GET /shop/api/orders/42
contextPath = /shop
servletPath = /api/orders/42
```

The authorization pattern is still typically:

```java
.requestMatchers(HttpMethod.GET, "/api/orders/**")
    .hasAuthority("SCOPE_orders.read")
```

If a configuration writes:

```java
.requestMatchers("/shop/api/orders/**")
```

then it might appear to work in one specific environment, yet fail to be portable when deployed at the root context or under another context path. Likewise, tests should not omit the context path from the request URI or simulate a URL different from production requests; build requests faithfully according to the Servlet API.

### MockMvc Example with Context Path

With the default `DispatcherServlet` mapping `/`, a MockMvc request can simulate the deployment prefix:

```java
@Test
@WithMockUser(authorities = "SCOPE_orders.read")
void matcherIgnoresDeploymentContextPath() throws Exception {
    mvc.perform(get("/shop/api/orders/42")
            .contextPath("/shop"))
       .andExpect(status().isOk());
}
```

The mock request has `requestURI` `/shop/api/orders/42` and `contextPath` `/shop`; the path processed by the application remains `/api/orders/42`. Matchers should not require the `/shop` prefix.

Do not create authorization tests that deliberately pair a request URI under `/shop` with `contextPath` set to `/portal`. That is an inconsistent mock request; handling can depend on MockMvc and Spring Framework versions, leaving no fixed status code suitable as an authorization contract. In authorization tests, construct valid requests and verify that matchers ignore the context prefix as intended.

## 6. When Servlet Path Differs from Context Path: Applications Using /mvc/*

Suppose the servlet mapping is `/mvc/*`, the context path is `/shop`, and the controller mapping is `/api/orders/{id}`. Request:

```text
GET /shop/mvc/api/orders/42

requestURI  = /shop/mvc/api/orders/42
contextPath = /shop
servletPath = /mvc
pathInfo    = /api/orders/42
```

The matcher must understand `/mvc` as the servlet path/base path and `/api/orders/42` as the MVC path. With `MvcRequestMatcher`:

```java
MvcRequestMatcher.Builder mvc =
    new MvcRequestMatcher.Builder(introspector)
        .servletPath("/mvc");

RequestMatcher orderRead = mvc.pattern("/api/orders/**");
```

With `PathPatternRequestMatcher` on supporting versions:

```java
PathPatternRequestMatcher.Builder mvc =
    PathPatternRequestMatcher.withDefaults()
        .basePath("/mvc");

RequestMatcher orderRead = mvc.matcher("/api/orders/**");
```

In both approaches, do not add `/shop` to the pattern because it is the context path. Also do not add `/mvc` to the pattern when the builder already configures the servlet/base path; doing so can make the matcher look for `/mvc/mvc/api/orders` or fail to match according to the builder's semantics.

### Constructing MockHttpServletRequest with a Custom Servlet Mapping

When you need to verify exact request components, you can build a mock request directly:

```java
MockHttpServletRequest request =
    new MockHttpServletRequest("GET", "/shop/mvc/api/orders/42");

request.setContextPath("/shop");
request.setServletPath("/mvc");
request.setPathInfo("/api/orders/42");

assertThat(request.getRequestURI())
    .isEqualTo("/shop/mvc/api/orders/42");
assertThat(request.getContextPath()).isEqualTo("/shop");
assertThat(request.getServletPath()).isEqualTo("/mvc");
assertThat(request.getPathInfo()).isEqualTo("/api/orders/42");
```

This tests the request structure; to test `MvcRequestMatcher` for real, initialize the matcher with `HandlerMappingIntrospector` and configure the matching servlet path. To test the full chain, use MockMvc configured with that mapping. Never construct a standalone mock request and conclude from it that controller mappings work.

With MockMvc's request builder, you can specify the components explicitly:

```java
mvc.perform(get("/shop/mvc/api/orders/42")
        .contextPath("/shop")
        .servletPath("/mvc")
        .pathInfo("/api/orders/42"))
   .andExpect(status().isOk());
```

This snippet is valid only if the MockMvc/`DispatcherServlet` test environment is configured to reflect the `/mvc/*` servlet mapping. By default, `@WebMvcTest` normally uses servlet mapping `/`; do not pass `servletPath("/mvc")` in a default test setup expecting controller mappings to behave like an application deployed under `/mvc/*`.

## 7. Test Setup Must Reflect Deployment

An authorization test can pass through the Spring Security filter chain while still constructing the wrong path. Its results then fail to represent the deployed application. Before writing tests, explicitly document:

| Question | Example configuration |
| --- | --- |
| What is the context path? | `""` at root or `"/shop"` |
| `DispatcherServlet` mapping? | `"/"` or `"/mvc/*"` |
| Controller mapping? | `"/api/orders/{id}"` |
| Which security matcher API is used? | Default DSL matcher, `MvcRequestMatcher`, or `PathPatternRequestMatcher` |
| How many filter chains exist? | Bearer API chain and web session chain |
| How does the test construct requests? | URI + matching `contextPath` + `servletPath`/`pathInfo` |

### Default Servlet Mapping Configuration

With `DispatcherServlet` mapped to `/`, a simple security configuration is usually enough:

```java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.GET, "/api/orders/**")
        .hasAuthority("SCOPE_orders.read")
    .anyRequest().denyAll());
```

MockMvc can use:

```java
mvc.perform(get("/shop/api/orders/42").contextPath("/shop"))
   .andExpect(status().isOk());
```

### Prefixed Servlet Mapping Configuration

With servlet mapping `/mvc/*`, configure the matcher explicitly:

```java
MvcRequestMatcher.Builder mvc =
    new MvcRequestMatcher.Builder(introspector)
        .servletPath("/mvc");

http.authorizeHttpRequests(auth -> auth
    .requestMatchers(mvc.pattern(
        HttpMethod.GET, "/api/orders/**"))
        .hasAuthority("SCOPE_orders.read")
    .anyRequest().denyAll());
```

When using a lambda `RequestMatcher`, keep the condition simple, easy to inspect, and covered by its own tests. If your version provides a suitable method-aware matcher, use it directly instead of `AndRequestMatcher`.

## 8. Unit-Testing a Matcher Before Testing Full HTTP

If a failure stems from path interpretation, testing the matcher directly helps isolate the issue before involving controllers and services. Example with `PathPatternRequestMatcher`:

```java
class OrderRequestMatcherTest {
    private final RequestMatcher orderPath =
        PathPatternRequestMatcher.withDefaults()
            .matcher("/api/orders/**");

    @Test
    void matchesPathWithoutContextPrefix() {
        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/api/orders/42");
        request.setServletPath("/api/orders/42");

        assertThat(orderPath.matches(request)).isTrue();
    }

    @Test
    void doesNotTreatContextPrefixAsApplicationPath() {
        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/shop/api/orders/42");
        request.setContextPath("/shop");
        request.setServletPath("/api/orders/42");

        assertThat(orderPath.matches(request)).isTrue();
    }

    @Test
    void doesNotMatchAnotherResource() {
        MockHttpServletRequest request =
            new MockHttpServletRequest("GET", "/api/users/42");
        request.setServletPath("/api/users/42");

        assertThat(orderPath.matches(request)).isFalse();
    }
}
```

This example assumes the default `/` servlet mapping and uses `PathPatternRequestMatcher` on supporting versions. When using `MvcRequestMatcher`, supply `HandlerMappingIntrospector` and the corresponding servlet path; you cannot swap one matcher for another and assume results are always identical.

For a method-conditioned matcher:

```java
RequestMatcher getOrderPath = new AndRequestMatcher(
    PathPatternRequestMatcher.withDefaults()
        .matcher("/api/orders/**"),
    request -> HttpMethod.GET.matches(request.getMethod())
);
```

Standalone test:

```java
MockHttpServletRequest getRequest =
    new MockHttpServletRequest("GET", "/api/orders/42");
getRequest.setServletPath("/api/orders/42");
assertThat(getOrderPath.matches(getRequest)).isTrue();

MockHttpServletRequest deleteRequest =
    new MockHttpServletRequest("DELETE", "/api/orders/42");
deleteRequest.setServletPath("/api/orders/42");
assertThat(getOrderPath.matches(deleteRequest)).isFalse();
```

Once the matcher is verified, wire that exact matcher into the security config and test requests through MockMvc. Unit tests on matchers do not replace filter-chain integration tests.

## 9. Testing MockMvc with Context Path

Slice test example for the default servlet mapping:

```java
@WebMvcTest(OrderController.class)
@Import(MvcOrderSecurityConfig.class)
class OrderContextPathMvcTest {
    @Autowired MockMvc mvc;

    @Test
    @WithMockUser(authorities = "SCOPE_orders.read")
    void orderReadWorksUnderDeploymentContext() throws Exception {
        mvc.perform(get("/shop/api/orders/42")
                .contextPath("/shop"))
           .andExpect(status().isOk())
           .andExpect(content().string("order-42"));
    }

    @Test
    @WithMockUser(authorities = "SCOPE_orders.write")
    void writeRuleStillUsesApplicationPath() throws Exception {
        mvc.perform(patch("/shop/api/orders/42")
                .contextPath("/shop"))
           .andExpect(status().isNoContent());
    }

    @Test
    @WithMockUser(authorities = "SCOPE_orders.read")
    void readScopeDoesNotAuthorizeDeleteUnderContextPath()
            throws Exception {
        mvc.perform(delete("/shop/api/orders/42")
                .contextPath("/shop"))
           .andExpect(status().isForbidden());
    }
}
```

These tests use `@WithMockUser` to test authorities after authentication; they do not test a JWT decoder. `@WebMvcTest`/`@AutoConfigureMockMvc` must include security filters. If building MockMvc manually via `MockMvcBuilders`, integrate `springSecurity()` so requests pass through the filter chain.

In slice tests, keep URI, context path, and controller mappings consistent. If errors occur due to invalid request URI/context path combinations, check the mock request before altering matchers. Never add the context path into a security pattern just to make a misconstructed test fixture pass.

## 10. Path and Matcher Caveats

### Trailing Slash

Do not assume `/api/orders` and `/api/orders/` are always equivalent. Behavior depends on Spring Framework, path-matching configuration, and the matcher in use. Decide which endpoint form is canonical; if both are supported, test both and ensure neither variant accidentally bypasses rules.

### Path Variables

`/api/orders/*` and `/api/orders/**` differ in scope depending on matcher semantics. `*` typically matches a single segment, while `**` can match multiple segments. Avoid overly broad wildcards. For nested routes like `/api/orders/42/attachments/7`, write tests confirming patterns cover the intended scope.

### URL Encoding and Slashes

Paths containing encoded slashes, dots, Unicode characters, or repeated slashes may be normalized differently by containers, proxies, and frameworks. Do not rely on hand-rolled string matching that ignores how requests are decoded/normalized. If IDs can contain special characters, test through the container or an appropriate integration test.

### Query Strings

Normally `?expand=items` is not part of a path pattern. If a policy depends on query parameters, enforce it with explicit request logic and test missing, duplicate, or invalid parameter cases; never embed query strings inside path patterns.

### Dispatcher Types

Requests can travel through multiple dispatcher types such as `REQUEST`, `ASYNC`, `ERROR`, or `FORWARD`. Some applications need dedicated policies for error dispatches or forwards. Do not broadly permit every dispatcher type just to silence failing tests; identify which dispatches should be allowed and test those flows.

### WebFlux Has No servletPath

`HttpServletRequest.getServletPath()` and `getPathInfo()` belong strictly to the Servlet API. WebFlux applications have no `HttpServletRequest` or `DispatcherServlet`; request paths are represented via `RequestPath` on `ServerHttpRequest`:

```java
RequestPath path = exchange.getRequest().getPath();

String contextPath = path.contextPath().value();
String pathWithinApplication = path.pathWithinApplication().value();
```

In WebFlux, `pathMatchers("/api/**")` matches against the path within the application; do not copy Servlet's `servletPath("/mvc")` or `pathInfo` setup into Reactive configurations. If a Reactive application is deployed under a context path, test the context path configuration at the WebFlux/server level and verify that matchers still target `pathWithinApplication`. `WebTestClient` must be bound to the application context with a test configuration reflecting the real context path; never use `MockMvc` or `MvcRequestMatcher` for WebFlux.

## 11. Diagnosing Non-Matching Tests

| Symptom | Common cause | What to check |
| --- | --- | --- |
| Matcher works at root context yet fails under `/shop` | Context path added to pattern, or test omits `contextPath` | Verify `requestURI`/`contextPath` and keep patterns context-independent |
| Matcher fails when servlet mapping is `/mvc/*` | Missing `servletPath`/`basePath` configuration | Use the appropriate builder and pattern relative to the servlet path |
| Rule is right yet request enters another chain | Chain `securityMatcher` does not match as expected | Check order and scope of all `SecurityFilterChain` beans |
| Right path with wrong method is still allowed | Matcher checks path only or broad rule appears earlier | Combine method and path, add negative cases |
| MockMvc test is green yet real app fails | MockMvc uses default servlet mapping differing from production | Configure tests to match real mapping or add integration tests |
| Matcher unit test passes yet HTTP test fails | Request bypasses filter chain or another filter rejects | Check MockMvc security integration, CSRF, authentication entry point |
| `MvcRequestMatcher` and another matcher behave differently | MVC/path-pattern/Ant semantics differ | Check matcher type and Spring Security version |

### Ordered Debugging Process

1. Record `requestURI`, `contextPath`, `servletPath`, `pathInfo`, and HTTP method in the test.
2. Identify the actual servlet mapping, not just the controller mapping.
3. Identify which `SecurityFilterChain` is selected by `securityMatcher`.
4. Identify which authorization matcher matches first.
5. Inspect the principal and authorities, then check CSRF/CORS or other filters if still denied.
6. Verify whether a controller mapping exists for that method; distinguish security denials from routing `404`/`405`.

If you need Spring Security debug logging in tests, enable the appropriate log level in test configuration without logging tokens or credentials. Once you find the root cause, keep a regression test capturing the request path/method and expected outcome.

## 12. Practice: Same Controller Under Multiple Servlet Paths

An application has a controller exposing `GET /api/reports/{id}` and `DELETE /api/reports/{id}`. Requirements:

- `GET` requires `SCOPE_reports.read`.
- `DELETE` requires `ROLE_ADMIN`.
- The application may be deployed under context path `/reports-app`.
- In a separate deployment configuration, `DispatcherServlet` is mapped to `/mvc/*`.

Complete these tasks:

1. Write two matcher configurations: one for the default `/` mapping and one for `/mvc/*`. Use matcher APIs compatible with your project's Spring Security version.
2. Do not put `/reports-app` into security patterns; simulate it via `contextPath` on the test request.
3. For `/mvc/*`, configure the servlet/base path and write patterns relative to the path after the servlet mapping.
4. Write standalone matcher tests for matching path, wrong path, wrong method, and wrong servlet path.
5. Write MockMvc tests for allowed `GET`, denied `DELETE` for reader, allowed `DELETE` for admin, anonymous requests, and requests under the context path.
6. If default MockMvc cannot reflect a custom servlet mapping, configure an appropriate test environment or add an integration test running with that mapping; do not assume setting `servletPath` on the builder alone configures `DispatcherServlet`.

**Completion criteria:** tests build accurate Servlet request structures; context path is never embedded into security patterns; servlet path matches the mapping; filter-chain selection and authorization matchers are clearly distinguished; and positive/negative cases prove the exact method, path, and authority behavior.
