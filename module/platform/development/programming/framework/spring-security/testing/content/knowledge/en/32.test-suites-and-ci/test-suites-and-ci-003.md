# Test Names Describing Identity, Action, and Expected Decision

A failing security test in CI should immediately tell the reader: **who is sending the request, what they are doing, and whether the system must allow or deny them according to policy**. If the name is merely `testSecurity()`, `shouldReturn403()`, or `accessTest2()`, the team has to open the source code just to find out whether it represents an anonymous user, an authenticated user lacking permissions, or a request with an invalid CSRF token.

In the **Test Suites and CI** chapter of the **SPRING_SECURITY_TESTING** module, the goal is to organize authentication, authorization, and HTTP protection checks so they remain readable, maintainable, and reliable to analyze. The techniques span from `MockMvc`, `@WithMockUser`, `SecurityContext`, and `WebTestClient` to simulated JWT/OAuth2/OIDC. This lesson focuses on one highly practical rule:

> **Test name = identity/security condition + action + expected decision.**

The rule does not force every team to adopt a single naming syntax, yet those three pieces of information must be unmistakable in the **method name or display name**. For example:

```java
anonymous_whenReadingReports_isUnauthorized()
reader_whenReadingReports_isAllowed()
reader_whenCreatingReportWithCsrf_isForbidden()
editor_whenCreatingReportWithoutCsrf_isForbidden()
editor_whenCreatingReportWithCsrf_isCreated()
```

These five names describe different branches of **the same security contract** without needing to inspect the test method body.

## 1. A test name is part of the security contract

A system can have hundreds of tests returning `200`, `401`, `403`, and redirects. When tests are aggregated in JUnit XML or CI, the method name is the first "label" for identifying regression risk.

Compare:

| Vague name | Contract-reflecting name | Benefit |
| --- | --- | --- |
| `testGet()` | `anonymous_whenReadingReports_isUnauthorized()` | Identifies the identity and blocked action |
| `testRole()` | `readerWithoutWriteRole_whenCreatingReport_isForbidden()` | Distinguishes an authenticated user lacking authority |
| `shouldBe403()` | `editorWithoutCsrf_whenCreatingReport_isForbidden()` | Shows the expected cause is CSRF, not role |
| `testAdmin()` | `admin_whenDeletingAnotherUsersRecord_isForbidden()` | Avoids assuming admin can delete all data |
| `jwtTest()` | `jwtWithInvalidIssuer_whenReadingReports_isUnauthorized()` | Expresses the token condition under test |
| `oauthTest()` | `oauth2CallbackWithWrongState_whenCompletingLogin_isRejected()` | Identifies the OAuth2 flow branch being tested |
| `testReactive()` | `anonymous_whenCallingReactiveAdminEndpoint_isUnauthorized()` | Includes technical context and decision |

In particular, **`403` is not a single cause**: a request can be denied due to missing authority, missing CSRF, improper ownership, or another policy. A name like `shouldReturn403()` only states the HTTP status code; it does not say **why that is the right decision**.

Conversely, a name like `adminCanDoEverything()` represents a dangerous contract: administrative roles can still be constrained by tenant, data scope, sensitive-action policies, and re-authentication requirements. Choose specific enough names so those boundaries stay visible.

## 2. Suggested formula: identity_whenAction_expectedDecision

We choose a Java lowerCamelCase formula with three parts:

```text
<identityOrSecurityState>_when<ActionAndContext>_<expectedDecision>
          |                    |                   |
          |                    |                   +-- security decision
          |                    +-- HTTP operation + resource + condition
          +-- identity, authority, token, session, or anonymous state
```

Examples:

```java
anonymous_whenReadingPrivateProfile_isUnauthorized()
authenticatedUser_whenReadingOwnProfile_isAllowed()
authenticatedUser_whenReadingAnotherUsersProfile_isForbidden()
jwtWithoutOrdersReadScope_whenListingOrders_isForbidden()
expiredJwt_whenListingOrders_isUnauthorized()
loggedInUserWithoutCsrf_whenUpdatingProfile_isForbidden()
validOidcUser_whenReadingDashboard_isAllowed()
```

