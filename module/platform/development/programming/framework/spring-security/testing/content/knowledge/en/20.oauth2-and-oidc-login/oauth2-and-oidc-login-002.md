# `oidcLogin` in MockMvc and the `OidcUser` Principal

## 1. Lesson Objectives

OpenID Connect (OIDC) extends OAuth2 to add a user identity layer. When OIDC login succeeds, Spring Security creates a specialized authentication and a principal implementing **`OidcUser`**. This principal provides information from the ID Token and, if used, the UserInfo endpoint.

In Servlet applications, a controller can receive the principal using `@AuthenticationPrincipal OidcUser`. When writing tests, `@WithMockUser` cannot create this principal type; `oauth2Login()` creates a generic `OAuth2User`. Spring Security Test provides **`oidcLogin()`** to build a mock OIDC authentication for `MockMvc` requests.

This lesson belongs to the **OAuth2 and OIDC Login** chapter of the **SPRING_SECURITY_TESTING** module. The module focuses on verifying authentication, authorization, and real HTTP protection using `spring-security-test` in Servlet and Reactive applications; learners use `MockMvc`, `WebTestClient`, `SecurityContext`, `@WithMockUser`, and JWT/OAuth2/OIDC mocking tools to test allowed and denied cases.

After this lesson, you will be able to:

- Explain the relationship between `OAuth2AuthenticationToken` and the `OidcUser` principal.
- Use `oidcLogin()` in MockMvc to create mock ID Token and UserInfo claims.
- Read the subject, claims, ID Token, and UserInfo through `OidcUser`.
- Test OIDC principal authorities and HTTP authorization rules.
- Distinguish OIDC Login from pure OAuth2 Login.
- Understand the helper's limitations regarding ID Token signature, issuer, audience, expiry, nonce, and the authorization code flow.
- Choose separate tests for controllers, token validation, and Identity Provider integration.

## 2. What Does OIDC Add to OAuth2 Login?

OAuth2 is an authorization framework. OIDC builds on OAuth2 to standardize how a client identifies a user. In the Authorization Code Flow, the client receives an authorization code, exchanges the code for tokens, and receives an ID Token according to the OIDC flow. The ID Token is a JWT containing claims that identify the user and provide information about the authentication event.

High-level flow:

```mermaid
sequenceDiagram
    participant U as User / Browser
    participant A as Spring Security Client
    participant I as OpenID Provider
    U->>A: Access a protected resource
    A->>U: Redirect to authorization endpoint
    U->>I: Authorization request (scope openid, state, nonce)
    I->>U: Login and consent
    I->>U: Redirect back to client with authorization code
    U->>A: Callback with code and state
    A->>I: Token request
    I->>A: ID Token and access token
    A->>I: UserInfo request (if configured)
    I->>A: UserInfo claims
    A->>A: Verify ID Token and create OidcUser
    A->>U: Create session / redirect to application
```

In the application, Spring Security typically represents the result with:

| Component | Meaning |
| --- | --- |
| `OAuth2AuthenticationToken` | Authentication for a user logged in via OAuth2 or OIDC |
| `OidcUser` | Principal containing claims from the ID Token and UserInfo |
| `OidcIdToken` | The ID Token represented as a claim-aware object |
| `OidcUserInfo` | Claims retrieved from the UserInfo endpoint |
| `OidcUserAuthority` | Authority carrying ID Token and UserInfo information |
| `getAuthorizedClientRegistrationId()` | ID of the client configuration used to log in |

`OidcUser` extends `OAuth2User`, so it also has `getName()`, `getAttributes()`, and `getAuthorities()`. It adds methods for accessing the ID Token and UserInfo.

## 3. How Do the ID Token and UserInfo Differ?

Both the ID Token and UserInfo can contain user information, but they serve different roles:

- The **ID Token** is proof of identity issued by the OpenID Provider to the client. It contains standard claims such as `iss`, `sub`, `aud`, `exp`, `iat`; depending on the flow, it may include `nonce`, `auth_time`, and other claims.
- **UserInfo** is a resource accessed using an access token. The endpoint returns claims about the user that the client is authorized to receive.
- The `sub` claim in UserInfo must match the subject in the ID Token. A mismatch is a protocol error in a real OIDC flow.

