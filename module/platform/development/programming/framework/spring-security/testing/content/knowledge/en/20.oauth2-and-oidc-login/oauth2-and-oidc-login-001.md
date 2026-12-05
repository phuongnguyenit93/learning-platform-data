# `oauth2Login` in MockMvc and the `OAuth2User` Principal

## 1. Lesson Objectives

A Spring Security application can log users in through an external OAuth2 provider. After a successful login, Spring Security creates an authentication representing the OAuth2 user and sets a principal for controllers, services, or authorization policies to use. In Servlet applications, the common principal for the OAuth2 Login flow is **`OAuth2User`**.

When testing a controller that expects this principal, `@WithMockUser` is not suitable: that annotation creates a Spring Security `User` principal, not an `OAuth2User`. Spring Security Test provides the **`oauth2Login()`** request post-processor to build a mock OAuth2 login authentication for each `MockMvc` request.

This lesson belongs to the **OAuth2 and OIDC Login** chapter of the **SPRING_SECURITY_TESTING** module. The module focuses on verifying authentication, authorization, and real HTTP protection using `spring-security-test` in Servlet and Reactive applications; learners use `MockMvc`, `WebTestClient`, `SecurityContext`, `@WithMockUser`, and JWT/OAuth2/OIDC mocking tools to test allowed and denied cases.

After this lesson, you will be able to:

- Explain how `oauth2Login()` creates an `OAuth2AuthenticationToken` with an `OAuth2User` principal.
- Use `MockMvc` to attach attributes and authorities to a mock OAuth2 identity.
- Read the principal using `@AuthenticationPrincipal OAuth2User`.
- Understand the role of `nameAttributeKey` and `OAuth2User.getName()`.
- Test endpoints that require authentication and endpoints that require specific authorities.
- Distinguish testing controllers with an OAuth2 principal from testing the authorization code flow and communication with a real Identity Provider.
- Recognize the differences between OAuth2 Login and OIDC Login.

## 2. What Objects Does OAuth2 Login Create?

After a successful OAuth2 Login, Spring Security represents the user's identity with an `OAuth2AuthenticationToken`. This token holds a principal implementing `OAuth2User`, the authorities, and the registration ID of the client used.

```text
OAuth2 Login succeeds
        |
        v
OAuth2AuthenticationToken
   |          |                 |
   |          |                 +-- authorizedClientRegistrationId
   |          |
   |          +-- authorities: GrantedAuthority
   |
   +-- principal: OAuth2User
             |
             +-- getName()
             +-- getAttributes()
             +-- getAuthorities()
```

Key components:

| Component | Meaning |
| --- | --- |
| `OAuth2AuthenticationToken` | Authentication representing a user logged in via OAuth2 Login |
| `OAuth2User` | Principal containing the name and attributes provided by the OAuth2 User Service |
| `OAuth2User.getName()` | Returns the value of the attribute configured as the username |
| `OAuth2User.getAttributes()` | Map of attributes received from the UserInfo endpoint or corresponding principal source |
| `OAuth2User.getAuthorities()` | Authorities granted to the principal |
| `getAuthorizedClientRegistrationId()` | ID of the OAuth2 client configuration used for login |

With OAuth2 Login, attributes depend on the provider. You should not assume every provider returns `sub`, `email`, or `name`; the application must know which attributes are in the provider's contract.

### OAuth2User and OidcUser

`OidcUser` is a specialized principal type for OpenID Connect that also extends `OAuth2User`. Pure OAuth2 Login typically provides `OAuth2User`; when logging in with OIDC, the principal also includes ID Token information and OIDC concepts such as `OidcIdToken`.

| Flow | Common Principal | Test Tool |
| --- | --- | --- |
| OAuth2 Login | `OAuth2User` | `oauth2Login()` |
| OpenID Connect Login | `OidcUser` | `oidcLogin()` |

If a controller only requires `OAuth2User`, an `OidcUser` also satisfies this type because of the inheritance relationship. However, if the controller needs to read the ID Token or OIDC-specific claims, test with `oidcLogin()` and an `OidcUser` principal.

## 3. oauth2Login() in Spring Security Test

With MockMvc, the request post-processor is provided via static import:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.oauth2Login;
```

Direct usage:

```java
mockMvc.perform(get("/profile")
        .with(oauth2Login()))
    .andExpect(status().isOk());
