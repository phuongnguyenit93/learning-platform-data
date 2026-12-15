# Spring Security Test Support in Account Recovery Flows

## 1. Lesson Objectives

A recovery endpoint returning `204 No Content` is not sufficient proof that an account is properly protected. The request might have bypassed the filter chain, a mock principal might be masking login bugs, or the session on the next request might still retain privileges the user should not yet have.

In the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, this lesson uses Spring Security Test to inspect the boundaries between HTTP, identity, and recovery business logic. The context covers users who lost their password, MFA, passkey, or authentication device. The goal is verifying who may invoke an operation, what proof is verified where, and what access remains afterward.

After this lesson, you should be able to:

- Attach Spring Security to MockMvc and confirm requests actually traverse the security configuration under test.
- Choose the right tool to create anonymous requests, mock principals, or requests authenticated via real mechanisms.
- Test CSRF independently of recovery proofs and user authorities.
- Verify requests are rejected before business logic triggers side effects.
- Test method security through real Spring-proxied beans.
- Track privileges across multiple requests to catch auto-login, improper context saving, or incomplete session revocation.
- Identify which parts require real services and persistence instead of mocks alone.

Examples use Java 17+, Servlet MVC, JUnit Jupiter, and Spring Security **6.5** APIs. This is a reference baseline for reading the examples, not a claim about the latest release or a mandate to upgrade systems. When applying, use dependencies managed by your project's BOM and consult documentation for your exact release line.

## 2. Write Security Requirements Before Writing Tests

Suppose the application has the following policy:

1. Unauthenticated users may initiate recovery and submit proof to complete recovery.
2. Both endpoints still enforce CSRF in web interfaces using sessions/cookies.
3. Completing a password reset does not automatically establish a full login session.
4. Support staff permission to review recovery cases does not equate to permission to use the supported user's account.
5. Recovery proof is valid only for its intended purpose, target subject, lifetime, and usage count.

This is the lesson's illustrative policy. A system that permits logging in after recovery must have a dedicated test suite for authentication requirements, session fixation, and granted authorities; you cannot flip one assertion and treat the two policies as equivalent.

| Invariant to Maintain | HTTP Signal to Observe | Additional Evidence to Observe |
| --- | --- | --- |
| Anonymous users can initiate recovery | Valid request receives published response | Not redirected to login; no full authentication created |
| Invalid CSRF is blocked | Under sample config: `403` | Recovery service was not invoked |
| Invalid proof does not change credentials | Error response per contract | Credentials, tokens, and account state unchanged |
| Recovery does not become full sign-in | Next request to protected resource is rejected | No full context persisted into session or other credentials |
| Support privileges stay separately scoped | Reviewer accesses support endpoints but not user profile | Real business checks on object/tenant |
| Single-use proof | Reuse attempt does not complete | Exactly one state transition persisted |

Status codes must align with the concrete configuration. An API whose entry point returns `401` differs from a form-login app redirecting `302`. A `403` can also originate from either CSRF or authorization; verify which layer rejected the request before drawing conclusions.

## 3. Where Does Spring Security Test Sit in the Testing Architecture?

A useful model for recovery splits tests by execution boundary:

```mermaid
flowchart TD
    A[Unit tests for policy and state machine] --> B[MVC tests with security filter chain]
    B --> C[Integration tests with real service and persistence]
    C --> D[Multi-request HTTP or browser tests]
    A --> E[Expiration, purpose, valid state transitions]
    B --> F[CSRF, matchers, principals, HTTP contract]
    C --> G[Single-use consume, transactions, credential revocation]
    D --> H[Cookies, redirects, sessions, and browser behavior]
```

These layers complement one another. MockMvc with the filter chain catches matcher bugs or missing CSRF. It does not prove the atomicity of a database token-update statement. A test with mocked services also does not prove email, MFA, or passkey providers actually work.

State the boundary explicitly in test names or descriptions:

```text
MVC: csrf_invalid_does_not_invoke_recovery_service
SERVICE: consumed_proof_cannot_change_password_again
PERSISTENCE: concurrent_consumption_has_exactly_one_winner
HTTP: old_browser_session_cannot_access_profile_after_revocation
```

Test names stating precondition and outcome avoid labeling a test that merely calls a controller directly as "security integration."

## 4. Prepare Dependencies and Attach the Filter Chain

In a project already managing Spring dependencies, add the appropriate test libraries. The Gradle example below illustrates dependencies assuming versions are managed by a BOM:

```groovy
dependencies {
    testImplementation("org.springframework.security:spring-security-test")
    testImplementation("org.springframework:spring-test")
    testImplementation("org.junit.jupiter:junit-jupiter")
    testImplementation("org.mockito:mockito-core")
    testImplementation("org.assertj:assertj-core")
}

test {
    useJUnitPlatform()
}
```

The sample application also requires matching MVC, Security, and JSON libraries. In Spring Boot, starter-test and managed dependencies usually supply part of these libraries. Never mix `spring-security-test` from a different release line than runtime.

