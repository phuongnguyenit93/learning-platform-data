# Detecting Endpoints That Slip Outside Every Security Chain

## 1. Endpoints That Exist Yet Bypass Spring Security

An application may have multiple `SecurityFilterChain` beans:

- A Bearer JWT API at `/api/**`.
- A session/form-login Web UI at `/web/**`.
- Operational endpoints, static files, auxiliary servlets, or internal paths in other areas.

If a request matches the `securityMatcher` of **none of the chains**, `FilterChainProxy` finds no chain to apply the configured security filters. The request can continue down to the servlet/container without being processed by authentication, authorization, CSRF, or security headers from those chains. `HttpFirewall` is still part of `FilterChainProxy` and can reject invalid requests; therefore, state accurately that the request **does not pass through any security filter chain**, not that every Spring Security component disappears.

This is a dangerous misconfiguration because the endpoint still functions normally. An administrative route or auxiliary servlet can return `200 OK` to an anonymous caller simply because its path matches no chain matcher.

In the **SPRING_SECURITY_TESTING** module, we use `spring-security-test` to verify authentication, authorization, and HTTP protections on Servlet/Reactive with `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and simulated JWT/OAuth2/OIDC principals. This lesson focuses on **inventorying endpoints, detecting requests accepted by no chain, and writing tests that catch chain-escape bugs**.

After this lesson, you will be able to:

- Distinguish a request matching no chain from a request matching a chain but matching no authorization rule.
- Understand the roles of `FilterChainProxy`, `securityMatcher`, `anyRequest()`, and fallback chains.
- Distinguish `permitAll()`, `web.ignoring()`, and matching no chain at all.
- Spot missed endpoints in custom servlet mappings, static resources, Actuator, error/login endpoints, or alternative context paths.
- Use MockMvc/WebTestClient to test both expected endpoints and paths outside matcher scopes.
- Ensure new requests or routes do not accidentally become public.

## 2. Two Different Situations: No Chain vs. No Rule

This is the single most important distinction:

| Situation | What happens? | Example |
| --- | --- | --- |
| **Chain matches, rule matches** | Chain runs; first matching authorization rule decides permission | `/api/orders` enters API chain and requires `SCOPE_orders.read` |
| **Chain matches, no specific rule** | The chain's internal `anyRequest()`/`anyExchange()` fallback applies | API chain has `anyRequest().denyAll()` |
| **No chain matches** | None of the application chains' security filters run; request continues downstream | Chain accepts only `/api/**`, yet request hits `/internal/probe` |
| **Excluded from security filters via ignoring** | Request is configured to skip normal security filters | Static path placed in `web.ignoring()` |

`anyRequest().denyAll()` cannot protect a request if the request never entered the chain containing that rule. That is why a configuration with a fallback inside the API chain can still leak endpoints outside `/api/**`.

### Chain Selection Flow

```mermaid
flowchart TD
    A[HTTP request] --> B{API chain matcher matches?}
    B -- Yes --> C[API SecurityFilterChain]
    B -- No --> D{Web chain matcher matches?}
    D -- Yes --> E[Web SecurityFilterChain]
    D -- No --> F{Fallback chain matches?}
    F -- Yes --> G[Fallback SecurityFilterChain]
    F -- No --> H[No application chain matches]
    C --> I[Authorization rules in chain]
    E --> I
    G --> I
    H --> J[Request continues downstream]
    I --> K[Allow or deny]
```

In the diagram, each request is processed only by **the first matching chain**. The fallback chain must be ordered after specialized chains to catch remaining requests.

## 3. Why Can Requests Matching No Chain Slip Through?

Suppose an application only declares:

```java
@Bean
@Order(1)
SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/public/**").permitAll()
            .anyRequest().authenticated())
        .httpBasic(Customizer.withDefaults())
        .build();
}
```

This chain only accepts requests under `/api/**`. The following paths do not match:

| Request | Enters API chain? | Risk if no other chain exists |
| --- | --- | --- |
| `GET /api/orders` | Yes | Authorization is checked |
| `GET /web/profile` | No | No API security filters |
| `GET /internal/health` | No | No API security filters |
| `GET /actuator/env` | No | Operational endpoint may leak unless protected by another chain |
| `GET /legacy-admin/users` | No | Auxiliary servlet/controller may be unprotected |

`anyRequest().authenticated()` covers only requests **already inside the API chain**. It does not mean the entire application requires login.

This situation commonly arises when:

- Adding a new chain with `securityMatcher("/api/**")` while forgetting the web area or internal endpoints.
- Moving a controller to another servlet mapping such as `/legacy/*` or `/mvc/*`.
- Adding Actuator, auxiliary servlets, Jersey/CXF, or library-registered endpoints.
- Changing context path, management port, or base path.
- Using multiple chains without a chain catching remaining requests.

## 4. Adding a Fallback Chain to Close All Remaining Requests

A common solution is adding a final chain **without declaring `securityMatcher`**, so its default matcher catches remaining requests:

```java
@Bean
@Order(1)
SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/public/**").permitAll()
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 ->
            oauth2.jwt(Customizer.withDefaults()))
        .sessionManagement(session ->
            session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .csrf(AbstractHttpConfigurer::disable)
        .build();
}

@Bean
@Order(2)
SecurityFilterChain webChain(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/web/**", "/login")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/login", "/web/assets/**").permitAll()
            .requestMatchers("/web/admin/**").hasRole("ADMIN")
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults())
        .build();
}

@Bean
@Order(99)
SecurityFilterChain fallbackChain(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .anyRequest().denyAll())
        .httpBasic(Customizer.withDefaults())
        .build();
}
```

Result:

- `/api/**` enters the API chain.
- `/web/**` and `/login` enter the web chain.
- Requests matching neither earlier chain enter the fallback chain and are denied.

The fallback chain uses `@Order(99)` so it is evaluated after specialized chains. Never place a catch-all default chain first, because a chain with no `securityMatcher` matches virtually every request and shadows later chains.

### The Fallback Chain Does Not Override Specialized Chains' Authorization

If `/api/orders` enters the API chain but lacks the scope, the fallback chain is **not** tried next. The request was already claimed by the API chain, and the API chain's rules decide the outcome. The fallback catches only requests that matched no earlier chain.

### Choosing an Appropriate Entry Point

The fallback in the example configures HTTP Basic so anonymous requests can receive `401` via the authentication entry point. Without an authentication mechanism/entry point configured, the exact anonymous response for `denyAll` may differ—often `403` from the default entry point. Authenticated users hitting `denyAll` receive `403`.

The core purpose of the fallback is guaranteeing that requests enter a chain and have the default policy applied. Do not rely on a single status code alone to infer chain selection when entry points are not yet established.

## 5. Distinguishing permitAll, web.ignoring, and No Matching Chain

All three look similar because anonymous callers can reach the resource, yet their effects differ:

| Configuration | Passes through security filters? | Authorization | Use case |
| --- | --- | --- | --- |
| `permitAll()` | Yes | Allowed by that rule | Public pages/static files or public endpoints needing security headers and general filters |
| `web.ignoring()` | Skips normal Spring Security filters for matching requests | Does not run chain authorization rules | Specific static resources that genuinely do not need those filters |
| No chain matches | No application chain applies | No chain authorization rules run | Usually an unintended configuration gap |

Example preferring `permitAll`:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/assets/**", "/favicon.ico").permitAll()
    .requestMatchers("/api/admin/**").hasRole("ADMIN")
    .anyRequest().denyAll())
```

Static requests still pass through the security chain; filters such as security headers continue to run. By contrast:

```java
@Bean
WebSecurityCustomizer webSecurityCustomizer() {
    return web -> web.ignoring()
        .requestMatchers("/assets/**");
}
```

`web.ignoring()` configures requests to bypass security filters. Never use it as a workaround for requests matching no chain. When a resource is public yet still needs security headers, logging/audit filters, or other baseline protections, `permitAll` is usually better.

**Note:** `web.ignoring()` is a Servlet API. Do not copy that configuration to WebFlux; Reactive applications have `SecurityWebFilterChain` and their own `WebFilter` instances.

## 6. Inventorying Every Application Entry Point

Do not inspect only controllers in `DispatcherServlet`. A Spring Boot application can expose many kinds of endpoints:

| Endpoint group | Example | Question to verify |
| --- | --- | --- |
| Spring MVC controllers | `/api/**`, `/web/**` | Does a chain capture every path/method needing protection? |
| Static resources | `/assets/**`, `/favicon.ico` | Intentionally using `permitAll` or `ignoring`? |
| Spring Boot Actuator | `/actuator/health`, `/actuator/env` | Do management endpoints have the right chain and operational role? |
| Login/OAuth2 | `/login`, `/oauth2/authorization/**`, `/login/oauth2/code/**` | Are login initiation/callbacks inside a chain with the right authentication mechanism? |
| Custom servlet mappings | `/legacy/*`, `/mvc/*` | Do matchers account for the servlet path/base path? |
| Error/forward/async dispatches | `/error`, internal dispatches | Are any dispatches bypassing intended policy checks? |
| Integrated libraries | Jersey, CXF, GraphQL servlet, H2 console | Which servlet/filter registers them and which chain protects them? |
| Separate management server | Management port differing from app port | Are management server security context/chains configured and tested separately? |

### Actuator Must Be Checked Separately

If Actuator runs on the same server, you can use a dedicated matcher:

```java
@Bean
@Order(1)
SecurityFilterChain actuatorChain(HttpSecurity http) throws Exception {
    return http
        .securityMatcher(EndpointRequest.toAnyEndpoint())
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(EndpointRequest.to("health")).permitAll()
            .anyRequest().hasRole("OPS"))
        .httpBasic(Customizer.withDefaults())
        .build();
}
```

Sensitive endpoints like `env`, `beans`, or `heapdump` must not be exposed simply because `health` needs to be public. The `EndpointRequest` matcher avoids hardcoding Actuator's base path; you must still verify actual exposure settings and ports.

If `management.server.port` differs from the application port, the management server can have its own web context. Tests hitting only the application port do not prove management endpoints are protected. Run tests with the real management server, identify the chains/configuration active in the management context, and call the actual management port.

### Servlets Registered Outside Spring MVC

An auxiliary servlet might be registered at `/legacy/*` while security chains accept only `/api/**` and `/web/**`. MVC controller tests will not see this endpoint. Inspect servlet registrations, filter mappings, and URL patterns; if the servlet serves sensitive data, include it in an appropriate chain or protect it with an equivalent tested mechanism.

## 7. MockMvc: Reproducing an Escaping Endpoint

Suppose an application has endpoints:

```java
@RestController
class ProbeController {
    @GetMapping("/api/orders")
    String orders() { return "protected-orders"; }

    @GetMapping("/internal/probe")
    String internalProbe() { return "probe"; }
}
```

And only an API chain:

```java
@Configuration
class ApiOnlySecurityConfig {
    @Bean
    SecurityFilterChain apiOnlyChain(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

The test below is a **bug-reproduction test**, not a configuration to keep in the application:

```java
@SpringBootTest
@AutoConfigureMockMvc
@Import(ApiOnlySecurityConfig.class)
class UnmatchedEndpointRegressionTest {
    @Autowired MockMvc mvc;

    @Test
    void endpointOutsideEveryChainCanReachController() throws Exception {
        mvc.perform(get("/internal/probe"))
           .andExpect(status().isOk())
           .andExpect(content().string("probe"));
    }
}
```

Assume this test application has exactly one custom chain as shown above, with no other chain matching `/internal/**`. Because the request matches no chain, the API chain's authentication/authorization filters do not run and an anonymous user reaches the controller.

Do not use `@WithMockUser` in this reproduction case: the goal is proving an anonymous request is handled by no chain. If the test context contains another chain from application configuration or test slices, the outcome will differ; inspect all chains created in the test context.

## 8. MockMvc: Adding a Fallback and Proving the Endpoint Is Protected

Keep the controller and add a fallback chain:

```java
@Configuration
class ApiWithFallbackSecurityConfig {
    @Bean
    @Order(1)
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .httpBasic(Customizer.withDefaults())
            .build();
    }

    @Bean
    @Order(99)
    SecurityFilterChain fallbackChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

Tests:

```java
@SpringBootTest
@AutoConfigureMockMvc
@Import(ApiWithFallbackSecurityConfig.class)
class FallbackChainRegressionTest {
    @Autowired MockMvc mvc;

    @Test
    void anonymousCannotReachEndpointOutsideApiChain() throws Exception {
        mvc.perform(get("/internal/probe"))
           .andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser
    void authenticatedUserIsStillDeniedByFallback() throws Exception {
        mvc.perform(get("/internal/probe"))
           .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser
    void authenticatedUserCanReachApiEndpoint() throws Exception {
        mvc.perform(get("/api/orders"))
           .andExpect(status().isOk());
    }
}
```

Because the fallback chain configures HTTP Basic, anonymous requests are challenged for authentication and receive `401`; authenticated principals with no rule for `/internal/probe` hit `denyAll` and receive `403`. The API endpoint continues to be handled by its dedicated chain.

If the application uses a different entry point, the anonymous status code may change. What matters is proving the request enters the fallback and never reaches the controller; you can verify this with a counter or mock service that is never invoked when denied.

### Testing Nonexistent Endpoints

Requests to URLs with no controller mapping should also be tested. If no chain matches, they may go straight to routing and return `404`. With a `denyAll` fallback, the request is blocked before MVC routing. Testing both cases helps tell them apart:

```java
@Test
@WithMockUser
void unknownRouteIsDeniedBeforeMvcRouting() throws Exception {
    mvc.perform(get("/internal/not-mapped"))
       .andExpect(status().isForbidden());
}
```

This test must run in a context with the fallback chain and no rule for that route. `403` proves the fallback authorization blocked the request; it does not prove the route exists.

## 9. Testing Static Endpoints: permitAll Still Passes Through the Chain

Suppose `/assets/app.css` is public. With:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/assets/**").permitAll()
    .anyRequest().denyAll())
```

Anonymous users can fetch the resource, yet the request still runs through the security chain. Tests can verify:

```java
@Test
void anonymousCanReadPublicAsset() throws Exception {
    mvc.perform(get("/assets/app.css"))
       .andExpect(status().isOk())
       .andExpect(header().string(
           "X-Content-Type-Options", "nosniff"));
}
```

The illustrative header depends on security header configuration and the real response. If a test uses `web.ignoring()`, the security headers filter may not add that header. Never rely on a single header alone to prove chain selection if another proxy/filter also adds headers; combine authorization tests with filter-chain verification.

## 10. WebFlux: Exchanges Matching No SecurityWebFilterChain

Reactive has the equivalent mechanism via `WebFilterChainProxy` and `SecurityWebFilterChain` beans. The first chain whose `securityMatcher` matches the exchange is selected. If no chain matches, the security web filters inside those configured chains are not applied to that exchange.

API-only protection example:

```java
@Configuration
class ReactiveApiOnlyConfig {
    @Bean
    @Order(1)
    SecurityWebFilterChain apiChain(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher("/api/**"))
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

Suppose the controller has:

```java
@RestController
class ReactiveProbeController {
    @GetMapping("/api/orders")
    Mono<String> orders() { return Mono.just("orders"); }

    @GetMapping("/internal/probe")
    Mono<String> probe() { return Mono.just("probe"); }
}
```

If `WebTestClient` is bound to an application context containing only the API chain above, a request to `/internal/probe` can reach the controller without passing through the API chain's security filters. This test reproduces the configuration gap; in another context with a fallback or auto-configured chain, the result will differ.

### Adding a Fallback Chain in WebFlux

```java
@Bean
@Order(99)
SecurityWebFilterChain reactiveFallback(ServerHttpSecurity http) {
    return http
        .authorizeExchange(auth -> auth
            .anyExchange().denyAll())
        .httpBasic(Customizer.withDefaults())
        .build();
}
```

This chain declares no `securityMatcher` and catches remaining exchanges. Test with `WebTestClient`:

```java
@SpringBootTest
@AutoConfigureWebTestClient
@Import(ReactiveApiOnlyConfig.class)
class ReactiveUnmatchedEndpointTest {
    @Autowired WebTestClient client;

    @Test
    void unmatchedEndpointIsDeniedByFallback() {
        client.mutateWith(mockUser("alice"))
              .get().uri("/internal/probe")
              .exchange()
              .expectStatus().isForbidden();
    }
}
```

This test assumes the fallback chain is imported/registered alongside the API chain. `mockUser` creates a principal for authorization testing; it does not test HTTP Basic credentials. With a JWT Resource Server, use `mockJwt()` to test authorities and test the real decoder/token separately.

## 11. Testing Endpoint Coverage with a Request Matrix

A list of controller mappings is not enough to prove every entry point is protected. Build an inventory by **method + path + servlet/context/management scope**:

| Group | Sample request | Expected chain | Anonymous outcome |
| --- | --- | --- | --- |
| API orders | `GET /api/orders` | API chain | 401 |
| API write | `POST /api/orders` | API chain | 401 |
| Web profile | `GET /web/profile` | Web chain | Login redirect |
| Login page | `GET /login` | Web chain | Public via `permitAll` |
| Static assets | `GET /web/assets/app.css` | Web chain | Public via `permitAll` |
| Management | `GET /actuator/health` | Actuator chain or designated chain | Per health policy |
| Unknown path | `GET /internal/probe` | Fallback chain | Denied |
| Legacy servlet | `GET /legacy/admin` | Chain matching this servlet path | Authentication/authority required |

The statuses in the table are examples matching each chain's authentication mechanism; replace them with your application's actual contract. For the login page or public health endpoint, verify they are opened **intentionally** within a chain rather than because no chain matched.

### Organizing Tests by Area

- **Positive tests:** anonymous can call public endpoints; users with the right scope/role succeed on protected endpoints.
- **Negative tests:** anonymous is blocked from endpoints requiring login; users lacking authority are blocked; requests in undeclared areas are denied by the fallback.
- **Chain selection tests:** API returns Bearer challenge; Web returns login redirect; management endpoints are protected by the corresponding chain/port.
- **Regression tests:** add a new path outside current matchers and verify the fallback blocks it.

You do not need a separate test method for every URL when parameterized tests work; however, maintain a list of critical method/path pairs and at least one representative case per servlet/chain area.

## 12. Signs That an Endpoint Has Escaped

| Symptom | Cause to investigate |
| --- | --- |
| Anonymous calls internal endpoint and gets `200` | No matching chain, or endpoint is in `ignoring`/`permitAll` |
| Security headers appear on API yet are absent on an auxiliary servlet | Auxiliary servlet may not run through a security chain |
| API receives a login redirect instead of a Bearer challenge | Request may enter the web chain instead of the API chain |
| Actuator is open even though API chain has `denyAll` | Actuator does not match the API chain; may live on a separate management context/port |
| Static assets are public yet lack general filters | Possibly using `web.ignoring()` instead of `permitAll()` |
| New endpoint works after deploy with no security tests | Missing fallback chain or chain matcher too narrow |
| MockMvc test protects endpoint yet production auxiliary servlet is unprotected | Test covers only `DispatcherServlet`, missing another servlet mapping |

### Investigation Steps

1. Send an anonymous request to the endpoint and record method, URI, context path, servlet path, port, and dispatcher type.
2. List all `SecurityFilterChain` beans in the application context and their order.
3. Inspect each chain's `securityMatcher`; determine the first matching chain or confirm no chain matches.
4. If a chain matches, inspect authorization matchers and fallback inside that chain.
5. Check `WebSecurityCustomizer`/`web.ignoring()`, servlet registrations, filter mappings, management port, and context.
6. Add a regression test via MockMvc/WebTestClient or a real server test targeting that exact entry point.

Never fix a broken endpoint by adding `permitAll()` before knowing which chain the request enters. That can mask a chain-selection bug and turn an endpoint public inside a chain meant to protect it.

## 13. Practice: Detect and Close an Overlooked Endpoint

An internal application has:

| Endpoint | Requirement |
| --- | --- |
| `/api/**` | Bearer JWT; scope per API |
| `/web/**` | Session/form login; role per feature |
| `/actuator/health` | Intentionally public |
| `/actuator/env` | Operational role only |
| `/legacy/admin/**` | Admin only |
| All remaining requests | Denied |

Complete these tasks:

1. Create API, Web, Actuator, and fallback chains with clear `@Order`/`securityMatcher` definitions.
2. Verify which chain covers login, OAuth2 callbacks, static resources, and auxiliary servlets.
3. Write an anonymous test for `/legacy/admin/users` before adding the legacy chain; observe the chain-escape behavior in the reproduction test.
4. Add an appropriate matcher/chain or route the request to the fallback; prove anonymous and regular users are denied while valid admins are allowed.
5. Verify `/actuator/health` is public via `permitAll` inside the Actuator chain; `/actuator/env` requires the operational role.
6. If the management server runs on a separate port, write tests calling the real management port rather than only the application port.
7. Write a test for an unknown endpoint `/internal/unlisted` and verify the fallback blocks the request.
8. Repeat the approach on WebFlux with `SecurityWebFilterChain` and `WebTestClient` if the application uses the Reactive stack.

**Completion criteria:** every inventoried entry point belongs to an intended security chain or is intentionally excluded; no sensitive endpoint escapes all chains; the fallback catches remaining requests; and anonymous, unauthorized, and permitted tests verify each area's exact policy.
