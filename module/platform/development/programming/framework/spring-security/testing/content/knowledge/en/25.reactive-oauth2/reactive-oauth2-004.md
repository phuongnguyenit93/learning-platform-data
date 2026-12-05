# `mockOpaqueToken` and Principal Attributes in WebFlux

In the **Reactive OAuth2** chapter of the **SPRING_SECURITY_TESTING** module, the goal is to verify that a WebFlux API reads user information from an **opaque bearer token** and enforces the right access policy. `spring-security-test` provides `mockOpaqueToken()` to simulate a **successfully introspected token** state. This utility lets you inject mock attributes, principal, and authorities into a `WebTestClient` request, making it easy to verify allowed branches, denied branches, and the data actually seen by controllers/services.

The most important point: **principal attributes and authorization authorities are two datasets with distinct roles**. Having `scope` in attributes does not prove a converter generated the right authority; attaching `SCOPE_records.read` in a test does not prove the introspection endpoint actually returns that scope. This lesson shows how to write independent tests capable of catching mapping bugs, as well as the limits of `mockOpaqueToken()`.

The content uses Spring Security 6, WebFlux, and `WebTestClient`. For Servlet applications, the counterpart in MockMvc is `SecurityMockMvcRequestPostProcessors.opaqueToken()`; for Reactive, use `SecurityMockServerConfigurers.mockOpaqueToken()`.

## 1. What Does an Opaque Token Principal Contain After Authentication?

An opaque token is a bearer string that the resource server generally **cannot read and verify on its own** like a JWT. In real deployments, the resource server calls an introspection endpoint to ask the authorization server whether the token is still active. A valid response may contain `active`, `sub`, `scope`, `client_id`, `aud`, `exp`, and system-specific claims. Spring Security uses that result to build an authentication object in the reactive security context.

```mermaid
flowchart TD
    A[HTTP Bearer opaque token] --> B[Spring Security WebFilter]
    B --> C[ReactiveOpaqueTokenIntrospector]
    C --> D{Does introspection confirm active token?}
    D -- No --> E[Unauthenticated: typically HTTP 401]
    D -- Yes --> F[OAuth2AuthenticatedPrincipal + attributes]
    F --> G[BearerTokenAuthentication + authorities]
    G --> H{Sufficient authorities?}
    H -- No --> I[Typically HTTP 403]
    H -- Yes --> J[Controller / Service]
```

For a resource server using Spring Security opaque tokens, the key types are:

| Component | Role | Example Data |
| --- | --- | --- |
| `OAuth2AuthenticatedPrincipal` | Principal holding name, attributes, and authorities | `sub`, `tenant_id`, `email`, `client_id` |
| `principal.getAttributes()` | Map of attributes used by application logic | `tenant_id=tenant-a`, `email_verified=true` |
| `principal.getAttribute("sub")` | Reads a single attribute by key | `fixture-sub-101` |
| `GrantedAuthority` | Permission used by `hasAuthority`, `hasRole`, method security | `SCOPE_records.read` |
| `BearerTokenAuthentication` | `Authentication` representing an authenticated bearer token | Principal and authority set in security context |
| `ReactiveSecurityContextHolder` | Grants access to `SecurityContext` in the Reactor pipeline | `Authentication` for the current request |

`principal.getName()` typically relies on a configured identifying attribute (usually `sub` for the default principal). However, do not assume **every** custom introspector chooses the same name attribute. When business policy depends on a specific OIDC/OAuth2 subject, explicitly clarify whether it uses `sub`, `client_id`, or a normalized name from the identity system.

### Attributes Are Not the Entire Introspection Result

In an RFC 7662 introspection response, `active: true` means the issuing server confirms the token is active. That is the condition for the resource server to accept the bearer token. Once authenticated, the principal holds processed identity/permission data; an arbitrary attribute named `active` on the principal **does not perform token verification**. In particular, do not use `.attributes(attrs -> attrs.put("active", false))` expecting `mockOpaqueToken()` to reject the request: the helper already simulates a successful authentication step.

## 2. What Does `mockOpaqueToken()` Change in WebTestClient?

With a `WebTestClient` integrated with Spring Security Test, `mockOpaqueToken()` sets up a mock bearer authentication so security filters and handlers see an authenticated principal. Example:

```java
webTestClient.mutateWith(mockOpaqueToken()
        .attributes(attributes -> {
            attributes.put("sub", "fixture-sub-101");
            attributes.put("tenant_id", "tenant-a");
            attributes.put("email", "reader@example.test");
            attributes.put("email_verified", true);
        })
        .authorities(new SimpleGrantedAuthority("SCOPE_records.read")))
    .get().uri("/api/records")
    .exchange()
    .expectStatus().isOk();
```