When building MockMvc manually from a web application context, apply the integration configurer:

```java
import static org.springframework.security.test.web.servlet.setup
        .SecurityMockMvcConfigurers.springSecurity;

mockMvc = MockMvcBuilders.webAppContextSetup(webContext)
        .apply(springSecurity())
        .build();
```

`springSecurity()` wires Spring Security Test support into MockMvc, including the security filter and test context support. Calling a controller directly or building `standaloneSetup` without matching filter setup does not yield the same evidence. See [MockMvc Setup with Spring Security](https://docs.spring.io/spring-security/reference/6.5/servlet/test/mockmvc/setup.html).

If your framework auto-configures MockMvc, verify the filter is enabled and the application's real configuration is loaded. Do not add the filter a second time just to "be sure." A useful sanity check is sending a request without CSRF to a protected endpoint and confirming the service is never called.

With multiple `SecurityFilterChain` beans, tests must load the exact configuration set and target every relevant route group. A permissive test chain matching everything can mask ordering bugs or `securityMatcher` errors in production configuration.

## 5. Distinguish Identity-Creation Tools in Tests

| Tool | What the Test Receives | What Cannot Be Inferred From This Tool Alone |
| --- | --- | --- |
| `anonymous()` | Request carrying anonymous context to test public routes | Recovery proof is valid |
| `user("alice")` | Per-request mock principal | Alice's password was verified |
| `@WithMockUser` | Mock security context for test | Account exists or auth provider ran |
| `authentication(auth)` | Test-constructed Authentication | External token signature was verified or consumed |
| `@WithUserDetails` | Principal loaded from `UserDetailsService` in context | A credential-based login succeeded |
| `@WithSecurityContext` | Custom context built by a test factory | Context shares production provenance and trust |
| `httpBasic(...)` or `formLogin(...)` | Request carrying credentials via the respective protocol | Backend providers, repositories, or external systems are unmocked |

`user(...)`, `anonymous()`, and `authentication(...)` are request post-processors. They establish input preconditions for authorization testing; they must not be cited as proof that the login mechanism works. See [Running MockMvc with Test Identities](https://docs.spring.io/spring-security/reference/6.5/servlet/test/mockmvc/authentication.html).

`@WithMockUser` defaults to Spring Security's `User` principal. `roles = "SUPPORT"` adds the `ROLE_` prefix; for application authorities like `RECOVERY_REVIEW`, use `authorities`. `@WithUserDetails` requires the user to exist in the selected `UserDetailsService`. `@WithSecurityContext` fits cases requiring custom principals. See [Testing Context and Method Security](https://docs.spring.io/spring-security/reference/6.5/servlet/test/method.html).

A dangerous mistake is placing `@WithMockUser` on every recovery completion test. That starts the test with an already-authenticated user, whereas the scenario needing protection is a user who lost their authentication method. Every test must explicitly specify whether the caller is anonymous, holds a full session, or holds only limited recovery privileges.

## 6. A Small MVC Fixture to See the Boundaries Clearly

Code snippets in this section form a standalone illustrative application. Types belong to the same package; each public type goes in its own Java file. They are not a complete recovery implementation. In product tests, replace the illustrative configuration with real configuration and mock only dependencies aligned with the chosen test boundary.

### 6.1. Sample Security Configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.HttpStatusEntryPoint;
import org.springframework.security.web.savedrequest.NullRequestCache;

@Configuration(proxyBeanMethods = false)
@EnableWebSecurity
public class RecoverySecurityConfig {

    @Bean
    SecurityFilterChain recoveryChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.POST,
                    "/recovery/requests", "/recovery/complete").permitAll()
                .requestMatchers(HttpMethod.GET, "/account/profile")
                    .hasAuthority("ACCOUNT_SESSION")
                .requestMatchers(HttpMethod.GET, "/support/recovery/**")
                    .hasAuthority("RECOVERY_REVIEW")
                .anyRequest().denyAll())
            .csrf(Customizer.withDefaults())
            .requestCache(cache -> cache
                .requestCache(new NullRequestCache()))
            .exceptionHandling(errors -> errors
                .authenticationEntryPoint(
                    new HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED)));
        return http.build();
    }
}
```

This fixture intentionally omits login configuration: MVC tests below supply mock principals when checking authorization. It does not simulate real sign-in. The entry point is chosen so anonymous access to profile returns an easily observable `401`.

`permitAll()` lets requests pass authorization on the recovery endpoints; requests still pass through remaining filters. Custom filters placed before authorization must also handle public recovery paths properly. Matcher rules and evaluation order are described in [Spring Security Request Authorization](https://docs.spring.io/spring-security/reference/6.5/servlet/authorization/authorize-http-requests.html).

The `ACCOUNT_SESSION` authority in the example is an application convention distinguishing full privileges. Production must have a trustworthy mechanism issuing that authority; clients or recovery proofs must never dictate authority lists.

### 6.2. Sample Business Contract and Controller

```java
public interface RecoveryOperations {
    void request(String identifier);
    void complete(String proof, String newPassword);
}
```

```java
public class InvalidRecoveryProofException extends RuntimeException {
    public InvalidRecoveryProofException() {
        super("Recovery proof rejected");
    }
}
```

```java
import java.util.Map;

