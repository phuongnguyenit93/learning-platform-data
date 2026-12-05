# `mockOidcLogin` and `OidcUser` with ID Token or UserInfo

In the **Reactive OAuth2** chapter of the **SPRING_SECURITY_TESTING** module, the goal is to verify authentication, authorization, and real HTTP protection using `spring-security-test` on Servlet and Reactive applications. Learners can use `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and mock JWT/OAuth2/OIDC helpers to test allowed and denied requests. For **Spring WebFlux** applications using **OpenID Connect (OIDC) Login**, a common requirement is verifying that controllers or services read the `OidcUser` identity correctly without logging in through an Identity Provider (IdP) in every test.

`SecurityMockServerConfigurers.mockOidcLogin()` creates a **mock OIDC login context** for a `WebTestClient` request. You can customize the **ID token**, **UserInfo**, and **authorities**, or provide a pre-built `OidcUser` directly. Crucially, recognize that the test verifies **application behavior once the principal is present**, not the OIDC login protocol, ID token signature, or IdP token protection.

## 1. Distinguishing OIDC Login, ID Token, and UserInfo

OIDC extends OAuth 2.0 to provide the logged-in user's identity. In a real login flow, the application acts as an **OIDC Relying Party (OAuth2 Client)** and validates the result from the OpenID Provider. The data sources to distinguish:

| Component | Role | Examples |
| --- | --- | --- |
| `ID token` | Token representing the user authentication result, usually a JWT with OIDC claims and protocol constraints | `sub`, `iss`, `aud`, `exp`, `iat`, `email` |
| `UserInfo` | Supplementary profile information from the UserInfo Endpoint (when used) | `name`, `given_name`, `picture`, `email` |
| `OidcUser` | Application principal after OIDC Login; provides ID token, optional UserInfo, claims, and authorities | `getIdToken()`, `getUserInfo()`, `getAuthorities()` |
| `OAuth2AuthenticationToken` | Authentication representing OAuth2/OIDC login in Spring Security | `OidcUser` principal along with authorities |
| `Access token` | Used to access granted resources, e.g., calling the UserInfo Endpoint or another API | Not equivalent to an ID token |

An illustrative **ID token** contains:

```json
{
  "iss": "https://idp.example.test",
  "sub": "account-42",
  "aud": "portal-web",
  "email": "alice@example.test",
  "email_verified": true,
  "preferred_username": "alice",
  "iat": 1894701600,
  "exp": 1894705200
}
```

A **UserInfo** response may supplement this:

```json
{
  "sub": "account-42",
  "name": "Alice Nguyen",
  "given_name": "Alice",
  "locale": "vi-VN",
  "picture": "https://cdn.example.test/avatars/alice.png"
}
```

In a real OIDC flow, UserInfo's `sub` must match the ID token's `sub` per protocol rules. Both sources can also share the same claim key; how the application prioritizes sources must be specified and tested transparently. In tests, read from the exact source the controller/service needs, rather than accidentally relying on how claims are merged into `OidcUser.getClaims()`.

**Do not confuse `OidcUser` with `JwtAuthenticationToken`.** OIDC Login creates a client-side user principal; a Bearer JWT handled by an OAuth2 Resource Server creates a different authentication type. `mockOidcLogin()` serves WebFlux OIDC login scenarios, whereas `mockJwt()` serves resource server mock JWT scenarios.

## 2. How Does `mockOidcLogin()` Work in Tests?

Shortened test flow:

```mermaid
flowchart LR
    A["WebTestClient"] --> B["mutateWith(mockOidcLogin())"]
    B --> C["Mock OAuth2AuthenticationToken"]
    C --> D["OidcUser + ID token/UserInfo"]
    D --> E["SecurityWebFilterChain"]
    E --> F{"Policy allows?"}
    F -->|Yes| G["Controller / Service"]
    F -->|No| H["403 or denial handling"]
```

Short example:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockOidcLogin;

webTestClient.mutateWith(mockOidcLogin())
        .get()
        .uri("/api/me")
        .exchange()
        .expectStatus().isOk();
```

`mutateWith(mockOidcLogin())` prepares a mock authentication for the request. It is suitable for verifying `@AuthenticationPrincipal OidcUser`, `authenticated()` rules, authorities/roles, and controllers or services depending on OIDC identity.