| Source | Example Claims | Accessed Via |
| --- | --- | --- |
| ID Token | `sub`, `iss`, `aud`, `exp`, `iat`, `auth_time` | `oidcUser.getIdToken()` |
| UserInfo | `name`, `email`, `preferred_username`, `picture` | `oidcUser.getUserInfo()` |
| Combined claims | OIDC claims exposed by the principal | `oidcUser.getClaims()` |
| Principal name | Typically `sub` | `oidcUser.getName()` or `getSubject()` |

Not every provider returns all claims. An application should handle optional claims such as `email`, `name`, or `picture` according to its actual contract.

## 4. The OidcUser Principal and OAuth2AuthenticationToken

In a controller, you can receive the principal directly:

```java
@GetMapping("/oidc-profile")
OidcProfileResponse profile(
        @AuthenticationPrincipal OidcUser principal) {
    return new OidcProfileResponse(
            principal.getSubject(),
            principal.getClaimAsString("name"),
            principal.getClaimAsString("email")
    );
}
```

Some useful methods:

| Method | Data |
| --- | --- |
| `getSubject()` | The user's subject (`sub`) |
| `getName()` | Principal name according to the name attribute key; for OIDC, typically the subject |
| `getIdToken()` | The `OidcIdToken` object |
| `getUserInfo()` | `OidcUserInfo` if UserInfo is used |
| `getClaims()` | Map of the principal's claims |
| `getClaimAsString("email")` | Retrieves a claim as a String |
| `getAuthorities()` | The principal's list of authorities |

The `Authentication` can be cast when the registration ID is needed:

```java
OAuth2AuthenticationToken oidcAuthentication =
        (OAuth2AuthenticationToken) authentication;

String registrationId =
        oidcAuthentication.getAuthorizedClientRegistrationId();
```

In application code, prefer injecting the specific `OidcUser` type if the controller needs OIDC claims. If only the generic interface is needed, you can accept `OAuth2User`, since `OidcUser` also implements that interface.

## 5. oidcLogin() in Spring Security Test

With MockMvc, the request post-processor is provided by:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.oidcLogin;
```

Default usage:

```java
mockMvc.perform(get("/oidc-profile")
        .with(oidcLogin()))
    .andExpect(status().isOk());
```

`oidcLogin()` creates a mock OIDC authentication with a principal implementing `OidcUser`. The test helper supplies sensible default data for the ID Token and user info so the controller can be invoked without an external Identity Provider.

You can customize the ID Token:

```java
mockMvc.perform(get("/oidc-profile")
        .with(oidcLogin()
                .idToken(token -> token
                        .claim("sub", "user-123")
                        .claim("name", "Mai Nguyen")
                        .claim("email", "mai@example.test")
                )))
    .andExpect(status().isOk());
```

And customize UserInfo:

```java
mockMvc.perform(get("/oidc-profile")
        .with(oidcLogin()
                .idToken(token -> token
                        .claim("sub", "user-123"))
                .userInfoToken(userInfo -> userInfo
                        .claim("sub", "user-123")
                        .claim("preferred_username", "mai")
                        .claim("email", "mai@example.test")
                )))
    .andExpect(status().isOk());
```

When providing UserInfo manually, set `sub` to match the ID Token so the test data reflects OIDC rules. The request post-processor builds the principal directly; it does not send a request to the UserInfo endpoint.

## 6. Configuring ClientRegistration for OIDC Tests

A security chain enabling `oauth2Login()` requires a `ClientRegistrationRepository`. An OIDC registration must request the `openid` scope; `profile` and `email` are commonly added when the application needs those claims.

Example test configuration:

```java
@TestConfiguration
class OidcClientTestConfiguration {

    @Bean
    ClientRegistrationRepository clientRegistrationRepository() {
        return new InMemoryClientRegistrationRepository(oidcRegistration());
    }

    static ClientRegistration oidcRegistration() {
        return ClientRegistration.withRegistrationId("test-oidc")
                .clientId("test-client")
                .clientSecret("test-secret")
                .clientAuthenticationMethod(
                        ClientAuthenticationMethod.CLIENT_SECRET_BASIC
                )
                .authorizationGrantType(
                        AuthorizationGrantType.AUTHORIZATION_CODE
                )
                .redirectUri(
                        "{baseUrl}/login/oauth2/code/{registrationId}"
                )
                .scope("openid", "profile", "email")
                .authorizationUri("https://idp.example.test/authorize")
                .tokenUri("https://idp.example.test/token")
                .jwkSetUri("https://idp.example.test/jwks")
                .userInfoUri("https://idp.example.test/userinfo")
                .userNameAttributeName("sub")
                .clientName("Test OIDC Provider")
                .build();
    }
}
```

The `.test` domain URLs are placeholders only. In tests using `oidcLogin()`, the helper does not access the authorization endpoint, token endpoint, JWK Set URI, or UserInfo endpoint. The repository provides the registration so the security configuration can initialize and so the test can attach the corresponding registration.

Imports for the test configuration:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.registration.InMemoryClientRegistrationRepository;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;
```

