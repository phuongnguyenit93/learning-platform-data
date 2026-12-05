# The `OAuth2AuthenticationToken` Object and Registration Name

## 1. Why Understand `OAuth2AuthenticationToken`?

When a Spring Security application allows users to log in through GitHub, Google, or an enterprise OpenID Connect (OIDC) provider, the authentication stored in `SecurityContext` after a successful login is typically an **`OAuth2AuthenticationToken`**. This object holds the authenticated identity, the user's authorities, and the **client registration name** that was used.

In testing within the `SPRING_SECURITY_TESTING` module, learners use `spring-security-test`, `MockMvc`, `WebTestClient`, and mock authentications to confirm that the application properly distinguishes users, login providers, and HTTP permissions. For the **Servlet OAuth2/OIDC Login** flow, two questions are especially important:

1. What information does `OAuth2AuthenticationToken` represent, and how does it differ from an access token or an ID token?
2. What value does `getAuthorizedClientRegistrationId()` return, and how should you assert that value when using `oauth2Login()` or `oidcLogin()` in MockMvc?

The running example uses two registrations: `github` for OAuth2 login and `corp-oidc` for OIDC login. A `GET /api/session` endpoint will return the registration name and principal name for tests to assert.

## 2. Nature of `OAuth2AuthenticationToken`

`OAuth2AuthenticationToken` is an `Authentication` implementation extending `AbstractAuthenticationToken`, typically created during **OAuth2/OIDC login** in Spring Security. Key members:

| Member / API | Meaning | Example |
| --- | --- | --- |
| `getPrincipal()` | The OAuth2 user object created after login; of type `OAuth2User` or `OidcUser` | `DefaultOAuth2User`, `DefaultOidcUser` |
| `getName()` | Identifying name of the principal per `OAuth2User.getName()` strategy | `"u-42"`, `"employee-9"` |
| `getAuthorities()` | List of authorities contained in the authentication | `OAUTH2_USER`, `OIDC_USER`, or mapped permissions |
| `isAuthenticated()` | Flag indicating whether the authentication is marked authenticated | `true` after successful login |
| **`getAuthorizedClientRegistrationId()`** | **Registration key of the client used for login** | `"github"`, `"corp-oidc"` |

The word **`Authentication`** in the class name reflects the current user's authentication state. It is **not** an object holding a raw access token string and is **not** a `JwtAuthenticationToken` typically created by an **OAuth2 Resource Server** when receiving a Bearer JWT.

~~~mermaid
flowchart TD
    A["Login via OAuth2 / OIDC"] --> B["OAuth2AuthenticationToken"]
    B --> C["principal: OAuth2User or OidcUser"]
    B --> D["authorities: Collection<GrantedAuthority>"]
    B --> E["registrationId: github / corp-oidc"]
    B --> F["name: OAuth2User.getName()"]
    G["OAuth2AuthorizedClient"] --> H["clientRegistration"]
    G --> I["accessToken and possibly refreshToken"]
    E -. "Linkage key when looking up authorized client" .-> G
~~~

### 2.1. Distinguishing Three Easily Confused Objects

**`OAuth2AuthenticationToken`** represents the user's logged-in identity. It holds `principal`, `authorities`, and `authorizedClientRegistrationId`. An HTTP request after login can access this object via `Authentication` or `SecurityContextHolder`.

**`ClientRegistration`** is the configuration for an **OAuth2 client application**: `registrationId`, `clientId`, `clientSecret`, `authorizationGrantType`, provider endpoints, scopes, redirect URI, etc. An application can have multiple `ClientRegistration`s even if they point to the same provider.

**`OAuth2AuthorizedClient`** holds information about a client authorized on behalf of a principal, including `ClientRegistration`, principal name, `OAuth2AccessToken`, and possibly `OAuth2RefreshToken`. It is typically managed by `OAuth2AuthorizedClientRepository` or `OAuth2AuthorizedClientService`. Having an `OAuth2AuthenticationToken` does not automatically guarantee that a test exchanged an authorization code for a real access token.