```

`oauth2Login()` builds a mock OAuth2 login authentication and attaches it to the test request. As a result, the request enters the security filter chain with the OAuth2 identity already established. This is how you test controllers and authorization after a user has logged in.

The request post-processor lets you customize the parts commonly needed in tests:

```java
mockMvc.perform(get("/profile")
        .with(oauth2Login()
                .attributes(attributes -> {
                    attributes.put("sub", "user-123");
                    attributes.put("name", "Mai Nguyen");
                    attributes.put("email", "mai@example.test");
                })
                .authorities(
                    new SimpleGrantedAuthority("report:read")
                )))
    .andExpect(status().isOk());
```

In this example:

- `attributes(...)` supplies the `OAuth2User` principal data.
- `authorities(...)` supplies the `GrantedAuthority` instances used in authorization policies.
- `oauth2Login()` creates a mock OAuth2 authentication for the request.

These attributes and authorities are provided by the test. They are not fetched from a real UserInfo endpoint while the request runs.

## 4. nameAttributeKey and OAuth2User.getName()

An `OAuth2User` needs to know which attribute serves as the identifying name. The OAuth2 client configuration specifies this key via `userNameAttributeName` in the UserInfo endpoint section of `ClientRegistration`.

For example, suppose a provider returns:

```json
{
  "sub": "user-123",
  "name": "Mai Nguyen",
  "email": "mai@example.test"
}
```

If `userNameAttributeName("sub")` is configured, then:

```java
oauth2User.getName();                 // "user-123"
oauth2User.getAttribute("name");      // "Mai Nguyen"
oauth2User.getAttribute("email");     // "mai@example.test"
```

`getName()` does not necessarily return the display `name` field. It returns the value of the configured identifying attribute. This matters when a controller uses `principal.getName()` as the user key or when the application maps to an internal account.

In tests, `attributes` must contain the corresponding identifying key. If a provider uses `id` instead of `sub`, the client configuration and test data must also match:

```java
// ClientRegistration uses userNameAttributeName("id")
attributes.put("id", "partner-456");
attributes.put("display_name", "Partner Mai");
```

Do not write a test with `sub` and expect `getName()` to automatically infer a value from `email` or `name` if `ClientRegistration` is configured with a different key.

## 5. Configuring an OAuth2 Client for the Test Context

When the security chain enables `oauth2Login()`, the application needs a `ClientRegistrationRepository` to manage OAuth2 client configurations. In tests, you can register a mock client with endpoints dedicated to the example. The URLs below are placeholders only; the `oauth2Login()` request post-processor does not call them to perform a login.

```java
@TestConfiguration
class OAuth2ClientTestConfiguration {

    @Bean
    ClientRegistrationRepository clientRegistrationRepository() {
        ClientRegistration testRegistration =
                ClientRegistration.withRegistrationId("test")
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
                        .scope("profile", "email")
                        .authorizationUri(
                                "https://idp.example.test/oauth2/authorize"
                        )
                        .tokenUri(
                                "https://idp.example.test/oauth2/token"
                        )
                        .userInfoUri(
                                "https://idp.example.test/userinfo"
                        )
                        .userNameAttributeName("sub")
                        .clientName("Test Identity Provider")
                        .build();

        return new InMemoryClientRegistrationRepository(testRegistration);
    }
}
```

Key imports:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.registration.InMemoryClientRegistrationRepository;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;
```

The mock client registration supplies the configuration required by the `oauth2Login()` filter chain. Real provider client IDs, secrets, or endpoints are not needed in authorization tests using the request post-processor.

## 6. Sample SecurityFilterChain and Controller

We will build two endpoints:

- `GET /profile`: requires an authenticated OAuth2 user.
- `GET /reports`: requires the `report:read` authority.

### 6.1. Security Configuration

```java
@Configuration
class OAuth2LoginSecurityConfig {

    @Bean
    SecurityFilterChain oauth2LoginFilterChain(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/profile").authenticated()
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

Here `authenticated()` requires an authenticated identity; `hasAuthority("report:read")` checks the exact authority string. OAuth2 Login is enabled with `oauth2Login`.

### 6.2. Controller Accepting OAuth2User

```java
record OAuth2ProfileResponse(
        String subject,
        String displayName,
        String email,
        String registrationId
) {}