Steps **not** fully executed by this post-processor alone include: redirecting to the IdP, validating `state`/`nonce`, exchanging the authorization code at the token endpoint, verifying the ID token signature, `iss`/`aud`/`exp`, calling the UserInfo Endpoint, or verifying `sub` equality between ID token and UserInfo. Those behaviors require integration tests with the OAuth2 Login filter, client registration, decoder, and an appropriate mock IdP/token endpoint.

## 3. Prerequisite: WebTestClient Must Integrate Spring Security Reactive

To test WebFlux security rules, use a `WebTestClient` running `SecurityWebFilterChain`. A clear way to build the client:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

WebTestClient webTestClient =
        WebTestClient.bindToApplicationContext(context)
                .apply(springSecurity())
                .configureClient()
                .build();
```

`context` must be a WebFlux `ApplicationContext` containing the target controllers and security configuration. When using `@WebFluxTest`, you may need to `@Import` the security configuration; when using `@SpringBootTest`, ensure the app runs the WebFlux stack.

If you only use `WebTestClient.bindToController(new SomeController())` without attaching security filters, requests can reach the handler even when unauthenticated. In that case, a `200` test does not prove the route is protected.

Common test dependencies in Spring Boot:

```gradle
dependencies {
    implementation "org.springframework.boot:spring-boot-starter-webflux"
    implementation "org.springframework.boot:spring-boot-starter-security"
    implementation "org.springframework.boot:spring-boot-starter-oauth2-client"

    testImplementation "org.springframework.boot:spring-boot-starter-test"
    testImplementation "org.springframework.security:spring-security-test"
}
```

The Gradle snippet uses Groovy syntax and assumes Spring Boot manages versions. For examples testing only mock OIDC authentication, **no real IdP connection is needed**; end-to-end OIDC Login testing requires client registration config and test endpoints.

## 4. Testing ID Token Claims Specifically

An ID token can carry claims like `sub`, `email`, or `preferred_username`. Customize it via `idToken(...)`:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockOidcLogin;

webTestClient.mutateWith(mockOidcLogin()
        .idToken(token -> token
                .claim("sub", "account-42")
                .claim("email", "alice@example.test")
                .claim("email_verified", true)))
    .get()
    .uri("/api/id-token/email")
    .exchange()
    .expectStatus().isOk()
    .expectBody(String.class)
    .isEqualTo("alice@example.test");
```

This example assumes the endpoint reads `oidcUser.getIdToken().getClaimAsString("email")`. If the controller reads email from UserInfo instead of the ID token, this test does not prove that claim source works. Always identify the **actual consumer of the claim**.

`mockOidcLogin().idToken(...)` does not require a signed compact JWT string. The builder creates a mock `OidcIdToken` used inside the test principal. Setting a past `exp` or wrong `iss` in the fixture still does not prove the resource server/IdP would reject that token, because cryptographic verification does not run in the post-processor.

## 5. Testing UserInfo Data Specifically

When the application uses UserInfo attributes such as `name`, `locale`, `email`, or `picture`, configure the **UserInfo token** in `mockOidcLogin()`:

```java
webTestClient.mutateWith(mockOidcLogin()
        .idToken(token -> token
                .claim("sub", "account-42"))
        .userInfoToken(info -> info
                .claim("sub", "account-42")
                .claim("email", "profile@example.test")
                .claim("name", "Alice Nguyen")))
    .get()
    .uri("/api/user-info/email")
    .exchange()
    .expectStatus().isOk()
    .expectBody(String.class)
    .isEqualTo("profile@example.test");
```

Two important notes:

1. `sub` in both sources **must match** in an OIDC-compliant fixture. The mock post-processor should not be assumed to enforce this constraint.
2. If the real application only uses the ID token and receives no UserInfo, `getUserInfo()` may be `null`. When code has a fallback branch, write a separate test for missing UserInfo. Never call `getUserInfo().getEmail()` unconditionally if the contract allows UserInfo to be absent.

Do not assign two different `email` values to the ID token and UserInfo and then read `oidcUser.getEmail()` without verifying the application's exact precedence policy. If business logic expects the UserInfo source, read `oidcUser.getUserInfo()`; if it expects the ID token source, read `oidcUser.getIdToken()`. This also keeps tests unambiguous.