Commonly used imports:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockOpaqueToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.reactive.server.WebTestClient;
```

In this example, `sub`, `tenant_id`, `email`, and `email_verified` are **mock principal data**; the `SCOPE_records.read` authority is granted **directly in the test**. No HTTP request goes to an introspection endpoint, there is no token valid outside the test environment, and there is no check of expiration or whether a real authorization server issues those attributes.

This is especially useful for checking whether a controller reads the right claims, or whether a security rule denies access when permissions do not match. However, if the goal is to test HTTP introspection itself, `mockOpaqueToken()` is the **wrong** tool: you must send `Authorization: Bearer <token-fixture>` through a real `ReactiveOpaqueTokenIntrospector` wired to an HTTP stub.

## 3. Configuring a Sample WebFlux API

Suppose the system has a profile API at `/api/me` and a data API at `/api/records`. `/api/me` only requires authentication; `/api/records` requires `SCOPE_records.read`. Security configuration:

```java
@Configuration
@EnableWebFluxSecurity
class DemoSecurityConfig {

    @Bean
    SecurityWebFilterChain apiSecurity(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers(HttpMethod.GET, "/api/me").authenticated()
                .pathMatchers(HttpMethod.GET, "/api/records")
                    .hasAuthority("SCOPE_records.read")
                .anyExchange().denyAll())
            .oauth2ResourceServer(oauth -> oauth
                .opaqueToken(Customizer.withDefaults()))
            .build();
    }
}
```

A real application needs a `ReactiveOpaqueTokenIntrospector` bean or matching configuration to initialize the opaque token resource server. In tests using a mock principal, you still must load the **real security configuration under test**. If a test slice needs an introspector bean just for context startup, provide a dedicated fixture bean configured to fail if accidentally invoked; **do not use real introspection data**.

Example handler returning identity information. The snippet below proactively handles missing or wrongly typed `tenant_id` and `sub`, rather than blindly casting and letting random errors slip through:

```java
@RestController
class ProfileController {

    @GetMapping("/api/me")
    Mono<Map<String, Object>> profile(
            @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
        if (principal == null) {
            return Mono.error(new ResponseStatusException(
                HttpStatus.UNAUTHORIZED, "No authenticated principal"));
        }

        Object rawSubject = principal.getAttribute("sub");
        Object rawTenant = principal.getAttribute("tenant_id");
        if (!(rawSubject instanceof String subject) || subject.isBlank()
                || !(rawTenant instanceof String tenant) || tenant.isBlank()) {
            return Mono.error(new ResponseStatusException(
                HttpStatus.FORBIDDEN, "Missing or invalid principal attribute"));
        }

        return Mono.just(Map.of(
            "subject", subject,
            "tenant", tenant));
    }

    @GetMapping("/api/records")
    Mono<String> records() {
        return Mono.just("records-visible");
    }
}
```

`@AuthenticationPrincipal` retrieves the request's principal from Spring Security's mechanism. The example uses `org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal`, `ResponseStatusException`, `HttpStatus`, `Mono`, and standard Java types. The `SCOPE_records.read` rule protects `/api/records` at the **filter**; `tenant_id` validation on `/api/me` is a **sample application policy**. Both rejection sources can return 403 while belonging to different enforcement layers.

## 4. Setting Up WebTestClient So Security Filters Actually Run

To test both authentication and authorization, use a `WebTestClient` bound to the Spring application context containing `SecurityWebFilterChain`. When building the client manually in a test:

```java
@Autowired
ApplicationContext applicationContext;

WebTestClient client;