In production, OIDC configuration often uses `issuer-uri` so Spring Security discovers the OpenID Provider metadata, including the authorization endpoint, token endpoint, JWK Set URI, and UserInfo endpoint. The issuer and ID Token signature must be verified in the real flow; a test using the request post-processor does not prove those steps.

## 7. Sample SecurityFilterChain and Controller

We will build two endpoints:

- `GET /oidc-profile`: requires login.
- `GET /reports`: requires the `report:read` authority.

### 7.1. Security Configuration

```java
@Configuration
class OidcSecurityConfig {

    @Bean
    SecurityFilterChain oidcFilterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/oidc-profile").authenticated()
                .requestMatchers("/reports")
                    .hasAuthority("report:read")
                .anyRequest().denyAll()
        );
        http.oauth2Login(Customizer.withDefaults());
        return http.build();
    }
}
```

Imports:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
```

### 7.2. Controller Accepting OidcUser

```java
record OidcProfileResponse(
        String subject,
        String name,
        String email,
        String preferredUsername,
        String registrationId
) {}

@RestController
class OidcProfileController {

    @GetMapping("/oidc-profile")
    OidcProfileResponse profile(
            @AuthenticationPrincipal OidcUser principal,
            Authentication authentication) {

        OAuth2AuthenticationToken oidcAuthentication =
                (OAuth2AuthenticationToken) authentication;

        return new OidcProfileResponse(
                principal.getSubject(),
                principal.getClaimAsString("name"),
                principal.getClaimAsString("email"),
                principal.getClaimAsString("preferred_username"),
                oidcAuthentication.getAuthorizedClientRegistrationId()
        );
    }

    @GetMapping("/reports")
    String reports() {
        return "reports";
    }
}
```

Imports:

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.client.authentication.OAuth2AuthenticationToken;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
```

The controller reads claims from the principal. In a real application, if `preferred_username` or `email` is not returned by the provider, the value may be `null`; do not assume optional claims are always present.

## 8. Testing OidcUser with MockMvc

### 8.1. Configuring the Test Slice

```java
@WebMvcTest(OidcProfileController.class)
@Import({
    OidcSecurityConfig.class,
    OidcClientTestConfiguration.class
})
class OidcLoginMockMvcTest {

    @Autowired
    MockMvc mockMvc;
}
```

Imports:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.security.test.web.servlet.result
        .SecurityMockMvcResultMatchers.authenticated;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
```

### 8.2. Providing ID Token and UserInfo Claims

```java
@Test
void oidcUserClaimsReachController() throws Exception {
    mockMvc.perform(get("/oidc-profile")
            .with(oidcLogin()
                    .clientRegistration(
                                OidcClientTestConfiguration.oidcRegistration()
                    )
                    .idToken(token -> token
                            .claim("sub", "user-123")
                            .claim("name", "Mai Nguyen")
                            .claim("email", "mai@example.test")
                    )
                    .userInfoToken(userInfo -> userInfo
                            .claim("sub", "user-123")
                            .claim("preferred_username", "mai")
                            .claim("email", "mai@example.test")
                    )))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.subject").value("user-123"))
            .andExpect(jsonPath("$.name").value("Mai Nguyen"))
            .andExpect(jsonPath("$.email").value("mai@example.test"))
            .andExpect(jsonPath("$.preferredUsername").value("mai"))
            .andExpect(jsonPath("$.registrationId").value("test-oidc"));
}
```

In the example, `OidcClientTestConfiguration.oidcRegistration()` returns the same `ClientRegistration` with registration ID `test-oidc` as the bean in the test context. The static factory method is reused so the request post-processor and the repository share the same configuration. What matters is that the helper uses a registration with the `openid` scope and an appropriate name attribute.

### 8.3. Verifying the Principal and ID Token Directly

In addition to the HTTP response, you can verify the authentication attached to the request:

```java
@Test
void requestUsesOidcAuthentication() throws Exception {
    mockMvc.perform(get("/oidc-profile")
            .with(oidcLogin()
                    .clientRegistration(
                            OidcClientTestConfiguration.oidcRegistration()
                    )
                    .idToken(token -> token.claim("sub", "user-123"))))
            .andExpect(status().isOk())
            .andExpect(authenticated().withUsername("user-123"));
}
```

Static imports:

```java
import static org.springframework.security.test.web.servlet.result
        .SecurityMockMvcResultMatchers.authenticated;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