@RestController
class OAuth2ProfileController {

    @GetMapping("/profile")
    OAuth2ProfileResponse profile(
            @AuthenticationPrincipal OAuth2User principal,
            Authentication authentication) {

        OAuth2AuthenticationToken oauth2Authentication =
                (OAuth2AuthenticationToken) authentication;

        return new OAuth2ProfileResponse(
                principal.getName(),
                principal.getAttribute("name"),
                principal.getAttribute("email"),
                oauth2Authentication.getAuthorizedClientRegistrationId()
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
import org.springframework.security.oauth2.core.user.OAuth2User;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
```

The controller uses `@AuthenticationPrincipal` to obtain the `OAuth2User` principal. The `Authentication` parameter gives access to the current token and registration ID. In a real application, you should handle cases where a provider does not return an optional attribute like `email`; the example above assumes the test supplies all fields to be returned.

## 7. Testing the OAuth2User Principal with MockMvc

### 7.1. Configuring the Test Slice

```java
@WebMvcTest(OAuth2ProfileController.class)
@Import({
    OAuth2LoginSecurityConfig.class,
    OAuth2ClientTestConfiguration.class
})
class OAuth2LoginMockMvcTest {

    @Autowired
    MockMvc mockMvc;
}
```

Imports:

```java
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.servlet.MockMvc;
```

`@WebMvcTest` creates an MVC slice; therefore you must load the security configuration and the client registration repository used for OAuth2 Login. If the test context already provides these beans from another configuration, do not declare duplicates.

### 7.2. Providing Attributes and Verifying the Response

```java
@Test
void oauth2UserAttributesReachController() throws Exception {
    mockMvc.perform(get("/profile")
            .with(oauth2Login()
                    .attributes(attributes -> {
                        attributes.put("sub", "user-123");
                        attributes.put("name", "Mai Nguyen");
                        attributes.put("email", "mai@example.test");
                    })))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.subject").value("user-123"))
            .andExpect(jsonPath("$.displayName").value("Mai Nguyen"))
            .andExpect(jsonPath("$.email").value("mai@example.test"))
            .andExpect(jsonPath("$.registrationId").value("test"));
}
```

The request post-processor creates an OAuth2 principal with the supplied attributes. The controller receives the principal via `@AuthenticationPrincipal OAuth2User` and returns the corresponding data. This is an integration check across the request, Spring Security filter chain, argument resolver, and controller.

### 7.3. Verifying Authentication

You can use a result matcher to verify that the request was authenticated:

```java
mockMvc.perform(get("/profile")
        .with(oauth2Login()
                .attributes(attributes ->
                        attributes.put("sub", "user-123"))))
    .andExpect(status().isOk())
    .andExpect(authenticated());
```

Static import:

```java
import static org.springframework.security.test.web.servlet.result
        .SecurityMockMvcResultMatchers.authenticated;
```

This matcher verifies that the request was processed with an authenticated `Authentication`. If you need to verify the exact principal and registration ID, assert the values used by the controller or write a matcher tailored to `OAuth2AuthenticationToken`.

## 8. Testing OAuth2 Login Authorities

`OAuth2User` holds a list of `GrantedAuthority`. With the request post-processor, a test can specify authorities to verify policies:

```java
@Test
void oauth2UserWithReportReadCanAccessReports() throws Exception {
    mockMvc.perform(get("/reports")
            .with(oauth2Login()
                    .attributes(attributes ->
                            attributes.put("sub", "user-123"))
                    .authorities(
                            new SimpleGrantedAuthority("report:read")
                    )))
            .andExpect(status().isOk())
            .andExpect(content().string("reports"));
}
```

And the missing-authority case:

```java
@Test
void oauth2UserWithoutReportReadIsForbidden() throws Exception {
    mockMvc.perform(get("/reports")
            .with(oauth2Login()
                    .attributes(attributes ->
                            attributes.put("sub", "user-123"))))
            .andExpect(status().isForbidden());
}
```

Imports:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
```

In the example, the first test explicitly grants `report:read`; the second test uses the default authorities of the OAuth2 login test helper and lacks that business authority. Because the policy requires the exact `report:read` authority, the second request is denied.

**Do not assume roles or scopes are inferred automatically from claim names.** If the application wants a `roles: ["REPORT_READER"]` claim to become `ROLE_REPORT_READER`, or a `reports.read` scope to become a custom authority, the application must configure the appropriate mapping. `oauth2Login().authorities(...)` supplies authorities directly for the test and can bypass production mapping logic; therefore, test the mapper or `OAuth2UserService` separately when you want to verify claim-to-authority conversion.

## 9. Distinguishing OAuth2User Attributes from Access Token Scopes

OAuth2 Login typically retrieves user information from the UserInfo endpoint or a corresponding principal source. Attributes describe the user, for example:

```json
{
  "sub": "user-123",
  "name": "Mai Nguyen",
  "email": "mai@example.test"
}
```

Scopes issued for an access token describe the scope the client is permitted to access. They do not automatically equate to user roles. Converting scopes or claims into `GrantedAuthority` depends on application configuration and policy.

| Data | Example | Role |
| --- | --- | --- |
| OAuth2User attribute | `email = mai@example.test` | Profile information |
| OAuth2User name attribute | `sub = user-123` | Principal identifier per configuration |
| GrantedAuthority | `ROLE_REPORT_READER` | Authority used in authorization |
| OAuth2 access token scope | `reports.read` | Scope granted to the access token |

Do not write a test that only sets `role = "ADMIN"` as an attribute and expects `hasRole("ADMIN")` to allow access automatically. If the application has a mapper, test the mapper and authorization separately. In pure authorization tests, specify the exact authority using `.authorities(new SimpleGrantedAuthority("ROLE_ADMIN"))`.

## 10. Customizing the Name Attribute per ClientRegistration

Each OAuth2 provider may use a different identifying key. For example:

```java
ClientRegistration partnerRegistration =
        ClientRegistration.withRegistrationId("partner")
                .clientId("partner-client")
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
                .scope("profile")
                .authorizationUri(
                        "https://partner.example.test/oauth2/authorize"
                )
                .tokenUri("https://partner.example.test/oauth2/token")
                .userInfoUri("https://partner.example.test/userinfo")
                .userNameAttributeName("id")
                .clientName("Partner")
                .build();
```

With this registration, the principal uses `id` as its name:

```java
attributes.put("id", "partner-456");
attributes.put("display_name", "Partner Mai");
```

When testing multiple providers, pass the corresponding registration to the request post-processor:

```java
mockMvc.perform(get("/profile")
        .with(oauth2Login()
                .clientRegistration(partnerRegistration)
                .attributes(attributes -> {
                    attributes.put("id", "partner-456");
                    attributes.put("display_name", "Partner Mai");
                })))
    .andExpect(status().isOk());
```

Then the principal is built according to the `ClientRegistration` with `userNameAttributeName("id")`. Make sure `attributes` contains the configured name attribute. Otherwise, creating `DefaultOAuth2User` may fail or `getName()` will not reflect the identifier the application expects.

## 11. @WithMockUser Does Not Replace oauth2Login()

These two ways of creating authentication have different purposes:

| Approach | Principal | Authentication |
| --- | --- | --- |
| `@WithMockUser(username = "mai")` | Spring Security `User` | `UsernamePasswordAuthenticationToken` |
| `.with(oauth2Login())` | `OAuth2User` | `OAuth2AuthenticationToken` |

If a controller has:

```java
@GetMapping("/profile")
String profile(@AuthenticationPrincipal OAuth2User principal) {
    return principal.getName();
}
```

then a test with `@WithMockUser` does not create a principal of the right type. Depending on the resolver configuration and parameter, the controller may receive `null` or fail when using the principal. Use `oauth2Login()` for endpoints that require an OAuth2 principal.

Conversely, if an endpoint only checks `hasRole("ADMIN")` and does not depend on the principal type, `@WithMockUser(roles = "ADMIN")` may be sufficient for authorization tests. You do not need to use the OAuth2 helper for every endpoint just because the application enables OAuth2 Login.

## 12. What Does oauth2Login() Test and What Does It Not Test?

`oauth2Login()` sets up a mock authentication. It helps verify:

- The controller receives the right `OAuth2User` type.
- `getName()` and `getAttribute(...)` are used properly.
- Authorization based on OAuth2 authentication authorities.
- How the application handles the registration ID and principal according to test configuration.
- HTTP responses when an OAuth2 user has or lacks permissions.

It does not execute the authorization code flow with an Identity Provider. Specifically, the helper does not prove:

- The browser is redirected to the right authorization endpoint.
- `state` is generated and verified against CSRF in the callback.
- The authorization code is exchanged at the token endpoint.
- Client authentication using a client secret or private key works.
- The access token is retrieved and stored properly.
- The UserInfo endpoint is called and the response data is parsed properly.
- The production `OAuth2UserService` or `GrantedAuthoritiesMapper` works correctly.

| Goal | Appropriate Test Approach |
| --- | --- |
| Controller using `OAuth2User` | `oauth2Login()` + MockMvc |
| Authority-based authorization | `oauth2Login().authorities(...)` |
| Mapping UserInfo attributes to a principal | Test `OAuth2UserService` or the OAuth2 Login flow with a mock UserInfo endpoint |
| Mapping roles/claims to authorities | Test `GrantedAuthoritiesMapper` and login configuration |
| Redirect, state, and callback | Integration test with a mock Identity Provider |
| Code exchange and token response | Mock token endpoint or test IdP |
| Real client secret, token, and UserInfo | Integration test with a provider sandbox or mock server |

To verify the full flow, you can use a mock Identity Provider or a sandbox in the test environment. In that setup, the test sends a request to initiate login, follows redirects/callbacks, verifies `state`, and observes token exchange. Do not use production credentials or call a real provider in unit tests.

## 13. OAuth2 Login and OIDC Login Do Not Use the Same Principal

OpenID Connect extends OAuth2 with a user identity layer and an ID Token. When a provider supports OIDC and the client requests the `openid` scope, Spring Security uses an OIDC-specific authentication/principal.

| Characteristic | OAuth2 Login | OIDC Login |
| --- | --- | --- |
| Principal | `OAuth2User` | `OidcUser` (extends `OAuth2User`) |
| Profile information | OAuth2 UserInfo attributes | OIDC claims from ID Token/UserInfo |
| ID Token | Not a required part of pure OAuth2 Login | Present |
| Test helper | `oauth2Login()` | `oidcLogin()` |

If a controller accepts `OAuth2User`, both principal types can be compatible. If a controller accepts `OidcUser` or accesses `getIdToken()`, use `oidcLogin()` to test the right contract.

Separate OIDC test example:

```java
mockMvc.perform(get("/oidc-profile")
        .with(oidcLogin()
                .idToken(token -> token
                        .subject("user-123")
                        .claim("email", "mai@example.test")
                )))
    .andExpect(status().isOk());
```

Do not use `oauth2Login()` test results to conclude that an ID Token or OIDC nonce has been verified.

## 14. Testing Anonymous Requests and the OAuth2 Login Entry Point

For endpoints requiring authentication, a request without an identity may be redirected to the OAuth2 login page. If there is only one client registration, the default login page may send the user to the corresponding authorization request initiation endpoint.

The exact behavior depends on configuration:

- OAuth2 Login may redirect clients to `/oauth2/authorization/{registrationId}`.
- An API application may configure an entry point that returns `401`.
- An application may use a custom login page.

Therefore, when testing an unauthenticated request, check which entry point is configured and assert the corresponding status/Location. `@WithAnonymousUser` creates an anonymous token to test the context; sending a request without `oauth2Login()` is what checks entry point behavior when authentication is missing in MockMvc.

## 15. WebFlux and WebTestClient

The `oauth2Login()` presented in this lesson is a **MockMvc** request post-processor, intended for Servlet applications. WebFlux uses `WebTestClient` and Spring Security Reactive Test configurers; do not pass a MockMvc request post-processor to a Reactive client.

If an application has both Servlet and Reactive components:

- Use `oauth2Login()` in MockMvc tests to construct an OAuth2 principal for MVC controllers.
- Use the corresponding OAuth2 login configurer from `SecurityMockServerConfigurers` in `WebTestClient` when supported by your Spring Security version and when testing Reactive OAuth2 authorization.
- Verify `OAuth2User` or `OidcUser` through Reactive endpoints within the Reactor Context.
- Use separate integration tests when you need to verify redirects, callbacks, the token endpoint, and the UserInfo endpoint in a real flow.

Do not rely on `SecurityContextHolder` under the assumption that the Reactive context always lives on the current thread. Verify results via `WebTestClient` and the Reactive security filter chain configuration.

## 16. Common Pitfalls

| Symptom | Cause | Solution |
| --- | --- | --- |
| Controller expects `OAuth2User` but test uses `@WithMockUser` | Actual principal is Spring `User`, not `OAuth2User` | Use `oauth2Login()` |
| `OAuth2User.getName()` is wrong | Name attribute key does not match registration configuration | Check `userNameAttributeName` and test attributes |
| `ClientRegistrationRepository` not found | Test context has not loaded OAuth2 client config | Import or configure the repository in the test |
| Endpoint returns `403` even though OAuth2 principal is present | Authentication exists but lacks the required authority | Grant the right authority or check the mapper |
| Attribute `role = ADMIN` fails `hasRole("ADMIN")` | Claims do not automatically become `ROLE_ADMIN` | Configure and test an authority mapper |
| Test helper succeeds but production callback fails | Helper bypasses the authorization code flow | Write an integration test with a mock/test IdP |
| Access token not found on principal | `OAuth2User` is not where access tokens are stored | Use the appropriate authorized client mechanism |
| `oauth2Login()` used for controller requiring `OidcUser` | Test creates `OAuth2User` instead of an OIDC principal | Use `oidcLogin()` |
| WebFlux test does not receive context | Wrongly using MockMvc helper or missing Reactive integration | Use `WebTestClient` and Reactive security configurer |
| Anonymous request gets a redirect instead of 401 | OAuth2 Login entry point redirects to the IdP | Assert status and Location according to configuration |

When debugging, check in order: **Authentication type → principal type → name attribute → authorities → security matcher → entry point**. This helps separate principal errors, authority mapping errors, and OAuth2 Login configuration errors.

## 17. Practice Exercises

An application uses OAuth2 Login with a provider whose UserInfo is:

```json
{
  "sub": "staff-100",
  "name": "Mai Nguyen",
  "email": "mai@example.test"
}
```

Endpoints:

- `GET /profile`: requires authentication and returns subject, name, and email.
- `GET /reports`: requires authority `report:read`.
- `POST /reports/approve`: requires `report:approve` and a valid CSRF token.

Complete the following tasks:

1. Create a `ClientRegistrationRepository` for tests with `userNameAttributeName("sub")`.
2. Configure a `SecurityFilterChain` with `oauth2Login()` enabled.
3. Write a controller accepting `@AuthenticationPrincipal OAuth2User` and returning attributes.
4. Use `oauth2Login().attributes(...)` to verify the profile response.
5. Use `oauth2Login().authorities(new SimpleGrantedAuthority("report:read"))` to verify that GET reports is allowed.
6. Remove the `report:read` authority and confirm the request is denied.
7. Grant `report:approve` and a valid CSRF token to test POST approval.
8. Change the name attribute key to `id`, update the registration and test data, and verify `OAuth2User.getName()`.
9. Compare `oauth2Login()` with `oidcLogin()`; identify when a controller needs `OidcUser`.
10. Write an integration test with a mock Identity Provider to verify redirect, `state`, callback, and token exchange; explain why these steps are not tested by the request post-processor.

**Self-check question:** If an `oauth2Login()` test returns `200` for `GET /profile`, can you conclude that the application has successfully exchanged the authorization code and called the UserInfo endpoint? **No.** The test helper creates a mock authentication and principal directly. To verify communication steps with the Identity Provider, you need an integration test for the OAuth2 authorization code flow.

## 18. Key Takeaways

`oauth2Login()` in Spring Security Test creates an `OAuth2AuthenticationToken` with an `OAuth2User` principal for MockMvc requests. Use `attributes(...)` to supply user data and `authorities(...)` to test authorization policies; `OAuth2User.getName()` depends on the name attribute key in `ClientRegistration`. `@WithMockUser` creates a different principal type and therefore cannot replace the OAuth2 login helper when a controller requires `OAuth2User`.

The request post-processor tests controllers and authorization after an identity has been established. It does not perform redirects, state validation, authorization code exchange, token validation, or real UserInfo endpoint calls. When you need to verify those steps, use an integration test with a mock Identity Provider or sandbox; for an OIDC principal and ID Token, use `oidcLogin()` to test the corresponding principal.
