# Choosing the Exact Principal Type Produced by the Real Authentication Mechanism

In the **Specialized Mechanisms** chapter of the **SPRING_SECURITY_TESTING** module, a common cause of "false-green" security tests is **creating the wrong principal type**. For example, the application reads claims from a `Jwt`, yet the test uses `@WithMockUser`; or the controller requires an `OidcUser`, yet the test only supplies an ordinary `OAuth2User`. Both objects may share the same username and authorities, yet **they do not represent the same authentication mechanism**.

The lesson goal is to choose the exact `Authentication`, principal, attributes/claims, and authorities for both **Servlet/MockMvc** and **Reactive/WebTestClient**, while distinguishing *post-authentication behavior* tests from *real authentication process* tests. This is the foundation for verifying HTTP 200/401/403, `SecurityContext`, JWT, opaque tokens, OAuth2/OIDC Login, and mechanisms such as X.509, SAML2, or API keys without using real accounts or tokens.

## 1. Why Does an Identical `username` Not Mean the Same Principal?

Spring Security stores caller information in `SecurityContext`, typically via `Authentication`. An `Authentication` contains:

- **Principal:** represents the authenticated identity, and may be a `UserDetails`, `Jwt`, `OAuth2AuthenticatedPrincipal`, `OAuth2User`, `OidcUser`, a custom object, or even a string.
- **Authorities:** `GrantedAuthority` instances used by `hasAuthority`, `hasRole`, method security expressions, or other authorization logic.
- **Credentials/details:** mechanism-dependent metadata; never log or print raw credentials or tokens into logs/test reports.
- **Authenticated flag:** indicates the state of the authentication object; it does not prove that a test with a mocked principal verified passwords, JWT signatures, or token introspection.

```mermaid
flowchart TD
    R[HTTP request] --> A[Security filter chain]
    A --> M{Authentication mechanism}
    M --> U[Form / Basic: UserDetails]
    M --> J[Bearer JWT: Jwt]
    M --> O[Opaque bearer: OAuth2AuthenticatedPrincipal]
    M --> L[OAuth2 Login: OAuth2User]
    M --> I[OIDC Login: OidcUser]
    M --> S[SAML2 / X.509 / custom principal]
    U --> C[SecurityContext holding Authentication]
    J --> C
    O --> C
    L --> C
    I --> C
    S --> C
    C --> H[Controller / method security]
```

What you **must not do** is replace every branch above with `@WithMockUser(username = "alice")` and conclude that all authentication flows work. That annotation creates a mocked `UserDetails` suited for testing username/role checks, but it never builds an ID token, JWT claims, UserInfo, or opaque introspection metadata.

## 2. Reference Table: Mechanism, Authentication, and Principal

| Active mechanism | Typical `Authentication` | Typical real principal | Data the app may need |
| --- | --- | --- | --- |
| Username/password via form login or HTTP Basic | `UsernamePasswordAuthenticationToken` | `UserDetails`, usually `User` | `getUsername()`, authorities |
| Bearer JWT resource server | `JwtAuthenticationToken` | `Jwt` | `sub`, `iss`, `aud`, `scope`, custom claims |
| Opaque bearer token resource server | `BearerTokenAuthentication` | `OAuth2AuthenticatedPrincipal` | Attributes from introspection such as `sub`, `client_id`, `scope`, `tenant_id` |
| OAuth2 Login (non-OIDC) | `OAuth2AuthenticationToken` | `OAuth2User` | `getAttributes()`, `getName()` |
| OpenID Connect Login | `OAuth2AuthenticationToken` | `OidcUser` | `getIdToken()`, `getUserInfo()`, `getClaims()`, `getSubject()` |
| SAML2 Login | `Saml2Authentication` | `Saml2AuthenticatedPrincipal` in standard setups | NameID, processed attributes/assertions |
| X.509 or pre-authentication | Potentially `PreAuthenticatedAuthenticationToken` | Name string or `UserDetails`/custom principal, provider-dependent | Identity from verified certificate/trusted source |
| Custom API key/filter | Application-defined, potentially extending `AbstractAuthenticationToken` | Dedicated custom principal | Client ID, tenant, capabilities, verified attributes |

