# Testing `@AuthenticationPrincipal` with the Right User Type

In a Spring MVC application with OAuth 2.0 or OpenID Connect (OIDC) login, the same `@AuthenticationPrincipal` annotation can receive different object types. A controller needing information from an OIDC ID Token must accept **`OidcUser`**; a controller needing only OAuth 2.0 user attributes can accept **`OAuth2User`**. If a test merely uses `@WithMockUser` or manually assigns a username, the controller call may not receive the principal type that the actual feature requires.

This lesson belongs to the **OAuth2 and OIDC Login** chapter of the **SPRING_SECURITY_TESTING** module, where learners use `spring-security-test`, MockMvc, WebTestClient, SecurityContext, mock principals, and allow/deny test cases to verify HTTP security mechanisms. The focus here is testing **the object type** and **principal data** bound to controller parameters, while recognizing the limits of the `oauth2Login()` and `oidcLogin()` post-processors.

## 1. What Object Does `@AuthenticationPrincipal` Actually Retrieve?

On the Servlet stack, once Spring Security authenticates a request, `SecurityContextHolder` holds an `Authentication`. `AuthenticationPrincipalArgumentResolver` uses `Authentication.getPrincipal()` to populate parameters annotated with `@AuthenticationPrincipal`.

```mermaid
flowchart TD
    A[Request with SecurityContext] --> B[Authentication]
    B --> C[Authentication.getPrincipal]
    C --> D{Is principal type compatible with parameter type?}
    D -->|Yes| E[Inject into controller parameter]
    D -->|No, default| F[Return null]
    D -->|No, errorOnInvalidType=true| G[Throw ClassCastException]
```

The annotation **does not automatically convert** `UserDetails` into `OAuth2User`, nor does it create an `OidcUser` from a `Jwt`. It retrieves the principal object already in the authentication and checks its type.

| How Authentication Is Created | Common `Authentication` | `principal` Type | Use Case |
| --- | --- | --- | --- |
| Standard OAuth2 login | `OAuth2AuthenticationToken` | `OAuth2User`, usually `DefaultOAuth2User` | Reading attributes sent by the provider |
| OIDC login | `OAuth2AuthenticationToken` | `OidcUser`, usually `DefaultOidcUser` | Reading ID Token, UserInfo, and claims |
| `@WithMockUser` | `UsernamePasswordAuthenticationToken` | `UserDetails` (Spring Security `User`) | Testing permissions of a mock user |
| Resource Server using Bearer JWT | `JwtAuthenticationToken` | `Jwt` | Reading JWT access tokens on API requests |
| `anonymous()` | `AnonymousAuthenticationToken` | Usually the string `anonymousUser` | Anonymous requests |

**Important type relationship:** `OidcUser` *extends* `OAuth2User`. Therefore, a controller accepting `@AuthenticationPrincipal OAuth2User` can work with OIDC principals as well. Conversely, a controller requiring `@AuthenticationPrincipal OidcUser` will **not** receive a plain OAuth2 `DefaultOAuth2User`.

Example:

```java
@GetMapping("/api/account/oidc")
String oidc(@AuthenticationPrincipal OidcUser user) {
    return user.getIdToken().getSubject();
}

@GetMapping("/api/account/oauth2")
String oauth2(@AuthenticationPrincipal OAuth2User user) {
    return user.getName();
}
```

In the first endpoint, `OidcUser.getIdToken()` is an OIDC-specific API; `OAuth2User` in general does not provide an ID Token. An `OAuth2User` object having an attribute named `sub` also does not prove the request is a valid OIDC login.

## 2. Distinguishing Attributes, ID Token, and UserInfo Data

OAuth 2.0 is an authorization framework; OIDC adds an identity authentication layer, including the **ID Token**. In Spring Security:

- `OAuth2User.getAttributes()` returns the OAuth2 login user attributes. Key names and structures can differ across providers.
- `OAuth2User.getName()` returns the principal name per the configured `nameAttributeKey`, **not necessarily the email**.
- `OidcUser.getIdToken()` returns `OidcIdToken`, containing claims such as `sub`, `iss`, `aud`, `iat`, and `exp`.
- `OidcUser.getUserInfo()` may contain additional attributes from the UserInfo endpoint. Do not assume every provider returns the same claims in UserInfo.
- `OidcUser.getAttributes()` exposes the OIDC user's attributes; when you need to prove the exact source of a claim, read `getIdToken().getClaims()` or `getUserInfo()` respectively.

Illustrative data example:

```json
{
  "sub": "oidc-user-42",
  "preferred_username": "minh",
  "email": "minh@example.test"
}
```

