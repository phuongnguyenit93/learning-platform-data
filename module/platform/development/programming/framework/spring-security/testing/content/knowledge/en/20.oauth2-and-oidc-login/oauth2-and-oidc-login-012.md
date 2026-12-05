# Do Not Use `@WithMockUser` in Place of `OidcUser` When Application Code Needs OIDC Claims

In the **OAuth2 and OIDC Login** chapter of the **SPRING_SECURITY_TESTING** module, a common mistake is using `@WithMockUser` to test an endpoint that actually reads `OidcUser`, and then concluding that the OpenID Connect (OIDC) claim-handling code works properly. `@WithMockUser` creates a mock Spring Security user under a username/password mechanism; it **does not create an `OidcUser`, ID token, UserInfo, or OIDC principal**. If a controller, service, or policy depends on `sub`, `email`, `email_verified`, `preferred_username`, `iss`, `aud`, or custom OIDC claims, the test must provide **the exact principal type and claims**.

The goal of this lesson is to write authentication, authorization, and HTTP protection tests using `spring-security-test` on **Servlet/MockMvc** and **Reactive/WebTestClient**: choosing `oidcLogin()` or `mockOidcLogin()` when `OidcUser` is needed, keeping `@WithMockUser` for scenarios needing only user/role, and distinguishing *post-login* tests from *real OIDC flow* tests.

## 1. How Does `@WithMockUser` Differ from `OidcUser`?

Spring Security manages login state through `SecurityContext`, where `Authentication` holds the principal and authorities. However, not every `Authentication` represents the same authentication mechanism:

| Way Identity Is Created in Tests | Typical `Authentication` | Typical Principal | Has OIDC Claims and ID Token? |
| --- | --- | --- | --- |
| `@WithMockUser` | `UsernamePasswordAuthenticationToken` | `org.springframework.security.core.userdetails.User` | **No** |
| MockMvc `.with(user("...")...)` | `UsernamePasswordAuthenticationToken` | `UserDetails` | **No** |
| MockMvc `.with(oauth2Login())` | `OAuth2AuthenticationToken` | `OAuth2User`, usually `DefaultOAuth2User` | **Not `OidcUser` by default** |
| MockMvc `.with(oidcLogin())` | `OAuth2AuthenticationToken` | `OidcUser`, usually `DefaultOidcUser` | **Yes; mock data provided by test** |
| WebTestClient `.mutateWith(mockOidcLogin())` | Equivalent OAuth2/OIDC auth state | `OidcUser` | **Yes; mock data provided by test** |
| Resource server `.with(jwt())` / `.mutateWith(mockJwt())` | `JwtAuthenticationToken` | Usually `Jwt` | Has JWT claims, but **is not an OAuth2 Login `OidcUser` principal** |

This is a difference in **both object type and semantics**. A `UserDetails` with username `alice` does not automatically gain `idToken.getSubject()`, `getUserInfo()`, or `getClaims()` per OIDC standards. Similarly, adding the `ADMIN` role does not cause Spring Security to turn `UsernamePasswordAuthenticationToken` into `OAuth2AuthenticationToken`.

### Consequences for `@AuthenticationPrincipal`

Suppose an endpoint directly accepts `OidcUser`:

```java
@GetMapping("/api/me")
ProfileView profile(@AuthenticationPrincipal OidcUser oidcUser) {
    return new ProfileView(
        oidcUser.getSubject(),
        oidcUser.getEmail(),
        oidcUser.getEmailVerified()
    );
}
```

If the request is created with `@WithMockUser`, the principal in context has type `User`, which is incompatible with `OidcUser`. With default `@AuthenticationPrincipal`, Spring Security may pass `null` into the parameter when the type mismatches; code dereferencing `oidcUser` may throw a `NullPointerException`. Setting `@AuthenticationPrincipal(errorOnInvalidType = true)` makes the resolver report the type mismatch more explicitly. **Neither proves that OIDC logic works.**

Do not fix tests by casting `User` to `OidcUser`, forcing the controller to read only `getName()`, or stuffing claim data into a map that the OIDC principal never uses. Create the right `OidcUser` for the right test case.

## 2. What Data Actually Lives Inside an `OidcUser`?

OIDC is an identity layer built on OAuth2. In the OAuth2/OIDC Login flow, the client application receives user identity details from the **ID token** and sometimes from the **UserInfo endpoint**. In Spring Security:

- `OidcUser.getIdToken()` returns `OidcIdToken` containing the ID token's claims, such as `sub`, `iss`, `aud`, `iat`, `exp`, and profile claims issued by the issuer.
- `OidcUser.getUserInfo()` returns `OidcUserInfo` **when UserInfo data is available**; do not assume this object is always present.
- `OidcUser.getClaims()` exposes the aggregated attributes for `OidcUser`; provenance and claim-merging rules depend on how the principal was built.
- `OidcUser.getAuthorities()` contains the authorities Spring Security uses for authorization; **never infer an admin role directly from `email` or `sub`**.
- `OidcUser.getName()` depends on the implementation's name attribute key; this name does not necessarily equal email or `preferred_username`.

Example mock claim set for a test:

```json
{
  "iss": "https://issuer.test.invalid",
  "sub": "fixture-sub-042",
  "aud": ["fixture-client"],
  "email": "reader@example.test",
  "email_verified": true,
  "preferred_username": "fixture-reader",
  "tenant_id": "tenant-a"
}
```

This is *fixture* data, not a signed ID token. In practice, `sub` is the subject identifier within the issuer's scope and is typically a more stable identifier key than email. When storing identities across multiple issuers, the application should consider the `(iss, sub)` pair rather than assuming every `sub` is globally unique. `email_verified` reflects the email verification status reported by the issuer; business access rights must still rely on application policy.

**An ID token is not an access token.** An ID token proves login identity to the OAuth2 client; an access token is used to call authorized resources. Therefore, a resource server test using `jwt()` may be valid for an API receiving bearer JWTs, but **does not replace** a controller test receiving `OidcUser` in an OAuth2/OIDC Login session.

## 3. Servlet: Using `oidcLogin()` with MockMvc

Suppose an application displays a profile after OIDC login and requires the `tenant_id` claim. A simple DTO and controller look like:

```java
record ProfileView(
    String subject,
    String email,
    Boolean emailVerified,
    String tenantId
) {}

@RestController
class ProfileController {

    @GetMapping("/api/me")
    ProfileView me(@AuthenticationPrincipal(errorOnInvalidType = true)
                   OidcUser user) {
        Object rawTenant = user.getClaims().get("tenant_id");
        if (!(rawTenant instanceof String tenantId) || tenantId.isBlank()) {
            throw new ResponseStatusException(
                HttpStatus.FORBIDDEN, "Missing or invalid tenant_id");
        }
        return new ProfileView(
            user.getSubject(),
            user.getEmail(),
            user.getEmailVerified(),
            tenantId
        );
    }
}
```

Here the endpoint expects the caller to be logged in via OIDC and have a non-blank string `tenant_id`. If the claim is missing/invalid, the illustrative controller returns **403** via `ResponseStatusException` (requires importing `HttpStatus` and `ResponseStatusException`); this is a sample application policy, not an automatic rule of every OIDC client. The application's security configuration must have an appropriate filter chain and OAuth2 Login setup, for example:

```java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/me").authenticated()
            .anyRequest().permitAll())
        .oauth2Login(Customizer.withDefaults())
        .build();
}
```

When building a `@WebMvcTest(ProfileController.class)` or `@SpringBootTest` + `@AutoConfigureMockMvc` test class, load the appropriate security configuration and supply a test `ClientRegistrationRepository` if the `oauth2Login()` config requires it. The test methods below assume the test class already has `MockMvc mvc`, the controller, the filter chain, and static imports `get`, `oidcLogin`, `status`, and `jsonPath`.

```java
@Test
void profileReadsClaimsFromOidcPrincipal() throws Exception {
    mvc.perform(get("/api/me")
            .with(oidcLogin()
                .idToken(token -> token
                    .subject("fixture-sub-042")
                    .claim("email", "reader@example.test")
                    .claim("email_verified", true)
                    .claim("tenant_id", "tenant-a"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.subject").value("fixture-sub-042"))
        .andExpect(jsonPath("$.email").value("reader@example.test"))
        .andExpect(jsonPath("$.emailVerified").value(true))
        .andExpect(jsonPath("$.tenantId").value("tenant-a"));
}
```

`oidcLogin()` belongs to `SecurityMockMvcRequestPostProcessors`. It constructs a mock OIDC principal along with the parts needed for a logged-in state so the controller receives an `OidcUser` of the right type. **It does not perform an OIDC login over the network**, does not hit UserInfo/Token endpoints, and does not verify the ID token signature.