import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class RecoveryController {
    private final RecoveryOperations recovery;

    public RecoveryController(RecoveryOperations recovery) {
        this.recovery = recovery;
    }

    public record RequestBodyData(String identifier) {
        @Override
        public String toString() {
            return "RequestBodyData[REDACTED]";
        }
    }

    public record CompletionBody(String proof, String newPassword) {
        @Override
        public String toString() {
            return "CompletionBody[REDACTED]";
        }
    }

    @PostMapping("/recovery/requests")
    public ResponseEntity<Void> request(@RequestBody RequestBodyData body) {
        recovery.request(body.identifier());
        return ResponseEntity.accepted()
            .cacheControl(CacheControl.noStore()).build();
    }

    @PostMapping("/recovery/complete")
    public ResponseEntity<Void> complete(@RequestBody CompletionBody body) {
        recovery.complete(body.proof(), body.newPassword());
        return ResponseEntity.noContent()
            .cacheControl(CacheControl.noStore()).build();
    }

    @GetMapping("/account/profile")
    public Map<String, String> profile(
            @AuthenticationPrincipal UserDetails principal) {
        return Map.of("username", principal.getUsername());
    }

    @GetMapping("/support/recovery/{caseId}")
    public Map<String, String> review(
            @PathVariable("caseId") String caseId) {
        return Map.of("caseId", caseId, "state", "PENDING_REVIEW");
    }

    @ExceptionHandler(InvalidRecoveryProofException.class)
    public ResponseEntity<Void> invalidProof() {
        return ResponseEntity.badRequest()
            .cacheControl(CacheControl.noStore()).build();
    }
}
```

The support endpoint returns illustrative data solely to observe HTTP rules. It does not yet check tenant, per-case access, or manual approval. The `RecoveryOperations` interface is the seam swapped between mocks in MVC tests and real implementations in integration tests.

Length and format validation, password policy, rate limiting, proof hash storage, transactions, and notifications are omitted from this fixture. Product tests must cover them at their respective execution layers. Redacting `toString()` reduces only one DTO logging leak path; it does not redact request bodies in HTTP loggers or Mockito failure output.

### 6.3. Dedicated Beans for MVC Tests

```java
import static org.mockito.Mockito.mock;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.EnableWebMvc;

@Configuration(proxyBeanMethods = false)
@EnableWebMvc
public class RecoveryMvcFixture {
    @Bean
    RecoveryOperations recoveryOperations() {
        return mock(RecoveryOperations.class);
    }

    @Bean
    RecoveryController recoveryController(RecoveryOperations operations) {
        return new RecoveryController(operations);
    }
}
```

The mock exists only at the business seam. The security filter chain, request mappings, exception handlers, and JSON conversion still run inside the test web context. A JSON converter such as Jackson compatible with the Spring release line must be on the classpath.

## 7. Testing Public Paths and CSRF

### 7.1. Test Skeleton

```java
import static org.hamcrest.Matchers.containsString;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.reset;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.anonymous;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.security.test.web.servlet.response
        .SecurityMockMvcResultMatchers.unauthenticated;
import static org.springframework.security.test.web.servlet.setup
        .SecurityMockMvcConfigurers.springSecurity;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.context.junit.jupiter.web.SpringJUnitWebConfig;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;

@SpringJUnitWebConfig(classes = {
    RecoverySecurityConfig.class, RecoveryMvcFixture.class
})
@Execution(ExecutionMode.SAME_THREAD)
class RecoveryMvcSecurityTest {
    @Autowired WebApplicationContext webContext;
    @Autowired RecoveryOperations recovery;

    MockMvc mvc;

    @BeforeEach
    void setUp() {
        reset(recovery);
        mvc = MockMvcBuilders.webAppContextSetup(webContext)
            .apply(springSecurity())
            .build();
    }