These are **common patterns**, not an immutable contract across every project. An `AuthenticationProvider`, `JwtAuthenticationConverter`, `OpaqueTokenIntrospector`, `OidcUserService`, or custom authentication filter can alter the principal. Always identify **the application's real beans and mechanisms** before picking a fixture.

### Distinguishing Principal, Authentication, and Authority

Three different questions require three kinds of assertions:

1. **Which authentication type is this?** For instance, `JwtAuthenticationToken` is not `OAuth2AuthenticationToken`.
2. **What data does the principal carry?** For instance, `Jwt.getClaimAsString("tenant_id")` differs from `OidcUser.getUserInfo()`.
3. **What is permitted?** For instance, `SCOPE_orders.read` lives in `Authentication.getAuthorities()`, and does not appear automatically just because the principal has a similarly named attribute.

A test can pass `hasAuthority("SCOPE_orders.read")` even if token `scope` mapping **never ran**, whenever the fixture attached the authority directly.

## 3. Choosing `UserDetails` When Production Code Uses Username/Password

With form login or HTTP Basic backed by `UserDetailsService`, a controller may expect `UserDetails`:

```java
@GetMapping("/account/me")
Map<String, String> me(@AuthenticationPrincipal UserDetails user) {
    return Map.of("username", user.getUsername());
}
```

In this case, `@WithMockUser` or `user(...)` in MockMvc is an appropriate fixture:

```java
@Test
void formLoginPrincipalCanReadUsername() throws Exception {
    mvc.perform(get("/account/me")
            .with(user("fixture-reader").roles("USER")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.username").value("fixture-reader"));
}

@Test
@WithMockUser(username = "fixture-admin", roles = "ADMIN")
void annotatedUserCanExerciseRolePolicy() throws Exception {
    mvc.perform(get("/account/admin"))
        .andExpect(status().isOk());
}
```

Both examples assume the controller and security chain are loaded and `/account/admin` requires `ROLE_ADMIN`. With `@WithMockUser`, Spring Security Test typically creates a `UsernamePasswordAuthenticationToken` with a `User` principal. If the application uses a custom `UserDetails` carrying special domain properties, build that exact custom principal or use `@WithUserDetails` with a test `UserDetailsService`.

`@WithUserDetails` loads the user from `UserDetailsService`, yet still **does not submit passwords over HTTP or verify a password encoder**. To test real HTTP Basic/form authentication, submit fixture credentials through the app's login mechanism and test both wrong and right passwords. The name `fixture-admin` does not mean that account exists on deployed systems.

**Never use** `@WithMockUser` for endpoints that require reading `Jwt`, `OidcUser`, or `OAuth2AuthenticatedPrincipal`: a matching username does not fix the wrong principal type.

## 4. Bearer JWT: The Principal Is `Jwt`, Not `UserDetails`

In an OAuth2 Resource Server using JWT, Spring Security typically creates a `JwtAuthenticationToken` whose principal is a `Jwt` object. The controller reads claims using the `Jwt` API:

```java
record IdentityView(String subject, String tenant) {}

@GetMapping("/api/jwt/me")
IdentityView jwtIdentity(
        @AuthenticationPrincipal(errorOnInvalidType = true) Jwt jwt) {
    Object value = jwt.getClaim("tenant_id");
    if (!(value instanceof String tenant) || tenant.isBlank()) {
        throw new ResponseStatusException(
            HttpStatus.FORBIDDEN, "Invalid tenant claim");
    }
    return new IdentityView(jwt.getSubject(), tenant);
}
```

To test **HTTP logic after JWT authentication**, use `jwt()` from `SecurityMockMvcRequestPostProcessors`:

```java
@Test
void jwtClaimsReachTheController() throws Exception {
    mvc.perform(get("/api/jwt/me")
            .with(jwt().jwt(token -> token
                .subject("fixture-sub-501")
                .claim("tenant_id", "tenant-a"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_profile.read"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.subject").value("fixture-sub-501"))
        .andExpect(jsonPath("$.tenant").value("tenant-a"));
}
```

