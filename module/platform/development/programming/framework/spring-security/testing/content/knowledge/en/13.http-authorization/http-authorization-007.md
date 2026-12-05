# Rule Ordering and Default Policy for Unmatched Requests

## 1. Why Can Matcher Order Accidentally Open Access?

Suppose an API has two areas:

- `/api/admin/**`: accessible only to administrators.
- `/api/**`: accessible to callers with an API-read scope.

If you configure the broad rule before the admin rule:

```java
.requestMatchers("/api/**").hasAuthority("SCOPE_api.read")
.requestMatchers("/api/admin/**").hasRole("ADMIN")
```

a `GET /api/admin/audit` request also matches `/api/**`. The first rule decides the permission, so the later `hasRole("ADMIN")` rule is never evaluated. Someone with `SCOPE_api.read` but without `ROLE_ADMIN` can access audit logs.

Spring Security evaluates authorization rules **in declaration order**. For overlapping matchers, the first matching matcher selects the `AuthorizationManager` to apply. Therefore, specific and sensitive rules must precede broad rules.

In the **SPRING_SECURITY_TESTING** module, learners use `spring-security-test` to verify real authentication, authorization, and HTTP protections on Servlet/Reactive using `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and simulated JWT/OAuth2/OIDC principals. This lesson focuses on two questions:

1. **Which rule does a request match first?**
2. **If no rule matches, what is the final fallback policy?**

After this lesson, you will be able to order matchers properly, choose the right fallback, distinguish authorization rules from filter chains, and write regression tests for both declared endpoints and unexpected requests.

## 2. First-Match-Wins: The First Matching Rule Applies

Correct configuration example:

```java
.authorizeHttpRequests(auth -> auth
    // Admin area: specific, sensitive rule
    .requestMatchers("/api/admin/**").hasRole("ADMIN")

    // Public endpoint located inside /api
    .requestMatchers("/api/public/**").permitAll()

    // Broad rule for read API
    .requestMatchers(HttpMethod.GET, "/api/**")
        .hasAuthority("SCOPE_api.read")

    // All remaining requests are denied
    .anyRequest().denyAll()
)
```

Read from top to bottom:

| Request | First matching matcher | Policy |
| --- | --- | --- |
| `GET /api/admin/audit` | `/api/admin/**` | `ROLE_ADMIN` |
| `POST /api/admin/users` | `/api/admin/**` | `ROLE_ADMIN` |
| `GET /api/public/status` | `/api/public/**` | Public |
| `GET /api/orders` | `GET /api/**` | `SCOPE_api.read` |
| `POST /api/orders` | No rule before fallback | `denyAll` |
| `GET /internal/health` | No rule before fallback | `denyAll` |

The `/api/admin/**` matcher must come before `/api/**` because every admin path also falls under the broad API area. Similarly, if `/api/public/**` must be public, that rule must precede the `GET /api/**` rule.

### Rules Do Not Stack

Do not picture the rules as a checklist where a request must pass every matching rule. In the standard authorization DSL, a request does not require both `hasRole("ADMIN")` and `hasAuthority("SCOPE_api.read")` simply because it matches two patterns. The first matching rule is chosen.

If you want a caller to have **both** permissions, combine the conditions inside a single authorization manager or use an explicit business policy. Conceptually:

```text
ROLE_ADMIN AND SCOPE_api.read
```

This is AND logic; it differs from two separate matchers placed one after another. Also do not confuse it with `hasAnyRole`/`hasAnyAuthority`, which express OR logic across a group of authorities.

## 3. Specific-Before-General Ordering

A practical ordering guideline:

1. Matchers for administrative areas or sensitive operations.
2. Matchers for narrowly scoped public endpoints.
3. Matchers with specific method/path conditions.
4. Matchers for general API areas.
5. Fallback applying to all remaining requests.

This is a readable structure, not a mechanical order forced on every application. What matters is ensuring **every overlapping pair of matchers is intentionally ordered**.

Other common mistakes:

| Configuration | Consequence |
| --- | --- |
| `/api/**` before `/api/admin/**` | Broad rule shadows admin rule |
| `GET /api/**` before `GET /api/public/**` | Public GET endpoint is no longer permitted |
| `/api/**` with `authenticated()` before `DELETE /api/users/**` with `hasRole("ADMIN")` | Authenticated users can bypass the admin rule if the request matches the broad rule |
| `anyRequest().permitAll()` at the end | Any previously unlisted request is opened |
| `anyRequest().authenticated()` at the end | Newly added endpoints automatically open to any logged-in user |

Do not just check whether all matchers exist in the configuration. Check their **positions** and write tests for paths that could match multiple rules.

## 4. Fallback: denyAll, authenticated, or permitAll?

`anyRequest()` is the final matcher representing any request within the configured filter chain not already handled by an earlier rule. The decision after `anyRequest()` defines the default policy:

| Fallback | Anonymous user | Authenticated user | Meaning |
| --- | --- | --- | --- |
| `anyRequest().denyAll()` | Denied (usually `401` or redirect via entry point) | Denied `403` | Closed by default |
| `anyRequest().authenticated()` | Authentication required (usually `401` or redirect) | Allowed past the URL authorization step | Open by default to any authenticated principal |
| `anyRequest().permitAll()` | Allowed past the URL authorization step | Allowed past the URL authorization step | Public by default |

In the modern `authorizeHttpRequests` DSL, if no matcher matches and `anyRequest()` is omitted, `RequestMatcherDelegatingAuthorizationManager` also denies the request. Even so, declare `anyRequest().denyAll()` explicitly so the default policy is visible right in the configuration and tested as part of the contract. In WebFlux, use `anyExchange().denyAll()` correspondingly.

### When to Use denyAll?

This is the right choice for an API with an explicitly approved list of endpoints:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/public/**").permitAll()
    .requestMatchers("/api/profile/**").authenticated()
    .requestMatchers("/api/admin/**").hasRole("ADMIN")
    .anyRequest().denyAll())
```

If a new endpoint is added before a policy is written for it, requests are not automatically permitted merely because the caller is logged in. The team must intentionally add the corresponding rule and tests.

### When to Use authenticated?

A web application might intentionally require login for all remaining pages:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/assets/**", "/login").permitAll()
    .requestMatchers("/admin/**").hasRole("ADMIN")
    .anyRequest().authenticated())
```

This is a valid policy if **every new route** genuinely only needs login. However, it does not mean every endpoint is sufficiently authorized: any logged-in user passes the fallback unless a more specific rule exists.

### Why Avoid permitAll as a Fallback?

`anyRequest().permitAll()` causes newly added endpoints to become unexpectedly public. If only a few endpoints should be open, specify each path/method explicitly and use `denyAll` for the rest.

### A Fallback at the Authorization Layer Does Not Disable Other Filters

`permitAll()` only allows a request past the **URL authorization step**. Other filters can still reject the request, for example:

- CSRF blocks write requests missing a valid token.
- CORS rejects browser origins/methods/headers that are not allowed.
- Authentication filters handle invalid credentials per the configured authentication mechanism.
- The firewall/container rejects malformed requests before authorization.

Therefore, never infer that `permitAll` guarantees every request returns `200`. It only states that this authorization rule requires no specific authority on the principal.

## 5. Unmatched Requests and Nonexistent Routes

A request matching no specific rule falls into the fallback if `anyRequest()` is configured in the chain:

```java
.requestMatchers("/api/admin/**").hasRole("ADMIN")
.requestMatchers(HttpMethod.GET, "/api/**")
    .hasAuthority("SCOPE_api.read")
.anyRequest().denyAll()
```

With the configuration above, `GET /new-feature`, `POST /api/orders`, and `DELETE /api/orders/42` all fall into `denyAll` if no corresponding rules exist.

### Requests Without a Controller Mapping Can Still Be Rejected by Security First

Suppose `GET /internal/feature` has no controller. With `anyRequest().denyAll()`:

- Authenticated users typically receive `403` because authorization rejects them.
- Anonymous users may receive `401` or a redirect depending on `AuthenticationEntryPoint`.
- The controller does not necessarily run, so MVC does not get a chance to return `404`.

If the fallback is `authenticated()`, anonymous users are still asked to log in; authenticated users pass security and then receive `404` because no handler exists. With `permitAll()`, the request passes authorization and routing determines `404` or another result.

This matters when writing tests: **a `403` from a `denyAll` fallback does not prove the route exists**; likewise, `404` does not prove an endpoint is protected. Inspect which layer produces the response.

## 6. A Complete Servlet Configuration

Suppose a controller provides:

| Endpoint | Policy |
| --- | --- |
| `GET /api/public/status` | Public |
| `GET /api/orders` | `SCOPE_api.read` |
| `GET /api/admin/audit` | `ROLE_ADMIN` |
| `GET /api/profile` | Authentication only |
| Remaining requests | Denied |

Configuration:

```java
@Configuration
class OrderedAuthorizationConfig {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                // Specific and sensitive first
                .requestMatchers("/api/admin/**").hasRole("ADMIN")

                // Narrow public before broad API rule
                .requestMatchers("/api/public/**").permitAll()

                // Profile only requires authentication: place before broad GET rule
                .requestMatchers("/api/profile/**").authenticated()

                // Method-based rule
                .requestMatchers(HttpMethod.GET, "/api/**")
                    .hasAuthority("SCOPE_api.read")

                // All unlisted requests are denied
                .anyRequest().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

The rules are ordered specific before general: admin, public, profile, and only then the broad GET API rule. Thus, an authenticated principal can read the profile without needing `SCOPE_api.read`. If the profile also needs the read scope, remove the separate rule or update the condition according to the API contract.

## 7. Testing Rule Order with MockMvc

Add `spring-security-test` in test scope. Example using `@WebMvcTest`, the configuration above, and a fixture controller:

```java
@RestController
class AuthorizationDemoController {
    @GetMapping("/api/public/status")
    String publicStatus() { return "ok"; }

    @GetMapping("/api/orders")
    String orders() { return "orders"; }

    @GetMapping("/api/admin/audit")
    String audit() { return "audit"; }

    @GetMapping("/api/profile")
    String profile() { return "profile"; }
}

@WebMvcTest(AuthorizationDemoController.class)
@Import(OrderedAuthorizationConfig.class)
class OrderedAuthorizationMvcTest {
    @Autowired MockMvc mvc;

    @Test
    void anonymousCanAccessPublicEndpoint() throws Exception {
        mvc.perform(get("/api/public/status"))
           .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(authorities = "SCOPE_api.read")
    void apiReaderCanReadOrders() throws Exception {
        mvc.perform(get("/api/orders"))
           .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(authorities = "SCOPE_api.read")
    void apiReaderCannotAccessAdminEvenThoughBroadRuleMatches()
            throws Exception {
        mvc.perform(get("/api/admin/audit"))
           .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(roles = "ADMIN")
    void adminCanAccessAdminWithoutApiReadScope() throws Exception {
        mvc.perform(get("/api/admin/audit"))
           .andExpect(status().isOk());
    }

    @Test
    @WithMockUser
    void authenticatedUserCanReadProfile() throws Exception {
        mvc.perform(get("/api/profile"))
           .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(authorities = "SCOPE_api.read")
    void unmatchedAuthenticatedRequestIsDenied() throws Exception {
        mvc.perform(get("/internal/feature"))
           .andExpect(status().isForbidden());
    }

    @Test
    void unmatchedAnonymousRequestNeedsAuthentication() throws Exception {
        mvc.perform(get("/internal/feature"))
           .andExpect(status().isUnauthorized());
    }
}
```

The most important pair of tests for catching ordering bugs is:

- `SCOPE_api.read` calling `/api/admin/audit` must receive `403`.
- `ROLE_ADMIN` calling the same endpoint must receive `200`.

If `/api/**` came before `/api/admin/**`, the first case would return `200`, exposing the overly broad permission bug. The fallback cases verify that undeclared endpoints do not open automatically to authenticated principals.

`@WithMockUser` creates a mock principal to test authorization. It does not test HTTP Basic credentials or a JWT decoder. In slice/full-context tests, ensure Spring Security filters are wired; when building `MockMvcBuilders` manually, apply `springSecurity()`.

### Testing the Fallback Across Identity Types

| Identity | Undeclared request | Expected under `denyAll` |
| --- | --- | --- |
| Anonymous | `GET /internal/feature` | `401` with the example HTTP Basic API |
| Authenticated user | `GET /internal/feature` | `403` |
| Admin | `DELETE /internal/feature` | `403` |

Admin is not exempt from the fallback. Administrative privileges apply only within declared matchers, not as a blanket bypass of every policy.

## 8. Intentional Experiment: Different Fallbacks Produce Different Results

Consider the same undeclared endpoint `GET /internal/feature`. Changing the fallback alters the behavior:

| Fallback | Anonymous | Logged-in user | Nonexistent controller |
| --- | --- | --- | --- |
| `denyAll()` | `401`/redirect | `403` | Does not reach MVC routing |
| `authenticated()` | `401`/redirect | Passes security, then `404` | Can reach MVC routing |
| `permitAll()` | Passes security | Passes security | Can reach MVC routing |

To test `authenticated()`, create a dedicated test configuration or switch the fallback in the application configuration, then verify that a logged-in user receives `404` for a nonexistent route. Never modify production configuration just to make a test pass; use a profile/test configuration whose policy is explicitly under test.

```java
@Test
@WithMockUser
void authenticatedFallbackLetsUnknownRouteReachMvc() throws Exception {
    mvc.perform(get("/internal/feature"))
       .andExpect(status().isNotFound());
}
```

The test above only applies when the active test configuration uses `anyRequest().authenticated()`, not the `denyAll` configuration from the previous section. State clearly which configuration is under test so expectations never conflict.

## 9. Multiple SecurityFilterChains: Chain Order Differs from Rule Order

An application can have multiple `SecurityFilterChain` beans, such as a bearer-token API and a form-login web UI. Spring Security evaluates the chains in order; **the first chain whose `securityMatcher` matches the request handles that request**. Subsequent chains are not evaluated for a request that has already selected a chain.

Example:

```java
@Bean
@Order(1)
SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/admin/**").hasRole("ADMIN")
            .requestMatchers(HttpMethod.GET, "/api/**")
                .hasAuthority("SCOPE_api.read")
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
            .requestMatchers("/assets/**", "/login").permitAll()
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults())
        .build();
}
```

`/api/**` enters the API chain; that chain's `denyAll` fallback applies only to requests accepted by that chain. `/internal/feature` does not match the API chain, so it proceeds to the web chain and can be prompted to log in by the web chain's fallback.

A common mistake is placing a catch-all chain at `@Order(1)` with a default matcher covering all requests; the later API chain is then never selected. Conversely, if the API chain lacks an appropriate matcher and there is no fallback chain, requests may not be protected by the chain the team intended.

If **no `SecurityFilterChain` matches the request**, `FilterChainProxy` does not automatically apply another chain's `anyRequest()` fallback. Therefore, multi-chain applications usually need a final chain covering remaining requests with an explicit policy. `anyRequest()` is only a fallback **within the selected chain**, not a global fallback across all chains.

**Do not confuse the two kinds of ordering:**

| Order type | Scope | What it decides |
| --- | --- | --- |
| Filter chain `@Order` | Between `SecurityFilterChain` beans | Which chain a request enters |
| `requestMatchers` order | Inside a single chain | Which authorization rule applies |

Tests should cover at least one request belonging to the API chain and one belonging to the web chain so a broad chain cannot silently shadow a specialized chain.

## 10. Reactive/WebFlux: pathMatchers Ordering and anyExchange

In WebFlux, the corresponding DSL is `authorizeExchange`:

```java
@Configuration
class ReactiveAuthorizationConfig {
    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/api/admin/**").hasRole("ADMIN")
                .pathMatchers("/api/public/**").permitAll()
                .pathMatchers("/api/profile/**").authenticated()
                .pathMatchers(HttpMethod.GET, "/api/**")
                    .hasAuthority("SCOPE_api.read")
                .anyExchange().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

`anyExchange().denyAll()` is the fallback within the Reactive chain. It covers exchanges matching no prior rule in the active chain, including unlisted methods/paths.

### Testing with WebTestClient

Assuming `ReactiveDemoController` provides the matching endpoints:

```java
@WebFluxTest(ReactiveDemoController.class)
@Import(ReactiveAuthorizationConfig.class)
class ReactiveAuthorizationOrderTest {
    @Autowired WebTestClient client;

    @Test
    void anonymousCanReadPublicStatus() {
        client.get().uri("/api/public/status")
              .exchange().expectStatus().isOk();
    }

    @Test
    void apiReaderCannotReadAdmin() {
        client.mutateWith(mockUser("reader").authorities(
                    new SimpleGrantedAuthority("SCOPE_api.read")))
              .get().uri("/api/admin/audit")
              .exchange().expectStatus().isForbidden();
    }

    @Test
    void adminCanReadAdminWithoutApiScope() {
        client.mutateWith(mockUser("admin").roles("ADMIN"))
              .get().uri("/api/admin/audit")
              .exchange().expectStatus().isOk();
    }

    @Test
    void unmatchedAuthenticatedExchangeIsDenied() {
        client.mutateWith(mockUser("reader").authorities(
                    new SimpleGrantedAuthority("SCOPE_api.read")))
              .get().uri("/internal/feature")
              .exchange().expectStatus().isForbidden();
    }

    @Test
    void unmatchedAnonymousExchangeNeedsAuthentication() {
        client.get().uri("/internal/feature")
              .exchange().expectStatus().isUnauthorized();
    }
}
```

In WebFlux, `mockUser` belongs to `SecurityMockServerConfigurers`. In Reactive apps using a JWT Resource Server, `mockJwt()` can create principals with authorities; testing a real decoder requires a separate test path. If constructing `WebTestClient` manually, ensure requests pass through `SecurityWebFilterChain`.

## 11. Writing Tests to Catch Overlapping Matchers

A helpful testing technique is listing paths covered by multiple patterns. For example:

| Path | Broad matcher | Specific matcher | Intended rule |
| --- | --- | --- | --- |
| `/api/admin/audit` | `/api/**` | `/api/admin/**` | Admin |
| `/api/public/status` | `/api/**` | `/api/public/**` | Public |
| `/api/profile` | `/api/**` | `/api/profile/**` | Authenticated |
| `/api/orders` | `/api/**` | None | Read scope |
| `/internal/feature` | None | None | Deny all in API-only chain; depends on another chain if outside API |

For each overlapping path, create at least two principals with distinct authorities:

- A principal with only the broad scope and no special role.
- A principal with the special role and no broad scope.

If tests only use a principal holding **both** authorities, a misordered configuration can stay green because that principal satisfies both the broad and narrow rules. Two separated principals prove that the intended matcher is the one deciding the outcome.

### Mutation-Testing Rule Order

One way to verify test sensitivity is temporarily swapping matcher order in a test branch:

```java
// Wrong configuration for illustration:
.requestMatchers("/api/**").hasAuthority("SCOPE_api.read")
.requestMatchers("/api/admin/**").hasRole("ADMIN")
```

The `apiReaderCannotReadAdmin` test must fail because the reader with the broad scope is now permitted to access audit. If no test catches this mutation, the test suite is not sensitive enough to protect the policy.

Never keep the broken configuration in the application; the goal is understanding why regression tests must use identities that lack the privileged authority.

## 12. Error Diagnosis and Review Checklist

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| User with normal scope enters admin area | Broad matcher placed before admin matcher | Use a principal with only the broad scope and call the admin path |
| Admin is denied despite holding the role | Broad scope matcher matched first | Move the admin rule earlier; verify actual `ROLE_ADMIN` |
| New endpoint opens automatically to logged-in users | `authenticated()` fallback | Decide which endpoints genuinely need login; consider `denyAll` |
| Unknown request remains public | `permitAll()` fallback or another broad chain | Inspect all chains and fallbacks |
| API gets form login applied | Broad web chain precedes API chain | Inspect `@Order` and `securityMatcher` |
| `403` despite right matcher | Missing authority, CSRF, or another filter rejecting | Isolate each layer with a request meeting all other conditions |
| Unknown route test gets `404` instead of `403` | Fallback is `authenticated()`/`permitAll()` or request enters a different chain | Confirm active chain and fallback |
| Reactive and Servlet behave differently | Differences in `anyExchange`/`anyRequest`, matchers, or test client | Compare rules and ensure clients run through the right security chain |

Before merging authorization changes, review these questions:

- Are specific matchers placed before broad matchers?
- Are there any overlapping patterns without tests distinguishing principals?
- Does every sensitive method have its own rule?
- Does the fallback reflect the right policy for new endpoints?
- Are multiple `SecurityFilterChain` beans clearly ordered and scoped?
- Do tests for anonymous, regular user, admin, and missing-scope principals return the right outcomes?
- Are nonexistent/undeclared paths tested with the layer producing the response verified?
- Are CSRF/CORS kept clearly separated from authorization?

## 13. Practice: Close by Default for a New API

An internal system has these areas:

| Path | Policy |
| --- | --- |
| `/public/status` | Public |
| `/api/admin/**` | `ROLE_ADMIN` |
| `/api/reports/**` | `SCOPE_reports.read` |
| `/api/profile/**` | Authentication only |
| Remaining `/api/**` with `GET` | `SCOPE_api.read` |
| Remaining requests | Denied |

Complete these tasks:

1. Write specific matchers before broad matchers and end with `anyRequest().denyAll()`.
2. Write tests for an overlapping path such as `/api/admin/audit` with two principals: a scope reader and an admin without the API-read scope.
3. Write tests for `/api/profile` proving the `authenticated()` rule applies before the broad scope rule.
4. Write anonymous and authenticated tests for `/new-feature` or `/internal/feature` to prove the fallback.
5. If multiple `SecurityFilterChain` beans exist, add tests proving API requests enter the API chain and web requests enter the web chain.
6. Replicate the policy using `authorizeExchange`/`anyExchange` in WebFlux and write `WebTestClient` tests.
7. Temporarily swap the order of two matchers in an experimental branch and confirm the regression test catches the bug.

**Completion criteria:** every overlapping request is handled by the right rule; unmatched requests are never granted access automatically; the fallback is explicitly declared and tested; filter-chain ordering does not shadow specialized chains; and negative tests prove that principals with only broad authorities cannot access privileged areas.