A common anti-pattern:

```java
@Test
@WithMockUser(username = "fixture-sub-042", roles = "USER")
void profileShouldUseOidcClaims_butThisIsIncorrect() throws Exception {
    mvc.perform(get("/api/me"))
        .andExpect(status().isOk()); // No OidcUser; this expectation is wrong.
}
```

In the example above, setting `username` equal to `sub` does not give the principal an ID token. With `errorOnInvalidType = true`, the request will typically fail during argument resolution. Without that flag, `OidcUser` may be `null`. Do not force the test green by stripping principal/claim checks out of the controller.

### Testing Missing or Wrong-Typed Claims

Do not stop at a single "happy path" case. If application logic requires `tenant_id`, add missing or wrong-typed data and assert the expected behavior:

```java
@Test
void missingTenantClaimIsVisibleToPolicy() throws Exception {
    mvc.perform(get("/api/me")
            .with(oidcLogin().idToken(token -> token
                .subject("fixture-sub-042")
                .claim("email", "reader@example.test"))))
        .andExpect(status().isForbidden());
}
```

This test proves the **illustrative controller's policy**: missing `tenant_id` leads to 403 rather than returning a profile for an undetermined tenant. Another application might define 400 or a custom error mapping; assertions must follow the application's **business contract**. Never treat a missing tenant returning status 200 as safe by default.

If a claim holds a number or object and code casts `(String)`, throwing `ClassCastException` is also not a clear security policy. Validate types and values before using claims as lookup keys, tenant decisions, or access checks.

## 4. When Both ID Token and UserInfo Are Needed

Some claims appear in the ID token while others are provided only via UserInfo. Application code may call `OidcUser.getUserInfo()` to fetch supplemental data:

```java
@GetMapping("/api/display-name")
String displayName(@AuthenticationPrincipal OidcUser user) {
    OidcUserInfo userInfo = user.getUserInfo();
    if (userInfo == null) {
        return user.getSubject();
    }
    String nickname = userInfo.getPreferredUsername();
    return nickname != null ? nickname : user.getSubject();
}
```

With `oidcLogin()`, you can supply a UserInfo fixture when supported by your `spring-security-test` version:

```java
mvc.perform(get("/api/display-name")
        .with(oidcLogin()
            .idToken(token -> token.subject("fixture-sub-042"))
            .userInfoToken(info -> info
                .claim("sub", "fixture-sub-042")
                .claim("preferred_username", "fixture-nickname"))))
    .andExpect(status().isOk())
    .andExpect(content().string("fixture-nickname"));
```

If you want exact control over the principal type or claim combination, you can construct an `OidcUser` manually and pass it to `oidcLogin().oidcUser(customUser)`:

```java
Instant issuedAt = Instant.parse("2026-01-01T00:00:00Z");
Instant expiresAt = issuedAt.plusSeconds(3600);

OidcIdToken idToken = new OidcIdToken(
    "synthetic-id-token-for-tests",
    issuedAt,
    expiresAt,
    Map.of(
        "iss", "https://issuer.test.invalid",
        "sub", "fixture-sub-042",
        "aud", List.of("fixture-client"),
        "email", "reader@example.test"));

OidcUserInfo userInfo = new OidcUserInfo(Map.of(
    "sub", "fixture-sub-042",
    "preferred_username", "fixture-nickname"));

OidcUser customUser = new DefaultOidcUser(
    List.of(new SimpleGrantedAuthority("ROLE_READER")),
    idToken,
    userInfo,
    "sub");

mvc.perform(get("/api/display-name")
        .with(oidcLogin().oidcUser(customUser)))
    .andExpect(status().isOk())
    .andExpect(content().string("fixture-nickname"));
```

The snippet above is a fixture inside a test class using Java's `Instant`, `Map`, and `List`, plus `OidcIdToken`, `OidcUserInfo`, and `DefaultOidcUser` from Spring Security OAuth2 Core. `synthetic-id-token-for-tests` is just an in-memory string, **not a validly signed ID token to send to a provider**. Once you use `customUser`, all authorities, ID token, and UserInfo must be fully built by the fixture for the policy under test.

## 5. Access Permissions and Claims Are Two Separate Checks

An `OidcUser` with `email_verified: true` is not necessarily allowed to view admin invoices. And a principal with `ROLE_ADMIN` does not necessarily belong to the right tenant. Separate clearly:

1. **Authentication:** Does the request have a valid identity in `SecurityContext`?
2. **Authorization:** Do the authorities or endpoint permission policies match?
3. **Claim-dependent business rules:** Are `sub`, tenant, email verification, or profile attributes valid, sufficient, and permitted for the requested action?

Example `SecurityFilterChain` rule requiring `ROLE_ADMIN` for `/api/admin/audit`:

```java
@Test
void oidcUserWithoutAdminRoleGets403() throws Exception {
    mvc.perform(get("/api/admin/audit")
            .with(oidcLogin().authorities(
                new SimpleGrantedAuthority("ROLE_READER"))))
        .andExpect(status().isForbidden());
}

@Test
void oidcUserWithAdminRoleCanProceed() throws Exception {
    mvc.perform(get("/api/admin/audit")
            .with(oidcLogin().authorities(
                new SimpleGrantedAuthority("ROLE_ADMIN"))))
        .andExpect(status().isOk());
}
```

For both tests to be accurate, the security config must have the `hasRole("ADMIN")` rule and the endpoint must be declared. Depending on policy, an anonymous request may lead to a **302 redirect to the login page** (browser OAuth2 Login), rather than the 401 common in HTTP Basic/Bearer APIs. Do not hardcode 401 expectations for every OAuth2 client endpoint. For an authenticated user lacking permissions, 403 is the typical expectation.

**Note especially:** `.authorities(...)` in `oidcLogin()` attaches authorities **directly** to the mock principal. It does not prove the application properly converts `groups` or `roles` claims from the IdP into `GrantedAuthority`. If the system has a custom `OidcUserService`, `GrantedAuthoritiesMapper`, or converter, write separate unit tests for the mapping logic and integration tests through the appropriate flow. Do not write a `ROLE_ADMIN` fixture and claim you tested the claim-to-role mapping algorithm.

## 6. Reactive: Using `mockOidcLogin()` with WebTestClient

In a WebFlux application, an equivalent OIDC principal is needed so controllers can accept `OidcUser` or read the principal from the reactive security context. `spring-security-test` provides `SecurityMockServerConfigurers.mockOidcLogin()` for `WebTestClient`:

```java
@Test
void reactiveProfileReadsOidcClaims() {
    webTestClient.mutateWith(mockOidcLogin()
            .idToken(token -> token
                .subject("fixture-reactive-sub")
                .claim("email", "reactive@example.test")
                .claim("email_verified", true)
                .claim("tenant_id", "tenant-reactive")))
        .get().uri("/api/me")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.subject").isEqualTo("fixture-reactive-sub")
        .jsonPath("$.tenantId").isEqualTo("tenant-reactive");
}
```

This snippet assumes a WebFlux controller with the same JSON contract as section 3, and that `webTestClient` is bound to an application context having a `SecurityWebFilterChain` and Spring Security integration configured. If building the client manually from the context, apply `WebTestClient.bindToApplicationContext(context).apply(springSecurity()).build()` so the filter chain participates in requests. Use `mockOidcLogin()` for **OAuth2/OIDC Login**; use `mockJwt()` for an **OAuth2 Resource Server** needing bearer JWT authentication.

At the reactive service layer, the principal can typically be retrieved from `ReactiveSecurityContextHolder` or passed into handlers by Spring Security/WebFlux. When you need to verify an `OidcUser` with claims, `mockOidcLogin()` ensures the principal has the right shape; `mockUser()` or `@WithMockUser` only creates a standard username/authorities identity.

### Missing-Claim Cases in Reactive

Also test missing `tenant_id`, `email_verified=false`, or a `sub` belonging to a different tenant than the resource owner. Especially in multi-tenant APIs, test both directions: matching principal/tenant allowed, and different principal/tenant denied. If policy is enforced via method security (`@PreAuthorize`), tests must enable the corresponding reactive method security and ensure calls go through the security proxy; otherwise, status 200 may only reflect that the controller runs, without proving permissions were checked.

## 7. `SecurityContext` and How to Assert the Principal in Tests

A common misstep is checking `SecurityContextHolder.getContext()` **after** `mvc.perform(...)` finishes and expecting the OAuth2 principal to still be there. The filter chain may clear the context after the request; its post-request state does not necessarily reflect the principal visible **inside the request**. More reliable approaches:

- Assert values returned by the controller based on `@AuthenticationPrincipal OidcUser`, as in the JSON test in section 3.
- For services depending on `Authentication`, mock/spy the service in tests and verify the right principal was passed during request handling.
- For pure Java controller/service unit tests, construct `DefaultOidcUser` and pass it directly; there is no need for an HTTP test if the goal is only claim processing.
- For method security, invoke through the proxy with `@EnableMethodSecurity` or `@EnableReactiveMethodSecurity` active so permissions are genuinely checked.

If many tests need the same principal, you can build a custom annotation using `@WithSecurityContext` and `WithSecurityContextFactory` instead of misusing `@WithMockUser`:

```java
@Retention(RetentionPolicy.RUNTIME)
@WithSecurityContext(factory = WithFixtureOidcUserFactory.class)
@interface WithFixtureOidcUser {
    String subject() default "fixture-sub-042";
}

final class WithFixtureOidcUserFactory
        implements WithSecurityContextFactory<WithFixtureOidcUser> {

    @Override
    public SecurityContext createSecurityContext(WithFixtureOidcUser config) {
        Instant now = Instant.parse("2026-01-01T00:00:00Z");
        OidcIdToken idToken = new OidcIdToken(
            "fixture-id-token", now, now.plusSeconds(3600),
            Map.of(
                "iss", "https://issuer.test.invalid",
                "sub", config.subject(),
                "aud", List.of("fixture-client"),
                "email", "reader@example.test"));

        OidcUser oidcUser = new DefaultOidcUser(
            List.of(new SimpleGrantedAuthority("ROLE_READER")),
            idToken,
            "sub");

        Authentication authentication = new OAuth2AuthenticationToken(
            oidcUser,
            oidcUser.getAuthorities(),
            "fixture-client");

        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        return context;
    }
}
```

Then tests can use `@WithFixtureOidcUser(subject = "fixture-sub-017")`. This illustrates the pattern for a **Spring Security test suite with the appropriate listener**; package/imports and visibility of the annotation/factory should be organized to match your project. The factory must ensure the fixture carries the claims and authorities each test actually needs; this annotation **does not automatically fetch UserInfo or run the Authorization Code flow**.

In HTTP tests, per-request `oidcLogin()`/`mockOidcLogin()` is usually shorter and easier to read. A custom factory helps when repeating the same set of claims across many test methods or when parameterizing fixture data via annotations.

## 8. Do Not Use OIDC Mocks to Prove the Entire Real Login Process

`oidcLogin()` and `mockOidcLogin()` test code when the user is **already authenticated** with a mock OIDC principal. They intentionally skip several critical steps of a real OIDC login flow:

```mermaid
flowchart TD
    A[Unauthenticated browser] --> B[Go to authorization endpoint]
    B --> C[Authorization server authenticates user]
    C --> D[Callback with authorization code and state]
    D --> E[App exchanges code for tokens]
    E --> F[Verify ID token: signature, iss, aud, exp, nonce]
    F --> G[Read UserInfo if configured]
    G --> H[Convert claims into OidcUser and authorities]
    H --> I[App reads claims/checks permissions]
```

Mock OIDC principals primarily verify part **I**, and in some tests verify logic invoked directly once a principal exists. `state`, PKCE, callbacks, token exchange, signature validation, issuer/audience/nonce checks, and provider principal mapping **are not guaranteed** by `.with(oidcLogin())` alone.

To verify those steps, use integration tests with a **stub OIDC provider** or a dedicated test sandbox. Configure `ClientRegistration`, authorization endpoint, token endpoint, JWK Set URI, and UserInfo endpoint in an isolated environment. Never use client secrets, ID tokens, access tokens, or login sessions taken from live production/staging deployments. Sign tokens with test keys when signature verification is needed; never feed the mock principal's `fixture-id-token` string into a real decoder expecting it to be a valid JWT.

### Distinguishing `oauth2Login()` and `oidcLogin()`

`oauth2Login()` is sufficient for applications needing only `OAuth2User.getAttributes()` from standard OAuth2 Login. When the controller truly needs `OidcUser.getIdToken()`, `getUserInfo()`, or standard OIDC claim getters, **choose `oidcLogin()`**. Do not merely add a `sub` key to `OAuth2User` and treat it as becoming an OIDC principal automatically.

## 9. Required Test Matrix