This convention does not require cramming URL, HTTP method, role, and status code into every name. **Preserving the security-meaningful parts** is what matters most.

### Part 1 — Identity or authentication state

Useful prefixes include:

- `anonymous`, `unauthenticated`: no accepted `Authentication`.
- `reader`, `editor`, `tenantAdmin`: specific business roles; clearly defined in security config.
- `authenticatedUserWithoutWriteScope`: authenticated, yet missing the required authority.
- `jwtWithExpiredSignature` is a **conceptually incorrect** name: a token has an expiration timestamp, whereas a signature is valid or invalid. Separate `expiredJwt` from `jwtWithInvalidSignature`.
- `oauth2UserWithoutRequiredAuthority`, `oidcUserWithVerifiedEmail`: use when the test genuinely checks that condition rather than mocking arbitrary claims.
- `otherTenantUser`: emphasizes ownership/tenant isolation even when roles match.

Identity names do not have to be proper names like `alice` or `bob`; when two names are just sample data, `reader` and `editor` help readers understand the policy better. Proper names remain useful when **the difference between principals** itself is what is under test.

### Part 2 — Action with context

Good:

```text
whenReadingReports
whenCreatingReportWithCsrf
whenDeletingAnotherTenantsInvoice
whenCompletingOauth2CallbackWithWrongState
whenCallingResourceServerWithInvalidAudience
```

Low-information:

```text
whenRequest
whenCall
whenGet
whenTest
```

If `GET /api/reports` and `POST /api/reports` have different policies, `whenReadingReports` and `whenCreatingReport` are better than calling both `whenAccessingReports`. For method-level security, names can be based on business operations such as `whenApprovingTransfer` rather than a generic `whenCallingService`.

### Part 3 — Expected decision

You can adopt a consistent vocabulary:

| Suffix | When to use | Typical verification |
| --- | --- | --- |
| `isAllowed` | Request is valid under policy | `200 OK`, `204 No Content`, or appropriate business response |
| `isCreated` | Resource creation is permitted and succeeds | `201 Created` |
| `isUnauthorized` | Server requires authentication or rejects credentials | `401 Unauthorized` |
| `isForbidden` | Request is blocked by policy/CSRF | `403 Forbidden` |
| `redirectsToLogin` | Web application redirects to the login page | `302/303` with valid `Location` |
| `isNotFoundToHideExistence` | Policy intentionally returns 404 to avoid disclosing resource existence | `404 Not Found` |
| `isRejectedAsInvalidRequest` | Authentication syntax/parameters are invalid per contract | Typically `400 Bad Request` |
| `keepsSessionUnauthenticated` | Failed SSO callback must not create a logged-in session | Next request still cannot enter protected routes |

**Choose the decision from the security policy under test**, rather than mechanically inferring it from the identity. A browser app using form login may redirect anonymous users instead of returning 401; a Resource Server with HTTP Bearer typically returns 401 for unauthenticated requests; an API may deliberately return 404 when hiding resource existence.

## 3. Naming matrix by denial reason

A solid test suite does not only contain "happy path" tests, but distinguishes these denial types:

| Principal / condition | Action | Expected under matching config |
| --- | --- | --- |
| Anonymous | GET resource requiring login | 401 or redirect to login |
| Logged in, sufficient role | GET allowed resource | 200 |
| Logged in, insufficient role | GET resource requiring another role | 403 |
| Logged in, right role, not owner | GET another user's resource | 403 or 404 per policy |
| Sufficient role, missing CSRF | POST form with CSRF protection | 403 |
| Sufficient role, valid CSRF | POST valid form | 200/201/204 per API |
| Simulated JWT with right scope | GET Resource Server route | Allowed by scope, **does not test JWT signature** |
| Signed JWT with wrong issuer | GET Resource Server route | 401 when real decoder rejects |
| Valid token lacking scope | GET Resource Server route | 403 |
| OAuth2 callback wrong `state` | Complete login | Login does not succeed |
| OIDC ID token wrong issuer/audience/nonce | Complete OIDC login | Trusted session not created |
| User from tenant A | Modify tenant B resource | Denied under ownership policy |