| Question | Where to Read From? |
| --- | --- |
| Who is logged in? | `OAuth2AuthenticationToken.getPrincipal()` and `getName()` |
| Which registration was used? | `getAuthorizedClientRegistrationId()` |
| What is the client ID configured with the provider? | `ClientRegistration.getClientId()` |
| What is the access token for calling downstream APIs? | `OAuth2AuthorizedClient.getAccessToken()` |
| Which `sub` and `iss` claims does an OIDC user have? | `OidcUser.getIdToken()` and related claims |

## 3. What Is `registrationId`?

`registrationId` is **the key name configured by the application for an OAuth2/OIDC client**, not the username, not the `client_id` issued by the Identity Provider, and not the `iss` or `sub` claim value.

Illustrative Spring Boot configuration:

~~~yaml
spring:
  security:
    oauth2:
      client:
        registration:
          github:
            client-id: example-github-client
            client-secret: example-github-secret
            scope: read:user
          corp-oidc:
            provider: corp-provider
            client-id: example-corp-client
            client-secret: example-corp-secret
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope: openid,profile,email
        provider:
          corp-provider:
            issuer-uri: https://identity.example.test
~~~

This configuration is for explaining registration names; domains and secrets are sample values only, not for real connections. The two keys under `registration` are **`github`** and **`corp-oidc`**; the `corp-provider` key under `provider` is just the provider configuration name referenced by the registration.

Typically Spring Security uses default paths:

- `GET /oauth2/authorization/github` to initiate login with the `github` registration.
- `GET /oauth2/authorization/corp-oidc` to initiate login with the `corp-oidc` registration.
- `/login/oauth2/code/{registrationId}` is the redirect URI template for handling the authorization code callback when the default configuration is used.

`OAuth2AuthenticationToken.getAuthorizedClientRegistrationId()` indicates which registration was bound to the login result, such as `github`. This value remains `github` regardless of whether user info comes from `id`, `login`, `name`, or `email`.

### 3.1. Registration Name Is Not Identical to Provider

An application can define two registrations `github-personal` and `github-work`, both using the same GitHub provider but with different client IDs, scopes, or policies. After login, `getAuthorizedClientRegistrationId()` returns the exact `github-personal` or `github-work` respectively; **it does not normalize to `github`**.

Conversely, `corp-oidc` may use a provider configured under `corp-provider`; `getAuthorizedClientRegistrationId()` still returns `corp-oidc`, not `corp-provider`.

## 4. OAuth2 Principal and OIDC Principal

Both login types typically use the same `OAuth2AuthenticationToken` class, but **different principal types**.

### 4.1. OAuth2 Login

A standard OAuth2 login creates a principal of type `OAuth2User` (such as `DefaultOAuth2User`). The principal has attributes from the user-info endpoint and a key configured as the username.

~~~java
OAuth2AuthenticationToken auth = /* obtained from SecurityContext */;
OAuth2User oauth2User = auth.getPrincipal();

String registrationId = auth.getAuthorizedClientRegistrationId();
String principalName = auth.getName();
Map<String, Object> attributes = oauth2User.getAttributes();
~~~

With GitHub, some configurations use the `id` attribute as the principal name; for example, `principalName = "u-42"`. In mock tests, this name is determined by the `OAuth2User` constructed for the test.

### 4.2. OIDC Login

OIDC adds an identity authentication layer on top of OAuth2. The principal is typically `OidcUser`, which extends `OAuth2User` and gives access to `OidcIdToken` along with user info (if present).

~~~java
OAuth2AuthenticationToken auth = /* obtained from SecurityContext */;

if (auth.getPrincipal() instanceof OidcUser oidcUser) {
    String subject = oidcUser.getSubject();       // "sub" claim
    String issuer = oidcUser.getIdToken()
                            .getIssuer().toString();
    String registrationId = auth.getAuthorizedClientRegistrationId();
}
~~~

With OIDC, a user's identifier should be interpreted in the issuer's context; the `iss` and `sub` pair provides clearer identity context. `registrationId` is the **application's** client configuration name, not a signed claim inside the ID token.