## 6. Full Example: @WebFluxTest and HTTP Branches

The sample application has three endpoints:

- `GET /api/id-token/email`: reads email from the **ID token**, requires login.
- `GET /api/user-info/email`: reads email from **UserInfo**, requires login; returns a fallback value if UserInfo/email is absent.
- `GET /api/reports`: allows only principals with the `ROLE_REPORT_READER` authority.

We only test WebFlux authentication/authorization and how the controller uses `OidcUser`. The test configuration **does not need to run real OAuth2 authorization-code login**; `mockOidcLogin()` provides authentication for simulated requests.

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockOidcLogin;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;
import org.springframework.security.oauth2.core.oidc.OidcUserInfo;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.test.web.reactive.server.WebTestClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.security.core.annotation.AuthenticationPrincipal;

@WebFluxTest(controllers = OidcReactiveWebTest.ProfileController.class)
@Import(OidcReactiveWebTest.SecurityConfig.class)
class OidcReactiveWebTest {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToApplicationContext(context)
                .apply(springSecurity())
                .configureClient()
                .build();
    }

    @Test
    void unauthenticated_cannotReadProfile() {
        client.get()
                .uri("/api/id-token/email")
                .exchange()
                .expectStatus().isUnauthorized();
    }

    @Test
    void idTokenEmail_isReadFromExpectedSource() {
        client.mutateWith(mockOidcLogin()
                .idToken(token -> token
                        .claim("sub", "account-42")
                        .claim("email", "id@example.test")))
            .get()
            .uri("/api/id-token/email")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("id@example.test");
    }

    @Test
    void userInfoEmail_isReadFromExpectedSource() {
        client.mutateWith(mockOidcLogin()
                .idToken(token -> token.claim("sub", "account-42"))
                .userInfoToken(info -> info
                        .claim("sub", "account-42")
                        .claim("email", "info@example.test")))
            .get()
            .uri("/api/user-info/email")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("info@example.test");
    }

    @Test
    void missingUserInfo_returnsFallbackValue() {
        client.mutateWith(mockOidcLogin()
                .idToken(token -> token.claim("sub", "account-42")))
            .get()
            .uri("/api/user-info/email")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("not-provided");
    }

    @Test
    void oidcUserWithoutRole_reportsReturns403() {
        client.mutateWith(mockOidcLogin()
                .authorities(new SimpleGrantedAuthority("ROLE_VIEWER")))
            .get()
            .uri("/api/reports")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void oidcUserWithRole_reportsReturns200() {
        client.mutateWith(mockOidcLogin()
                .authorities(new SimpleGrantedAuthority(
                        "ROLE_REPORT_READER")))
            .get()
            .uri("/api/reports")
            .exchange()
            .expectStatus().isOk()
            .expectBody(String.class).isEqualTo("reports");
    }

    @RestController
    static class ProfileController {

        @GetMapping("/api/id-token/email")
        String idTokenEmail(@AuthenticationPrincipal OidcUser user) {
            String email =
                    user.getIdToken().getClaimAsString("email");
            return email == null ? "not-provided" : email;
        }

        @GetMapping("/api/user-info/email")
        String userInfoEmail(@AuthenticationPrincipal OidcUser user) {
            OidcUserInfo info = user.getUserInfo();
            String email = info == null
                    ? null : info.getClaimAsString("email");
            return email == null ? "not-provided" : email;
        }

        @GetMapping("/api/reports")
        String reports() {
            return "reports";
        }
    }

    @TestConfiguration
    @EnableWebFluxSecurity
    static class SecurityConfig {

        @Bean
        SecurityWebFilterChain filterChain(ServerHttpSecurity http) {
            return http.authorizeExchange(auth -> auth
                    .pathMatchers(
                            "/api/id-token/email",
                            "/api/user-info/email")
                        .authenticated()
                    .pathMatchers("/api/reports")
                        .hasAuthority("ROLE_REPORT_READER")
                    .anyExchange().denyAll())
                .httpBasic(Customizer.withDefaults())
                .build();
        }
    }
}
```

In this test, `httpBasic(...)` provides the entry point so unauthenticated requests to protected endpoints receive `401`; `mockOidcLogin()` provides the OIDC principal for simulated-login cases. Omitting `oauth2Login()` in the sample filter chain is **intentional**: we are only testing handlers and policies once authentication already exists. To verify real OIDC login, include OAuth2 Client configuration, login filters, and an appropriate mock IdP in a separate integration test.

`mockOidcLogin().authorities(...)` puts authorities directly onto the mock authentication. It does not prove that a `roles` claim in the ID token/UserInfo was converted into the right permissions by a production mapper. If the application uses a custom converter or mapping logic, write dedicated converter tests or integration tests covering that mapping.

## 7. Providing a Custom `OidcUser` to Test Special Principals

When fixture data is complex, or a service operates directly on a specific `OidcUser`, you can build a `DefaultOidcUser` and pass it to `mockOidcLogin().oidcUser(...)`.

```java
import java.time.Instant;
import java.util.List;
import java.util.Map;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.oidc.OidcIdToken;
import org.springframework.security.oauth2.core.oidc.OidcUserInfo;
import org.springframework.security.oauth2.core.oidc.user.DefaultOidcUser;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;