The `sub` value is a stable identifier **within an issuer's scope** per OIDC rules; if the application supports multiple issuers, link accounts with the **issuer + subject** pair rather than treating a bare `sub` as globally unique. Email can change or be unverified; do not assume email is always the primary identifier.

## 3. Sample Controller: Requiring the Exact Type per Endpoint

Let's create a controller for the lesson. We intentionally include an OIDC-only endpoint, a generic `OAuth2User` endpoint, and a diagnostic endpoint used to observe behavior when the principal type is incompatible.

```java
import java.util.Map;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;
import org.springframework.security.oauth2.core.user.OAuth2User;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/profile")
class PrincipalProfileController {

    @GetMapping("/oauth2")
    Map<String, String> oauth2(@AuthenticationPrincipal OAuth2User user) {
        Object subject = user.getAttribute("sub");
        return Map.of(
            "name", user.getName(),
            "sub", subject == null ? "(missing)" : subject.toString()
        );
    }

    @GetMapping("/oidc")
    Map<String, String> oidc(@AuthenticationPrincipal OidcUser user) {
        return Map.of(
            "name", user.getName(),
            "subject", user.getIdToken().getSubject()
        );
    }

    // Solely to observe resolver behavior in the practice exercise.
    @GetMapping("/oidc-probe")
    Map<String, Boolean> oidcProbe(
            @AuthenticationPrincipal OidcUser user) {
        return Map.of("resolved", user != null);
    }

    @GetMapping("/private")
    String privateProfile(@AuthenticationPrincipal OAuth2User user) {
        return user.getName();
    }
}
```

The controller simply reads the already-authenticated principal rather than loading user information directly from the provider. Thus the main part of the example only needs `OAuth2User`, `OidcUser`, and `@AuthenticationPrincipal`.

In the `/oidc` endpoint, calling `getIdToken().getSubject()` confirms that the controller genuinely needs the OIDC API. The `/oidc-probe` endpoint lets us inspect type differences directly without depending on each project's exception-handling setup. This endpoint is for learning only; **never use `user == null` as an authorization policy** in a real application.

## 4. Minimal HTTP Protection Configuration for Principal Testing

To isolate the test target, we only need a `SecurityFilterChain` that checks authorities and applies Spring Security filters to `MockMvc`. The example uses a basic challenge for unauthenticated requests, while `oauth2Login()`/`oidcLogin()` create a mock `Authentication` for test requests.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@TestConfiguration(proxyBeanMethods = false)
class PrincipalTestSecurity {

    @Bean
    SecurityFilterChain testSecurityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/profile/private")
                    .hasAuthority("SCOPE_profile.read")
                .requestMatchers("/api/profile/**").authenticated()
                .anyRequest().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

Because this is **testing principal binding into the controller**, the sample configuration does not trigger a real OAuth2 login redirect flow. In a production application, `oauth2Login()` needs a client registration, authorization endpoint, redirect callback, token handler, and appropriate provider configuration. The `oauth2Login()` post-processor in MockMvc works **independently of whether the test executed those OAuth2/OIDC steps**.

If you build `MockMvc` manually via `MockMvcBuilders`, you must apply `springSecurity()` to wire the security filters and context. With Spring Boot `@WebMvcTest` or `@SpringBootTest + @AutoConfigureMockMvc`, verify that the intended filter chain is actually used, especially if the application has multiple `SecurityFilterChain` beans.

## 5. MockMvc: `oauth2Login()` Creates the Right `OAuth2User` Type

The following test focuses on the `sub` attribute. `oauth2Login()` from `spring-security-test` prepares an `OAuth2AuthenticationToken` with an `OAuth2User` principal; `attributes(...)` specifies the data the controller will read.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oauth2Login;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(controllers = PrincipalProfileController.class)
@Import(PrincipalTestSecurity.class)
class PrincipalProfileControllerTest {

    @Autowired
    MockMvc mvc;