| Aspect | OAuth2 Login | OIDC Login |
| --- | --- | --- |
| Authentication object after Servlet login | `OAuth2AuthenticationToken` | `OAuth2AuthenticationToken` |
| Principal type | `OAuth2User` | `OidcUser` |
| Attribute source | User info returned by provider | ID token and optionally UserInfo |
| Principal name | Depends on `userNameAttributeName` or custom principal | Usually `sub`, customizable |
| Registration name | `getAuthorizedClientRegistrationId()` | Also `getAuthorizedClientRegistrationId()` |
| Appropriate MockMvc helper | `oauth2Login()` | `oidcLogin()` |

**Do not infer OIDC solely from the registration name.** A registration with `oidc` in its name does not prove the request went through ID token verification. When using mock tests, take special care to distinguish fake data from real authentication protocol execution.

## 5. Constructing `OAuth2AuthenticationToken` Manually to Understand Each Field

The short snippet below is a Java-level illustration, not an HTTP login:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.client.authentication.OAuth2AuthenticationToken;
import org.springframework.security.oauth2.core.user.DefaultOAuth2User;
import org.springframework.security.oauth2.core.user.OAuth2User;

OAuth2User principal = new DefaultOAuth2User(
        List.of(new SimpleGrantedAuthority("OAUTH2_USER")),
        Map.of("id", "u-42", "login", "learner"),
        "id");

OAuth2AuthenticationToken authentication = new OAuth2AuthenticationToken(
        principal,
        principal.getAuthorities(),
        "github");

assert authentication.getAuthorizedClientRegistrationId().equals("github");
assert authentication.getName().equals("u-42");
assert authentication.getPrincipal() == principal;
assert authentication.isAuthenticated();
~~~

The two strings `"github"` and `"u-42"` come from **two different sources**. `"github"` is the registration ID passed to the constructor; `"u-42"` is the value of the `id` attribute per `DefaultOAuth2User`'s naming convention. Changing the username does not change the registration ID; changing the registration ID does not change the principal.

In a real application, authentication must be produced by a successfully verified OAuth2/OIDC Login flow. Never put the constructor above in a controller to self-authenticate a user from HTTP parameters.

## 6. Example Endpoint Reading `OAuth2AuthenticationToken`

Suppose the application has an internal Servlet API returning the authenticated login context:

~~~java
import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.client.authentication.OAuth2AuthenticationToken;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
class SessionController {

    @GetMapping("/api/session")
    Map<String, Object> session(Authentication authentication) {
        if (!(authentication instanceof OAuth2AuthenticationToken oauth2)) {
            throw new ResponseStatusException(
                    HttpStatus.UNAUTHORIZED, "OAuth2 login required");
        }

        return Map.of(
                "registrationId", oauth2.getAuthorizedClientRegistrationId(),
                "principalName", oauth2.getName(),
                "principalKind",
                    oauth2.getPrincipal() instanceof OidcUser ? "OIDC" : "OAuth2",
                "authenticated", oauth2.isAuthenticated());
    }
}
~~~

A minimal security chain configuration:

~~~java
@Configuration
@EnableWebSecurity
class LoginSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/session").authenticated()
                .anyRequest().permitAll())
            .oauth2Login(Customizer.withDefaults());
        return http.build();
    }
}
~~~

Configuration imports include `@Configuration`, `@Bean`, `@EnableWebSecurity`, `HttpSecurity`, `SecurityFilterChain`, and `Customizer`. For a production demo, a `ClientRegistrationRepository` and valid registrations must be supplied. **A security chain with `oauth2Login()` requires the repository bean to be registered when the application context starts**; merely creating a `ClientRegistration` inside a test method is not enough to replace this bean. Section 7 sets up both sample registrations and a test repository for `@SpringBootTest`.

Reference output when a mock user logs in via GitHub:

~~~json
{
  "registrationId": "github",
  "principalName": "u-42",
  "principalKind": "OAuth2",
  "authenticated": true
}
~~~

The example endpoint does not return access tokens, ID tokens, or secret data over HTTP. In a real application, expose only fields permitted by the API contract; do not assume all information on the principal is safe to return.

## 7. Testing `registrationId` with `MockMvc.oauth2Login()`

### 7.1. Preparing Dependencies and Sample Client Registrations

A Servlet Spring Boot example needs:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-client'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
~~~

In the integration test class, create a `ClientRegistration` with all fields needed for the test. The registration name is passed as a parameter to the factory:

~~~java
import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.core.AuthorizationGrantType;
import org.springframework.security.oauth2.core.ClientAuthenticationMethod;

static ClientRegistration registration(String registrationId, boolean oidc) {
    return ClientRegistration.withRegistrationId(registrationId)
            .clientId("example-client-id")
            .clientSecret("example-client-secret")
            .clientAuthenticationMethod(
                    ClientAuthenticationMethod.CLIENT_SECRET_BASIC)
            .authorizationGrantType(AuthorizationGrantType.AUTHORIZATION_CODE)
            .redirectUri("{baseUrl}/login/oauth2/code/{registrationId}")
            .scope(oidc
                    ? new String[] { "openid", "profile" }
                    : new String[] { "read:user" })
            .authorizationUri("https://identity.example.test/authorize")
            .tokenUri("https://identity.example.test/token")
            .userInfoUri("https://identity.example.test/userinfo")
            .userNameAttributeName(oidc ? "sub" : "id")
            .jwkSetUri("https://identity.example.test/jwks")
            .build();
}
~~~

The URLs here are mock values. The tests use `oauth2Login()` / `oidcLogin()`, so they **do not exchange authorization codes or call those URLs directly**. Do not use this factory as a production configuration.

### 7.2. Testing the Registration Name of OAuth2 Login

Create a mock principal named `u-42` and attach it to the `github` registration:

~~~java
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.client.registration.ClientRegistration;
import org.springframework.security.oauth2.core.user.DefaultOAuth2User;
import org.springframework.security.oauth2.core.user.OAuth2User;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.oauth2Login;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
@Import(OAuth2RegistrationTests.TestClientRegistrations.class)
class OAuth2RegistrationTests {

    @TestConfiguration(proxyBeanMethods = false)
    static class TestClientRegistrations {
        @Bean
        ClientRegistrationRepository clientRegistrationRepository() {
            return new InMemoryClientRegistrationRepository(
                    registration("github", false),
                    registration("corp-oidc", true));
        }
    }

    @Autowired
    MockMvc mockMvc;

    // Place the registration(...) method from section 7.1 in this test class.

    @Test
    void oauth2LoginCarriesRegistrationId() throws Exception {
        ClientRegistration github = registration("github", false);

        OAuth2User learner = new DefaultOAuth2User(
                List.of(new SimpleGrantedAuthority("OAUTH2_USER")),
                Map.of("id", "u-42", "login", "learner"),
                "id");

        mockMvc.perform(get("/api/session")
                    .with(oauth2Login()
                            .clientRegistration(github)
                            .oauth2User(learner)))
               .andExpect(status().isOk())
               .andExpect(jsonPath("$.authenticated").value(true))
               .andExpect(jsonPath("$.registrationId").value("github"))
               .andExpect(jsonPath("$.principalName").value("u-42"))
               .andExpect(jsonPath("$.principalKind").value("OAuth2"));
    }
}
~~~

In this test class, also import `org.springframework.boot.test.context.TestConfiguration`, `org.springframework.context.annotation.Bean`, `org.springframework.context.annotation.Import`, `org.springframework.security.oauth2.client.registration.ClientRegistrationRepository`, and `org.springframework.security.oauth2.client.registration.InMemoryClientRegistrationRepository`. `TestClientRegistrations` supplies the repository bean for the security chain when the application does not already have one; **if the test context already configures a real repository, use that repository or replace it intentionally to avoid competing beans**. The example assumes the test context also loads `LoginSecurityConfiguration` and `SessionController` from section 6.

**Explanation:** `oauth2Login()` sets a mock authentication on the MockMvc request. `clientRegistration(github)` tells matchers/controllers that the registration name is `github`. `oauth2User(learner)` sets the mock user identity `u-42`. Therefore, the two assertions:

- `$.registrationId == "github"`
- `$.principalName == "u-42"`

verify **two separate values**. You should not assert `authentication.getName()` and conclude that the application identified the registration properly.

### 7.3. Testing Two Registrations Sharing a Provider

Add to the test class in section 7.2:

~~~java
@Test
void registrationIdComesFromSelectedClientRegistration() throws Exception {
    OAuth2User learner = new DefaultOAuth2User(
            List.of(new SimpleGrantedAuthority("OAUTH2_USER")),
            Map.of("id", "u-42"),
            "id");

    mockMvc.perform(get("/api/session")
                .with(oauth2Login()
                        .clientRegistration(registration("github-work", false))
                        .oauth2User(learner)))
           .andExpect(status().isOk())
           .andExpect(jsonPath("$.registrationId").value("github-work"))
           .andExpect(jsonPath("$.principalName").value("u-42"));

    mockMvc.perform(get("/api/session")
                .with(oauth2Login()
                        .clientRegistration(
                            registration("github-personal", false))
                        .oauth2User(learner)))
           .andExpect(status().isOk())
           .andExpect(jsonPath("$.registrationId").value("github-personal"))
           .andExpect(jsonPath("$.principalName").value("u-42"));
}
~~~

The two requests have the **same principal name** but **different registration IDs**. This demonstrates that the registration ID is bound to the client configuration rather than inferred from the username. The illustrative factory uses the same provider endpoints to simulate two registrations; in production, client IDs and granted scopes may differ.

## 8. Testing OIDC with `oidcLogin()`

In OIDC, `oidcLogin()` creates a mock `OidcUser` and attaches it to `OAuth2AuthenticationToken`. It is appropriate when a controller needs OIDC attributes such as `sub` or `idToken`. Using the same `GET /api/session` endpoint:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.oidcLogin;

@Test
void oidcLoginCarriesRegistrationAndOidcPrincipal() throws Exception {
    ClientRegistration corporate = registration("corp-oidc", true);

    mockMvc.perform(get("/api/session")
                .with(oidcLogin()
                        .clientRegistration(corporate)
                        .idToken(token -> token
                            .claim("sub", "employee-9")
                            .claim("email", "employee@example.test"))))
           .andExpect(status().isOk())
           .andExpect(jsonPath("$.registrationId").value("corp-oidc"))
           .andExpect(jsonPath("$.principalName").value("employee-9"))
           .andExpect(jsonPath("$.principalKind").value("OIDC"))
           .andExpect(jsonPath("$.authenticated").value(true));
}
~~~

**Expected behavior:** the authentication after the post-processor can still be read as `OAuth2AuthenticationToken`. The difference is that `getPrincipal()` provides an `OidcUser` with a mock ID token. `getAuthorizedClientRegistrationId()` reports `corp-oidc`; the principal name comes from `sub` in the mock ID token.

These assertions **do not prove** that the ID token was validly signed, that the issuer was verified, that the nonce matched, or that the full OAuth2 authorization-code flow executed. `oidcLogin()` intentionally creates an already-logged-in state to test application-side logic.

### 8.1. Do Not Confuse `OAuth2AuthenticationToken` with `JwtAuthenticationToken`

A request authenticated by an OAuth2 Resource Server via a Bearer JWT typically has a `JwtAuthenticationToken`, such as when calling:

~~~http
GET /api/reports HTTP/1.1
Authorization: Bearer <signed-access-token>
~~~

In that case, `JwtAuthenticationToken` represents a resource server token and does not have `getAuthorizedClientRegistrationId()` like `OAuth2AuthenticationToken`. If an endpoint accepts both OAuth2/OIDC Login sessions and bearer JWTs, code must branch safely on the `Authentication` type; never cast unconditionally.

Similarly, `@WithMockUser` creates an authenticated principal for general authority testing; it does not create a client registration and does not replace `oauth2Login()` when you need to check `getAuthorizedClientRegistrationId()`.

## 9. When Should You Assert Authentication Directly with a Result Matcher?

If you do not want to create an endpoint just to expose security details, Spring Security Test can inspect the authenticated state directly. When you need to look inside the authentication, use the matching result matcher:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.security.test.web.servlet.response
        .SecurityMockMvcResultMatchers.authenticated;

@Test
void canInspectRegistrationDirectly() throws Exception {
    mockMvc.perform(get("/api/session")
                .with(oauth2Login()
                        .clientRegistration(registration("github", false))))
           .andExpect(authenticated().withAuthentication(authentication -> {
               assertInstanceOf(
                       OAuth2AuthenticationToken.class, authentication);
               OAuth2AuthenticationToken oauth2 =
                       (OAuth2AuthenticationToken) authentication;
               assertEquals("github",
                       oauth2.getAuthorizedClientRegistrationId());
           }));
}
~~~