| Scenario | Appropriate Fixture | What Must Be Asserted |
| --- | --- | --- |
| Endpoint requiring only a regular user role | `@WithMockUser(roles = "USER")` | Basic access rules; no conclusions about OIDC claims |
| Endpoint reading subject from ID token | MockMvc `oidcLogin().idToken(...)` | Right `OidcUser` type; `sub` read accurately |
| Endpoint using email and `email_verified` | `oidcLogin()`/`mockOidcLogin()` with explicit claims | Branching for verified, unverified, or missing email per policy |
| Endpoint using `preferred_username` from UserInfo | `oidcLogin().userInfoToken(...)` or custom `OidcUser` | UserInfo read properly when present; fallback or error per contract when absent |
| Endpoint requiring role/authority | `oidcLogin().authorities(...)` | 403 when lacking authority, 2xx when authorized; no conclusions about claim-to-role mapper |
| Multi-tenant application | `OidcUser` with `tenant_id` and fixture resource in another tenant | No cross-tenant access per policy |
| WebFlux handler reading OIDC principal | `mockOidcLogin()` | Claims present in reactive request with right types |
| OAuth2/OIDC callback, state, nonce, signature flow | Stub provider and test-configured OAuth2 client | Test exercises the real flow under verification, not post-processor substitutes |
| Resource server API accepting bearer JWT | `jwt()`/`mockJwt()` to check roles, or test-signed JWT with real decoder | Follows `JwtAuthenticationToken` model; not confused with OAuth2/OIDC Login session |

A solid test suite includes both **allowed** and **denied** scenarios. If every test only checks 200, missing security filters or broken policies can still leave all tests green. With MockMvc, ensure the filter chain is applied (for example `@AutoConfigureMockMvc` with filters enabled or explicit `.apply(springSecurity())`); with WebTestClient, attach the corresponding Spring Security configurer.

## 10. Practice Exercise: Fixing a Test Suite Using the Wrong Principal

Given an application with two endpoints: `GET /api/me` returns `sub`, `email`, `email_verified`, and `tenant_id` from `OidcUser`; `GET /api/admin/audit` permits only `ROLE_ADMIN` and requires the user to belong to an allowed tenant. Write both Servlet and Reactive test suites accordingly.

1. Start from a `@WithMockUser(username = "fixture-user")` test calling `/api/me`. Identify the `Authentication` and principal types created by the annotation; explain why it cannot serve as evidence for OIDC claim tests.
2. Replace the `/api/me` fixture with `oidcLogin().idToken(...)` in MockMvc and `mockOidcLogin().idToken(...)` in WebTestClient. Assert all four JSON fields, including `sub` and `email_verified`.
3. Add cases where `tenant_id` is missing, wrong-typed, or belongs to a disallowed tenant. Enforce an explicit policy in the controller/service and assert responses per the defined contract.
4. Test `/api/admin/audit` with authorities lacking `ROLE_ADMIN` and then with `ROLE_ADMIN`; assert 403 and 2xx. If authorities are mapped from IdP claims, test the mapping algorithm separately.
5. Test an endpoint requiring `getUserInfo()` with and without a UserInfo fixture. Prove the application has a fallback or contract-compliant error without an unexpected `NullPointerException`.
6. Add a separate integration test with a stub OIDC provider if you want to verify callback, state/nonce, UserInfo retrieval, or token signatures. Verify the test uses test-only credentials and tokens, with no real deployment environment secrets.

### Completion Criteria

- OIDC tests genuinely create and use `OidcUser`, rather than merely setting a username matching `sub` in `@WithMockUser`.
- Each claim is asserted accurately for both **value and type**; missing/invalid claims are handled per intentional policy.
- The test suite separates reading claims from checking roles/authorities; at least one denial case is included.
- Both MockMvc and WebTestClient actually pass through the security configuration under test.
- Learners can explain the limits of `oidcLogin()`/`mockOidcLogin()` and use a stub provider specifically when verifying the OIDC flow itself.

## Key Takeaways

`@WithMockUser` is the right tool when you only need to test Spring Security users/roles; it is **not a way to create `OidcUser`**. When the application needs OIDC claims, ID tokens, or UserInfo, use `oidcLogin()` with MockMvc, `mockOidcLogin()` with WebTestClient, or an equivalent `DefaultOidcUser`/`@WithSecurityContext` fixture. Verify claims, authorities, and denial scenarios, and remember that mock principals do not replace verifying the Authorization Code flow, ID tokens, and identity provider configuration in integration tests.
