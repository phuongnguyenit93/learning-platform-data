# Contrasting Unit Tests with At Least One Case Going Through Real Integration Configuration

## 1. Why Do You Need Both Unit Tests and Integration Tests?

A unit test can prove a class behaves properly when given known inputs. For example, a policy allows users with authority `REPORT_READ` to read reports and denies users without that authority. Yet testing the policy alone does not prove the application attached that policy to the right URL, that the filter chain is active, that `AuthenticationProvider` is configured with the right `PasswordEncoder`, or that HTTP requests actually flow through those components.

Conversely, an integration test that starts the Spring context and sends requests through `MockMvc` can verify multiple components working together: `SecurityFilterChain`, authentication filters, providers, `UserDetailsService`, `PasswordEncoder`, authorization rules, and controllers. Such tests catch wiring and configuration bugs, though they run slower and isolate failures less sharply than unit tests.

In the **SPRING_SECURITY_TESTING** module, we need both levels of evidence. The module verifies real authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications; tools such as `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and simulated JWT/OAuth2/OIDC serve distinct goals. This lesson uses a report-reading API as a running example to contrast unit tests with at least one case running through real integration configuration.

After this lesson, you will be able to:

- Pick the right boundaries for unit tests, component tests, and integration tests.
- Write unit tests for a policy or service without starting a Spring context.
- Configure a real `SecurityFilterChain` with `DaoAuthenticationProvider` and `PasswordEncoder`.
- Use `MockMvc` to send HTTP Basic credentials to test allowed, denied, and unauthenticated requests.
- Explain what evidence `@WithMockUser` provides and which steps it skips.
- Reduce test runtime by layering your test suite instead of repeating every case at the integration layer.

## 2. Three Testing Levels and Their Corresponding Evidence

The terms unit, component, and integration are sometimes used differently across teams. In this lesson, we distinguish them by dependency scope:

| Level | Execution Scope | Spring Security Example | Evidence Obtained |
| --- | --- | --- | --- |
| Unit test | A single class or method, with external dependencies replaced by fakes/mocks | Testing a decision policy based on `Authentication` | The class's own logic is correct for given inputs |
| Component test | A small group of beans or security components tested together | `JwtAuthenticationConverter`, `DaoAuthenticationProvider` with a real encoder | Components in a narrow scope cooperate properly |
| Integration test | Real application Spring context and config, sending requests through the filter chain | `@SpringBootTest` + `MockMvc` + real `SecurityFilterChain` | Configuration, wiring, filters, and HTTP responses work together |

~~~mermaid
flowchart TD
    A["Unit test: policy / service"] --> B["Component test: provider / converter"]
    B --> C["Integration test: Spring context + filter chain"]
    C --> D["MockMvc / WebTestClient"]
    D --> E["HTTP status + body + headers"]
~~~

Not every test needs to boot the entire application. Unit tests excel at covering many input combinations quickly. Integration tests should focus on a few representative high-risk configuration paths: valid credentials, invalid credentials, insufficient permissions, and public endpoints.

A test annotated with `@SpringBootTest` does not automatically prove everything is "real." If the test replaces `AuthenticationManager`, `JwtDecoder`, `SecurityFilterChain`, or handlers with mocks, it is not testing the real behavior of the replaced component. Be explicit about whether a test uses real beans, simulated beans, or overridden configuration.

## 3. Running Scenario: Report-Reading API

Suppose the application exposes `GET /api/reports/{id}`. Security rules:

- Account `lan` has authority `REPORT_READ` and is allowed to read reports.
- Account `minh` has authority `REPORT_WRITE`, without `REPORT_READ`, so he cannot read this endpoint.
- Anonymous requests must authenticate before reading.

Expected matrix:

| Caller | Credentials | Authority | Result |
| --- | --- | --- | --- |
| `lan` | Valid | `REPORT_READ` | `200 OK` |
| `minh` | Valid | `REPORT_WRITE` | `403 Forbidden` |
| `lan` | Wrong password | Cannot produce a successful Authentication | `401 Unauthorized` with HTTP Basic |
| Anonymous | No credentials sent | Unauthenticated | `401 Unauthorized` with HTTP Basic |

Here, `401` and `403` assume the application uses HTTP Basic with an appropriate entry point. Form login may redirect; custom APIs may return JSON. The crucial point of the test is distinguishing unauthenticated requests from authenticated requests lacking the required authority.

Minimal controller:

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ReportController {

    @GetMapping("/api/reports/{id}")
    ReportResponse getReport(@PathVariable String id) {
        return new ReportResponse(id, "Quarterly report");
    }

    record ReportResponse(String id, String title) {
    }
}
~~~

The controller only returns a sample response so the lesson stays focused on security. In a real application, data access and business logic can be tested separately with unit/service tests.

## 4. Unit Test: Testing the Policy Independently

First, isolate the authorization rule in a plain Java class. This class requires no Spring context, HTTP request, or MockMvc:

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;

final class ReportReadPolicy {

    boolean allows(Authentication authentication) {
        if (authentication == null || !authentication.isAuthenticated()) {
            return false;
        }

        return authentication.getAuthorities().stream()
                .map(GrantedAuthority::getAuthority)
                .anyMatch("REPORT_READ"::equals);
    }
}
~~~

The unit test constructs `Authentication` directly:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.AuthorityUtils;

import static org.assertj.core.api.Assertions.assertThat;

class ReportReadPolicyTest {

    private final ReportReadPolicy policy = new ReportReadPolicy();

    private Authentication user(String name, String... authorities) {
        return UsernamePasswordAuthenticationToken.authenticated(
                name,
                null,
                AuthorityUtils.createAuthorityList(authorities));
    }

    @Test
    void allowsUserWithReportReadAuthority() {
        assertThat(policy.allows(user("lan", "REPORT_READ"))).isTrue();
    }

    @Test
    void deniesUserWithDifferentAuthority() {
        assertThat(policy.allows(user("minh", "REPORT_WRITE"))).isFalse();
    }

    @Test
    void deniesAnonymousOrMissingAuthentication() {
        assertThat(policy.allows(null)).isFalse();
    }

    @Test
    void doesNotTreatSimilarAuthorityAsExactMatch() {
        assertThat(policy.allows(user("lan", "REPORT_READER"))).isFalse();
    }
}
~~~

These tests run quickly and focus solely on `ReportReadPolicy`'s contract. They do not prove that Spring Security invokes this policy for `/api/reports/**`, do not check credentials, and do not prove which HTTP status the filter chain returns.

In a real application, if the policy is invoked by a custom `AuthorizationManager`, unit test that manager adapter as well if it holds custom logic. If the DSL uses `hasAuthority("REPORT_READ")` directly, unit testing the policy covers an independent business rule while the integration test below proves the DSL protects the right endpoint.

## 5. Real Integration Configuration for Servlet

For an integration test to be meaningful, the configuration needs real beans for the encoder, user store, provider, and filter chain. The example below uses `InMemoryUserDetailsManager` to avoid database dependencies; `DaoAuthenticationProvider` and `BCryptPasswordEncoder` are still real Spring Security implementations.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.authentication.AuthenticationProvider;
import org.springframework.security.authentication.dao.DaoAuthenticationProvider;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.InMemoryUserDetailsManager;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ReportSecurityConfiguration {

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    UserDetailsService userDetailsService(PasswordEncoder encoder) {
        return new InMemoryUserDetailsManager(
                User.withUsername("lan")
                        .password(encoder.encode("lan-password"))
                        .authorities("REPORT_READ")
                        .build(),
                User.withUsername("minh")
                        .password(encoder.encode("minh-password"))
                        .authorities("REPORT_WRITE")
                        .build());
    }

    @Bean
    AuthenticationProvider authenticationProvider(
            UserDetailsService users,
            PasswordEncoder encoder) {
        DaoAuthenticationProvider provider =
                new DaoAuthenticationProvider(users);
        provider.setPasswordEncoder(encoder);
        return provider;
    }

    @Bean
    SecurityFilterChain reportSecurityFilterChain(
            HttpSecurity http,
            AuthenticationProvider authenticationProvider)
            throws Exception {
        http.authenticationProvider(authenticationProvider);

        http.authorizeHttpRequests(authorize -> authorize
                .requestMatchers(HttpMethod.GET, "/api/reports/**")
                    .hasAuthority("REPORT_READ")
                .anyRequest().authenticated());

        http.httpBasic(Customizer.withDefaults());
        return http.build();
    }
}
~~~

Key points to observe:

- `PasswordEncoder` hashes passwords when creating users and verifies passwords at login.
- `DaoAuthenticationProvider` uses `UserDetailsService` to locate accounts and the encoder to verify credentials.
- `SecurityFilterChain` applies the rule to HTTP GET `/api/reports/**`.
- HTTP Basic lets `MockMvc` send credentials in headers through the real filter mechanism.

`InMemoryUserDetailsManager` here acts as a real user store within the test scope, though it is not a production database. If the application uses JDBC/JPA, keep the application's real repository/user service or use a test database to verify that wiring.

The `DaoAuthenticationProvider(UserDetailsService)` constructor exists in modern Spring Security versions. With older versions, provider initialization may differ; adapt to your project's dependency version while keeping a real provider and encoder in the integration test.

## 6. Integration Test: Passing Through SecurityFilterChain with MockMvc

The test below boots the Spring Boot context and uses `MockMvc` to send HTTP Basic requests. Do not use `@WithMockUser`: requests must supply credentials so `BasicAuthenticationFilter`, `AuthenticationManager`, and the provider perform real authentication.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ReportSecurityIntegrationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void readerWithValidPasswordCanReadReport() throws Exception {
        mockMvc.perform(get("/api/reports/42")
                        .with(httpBasic("lan", "lan-password")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.id").value("42"))
                .andExpect(jsonPath("$.title").value("Quarterly report"));
    }

    @Test
    void authenticatedWriterWithoutReadAuthorityGetsForbidden()
            throws Exception {
        mockMvc.perform(get("/api/reports/42")
                        .with(httpBasic("minh", "minh-password")))
                .andExpect(status().isForbidden());
    }

    @Test
    void invalidPasswordIsRejectedBeforeAuthorization() throws Exception {
        mockMvc.perform(get("/api/reports/42")
                        .with(httpBasic("lan", "wrong-password")))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void anonymousRequestRequiresAuthentication() throws Exception {
        mockMvc.perform(get("/api/reports/42"))
                .andExpect(status().isUnauthorized());
    }
}
~~~

This is the most important integration test in the lesson. It proves:

1. Valid credentials are processed by the HTTP Basic mechanism.
2. `UserDetailsService` finds the user and `PasswordEncoder` verifies the password.
3. `AuthenticationProvider` produces an authenticated `Authentication`.
4. The `hasAuthority("REPORT_READ")` rule in the filter chain permits or denies the request.
5. The HTTP response and controller execute according to the security outcome.

The `401` statuses assume HTTP Basic's default entry point. If the application configures a JSON entry point, tests can also assert content type and body. If the controller returns a different response, adjust assertions to match the real API contract.

## 7. Contrasting the Two Tests

| Aspect | `ReportReadPolicyTest` | `ReportSecurityIntegrationTest` |
| --- | --- | --- |
| Boots Spring context | No | Yes |
| Sends HTTP requests | No | Yes, via MockMvc |
| Runs filter chain | No | Yes |
| Checks passwords | No | Yes |
| Uses real `UserDetailsService` | Not needed | Yes |
| Verifies `PasswordEncoder` | No | Yes |
| Tests URL rules in DSL | No | Yes |
| Checks HTTP status/body | No | Yes |
| Speed and fault isolation | Fast, focused | Slower, covers wide integration |

A passing unit test does not replace an integration test. If the rule in `SecurityFilterChain` is deleted or its matcher changes to another URL, `ReportReadPolicyTest` still passes because it never runs that configuration. Conversely, if an integration test fails, the cause could lie across many layers; unit tests narrow down policy or service bugs much faster.

## 8. @WithMockUser: When Should You Use It?

`@WithMockUser` places a simulated `Authentication` into `SecurityContext` for a test. Example:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ReportAuthorizationWithMockUserTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    @WithMockUser(username = "lan", authorities = "REPORT_READ")
    void readerCanAccessReport() throws Exception {
        mockMvc.perform(get("/api/reports/42"))
                .andExpect(status().isOk());
    }

    @Test
    @WithMockUser(username = "minh", authorities = "REPORT_WRITE")
    void writerCannotReadReport() throws Exception {
        mockMvc.perform(get("/api/reports/42"))
                .andExpect(status().isForbidden());
    }
}
~~~

These tests still run through `MockMvc` and the filter chain, making them useful for testing authorization rules. However, identity and authorities are pre-populated; the tests skip:

- Loading the username from `UserDetailsService`.
- Verifying the password with `PasswordEncoder`.
- Authenticating credentials via `AuthenticationProvider`.
- Converting real claims/tokens into `Authentication`.

Therefore, use `@WithMockUser` to test many permission combinations quickly, while keeping a handful of HTTP Basic/form login or bearer token tests going through the real authentication mechanism to verify wiring.

## 9. When to Use @WebMvcTest Instead of @SpringBootTest

`@WebMvcTest` creates an MVC slice that loads only web-layer beans. It fits testing controllers, MVC binding, validation, and partial web config when importing security configuration explicitly. However, slice tests may lack services, providers, decoders, or required configuration beans; many teams replace them with mocks.

If your goal is testing a controller together with the authorization filter chain without the whole application, you can use `@WebMvcTest` and import `SecurityFilterChain` plus needed beans. Confirm the filter chain is actually active in the slice and not disabled by `@AutoConfigureMockMvc(addFilters = false)` or test config.

If your goal is proving the application's `UserDetailsService`, `PasswordEncoder`, `AuthenticationProvider`, and `SecurityFilterChain` really work together, `@SpringBootTest` is usually clearer. Context startup is heavier, so reserve it for representative flows.

## 10. An Integration Test Does Not Have to Use a Production Database

"Real integration configuration" means using the actual components and wiring the test intends to verify; it does not mean connecting to a production database or an external Identity Provider.

| Dependency | Testing Choice |
| --- | --- |
| `UserDetailsService` | `InMemoryUserDetailsManager`, a real repository with a test database, or test fixtures |
| `PasswordEncoder` | Real encoder such as BCrypt with test passwords |
| `AuthenticationProvider` | Real provider, not mocked |
| `SecurityFilterChain` | Real application bean |
| `JwtDecoder` | Real decoder with test key/JWK, or a stubbed decoder if testing only post-decode wiring |
| External OAuth2/OIDC provider | Mock server or test provider; never call production accounts |
| Database | Testcontainers, embedded database, or appropriate repository tests |

If mocking a dependency, state the limitation clearly. For example, a mocked `JwtDecoder` proves the bearer filter calls your converter and authorization rules, but does not prove real JWT signatures are verified. A separate decoder test must verify issuer, audience, expiration, and signatures as configured.

## 11. Reactive: Contrasting Unit Tests and WebTestClient Integration Tests

For WebFlux, the same principles apply on a different stack:

- Policy/service unit tests can still run as plain Java.
- Integration tests require a real `SecurityWebFilterChain` and `WebTestClient`.
- Use `mockUser(...)` to test authorization with a pre-built identity.
- Use the real Reactive authentication mechanism when verifying passwords/tokens and converters.

Example Reactive authorization test with a simulated user:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveReportAuthorizationTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void readerCanAccessReport() {
        webTestClient.mutateWith(mockUser("lan")
                        .authorities(new SimpleGrantedAuthority("REPORT_READ")))
                .get()
                .uri("/api/reports/42")
                .exchange()
                .expectStatus().isOk();
    }

    @Test
    void writerCannotAccessReport() {
        webTestClient.mutateWith(mockUser("minh")
                        .authorities(new SimpleGrantedAuthority("REPORT_WRITE")))
                .get()
                .uri("/api/reports/42")
                .exchange()
                .expectStatus().isForbidden();
    }
}
~~~

This snippet illustrates supplying custom authorities to `mockUser`; builder syntax can vary across Spring Security versions. Use the `GrantedAuthority` overload matching your project's API version. These tests verify Reactive authorization; they do not prove real passwords or bearer tokens are verified.

When testing real Reactive authentication, use `WebTestClient` to send credentials through the configured login endpoint/mechanism, or send bearer tokens through a Resource Server with a suitable decoder. Never use `MockMvc` to test `SecurityWebFilterChain`.

## 12. Structuring an Effective Test Suite

A balanced test suite can be organized as follows:

| Group | Example Volume | Goal |
| --- | ---: | --- |
| Policy/service unit tests | Many | Cover logic boundaries, authorities, bad inputs, and business branches |
| Provider/encoder/converter component tests | Moderate | Verify specialized security interactions |
| Filter-chain integration tests | A few representative flows | Prove real configuration and wiring |
| End-to-end with external systems | Few, selective | Verify real integration with DB/IdP/gateway when needed |

You do not need to duplicate every authority combination across all four layers. For example, you might test 10 permission combinations with policy unit tests, then keep three critical integration cases: valid permission, missing permission, and invalid credentials. Whenever matcher or provider config changes, expand integration tests to cover the affected scope.

### Naming Tests After the Evidence They Provide

Test names should state the condition and expected outcome clearly:

- `allowsUserWithReportReadAuthority`
- `deniesWriterWithoutReportReadAuthority`
- `readerWithValidPasswordCanReadReport`
- `authenticatedWriterWithoutReadAuthorityGetsForbidden`
- `invalidPasswordIsRejectedBeforeAuthorization`

Avoid vague names like `securityWorks()` that fail to tell reviewers what the test actually proves.

### Using Stable Test Data

BCrypt hashes include a random salt; never assert that a generated hash equals a fixed string. Generate hashes with the encoder in test fixtures and verify `matches(...)` behavior. When an integration test uses a real password encoder, use dummy test-only passwords and never log credentials.

### Asserting the Right Response

A `403` status can come from authorization, CSRF, or another handler. To prove an authorization rule, use GET or send a valid CSRF token on state-changing requests. When testing unauthenticated access, check the entry point and `401` per the login mechanism. When testing insufficient permissions, confirm `Authentication` is already authenticated.

## 13. Common Pitfalls

**Writing only unit tests and concluding the filter chain is right.** Unit tests do not exercise matchers, filters, or provider wiring. Add at least one integration test via `MockMvc` or `WebTestClient`.

**Writing only integration tests for every branch.** Test contexts boot slowly and failures are harder to pinpoint. Use unit tests for pure logic and component tests for specialized security pieces.

**Using @WithMockUser to test PasswordEncoder.** The annotation bypasses credential verification. Use HTTP Basic/form login with a real provider and encoder.

**Mocking SecurityFilterChain in tests meant to verify configuration.** Mocking the filter chain removes the exact component under test. Keep the real bean and send requests through the filter.

**Disabling filters in MockMvc.** `@AutoConfigureMockMvc(addFilters = false)` makes requests skip the Spring Security filter chain. Use it only when intentionally testing non-security MVC behavior, never in security integration tests.

**Using @WebMvcTest and forgetting to import security config.** Slice tests may not load real configuration beans. Confirm the filter chain bean is present or switch to `@SpringBootTest` when testing full wiring.

**Using mock JWTs to claim signatures are valid.** `jwt()` creates a simulated authentication. Use a real decoder/validator or dedicated tests to prove token verification.

**Confusing 401 and 403.** `401` means unauthenticated/invalid credentials in Basic setups; `403` means authenticated but lacking permission. Check authentication status before drawing conclusions.

**Omitting CSRF tokens on POSTs in authorization tests.** Requests can be blocked before reaching permission rules. Supply valid CSRF when testing POST authorization.

**Coupling integration tests to unstable external systems.** You do not need a production IdP or shared database to prove the filter chain works. Use test fixtures, test databases, or controlled mock servers and state their limits.

## 14. Practice Exercises

1. Write `ReportReadPolicyTest` with at least four cases: permitted authority, missing authority, null authentication, and a similar-looking non-matching authority.
2. Configure `SecurityFilterChain` with HTTP Basic, `DaoAuthenticationProvider`, `UserDetailsService`, and real BCrypt. Write a `MockMvc` integration test for an authorized reader.
3. Add an authenticated user holding only `REPORT_WRITE`; verify that reading a report returns `403`.
4. Send a wrong password and an anonymous request; verify both receive `401` under HTTP Basic configuration.
5. Replace one `httpBasic(...)` test with `@WithMockUser`. Note which authentication steps are skipped and which test should remain to prove the provider works.
6. Temporarily change the `/api/reports/**` matcher to another URL. Observe how the policy unit test stays green while the integration test catches the configuration bug.
7. For WebFlux, write a policy unit test and a `WebTestClient` test running through `SecurityWebFilterChain`. Compare the evidence with a `mockUser(...)` test.

A strong Spring Security testing strategy uses **unit tests to prove isolated logic, component tests to prove security pieces, and integration tests to prove real configuration works over HTTP**. A handful of representative integration cases paired with many fast unit tests delivers clear evidence while keeping the suite maintainable.