This matcher applies to the result of a single MockMvc request. Do not read `SecurityContextHolder.getContext().getAuthentication()` **after** `mockMvc.perform(...)` finishes and assume it still holds the previous request's authentication: Spring Security clears the context at the end of the request lifecycle to prevent leakage between tests.

When you want to verify a real session after a login redirect, you must run a **real login flow** or an appropriate integration test and retain the session/cookie from the prior request; `oauth2Login()` remains a helper that attaches a mock authentication to the request it processes.

## 10. Value of `registrationId` in Real Applications

The registration name helps select the right configuration when:

- The application has multiple OAuth2/OIDC login methods and needs to display the login source.
- Choosing an internal account-mapping strategy based on a registration established by the trusted system.
- Looking up the right `OAuth2AuthorizedClient` by registration ID and principal when calling downstream APIs.
- Separating client registrations that have distinct scopes, client IDs, or policies.
- Logging tests and diagnosing login flows, provided access tokens or secrets are not logged.

### 10.1. Do Not Use Registration ID as Proof of Identity

`getAuthorizedClientRegistrationId() == "corp-oidc"` is not enough on its own to conclude:

- The user actually belongs to an authorized tenant.
- The ID token has a valid issuer `iss` and audience `aud`.
- The email has been verified.
- The user holds internal roles or permissions.
- The access token was issued with the right scopes or is still unexpired.

For OIDC, identity relies on claims accepted by validators—typically the `iss` + `sub` pair—plus business checks. Checking only the registration name and granting admin privileges is dangerous, especially when multiple provider configurations, account linking, or tenants exist.

**In MockMvc with `oidcLogin()`, the registration name and claims are test-supplied data.** Thus the test only proves that code downstream of authentication processes those values properly; it does not verify their trustworthiness.

### 10.2. Renaming a Registration Can Change Behavior

If you rename a configuration from `corp-oidc` to `corporate`, places using `getAuthorizedClientRegistrationId()`, `/oauth2/authorization/...` links, authorized-client storage keys, and tests expecting the old name may all need updates. Use stable, controlled names and test explicitly to catch unintended changes.

## 11. Distinguishing Mock Tests from Full OAuth2/OIDC Testing

A test using `oauth2Login()` or `oidcLogin()` **does not automatically execute** these steps:

1. Redirecting the browser to the provider's authorization endpoint.
2. Creating and storing the authorization request, and verifying the `state` parameter.
3. Receiving the authorization code at the callback and exchanging it for tokens.
4. Verifying the ID token signature, validity window, issuer, audience, and nonce as required by OIDC.
5. Fetching UserInfo and linking the account per application configuration.
6. Persisting a real authorized client/session and testing logout or token refresh.

Mock MockMvc tests should be used to verify **mapping and authorization once an authentication exists**, for example:

| Goal | Reasonable Tool | What Can Be Concluded |
| --- | --- | --- |
| Controller reads the right registration name | `oauth2Login().clientRegistration(...)` | `OAuth2AuthenticationToken` mapping works |
| Controller handles `OidcUser` and `sub` | `oidcLogin().idToken(...)` | Logic using the OIDC principal works |
| Access permissions depend on authorities | `oauth2Login().authorities(...)` or custom principal | Authorization rules with mock identity work |
| OAuth2 callback handles `state` and authorization code | Integration test with test IdP/authorization server | Real code flow works per configuration |
| OIDC ID token with wrong signature, `iss`, or `nonce` is rejected | Integration test with appropriate validator/IdP | ID token constraints are enforced |
| Access token is revoked after logout | Integration test with corresponding revocation mechanism | Old tokens can no longer be used per contract |

For systems with strong security requirements, combine controller tests using mock principals with OAuth2/OIDC flow tests against a test identity provider (or a controlled integration environment).

## 12. Common Pitfalls and Fixes