Test names should help distinguish **tests using a simulated principal** from tests exercising **real authentication mechanisms**. If you use `jwt()` to attach simulated authentication, do not name the test `invalidSignatureIsRejected()` because the decoder **never gets a chance to verify the signature**. The condition stated in the name must actually be exercised by the fixture and assertions.

## 4. Servlet example: a SecurityFilterChain for consistent naming

Let's build a minimal application using Spring Boot 3.x, Spring Security 6.x, and Spring MVC. The report-reading endpoint requires `ROLE_READER`; the report-creation endpoint requires `ROLE_EDITOR` and a valid CSRF token. HTTP Basic is enabled so unauthenticated requests receive `401` in this example. Tests with `user(...)` focus on policy; they are not real password tests.

Gradle dependencies:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

Security configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ReportsSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/reports")
                    .hasRole("READER")
                .requestMatchers(HttpMethod.POST, "/api/reports")
                    .hasRole("EDITOR")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            // CSRF remains enabled by default configuration.
            .build();
    }
}
```

Illustrative controller:

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/reports")
class ReportsController {

    @GetMapping
    String list() {
        return "reports-visible";
    }

    @PostMapping
    ResponseEntity<String> create() {
        return ResponseEntity.status(HttpStatus.CREATED)
            .body("report-created");
    }
}
```

The example does not access a database; its purpose is to observe security decisions over HTTP. If a real system persists data, add assertions that denied requests **create no records** and manage transactions/test isolation according to the project's data policy.