@BeforeEach
void setUp() {
    client = WebTestClient.bindToApplicationContext(applicationContext)
        .apply(springSecurity())
        .configureClient()
        .build();
}
```

`springSecurity()` is statically imported from `SecurityMockServerConfigurers`. If using Spring Boot `@WebFluxTest(ProfileController.class)` and `@Import(DemoSecurityConfig.class)`, the test can inject the Boot-prepared `WebTestClient`; verify the security chain is actually loaded with negative tests. When using `@SpringBootTest` with WebFlux, verify the context boots in Reactive mode and contains the required security beans.

Avoid using `WebTestClient.bindToController(new ProfileController())` and concluding that you tested the `SCOPE_records.read` rule: binding directly to a controller **does not load the full security configuration from the application context**. In particular, a 200 request with a mock principal does not prove the security filter checked permissions. Always add an anonymous 401 and missing-authority 403 test to detect bypassed filters.

With `WebTestClient.bindToServer()` sending requests over HTTP sockets to a running server, `.mutateWith(mockOpaqueToken())` is an in-process test security mock and **cannot log in to a remote server**. When testing a live server, send a fixture bearer token introspected by the test suite's fake server/authorization sandbox or appropriate test auth setup.

## 5. Verifying Principal Attributes via the Response

With the controller and security config from section 3, use `mockOpaqueToken()` to verify `sub` and `tenant_id` reach the handler with the right values:

```java
@Test
void profileContainsFixturePrincipalAttributes() {
    client.mutateWith(mockOpaqueToken()
            .attributes(attrs -> {
                attrs.put("sub", "fixture-sub-101");
                attrs.put("tenant_id", "tenant-a");
                attrs.put("email_verified", Boolean.TRUE);
            }))
        .get().uri("/api/me")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.subject").isEqualTo("fixture-sub-101")
        .jsonPath("$.tenant").isEqualTo("tenant-a");
}
```

`email_verified` is added to the principal to illustrate a boolean type, though the sample controller does not use this claim yet. If a real application branches on email verification, assert those branches instead of merely putting the claim in a fixture without observing the outcome.

A missing-tenant test demonstrates the controller rejection policy:

```java
@Test
void missingTenantIsRejectedByApplicationPolicy() {
    client.mutateWith(mockOpaqueToken()
            .attributes(attrs -> {
                attrs.put("sub", "fixture-sub-101");
                attrs.remove("tenant_id");
            }))
        .get().uri("/api/me")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void wrongAttributeTypeIsRejected() {
    client.mutateWith(mockOpaqueToken()
            .attributes(attrs -> {
                attrs.put("sub", "fixture-sub-101");
                attrs.put("tenant_id", 123);
            }))
        .get().uri("/api/me")
        .exchange()
        .expectStatus().isForbidden();
}
```

In these two cases, 403 comes from **the sample controller's validation**, not because the filter knew ahead of time that `tenant_id` was mandatory. Another project might return 400 or handle tenants in method security/services. What matters is verifying that the policy is enforced at the intended layer and prevents cross-tenant access.

### Claim Data Types Must Be Checked

The attributes map can contain `String`, `Boolean`, `Number`, `List`, or other structures depending on the introspection response/parser. Do not blindly cast `(String) principal.getAttribute("tenant_id")` and treat `ClassCastException` as an authorization mechanism. Validate data types, required fields, and allowed values before using claims to query data or determine a tenant.

If the controller actually uses `principal.getName()`, cover the principal name in its own test. The name may derive from `sub` in default implementations, but a custom introspector can choose a different field. Tests calling `getAttribute("sub")` verify **that exact claim**, preventing false conclusions when the principal name is configured differently.

## 6. Testing `authorities` and Scopes Independently from Attributes

The `/api/records` rule requires the exact authority `SCOPE_records.read`. That belongs to `Authentication.getAuthorities()`, not merely a string inside `principal.getAttributes()`.

```java
@Test
void correctAuthorityAllowsRead() {
    client.mutateWith(mockOpaqueToken()
            .attributes(attrs -> {
                attrs.put("sub", "fixture-reader");
                attrs.put("scope", "records.read");
            })
            .authorities(new SimpleGrantedAuthority("SCOPE_records.read")))
        .get().uri("/api/records")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("records-visible");
}

@Test
void wrongAuthorityIsForbiddenEvenWithScopeAttribute() {
    client.mutateWith(mockOpaqueToken()
            .attributes(attrs -> {
                attrs.put("sub", "fixture-reader");
                attrs.put("scope", "records.read");
            })
            .authorities(new SimpleGrantedAuthority("SCOPE_profile.read")))
        .get().uri("/api/records")
        .exchange()
        .expectStatus().isForbidden();
}
```

Both cases use the **same** `scope=records.read` attribute but different authorities. This proves the `hasAuthority("SCOPE_records.read")` rule evaluates the authorities held by the authentication. It **does not prove** `scope` itself was converted into an authority, because the test set authorities explicitly.

In real introspection processing, an introspector or converter may parse the scope string and generate `SCOPE_...` authorities per Spring Security rules or custom rules. To verify that conversion, test the **real introspector/converter** against a fixture introspection response, without calling `.authorities(...)` to bypass mapping.

### Detecting Missing Filters with Anonymous Requests

```java
@Test
void anonymousIsUnauthorized() {
    client.get().uri("/api/records")
        .exchange()
        .expectStatus().isUnauthorized();
}
```

With the opaque resource server configuration in section 3, an anonymous request missing a bearer token typically receives 401. If anonymous returns 200, check `SecurityWebFilterChain`, matcher ordering across multiple chains, how `WebTestClient` is bound, and unintended `permitAll()` rules. When missing permission returns 403 and valid permission returns 200, tests have much stronger evidence that the filter enforces the policy.

## 7. `ReactiveSecurityContextHolder` and `Authentication` Types

A reactive handler/service may need to inspect both the principal and authorities in the security context:

```java
@GetMapping("/api/security-summary")
Mono<Map<String, Object>> summary() {
    return ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .map(authentication -> Map.of(
            "name", authentication.getName(),
            "authenticationType", authentication.getClass().getSimpleName(),
            "authorities", authentication.getAuthorities().stream()
                .map(GrantedAuthority::getAuthority)
                .sorted()
                .toList()));
}
```

This example is an inspection handler for learning; do not expose an endpoint revealing `Authentication` details to production users. `ReactiveSecurityContextHolder` reads the security context from the **Reactor context**, not the traditional ThreadLocal `SecurityContextHolder`. For a mock opaque token request, the details typically show an authenticated `BearerTokenAuthentication` and the configured authorities.

When testing method security (`@PreAuthorize`) or tenant rules in a service, enable `@EnableReactiveMethodSecurity` and invoke through the real bean proxy. Calling a Java method directly on a newly instantiated object in a unit test will not trigger the method interceptor, so 200/success in such a test does not prove permission checks work.

With `@AuthenticationPrincipal OAuth2AuthenticatedPrincipal`, the framework injects the `Authentication`'s principal into the handler. `@WithMockUser` typically creates a `UserDetails`/`UsernamePasswordAuthenticationToken`, **not an OAuth2AuthenticatedPrincipal**. If a handler expects opaque token attributes, use `mockOpaqueToken()` rather than setting a username in `@WithMockUser` and assuming the handler sees introspection claims.

## 8. Differences from `mockJwt`, `mockOAuth2Login`, and `mockOidcLogin`

`spring-security-test` helpers produce different authentication types and serve different goals:

| Helper in WebTestClient | Matching Principal or Authentication | Appropriate to Test |
| --- | --- | --- |
| `mockOpaqueToken()` | Opaque bearer principal (`OAuth2AuthenticatedPrincipal`) | Attributes, authorities, and rules after opaque token authentication |
| `mockJwt()` | JWT bearer principal (`Jwt`) | JWT claims and scope/authorities after resource server JWT authentication |
| `mockOAuth2Login()` | `OAuth2User` in an OAuth2 Login session | Handlers expecting an OAuth2 client principal after login |
| `mockOidcLogin()` | `OidcUser` with mock ID token/UserInfo | Handlers reading OIDC claims after login |
| `mockUser()`/`@WithMockUser` | Standard username/role principal | Roles/authorities for endpoints independent of OAuth2 principal types |

**Do not use `mockJwt()` for an endpoint that casts the principal to an opaque token's `OAuth2AuthenticatedPrincipal`**, and do not use `mockOidcLogin()` to simulate a resource server API receiving an opaque Bearer header. Even if two helpers share a `sub` key, their `Authentication` types, principals, and security flows differ.

When a test only cares about `hasAuthority("SCOPE_records.read")`, different helpers can yield similar 200 outcomes if given the right authority. However, when application code calls `getAttributes()`, `getIdToken()`, or `Jwt.getClaims()`, **using the right principal type** is essential for the test to be meaningful.

## 9. Limits of Mocking and How to Test Real Introspection

`mockOpaqueToken()` supports fast, network-independent tests for **post-authentication** behavior. It does not test the following:

- Whether `active: false` from introspection is rejected.
- How the application handles introspection endpoint timeouts, HTTP 401/429/500, or malformed JSON.
- Whether the resource server uses the right `introspection-uri`, client credentials, and HTTP POST `token=...`.
- Whether `scope` from introspection is properly mapped to `SCOPE_*`.
- Whether metadata like `tenant_id`, `sub`, and `client_id` from introspection is parsed and validated per contract.
- Whether a real access token is valid, unexpired, and unrevoked.

To test those steps, write a **separate test suite** with `ReactiveOpaqueTokenIntrospector` pointed at a local HTTP stub. Send a real request like:

```java
webTestClient.get()
    .uri("/api/records")
    .headers(headers -> headers.setBearerAuth("fixture-opaque-token"))
    .exchange()
    .expectStatus().isOk();
```

When the stub returns HTTP 200 with `{"active":true,"sub":"fixture-reader","scope":"records.read"}`, the request is allowed if the introspector, mapping, and filter chain work properly. When the stub returns `{"active":false}`, the request typically receives 401. When the stub returns a transport error or invalid response, verify the application **denies access** and returns the status code defined by configured exception handling; do not assume every network error maps to 401.

Important: introspection tests **must not call `.mutateWith(mockOpaqueToken())`** on the request under verification. Attaching a mock principal lets the request pass authorization without calling the introspector. Prove via the HTTP stub that it received the request and that the controller is called only when introspection succeeds.

### Avoid Using Deployment Environment Credentials

Tokens, client IDs, client secrets, sensitive attributes, and URIs used in tests must belong to an **isolated fixture/sandbox**, never taken from production or staging serving real users. Never log raw tokens, `Authorization` headers, Basic credentials, or real user data into CI logs or artifacts. When inspecting failures, use HTTP status codes, exception types, correlation IDs, and masked data.

## 10. Test Matrix to Complete

| Scenario | How to Build Data | Outcome to Verify |
| --- | --- | --- |
| Anonymous to `/api/records` | No mock principal or token header | 401 with sample Bearer resource server |
| Principal with read permission | `mockOpaqueToken().authorities(SCOPE_records.read)` | 200 and body `records-visible` |
| Principal missing permission | `mockOpaqueToken().authorities(SCOPE_profile.read)` | 403 before records controller runs |
| Principal with valid `sub`/`tenant_id` | `mockOpaqueToken().attributes(...)` | `/api/me` returns exact subject and tenant |
| Missing `tenant_id` | Remove claim from attributes | Rejected by sample controller policy (403) |
| Wrong `tenant_id` type | Assign integer instead of string | Rejected by sample controller policy (403) |
| Valid `scope` attribute but wrong authority | Attributes contain `records.read`, authority is `SCOPE_profile.read` | 403: proves filter relies on authority |
| Real `active: false` | HTTP introspection stub + Bearer header, **no mock** | Authentication fails; typically 401 |
| Introspection failure | HTTP stub timeout, 5xx, or invalid body | Fail closed; status per application contract |

Not every system uses the exact 401/403 codes in the table: with custom exception handlers or security entry points, tests must follow the **defined HTTP contract**. However, the security invariant is **never granting access to unauthenticated or insufficiently authorized requests**.

## 11. Hands-On Exercise: Separating Principal Errors from Authorization Errors

Create a small WebFlux application with two endpoints `/api/me` and `/api/records`, configuring `SecurityWebFilterChain` and a test `ReactiveOpaqueTokenIntrospector` as above. Do not use a token with real access rights.

1. Verify anonymous `GET /api/records` returns 401. If it returns 200, re-check your `WebTestClient` setup and security chain.
2. Use `mockOpaqueToken()` to attach `SCOPE_records.read`, verify 200 and the expected body; switch to `SCOPE_profile.read` to verify 403.
3. Use `.attributes(...)` to supply `sub=fixture-sub-101`, `tenant_id=tenant-a`, and verify `/api/me` reads the exact values.
4. Remove `tenant_id`, then replace it with a number; verify the claim-handling policy rejects the requests clearly.
5. Keep `scope=records.read` in attributes while setting a wrong authority. Explain why the filter still returns 403 and why this test does not yet verify scope mapping from introspection.
6. Create another integration test sending a fixture bearer token to an HTTP introspection stub: test `active:true`, `active:false`, and timeout in turn. Remove `mockOpaqueToken()` from the request to ensure the introspector is actually called.
7. Extend an API using `ReactiveSecurityContextHolder` to prove the principal inside the Reactor pipeline has the expected type; then test method security if the service has `@PreAuthorize`.

### Completion Criteria

- Distinguish **principal attributes** used for business logic from **authorities** used to protect URLs/methods.
- Properly use `OAuth2AuthenticatedPrincipal` and `mockOpaqueToken()` in tests for a WebFlux opaque-token resource server.
- Cover both allowed and denied tests (anonymous, missing permission, missing/wrongly typed claims).
- Prove `WebTestClient` actually passes through Spring Security WebFilters using negative cases.
- Explain the limits of the mock and design a real introspection test using an HTTP stub and isolated test data/credentials.

## Key Takeaways

`mockOpaqueToken()` simulates **a successful opaque-token authentication result** in WebTestClient; `.attributes(...)` builds the data carried by `OAuth2AuthenticatedPrincipal`, while `.authorities(...)` controls the permissions seen by security rules. Do not confuse a `scope` claim with a `GrantedAuthority`, do not substitute `@WithMockUser` for an opaque token principal when code needs attributes, and do not treat mock tests as proof of real introspection. To thoroughly verify HTTP protection in **SPRING_SECURITY_TESTING**, you need 401/403/200 cases through WebFilters as well as dedicated parser/introspector tests with an HTTP stub when that is the target.
