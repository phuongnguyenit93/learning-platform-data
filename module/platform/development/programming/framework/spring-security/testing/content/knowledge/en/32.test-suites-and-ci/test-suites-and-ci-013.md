# Detecting Tests Without Assertions or That Only Test Self-Mocked Data

## 1. Why can a green test produce zero evidence?

In a Spring Security project, the following test can stay green forever:

~~~java
@Test
void privateEndpointTest() throws Exception {
    mockMvc.perform(get("/api/private"));
}
~~~

It sends a mock request, yet **contains no assertion on the outcome**. If the endpoint accidentally flips from `401` to `200`, the test still passes. A critical security misconfiguration failed to break the suite.

A subtler case:

~~~java
@Test
void jwtTest() throws Exception {
    mockMvc.perform(get("/api/reports")
            .with(jwt().jwt(token -> token
                    .subject("alice")
                    .claim("scope", "reports.read"))))
        .andExpect(status().isOk());
}
~~~

The second test **has a valid assertion**, yet only confirms the app accepts a `JwtAuthenticationToken` **constructed by the test itself**. It does not prove a JWT arrived over HTTP, its signature was verified, the issuer matched, or expired tokens are rejected.

In the **Test Suites and CI** chapter of the `SPRING_SECURITY_TESTING` module, learners must verify authentication, authorization, and real HTTP protection using `spring-security-test` on Servlet and Reactive stacks, including `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and simulated JWT/OAuth2/OIDC. Consequently, a valuable security test must not merely **run**, it must **assert observable outcomes from the real system under test**.

Goals of this lesson:

1. Identify tests with **no assertions**, tautological assertions, or assertions unrelated to the requirement.
2. Distinguish **fixtures / mock inputs** from **System Under Test (SUT) outputs**.
3. Accurately analyze the limits of `@WithMockUser`, `user()`, `jwt()`, `oauth2Login()`, `mockJwt()`, and `mockOidcLogin()`.
4. Turn weak tests into **allow** and **deny** cases verifying status, body, headers, and side effects per contract.
5. Use `StepVerifier` properly so `Mono`/`Flux` publishers are actually subscribed to.
6. Establish review and CI processes to catch "false green" gaps, understanding the role of coverage and mutation testing.

## 2. Classifying evidence strength in a test

When reviewing a test, ask: **"If the security mechanism I intend to test is turned off or misimplemented, which assertion fails?"**

| Category | Example | Meaning |
| --- | --- | --- |
| **No assertion** | `mockMvc.perform(get(...));` | Shows only that the call threw no exception at the call site |
| **Cosmetic assertion** | `assertNotNull(request);` right after constructing the request | Checks test-created data |
| **Weak behavioral assertion** | `status().isOk()` with a test-supplied principal | Checks part of the processing path without checking authentication origin |
| **Explicit policy assertion** | USER `403`, ADMIN `200`, anonymous `401` | Verifies authorization across concrete scenarios |
| **Real authentication assertion** | HTTP Basic wrong password `401`, right password `200` | Verifies credential validation when the real provider is active |
| **Protocol/token assertion** | Wrongly signed JWS `401`, valid JWS missing scope `403` | Verifies decoder/validator and policy when unmocked |
| **Side-effect assertion** | Blocked request leaves sensitive data untouched | Verifies denial actually protects the system |

There is no universal minimum assertion count for every test. One targeted assertion can be stronger than a dozen assertions checking test-built DTOs. Conversely, a test packed with matchers can still be worthless if those matchers never traverse the component under test.

### 2.1. Anatomy of a bug-catching security test

A test should clarify at least four elements:

1. **Threat / requirement:** unauthenticated users cannot view reports; users with `ROLE_USER` cannot delete other accounts.
2. **Stimulus:** HTTP request or real bean invocation, including required credentials/headers.
3. **Observation:** status/body/headers/errors/side effects from the **SUT**, not from test-constructed objects.
4. **Counterexample:** opposing or control cases that catch overly permissive or locked-down policies.

Example acceptance statement:

> For `GET /api/admin`, guests without credentials receive `401`; authenticated USER accounts receive `403`; authenticated ADMIN accounts receive `200`.

This states three distinct states and gives tests a much sharper criterion than "endpoint works".

## 3. Tests without assertions: detecting and fixing them

### 3.1. Suspicious code patterns

~~~java
@Test
void noAssertions() throws Exception {
    mockMvc.perform(get("/api/admin"));
}

@Test
void printOnly() throws Exception {
    var response = mockMvc.perform(get("/api/admin")).andReturn();
    System.out.println(response.getResponse().getStatus());
}

@Test
void ignoredResult() {
    client.get().uri("/api/admin").exchange();
}

@Test
void emptyBranch() {
    if (isUserAllowed()) {
        // no assertions
    }
}
~~~

These tests can catch severe setup or request crashes, yet **never check the security contract**. `System.out.println` just prints; `.andReturn()` or `.exchange()` merely collects the response without expressing expectations.

JUnit Jupiter tests do **not** strictly require an `assertEquals` call. Assertions can live inside `.andExpect(...)`, `.expectStatus()`, `StepVerifier`, or `assertThrows(...)`; avoid a rigid rule like "no `assert*` means the test is definitely broken".

### 3.2. Fixing with assertions on observable behavior

~~~java
@Test
void anonymousCannotReadAdminEndpoint() throws Exception {
    mockMvc.perform(get("/api/admin"))
           .andExpect(status().isUnauthorized());
}

@Test
void userCannotReadAdminEndpoint() throws Exception {
    mockMvc.perform(get("/api/admin")
            .with(user("reader").roles("USER")))
           .andExpect(status().isForbidden());
}

@Test
void adminCanReadAdminEndpoint() throws Exception {
    mockMvc.perform(get("/api/admin")
            .with(user("admin").roles("ADMIN")))
           .andExpect(status().isOk())
           .andExpect(content().string("admin"));
}
~~~

This example assumes `SecurityFilterChain` requires authentication on `/api/admin`, allows only `ROLE_ADMIN`, uses an **HTTP Basic entry point** when credentials are absent, and the controller returns `"admin"`. With form login, anonymous requests may get `302` instead of `401`; assertions must match the **actual security chain** rather than blindly copying status codes.

`.andExpect(status().isUnauthorized())` will fail if guests suddenly get `200`, yet still does not prove the provider checks passwords since no credentials were sent. For password checking, see section 6.

## 4. Assertions that only test self-mocked data

### 4.1. Tests creating both input and expected output

~~~java
@Test
void meaninglessRoleTest() {
    var roles = List.of("ROLE_ADMIN", "ROLE_USER");
    assertTrue(roles.contains("ROLE_ADMIN"));
}
~~~

In that test, Spring Security, the authorization manager, and endpoints **never execute**. The assertion inspects the test's own `List`. It says nothing about whether a real user receives authorization.

Another variant:

~~~java
@Test
void fakeJwtClaimsLookCorrect() {
    Jwt jwt = Jwt.withTokenValue("fake")
        .header("alg", "none")
        .claim("scope", "reports.read")
        .build();

    assertEquals("reports.read", jwt.getClaimAsString("scope"));
}
~~~

This merely inspects a `Jwt` object built by the test itself. It **does not** pass a bearer token through a decoder, verify signatures, or execute policy. If the real goal is testing builder/serialization logic, it may serve as an auxiliary unit test, yet naming it "JWT security test" misleads readers.

### 4.2. Never conflate fixtures with the SUT

Distinguish:

- **Fixture:** usernames, roles, JWT claims, mock server responses, pre-inserted test rows.
- **SUT:** Spring Security filters, authentication providers, authorization managers, token decoders/validators, controllers/services, or integration mechanisms under verification.
- **Observation:** response status, errors, principal/authorities computed by the SUT, changed or unchanged database rows, outbound HTTP requests emitted by the SUT.

For instance, constructing an `OAuth2AuthorizedClient` with access token `"fake-token"` and asserting `authorizedClient.getAccessToken().getTokenValue()` equals `"fake-token"` **does not prove the token endpoint was called**. To prove the OAuth2 Client protocol, trigger the token grant and observe a `POST` to the test token endpoint.

### 4.3. Over-mocking can erase the very subject under test

~~~java
// Anti-pattern when the goal is testing the real decoder:
when(jwtDecoder.decode(anyString())).thenReturn(fakeJwt);
~~~

If `JwtDecoder` always returns a Mockito-supplied `Jwt`, the test cannot catch signature, expiration, issuer, or algorithm bugs in the real decoder. That test may fit controller isolation, **yet must never be counted as JWT validation coverage**.

Likewise, mocking `AuthenticationManager` to always accept or mocking a service holding `@PreAuthorize` lets an HTTP `200` pass without touching the mechanisms under test.

## 5. A sample Servlet application for checking test quality

Minimal Spring Boot Servlet app:

~~~java
import java.util.Map;

import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AuditController {

    @GetMapping("/api/public")
    String publicEndpoint() {
        return "public";
    }

    @GetMapping("/api/audit")
    Map<String, String> audit(Authentication authentication) {
        return Map.of("principal", authentication.getName());
    }

    @GetMapping("/api/admin")
    String admin() {
        return "admin";
    }
}
~~~

Security configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
class AuditSecurityConfig {

    @Bean
    SecurityFilterChain chain(HttpSecurity http) throws Exception {
        return http.authorizeHttpRequests(requests -> requests
                    .requestMatchers("/api/public").permitAll()
                    .requestMatchers("/api/admin").hasRole("ADMIN")
                    .requestMatchers("/api/audit").authenticated()
                    .anyRequest().denyAll())
                .httpBasic(Customizer.withDefaults())
                .build();
    }

    @Bean
    PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    UserDetailsService users(PasswordEncoder encoder) {
        return new InMemoryUserDetailsManager(
            User.withUsername("reader")
                .password(encoder.encode("reader-password"))
                .roles("USER")
                .build(),
            User.withUsername("admin")
                .password(encoder.encode("admin-password"))
                .roles("ADMIN")
                .build());
    }
}
~~~

The fixture uses usernames/passwords **for tests only**. Real environments require securely managed accounts and secrets. This config keeps default CSRF; `GET` examples require no CSRF token. To test `POST`, handle CSRF separately.

Test context:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class AuditSecurityTests {
    @Autowired
    MockMvc mockMvc;

    // @Test methods below belong inside this class.
}
~~~

This assumes the Spring Boot application loads the controller and `AuditSecurityConfig`; `@AutoConfigureMockMvc` keeps Spring Security filters enabled by default. Never use `addFilters = false` when testing HTTP security.

## 6. Writing test pairs proving authentication, not just mock principals

### 6.1. Testing policy with a simulated principal

~~~java
@Test
void policyAllowsAnyAlreadyAuthenticatedUserAtAuditEndpoint()
        throws Exception {
    mockMvc.perform(get("/api/audit")
            .with(user("not-in-user-store").roles("USER")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.principal")
            .value("not-in-user-store"));
}
~~~

Useful test: the endpoint requires `authenticated()`, and the `spring-security-test` principal is handled properly. Yet `not-in-user-store` does not even exist in `UserDetailsService`. The test **checks neither account lookup nor passwords**.

### 6.2. Testing authentication with HTTP Basic credentials

~~~java
@Test
void wrongPasswordIsRejected() throws Exception {
    mockMvc.perform(get("/api/audit")
            .with(httpBasic("reader", "wrong-password")))
        .andExpect(status().isUnauthorized());
}

@Test
void rightPasswordIsAuthenticated() throws Exception {
    mockMvc.perform(get("/api/audit")
            .with(httpBasic("reader", "reader-password")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.principal").value("reader"));
}

@Test
void unknownUsernameIsRejected() throws Exception {
    mockMvc.perform(get("/api/audit")
            .with(httpBasic("unknown", "any-password")))
        .andExpect(status().isUnauthorized());
}

@Test
void anonymousRequestIsRejected() throws Exception {
    mockMvc.perform(get("/api/audit"))
        .andExpect(status().isUnauthorized());
}
~~~

`httpBasic(...)` constructs the HTTP Basic header; **it does not attach an already-authenticated principal**. Requests traverse the **test context's** real security filters and provider to verify credentials. This provides stronger authentication evidence than `with(user(...))`.

### 6.3. Adding both sides of authorization

~~~java
@Test
void readerCannotAccessAdmin() throws Exception {
    mockMvc.perform(get("/api/admin")
            .with(httpBasic("reader", "reader-password")))
        .andExpect(status().isForbidden());
}

@Test
void adminCanAccessAdmin() throws Exception {
    mockMvc.perform(get("/api/admin")
            .with(httpBasic("admin", "admin-password")))
        .andExpect(status().isOk())
        .andExpect(content().string("admin"));
}
~~~

With these cases, if `hasRole("ADMIN")` is removed or accidentally changed to `permitAll()`, at least `readerCannotAccessAdmin` fails. If all accounts are rejected due to a broken provider, `adminCanAccessAdmin` fails.

A solid security test suite needs both **positive cases** (valid credentials, sufficient authority) and **negative cases** (missing credentials, wrong credentials, insufficient authority), never just one side.

## 7. Checking the exact goal of each assertion

| Goal to prove | Assertion to observe | Do not stop at |
| --- | --- | --- |
| Guests cannot enter protected endpoint | `401`/redirect per real entry point | `perform(...)` throws no exception |
| USER cannot enter admin | `403` with an **authenticated** user | Simulated user assigned another role in a test list |
| ADMIN is allowed | `200` and expected body | `assertNotNull(mockUser)` |
| Wrong password is rejected | Send wrong HTTP Basic/form credentials, assert auth failure | `@WithMockUser` allowed |
| Badly signed JWT is rejected | Send bearer JWS signed with another key through real decoder, assert `401` | `jwt()` or `mockJwt()` with self-constructed claims |
| Token lacking scope has insufficient authority | Authenticated token missing scope, assert `403` | Asserting a `List` contains `SCOPE_reports.read` |
| CSRF protects write requests | POST missing CSRF `403`, POST with token + proper auth succeeds | Only a `GET` returning `200` |
| Zero side effects when blocked | Data before and after request is unchanged | HTTP `403` response alone |
| OIDC callback verifies ID token | Test IdP/server integration test, real token and validators | `oidcLogin()` creating simulated principal |

You do not need to assert every header/body in every test. Pick strong enough signals to distinguish the scenario. For authorization failures, `403` matters; for authentication failures, the outcome must match that mechanism's entry point. A single status code may not tell which filter rejected, especially when CSRF is involved.

## 8. Reactive tests: `exchange()` does not replace assertions

WebFlux uses `WebTestClient` to test HTTP policies. A weak test:

~~~java
@Test
void emptyReactiveTest() {
    webTestClient.get()
        .uri("/api/admin")
        .exchange();
}
~~~

Still missing expectations on status/body. Better tests:

~~~java
@Test
void mockUserCannotAccessReactiveAdmin() {
    webTestClient.mutateWith(mockUser("reader").roles("USER"))
        .get()
        .uri("/api/admin")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void mockAdminCanAccessReactiveAdmin() {
    webTestClient.mutateWith(mockUser("admin").roles("ADMIN"))
        .get()
        .uri("/api/admin")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("admin");
}
~~~

The example assumes a WebFlux application context with a `SecurityWebFilterChain` requiring `ROLE_ADMIN`, and `webTestClient` bound via `WebTestClient.bindToApplicationContext(context).apply(springSecurity()).configureClient().build()`. With an HTTP Basic entry point, add a guest `401` case; if configured with a form login redirect, assert the redirect rather than `401`.

### 8.1. Testing real passwords in WebFlux

To test `ReactiveAuthenticationManager` and `ReactiveUserDetailsService` instead of a mock user, send a Basic header:

~~~java
@Test
void wrongReactivePasswordIsRejected() {
    webTestClient.get()
        .uri("/api/admin")
        .headers(h -> h.setBasicAuth("admin", "wrong-password"))
        .exchange()
        .expectStatus().isUnauthorized();
}

@Test
void correctReactivePasswordAndRoleWork() {
    webTestClient.get()
        .uri("/api/admin")
        .headers(h -> h.setBasicAuth("admin", "admin-password"))
        .exchange()
        .expectStatus().isOk();
}
~~~

These cases test the real provider only when the **WebFlux test context actually configures HTTP Basic and a user store holding those credentials**. You cannot take the Servlet `SecurityFilterChain` from section 5 and expect `WebTestClient.bindToApplicationContext` to run it: Servlet and Reactive use distinct filter chains.

`WebTestClient.bindToServer()` with `@SpringBootTest(RANDOM_PORT)` also checks the HTTP socket path. `mockUser()`/`mockJwt()` do not transmit principals across the network; when testing real authentication, send headers, cookies, or tokens.

## 9. Reactive publishers: without subscribing, errors go untested

For Reactive method security, the following is too weak:

~~~java
@Test
void monoIsNotNull() {
    Mono<String> result = protectedService.readReport();
    assertNotNull(result);
}
~~~

It only inspects **the publisher object**. Many Reactive chains are *lazy*: authorization, data queries, and errors may execute only upon subscription.

Suppose a Spring service bean has:

~~~java
@PreAuthorize("hasAuthority('REPORT_READ')")
public Mono<String> readReport() {
    return Mono.just("report");
}
~~~

Appropriate tests:

~~~java
@Test
@WithMockUser(authorities = "REPORT_READ")
void permittedUserGetsReport() {
    StepVerifier.create(protectedService.readReport())
        .expectNext("report")
        .verifyComplete();
}

@Test
@WithMockUser(authorities = "PROFILE_READ")
void missingAuthorityIsDenied() {
    StepVerifier.create(protectedService.readReport())
        .expectError(AccessDeniedException.class)
        .verify();
}
~~~

Here the test must enable `@EnableReactiveMethodSecurity`, the service must be a **proxied Spring bean**, and `spring-security-test`/test listeners must populate the Reactor `SecurityContext`. `StepVerifier` actually subscribes and verifies `onNext`/`onComplete` or `onError` signals.

`assertNotNull(result)` can pass even if `@PreAuthorize` is disabled. Conversely, the negative case expecting `AccessDeniedException` catches when the policy stops blocking.

Never call `.subscribe()` manually in a test and exit before the publisher emits; asynchronous checks require explicit completion/error assertions. For non-terminating streams, design `StepVerifier` around publisher semantics with sensible timeouts and cancellation checks where needed.

## 10. Beware assertions checking only mock interactions

Sometimes tests use Mockito:

~~~java
verify(auditRepository).save(any());
~~~

That proves only that code called a mock method. It does not prove a real database saved the row, a transaction committed, or sensitive data is protected.

**Interaction assertions are valuable** when the expected behavior is "do not call a dependency on the denied branch", used in the proper context:

~~~java
// If the service checks authorization before invoking the repository:
assertThrows(AccessDeniedException.class,
    () -> protectedService.deleteRecord("other-owner"));

verifyNoInteractions(repository);
~~~

This is a design-dependent example: `protectedService` must pass through the security proxy or real check, and `repository` is the injected mock underneath. It is inappropriate for asserting an unsubscribed Reactive method. For Reactive services, subscribe with `StepVerifier` first, then check interactions.

**Distinguish two questions:**

- "Was the dependency called?" → `verify(...)`, `verifyNoInteractions(...)` fit.
- "Can an unauthorized user modify real data?" → add an integration test with a real repository/database and assert before/after state.

Never treat a lone `verify(...)` as end-to-end evidence if the mocked dependency is itself responsible for policy enforcement or persistence under test.

## 11. Side effects and negative security properties

Checking `403` is necessary, yet for dangerous operations add proof of **zero side effects**:

~~~java
@Test
void userCannotDeleteAnotherUsersRecord() throws Exception {
    long before = records.count();

    mockMvc.perform(delete("/api/records/{id}", protectedRecordId)
            .with(user("reader").roles("USER"))
            .with(csrf()))
        .andExpect(status().isForbidden());

    assertEquals(before, records.count());
    assertTrue(records.existsById(protectedRecordId));
}
~~~

This example **assumes** repository `records` and `protectedRecordId` are pre-seeded test fixtures and the endpoint actually denies USER. `.with(csrf())` separates **authorization** denials from `403` due to missing CSRF. Without CSRF when CSRF is enabled, the test could pass because the CSRF filter blocked before reaching the permission rule under test.

To avoid checking test setup instead of the SUT, verify `protectedRecordId` exists in the fixture, perform the request, and **re-read repository state afterward**. With a database and `RANDOM_PORT`, ensure the fixture transaction commits so the server sees the row.

### 11.1. Paired test guarding against "deny all"

If the service always returns `403` to every request, "USER is denied" passes. Add a paired case on the same endpoint:

~~~java
@Test
void adminCanDeleteAuthorizedRecord() throws Exception {
    mockMvc.perform(delete("/api/records/{id}", disposableRecordId)
            .with(user("admin").roles("ADMIN"))
            .with(csrf()))
        .andExpect(status().isNoContent());

    assertFalse(records.existsById(disposableRecordId));
}
~~~

Fixture `disposableRecordId` must be separate from the denied case's record, or tests become order-dependent. For soft-delete domains, replace `existsById` with assertions on the soft-deleted flag instead of assuming physical removal.

## 12. JWT/OAuth2/OIDC: never confuse fake principals with validation

| Helper | What it does | Does not prove |
| --- | --- | --- |
| Servlet `with(user(...))` | Simulated principal/roles in MockMvc request | User store/passwords |
| Servlet `with(jwt())` | Simulated `JwtAuthenticationToken` with claims/authorities | JWS signature, `iss`/`aud`/`exp` validation |
| Servlet `with(oauth2Login())` | Simulated post-login `OAuth2AuthenticationToken` | Redirect/callback, token endpoint |
| Servlet `with(oidcLogin())` | Simulated `OidcUser` with claims | ID token signature, nonce, issuer/audience |
| Reactive `mockUser()` | Simulated Reactive authentication | Passwords/HTTP Basic |
| Reactive `mockJwt()` | Simulated JWT principal | `ReactiveJwtDecoder`, JWS signature |
| Reactive `mockOAuth2Login()`/`mockOidcLogin()` | Simulated OAuth2/OIDC principal | Authorization code flow, token exchange |

### 12.1. A good simulated-JWT test when named honestly

~~~java
@Test
void jwtPrincipalWithReadScopeMayAccessReports() throws Exception {
    mockMvc.perform(get("/api/reports")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_reports.read"))))
        .andExpect(status().isOk());
}
~~~

This is a valid **authorization policy test** if `/api/reports` requires `SCOPE_reports.read`. Add a missing-scope `403` case as well. Yet this test **does not run the JWT decoder**; a simulated token carrying a past `exp` value does not automatically trigger a real decoder.

### 12.2. When the requirement is JWT validation

The test must:

1. Configure a real `JwtDecoder`/`ReactiveJwtDecoder` with matching keys and validators.
2. Mint a **genuinely signed** JWS with a test key and send `Authorization: Bearer <token>` on the request.
3. Valid token with sufficient scope → succeeds.
4. Badly signed or expired token → authentication fails, typically `401`.
5. Valid signature/expiry lacking scope → authorization fails, typically `403`.
6. Never mock the decoder to always return a valid token when testing signature/issuer/expiry.

Every assertion must observe how the server processed the token, **not just assert JWT claims before sending**.

### 12.3. When the requirement is OAuth2/OIDC protocol

`oauth2Login()`/`oidcLogin()` can test controllers reading post-login principals. If the requirement is "the client exchanged the authorization code for a valid token", use a test IdP/token server and verify the real HTTP token request. If the requirement is "ID tokens with bad signatures or nonces are rejected", test the real validator/flow. A `200` from a mock principal is insufficient.

## 13. Negative API testing with `401`, `403`, and CSRF

A suite becomes misleading when it checks statuses without knowing **which filter rejected**.

| Request | Context | Typical result | What it proves |
| --- | --- | --- | --- |
| Protected GET, guest, HTTP Basic entry point | Unauthenticated | `401` | Endpoint is not public |
| Admin GET, authenticated USER | Lacks `ROLE_ADMIN` | `403` | Authorization blocks USER |
| Protected POST, authenticated USER, missing CSRF | CSRF enabled | `403` | **CSRF** blocked request; proves nothing about role policy |
| Protected POST, USER with CSRF, lacking authority | Valid CSRF | `403` | Attributable to authorization if matching rule ran |
| Protected POST, ADMIN with CSRF | Sufficient role and CSRF | `2xx` per API | Permitted flow |
| Protected GET, form login | Guest | Typically `302` redirect | Authentication entry point is login page |

Never turn `403` into a blanket claim that "authorization works": `403` can stem from CSRF, a custom access-denied handler, or another policy. To verify a specific rule, **control all other conditions** so requests reach that rule.

## 14. Testing both positive and negative branches

A minimal matrix for an administrative resource:

| Test | Input | Expectation | Bug caught |
| --- | --- | --- | --- |
| Guest blocked | No credentials | `401`/redirect | Accidental `permitAll` |
| User wrong password | Wrong Basic | `401` | Authentication provider accepts bad password |
| User right password | Right Basic | `200` on private endpoint | Provider rejects everyone |
| USER insufficient role | Right Basic with `ROLE_USER` | `403` on admin | Admin policy exposed |
| ADMIN sufficient role | Right Basic with `ROLE_ADMIN` | `200` | Deny-all, broken role mapping |
| Missing CSRF | POST with valid user, no CSRF | `403` | CSRF accidentally disabled |
| Valid CSRF | POST with valid authority and CSRF | `2xx` | Endpoint broken |
| Wrongly signed JWT | JWS signed with another key | `401` | Decoder fails to validate |
| JWT missing scope | Valid JWS, missing scope | `403` | Scope policy exposed |

Not every endpoint needs every row. Scope the matrix to **attack surface and critical components**. A `permitAll` endpoint needs no password test, whereas an endpoint modifying account privileges must test authorization and side effects.

## 15. Using mutation testing to verify assertions catch bugs

High coverage does not mean tests have strong assertions. A test can execute 100% of `SecurityFilterChain` lines while merely calling `perform(...)` without checking status.

**Mutation testing** intentionally alters logic in code to evaluate whether tests catch the change. For example:

~~~java
.requestMatchers("/api/admin").hasRole("ADMIN")
~~~

A hypothetical mutant:

~~~java
.requestMatchers("/api/admin").permitAll()
~~~

If the suite has guest/USER denial tests, it must turn red. If only ADMIN `200` exists, tests stay green even though the policy lost protection.

Not every mutation testing tool automatically mutates Spring Security configs properly. Conditions expressed via DSL, reflection, proxies, or bean wiring can fall outside a tool's mutators. Hence you can run **a manual mutation trial on an isolated branch** and revert afterwards, or pair with tools like PIT where appropriate.

### 15.1. Interpreting mutation outcomes accurately

| Mutation result | Meaning |
| --- | --- |
| **Killed** | A test failed when logic was mutated; positive signal |
| **Survived** | Executed tests failed to catch the mutant; inspect assertions or test scope |
| **No coverage** | Mutant was never executed by existing tests |
| **Timed out/error** | May stem from the mutation, build, or environment; analyze rather than counting as killed |
| **Equivalent mutation** | Code changed without changing behavior for any relevant input; cannot be judged as a real defect |

A mutation score does not capture every security constraint. Use it to pinpoint weak areas and discuss test scenarios, never as a substitute for security reviews or integration tests.

## 16. Evaluating the test suite in CI: layered signals

A solid pipeline does more than run tests — it helps detect tests that are **skipped, ineffective, or over-mocked**.

### 16.1. Base layer: build and JUnit

With Gradle:

~~~groovy
tasks.withType(Test).configureEach {
    useJUnitPlatform()
    testLogging {
        events "failed", "skipped"
    }
    reports {
        junitXml.required = true
        html.required = true
    }
}
~~~

In CI, run the module's real test task:

~~~bash
./gradlew test
~~~

This is an **example command for Gradle projects**, not an instruction to execute during this documentation task. CI must check discovered test counts, skipped counts, and task exit codes. A task reporting `BUILD SUCCESSFUL` with zero discovered tests or all tests `@Disabled` **cannot count as evidence that security tests ran**.

### 16.2. Coverage is only a secondary signal

JaCoCo can report which lines/branches executed:

~~~groovy
plugins {
    id 'jacoco'
}

tasks.named('test') {
    finalizedBy tasks.named('jacocoTestReport')
}

tasks.named('jacocoTestReport') {
    dependsOn tasks.named('test')
    reports {
        xml.required = true
        html.required = true
    }
}
~~~

To enforce coverage thresholds, add `jacocoTestCoverageVerification` with appropriate `violationRules`. Still, a high threshold only proves code executed, not that requests were properly denied or JWTs validated.

For example, `GET /api/admin` with `with(user("admin"))` may execute authorization code without verifying passwords. Coverage cannot distinguish **where the principal came from**.

### 16.3. Static analysis and review patterns

An internal lint rule can flag patterns for review:

- `@Test` containing `perform(...)` or `exchange()` without `andExpect`/`expectStatus`/assertions.
- `StepVerifier` lacking useful signal expectations, or a publisher created without subscribing.
- `System.out.println` as the sole observation.
- `assertTrue(true)`, `assertNotNull(new Object())`, `assertEquals(expected, expected)`.
- Asserting directly on test-created claims/authorities while the test name claims "token verified".
- `@WithMockUser`/`mockJwt()` inside tests named `passwordAuthenticationWorks` or `invalidSignatureIsRejected`.
- `@AutoConfigureMockMvc(addFilters = false)` in classes treated as security integration tests.
- Mocking `JwtDecoder`, `AuthenticationManager`, or a `@PreAuthorize` service in tests claiming to verify those exact components.
- `@Disabled`, `@Ignore`, overly narrow test filters, or tests excluded from CI tasks.
- Negative `403` tests missing CSRF on `POST` when intending to test roles.

**Do not automatically flag every match as a bug.** Some mock-principal tests are well-targeted; some tests print logs for extra diagnostics. Static analysis should emit a **review list** for developers to verify SUT and real behavior rather than blindly counting `assert...` syntax.

## 17. Pull-request review checklist

For every new or modified security test, reviewers check:

1. **Goal:** does the test specify a concrete security constraint?
2. **SUT:** which components actually run — filters, providers, decoders, authorization managers, or only mocks?
3. **Input:** are principals/authorities/claims pre-built by the test, or derived from HTTP credentials through a real provider?
4. **Assertion:** can at least one SUT-observable condition fail if the policy breaks?
5. **Positive/negative pair:** is there both a deny case and an allow case around the boundary?
6. **Cause isolation:** could `403` come from CSRF instead of role? Could `401` come from a missing user fixture instead of password?
7. **Side effects:** are denied requests guaranteed not to alter protected data?
8. **Identity mapping:** do authorities match the policy and come from a trusted source?
9. **Isolation:** are fixtures, sessions, databases, test tokens, and clocks unshared across tests?
10. **CI:** are tests actually discovered and executed? Are any skipped by profiles or tags?
11. **Naming:** is the test name honest about mock/integration scope and the proved behavior?
12. **Failure demonstration:** if `hasRole(...)` is removed or a decoder accepts bad tokens, which test turns red?

An effective review habit is asking the author to name **"the smallest mutation that makes this test fail"**. Without a clear answer, the assertion may not bind the intended behavior.

## 18. A layered testing strategy that avoids self-deception

| Layer | Goal | Example | Cost |
| --- | --- | --- | --- |
| Unit/policy | Independent authorization rules | `@WithMockUser`, `@PreAuthorize`, and `StepVerifier` | Low |
| Mock HTTP integration | Web filters, controllers, method security | `MockMvc` / `WebTestClient` with real chain | Medium |
| Authentication integration | Provider/decoder/authorization triggered from credentials | Real Basic/form/Bearer over mock HTTP | Medium |
| Embedded HTTP | Status/headers/cookies over real sockets | `@SpringBootTest(RANDOM_PORT)` | Higher |
| External protocol contract | Token exchange/OIDC callback/IdP contract | Test Authorization Server or token endpoint | High |
| Environment end-to-end | Proxy/TLS/IdP/session on real paths | Controlled environment, test accounts/secrets | Highest |

There is no need to replace every `@WithMockUser` with real logins. Doing so slows suites down and obscures failure localization. Instead, **keep names and scopes honest**: many fast mock tests cover the permission matrix, paired with targeted integration tests confirming authentication paths are not mocked away.

For OAuth2/OIDC, use fake principals to test post-login logic, while writing separate tests for authorization codes, token endpoints, signatures, and sessions where required. For JWT, use `mockJwt()` to test claims/role policies, paired with real signed JWS tests exercising `JwtDecoder`.

## 19. Practice exercises

### Exercise 1 — Find the missing assertions

Given the test:

~~~java
@Test
void adminEndpoint() throws Exception {
    mockMvc.perform(get("/api/admin"))
           .andDo(print());
}
~~~

Add the proper guest status assertion per entry point, plus USER `403` and ADMIN `200`. Explain why `.andDo(print())` fails to catch an admin endpoint accidentally set to `permitAll()`.

### Exercise 2 — From self-mocked fixture to real authentication

Compare `with(user("reader").roles("USER"))` with `with(httpBasic("reader", "reader-password"))`. Write tests for unknown username, wrong password, and right password. State precisely which tests hit the user store/password encoder.

### Exercise 3 — Separating CSRF and authorization

For `DELETE /api/records/123`, write USER with CSRF lacking role, and ADMIN with CSRF allowed. Then write ADMIN missing CSRF denied. Explain why a missing-CSRF `403` cannot be used to claim the role rule works.

### Exercise 4 — Observing the SUT instead of the fixture

A test creates a JWT with `scope=reports.read` and asserts that very claim. Turn it into a policy test sending `jwt()` to the endpoint, plus a missing-scope case. When the goal is validation, propose valid/invalid-signature/expired JWS tests hitting a real decoder.

### Exercise 5 — Unsubscribed Reactive test

Convert `assertNotNull(service.readReport())` into two `StepVerifier` tests with `@WithMockUser`: `REPORT_READ` receives data, missing `REPORT_READ` emits `AccessDeniedException`. Explain why creating a publisher does not mean authorization ran.

### Exercise 6 — Hypothetical mutation

Suppose security config changes `.hasRole("ADMIN")` to `.permitAll()`. Identify which tests in the section 14 matrix must fail. If none fail, add a negative case; then restore the policy.

### Exercise 7 — Defining a meaningful CI gate

Design a CI job running JUnit, reporting executed/skipped counts, generating coverage, and flagging suspicious tests for review. Do not stop at coverage thresholds: include security "canary" cases that fail whenever rules break.

## 20. Conclusions that must not appear in test reports

| Observed | Valid conclusion | Conclusion exceeding evidence |
| --- | --- | --- |
| `@WithMockUser` with admin role → `200` | Policy admits mock admin | Real password/admin login verified |
| `jwt()` with read scope → `200` | Policy admits simulated JWT principal with scope | Real JWT signature verified |
| `oidcLogin()` with email claim → body returns email | Controller reads simulated OIDC principal properly | OIDC nonce/issuer/signature verified |
| `httpBasic()` wrong password → `401` | Test context rejects wrong credentials through filters | Production system with external IdP works |
| `MockMvc` returns right `401`/`403` | HTTP security in mock Servlet pipeline matches test | Sockets/proxies/TLS verified |
| `RANDOM_PORT` returns `200` | Test HTTP server serves the request | All production routes, accounts, and infra are safe |
| 100% line coverage | Code executed at measured level | All security constraints verified |
| High mutation score | Many tool-scoped mutants killed by tests | Zero remaining security bugs or unmutated logic |

In QA reports, explicitly state **the subject under test**, **whether inputs were simulated or real**, **which components actually ran**, and **uncovered boundaries**. That matters far more than quoting "100% tests passed".

## 21. Summary

**A passing test is not evidence unless it has a failure condition tied to a security requirement.** Tests with no assertions, tests asserting self-constructed data, or tests populating `SecurityContext` and claiming passwords/JWT/OIDC were verified are classic examples of **false confidence**.

To raise the value of a Spring Security test suite:

- Assert real SUT outcomes: status, response, errors, principal, post-request data.
- Include both **allow** and **deny** cases to catch both "permit all" and "deny all" bugs.
- Pick the right boundary: `@WithMockUser`/`mockJwt()` for policy; real credentials/JWS through providers/decoders for authentication.
- For Reactive, subscribe and verify signals with `StepVerifier`.
- Interpret `403` by its true cause without confusing CSRF with missing roles.
- Treat CI, code review, coverage, and mutation testing as **supporting signals**, never replacing security analysis.

## 22. References

- [Spring Security — MockMvc Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html): integrating security filters and MockMvc assertions.
- [Spring Security — MockMvc Authentication](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/authentication.html): `user()`, `httpBasic()`, and authentication requests.
- [Spring Security — MockMvc OAuth2 Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): JWT/OAuth2/OIDC test helpers and simulation scope.
- [Spring Security — Reactive Web Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html): WebTestClient and reactive security tests.
- [Spring Security — Reactive Method Testing](https://docs.spring.io/spring-security/reference/reactive/test/method.html): `StepVerifier` and method authorization tests.
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/): assertions, lifecycle, and test discovery.
- [Gradle — Testing in Java & JVM Projects](https://docs.gradle.org/current/userguide/java_testing.html): test tasks, reports, and test filtering.
- [JaCoCo — Documentation](https://www.jacoco.org/jacoco/trunk/doc/): coverage reports and measurement limits.
- [PIT — Mutation Testing](https://pitest.org/): evaluating mutant-detection capability.
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): `StepVerifier` and Reactive signals.