```

This checks the principal that the request is using. It does not verify the ID Token signature or issuer; the helper creates the token object directly to test the application logic downstream of authentication.

## 9. Testing OIDC Principal Authorities

An OIDC principal can carry multiple authorities. To test authorization against a business permission, specify the authority explicitly:

```java
@Test
void oidcUserWithReportReadCanReadReports() throws Exception {
    mockMvc.perform(get("/reports")
            .with(oidcLogin()
                    .clientRegistration(
                            OidcClientTestConfiguration.oidcRegistration()
                    )
                    .idToken(token -> token.claim("sub", "user-123"))
                    .authorities(
                            new SimpleGrantedAuthority("report:read")
                    )))
            .andExpect(status().isOk())
            .andExpect(content().string("reports"));
}
```

Missing-authority case:

```java
@Test
void oidcUserWithoutReportReadIsForbidden() throws Exception {
    mockMvc.perform(get("/reports")
            .with(oidcLogin()
                    .clientRegistration(
                            OidcClientTestConfiguration.oidcRegistration()
                    )
                    .idToken(token -> token.claim("sub", "user-123"))))
            .andExpect(status().isForbidden());
}
```

Static imports:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
```

The first test grants `report:read` directly; the second test does not grant this business authority. When the endpoint requires `hasAuthority("report:read")`, the second request is denied.

Do not assume a claim like `roles: ["ADMIN"]` automatically turns into `ROLE_ADMIN`. If the application has a `GrantedAuthoritiesMapper` or a custom `OidcUserService`, test that mapping separately. When using `.authorities(...)` in the helper, the test is checking authorization with the specified set of authorities; it can bypass production mapping.

## 10. ID Token Claims vs. UserInfo Claims in Tests

You can intentionally place different data in the two sources to verify that the controller reads from the right source:

```java
import java.time.Instant;
```

```java
mockMvc.perform(get("/oidc-profile")
        .with(oidcLogin()
                .idToken(token -> token
                        .claim("sub", "user-123")
                        .claim("auth_time", Instant.parse("2025-01-01T10:00:00Z"))
                )
                .userInfoToken(userInfo -> userInfo
                        .claim("sub", "user-123")
                        .claim("name", "Mai Nguyen")
                        .claim("email", "mai@example.test")
                )))
    .andExpect(status().isOk());
```

The `OidcUser` object provides:

```java
OidcIdToken idToken = oidcUser.getIdToken();
OidcUserInfo userInfo = oidcUser.getUserInfo();

String subject = idToken.getSubject();
String emailFromUserInfo =
        userInfo == null ? null : userInfo.getEmail();
```

Claims are merged for convenient access on the principal, but when business logic needs to distinguish the source, read `getIdToken()` or `getUserInfo()` directly. This helps avoid confusing a profile attribute with a security claim in the ID Token.

## 11. How Does OIDC Login Differ from OAuth2 Login in Tests?

The two helpers create different authentication/principal types:

| Approach | Authentication | Principal |
| --- | --- | --- |
| `oauth2Login()` | `OAuth2AuthenticationToken` | `OAuth2User` |
| `oidcLogin()` | `OAuth2AuthenticationToken` | `OidcUser` |

`OidcUser` extends `OAuth2User`, adding an ID Token and UserInfo. If the controller requires `OidcUser`, use `oidcLogin()`; `oauth2Login()` does not automatically create an ID Token or an OIDC principal.

If the controller only accepts `OAuth2User` and does not use OIDC-specific claims, both principals are type-compatible. However, choose the helper that reflects the exact contract the controller expects.

## 12. @WithMockUser Does Not Replace oidcLogin()

`@WithMockUser` creates a default `User` principal and a `UsernamePasswordAuthenticationToken`. It does not create an `OidcUser`, `OidcIdToken`, or an OAuth2 authentication carrying an OIDC principal.

Example controller:

```java
@GetMapping("/oidc-profile")
String profile(@AuthenticationPrincipal OidcUser principal) {
    return principal.getSubject();
}
```

If a test uses:

```java
@Test
@WithMockUser(username = "mai")
void wrongPrincipalForOidcController() throws Exception {
    mockMvc.perform(get("/oidc-profile"));
}
```

the principal does not have the type the controller requires. Depending on the argument resolver configuration and how the controller uses the parameter, the application may receive `null` or fail when accessing it. Use `oidcLogin()` to construct the right principal type.

Conversely, if an endpoint only checks `hasRole("ADMIN")` and does not depend on an OIDC principal, `@WithMockUser(roles = "ADMIN")` can still be suitable for a separate authorization test. There is no need to use the OIDC helper on every endpoint simply because the application enables OIDC Login.

## 13. What Does oidcLogin() Test and What Does It Not Test?

`oidcLogin()` creates a mock OIDC authentication to test the parts of the application that use the principal after login. It is well suited to verify:

- The controller receives the right `OidcUser` type.
- The application reads the subject and claims from the ID Token.
- The application reads UserInfo claims if present.
- Authorization rules based on authorities.
- Handling of the registration ID and principal attributes.
- Allowed or denied cases once the identity is established.

The helper does not execute the OIDC Authorization Code Flow and does not verify:

- Redirects to the OpenID Provider and the authorization request.
- `state` and `nonce` in the callback.
- Authorization code exchange at the token endpoint.
- ID Token signature and keys fetched from the JWK Set URI.
- Issuer (`iss`), audience (`aud`), expiry (`exp`), and other validators.
- Whether `nonce` in the ID Token matches the original request.
- Whether the UserInfo endpoint was called and whether `sub` matches the ID Token.
- Client authentication, token responses, or refresh tokens.

| Goal | Appropriate Tool |
| --- | --- |
| Controller using `OidcUser` | `oidcLogin()` + MockMvc |
| Authority-based authorization | `oidcLogin().authorities(...)` |
| Reading ID Token and UserInfo | `oidcLogin().idToken(...).userInfoToken(...)` |
| Mapping claims to authorities | Test `GrantedAuthoritiesMapper` or custom `OidcUserService` |
| Verifying ID Token signature and claims | Test decoder/validator with tokens signed by test keys |
| Verifying nonce/state and callback | Integration test with a mock/test OpenID Provider |
| Verifying code exchange and UserInfo HTTP | Mock token/UserInfo endpoints or test IdP |

To test the real flow, use a mock OpenID Provider or a sandbox and send requests through the actual OAuth2 Login endpoints. Do not use production accounts or production secrets in tests.

## 14. Testing Unauthenticated Requests and the Entry Point

With OAuth2/OIDC Login, an unauthenticated request may be redirected to the login initiation endpoint instead of always returning `401`. Behavior depends on the entry point, login page, and request type:

- A web application may redirect to `/oauth2/authorization/{registrationId}`.
- An API may configure an entry point that returns `401`.
- An application may have a custom login page.

Therefore, when testing an unauthenticated visitor, check the actual configuration and the corresponding status/Location. `oidcLogin()` is used to create an OIDC identity; to test the entry point, send a request without the helper:

```java
@Test
void anonymousRequestUsesConfiguredEntryPoint() throws Exception {
    mockMvc.perform(get("/oidc-profile"))
            .andExpect(status().is3xxRedirection());
}
```

The redirect assertion above is only appropriate when the application uses a redirecting entry point. If the API configures an `HttpStatusEntryPoint` or a bearer entry point, expect the corresponding status instead of `302`.

## 15. WebFlux and WebTestClient

`oidcLogin()` in this lesson is a request post-processor for **MockMvc/Servlet**. For WebFlux, use `WebTestClient` and Spring Security Reactive Test configurers; do not use a MockMvc request post-processor with a Reactive client.

If your project's Spring Security version provides an OIDC configurer for `WebTestClient`, use that configurer to establish a mock OIDC authentication and test Reactive controllers. If you only need to test a general policy that does not depend on an OIDC principal, you can use a mock user or mock JWT appropriate for the endpoint. When you need to verify a reactive OAuth2/OIDC login flow, test the corresponding Reactive components and Reactor Context.

Avoid reading `SecurityContextHolder` under the assumption that the Reactive context always resides on the current thread. Verify via `WebTestClient` and Reactive configurers.