| Pitfall | Why It Is Wrong | Appropriate Approach |
| --- | --- | --- |
| Comparing `getName()` to `"github"` to identify the provider | `getName()` is the principal name, not the registration | Use `getAuthorizedClientRegistrationId()` |
| Comparing `getAuthorizedClientRegistrationId()` to `clientId` | Registration ID is local; client ID is issued by the provider | Read each field from the right object |
| Assuming `providerId` equals `registrationId` | The two keys can differ in configuration | Check the corresponding `ClientRegistration` |
| Testing OIDC with `oauth2Login()` then casting principal to `OidcUser` | Standard `oauth2Login()` creates `OAuth2User` | Use `oidcLogin()` for OIDC |
| Using `@WithMockUser` then calling `getAuthorizedClientRegistrationId()` | Mock principal is usually not an `OAuth2AuthenticationToken` | Use the OAuth2/OIDC login test post-processor |
| Using `oauth2Login()` then claiming the OAuth callback was tested | Helper bypasses redirects and code exchange | Write a separate integration test for the callback |
| Using `oidcLogin()` then claiming ID token signature is valid | ID token and principal are mocked | Use real validator/IdP tests |
| Using registration ID to grant admin privileges | It does not verify tenant, role, or identity on its own | Combine verified identity, issuer, and authorization rules |
| Reading access token from `OAuth2AuthenticationToken` | This object does not own an API returning access tokens | Use `OAuth2AuthorizedClient` via repository/service |
| Not enabling the security filter chain when testing endpoints | Tests may bypass HTTP protection | Use `@AutoConfigureMockMvc` or `apply(springSecurity())` properly |

## 13. Practice Exercises

### Exercise 1: Reading the Right Registration

Add a `github-work` registration to the test, create a principal with `id = "u-42"`, and verify the JSON returns `registrationId = "github-work"` and `principalName = "u-42"`. Then switch the registration to `github-personal` while keeping the principal unchanged. Explain why the principal name does not change.

### Exercise 2: Distinguishing OAuth2 and OIDC

Write one `oauth2Login()` test and one `oidcLogin()` test hitting the same `/api/session`. Assert `principalKind` is `OAuth2` and `OIDC` respectively. In the OIDC test, set claim `sub = "employee-9"`; explain why `registrationId` remains `corp-oidc`.

### Exercise 3: Recognizing Test Boundaries

Suppose the following test passes:

~~~java
mockMvc.perform(get("/api/session")
            .with(oidcLogin()
                    .clientRegistration(registration("corp-oidc", true))))
       .andExpect(status().isOk())
       .andExpect(jsonPath("$.registrationId").value("corp-oidc"));
~~~

Identify what **has been tested** (the application handles a mock authentication with this registration) and what **has not been tested** (OIDC code flow, ID token signature, issuer, audience, nonce, token exchange). Then propose one real integration test case for one of the untested constraints.

### Exercise 4: Safe Authorization Design

A controller allows access only when `registrationId.equals("corp-oidc")`. Propose additional checks to avoid relying on the registration ID as sole proof of an enterprise user. Hint: verified issuer + subject, internal user mapping, and business permissions.

## 14. Learning Summary

A Servlet OAuth2/OIDC login session is represented by `OAuth2AuthenticationToken`, where **`getAuthorizedClientRegistrationId()` returns the login configuration name** and **`getName()` returns the principal's name**. For OIDC, the principal is typically `OidcUser` and includes an ID token; for standard OAuth2 login, the principal is `OAuth2User`. These pieces of information are related but must not be conflated.

Spring Security Test's `oauth2Login()` and `oidcLogin()` help confirm that the application reads the right registration and mock identity in MockMvc. To verify **the real login process and tokens**, add integration tests for the authorization code, callback, state, token validation, and real security policies.

## 15. References

- [Spring Security — OAuth 2.0 Login (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/index.html): OAuth2 login components and flow.
- [Spring Security — Testing OAuth2 Login with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `oauth2Login()` and `oidcLogin()`.
- [Spring Security — OAuth2AuthenticationToken API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/client/authentication/OAuth2AuthenticationToken.html): `getAuthorizedClientRegistrationId()`, principal, and authorities.
- [Spring Security — Core Interfaces and Classes](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): `Authentication` and `SecurityContextHolder`.
- [Spring Security — OAuth2 Client](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html): `ClientRegistration` and `OAuth2AuthorizedClient`.
