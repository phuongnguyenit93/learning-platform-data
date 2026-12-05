# Do Not Infer That Authentication Worked Simply Because a Controller Received a Principal

A controller receiving a username or principal in a parameter does not by itself prove that the application's login mechanism ran. In tests, an identity may be pre-populated with `@WithMockUser`, `.with(user(...))`, `.with(authentication(...))`, or `.with(jwt())`. These tools are valuable for testing controllers and post-authentication authorization rules, yet they typically **bypass the credential/token verification step** the application runs in real execution.

This lesson belongs to the **Request Identity** chapter of the `SPRING_SECURITY_TESTING` module, focused on verifying real authentication, authorization, and HTTP protection using `spring-security-test` in Servlet and Reactive applications. The emphasis is on distinguishing four things to prove: the controller receives the right principal, the request flows through the security filter chain, the authentication mechanism actually accepts or rejects credentials, and authorization permits or denies access.

## 1. What Does Receiving a Principal in a Controller Prove?

Spring MVC can supply an identity to a controller through several parameter forms:

- `@AuthenticationPrincipal UserDetails user` retrieves the principal from `Authentication.getPrincipal()` in the current `SecurityContext`.
- `Authentication authentication` provides the entire authentication object, including principal and authorities.
- `Principal principal` provides the identity object per Servlet/MVC argument resolution.
- A domain parameter such as `AccountPrincipal` can be injected via `@AuthenticationPrincipal` when the principal type in the context is compatible.

Example:

```java
@GetMapping("/api/me")
String currentUser(
        @AuthenticationPrincipal UserDetails user) {
    return user.getUsername();
}
```

If the request returns the string `alice`, we know that at the time the handler ran, the principal parameter was supplied and the controller could read the username. Yet that result alone **does not tell us how the principal was created**.

The principal could have come from:

1. A user actually submitting username/password and an `AuthenticationProvider` verifying them successfully.
2. A Bearer token decoded and verified by the Resource Server filter.
3. A context stored in an HTTP session restored by `SecurityContextRepository`.
4. `@WithMockUser` creating a test context.
5. `.with(user("alice"))` or `.with(authentication(auth))` attaching a test identity directly to the request.
6. A test manually setting a `Principal`/`Authentication` on the mock request or context.

Therefore, `status().isOk()` with body `alice` only proves the path to the controller and principal binding within **the current fixture**. To draw conclusions about the authentication mechanism, you must test the exact input that mechanism processes.

## 2. Distinguishing Principal Binding, Authentication, and Authorization

These three stages are connected, yet answer different questions:

| Stage | Question to answer | Components typically involved |
| --- | --- | --- |
| Principal resolution / binding | Did the controller receive the right principal and data type? | `AuthenticationPrincipalArgumentResolver`, `@AuthenticationPrincipal`, handler argument resolvers |
| Authentication | Were credentials or a token verified and turned into a valid authentication? | Filters, `AuthenticationManager`, `AuthenticationProvider`, `UserDetailsService`, password encoder, JWT decoder |
| Authorization | Is the established identity allowed to access this endpoint/method? | `authorizeHttpRequests`, request matchers, `GrantedAuthority`, method security |

A test using only `user("alice").roles("USER")` can verify authorization very effectively: Alice has the `USER` role, so she can access an endpoint requiring `authenticated()`, while being denied on an endpoint requiring `ADMIN`. However, that test does not check Alice's password because no password comparison occurs.

Similarly, a test using `jwt()` can check rules based on post-authentication scopes and claims. It does not prove that a real JWT has a valid signature or that the application's decoder accepts the token.

```mermaid
flowchart TD
    A["HTTP request / test fixture"] --> B["Authentication mechanism"]
    B --> C["Accepted Authentication"]
    C --> D["SecurityContext"]
    D --> E["Authorization rules"]
    E -->|Permitted| F["Controller receives principal"]
    E -->|Denied| G["401 / 403 / redirect"]
    H["Mock user / mock Authentication"] -.-> D
    H -. "skips credential verification" .-> E
```

The diagram shows two distinct testing paths: mock tests can populate the context directly to focus on authorization; authentication integration tests must send input through the real authentication mechanism before the context is created.

## 3. Fixtures That Commonly Skip the Authentication Step

The APIs below are very useful, yet should not be used to conclude that a password or token was verified:

| Fixture | Data it prepares | What it does NOT prove |
| --- | --- | --- |
| `@WithMockUser` | `SecurityContext` with standard principal and mocked authorities | Does not call `AuthenticationManager` or verify passwords |
| `@WithUserDetails` | Principal loaded from `UserDetailsService` | Does not send a password through filters or verify credentials |
| `.with(user("alice"))` | Mocked `UserDetails` and authentication for a request | Does not load the user from a database or check passwords |
| `.with(user(customUserDetails))` | Pre-built `UserDetails` principal | Does not prove the production service constructs that principal properly |
| `.with(authentication(auth))` | A test-created `Authentication` instance | Does not run a provider/decoder to verify tokens or credentials |
| `.with(securityContext(context))` | Pre-built context | Does not prove the context is saved/restored via a session |
| `.with(jwt())` | Mocked JWT authentication | Does not verify signature, issuer, audience, expiration, or decoder |
| `.with(oauth2Login())` / `.with(oidcLogin())` | Mocked logged-in OAuth2/OIDC principal | Does not execute redirects, authorization code flow, or ID Token verification |

`@WithUserDetails` differs from `@WithMockUser` in one way: it actually invokes `UserDetailsService` to load the `UserDetails` object. Even so, it still does not execute password matching via `AuthenticationManager`. If the goal is testing the account-loading service, this annotation is helpful; if the goal is testing login, send credentials through the filter or run the real authentication flow.

## 4. An HTTP Basic Example: Real Configuration and Controller

Let's build a simple Servlet application to illustrate the difference between fixtures and the HTTP Basic authentication mechanism.

User Alice has the `USER` role. Endpoint `GET /api/me` requires authentication; `GET /api/admin` requires the `ADMIN` role.

Configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.factory.PasswordEncoderFactories;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class BasicAuthenticationTestConfiguration {

    @Bean
    PasswordEncoder passwordEncoder() {
        return PasswordEncoderFactories.createDelegatingPasswordEncoder();
    }

    @Bean
    UserDetailsService userDetailsService(PasswordEncoder encoder) {
        UserDetails alice = User.withUsername("alice")
                .password(encoder.encode("correct-password"))
                .roles("USER")
                .build();

        return new InMemoryUserDetailsManager(alice);
    }

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/me").authenticated()
                .requestMatchers("/api/admin").hasRole("ADMIN")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

The example uses `DelegatingPasswordEncoder` to encode the fixture password when creating the user; login test requests still submit the raw password `correct-password`. In real applications, choose an encoder and storage policy suited to your system.

Controller:

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class IdentityController {

    @GetMapping("/api/me")
    String me(@AuthenticationPrincipal UserDetails user) {
        return user.getUsername();
    }

    @GetMapping("/api/admin")
    String admin() {
        return "admin-area";
    }
}
```

The controller accepts `UserDetails` via `@AuthenticationPrincipal`. This same controller can be invoked by a request using a mock user or by an authenticated HTTP Basic request. Therefore, always check which path a test used to prepare the principal before drawing conclusions.

## 5. Testing with `user(...)` Only Verifies Post-Authentication Behavior

Test dependency:

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

Test with request post-processors:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.anonymous;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class MockIdentityTests {

    @Autowired
    MockMvc mockMvc;

    @Test
    void mockUserCanReadOwnUsername() throws Exception {
        mockMvc.perform(get("/api/me")
                .with(user("alice").roles("USER")))
            .andExpect(status().isOk())
            .andExpect(content().string("alice"));
    }

    @Test
    void mockUserWithoutAdminRoleIsForbidden() throws Exception {
        mockMvc.perform(get("/api/admin")
                .with(user("alice").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void anonymousRequestCannotReadPrivateEndpoint() throws Exception {
        mockMvc.perform(get("/api/me").with(anonymous()))
            .andExpect(status().isUnauthorized());
    }
}
```

These tests have real value: they verify that the endpoint requires authentication, verify the `ADMIN` role, and confirm anonymous visitors are blocked. However, the first test **does not check passwords**. The username `alice` is placed directly into a mocked principal; `UserDetailsService` and the password encoder never validate `correct-password`.

One clear giveaway: the test supplies no password via a header or form login yet still receives an authenticated principal. That is precisely what the request post-processor is built to do.

`@WithMockUser` carries the same limitation regarding authentication:

```java
@Test
@WithMockUser(username = "alice", roles = "USER")
void annotationProvidesAuthenticatedTestContext() throws Exception {
    mockMvc.perform(get("/api/me"))
        .andExpect(status().isOk())
        .andExpect(content().string("alice"));
}
```

The annotation prepares the context for the test lifecycle. It does not invoke the HTTP Basic filter or verify Alice's password.

## 6. Testing HTTP Basic Using the Application's Real Credentials

To test HTTP Basic, the request must carry a Basic header and pass through a filter chain with HTTP Basic enabled. Spring Security Test provides `httpBasic(username, password)` to construct the header:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.httpBasic;

@Test
void correctBasicCredentialsAuthenticateAlice() throws Exception {
    mockMvc.perform(get("/api/me")
            .with(httpBasic("alice", "correct-password")))
        .andExpect(status().isOk())
        .andExpect(content().string("alice"));
}

@Test
void wrongBasicPasswordIsRejected() throws Exception {
    mockMvc.perform(get("/api/me")
            .with(httpBasic("alice", "wrong-password")))
        .andExpect(status().isUnauthorized());
}

@Test
void unknownBasicUserIsRejected() throws Exception {
    mockMvc.perform(get("/api/me")
            .with(httpBasic("unknown", "any-password")))
        .andExpect(status().isUnauthorized());
}
```

Unlike `user(...)`, `httpBasic(...)` generates an HTTP Authorization header for `BasicAuthenticationFilter` to process. When the test context uses the application's real configuration and provider, these cases verify that valid credentials are accepted and invalid credentials or unknown accounts are rejected.

**Do not attach `@WithMockUser` or `.with(user(...))` to these tests.** If the test already supplies a mocked authentication, it may fail to prove the HTTP Basic pipeline is actually working. Let the filter chain produce the authentication from the header itself.

With HTTP Basic, unauthenticated requests typically receive `401`. Other mechanisms such as form login may return a `302` redirect; custom APIs may return a JSON error. Adjust assertions to match the application's `AuthenticationEntryPoint`.

## 7. Ensuring Requests Actually Traverse the SecurityFilterChain

Even when a test uses `httpBasic(...)`, conclusions are only trustworthy if the request runs through a filter chain configured with HTTP Basic.

In Spring Boot, the common setup is:

```java
@SpringBootTest
@AutoConfigureMockMvc
class BasicAuthenticationIntegrationTests {

    @Autowired
    MockMvc mockMvc;
}
```

By default, `@AutoConfigureMockMvc` registers servlet filters from the application context. If constructing `MockMvc` manually:

```java
import static org.springframework.security.test.web.servlet.setup
        .SecurityMockMvcConfigurers.springSecurity;

MockMvc mockMvc = MockMvcBuilders
        .webAppContextSetup(webApplicationContext)
        .apply(springSecurity())
        .build();
```

Watch out for the following setups:

- `@AutoConfigureMockMvc(addFilters = false)` disables servlet filters for MockMvc. Tests will no longer exercise the HTTP Basic filter chain normally.
- `standaloneSetup(controller)` does not automatically represent the application's full filter configuration. If used, you must intentionally register security filters and related MVC components.
- A test calling a controller method directly only tests method logic with the supplied arguments; it bypasses servlet filters, authentication providers, and HTTP request argument resolvers.
- A test slice may load a different security configuration than production. Inspect which `SecurityFilterChain` bean is actually loaded in the application context.

An authentication integration test should include both valid and invalid credentials, while ensuring the filter chain is active.

## 8. How to Verify the Provider Was Actually Invoked

When stronger proof is needed that a provider/service processed credentials, you can observe the authentication component in the test context:

- Use a test-specific `AuthenticationProvider` that records `authenticate(...)` invocations.
- Use a spy/fake `UserDetailsService` to confirm user loading occurs when Basic credentials are sent.
- For password encoders, test password matching in a dedicated unit test or configure a real provider with a test encoder.
- Test negative cases: wrong passwords and nonexistent usernames must be rejected per the application's contract.

Example illustrating a counting test provider:

```java
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.security.authentication.AuthenticationProvider;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;

final class CountingAuthenticationProvider
        implements AuthenticationProvider {

    private final AuthenticationProvider delegate;
    private final AtomicInteger attempts = new AtomicInteger();

    CountingAuthenticationProvider(AuthenticationProvider delegate) {
        this.delegate = delegate;
    }

    @Override
    public Authentication authenticate(Authentication authentication) {
        attempts.incrementAndGet();
        return delegate.authenticate(authentication);
    }

    @Override
    public boolean supports(Class<?> authentication) {
        return delegate.supports(authentication);
    }

    int attempts() {
        return attempts.get();
    }
}
```

This is a decorator around a real provider. In an actual test, build the `delegate` with a matching `UserDetailsService` and `PasswordEncoder`, register the decorator into the filter chain's `AuthenticationManager`, and reset the counter between tests. After sending an `httpBasic(...)` request, assertions can verify the provider was invoked. Do not rely solely on `200` when the specific goal is verifying that a particular provider participated.

If an application uses multiple providers or multiple `SecurityFilterChain` beans, verify which request matcher selects the chain and which provider supports that token type. A provider never being called can indicate that the request routed through a different chain or authentication mechanism.

## 9. JWT: A Mock Principal Does Not Prove the Token Was Verified

In an OAuth2 Resource Server, a controller may accept `Jwt`:

```java
@GetMapping("/api/jwt-me")
String jwtMe(@AuthenticationPrincipal Jwt jwt) {
    return jwt.getSubject();
}
```

Testing with `jwt()`:

```java
mockMvc.perform(get("/api/jwt-me")
        .with(jwt().jwt(token -> token.subject("alice"))))
    .andExpect(status().isOk())
    .andExpect(content().string("alice"));
```

This test checks that the controller receives a JWT principal and can read its subject. `jwt()` builds a mocked authentication, so it does not prove a real token has a valid signature or is accepted by the decoder.

To test the Bearer authentication pipeline, send the token header through the filter chain:

```java
import org.springframework.http.HttpHeaders;

mockMvc.perform(get("/api/jwt-me")
        .header(HttpHeaders.AUTHORIZATION, "Bearer " + signedToken))
    .andExpect(status().isOk())
    .andExpect(content().string("alice"));
```

In an integration test, configure `JwtDecoder`/JWK or a test decoder with controlled verification behavior. Add negative cases for invalid signatures, expired tokens, wrong issuer/audience, and malformed tokens. When using only `jwt()`, those decode/validate steps have not run.

## 10. OAuth2 Login and OIDC: Mock Principal Differs from the Authorization Flow

`oauth2Login()` and `oidcLogin()` help test controllers after a user has logged in via OAuth2/OIDC:

```java
mockMvc.perform(get("/api/oauth-me")
        .with(oauth2Login().attributes(attrs ->
                attrs.put("name", "Alice"))))
    .andExpect(status().isOk());

mockMvc.perform(get("/api/oidc-me")
        .with(oidcLogin().idToken(token ->
                token.claim("email", "alice@example.test"))))
    .andExpect(status().isOk());
```

These tests are well suited for verifying how controllers read `OAuth2User`/`OidcUser`, prepared authority mappings, or post-login business logic. They do not perform redirects to an Identity Provider, receive authorization codes, exchange codes for tokens, validate ID Tokens, or verify the complete client registration configuration.

If the goal is verifying the OAuth2/OIDC login flow, write integration tests mocking the provider or testing protocol/registration/callback components individually. Do not infer the flow executed solely because `@AuthenticationPrincipal OidcUser` received an object.

## 11. Wrong Principal Type and Binding Errors Are Not Authentication Errors

A controller may require a specific domain principal:

```java
@GetMapping("/api/account")
String account(
        @AuthenticationPrincipal(errorOnInvalidType = true)
        AccountPrincipal principal) {
    return principal.getAccountId().toString();
}
```

If a test uses `@WithMockUser` or `user("alice")`, the principal is typically a standard `User` rather than `AccountPrincipal`. With `errorOnInvalidType = true`, the resolver can throw a `ClassCastException` due to the wrong principal type. With the default `false`, the resolver can return `null`, causing errors when the controller accesses it.

This is a principal/binding contract failure, not evidence of a wrong password or an unauthenticated request. To test the controller with the right domain type, use `user(customUserDetails)` if the principal implements `UserDetails`, or `authentication(customAuth)` with the matching principal.

Separate tests should confirm:
- Right principal type and sufficient authority: controller receives the expected data.
- Right principal type but missing authority: authorization rejects before the controller.
- Wrong principal type: argument resolver surfaces the type error per configuration.
- Anonymous request: entry point/handler rejects per policy.

## 12. Distinguishing 401, 403, and Controller Errors

Do not use a single status code to infer the entire security outcome:

| Result | Typical cause | What to check |
| --- | --- | --- |
| `200` | Request permitted and controller succeeded | Are principal/body right; fixture or real authentication? |
| `201`/`204` | Operation permitted and controller returned matching status | Authorization, CSRF, and business side effects |
| `302` | Form login entry point redirects visitor to login | Form login configuration and success/failure handlers |
| `401` | Unauthenticated or credentials/token rejected | Entry point, filter, provider/decoder, and credentials |
| `403` | Authenticated but missing permission, or rejected by CSRF/business logic | Authorities, CSRF, ownership/tenant, and rejection layer |
| `500` | Error in controller, argument resolver, or application | Specific exception; do not assume authentication failure |

A `403` does not necessarily mean a missing role: the CSRF filter may have blocked before authorization, or the controller may have rejected the tenant. Likewise, a `500` from a wrong principal type is not a `401`. Separate test cases by cause and assert the response body or exception when needed.

## 13. Matrix for Choosing Test Types by Goal

| Goal | Suitable tool | What can be concluded |
| --- | --- | --- |
| Controller reads expected username/claims | `user(...)`, `jwt()`, `oauth2Login()` | Principal binds properly within the fixture |
| Role/authority rule allows or denies | Mock principal + filter chain | Authorization works for a prepared authentication |
| `UserDetailsService` loads principal properly | `@WithUserDetails` or service test | Service provides the expected `UserDetails` |
| HTTP Basic accepts valid / rejects wrong password | `httpBasic(username, password)` through filter chain | Basic mechanism and provider process credentials |
| Form login creates a session | POST login with credentials + CSRF, then resend session | Authentication flow and session persistence |
| JWT signature/issuer/expiry | Bearer header through Resource Server filter + decoder/validator | Token validation is executed |
| OAuth2/OIDC redirect and callback | Integration flow test with mock provider or protocol component tests | Configured authorization flow steps |
| Logout invalidates session | Real login, POST logout, subsequent request | Logout handler and session/context invalidation |

A balanced test suite typically combines **fast authorization tests** using mock principals with **authentication integration tests** using real credentials/tokens. There is no need to run the full login flow in every controller test, yet dedicated tests must prove the authentication mechanisms are configured correctly.

## 14. Servlet and Reactive Boundary

The `MockMvc` examples above belong to the Servlet stack. In WebFlux, `WebTestClient` and `SecurityMockServerConfigurers.mockUser()/mockJwt()` prepare mocked identities in the Reactor Context. They remain great for testing authorization and controllers once a principal is present, yet do not by themselves prove real credentials or bearer tokens are validated.

In a Reactive Resource Server, to test real JWTs, send an `Authorization: Bearer ...` header through a `WebTestClient` integrated with WebFlux Security and a matching `ReactiveJwtDecoder` configuration. For Reactive username/password authentication, submit credentials through the application's real endpoint/filter. Keep a sharp line between `mutateWith(mockUser(...))` and requests authenticated by production mechanisms.

## 15. Checklist for Evaluating Whether a Test Proves Authentication

Before concluding a test verified the login mechanism, ask:

1. Did the request send the credentials/token that the production mechanism actually reads?
2. Did it traverse the application's actual `SecurityFilterChain`/filters?
3. Was the corresponding `AuthenticationManager`, `AuthenticationProvider`, `UserDetailsService`, or decoder executed?
4. Does the test include both valid and invalid credential/token cases?
5. Did the test avoid attaching `@WithMockUser` or a request post-processor that pre-populates the same authentication while claiming to test login?
6. Are outcomes distinguished among authentication failure, authorization failure, CSRF failure, and controller/binding failure?
7. When testing sessions, did the test resend the same session on the next request and verify behavior after logout?

If the answer to the first question is no, the test is likely verifying only the controller or authorization after a mocked identity was injected. That still holds value, yet is not enough to conclude the authentication mechanism worked.

A trustworthy Spring Security test states clearly **where the principal came from**, **whether credentials/tokens were verified**, **which filter chain ran**, and **which rule permitted or denied the request**. A controller receiving a principal is one link in that chain, not a substitute for proving the entire authentication pipeline.