## 16. Common Pitfalls

| Symptom | Cause | Solution |
| --- | --- | --- |
| Controller expects `OidcUser` but test uses `@WithMockUser` | Default principal is Spring `User` | Use `oidcLogin()` |
| Test uses `oauth2Login()` but controller needs ID Token | `OAuth2User` does not have an OIDC ID Token | Use `oidcLogin()` |
| `getSubject()` is wrong | ID Token fixture missing or uses a different subject | Configure `idToken(...)` with expected `sub` |
| UserInfo has no data | `userInfoToken(...)` not configured or provider does not return UserInfo | Supply appropriate fixture and handle optional UserInfo |
| ID Token and UserInfo have different subjects | Fixture violates the OIDC subject relationship | Use the same `sub` in both |
| Endpoint returns `403` | Principal exists but lacks authority | Grant the exact authority or check the mapper |
| `roles` claim does not become an authority | No mapper configured | Test custom `OidcUserService`/authorities mapper |
| `ClientRegistrationRepository` not found | Test context has not loaded OAuth2 client config | Import or configure the repository |
| Test helper succeeds but production token fails | Helper bypasses ID Token validation | Test decoder/validator and flow with mock IdP |
| Anonymous receives redirect instead of 401 | OAuth2 Login entry point redirects | Assert status/Location according to configuration |
| WebFlux test does not see OIDC context | Wrongly using MockMvc helper or missing Reactive integration | Use appropriate `WebTestClient` configurer |

When debugging, check in order: **Authentication type → principal type → ID Token subject → UserInfo → authorities → security matcher → entry point**.

## 17. Practice Exercises

An OIDC Login application has a provider returning:

ID Token:

```json
{
  "iss": "https://idp.example.test",
  "sub": "staff-100",
  "aud": "report-client",
  "exp": 1893456000,
  "iat": 1893452400,
  "auth_time": 1893452300
}
```

UserInfo:

```json
{
  "sub": "staff-100",
  "name": "Mai Nguyen",
  "email": "mai@example.test",
  "preferred_username": "mai"
}
```

Endpoints:

- `GET /oidc-profile`: requires login and returns subject, name, and email.
- `GET /reports`: requires the `report:read` authority.
- `POST /reports/approve`: requires the `report:approve` authority and a valid CSRF token.

Complete the following tasks:

1. Create an OIDC `ClientRegistration` with scope `openid profile email` and name attribute `sub`.
2. Enable `oauth2Login()` in `SecurityFilterChain`.
3. Write a controller accepting `@AuthenticationPrincipal OidcUser`.
4. Use `oidcLogin().idToken(...).userInfoToken(...)` to verify the profile response.
5. Verify that `getIdToken().getSubject()` and `getUserInfo().getSubject()` both equal `staff-100`.
6. Grant `report:read` with `.authorities(...)` and verify GET is allowed; remove the authority and verify it is denied.
7. Grant `report:approve` along with a valid CSRF token to test POST.
8. Compare principals from `oauth2Login()` and `oidcLogin()`.
9. Write a separate test for a validator that checks the ID Token's issuer, audience, and expiry.
10. Use a mock OpenID Provider to verify `state`, `nonce`, code exchange, and UserInfo HTTP calls; explain why `oidcLogin()` does not verify these steps.

**Self-check question:** If an `oidcLogin()` test returns `200` and the controller reads `OidcUser.getIdToken()`, can you conclude that the ID Token signature has been verified? **No.** The helper creates a mock principal and ID Token directly. To verify signature, issuer, audience, expiry, and nonce, you need decoder/validator tests or an integration test with a mock OpenID Provider.

## 18. Key Takeaways

`oidcLogin()` in Spring Security Test creates an `OAuth2AuthenticationToken` with an `OidcUser` principal for MockMvc requests. Use `idToken(...)` to supply ID Token claims, `userInfoToken(...)` to supply UserInfo claims, and `authorities(...)` to test authorization. `OidcUser` gives access to the subject, claims, ID Token, and UserInfo; `oauth2Login()` creates a generic `OAuth2User` principal.

This helper tests controllers and authorization policies after an OIDC identity has been pre-built. It does not verify the ID Token signature, issuer, audience, expiry, nonce, state, authorization code exchange, or a real UserInfo endpoint. When you need to verify those steps, use decoder/validator tests and integration tests with a mock OpenID Provider or sandbox.