This example assumes the route sits in the JWT resource server security chain with matching rules. If the route requires `SCOPE_profile.read`, a test with the same principal but `.authorities(new SimpleGrantedAuthority("SCOPE_other.read"))` must return 403; a route missing bearer authentication must be rejected per the configured entry point, typically 401.

### Wrong Type Against the Same Endpoint

```java
@Test
@WithMockUser(username = "fixture-sub-501")
void thisDoesNotConstructJwtPrincipal() throws Exception {
    // Calling a controller requiring Jwt does not become a valid JWT test
    // merely because the username matches the sub claim.
    mvc.perform(get("/api/jwt/me"));
}
```

The snippet above is an **anti-pattern example**, intentionally omitting a fixed HTTP assertion: when `@AuthenticationPrincipal` receives an incompatible type, the framework may inject `null` by default or throw an error if `errorOnInvalidType = true`; the exception handler decides the final response. What needs fixing is the **fixture**, rather than asserting 200 for the wrong principal type.

`jwt()` also does not verify signatures or `exp`/`nbf`/issuer/audience. For that test group, send a Bearer header containing a **real JWT signed with a test private key**, letting `JwtDecoder` validate it with a test public key/issuer fixture. Never claim "expired JWTs are rejected" based on a mocked `Jwt` injected directly into the security context.

## 5. Opaque Bearer Token: Use `OAuth2AuthenticatedPrincipal` and Attributes

A resource server using opaque tokens typically receives a response from an introspection endpoint and builds a `BearerTokenAuthentication`. The principal is an `OAuth2AuthenticatedPrincipal`, exposing attributes:

```java
@GetMapping("/api/opaque/me")
IdentityView opaqueIdentity(
        @AuthenticationPrincipal(errorOnInvalidType = true)
        OAuth2AuthenticatedPrincipal principal) {
    Object subject = principal.getAttribute("sub");
    Object tenant = principal.getAttribute("tenant_id");
    if (!(subject instanceof String sub) || sub.isBlank()
            || !(tenant instanceof String tenantId) || tenantId.isBlank()) {
        throw new ResponseStatusException(
            HttpStatus.FORBIDDEN, "Missing opaque token attributes");
    }
    return new IdentityView(sub, tenantId);
}
```

MockMvc provides `opaqueToken()` to construct an authenticated opaque principal state:

```java
@Test
void opaquePrincipalSuppliesAttributes() throws Exception {
    mvc.perform(get("/api/opaque/me")
            .with(opaqueToken()
                .attributes(attrs -> {
                    attrs.put("sub", "fixture-opaque-201");
                    attrs.put("tenant_id", "tenant-b");
                })
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_profile.read"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.subject").value("fixture-opaque-201"))
        .andExpect(jsonPath("$.tenant").value("tenant-b"));
}
```

These attributes are **mocked data**. In a real deployment, Spring Security should trust the principal only after introspection confirms the token is active. Using `opaqueToken()`/WebFlux `mockOpaqueToken()` **bypasses** HTTP introspection; it cannot test `active: false`, revoked tokens, timeouts, or authorization server HTTP 5xx errors.

**Attributes differ from authorities:** a map containing `scope=profile.read` does not mean `Authentication` holds `SCOPE_profile.read`. Calling `.authorities(...)` configures permissions directly without testing scope conversion inside the introspector. Write dedicated tests for `OpaqueTokenIntrospector` or `ReactiveOpaqueTokenIntrospector` with HTTP stubs when authority mapping is the target.

## 6. OAuth2 Login and OIDC Login: Two Non-Interchangeable Principals

A **browser-based OAuth2 client login** app differs from a resource server accepting Bearer tokens. An OAuth2-authenticated user typically receives `OAuth2AuthenticationToken`, yet the principal depends on the mechanism:

- **Plain OAuth2 Login:** `OAuth2User`, usually `DefaultOAuth2User`. Uses `getAttributes()`.
- **OIDC Login:** `OidcUser`, usually `DefaultOidcUser`, offering `getIdToken()`, `getUserInfo()`, `getClaims()`, `getSubject()`.

Two typical controllers:

```java
@GetMapping("/ui/oauth2/profile")
Map<String, Object> oauthProfile(
        @AuthenticationPrincipal OAuth2User user) {
    return Map.of("name", user.getName());
}

@GetMapping("/ui/oidc/profile")
Map<String, Object> oidcProfile(
        @AuthenticationPrincipal(errorOnInvalidType = true) OidcUser user) {
    return Map.of(
        "subject", user.getSubject(),
        "issuer", user.getIdToken().getClaimAsString("iss"));
}
```

`OidcUser` extends `OAuth2User`, so code expecting `OAuth2User` can accept an OIDC principal. **The reverse is false**: an ordinary `DefaultOAuth2User` has no ID token and cannot satisfy methods expecting `OidcUser`.

### MockMvc: Picking the Right Post-Processor

```java
// Standard OAuth2 Login:
mvc.perform(get("/ui/oauth2/profile")
        .with(oauth2Login()))
    .andExpect(status().isOk());

// OIDC Login when the controller needs an ID token:
mvc.perform(get("/ui/oidc/profile")
        .with(oidcLogin().idToken(id -> id
            .claim("iss", "https://issuer.test.invalid")
            .claim("sub", "fixture-oidc-sub"))))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.subject").value("fixture-oidc-sub"));
```

These are **post-login** integration examples; the right OAuth2/OIDC Login security chain and registration fixtures must be loaded in the context. `oidcLogin()` never calls a real authorization endpoint, token endpoint, JWKS, or UserInfo endpoint. It intentionally skips validating `state`, `nonce`, `iss`, `aud`, and ID token signatures. To verify those steps, stub an OIDC Provider and execute a real Authorization Code callback with test signing keys.

**An ID token is not an access token:** `JwtAuthenticationToken` from a bearer resource server does not become an `OidcUser` even if the JWT contains `sub` and `email` claims. Never use `jwt()` in place of `oidcLogin()` for controllers relying on `OidcUser.getIdToken()`.

### UserInfo May Be Absent

Not every OIDC session supplies `OidcUserInfo`. If code calls `user.getUserInfo().getPreferredUsername()` without a `null` check, a test with only an ID token can catch that bug. Maintain at least two fixtures—with UserInfo and without UserInfo—to confirm fallback or error behavior per contract. A `@WithMockUser` test cannot verify this branch at all.

## 7. SAML2, X.509, and Custom Filters: Never Guess the Principal Type

Specialized mechanisms should not be forced into the same principal class:

**SAML2 Login:** Once the SAML assertion is verified and mapped, the application may receive a `Saml2Authentication` holding a `Saml2AuthenticatedPrincipal`. If a service expects NameID or SAML attributes, use an accurate SAML fixture. A `@WithMockUser(username = "name-id")` only checks role/username, never XML signatures, audience, issuer, timestamps, or replay protection on the SAML assertion.

**X.509/mTLS:** In pre-authentication, the name extracted from a certificate may enter a `PreAuthenticatedAuthenticationToken`, which the provider maps into `UserDetails` or a custom principal. The final type depends on `AuthenticationUserDetailsService` and provider configuration; do not assume the principal is always `X509Certificate`. To test a filter extracting subjects from certificates, provide a **certificate fixture** and run the real filter; using a mock user does not prove a TLS peer certificate was verified.

**API key / custom mechanism:** A filter may create `ApiClientAuthentication` and `ApiClientPrincipal`, for example:

```java
record ApiClientPrincipal(String clientId, String tenantId) {}

final class ApiClientAuthentication extends AbstractAuthenticationToken {
    private final ApiClientPrincipal principal;

    ApiClientAuthentication(ApiClientPrincipal principal,
                            Collection<? extends GrantedAuthority> authorities) {
        super(authorities);
        this.principal = principal;
        super.setAuthenticated(true);
    }

    @Override
    public ApiClientPrincipal getPrincipal() {
        return principal;
    }

    @Override
    public Object getCredentials() {
        return null;
    }
}
```