    @Test
    void oauth2PrincipalIsInjectedIntoOAuth2UserParameter()
            throws Exception {
        mvc.perform(get("/api/profile/oauth2")
                .with(oauth2Login()
                    .attributes(attrs ->
                        attrs.put("sub", "oauth2-user-42"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.name").value("oauth2-user-42"))
            .andExpect(jsonPath("$.sub").value("oauth2-user-42"));
    }
}
```

The expected result is **HTTP 200**, with both `name` and `sub` equal to `oauth2-user-42`. The test confirms that Spring MVC receives an `OAuth2User` from the mock principal and reads the attribute we supplied.

Note that if a provider uses a name other than `sub` (such as `id` or `login`), you must instantiate `DefaultOAuth2User` with the appropriate `nameAttributeKey`; leaving the test on the default `sub` can miss mismatches between provider configuration and controller expectations.

## 6. MockMvc: `oidcLogin()` Creates an `OidcUser` with an ID Token

For endpoints needing `OidcUser.getIdToken()`, use `oidcLogin()`. The post-processor supplies a mock `OidcUser` along with an ID Token, UserInfo, and authorities; ID Token claims can be modified via `idToken(...)`.

Add the following case to `PrincipalProfileControllerTest`:

```java
@Test
void oidcPrincipalExposesIdTokenSubject() throws Exception {
    mvc.perform(get("/api/profile/oidc")
            .with(oidcLogin()
                .idToken(token ->
                    token.claim("sub", "oidc-user-77"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.name").value("oidc-user-77"))
        .andExpect(jsonPath("$.subject").value("oidc-user-77"));
}
```

Because `OidcUser` also implements `OAuth2User`, an OIDC request can still call an endpoint expecting `OAuth2User`:

```java
@Test
void oidcPrincipalAlsoSatisfiesOAuth2UserParameter()
        throws Exception {
    mvc.perform(get("/api/profile/oauth2")
            .with(oidcLogin()
                .idToken(token ->
                    token.claim("sub", "oidc-user-77"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.sub").value("oidc-user-77"));
}
```

These two cases verify both the **OIDC-specific behavior** and **compatibility** with `OAuth2User`. Do not infer the reverse: a pure OAuth 2.0 `OAuth2User` is not an `OidcUser`.

## 7. Wrong-Type Case: Resolver Returns `null` or Throws an Exception

By default, when `Authentication.getPrincipal()` is not assignable to the parameter type, `@AuthenticationPrincipal` resolves to **`null`**. For instance, `oauth2Login()` creates a `DefaultOAuth2User` and therefore cannot populate `OidcUser`.

Add test cases:

```java
@Test
void plainOAuth2PrincipalCannotSatisfyOidcUserParameter()
        throws Exception {
    mvc.perform(get("/api/profile/oidc-probe")
            .with(oauth2Login()))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.resolved").value(false));
}

@Test
void oidcPrincipalSatisfiesOidcUserParameter()
        throws Exception {
    mvc.perform(get("/api/profile/oidc-probe")
            .with(oidcLogin()))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.resolved").value(true));
}
```

This is a **type-diagnostic test**, not an access-control test for a real application. Both requests carry a mock `Authentication` and thus pass `.authenticated()`; the difference lies in the value passed to the controller by `AuthenticationPrincipalArgumentResolver`.

If a controller directly calls `user.getIdToken()` when `user == null`, application code will hit a `NullPointerException`. In MockMvc, the exception may propagate to the test rather than automatically mapping to a consistent HTTP status; do not blindly assert `401`, `403`, or `500` for that case.

You can configure the resolver to fail immediately on type mismatch:

```java
@GetMapping("/strict-oidc")
String strictOidc(
        @AuthenticationPrincipal(errorOnInvalidType = true)
        OidcUser user) {
    return user.getIdToken().getSubject();
}
```

When passing a `DefaultOAuth2User` to this endpoint, the resolver throws a **`ClassCastException`** because the principal is incompatible; in a MockMvc test, the exception may be wrapped by the framework before bubbling up. `errorOnInvalidType = true` is a mechanism to surface programming type mismatches, **not a replacement** for HTTP authorization rules. Access policies still belong in the security chain or method security.

## 8. Catching That `@WithMockUser` Is Unsuitable for OIDC Endpoints

A common mistake is writing:

```java
@Test
@WithMockUser(username = "oidc-user-77")
void controllerWorks() {
    // ...
}
```

`@WithMockUser` creates a `UsernamePasswordAuthenticationToken` with a `UserDetails` principal, providing neither `OidcIdToken` nor `OidcUserInfo`. Consequently, a controller expecting `OidcUser` will not receive the right principal simply because the username matches `sub`.

Illustrative test:

```java
import org.springframework.security.test.context.support.WithMockUser;

@Test
@WithMockUser(username = "oidc-user-77")
void withMockUserDoesNotSupplyOidcUser() throws Exception {
    mvc.perform(get("/api/profile/oidc-probe"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.resolved").value(false));
}
```

When the goal is testing **pure authorization** (`hasRole`, `hasAuthority`) and the code does not care about the principal type, `@WithMockUser` remains very useful. However, when a controller uses `OidcUser.getIdToken()`, `OAuth2User.getAttributes()`, or `@RegisteredOAuth2AuthorizedClient`, use the mocking tool matching that login mechanism.

MockMvc's `jwt()` also does not replace `oidcLogin()`: it uses `JwtAuthenticationToken` with a `Jwt` principal in an **OAuth2 Resource Server**, whereas OIDC login uses **`OAuth2AuthenticationToken` with `OidcUser`**. A JWT access token and an OIDC ID Token serve different roles even though both can be encoded as JWTs.

## 9. Adding Allow/Deny Tests by Authority

Having the right principal type is not enough to confirm the endpoint grants access. The `/api/profile/private` policy in the example configuration requires `SCOPE_profile.read`. Post-processors can grant specific authorities per request.

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;

@Test
void oauth2UserWithoutRequiredScopeIsForbidden() throws Exception {
    mvc.perform(get("/api/profile/private")
            .with(oauth2Login()))
        .andExpect(status().isForbidden());
}

@Test
void oauth2UserWithRequiredScopeCanAccess() throws Exception {
    mvc.perform(get("/api/profile/private")
            .with(oauth2Login().authorities(
                new SimpleGrantedAuthority("SCOPE_profile.read"))))
        .andExpect(status().isOk());
}

@Test
void oidcUserWithRequiredScopeCanAccess() throws Exception {
    mvc.perform(get("/api/profile/private")
            .with(oidcLogin().authorities(
                new SimpleGrantedAuthority("SCOPE_profile.read"))))
        .andExpect(status().isOk());
}

@Test
void unauthenticatedRequestIsRejected() throws Exception {
    mvc.perform(get("/api/profile/private"))
        .andExpect(status().isUnauthorized());
}
```

Here, requests using default `oauth2Login()` and `oidcLogin()` lack `SCOPE_profile.read`, so they receive `403`. When granted the right authority, they pass the permission check and reach the controller. The unauthenticated request receives `401` because the sample configuration enabled HTTP Basic challenge. With production `oauth2Login()`, an unauthenticated request may receive a **302 redirect** to the login initiation page; assert according to your application's actual configuration.

Distinguish clearly:

- **Authentication**: Which identity and principal does the request have?
- **Principal binding**: Does `@AuthenticationPrincipal` receive the right Java type?
- **Authorization**: Does that identity have the right authorities to access the endpoint?

A test asserting `status().isOk()` does not prove the principal had the expected type if the endpoint never actually uses the parameter. That is why the demo endpoints return `name`, `subject`, or the `resolved` flag read directly from the principal.

## 10. Customizing the Principal and Identifying Attribute

Some providers use the `preferred_username` claim as a display name while `sub` remains the technical identifier. You can build a custom `OidcUser` in tests to verify the application handles this properly:

```java
import java.time.Instant;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.oauth2.core.oidc.OidcIdToken;
import org.springframework.security.oauth2.core.oidc.user.DefaultOidcUser;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;

OidcIdToken idToken = OidcIdToken.withTokenValue("test-id-token")
    .issuedAt(Instant.now())
    .expiresAt(Instant.now().plusSeconds(600))
    .claim("sub", "oidc-100")
    .claim("preferred_username", "lan")
    .build();

OidcUser oidcUser = new DefaultOidcUser(
    AuthorityUtils.createAuthorityList("SCOPE_profile.read"),
    idToken,
    "preferred_username"
);

mvc.perform(get("/api/profile/oidc")
        .with(oidcLogin().oidcUser(oidcUser)))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.name").value("lan"))
    .andExpect(jsonPath("$.subject").value("oidc-100"));
```

This example verifies that `getName()` and `getIdToken().getSubject()` can differ; use `name` for display, while relying on `iss` + `sub` for durable account linking.

Likewise, with `DefaultOAuth2User` you can specify a `nameAttributeKey` matching the provider:

```java
import java.util.Map;
import org.springframework.security.oauth2.core.user.DefaultOAuth2User;
import org.springframework.security.oauth2.core.user.OAuth2User;

OAuth2User user = new DefaultOAuth2User(
    AuthorityUtils.createAuthorityList("SCOPE_profile.read"),
    Map.of("id", "account-88", "display_name", "Mai"),
    "id"
);

mvc.perform(get("/api/profile/oauth2")
        .with(oauth2Login().oauth2User(user)))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.name").value("account-88"));
```

In the sample `/oauth2` controller, `sub` does not exist on this principal, so the response returns `"(missing)"` via the missing-value branch. That is a sign to redesign identifier mapping if the provider uses `id`, not a bug in `oauth2Login()`. Real application code should use explicit provider configuration or a unified conversion layer.

### Using `@AuthenticationPrincipal` Expressions

The annotation supports SpEL expressions on the principal. For example:

```java
@GetMapping("/api/profile/email")
String email(
        @AuthenticationPrincipal(expression = "attributes['email']")
        String email) {
    return email;
}
```

This expression is suitable when both the principal and attribute structure are guaranteed. With a provider lacking `email`, the value may be `null`. Never treat the `email` attribute as synonymous with a verified email; if business logic needs verification, check the verification claim/status per OIDC policy.

## 11. Limitations of `oidcLogin()` and `oauth2Login()` in MockMvc

These post-processors construct a `SecurityContext` and an `OAuth2AuthorizedClient` for MVC tests. **They do not execute** the full Authorization Code flow, code-for-token exchange, ID Token signature/issuer/audience/nonce validation, or network calls to the provider.

| Purpose | Appropriate Test Approach |
| --- | --- |
| Controller receiving `OAuth2User` and reading attributes | `oauth2Login().attributes(...)` or `oauth2Login().oauth2User(...)` |
| Controller receiving `OidcUser` and reading ID Token | `oidcLogin().idToken(...)` or `oidcLogin().oidcUser(...)` |
| Testing wrong principal type | Endpoint observing `null`, or `errorOnInvalidType = true` in a controlled unit test |
| Testing authority-based policies | `oauth2Login().authorities(...)` / `oidcLogin().authorities(...)` |
| Testing redirect, callback, `state`, `nonce`, token exchange, and provider metadata | Integration test with a suitable mock OAuth2/OIDC authorization server |
| Testing Resource Server bearer JWT | `jwt()` for mock security context; bearer request with real decoder when verifying token validation |

Do not write an `oidcLogin()` test and conclude the OIDC ID Token signature has been checked. When you need to prove real OAuth2 login configuration, use integration tests for the callback and a test authorization server (without real credentials).

## 12. Connection to WebFlux and WebTestClient

In Reactive applications, the same principal-type rules apply: OIDC login creates `OidcUser`, while standard OAuth2 login creates `OAuth2User`. Spring Security provides `mockOidcLogin()` and `mockOAuth2Login()` for `WebTestClient` bound to a WebFlux application.

```java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockOidcLogin;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockOAuth2Login;

webTestClient.mutateWith(mockOidcLogin())
    .get().uri("/api/profile/oidc")
    .exchange()
    .expectStatus().isOk();

webTestClient.mutateWith(mockOAuth2Login())
    .get().uri("/api/profile/oauth2")
    .exchange()
    .expectStatus().isOk();
```

Reactive configuration must have a `SecurityWebFilterChain` and WebFlux authentication integration; do not use Servlet's `MockMvc` or `HttpSecurity` to test WebFlux. Those two mutators likewise mock login and the principal, and do not replace integration tests against a real OIDC provider.

## 13. Practice Exercise and Completion Criteria

Add a `GET /api/profile/display-name` endpoint returning the logged-in user's display name. For OAuth2 provider A, the name is in the `display_name` attribute; for OIDC provider B, the name is in `preferred_username` while the identifying subject is `sub`.

1. Write an `oauth2Login().oauth2User(...)` test using `DefaultOAuth2User` with identifying name `id` and attribute `display_name`.
2. Write an `oidcLogin().oidcUser(...)` test using `DefaultOidcUser` and verify both the display name and `getIdToken().getSubject()`.
3. Write a test using `oauth2Login()` sent to an `OidcUser`-only endpoint; explain why the parameter is `null` by default.
4. Write a `@WithMockUser` test to prove `UserDetails` is not an `OidcUser`, even when the username matches the `sub` claim.
5. Protect the endpoint with `SCOPE_profile.read`; verify missing authority gets `403`, present authority gets `200`, and unauthenticated requests are rejected per the configured entry point.

**Passing criteria:** distinguish `OAuth2User`, `OidcUser`, `UserDetails`, and `Jwt`; explain the `OidcUser extends OAuth2User` relationship; choose `oauth2Login()` or `oidcLogin()` to match the `@AuthenticationPrincipal` parameter; assert specific attributes/claims instead of only HTTP 200; and distinguish controller binding tests from full OAuth2/OIDC authorization flow tests.

### References

- [Spring Security — Testing OAuth 2.0 with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `oauth2Login()`, `oidcLogin()`, customizing attributes, ID Token, and custom principals.
- [Spring Security — Spring MVC Integration](https://docs.spring.io/spring-security/reference/servlet/integrations/mvc.html): how `@AuthenticationPrincipal` resolves principals from `SecurityContext`.
- [Spring Security — Testing OAuth 2.0 for Reactive](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html): `mockOAuth2Login()` and `mockOidcLogin()` with `WebTestClient`.