    // Test methods from the subsections below belong in this class.
}
```

The mock lives in the application context and can span multiple test methods. The example resets the mock before each test and executes methods sequentially. If multiple classes share this context in parallel runs, configure isolation or locking on the shared resource; `SAME_THREAD` on one class does not protect against sharing mocks with another class.

### 7.2. Anonymous Users Can Start Recovery with Valid CSRF

```java
@Test
void anonymousCanRequestRecoveryWithValidCsrf() throws Exception {
    mvc.perform(post("/recovery/requests")
            .with(anonymous())
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"identifier":"learner@example.test"}
                """))
        .andExpect(status().isAccepted())
        .andExpect(unauthenticated())
        .andExpect(header().string("Cache-Control", containsString("no-store")))
        .andExpect(header().doesNotExist("Location"))
        .andExpect(content().string(""));

    verify(recovery).request("learner@example.test");
}
```

This test simultaneously verifies the anonymous path, response contract, and service invocation with the right input. It does not prove the identifier exists or that a recovery email was sent. In particular, a mocked service accepting any value is not proof against account enumeration.

### 7.3. Missing CSRF Must Be Blocked Before Business Logic

```java
@Test
void missingCsrfDoesNotReachRecoveryService() throws Exception {
    mvc.perform(post("/recovery/requests")
            .with(anonymous())
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"identifier":"learner@example.test"}
                """))
        .andExpect(status().isForbidden());

    verifyNoInteractions(recovery);
}
```

### 7.4. Invalid CSRF Must Also Be Blocked

```java
@Test
void invalidCsrfDoesNotReachRecoveryService() throws Exception {
    mvc.perform(post("/recovery/complete")
            .with(anonymous())
            .with(csrf().useInvalidToken())
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"proof":"fixture-proof","newPassword":"Fixture-pass-742!"}
                """))
        .andExpect(status().isForbidden());

    verifyNoInteractions(recovery);
}
```

Spring Security Test provides `csrf()` for a valid token, `csrf().asHeader()` to send it via header, and `csrf().useInvalidToken()` for invalid-token cases. These are test-precondition helpers for testing CSRF. See [Testing with CSRF Protection](https://docs.spring.io/spring-security/reference/6.5/servlet/test/mockmvc/csrf.html).

CSRF tokens and recovery proofs serve two distinct purposes. In the sample design, CSRF protects web requests per application policy; recovery proof authorizes executing a specific recovery action. One valid value does not substitute for the other.

If you test an expired proof while forgetting CSRF, the request can be blocked before the proof validator ever runs. The test passes green even if the expiration validator is broken. Therefore, each negative test should keep unrelated preconditions valid.

| CSRF | Recovery Proof | Layer to Observe |
| --- | --- | --- |
| Missing or invalid | Any | Filter rejects; business logic not called |
| Valid | Invalid | Business logic rejects; credentials unchanged |
| Valid | Valid | Business logic completes per policy |
| Valid | Already used | Business logic rejects reuse |

For real browser flows, add tests fetching the token the way the UI actually does and submitting it back with the same session/cookies. The `csrf()` helper does not prove web pages render tokens properly, JavaScript reads cookies properly, or reverse proxies preserve headers. CSRF applies by default to unsafe HTTP methods; storage and transmission depend on configuration. See [CSRF in Servlet Applications](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/csrf.html).

## 8. Testing Proof and Access Privileges Without Conflating Them

### 8.1. Service Reports Proof Rejected

```java
@Test
void rejectedProofReturnsGenericFailureWithoutAuthentication() throws Exception {
    doThrow(new InvalidRecoveryProofException())
        .when(recovery).complete(eq("rejected-proof"), anyString());

    mvc.perform(post("/recovery/complete")
            .with(anonymous())
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"proof":"rejected-proof","newPassword":"Fixture-pass-742!"}
                """))
        .andExpect(status().isBadRequest())
        .andExpect(unauthenticated())
        .andExpect(content().string(""));

    verify(recovery).complete("rejected-proof", "Fixture-pass-742!");
}
```

This test proves the controller translates the business error into the sample failure response and creates no authenticated result. It does not prove why the proof was rejected. Cases for expiration, wrong purpose, wrong account, wrong tenant, and reuse must exercise the real validator implementation.

Do not stub a mock to throw for a string named `expired-token` and record that token expiration was tested. Fixture names only express intent; proof of expiration must come from issuance time, expiration time, clock, and the validator.

### 8.2. Recovery-Only Privilege Cannot Read Profile

```java
@Test
void recoveryOnlyAuthorityCannotReadAccountProfile() throws Exception {
    mvc.perform(get("/account/profile")
            .with(user("recovering-user").authorities(
                new SimpleGrantedAuthority("RECOVERY_ONLY"))))
        .andExpect(status().isForbidden());

    verifyNoInteractions(recovery);
}
```

The mock principal here is authenticated yet lacks `ACCOUNT_SESSION`. The expected outcome is `403`. A rule checking only `.authenticated()` on profile would fail to distinguish this illustrative privilege level, so this test catches privilege-widening configuration regressions.

### 8.3. Reviewer Privileges Do Not Become Account Privileges

```java
@Test
void reviewerCanReadSupportCaseButCannotReadAccountProfile() throws Exception {
    mvc.perform(get("/support/recovery/case-42")
            .with(user("reviewer").authorities(
                new SimpleGrantedAuthority("RECOVERY_REVIEW"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.caseId").value("case-42"));

    mvc.perform(get("/account/profile")
            .with(user("reviewer").authorities(
                new SimpleGrantedAuthority("RECOVERY_REVIEW"))))
        .andExpect(status().isForbidden());
}
```

Both requests explicitly attach principals because the test's goal is comparing per-request authorization rules. This approach is unsuitable for testing whether context is saved to the session; the next section runs a follow-up request without injecting a user.

In real systems, add cases where a reviewer has the wrong tenant, lacks permission on a specific case, or is the owner of the account under recovery if policy mandates separation of duties. Broad authority is only an entry condition, not permission over every object.

### 8.4. Positive Control for Protected Resources

```java
@Test
void fullAccountAuthorityCanReadProfile() throws Exception {
    mvc.perform(get("/account/profile")
            .with(user("learner").authorities(
                new SimpleGrantedAuthority("ACCOUNT_SESSION"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.username").value("learner"));
}
```

A positive control distinguishes meaningful negative tests from a broken endpoint that always returns errors. If legitimate callers are also blocked, blocking unauthorized callers does not prove the authorization rule works.

## 9. Tracking SecurityContext Across Subsequent Requests

`authenticated()` and `unauthenticated()` provide assertions on the MockMvc result's authentication state. They are stronger than checking status alone when verifying identity effects. Even so, one request's outcome does not fully describe future session state. See [SecurityMockMvcResultMatchers](https://docs.spring.io/spring-security/reference/6.5/servlet/test/mockmvc/result-matchers.html).

With a policy that does not auto-login after password reset, follow up with a request to profile using whatever session the browser might carry forward:

```java
// Add imports to RecoveryMvcSecurityTest:
// import org.springframework.mock.web.MockHttpSession;
// import org.springframework.test.web.servlet.MvcResult;
// import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

@Test
void completionDoesNotGrantProfileAccessToNextRequest() throws Exception {
    MockHttpSession browserSession = new MockHttpSession();

    MvcResult completion = mvc.perform(post("/recovery/complete")
            .session(browserSession)
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"proof":"fixture-proof","newPassword":"Fixture-pass-742!"}
                """))
        .andExpect(status().isNoContent())
        .andExpect(unauthenticated())
        .andReturn();

    MockHttpServletRequestBuilder next = get("/account/profile");
    MockHttpSession continuingSession = (MockHttpSession)
        completion.getRequest().getSession(false);
    if (continuingSession != null && !continuingSession.isInvalid()) {
        next.session(continuingSession);
    }

    mvc.perform(next)
        .andExpect(status().isUnauthorized())
        .andExpect(unauthenticated());

    verify(recovery).complete("fixture-proof", "Fixture-pass-742!");
}
```

The follow-up request does not use `user()`, `authentication()`, `@WithMockUser`, or default requests carrying principals. That condition is critical: injecting a new principal alters the state under observation and masks context saving or clearing bugs.

Because this fixture mocks `RecoveryOperations`, the test verifies the HTTP path with the business seam mocked. To catch production code inside a service or success handler auto-logging in after recovery, run the same scenario with real beans. If the system issues auth cookies, JWTs, or refresh tokens in responses, inspect those credentials too and try reusing them in subsequent requests.

Spring Security 6 introduced changes around saving `SecurityContext` and invoking session management strategies. Self-authenticating code in controllers or filters must be tested with real repositories and session strategies rather than merely checking `SecurityContextHolder` on the same thread. See [Authentication Persistence and Session Management](https://docs.spring.io/spring-security/reference/6.5/servlet/authentication/session-management.html).

### When the System Intentionally Logs In After Recovery

If policy allows sign-in, tests must start anonymous and traverse the real recovery mechanism. After success, simultaneously verify:

- The principal's account and tenant match the verified proof.
- Authorities match only the assurance level just achieved; sensitive privileges still require step-up if policy dictates.
- Authentication is persisted and restored on the next request per actual configuration.
- Old sessions are not retained in violation of session fixation policy.
- Proof was consumed and credentials/sessions slated for revocation stop working.

Never use an "authenticated" assertion to replace all of those requirements. For instance, losing MFA and resetting a password does not prove the user reached MFA-level assurance.

## 10. Testing Method Security Through Real Proxies

HTTP authorization guards MVC entry points, while services may be called from other paths. When business logic uses `@PreAuthorize`, test against Spring-managed beans with method security enabled. Instantiating `new Service(...)` in a unit test does not trigger Spring AOP advice. See [Method Security Configuration](https://docs.spring.io/spring-security/reference/6.5/servlet/authorization/method-security.html).

The example below uses a separate context without the MVC configuration above:

```java
public interface RecoveryReviewRepository {
    String loadState(String caseId);
}
```

```java
import org.springframework.security.access.prepost.PreAuthorize;

public class RecoveryReviewService {
    private final RecoveryReviewRepository repository;

    public RecoveryReviewService(RecoveryReviewRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize("hasAuthority('RECOVERY_REVIEW')")
    public String readState(String caseId) {
        return repository.loadState(caseId);
    }
}
```

```java
import static org.mockito.Mockito.mock;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration
        .EnableMethodSecurity;

@Configuration(proxyBeanMethods = false)
@EnableMethodSecurity
public class MethodSecurityFixture {
    @Bean
    RecoveryReviewRepository reviewRepository() {
        return mock(RecoveryReviewRepository.class);
    }

    @Bean
    RecoveryReviewService reviewService(RecoveryReviewRepository repository) {
        return new RecoveryReviewService(repository);
    }
}
```

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.reset;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(MethodSecurityFixture.class)
class RecoveryReviewMethodSecurityTest {
    @Autowired RecoveryReviewService service;
    @Autowired RecoveryReviewRepository repository;

    @BeforeEach
    void setUp() {
        reset(repository);
    }

    @Test
    @WithMockUser(authorities = "ACCOUNT_SESSION")
    void accountSessionCannotReadSupportCase() {
        assertThatThrownBy(() -> service.readState("case-42"))
            .isInstanceOf(AccessDeniedException.class);
        verifyNoInteractions(repository);
    }

    @Test
    @WithMockUser(authorities = "RECOVERY_REVIEW")
    void reviewerCanReadSupportCase() {
        when(repository.loadState("case-42")).thenReturn("PENDING_REVIEW");
        assertThat(service.readState("case-42")).isEqualTo("PENDING_REVIEW");
    }
}
```

The negative test retains a valid authentication lacking the required authority. This isolates authorization testing instead of mixing it with completely unauthenticated calls. For missing-authentication tests, assert the exception matching the service layer's contract.

The rule in the example checks only the authority. For multi-tenant data, add policies based on principal and case, and verify a reviewer with the right authority but wrong tenant is still blocked. Do not replace the repository with a mock that always returns rows when the goal is verifying the query enforces tenant scoping.

Also inspect production call paths. An annotated public method called internally via `this` may bypass the proxy unlike calls from another bean. A test calling the proxied bean successfully does not prove all internal callers cross the same boundary.

## 11. Custom Principals for Account, Tenant, and Recovery Privileges

An application may use principals holding immutable account IDs and tenant IDs. Default mock usernames will not simulate those conditions. You can construct test authentications using the exact principal type:

```java
import java.security.Principal;
import java.util.List;
import java.util.UUID;

import org.springframework.security.authentication
        .UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

public record RecoverySubject(UUID accountId, String tenantId)
        implements Principal {
    @Override
    public String getName() {
        return accountId.toString();
    }

    public static Authentication forRecoveryOnly(
            UUID accountId, String tenantId) {
        return UsernamePasswordAuthenticationToken.authenticated(
            new RecoverySubject(accountId, tenantId),
            null,
            List.of(new SimpleGrantedAuthority("RECOVERY_ONLY")));
    }
}
```

```java
// Used in an MVC test wired with springSecurity():
// import static org.springframework.security.test.web.servlet.request
//     .SecurityMockMvcRequestPostProcessors.authentication;

Authentication limited = RecoverySubject.forRecoveryOnly(
    UUID.fromString("d861194f-d2e8-4f53-b690-d7c48c46bcf3"), "tenant-a");

mvc.perform(get("/account/profile").with(authentication(limited)))
    .andExpect(status().isForbidden());
```

The name `forRecoveryOnly` states only that the test created a principal with limited authority. This factory does not verify recovery proof. Never put such test helpers on real request paths or treat client-supplied `tenantId` values as trusted identity.

If reused widely, wrap context creation in a custom annotation using `@WithSecurityContext`. Factories should default to minimal privileges and require explicit account/tenant values; avoid defaulting to admin. When principals must load from real user data, consider `@WithUserDetails` and prepare fixtures before the listener loads the user.

For assurance-based policies, fixture variants should reflect the exact fields policy inspects: authentication type, authorities, step-up state, or server-verified claims. Merely sticking an `MFA_COMPLETE` string into a fixture does not prove MFA ran.

## 12. When Must Sign-In Be Tested via Real Mechanisms?

Authorization tests ask: "Given this identity and these authorities, is the request allowed?". Authentication tests ask: "Do processed credentials produce the right identity and authorities?". Recovery needs both, and neither replaces the other.

For example, if the application enables form login at `/login`, the following test goes through the login request instead of injecting a user:

```java
// Run in a context with form login and a real user store for the test target.
// import static org.springframework.security.test.web.servlet.request
//     .SecurityMockMvcRequestBuilders.formLogin;
// import static org.springframework.security.test.web.servlet.response
//     .SecurityMockMvcResultMatchers.authenticated;

mvc.perform(formLogin("/login")
        .user("learner")
        .password("Fixture-new-pass-742!"))
    .andExpect(authenticated().withUsername("learner"));
```

`formLogin(...)` builds a form login request including valid CSRF via the helper. If the application changes the URL or parameter names, configure the helper accordingly. See [Testing Form-Based Authentication](https://docs.spring.io/spring-security/reference/6.5/servlet/test/mockmvc/form-login.html).

A request using `httpBasic(...)` puts credentials into the HTTP Basic header for filter processing rather than injecting an authenticated principal directly. Use it only when the system actually supports Basic auth; never enable Basic auth in the product merely to simplify tests. See [Testing HTTP Basic Authentication](https://docs.spring.io/spring-security/reference/6.5/servlet/test/mockmvc/http-basic.html).

After password recovery, a meaningful integration test creates a user with the real password encoder, runs recovery with a proof issued by the real service, and attempts logging in with both old and new passwords. If policy still requires MFA, success of the new-password step proves only that step; follow-up assertions must verify privilege restrictions before MFA completes.

For passkeys or authentication devices, authorization tests may use simulated principals to check permissions. Testing challenge verification, ceremonies, user verification, or credential bindings must exercise the real implementation and protocol fixtures. `@WithMockUser` cannot substitute for those checks.

## 13. Invariants Requiring Real Services and Persistence

Spring Security Test helps construct and observe HTTP/identity context. The recovery invariants below also depend on business implementation:

| Scenario | Fixture Data Needed | What to Assert Beyond Status |
| --- | --- | --- |
| Expired proof | Proof with explicit `expiresAt` and controllable clock | Credentials unchanged; proof state handled per contract |
| Reused proof | An already-consumed proof | Second attempt causes no second credential change or success side effect |
| Wrong-purpose proof | Proof issued for a different action | Cannot reset password, remove MFA, or change email |
| Wrong-account/tenant proof | Two independent accounts or tenants | No impact on accounts/tenants outside proof scope |
| Two concurrent requests | Same proof, two separate transactions | Exactly one state transition commits |
| MFA recovery | Account with MFA and concrete policy | Only approved factor changes; assurance level not auto-elevated |
| Passkey recovery | Account with multiple credentials | Other credentials not mistakenly deleted; revoked credential unusable |
| Session revocation | Multiple active sessions or issued refresh credentials | Each old credential type rejected per policy and commit point |
| Attempt rate limiting | Controllable counters and clock | Does not exceed budget; properly handles reset windows and account/tenant scope |

### 13.1. Testing Expiration Using Clock

Inject `Clock` into services instead of calling system time arbitrarily across the codebase. When testing expiration, fix timestamps and cover just before, exactly at, and just after `expiresAt` per the chosen convention. Tests must know whether expiration is `now >= expiresAt` or another contract, never relying on execution timing jitter.

Never use `Thread.sleep()` to wait for tokens to expire. That is slow and introduces flakiness when CI is under heavy load. A controllable clock also makes testing lockouts, recovery delays, and notification resend cooldowns straightforward.

### 13.2. Testing Single-Use at Commit Level

Minimal sequential scenario:

1. Issue proof using the real service for a fixture account.
2. Send the first completion request as a valid web request.
3. Re-read credential and proof state after the transaction.
4. Resend the exact same proof in a fresh valid request.
5. Verify credentials do not change a second time and no second success event is emitted.

If client retries use an idempotency key, separate the retry contract for the same operation from reusing a proof for another operation. Repeated responses may be designed differently, yet a second sensitive execution must never happen.

Concurrency scenarios require two transactions genuinely contending on the data. Synchronize start points using a barrier/latch, use separate connections, and inspect commit outcomes. Firing two threads at a mock or in-memory repository without production locking does not prove atomicity.

If tests wrap methods in an auto-rolling-back outer transaction, note that the test thread's transaction differs from worker-thread transactions. Spring test transactions typically bind to the current thread; isolation and cleanup must match how the test executes. See [Transactions in Spring TestContext](https://docs.spring.io/spring-framework/reference/6.2/testing/testcontext-framework/tx.html).

### 13.3. Testing Revoked Sessions

A realistic scenario uses two browser sessions A and B for the same account. Perform recovery from C, then reuse each old session without injecting a new principal. If the system uses refresh tokens, remember-me, or other-app sessions, test each type per revocation policy; deleting one local `HttpSession` does not prove every credential lost validity.

When caches or multiple nodes exist, clarify the effective timing the system commits to. Tests should send requests to the relevant nodes or storage. Avoid mutating a session map directly in a test and concluding the entire cluster revoked sessions successfully.

## 14. Responses, Side Effects, and Sensitive Data

A response omitting the proof can still leak it through logs, redirect URLs, or test failure reports. For recovery, assertions should cover both response surfaces and critical side effects.

Appropriate checks per architecture include:

- Responses and redirects never expose raw proofs, passwords, or recovery codes in disallowed places.
- Audit records use correlation IDs and normalized outcome codes, never copying request bodies containing secrets.
- Requests rejected by filters send no emails, mutate no credentials, and consume no proofs.
- Business errors never accidentally return stack traces or sensitive identifiers through error handlers.
- Recovery initiation responses maintain a consistent public contract for existing and non-existing identifiers.

Do not dump full `MockMvc` requests/responses across every test containing passwords or proofs. When diagnostic output is enabled in CI, use dummy fixtures, restrict printed payloads, and redact sensitive fields. A domain DTO with redacted `toString()` does not guarantee HTTP logging tools redact raw JSON.

For account enumeration, comparing status, body, and headers is a contract check. It does not prove absence of timing or quota side channels. Timing measurements require suitable environments and methodology; a single timing assertion in CI is hard to interpret and should not be treated as definitive proof.

## 15. Async, Cleanup, and Test Independence

Recovery often sends emails, writes audits, or runs jobs on executors. When tests depend on async work, wait on an observable event with a bounded timeout or use test coordination hooks. Never assume returning an HTTP response means all side effects have committed.

For MVC async flows, follow the async result and subsequent dispatch before final assertions. With messaging, prefer observing persisted events/outbox records and testing consumers separately, rather than calling real external providers in every MVC test.

Security contexts also have lifecycles. Spring Security Test listeners manage test contexts per integration setup. When manually setting context in unit tests, always clean up inside `finally` or teardown. When offloading work to other threads, check the application's context-propagation strategy; never assume `ThreadLocal` follows every executor automatically.

Cleanup example for unit tests managing context manually:

```java
SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(testAuthentication);
try {
    SecurityContextHolder.setContext(context);
    // Invoke logic that actually reads context on this thread.
} finally {
    SecurityContextHolder.clearContext();
}
```

Here `SecurityContext` and `SecurityContextHolder` are types from `org.springframework.security.core.context`; `testAuthentication` is a test fixture. This snippet does not replace testing through proxies or filter chains.

Each test needs isolated account/proof fixtures or explicit reset logic. Avoid sharing one global proof across tests, as consumption order creates test coupling. In parallel runs, fixtures sharing the same username, tenant, or rate-limit key can collide even when each test has its own security context.

## 16. Green Tests with Low Value and How to Fix Them

| How the Test Is Written | Why Bugs Can Slip Through | How to Strengthen the Evidence |
| --- | --- | --- |
| Calling controller directly and getting `204` | Filter chain never ran | Add MVC test with security config under test |
| Disabling filters to fix a `403` | May have removed the very barrier under test | Identify CSRF vs authorization error; supply matching valid input |
| Using mock user for login tests | Does not verify credentials/providers | Run real authentication requests in appropriate suite |
| Testing invalid proof without CSRF | Request blocked before validator | Supply valid CSRF and observe service/DB |
| Asserting only error status | Business logic might have caused side effects | Assert service not invoked or inspect state/events |
| Injecting user on every request in a session flow | Stops observing context persistence/restoration | Follow-up request carries only received session/cookie |
| Mocking an entire `@PreAuthorize` service | Real method advice never runs | Autowire real bean, mock downstream dependencies |
| Retrying proof against a mock configured to fail twice | Outcome was hardcoded by the test | Verify consumption with real service and persistence |
| Testing only that anonymous is blocked | Endpoint might be broken for everyone | Add positive control for authorized user |
| Loading an "easier" security config in product tests | Differs from production matchers and filters | Load real config; isolate external deps at needed seams |

When a test fails, diagnose sequentially across boundaries: which chain received the request, which filter rejected it, did the controller run, did the service run, did the transaction commit, and what context remained on the next request. This is far more accurate than tweaking CSRF, roles, and expected statuses simultaneously until the test turns green.

## 17. Practice Exercise

Suppose an application has three privilege groups: anonymous, `RECOVERY_ONLY`, and `ACCOUNT_SESSION`; support staff hold `RECOVERY_REVIEW`. Policy requires users recovering a password to sign in again and complete MFA before sensitive operations.

Build out a test suite in the following sequence:

1. Prove anonymous callers submit valid recovery requests without being redirected to login.
2. Prove missing or invalid CSRF never reaches the service on CSRF-protected endpoints.
3. Prove the service rejects bad proofs without responses creating authentication.
4. Use the real service to test expired, reused, and wrong-purpose proofs.
5. Prove `RECOVERY_ONLY` cannot access profile or factor-modification actions.
6. After recovery completes, send a fresh request carrying only the received session/cookie and confirm re-authentication is required.
7. Sign in with the new credential through the real mechanism; confirm old credentials fail and MFA requirements are not yet bypassed.
8. Create two old sessions and prove revocation policy acts on both after recovery.
9. Verify a reviewer with broad authority but wrong tenant cannot read or approve a case.
10. Have two transactions consume the same proof concurrently and confirm exactly one credential change commits.

For each test, document three things: trust preconditions constructed by fixtures, components running for real, and invariants observed. If evidence comes only from mocks, bound claims to that mock seam.

## 18. Takeaways for Practical Use

Spring Security Test is most effective when tests construct identity preconditions accurately and let real security barriers execute. In account recovery, three questions must be answered separately: is the request allowed in, does the proof authorize this action, and what privileges does the caller retain afterward.

A solid suite combines real filter chains for HTTP boundaries, real bean proxies for method security, real persistence for single-use guarantees, and follow-up requests for session lifecycles. This combination catches both configuration mistakes and state-transition bugs when users lose passwords, MFA, passkeys, or authentication devices.