This is an **illustrative type for tests**, not a complete API key authentication implementation. Only trusted verification code—after validating the key/secret—may construct a token with `authenticated=true`; never let clients declare permissions/tenants via unverified headers. With custom tokens, avoid storing raw API keys in `credentials` or logs.

When a controller expects `ApiClientPrincipal`, write fixtures with that **exact custom object**, paired with integration tests sending real `X-Api-Key` fixtures to prove the filter/provider creates the right authentication type. `@WithMockUser` cannot replace this test.

## 8. `@AuthenticationPrincipal`: Nulls, Type Mismatches, and Explicit Failure Reporting

Spring MVC/WebFlux supports `@AuthenticationPrincipal` to resolve the principal from `Authentication`. When the parameter type is incompatible:

- By default, the resolver may return **`null`** instead of coercing the principal type.
- With `@AuthenticationPrincipal(errorOnInvalidType = true)`, the resolver throws a type error (typically `ClassCastException`) to surface mismatched fixtures or code expectations.
- Throwing an error does not automatically yield HTTP 401/403; the response depends on your exception handler and whether the request traversed the filters.

A clearer example in a controller requiring JWT:

```java
@GetMapping("/api/jwt/subject")
String subject(
        @AuthenticationPrincipal(errorOnInvalidType = true) Jwt jwt) {
    return jwt.getSubject();
}
```

Tests for this route should use `jwt()` on MockMvc or `mockJwt()` on WebTestClient, **never** `@WithMockUser`. When a project genuinely supports multiple authentication mechanisms on the same endpoint, do not force every principal into one class: read `Authentication` and perform **type-safe mapping** through a dedicated adapter layer.

```java
record CallerIdentity(String subject, String tenantId) {}

CallerIdentity mapCaller(Authentication authentication) {
    Object principal = authentication.getPrincipal();

    if (principal instanceof Jwt jwt) {
        return new CallerIdentity(jwt.getSubject(),
            jwt.getClaimAsString("tenant_id"));
    }
    if (principal instanceof OidcUser oidc) {
        Object tenant = oidc.getClaims().get("tenant_id");
        return new CallerIdentity(oidc.getSubject(),
            tenant instanceof String value ? value : null);
    }
    if (principal instanceof OAuth2AuthenticatedPrincipal opaque) {
        return new CallerIdentity(opaque.getAttribute("sub"),
            opaque.getAttribute("tenant_id"));
    }

    throw new AccessDeniedException("Unsupported authentication principal");
}
```

The snippet above is an **adapter skeleton**, not a complete policy: verify `subject`/`tenantId` have the right types, are non-blank, come from a trusted issuer, match valid tenant names, and carry matching permissions. If a project **only** permits JWT, requiring `Jwt` explicitly is simpler and safer than accepting arbitrary principals.

**Never treat `name` as a global identifier.** `Authentication.getName()` may originate from a username, JWT `sub`, OAuth2 `nameAttributeKey`, or SAML NameID. Across multiple issuers/tenants, establish identity provenance and uniqueness scope by contract; never merge two users merely because their `getName()` strings match.

## 9. Observing the Principal in the Right Place Inside `SecurityContext`

To see which authentication type a request actually carries, inspect it **inside the security pipeline** rather than reading context at an arbitrary moment after the test:

```java
@GetMapping("/test-only/security-shape")
Map<String, String> securityShape(Authentication authentication) {
    return Map.of(
        "authenticationType", authentication.getClass().getSimpleName(),
        "principalType",
            authentication.getPrincipal().getClass().getSimpleName());
}
```

This endpoint suits **test fixtures only** and should never be exposed in production since it reveals security structure. On Servlet, `SecurityContextHolder` is bound to the request thread and may be cleared by filters after the response finishes. On WebFlux, the principal flows through **Reactor Context**, observable in services via `ReactiveSecurityContextHolder.getContext()`:

```java
Mono<String> principalClassName() {
    return ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .map(auth -> auth.getPrincipal().getClass().getSimpleName());
}
```

On WebFlux, **never** read `SecurityContextHolder.getContext()` from the JUnit thread and infer the reactive subscription's principal. When testing method security directly with `StepVerifier`, attach the right `Authentication` to the publisher:

```java
Mono<String> secured = service.readSensitiveValue()
    .contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(authentication));

StepVerifier.create(secured)
    .expectNext("expected-value")
    .verifyComplete();
```

This example assumes the service is a Spring bean with reactive method security enabled when testing `@PreAuthorize`. For HTTP, verify principals via actual controller outputs and missing-permission/anonymous cases, not solely a diagnostic endpoint.

## 10. MockMvc: Which Fixture Matches Each Controller?

| Controller expects | Suitable MockMvc post-processor | Do not substitute with |
| --- | --- | --- |
| `UserDetails`, username, and roles | `user(...)`, `@WithMockUser`, `@WithUserDetails` | A JWT with only `sub` |
| `Jwt` and JWT claims | `jwt()` | `@WithMockUser` |
| `OAuth2AuthenticatedPrincipal` from opaque bearer | `opaqueToken()` | `jwt()` or `oidcLogin()` |
| `OAuth2User` from OAuth2 Login | `oauth2Login()` | `opaqueToken()` |
| `OidcUser` and ID token | `oidcLogin()` | Plain `oauth2Login()` |
| Custom `ApiClientPrincipal` | Custom `Authentication` / custom `@WithSecurityContext` | Mock username with the same client ID |

Tests must verify both the **principal** and **permissions**. For a JWT route allowing only `SCOPE_profile.read`, test:

```java
@Test
void jwtWithoutScopeIsForbidden() throws Exception {
    mvc.perform(get("/api/jwt/me")
            .with(jwt().jwt(token -> token
                .subject("fixture-sub-501")
                .claim("tenant_id", "tenant-a"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_other.read"))))
        .andExpect(status().isForbidden());
}
```

For the 403 test to be meaningful, the security chain must require `SCOPE_profile.read` on that endpoint; if the route only enforces `authenticated()`, a JWT missing the scope is still allowed under that configuration. Assertions must reflect **actual rules**, never guessed rules.

For anonymous requests, a JWT/opaque resource server normally returns 401; browser-based OAuth2 Login usually redirects to a login page instead of returning 401. If your app defines a custom `AuthenticationEntryPoint` or `AccessDeniedHandler`, update expectations to match the defined policy.

## 11. WebTestClient: `mockJwt`, `mockOpaqueToken`, and `mockOidcLogin`