## 5. MockMvc: test names whose contract is readable from CI reports alone

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class ReportsSecurityContractTests {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymous_whenReadingReports_isUnauthorized()
            throws Exception {
        mvc.perform(get("/api/reports"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void reader_whenReadingReports_isAllowed()
            throws Exception {
        mvc.perform(get("/api/reports")
                .with(user("alice").roles("READER")))
            .andExpect(status().isOk())
            .andExpect(content().string("reports-visible"));
    }

    @Test
    void editorWithoutReadRole_whenReadingReports_isForbidden()
            throws Exception {
        mvc.perform(get("/api/reports")
                .with(user("bob").roles("EDITOR")))
            .andExpect(status().isForbidden());
    }

    @Test
    void reader_whenCreatingReportWithCsrf_isForbidden()
            throws Exception {
        mvc.perform(post("/api/reports")
                .with(user("alice").roles("READER"))
                .with(csrf()))
            .andExpect(status().isForbidden());
    }

    @Test
    void editor_whenCreatingReportWithoutCsrf_isForbidden()
            throws Exception {
        mvc.perform(post("/api/reports")
                .with(user("bob").roles("EDITOR")))
            .andExpect(status().isForbidden());
    }

    @Test
    void editor_whenCreatingReportWithCsrf_isCreated()
            throws Exception {
        mvc.perform(post("/api/reports")
                .with(user("bob").roles("EDITOR"))
                .with(csrf()))
            .andExpect(status().isCreated())
            .andExpect(content().string("report-created"));
    }
}
```

What matters is not just readable names, but how **other conditions are held constant** so each test measures the right cause:

- `reader_whenCreatingReportWithCsrf_isForbidden`: provides **valid CSRF**, so the request is denied for lacking `EDITOR`, not blocked early by CSRF.
- `editor_whenCreatingReportWithoutCsrf_isForbidden`: provides **the right role**, so `403` proves the CSRF policy in this configuration.
- `editor_whenCreatingReportWithCsrf_isCreated`: has both the right role and CSRF, confirming the endpoint truly permits valid cases.
- `anonymous_whenReadingReports_isUnauthorized`: uses GET so CSRF does not skew the authentication conclusion.
- `editorWithoutReadRole_whenReadingReports_isForbidden`: proves a user with another role does not implicitly receive read access.

These six tests form a small yet informative matrix: the same URL, two HTTP methods, three identity states, and two CSRF conditions.

### Accurate test names do not mean the test checks every security layer

`user("alice").roles("READER")` is a `spring-security-test` request post-processor: it supplies principal/authorities to MockMvc and **does not verify HTTP Basic passwords**. A separate test using `.with(httpBasic("alice", "wrong-password"))` is only appropriate when the application context has a real `UserDetailsService` and password encoder to authenticate against.

Do not call methods using `user()` a "real login authentication test". You can name them:

```text
readerWithMockAuthentication_whenReadingReports_isAllowed
wrongBasicPassword_whenReadingReports_isUnauthorized
```

if the team needs to distinguish **simulated fixtures** from **real credential processing** right in the method name; there is no need to add the word `mock` to every authorization test if the class scope and documentation already make that clear.

## 6. Separating authentication, authorization, CSRF, and business rules

One HTTP status code can originate in multiple layers. If a test name only states the status code, after refactoring the security chain you may get the same code for **a different reason**.

```text
HTTP request
    |
    +-- CSRF filter: POST missing token -> may return 403
    |
    +-- Authentication filter: wrong credentials -> may return 401
    |
    +-- Authorization: has Authentication but lacks role -> 403
    |
    +-- Controller / service: business rule -> 400, 403, 404...
```

When testing a specific cause:

1. **Fix prerequisites.** For instance, a "missing role" test needs valid CSRF on POST and a valid Authentication.
2. **Assert observable behavior.** Status, redirect, `WWW-Authenticate` header, body, or unchanged data per contract.
3. **Do not infer cause from status alone.** When needed, verify events, mock interactions, or handlers by isolating components at the right level; do not write weak tests with overclaiming names.
4. **Create control pairs.** With role vs. without role; with CSRF vs. without CSRF; valid token vs. invalid token.
5. **Keep status codes aligned with policy.** Do not force form login to return 401 if the app is designed to redirect; do not force an API hiding resource existence to return 403 when policy chooses 404.

Example of an overclaiming name:

```java
// Wrong purpose: cannot prove JWT signature from .with(jwt()).
void invalidJwtSignature_whenReadingReports_isUnauthorized() {
    // mvc.perform(... .with(jwt())) ...
}
```

In that case, change the **fixture and test type** to send a real signed JWT via `Authorization: Bearer ...` and let the `JwtDecoder`/validators run; or rename it to reflect what is actually measured, such as `jwtWithoutReadScope_whenReadingReports_isForbidden()`.

## 7. Using @DisplayName for natural-language readability and JUnit reports

Java method names can remain stable per codebase conventions, while `@DisplayName` lets CI report readers see natural descriptions:

```java
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;

@DisplayName("Report security: identity, action, decision")
class ReportsSecurityDisplayNameTests {

    @Test
    @DisplayName("Anonymous reading report list -> 401 Unauthorized")
    void anonymous_whenReadingReports_isUnauthorized() {
        // Call MockMvc as in the previous section.
    }

    @Test
    @DisplayName("Editor creating report without CSRF -> 403 Forbidden")
    void editor_whenCreatingReportWithoutCsrf_isForbidden() {
        // Call MockMvc as in the previous section.
    }
}
```

This snippet illustrates naming; **do not copy empty method bodies as real tests**. In a project, `@Test` methods must contain assertions or call an actual assertion helper.

Benefits and limitations:

- Consistent method names help IDE search, Git blame, `--tests` filters, and code review discussions.
- `@DisplayName` helps humans reading JUnit results; some CI tools show `display-name`, while others show `className + methodName`. Keep **both** meaningful rather than relying entirely on one report view.
- Do not put access tokens, SAML assertions, personal emails, or sensitive data into `@DisplayName` or `@ParameterizedTest` names: they may be stored in long-lived CI artifacts.

Standardize on one language for method names (English `lowerCamelCase` in this lesson) and localized display names if the team needs them. What matters is that reading the name leaves no guesswork about the security condition.

## 8. Parameterized tests: every case name must keep identity clear

Parameterized tests work well when multiple identities perform the same action. However, names like `testAccessParameterized[1]`, `testAccessParameterized[2]` are unhelpful in CI without labels for each row.

Example using the same security config from section 4:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@ParameterizedTest(name =
    "Identity role={0} reads reports: HTTP decision {1}")
@CsvSource({
    "READER, 200",
    "EDITOR, 403"
})
void authenticatedRole_whenReadingReports_matchesExpectedDecision(
        String role, int expectedStatus) throws Exception {

    mvc.perform(get("/api/reports")
            .with(user("test-user").roles(role)))
        .andExpect(status().is(expectedStatus));
}
```

Place this method **inside `ReportsSecurityContractTests`**, which already has `mvc`. Each row's JUnit display name will contain the role, action, and expected status. Do not reuse a multi-role method named `reader_whenReadingReports_isAllowed()`: that name is inaccurate for the `EDITOR` row.

Recommended practices:

- Set `@ParameterizedTest(name = "...")` including identity and decision; avoid bare `{index}`.
- With multiple conditions like `principal`, `scope`, `tenant`, and `csrf`, use `@MethodSource` returning a **meaningful case label** instead of cramming unreadable strings into `CsvSource`.
- Ensure each case has an independent fixture; do not reuse unreset `SecurityContext`, session, or database state.
- Do not generate random data without a clear seed/trace in the test name; CI must be able to reproduce any failure.

## 9. JWT, opaque tokens, and OAuth2/OIDC: names must state the verification depth

In the **SPRING_SECURITY_TESTING** module, there are many helpers that simulate `Authentication`. Test names must accurately reflect **the layer being measured**:

| Mechanism | Common helper | Accurate test name | Should not claim |
| --- | --- | --- | --- |
| Servlet mock principal | `user()`, `@WithMockUser` | `reader_whenReadingReports_isAllowed` | Real password was verified |
| Servlet JWT authorization | `jwt()` | `jwtWithoutReadScope_whenReadingReports_isForbidden` | JWT signature was checked |
| Servlet opaque-token authorization | `opaqueToken()` | `opaquePrincipalWithoutPermission_whenReadingReports_isForbidden` | Introspection executed |
| OAuth2 Client | `oauth2Client("catalog")` | `catalogAuthorizedClientWithReadScope_whenCallingCatalog_isAllowed` | Authorization Code was exchanged |
| OAuth2 Login | `oauth2Login()` | `oauth2PrincipalWithoutAdminRole_whenReadingAdminPage_isForbidden` | Callback/state/token endpoint ran |
| OIDC Login | `oidcLogin()` | `oidcPrincipalWithProfileClaim_whenReadingProfile_isAllowed` | ID token/JWKS/nonce were verified |
| Reactive | `mockUser()`, `mockJwt()`, `mockOAuth2Login()` | `jwtPrincipalWithoutScope_whenCallingReactiveApi_isForbidden` | Request sent a real signed JWT over HTTP |

Dedicated **scope-testing code** example for a Servlet Resource Server app with `hasAuthority("SCOPE_reports:read")`:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void jwtWithoutReportsReadScope_whenReadingReports_isForbidden()
        throws Exception {

    mvc.perform(get("/api/reports")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_other:read"))))
        .andExpect(status().isForbidden());
}
```

**This is an example for a Resource Server configuration different from the HTTP Basic config in section 4.** When applying it, you must configure `oauth2ResourceServer().jwt()` and the corresponding scope rule. `jwt()` attaches a simulated `Authentication`; the test above does **not** run JWT signature, `issuer`, `audience`, or clock validation.

For real tests, names should match the fixtures:

```text
jwtWithWrongSignature_whenReadingReports_isUnauthorized
jwtWithWrongIssuer_whenReadingReports_isUnauthorized
expiredJwt_whenReadingReports_isUnauthorized
validJwtWithoutReadScope_whenReadingReports_isForbidden
oidcCallbackWithInvalidNonce_whenCompletingLogin_isRejected
oauth2CallbackWithWrongState_whenCompletingLogin_isRejected
opaqueTokenWithInactiveIntrospection_whenReadingReports_isUnauthorized
```

These tests are only meaningful if they **send real credentials/protocol responses** into the filter and let the real decoder, introspector, or login handler validate them. Do not name a test `wrongIssuer` if the token also has an invalid signature: the test may be rejected for a different reason.

## 10. Reactive WebTestClient: keep all three parts of the name

With WebFlux, use `SecurityWebFilterChain` and `WebTestClient` bound to the `ApplicationContext`. `mockUser()` verifies authorization when the request already has a simulated principal:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class ReactiveReportsSecurityContractTests {

    @Autowired ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void reactiveReader_whenReadingReports_isAllowed() {
        client.mutateWith(mockUser("alice").roles("READER"))
            .get().uri("/api/reports")
            .exchange()
            .expectStatus().isOk();
    }

    @Test
    void reactiveUserWithoutReadRole_whenReadingReports_isForbidden() {
        client.mutateWith(mockUser("bob").roles("EDITOR"))
            .get().uri("/api/reports")
            .exchange()
            .expectStatus().isForbidden();
    }
}
```

**Prerequisite:** this example is specifically for a WebFlux application with a `SecurityWebFilterChain` whose `GET /api/reports` route requires `hasRole("READER")`, a controller returning success, and tests using `spring-security-test`. It **does not run verbatim in the Servlet project** from section 4 without switching the application to WebFlux.

In a remote integration test using `WebTestClient.bindToServer()`, mock mutators do not transmit a Java `Authentication` object across processes to the HTTP server. You must send real Basic/Bearer/cookies. Hence a name like `validJwt_whenCallingRemoteReportsApi_isAllowed()` must be backed by a real signed JWT and a real decoder/validator; it cannot be proved with `mockJwt()` alone.

## 11. Class names and suite structure aid fault localization

Method names carry three parts, while **class names** locate the scope:

```text
ReportsAuthorizationMockMvcTests
ReportsAuthenticationHttpIntegrationTests
ReportsCsrfMockMvcTests
JwtSignatureValidationIntegrationTests
Oauth2LoginCallbackIntegrationTests
OidcTokenValidationIntegrationTests
ReactiveReportsAuthorizationWebTestClientTests
```

You do not need to repeat every detail in both the class and method names. A class named `ReportsCsrfMockMvcTests` can have `editor_whenCreatingWithoutCsrf_isForbidden`, because identity and action remain clear.

Split tests based on **contract and integration level**, not merely whichever file is convenient:

1. **Authorization tests**: MockMvc/WebTestClient with `user()`, `mockUser()`, `jwt()`, `oauth2Login()`; fast and isolated.
2. **Authentication mechanism tests**: JWT decoder, opaque introspection, HTTP Basic/form login, OAuth2/OIDC callbacks, SAML2 validation; require real fixtures and proper assertions.
3. **HTTP integration tests**: real port, cookies/sessions/CSRF, persistence, and network/transaction boundaries.
4. **End-to-end tests**: browser, test IdP, reverse proxy, CORS/cookie/SameSite, and near-production deployment paths.

A failing test named `jwtWithWrongIssuer_whenReadingReports_isUnauthorized` inside `JwtSignatureValidationIntegrationTests` pinpoints the issue far more clearly than `test4` under `SecurityTests`.

## 12. CI: information needed when a test fails

In CI, results are typically consumed as **JUnit XML**, summaries, and HTML reports. The test suite should supply enough context so an engineer who did not just write the code can triage it.

| Information | Source | Example |
| --- | --- | --- |
| Test class | JUnit package/class | `ReportsSecurityContractTests` |
| Method/display name | `@Test`, `@DisplayName` | `editor_whenCreatingReportWithoutCsrf_isForbidden` |
| Current condition | Fixture and assertions | Authenticated editor, missing CSRF |
| Expected | Matcher | HTTP 403 |
| Actual | Assertion failure | HTTP 201 |
| Security impact | Analysis after reading test | State-changing request bypassed CSRF |
| How to reproduce | Gradle/JUnit filter command and fixture | Run exact test class/method |

Illustrative local commands (*not* execution steps in this article):

```bash
# Run all unit and integration tests attached to the test task.
./gradlew test

# Run a class with a clear security contract.
./gradlew test --tests '*ReportsSecurityContractTests'

# Run one specific case during investigation.
./gradlew test --tests \
  '*ReportsSecurityContractTests.editor_whenCreatingReportWithoutCsrf_isForbidden'
```

Stable method names make re-running a single case with `--tests` much easier. `@DisplayName` helps report readers, but filtering tests by display name varies across tools; use method/class names when running Gradle to avoid depending on report UI behavior.

### Example Gradle test report configuration

```gradle
tasks.named("test", Test) {
    useJUnitPlatform()

    reports {
        junitXml.required = true
        html.required = true
    }

    testLogging {
        events("FAILED", "SKIPPED")
        exceptionFormat = org.gradle.api.tasks.testing.logging.TestExceptionFormat.FULL
    }
}
```

Depending on Gradle configuration, XML reports typically go to `build/test-results/test/` and HTML reports to `build/reports/tests/test/`. Never let reports print access tokens, passwords, session cookies, or raw authorization codes: test names and exception messages can become **archived CI artifacts**.

### Example CI workflow

Below is a sample GitHub Actions workflow that runs build/test and retains reports even on test failure. `gradle/actions/setup-gradle` provides Gradle caching; the Java version must match the actual project.

```yaml
name: Security test suite

on:
  pull_request:
  push:
    branches: [main]

jobs:
  security-tests:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
      - uses: gradle/actions/setup-gradle@v4
      - name: Run tests
        run: ./gradlew test
      - name: Upload test results
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: junit-security-results
          path: |
            build/test-results/test/
            build/reports/tests/test/
          if-no-files-found: warn
```

The workflow above is a **teaching template**, not a file to be created in this STEP 4 NEW. In real projects, ensure the wrapper is executable, account for dependency proxies/registries, pin workflow action versions, split test tasks when using multiple source sets, and restrict artifact access permissions. Never expose test secrets in report output; if an integration test must call an IdP, provision dedicated test credentials via secure secrets/fixtures.

## 13. Avoiding "false green" names and brittle CI tests

Descriptive names are necessary, yet **insufficient** if the test fails to control preconditions.

### Avoid confusing the cause of 403

A test `reader_whenCreatingReport_isForbidden` might return 403 immediately due to missing CSRF, **rather than** a missing role. To measure the `ROLE_EDITOR` rule, pass `.with(csrf())` and name it `reader_whenCreatingReportWithCsrf_isForbidden`.

### Avoid using mock identities when testing real authentication

`@WithMockUser` makes many tests look like "login succeeded", yet verifies neither passwords, JWT signatures, nor OAuth2/OIDC. Scope classes properly and write integration tests with real credentials/protocols where required.

### Avoid sharing SecurityContext across tests

`SecurityContextHolder` is typically `ThreadLocal`-based in Servlet apps. Do not manually call `SecurityContextHolder.setContext(...)` and forget `clearContext()`; a subsequent JUnit test might be "allowed" due to the prior test's identity. Spring Security Test provides listeners for `@WithMockUser`, but custom threads/tasks still need cleanup. A well-named suite polluted by cross-test identity leakage remains untrustworthy.

### Avoid sharing sessions/cookies/tokens across scenarios

An anonymous test must genuinely have **no logged-in session**. Reusing a `MockHttpSession` or a shared mutable client after a login test can make `anonymous_whenReadingReports_isUnauthorized` no longer anonymous. With WebTestClient/MockMvc, create independent requests and check fixtures per case.

### Avoid letting a previous test's data dictate outcomes

Authorization can depend on owner and tenant records in the database. In HTTP integration tests, JUnit transactions do not automatically roll back transactions committed on server threads. Clean up committed data in the right place; do not assume `@Transactional` on the test removes rows created by HTTP requests.

### Avoid implementation-coupled names instead of contract names

A name like `filter3_callsMethodX()` quickly goes stale during refactoring. A name like `anonymous_whenReadingReports_isUnauthorized()` describes a policy that remains valid even when controllers or filters are reorganized. Name after behavior unless a unit test specifically measures interaction with a collaborator.

### Avoid swallowing failures and blind retries

A security test failing because a request that should be blocked actually succeeded is a bug to fix, not a reason to add `Thread.sleep()` or loop retries. For network/clock/IdP cases, use bounded timeouts and deterministic test fixtures; if infrastructure retries are needed, clearly separate environment errors from policy failures and preserve actionable failure results.

## 14. Pre-merge test naming review checklist

For every new or modified test, ask:

- [ ] Does the name state **identity or security condition**: anonymous, which role, which token/authority, which tenant?
- [ ] Does the name state **the action**: reading, creating, updating, deleting, callback, calling which API?
- [ ] Does the name state **the decision**: allowed, forbidden, unauthorized, redirect, rejected?
- [ ] If returning 403, does the test fix CSRF/role/ownership so it **cannot measure the wrong cause**?
- [ ] If the name claims invalid JWT signature/issuer, does the fixture send a **real JWT through the decoder**?
- [ ] If the name claims OAuth2/OIDC login, does the test genuinely traverse state/callback/token/nonce or merely attach a simulated principal?
- [ ] If parameterized, does each row's name include identity and expected decision instead of only an index?
- [ ] If running over real HTTP, do requests carry proper credentials/sessions/cookies and clean up data independently?
- [ ] Do names and display names avoid leaking tokens, passwords, emails, PII, or sensitive data into CI artifacts?
- [ ] When a test fails, can another engineer understand the expected reason **solely from the name, assertions, and failure output**?

Do not rename tests purely for cosmetics. If renaming reveals that you **have not set up the case's preconditions properly**, fix the fixture/assertions to match the contract as well.

## 15. Practice exercises

1. Rename `testCreate()`, `testRead()`, and `forbiddenTest()` in a suite using `identity_whenAction_expectedDecision`; note which information was previously missing.
2. Write three tests for `GET /api/reports`: anonymous gets 401, reader gets 200, editor lacking read role gets 403. Do not change security config between cases.
3. Write two tests for `POST /api/reports` that both return 403 but for different reasons: reader **with CSRF** still lacks the role; editor **without CSRF** is blocked. Name them so reports clearly distinguish the two.
4. Add an editor **with CSRF** case succeeding with 201. Explain why this control case is necessary alongside the two negative cases.
5. Convert the reader/editor pair into a `@ParameterizedTest` with `name = "..."`, ensuring each invocation in the report contains the role and expected HTTP decision.
6. For a Resource Server, create two test groups: `jwtWithoutReadScope_whenReadingReports_isForbidden` using `jwt()`; and `jwtWithInvalidSignature_whenReadingReports_isUnauthorized` sending a wrongly signed bearer token through the real decoder. Document the evidence provided by each group.
7. Write `oauth2CallbackWithWrongState_whenCompletingLogin_isRejected` via the real HTTP flow and contrast it with `oauth2PrincipalWithoutAdminRole_whenReadingAdminPage_isForbidden` using `oauth2Login()`.
8. On WebFlux, use `WebTestClient.bindToApplicationContext(...)` and `mockUser()` to test role rules. Switch to `bindToServer()`, send real credentials, and explain why the test name must reflect that scope.
9. Inspect a JUnit XML or HTML report in CI. Relying solely on the failed test name, identify the identity, action, and expected decision; fix names/fixtures for any unclear cases.
10. Build a review table covering 401, 403, 404, login redirects, and CSRF; identify which response matches the system's contract rather than forcing every app to return the same status.

## 16. Key takeaways

- **Test names are the human-readable part of the security contract:** which identity, which action, which decision.
- **The `identity_whenAction_expectedDecision` convention makes CI reports self-explanatory**, provided vocabulary is consistent and names carry full context.
- **401, 403, redirects, and 404 cannot substitute for the root cause.** Names must express the security condition, while fixtures must isolate the exact branch under measurement.
- **Match names to test depth:** `user()`, `jwt()`, and `oauth2Login()` simulate authentication; real decoders, introspectors, and callbacks require dedicated integration tests.
- **`@DisplayName` and parameterized invocation names improve triage**, yet method names must remain stable so IDEs/Gradle/CI can locate tests reliably.
- **Include both denied and allowed cases.** A test that only sees 403 might pass due to missing CSRF, wrong routes, or another config mistake.
- **Keep tests independent and free of credential leaks.** SecurityContext, sessions, JWT/tokens, databases, and CI reports must be isolated, cleaned up, and protected.
- **Good names must pair with meaningful assertions.** Never write names claiming signature, role, or real login verification when the test does not exercise the corresponding mechanism.

In **SPRING_SECURITY_TESTING**, an engineer reading a failing test line like `editor_whenCreatingReportWithoutCsrf_isForbidden` needs to know immediately **who is doing what and what security decision is expected**. Only when names, fixtures, and assertions tell the same story do security test suites truly pay off in code review, regression detection, and CI.