Instant issuedAt = Instant.parse("2030-01-15T10:00:00Z");
Instant expiresAt = issuedAt.plusSeconds(3600);

OidcIdToken idToken = new OidcIdToken(
        "test-id-token", issuedAt, expiresAt,
        Map.of(
                "sub", "account-42",
                "iss", "https://idp.example.test",
                "aud", "portal-web",
                "email", "id@example.test"));

OidcUserInfo userInfo = new OidcUserInfo(Map.of(
        "sub", "account-42",
        "email", "info@example.test",
        "name", "Alice Nguyen"));

OidcUser customUser = new DefaultOidcUser(
        List.of(new SimpleGrantedAuthority("ROLE_REPORT_READER")),
        idToken,
        userInfo,
        "sub");

webTestClient.mutateWith(mockOidcLogin().oidcUser(customUser))
        .get()
        .uri("/api/reports")
        .exchange()
        .expectStatus().isOk();
```

These objects are constructed from **test data**, not a signature-verified ID token. Fixed timestamps keep fixtures deterministic; `mockOidcLogin()` does not automatically expire tokens based on wall-clock time. Two different email values are intentional to illustrate that `getIdToken()` and `getUserInfo()` are distinct sources; the endpoints in section 6 read their respective sources directly.

The constructor `DefaultOidcUser(..., "sub")` selects `sub` as the principal name attribute. If the application uses `preferred_username` as the login name, tests must reflect that choice and ensure the claim is present. Do not change the principal name key arbitrarily if other components tie permissions, audit logs, or business data to immutable `sub`.

## 8. Combining OIDC Identity and Business Authorization

In real applications, an OIDC login principal may carry profile data while **access permissions remain a separate policy**. For instance, a profile controller only requires `authenticated()`, whereas a finance API requires `ROLE_FINANCE` and possibly tenant checks as well.

With security rules:

```java
http.authorizeExchange(exchanges -> exchanges
        .pathMatchers("/api/profile").authenticated()
        .pathMatchers("/api/finance/**").hasRole("FINANCE")
        .anyExchange().denyAll());
```

We should have at least three cases:

```java
// No identity: rejected at endpoint requiring authentication.
client.get().uri("/api/finance/summary")
        .exchange().expectStatus().isUnauthorized();

// Has OIDC principal without ROLE_FINANCE: lacks permission.
client.mutateWith(mockOidcLogin()
        .authorities(new SimpleGrantedAuthority("ROLE_VIEWER")))
    .get().uri("/api/finance/summary")
    .exchange().expectStatus().isForbidden();

// Has OIDC principal and ROLE_FINANCE: allowed by sample policy.
client.mutateWith(mockOidcLogin()
        .authorities(new SimpleGrantedAuthority("ROLE_FINANCE")))
    .get().uri("/api/finance/summary")
    .exchange().expectStatus().isOk();