On **Reactive/WebFlux**, choose equivalent helpers starting from `SecurityMockServerConfigurers`:

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockJwt;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockOpaqueToken;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockOidcLogin;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;
```

Example for an endpoint expecting a JWT:

```java
webTestClient.mutateWith(mockJwt()
        .jwt(token -> token
            .subject("fixture-reactive-jwt")
            .claim("tenant_id", "tenant-reactive"))
        .authorities(new SimpleGrantedAuthority("SCOPE_profile.read")))
    .get().uri("/api/jwt/me")
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.subject").isEqualTo("fixture-reactive-jwt");
```

Example for an endpoint expecting an opaque principal:

```java
webTestClient.mutateWith(mockOpaqueToken()
        .attributes(attrs -> {
            attrs.put("sub", "fixture-reactive-opaque");
            attrs.put("tenant_id", "tenant-reactive");
        })
        .authorities(new SimpleGrantedAuthority("SCOPE_profile.read")))
    .get().uri("/api/opaque/me")
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.subject").isEqualTo("fixture-reactive-opaque");
```

Example of OIDC Login in a WebFlux client app:

```java
webTestClient.mutateWith(mockOidcLogin()
        .idToken(token -> token
            .subject("fixture-reactive-oidc")
            .claim("tenant_id", "tenant-reactive")))
    .get().uri("/ui/oidc/profile")
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.subject").isEqualTo("fixture-reactive-oidc");
```

These snippets **belong to their corresponding app configurations** (JWT resource server, opaque resource server, OAuth2/OIDC Login); no single default security setup accepts all mechanisms simultaneously. `WebTestClient` must bind to an application context with a `SecurityWebFilterChain` and apply `.apply(springSecurity())` when built manually, or target a server with proper security configured.

**Crucial note:** `WebTestClient.bindToServer()` sending HTTP to a real server cannot transmit JUnit-side `mockJwt()`, `mockOpaqueToken()`, or `mockOidcLogin()` into a server principal across a socket. In that mode, send Basic/Bearer token fixtures or cookies/sessions produced by a real test login flow.

## 12. Building Custom Test Principals Without Altering Production Authentication

When the app uses `ApiClientPrincipal`, create a small test factory so tests supply the exact authentication type:

```java
Authentication fixtureApiClient(
        String clientId, String tenantId, String authority) {
    ApiClientPrincipal principal =
        new ApiClientPrincipal(clientId, tenantId);

    return new ApiClientAuthentication(
        principal,
        List.of(new SimpleGrantedAuthority(authority)));
}
```

For pure service unit tests, pass the fixture authentication directly to methods taking `Authentication` or invoke through a properly scoped test `SecurityContext`. With Spring MVC and many test methods, build a `@WithSecurityContext(factory = ...)` annotation to inject the exact custom `Authentication`. In Reactive tests, attach the authentication via `ReactiveSecurityContextHolder.withAuthentication(...)` on the target publisher.

However, testing the **custom filter/provider** needs its own test suite: send requests carrying a fixture API key header, letting the filter verify test data, construct `ApiClientAuthentication`, and populate the security context. Never pre-populate the principal with a test annotation and claim the filter verified the API key.

A fixture factory should allow customizing **both principal and authorities**, while avoiding granting `ROLE_ADMIN` by default to every test. Doing so prevents insufficient-permission cases from ever exercising denials; include at least one case with a valid principal lacking sufficient authority.

## 13. When to Mock vs. When Real Authentication Is Needed?

| What must be proved | What to use | What must never be inferred from mocks alone |
| --- | --- | --- |
| Controller reads `Jwt.getSubject()`/tenant | `jwt()` or `mockJwt()` | JWT signature/expiry/issuer were verified |
| Resource server checks role/authority from mocked bearer principal | `jwt()`, `opaqueToken()`, Reactive equivalents | Decoder or introspection processed a real token |
| Controller reads `OidcUser.getIdToken()` | `oidcLogin()` or `mockOidcLogin()` | OIDC `state`, `nonce`, token exchange, signatures |
| Controller reads SAML2 attributes | Matching `Saml2Authentication` fixture | SAML signature, assertion validity, replay validation |
| API key filter creates the right principal | Real request through filter with fixture key | Header was verified when only setting principal in test |
| HTTP Basic wrong/right password | Request with credential fixture, test user store and encoder | Password encoder was tested by `@WithMockUser` |
| Expired/invalid-signature Bearer JWT | JWT signed with test key, sent via `Authorization: Bearer` through real decoder | 401 status via mocked `jwt()` |
| Opaque introspection timeout/`active:false` | HTTP introspection stub and real introspector | `opaqueToken()` checks server-to-server failures |

**Avoid mixing up two testing goals:** matching principal fixtures verify **post-authentication** logic; testing authentication mechanics must traverse the **real principal-creation path**. In HTTP client tests, never attach an authenticated post-processor to the exact request meant to test a decoder, introspector, X.509 filter, or API-key filter.

## 14. Negative-Case Matrix for Catching Wrong Principal Choices

| Scenario | Principal fixture | Behavior to observe |
| --- | --- | --- |
| JWT API, `Jwt` with valid `tenant_id` and sufficient scope | `jwt()` / `mockJwt()` | 200, returns expected subject/tenant |
| JWT API, `UserDetails` principal from `@WithMockUser` | Wrong type relative to contract | Never claim JWT test passed; verify type error via appropriate test |
| JWT API, insufficient scope | Valid `Jwt` type, wrong authority | 403 when endpoint requires scope |
| Opaque API, `OAuth2AuthenticatedPrincipal` with valid attributes | `opaqueToken()` / `mockOpaqueToken()` | 200 and matching body |
| Opaque API, missing/wrong-type attributes | Right opaque principal type, bad data | Rejected per claim policy, leaks no other tenant's data |
| OIDC endpoint, `OidcUser` with ID token | `oidcLogin()` / `mockOidcLogin()` | Reads `sub`/claims properly |
| OIDC endpoint, plain `DefaultOAuth2User` | Missing `OidcUser` | Test catches type mismatch; does not pretend ID token exists |
| Custom API-key principal lacking permission | Valid `ApiClientAuthentication` type, wrong authority | 403, protected business logic does not run |
| Anonymous request to bearer API | No authentication | Typically 401, no mocked principal |

When app code checks **tenant**, include at least two identities sharing the same scope across different tenants; holding `SCOPE_orders.read` never grants access to another tenant's resources. If policy lives in method security (`@PreAuthorize`), ensure tests enable the interceptor and call the bean through its proxy—never `new Service()` or self-invocation.

## 15. Practice Exercise: Replacing Wrong Username Fixtures with Mechanism-Accurate Principals

Given three APIs in three separate security configurations: `GET /api/jwt/me` (JWT resource server), `GET /api/opaque/me` (opaque bearer), and `GET /ui/oidc/profile` (OIDC client login). Add one custom API accepting an API key with `ApiClientPrincipal`.

1. **Identify real types:** list the `Authentication`, principal, and attributes/claims each endpoint reads. Explain why all four endpoints cannot share `@WithMockUser` as a substitute.
2. **JWT/Servlet:** use MockMvc `jwt()` with `sub`, `tenant_id`, and `SCOPE_profile.read`. Assert status 200 and accurate subject/tenant. Change authority to test 403 and test missing tenant per policy.
3. **Opaque/Servlet:** use `opaqueToken()` adding `sub` and `tenant_id` to attributes. Assert type-safe data extraction; test missing attributes and missing authority.
4. **OIDC/Servlet:** use `oidcLogin().idToken(...)` so the controller receives `OidcUser`. Contrast with `oauth2Login()` and show what breaks when real code calls `getIdToken()` or `getUserInfo()`.
5. **Reactive:** repeat the JWT, opaque, and OIDC suites using `mockJwt()`, `mockOpaqueToken()`, and `mockOidcLogin()`. Enable `springSecurity()` on a `WebTestClient` bound to the application context and test anonymous/unauthorized/authorized cases.
6. **Custom principal:** build an `ApiClientAuthentication` fixture and verify the controller reads client ID/tenant. Write integration tests sending a real API key fixture to prove the filter/provider constructs the right principal.
7. **Mock boundaries:** write one test with a test-key-signed JWT hitting a real decoder, one test for introspection `active:false` via stub, or one OIDC callback test via provider stub. Explain why the mocked-principal tests above did not cover these steps.
8. **Data hygiene:** never use deployment keys, tokens, certificates, session cookies, or secrets. Never print raw credentials in logs or CI artifacts.

### Completion Criteria

- Every test selects a principal of the **exact type produced by the deployed mechanism**, rather than matching only username or authorities.
- Distinguishes `Authentication`, principal, attributes/claims, and `GrantedAuthority`.
- Controllers/services read data with type checks, rejecting missing claims and cross-tenant access.
- On Servlet and Reactive stacks, the real security filter chain runs for both allowed and denied cases.
- Never treats `jwt()`, `opaqueToken()`, or `oidcLogin()` as proof that signatures, issuers, introspection, or login callbacks were verified.
- Tests use isolated fixtures and leak no authentication secrets.

## Key Takeaways

**The principal type is part of the authentication contract.** `@WithMockUser` fits ordinary username/role checks, yet cannot replace `Jwt`, `OAuth2AuthenticatedPrincipal`, `OidcUser`, `Saml2AuthenticatedPrincipal`, or custom principals when application code relies on mechanism-specific data. In **SPRING_SECURITY_TESTING**, choose `jwt()`/`mockJwt()`, `opaqueToken()`/`mockOpaqueToken()`, `oauth2Login()`/`mockOAuth2Login()`, and `oidcLogin()`/`mockOidcLogin()` to match each mechanism, testing 200/401/403 and invalid-claim branches alike. Finally, send tokens, certificates, or stubbed provider responses through real filters and validators whenever the goal is to verify authentication itself rather than post-authentication principal state.