```

This is an **additional illustration** and requires a matching `/api/finance/summary` endpoint and filter chain; do not run these URLs against section 6's configuration expecting `200`. If the policy uses `hasRole("FINANCE")`, the required authority is `ROLE_FINANCE` (default prefix); `SCOPE_finance.read` is not automatically equivalent.

When using claims such as `tenant_id` or `department` in authorization decisions, implement and test that policy explicitly. Adding `claim("tenant_id", "tenant-a")` to the ID token only places data in `OidcUser`; it does not automatically create a `GrantedAuthority` or guarantee the service restricts data by tenant.

## 9. Missing Data and Contract-Mismatch Cases Worth Testing

An application may encounter profiles missing attributes:

| Fixture Data | Behavior to Test | Reason |
| --- | --- | --- |
| ID token has valid `sub` and email | Reading email from ID token succeeds | Verifies correct claim source |
| ID token has `sub` but no email | Service returns fallback or defined business error | Email is often optional depending on scopes/IdP |
| ID token and UserInfo share `sub` | UserInfo accepted in valid fixture | Identity consistency |
| No UserInfo | Controller does not dereference `null` | Not every login includes UserInfo |
| UserInfo has `name` but no email | Only email-dependent logic handles missing claim | Avoid guessing from display name |
| `OidcUser` has matching email but lacks role | Role-protected endpoint returns `403` | Valid profile does not equal permission |
| `OidcUser` has required authority | Role-protected endpoint allows | Verifies the rule |
| UserInfo and ID token have different `sub` | Must be rejected by the **real OIDC flow** per protocol | Mock principal does not enforce this constraint |

A UserInfo case with a **mismatched `sub`** belongs in tests for the real OIDC response-handling mechanism, or unit tests for a custom validator if the application implements one. Never conclude security is safe just because `mockOidcLogin()` accepts an invalid fixture and the controller runs: the post-processor is designed to skip IdP data verification.

## 10. `@AuthenticationPrincipal`, Reactive SecurityContext, and `@WithMockUser`

In WebFlux, controllers can receive `@AuthenticationPrincipal OidcUser` when a request has OIDC login. Example:

```java
@GetMapping("/api/me/sub")
Mono<String> subject(@AuthenticationPrincipal OidcUser user) {
    return Mono.just(user.getSubject());
}
```

In a service where the principal is not passed directly, you can read `Authentication` from `ReactiveSecurityContextHolder`:

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;
import reactor.core.publisher.Mono;

Mono<String> currentOidcSubject() {
    return ReactiveSecurityContextHolder.getContext()
            .map(SecurityContext::getAuthentication)
            .filter(authentication ->
                    authentication != null
                    && authentication.getPrincipal() instanceof OidcUser)
            .map(Authentication::getPrincipal)
            .cast(OidcUser.class)
            .map(OidcUser::getSubject);
}
```

If no matching OIDC authentication exists, this example returns `Mono.empty()`. A business contract might require `switchIfEmpty(Mono.error(...))` to reject the request; test both paths. In Reactor, the security context is tied to the subscription, so do not read thread-local `SecurityContextHolder` assuming it holds the WebFlux request's identity.

`@WithMockUser` creates a username/password-style mock principal for many Spring Security tests; it **is not an `OidcUser`** and provides neither `OidcIdToken` nor `OidcUserInfo`. When a controller accepts `OidcUser`, use `mockOidcLogin()` or construct an appropriate OIDC authentication. If the application needs to test JWT Resource Server scopes, `mockJwt()` is likely the better fit.

## 11. Distinguishing Common Post-Processors

| Tool | Simulated Identity Type | Suited to Test |
| --- | --- | --- |
| `mockUser()` | Mock username/password authentication | `authenticated`, `hasRole` rules, and OIDC-independent logic |
| `mockOAuth2Login()` | Generic logged-in OAuth2 principal | Controllers and rules using OAuth2 login without needing `OidcUser` |
| `mockOidcLogin()` | OIDC login with mock `OidcUser`, ID token, and UserInfo | Controllers/services reading OIDC claims and post-login authorities |
| `mockJwt()` | Mock Resource Server JWT authentication | Authorization using simulated JWT claims/scopes |
| `mockOpaqueToken()` | Mock opaque token authentication | Rules after simulated introspection |
| `Authorization: Bearer ...` via WebTestClient | Request sending Bearer credentials to the filter chain | Real integration with configured decoder/introspector |

Identity-simulating post-processors help keep tests focused and repeatable. They **do not** replace tests for authorization code flow, UserInfo endpoint, issuer metadata, JWK, ID token validation, session storage, or refresh tokens.

For state-changing requests (POST, PUT, DELETE), OIDC login tests can also be blocked by **CSRF**. When the goal is testing authorities, supply a valid test CSRF token (`csrf()`) so `403` from missing CSRF is not mistaken for `403` from missing permissions. With the GET examples in this lesson, CSRF is not a factor.

## 12. Designing Tests Without Ambiguity About Claim Sources

A clean test suite should be organized around distinct questions:

1. **ID token source:** the controller reads `user.getIdToken()`; the test changes only ID token claims and asserts the matching result.
2. **UserInfo source:** the controller reads `user.getUserInfo()`; the test supplies UserInfo and another test covers absent UserInfo.
3. **Custom principal:** the test constructs `DefaultOidcUser` with ID token, UserInfo, authorities, and principal name per contract.
4. **HTTP permissions:** the test verifies anonymous `401`, OIDC user missing role `403`, and OIDC user with role `200` in a specific filter chain.
5. **Real OIDC flow:** dedicated tests cover code exchange, ID token verification, `sub` binding, nonce/state, and IdP response handling.

Separating these questions helps pinpoint failure causes: data mapping, wrong principal, wrong role, unattached filter chain, or IdP protocol mismatch. If a test only asserts "logged-in user sees HTTP 200," claim-source bugs or weakened permissions are easily missed.

### Common Mistakes

**Assuming `mockOidcLogin()` proved the ID token is valid.** It provides mock objects and does not run real token verification. Write tests with the OIDC login filter and a mock IdP if checking `iss`/`aud`/`nonce`/`exp`/signature.

**Calling `getEmail()` without clarifying the source.** When both sources contain email, specify whether it comes from the ID token or UserInfo and test the exact accessor.

**Using claims in UserInfo to grant permissions without verifying trusted sources.** Profile data from an IdP does not automatically become application authorities; you need a mapper and rules for roles/scopes/tenants.

**Using `@WithMockUser` and casting the principal to `OidcUser`.** The authentication types do not match, causing `ClassCastException` or a null principal in the controller.

**Testing only an OIDC user with full permissions.** Missing anonymous and insufficient-permission cases makes it hard to catch overly permissive policies.

**Using a client without `springSecurity()`.** Tests can jump straight to the handler, bypassing `SecurityWebFilterChain`.

**Assuming UserInfo is always present.** Handle `null` if the application allows logins with only an ID token.

**Forgetting the difference between OIDC Login authentication and JWT Resource Server authentication.** A Bearer JWT received at an API does not automatically become a session-login `OidcUser`.

## 13. Completion Checklist

- Test context is genuinely **WebFlux** and includes `SecurityWebFilterChain`; `WebTestClient` is bound/applied with Spring Security test support properly.
- `mockOidcLogin()` is used for cases requiring an OIDC principal; never substituted with `mockUser()` when `OidcUser` is needed.
- ID token tests cover `sub` and required claims, read directly via `getIdToken()`.
- UserInfo tests cover matching `sub` and profile attributes, read via `getUserInfo()`.
- Tests cover absent UserInfo or missing optional claims per application contract.
- When special OIDC principals are needed, `DefaultOidcUser` is constructed with explicit authorities and name attribute.
- Test pairs cover authenticated without permission (`403`), sufficient permission (`200`), and anonymous (`401` when entry point requires login).
- Roles/scopes/tenants are never treated as automatic consequences of ID token/UserInfo claims.
- Real OIDC flow tests exist separately when verifying tokens, `state`/`nonce`, issuer/audience, UserInfo subject, or IdP communication.
- For state-changing endpoints, CSRF errors are separated from authorization errors.

**Expected Outcome:** `mockOidcLogin()` enables reliable testing of WebFlux components that consume `OidcUser`, whether information comes from the ID token, UserInfo, or a custom principal. When paired properly with `WebTestClient` and the security filter chain, tests also prove that unauthenticated or under-privileged requests are denied per policy, while real OIDC protocol verification is tested at the appropriate integration layer.
