# Introducing an Intentional Misconfiguration to Confirm the Test Suite Catches It

A security test suite can report **100% green** while the application has accidentally opened an admin page to regular users. The reason can be remarkably simple: tests check that administrators succeed, yet never check that regular users **must be denied**.

In the **Integrated Practice** chapter of the `SPRING_SECURITY_TESTING` module, we run a controlled experiment: **intentionally break one Spring Security configuration in a test environment, observe which test turns from green to red, then restore the proper configuration and verify everything returns to green**.

This technique resembles *mutation testing* or *fault injection*. Instead of asking "do the tests run?", we ask: **"If a security rule breaks in a realistic way, does the suite catch that exact regression?"**

This lesson combines `MockMvc`, `@WithMockUser`, `SecurityMockMvcRequestPostProcessors`, the Spring Security filter chain, `WebTestClient` on Reactive WebFlux, CSRF, JWT/OAuth2/OIDC, and authentication boundaries. The goal is to confirm the suite catches **over-permissioning, false denials, and bypassed authentication**, not merely piling on more assertions.

> **Mandatory boundary:** Inject faults strictly inside an isolated branch, fixture, or test environment. Never deploy broken configs to production, never push faults to release branches, and never use real credentials or tokens. After every trial, revert the configuration and re-run tests in the valid state.

## 1. Testing Mindset: Intentionally Breaking a Rule

For an administrative API, three outcomes matter:

- **Proper ALLOW:** A user with `ROLE_ADMIN` calls the API and receives 200.
- **Proper DENY:** A user with only `ROLE_USER` calls the API and receives 403.
- **Unauthenticated DENY:** A request without authentication receives 401 or a login redirect depending on the entry point.

Suppose the baseline policy is:

```java
.requestMatchers("/api/admin/**").hasRole("ADMIN")
```

An easy mistake to introduce:

```java
// INTENTIONALLY WRONG — use only in an isolated experiment:
.requestMatchers("/api/admin/**").authenticated()
```

Now **ADMIN is still allowed**, yet **ordinary USERs are allowed too**. If the suite only tests "admin returns 200", it stays silent.

This is the core loop of the experiment:

```mermaid
flowchart TD
    A["Valid security configuration"] --> B["Run regression suite: GREEN"]
    B --> C["Inject one intentional misconfiguration"]
    C --> D["Re-run tests guarding the policy"]
    D --> E{"Did relevant test fail for the right reason?"}
    E -->|Yes| F["Mutant killed: test works as intended"]
    E -->|No| G["Mutant survived: coverage gap or wrong boundary"]
    F --> H["Revert to baseline configuration"]
    G --> H
    H --> I["Re-run final regression: GREEN"]
    I --> J["Keep only useful tests/notes, never the mutation"]
```

In mutation testing, a broken configuration is called a **mutant**. A mutant is **killed** when a test fails because of the behavioral difference introduced by the mutation. A mutant **survives** when tests remain green despite the broken behavior. To draw sound conclusions, confirm the test *actually reached the security assertion* rather than failing due to compilation errors or broken test startup.

## 2. Define Policies and Scenarios Before Changing Code

An experiment is meaningful only against a **known-good baseline**. We use three actors:

| Actor | Authentication | Authorities |
| --- | --- | --- |
| ANONYMOUS | Unauthenticated | No `ROLE_USER` or `ROLE_ADMIN` |
| USER | Authenticated | `ROLE_USER` |
| ADMIN | Authenticated | `ROLE_ADMIN` |

Illustrative resources:

| Policy | Request | Right Rule | ANONYMOUS | USER | ADMIN |
| --- | --- | --- | --- | --- | --- |
| `SEC-01` | `GET /api/public` | `permitAll()` | 200 | 200 | 200 |
| `SEC-02` | `GET /api/profile` | `authenticated()` | 401 | 200 | 200 |
| `SEC-03` | `GET /api/admin/report` | `hasRole("ADMIN")` | 401 | 403 | 200 |
| `SEC-04` | `POST /api/admin/reports` with valid CSRF | `hasRole("ADMIN")` and CSRF | 401 | 403 | 201 |
| `SEC-05` | `POST /api/admin/reports` missing CSRF | Blocked by CSRF | 403 | 403 | 403 |

These statuses apply to the **HTTP Basic + default CSRF fixture** configured in this lesson. With form login, anonymous requests may get a 302 redirect; if an API is purely stateless without auth cookies, CSRF policy may differ. Never assume fixed statuses without checking the actual configuration.

### 2.1. Value of Negative Tests

The test `ADMIN → /api/admin/report → 200` proves only that admins are not blocked by mistake. It cannot distinguish between:

```java
.hasRole("ADMIN")  // Valid
.authenticated()   // Wrong: any signed-in user is allowed
.permitAll()       // Wrong: anonymous is also allowed
```

Conversely, `USER → /api/admin/report → 403` catches the `hasRole → authenticated` mutation, while `ANONYMOUS → /api/admin/report → 401` also catches `hasRole → permitAll`.

A solid suite requires **allow/deny pairs** to catch both over-broad permissions and accidental lockouts of valid users.

### 2.2. Clarifying the Scope Under Test

Before mutating anything, record which layer is being exercised:

| Layer | Tooling | Questions It Can Prove |
| --- | --- | --- |
| Rule/handler | `@WithMockUser`, `MockMvc.with(user())` | Is the granted authority permitted access? |
| Servlet filter integration | `MockMvc` with real filter chain | Do URL matchers, authorization, CSRF, and entry point work? |
| HTTP credential integration | `httpBasic()` or real Bearer header | Do credentials pass through auth filters/providers/decoders? |
| Reactive filter integration | `WebTestClient.bindToApplicationContext(...).apply(springSecurity())` | Does WebFlux `SecurityWebFilterChain` enforce rules? |
| Live server | `WebTestClient.bindToServer()` + RANDOM_PORT | Are headers/cookies sent over HTTP to a real server? |
| External protocol | IdP or local stub/JWK/introspection | Are redirects, token exchanges, issuer/signatures/introspection checked? |

Tests at a lower boundary do not automatically prove higher ones. For instance, `with(jwt())` pre-populates JWT authentication; if a mutation makes the JWT decoder accept forged signatures, a helper test **cannot detect it** because the decoder was never called.

## 3. Building a Small Servlet Application to Test

Examples use Java 17+, Spring Boot 3.x, and Spring Security 6.x Bean configuration style. Align imports, annotations, and dependencies with your target release line if different. This lesson does not run builds; code snippets are instructional examples for QA verification.

### 3.1. Dependencies

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

Let Spring Boot's BOM/dependency management align `spring-security-test` with the Spring Security runtime; avoid pinning test artifacts from a different release line than `spring-security-web/config/core`.

### 3.2. Baseline SecurityFilterChain — No Faults Injected Yet

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class DemoSecurityConfiguration {

    @Bean
    SecurityFilterChain applicationSecurity(HttpSecurity http)
            throws Exception {

        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/public")
                    .permitAll()
                .requestMatchers(HttpMethod.GET, "/api/profile")
                    .authenticated()
                .requestMatchers(HttpMethod.GET, "/api/admin/report")
                    .hasRole("ADMIN")
                .requestMatchers(HttpMethod.POST, "/api/admin/reports")
                    .hasRole("ADMIN")
                .anyRequest().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .build();
    }
}
```

This baseline intentionally uses explicit HTTP-method matchers. Adding an overly broad rule or reordering matchers forms later mutations.

- `hasRole("ADMIN")` checks the `ROLE_ADMIN` authority.
- `authenticated()` requires only authentication, without checking the admin role.
- `permitAll()` allows unauthenticated requests.
- `anyRequest().denyAll()` blocks requests lacking an explicit policy.
- `httpBasic()` makes anonymous API calls return 401 in this fixture.
- CSRF remains enabled for POST.

**Do not disable CSRF in the baseline.** We need an independent policy to test whether a mutation disabling CSRF is caught.

### 3.3. Controller Returning Clear Outcomes

```java
import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class DemoApiController {

    @GetMapping("/api/public")
    Map<String, String> publicInfo() {
        return Map.of("visibility", "public");
    }

    @GetMapping("/api/profile")
    Map<String, String> profile(Authentication authentication) {
        return Map.of("name", authentication.getName());
    }

    @GetMapping("/api/admin/report")
    String report() {
        return "admin-report";
    }

    @PostMapping("/api/admin/reports")
    ResponseEntity<String> createReport() {
        return ResponseEntity
            .status(HttpStatus.CREATED)
            .body("created");
    }
}
```

Do not hardcode `if (username.equals("admin"))` inside the controller; policy belongs in `SecurityFilterChain`. Return values intentionally omit credentials or `SecurityContext` details because tests should not inspect sensitive data.

## 4. Writing the Baseline Test Suite Before Breaking Config

We need a **GREEN** baseline before injecting faults. These tests must traverse the Spring Security filter chain since our mutations live there.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class AdminAccessPolicyTest {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymousCannotReadAdminReport() throws Exception {
        mvc.perform(get("/api/admin/report"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void ordinaryUserCannotReadAdminReport() throws Exception {
        mvc.perform(get("/api/admin/report")
                .with(user("linh").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void adminCanReadAdminReport() throws Exception {
        mvc.perform(get("/api/admin/report")
                .with(user("root").roles("ADMIN")))
            .andExpect(status().isOk())
            .andExpect(content().string("admin-report"));
    }

    @Test
    void anonymousCanReadPublicEndpoint() throws Exception {
        mvc.perform(get("/api/public"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.visibility").value("public"));
    }

    @Test
    void authenticatedUserCanReadProfile() throws Exception {
        mvc.perform(get("/api/profile")
                .with(user("linh").roles("USER")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.name").value("linh"));
    }

    @Test
    void adminCanPostWithValidCsrf() throws Exception {
        mvc.perform(post("/api/admin/reports")
                .with(user("root").roles("ADMIN"))
                .with(csrf()))
            .andExpect(status().isCreated())
            .andExpect(content().string("created"));
    }

    @Test
    void ordinaryUserWithCsrfStillCannotPost() throws Exception {
        mvc.perform(post("/api/admin/reports")
                .with(user("linh").roles("USER"))
                .with(csrf()))
            .andExpect(status().isForbidden());
    }

    @Test
    void adminWithoutCsrfIsForbidden() throws Exception {
        mvc.perform(post("/api/admin/reports")
                .with(user("root").roles("ADMIN")))
            .andExpect(status().isForbidden());
    }

    @Test
    void adminWithInvalidCsrfIsForbidden() throws Exception {
        mvc.perform(post("/api/admin/reports")
                .with(user("root").roles("ADMIN"))
                .with(csrf().useInvalidToken()))
            .andExpect(status().isForbidden());
    }
}
```

**Each assertion has a distinct purpose:**

- `anonymousCannotReadAdminReport` proves the URL is not public.
- `ordinaryUserCannotReadAdminReport` proves "signed in" is **insufficient** for admin areas.
- `adminCanReadAdminReport` proves admins are not wrongly blocked.
- `adminWithoutCsrfIsForbidden` and `adminWithInvalidCsrfIsForbidden` test CSRF independently of role.
- `ordinaryUserWithCsrfStillCannotPost` proves valid CSRF does not grant admin permission.

For meaningful results, **never** use `@AutoConfigureMockMvc(addFilters = false)`. When building `MockMvc` via `MockMvcBuilders.webAppContextSetup(...)`, always apply `SecurityMockMvcConfigurers.springSecurity()`.

Because these tests use `with(user(...))`, they **do not verify passwords**. They target authorization and CSRF—the right boundary for URL/role config mutations.

## 5. Mutation A — Changing hasRole to authenticated

This is one of the most severe yet easily overlooked authorization bugs.

### 5.1. Valid State

```java
.requestMatchers(HttpMethod.GET, "/api/admin/report")
    .hasRole("ADMIN")
```

### 5.2. Intentionally Broken State

```java
// MUTATION A — INTENTIONALLY WRONG; DO NOT KEEP ON MAIN
.requestMatchers(HttpMethod.GET, "/api/admin/report")
    .authenticated()
```

Now any authenticated user—including Linh holding only `ROLE_USER`—can read the admin report.

| Test | Baseline | After Mutation A | Caught Mutation? |
| --- | --- | --- | --- |
| `adminCanReadAdminReport` | 200 | 200 | **No** |
| `anonymousCannotReadAdminReport` | 401 | 401 | **No** |
| `ordinaryUserCannotReadAdminReport` | 403 | **200** | **Yes** |
| `anonymousCanReadPublicEndpoint` | 200 | 200 | Unrelated |
| `adminWithoutCsrfIsForbidden` | 403 | 403 | Unrelated |

Look specifically for the **assertion mismatch** in the exact negative test: **expected 403, actual 200**. If a test fails because the context failed to start or the class failed to compile, the policy test did not catch the mutation.

### 5.3. Evidence to Record

A brief log for this mutation:

```text
Mutation ID: AUTHZ-ADMIN-01
Policy: GET /api/admin/report requires ROLE_ADMIN
Change: hasRole("ADMIN") -> authenticated()
Baseline: AdminAccessPolicyTest green
Expected killer: ordinaryUserCannotReadAdminReport
Observed failure: expected 403, actual 200
Classification: KILLED (authorization regression detected)
Restored baseline: yes
Rerun baseline: green
```

This is an **example expected report**, not an actual run log. If tests still pass after mutating, check whether the real filter chain ran, whether the URL matched the edited rule, whether the test accidentally gave `ROLE_ADMIN` to USER, or whether another rule blocked the request.

## 6. Mutation B — Changing hasRole to permitAll

Replace the admin rule with:

```java
// MUTATION B — INTENTIONALLY WRONG; ISOLATED EXPERIMENT ONLY
.requestMatchers(HttpMethod.GET, "/api/admin/report")
    .permitAll()
```

This mutation widens access further than Mutation A: **anonymous callers can also read the admin report**.

| Test | Baseline | After Mutation B |
| --- | --- | --- |
| Anonymous reads admin | 401 | **200** → test must fail |
| USER reads admin | 403 | **200** → test must fail |
| ADMIN reads admin | 200 | 200 → test stays green |

This mutation shows why at least **two negative cases** are essential:

- Checking only anonymous catches `permitAll()` yet **misses** changing `hasRole` to `authenticated()`.
- Checking only regular USER catches both in this fixture, yet you still need the anonymous case to clarify the HTTP entry point and prevent accidental public exposure on other APIs.

One test case cannot cover every fault mode. Choose negative cases matching **all ways a policy can break**.

## 7. Mutation C — Changing hasRole to denyAll

Not every misconfiguration exposes data. An overly restrictive rule is also a regression:

```java
// MUTATION C — INTENTIONALLY WRONG
.requestMatchers(HttpMethod.GET, "/api/admin/report")
    .denyAll()
```

Now:

- ANONYMOUS is still denied.
- USER is still denied.
- **Valid ADMIN is also denied**, typically receiving 403.

`adminCanReadAdminReport` is the **killer** for this mutation: expected 200, actual 403.

A suite focusing solely on denials can stay green while locking out every legitimate user. That is why the suite needs both **positive** and **negative** assertions.

## 8. Mutation D — Disabling CSRF to Confirm Detection

CSRF protects state-changing requests in architectures where browser credentials may be sent automatically (e.g., session cookies). In this lesson's fixture, CSRF is enabled for POST.

### 8.1. Valid State

```java
.csrf(Customizer.withDefaults())
```

### 8.2. Intentionally Broken Mutation

```java
// MUTATION D — INTENTIONALLY WRONG on a fixture with a CSRF policy
.csrf(csrf -> csrf.disable())
```

Once an admin holds `ROLE_ADMIN`, `POST /api/admin/reports` **without a CSRF token** succeeds with **201 Created** instead of 403 as originally specified.

| Test | Baseline | After Mutation D |
| --- | --- | --- |
| Admin POST with valid CSRF | 201 | 201 → not detected |
| Admin POST missing CSRF | 403 | **201** → detected |
| Admin POST invalid CSRF | 403 | **201** → detected |
| USER POST with valid CSRF | 403 | 403 → not detected |

Takeaway: if **every** POST test includes `with(csrf())`, the suite cannot notice if someone disables CSRF. Include missing-token and invalid-token cases whenever policy requires CSRF.

**Context note:** An API accepting only Bearer tokens in the `Authorization` header without browser cookies may have a different CSRF policy. "Disabling CSRF" counts as a bug only when the **threat model and policy require CSRF protection**. Mutation testing does not replace architectural review.

### 8.3. Do Not Confuse CSRF 403 with Role 403

Before claiming `USER → POST → 403` proves the role rule, send a **valid** CSRF token. Otherwise, `CsrfFilter` rejects the request before authorization checks roles.

That is why `ordinaryUserWithCsrfStillCannotPost` always calls `.with(csrf())`, while `adminWithoutCsrfIsForbidden` intentionally omits it.

## 9. Mutation E — Breaking requestMatcher Ordering

Spring Security evaluates matchers in declaration order inside `authorizeHttpRequests(...)`. Placing an overly broad matcher ahead of a sensitive rule intercepts requests early.

### 9.1. Valid Ordering

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/admin/**").hasRole("ADMIN")
    .requestMatchers("/api/**").authenticated()
    .anyRequest().denyAll()
)
```

### 9.2. Intentionally Broken Ordering

```java
// MUTATION E — INTENTIONALLY WRONG: broad matcher precedes admin matcher
.authorizeHttpRequests(auth -> auth
    .requestMatchers("/api/**").authenticated()
    .requestMatchers("/api/admin/**").hasRole("ADMIN")
    .anyRequest().denyAll()
)
```

In this mutation, `GET /api/admin/report` matches `/api/**` first, allowing any signed-in USER access. `ordinaryUserCannotReadAdminReport` must fail.

**Note:** This section is an **independent variant** of pattern-matching configuration from section 3—do not paste both blocks into the same chain. Apply only one mutation at a time.

### 9.3. Chain-Matcher Mutations Can Bypass an Entire Filter Chain

When an app defines multiple `SecurityFilterChain` beans using `@Order` or `securityMatcher(...)`, a mutation can drop the admin endpoint out of the intended chain entirely.

Conceptual example:

```java
// Valid: chain handles all /api/**
http.securityMatcher("/api/**");

// Wrong: handles only /api/internal/**;
// /api/admin/** may fall into another chain or go unprotected by Security.
http.securityMatcher("/api/internal/**");
```

The actual HTTP result depends on the remaining chains. Never assume `/api/admin/**` will return 200; a fallback chain might block it. Always issue integration tests against the actual URLs and check outcomes rather than assuming a `SecurityFilterChain` bean's existence suffices.

## 10. Mutation F — Swapping Role/Authority in Ways That Look Equivalent

With default prefixes:

```java
// Valid if principal contains ROLE_ADMIN:
.hasRole("ADMIN")
```

A common broken edit:

```java
// MUTATION F — INTENTIONALLY WRONG if data uses ROLE_ADMIN
.hasAuthority("ADMIN")
```

The two expressions are not equivalent. `hasAuthority("ADMIN")` accepts only the exact string `ADMIN`, while test principals from `roles("ADMIN")` hold `ROLE_ADMIN`.

**Outcome:** Real ADMINs receive 403—the positive admin test catches the breakage. However, the negative USER case still returns 403, so negative tests alone miss this accidental-lockout mutation.

Another common mutation is double-prefixing when mapping from a database or IdP:

```java
String storedRole = "ROLE_ADMIN";

// Wrong if domain already stores full authority:
new SimpleGrantedAuthority("ROLE_" + storedRole);
// -> ROLE_ROLE_ADMIN
```

To catch this flaw, **add unit tests for the mapper** and integration tests using real credentials rather than only MockMvc `with(user("root").roles("ADMIN"))`. Mock users receive pre-built authorities and keep passing even when the production mapper emits `ROLE_ROLE_ADMIN`.

## 11. Mutation G — Disabling Spring Security Filters in Tests

One of the most dangerous "false green" suites occurs when tests stop traversing security filters.

```java
// MUTATION G — INTENTIONALLY WRONG if class claims to be a security integration test:
@AutoConfigureMockMvc(addFilters = false)
```

With filters disabled, controllers can return 200 to anonymous callers on `/api/admin/report` because authorization rules never execute.

`anonymousCannotReadAdminReport` acts as a **canary**: if anonymous suddenly gets 200, inspect filter registration before blaming `@WithMockUser`.

Similarly:

```java
MockMvc mvc = MockMvcBuilders
    .standaloneSetup(new DemoApiController())
    .build();
```

does not attach the application's `SecurityFilterChain`. It suits controller unit tests, not proving HTTP security. To include Spring Security when building MockMvc manually from a web application context:

```java
MockMvc mvc = MockMvcBuilders
    .webAppContextSetup(webApplicationContext)
    .apply(springSecurity())
    .build();
```

Here `springSecurity()` is `SecurityMockMvcConfigurers.springSecurity()`. Never label a controller-only test a "security regression test" without a real security chain.

## 12. Organizing a Safe Experiment: GREEN → RED → GREEN

A trustworthy mutation experiment requires three checkpoints.

### 12.1. Step 1 — GREEN Before Mutation

Run the policy test suite on the valid configuration. Verify:

- Tests compile and start the context cleanly.
- All allow and deny cases pass.
- No tests are unexpectedly skipped.
- No annotation or fixture bypasses the filter chain.

**If the baseline is red, do not inject mutations.** Fix or triage baseline failures first so you have a valid reference.

### 12.2. Step 2 — RED After Applying Exactly One Mutation

In an **isolated, disposable** branch or worktree, change exactly one rule. Re-run tests covering the affected policy.

Example for Mutation A:

```text
POLICY   : GET /api/admin/report requires ROLE_ADMIN
MUTATION : hasRole("ADMIN") -> authenticated()
TEST     : ordinaryUserCannotReadAdminReport
EXPECTED : 403
ACTUAL   : 200
RESULT   : KILLED
```

If tests fail because `ApplicationContext` failed to load, dependencies failed to resolve, or a port was bound, the result is **INVALID/INCONCLUSIVE**, not `KILLED`. Check the **exact assertion** proving the policy changed behavior.

If all tests stay green, the mutation **SURVIVED**. That indicates missing negative cases, the mutation not hitting the active chain, an untested endpoint, or an equivalent configuration in the tested context.

### 12.3. Step 3 — GREEN After Reverting

Restore the exact baseline rule, check the diff to confirm zero leftover faults, and re-run the suite. Keep only useful **additional tests** or notes, never mutated source code.

Example command sequence for reference (not executed during this lesson):

```bash
# 1. On valid configuration: baseline must be green.
./gradlew test --tests '*AdminAccessPolicyTest'

# 2. In a separate worktree/branch, edit one rule per mutation plan.
# 3. Re-run the same test class; expect the matching security assertion to fail.
./gradlew test --tests '*AdminAccessPolicyTest'

# 4. Revert the mutation by restoring the recorded change.
# 5. Re-run tests on the valid configuration; must pass green.
./gradlew test --tests '*AdminAccessPolicyTest'
```

Never treat a non-zero exit code in step 3 as automatically "killed": compiler errors or timeouts also return non-zero. Inspect JUnit reports to verify **the expected method ran and failed on the expected/actual mismatch**.

**Never run experiments directly on production/release branches, never commit mutations into shippable artifacts, and never hit production IdPs.** If automated, every mutant must run in a clean disposable workspace with guaranteed cleanup even on failure.

## 13. Using JUnit Parameterized Tests to Protect Many Policies

When a system has many endpoints, declare actor–URL–status rows in a table instead of copying methods. A clear data-driven table lets reviewers spot missing negative cases immediately.

```java
import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

enum Actor { ANONYMOUS, USER, ADMIN }

record PolicyCase(
    String policy,
    Actor actor,
    String endpoint,
    int status
) {}

static Stream<Arguments> adminCases() {
    return Stream.of(
        Arguments.of(new PolicyCase(
            "SEC-03", Actor.ANONYMOUS, "/api/admin/report", 401)),
        Arguments.of(new PolicyCase(
            "SEC-03", Actor.USER, "/api/admin/report", 403)),
        Arguments.of(new PolicyCase(
            "SEC-03", Actor.ADMIN, "/api/admin/report", 200))
    );
}

@ParameterizedTest(name = "{index}: {0}")
@MethodSource("adminCases")
void adminPolicyMustMatchMatrix(PolicyCase c) throws Exception {
    MockHttpServletRequestBuilder req = get(c.endpoint());

    if (c.actor() == Actor.USER) {
        req.with(user("linh").roles("USER"));
    } else if (c.actor() == Actor.ADMIN) {
        req.with(user("root").roles("ADMIN"));
    }

    mvc.perform(req).andExpect(status().is(c.status()));
}
```

Place this `enum`, `record`, and these methods inside a test class with an injected `MockMvc mvc` field as in section 4; the snippet is an addition rather than a standalone Java file. Under Mutation A, only the USER row fails with expected 403/actual 200 while the other rows remain green.

### 13.1. Do Not Mock Admin at the Class Level

If `@WithMockUser(roles = "ADMIN")` is placed at the **class level**, ANONYMOUS rows are no longer truly anonymous. Let each case attach its own principal so requests omitting `with(user(...))` are genuinely tested unauthenticated.

### 13.2. Never Weaken Assertions to Make Mutations Disappear

When a mutation breaks a test, never "fix" it like this:

```java
// WRONG: accepts any status just to keep tests green.
.andExpect(result -> {
    int status = result.getResponse().getStatus();
    assertThat(status).isBetween(200, 403);
});
```

That strips the test of policy verification. Expected statuses must come from the ALLOW/DENY contract. If the product intentionally changes a policy, update the specification and tests after review rather than loosening assertions.

## 14. Testing Mutations with Reactive WebFlux and WebTestClient

For Reactive applications, the concept stays identical while execution uses `SecurityWebFilterChain` and `WebTestClient`.

### 14.1. Valid Reactive Configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveDemoSecurityConfiguration {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(
            ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/api/public").permitAll()
                .pathMatchers("/api/admin/**").hasRole("ADMIN")
                .pathMatchers("/api/**").authenticated()
                .anyExchange().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .formLogin(form -> form.disable())
            .build();
    }
}
```

The example needs a WebFlux handler for `GET /api/admin/report`, such as:

```java
@RestController
class ReactiveReportController {
    @GetMapping("/api/admin/report")
    Mono<String> report() {
        return Mono.just("admin-report");
    }
}
```

Imports `RestController`, `GetMapping`, and `Mono` belong to Spring WebFlux / Project Reactor. This is a **separate** Reactive app fixture; never load Servlet and Reactive security configs together assuming Spring Boot activates both.

### 14.2. WebFlux Tests Including Negative Cases

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.springSecurity;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
class ReactiveAdminPolicyTest {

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
    void ordinaryReactiveUserCannotReadAdminReport() {
        client.mutateWith(mockUser("linh").roles("USER"))
            .get()
            .uri("/api/admin/report")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void reactiveAdminCanReadAdminReport() {
        client.mutateWith(mockUser("root").roles("ADMIN"))
            .get()
            .uri("/api/admin/report")
            .exchange()
            .expectStatus().isOk();
    }

    @Test
    void anonymousIsRejectedInReactiveApp() {
        client.get()
            .uri("/api/admin/report")
            .exchange()
            .expectStatus().isUnauthorized();
    }
}
```

If we intentionally change:

```java
// REACTIVE MUTATION — INTENTIONALLY WRONG:
.pathMatchers("/api/admin/**").authenticated()
```

`ordinaryReactiveUserCannotReadAdminReport` must turn from green to red: expected 403, actual 200. Admin stays green; anonymous still receives 401. This is the exact same mutation concept applied to the **Reactive authorization manager**.

**Limitation:** `mockUser()` injects authentication into the test reactive security context without checking Basic passwords via `ReactiveAuthenticationManager`. To catch provider-related mutations, send real HTTP Basic/Bearer headers through the `WebFilterChain`.

## 15. JWT Resource Server: A Mutation Can Survive Every mockJwt Test

With JWTs, separate two questions:

1. **Authorization:** What may a `JwtAuthenticationToken` holding `SCOPE_reports.read` or `ROLE_ADMIN` access?
2. **Authentication/validation:** Are badly signed, expired, or untrusted-issuer compact JWTs rejected before authorities are granted?

MockMvc's `with(jwt())` and WebFlux's `mockJwt()` inject pre-built JWT authentications. They answer question 1, **not** question 2.

### 15.1. JWT Scope Authorization Mutation

If the real API requires:

```java
.requestMatchers("/api/reports").hasAuthority("SCOPE_reports.read")
```

a broken edit:

```java
// INTENTIONALLY WRONG
.requestMatchers("/api/reports").authenticated()
```

permits authenticated JWTs **lacking the scope**. A useful test:

```java
mvc.perform(get("/api/reports")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_profile"))))
    .andExpect(status().isForbidden());
```

This test **kills** the authorization mutation because it supplies an authentication holding the wrong permission. Just do not call it a JWT signature test.

### 15.2. Validator Mutation: mockJwt Cannot Detect a Broken Decoder

Suppose a misconfiguration drops issuer checks or swaps a signature-verifying `JwtDecoder` for an implementation accepting untrusted tokens. Tests using only:

```java
mvc.perform(get("/api/reports")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(status().isOk());
```

**stay green**: the test helper bypassed the decoder. A suite capable of catching validator mutations must:

- Mint a JWT signed with a valid test signing key, send `Authorization: Bearer <signed-token>`, and assert 200.
- Mint a JWT with a tampered signature or untrusted key and assert 401.
- Mint expired / wrong-issuer JWTs and assert 401 per configured validators.
- Mint a validly signed JWT lacking the scope and assert 403.
- Never replace the decoder with a Mockito mock in the very tests meant to verify the decoder.

Illustrative MockMvc request skeleton:

```java
mvc.perform(get("/api/reports")
        .header(
            HttpHeaders.AUTHORIZATION,
            "Bearer " + validSignedToken))
    .andExpect(status().isOk());

mvc.perform(get("/api/reports")
        .header(
            HttpHeaders.AUTHORIZATION,
            "Bearer " + tokenWithTamperedSignature))
    .andExpect(status().isUnauthorized());
```

`validSignedToken` and `tokenWithTamperedSignature` must come from a test-key JWT signing fixture while the Resource Server runs the real `JwtDecoder`. This snippet shows the **test contract**, not a self-contained key/issuer/claims generator. Never use production tokens in mutation environments.

**Conclusion:** If a JWT validator mutation **survives** while the MockMvc `jwt()` suite passes, the suite is missing the authentication/token-validation boundary—it is not proof the decoder is secure.

## 16. OAuth2/OIDC: Callback Mutations Require Protocol Tests

Like JWTs, `oauth2Login()`, `oidcLogin()`, and `mockOidcLogin()` serve downstream authorization with a pre-built principal. They do not run redirects/callbacks, authorization code exchanges, `state` verification, or ID token signature checks.

Conceptual mutations:

- Skipping `state` verification on callback.
- Omitting PKCE in flows requiring PKCE.
- Accepting ID tokens with invalid issuer or audience.
- Treating an ID token as a Resource Server access token.
- Mis-mapping a user group claim to `ROLE_ADMIN`.

**Only tests crossing the mutated boundary can catch the mutation**:

| Mutation Type | Appropriate Test | Helper Insufficient to Prove |
| --- | --- | --- |
| Removed callback `state` check | Start authorization request, send wrong callback `state`, assert login failure | `oidcLogin()` |
| Dropped PKCE verifier | Inspect token exchange request at local IdP stub, verify `code_verifier` | `oauth2Login()` |
| Dropped ID token validation | Sign JWT with wrong test key/issuer, run real OIDC callback, assert rejection | `mockOidcLogin()` |
| Over-broad admin mapping | Unit test mapper + integration test with user-info/ID token fixture | Hardcoding `ROLE_ADMIN` on mock principal |
| Accepted inactive opaque token | Resource Server calls local introspection stub returning `active=false` | `opaqueToken()` |

There is no need to implement an insecure callback lacking `state` checks just for a basic exercise. Test **invalid inputs** against the valid config first; if mutating protocol internals, do so only in a dedicated environment with clean rollback and zero real secrets.

## 17. Distinguishing "Killed", "Survived", "Invalid", and "Equivalent" Mutants

Not every green mutation proves a weak suite, and not every red build proves a strong suite.

| Outcome | Definition | Next Step |
| --- | --- | --- |
| **KILLED** | Relevant test failed because security behavior diverged from policy | Record test, cause, and expected/actual |
| **SURVIVED** | Config changed yet tests stayed green despite real behavioral divergence | Add or fix tests; verify right filter chain ran |
| **INVALID / INCONCLUSIVE** | Build failed, context failed to start, tests skipped/timed out, or mutant unapplied | Fix experiment setup; do not count as killed |
| **EQUIVALENT** | Code changed without altering observable behavior within the target policy | Document equivalence; do not treat as a coverage gap |
| **NOT REACHED** | Tests never hit the edited rule, chain, or method | Add tests traversing that boundary |

For example, mutating `hasRole("ADMIN") → hasAuthority("ROLE_ADMIN")` can be **equivalent** under the default prefix and matching data. If tests remain green there, it is not necessarily a coverage gap. Never force every mutant red using nonsensical assertions.

Conversely, `hasRole("ADMIN") → authenticated()` clearly expands access to USERs; if it stays green, investigate immediately.

### 17.1. Mutation Score Is Only a Supporting Metric

A simple formula:

```text
Mutation detection rate =
    number of non-equivalent mutants KILLED
    -------------------------------------------------
    number of valid, non-equivalent mutants attempted
```

This ratio is useful only after **excluding** invalid/equivalent mutations and verifying each failure's root cause. Large test line counts do not guarantee high mutation scores, nor does killing a few easy mutants prove OAuth2/JWT protocols are covered.

## 18. Avoiding False Failures in a Mutation Experiment

### 18.1. Test Fails on an Unrelated Status or Rule

For example, a POST without CSRF returns 403 both before and after `hasRole → authenticated`. That test never catches the authorization mutation because `CsrfFilter` blocked the request early.

**Fix:** For POST tests measuring roles, attach valid `with(csrf())`; keep a separate tokenless test to measure CSRF.

### 18.2. Tests Bypass SecurityFilterChain

A class with `@AutoConfigureMockMvc(addFilters = false)` or controller-only `standaloneSetup(...)` can return 200 regardless of rules. Verify Spring Security integration and include an anonymous negative test.

### 18.3. Test Receives Broad Privileges from Class-Level @WithMockUser

If `@WithMockUser(roles="ADMIN")` sits at the class level, an "ordinary user" test can silently inherit admin authority. In matrix tests, supply principals per request so actors stay isolated.

### 18.4. Edited Rule Is Not the Active Rule

An app may have multiple `SecurityFilterChain` beans. A rule in a non-matching chain or shadowed by an earlier rule changes nothing when mutated. Verify chain ordering and matching rather than trusting source diffs alone.

### 18.5. Mutation Breaks Application Startup

If a config edit prevents the Spring context from booting, JUnit fails across the board without running any 403/200 assertions. That is **invalid/inconclusive**, not proof the suite catches access-control regressions.

### 18.6. Tests Hit a Stale Server or Context

In live server tests, build caches, hot reload, or an already-running instance can serve unmutated code. Use a fresh test instance/port and check contexts and dependency versions. Never edit source and test against a shared development or production server.

### 18.7. Order, State, or Shared-User Coupling

Alice's session can leak into Bob's case if a suite shares cookies. A mutable singleton storing the current principal makes tests flake across runs. Isolate requests, sessions, and test data per actor.

### 18.8. Treating Any Non-Zero Exit Code as "Killed"

An automation script checking `if command fails then success` is too crude: compilation failures or Gradle daemon crashes also count as "mutation killed". Parse JUnit results and mark a mutant killed only when **the target test ran and failed on the relevant assertion**.

## 19. Designing Security Mutation Automation Without Breaking CI

Two sensible approaches:

**Option A — Documented manual trial:** On a temporary branch, run the baseline, apply one mutation, run targeted tests, record expected/actual, revert, and re-run baseline. Safest when learning.

**Option B — Isolated CI job:** CI creates a disposable working copy, tests a curated list of reviewed mutations one by one, and discards the working copy. Main branches and production artifacts retain only valid code.

Conceptual automation workflow:

```text
for each approved mutation:
    create clean disposable workspace
    confirm baseline tests PASS
    apply exactly one mutation
    run targeted security policy tests
    inspect JUnit report:
        if expected security assertion failed:
            record KILLED
        else if tests all passed:
            record SURVIVED
        else:
            record INVALID / INCONCLUSIVE
    discard disposable workspace
end

require the original unmutated code to pass full regression
```

Java bytecode mutation tools (such as PIT) automate certain bytecode mutations, yet **do not assume** they cover every Spring Security DSL mutation like `hasRole → authenticated` or `requestMatcher` reordering. Policy mutations often require dedicated source transforms and explicit baseline verification.

### 19.1. When Should the CI Gate Fail?

- **Baseline fails:** do not accept mutation experiments; fix baseline code/tests first.
- **Valid non-equivalent mutant survives:** reports a coverage gap; can gate merges once the team agrees on policy.
- **Mutation run times out / inconclusive:** flag for investigation rather than reporting success.
- **Post-rollback clean code fails:** block merge since final state is unverified.
- **Mutated code remains in diff/commit:** block broken config from reaching main.

**Never** leave CI intentionally red on product branches. A mutation runner's job is to verify tests fail in a faulty disposable copy, then discard the mutant and confirm clean code stays green.

### 19.2. Fields to Record in a Mutation Report

```text
Policy ID      : SEC-03
Mutation ID    : AUTHZ-ADMIN-01
Target boundary: Servlet SecurityFilterChain
Baseline rule  : hasRole("ADMIN")
Mutated rule   : authenticated()
Expected killer: ordinaryUserCannotReadAdminReport
Expected       : 403
Observed       : 200
Classification : KILLED
Mutation scope : disposable test worktree
Rollback       : verified
Final baseline : GREEN
```

When not actually executed, record `Observed: NOT_RUN` rather than inventing statuses or claiming killed. In this lesson, outputs are **illustrative learning examples**, not logs from an executed run.

## 20. Intentional Mutation Plan Table

| Mutation ID | Intentional Change | Primary Killer Test | Expected Outcome When Mutated |
| --- | --- | --- | --- |
| `AUTHZ-01` | `hasRole("ADMIN") → authenticated()` | USER GET admin must return 403 | USER receives 200; test fails |
| `AUTHZ-02` | `hasRole("ADMIN") → permitAll()` | ANONYMOUS GET admin must return 401 | Anonymous receives 200 |
| `AUTHZ-03` | `hasRole("ADMIN") → denyAll()` | ADMIN GET admin must return 200 | ADMIN receives 403 |
| `CSRF-01` | Disable CSRF on session/browser fixture | ADMIN POST missing token must return 403 | POST returns 201 |
| `MATCH-01` | `/api/** authenticated` placed before `/api/admin/** hasRole` | USER GET admin must return 403 | USER receives 200 |
| `CHAIN-01` | Chain matcher omits admin | ANONYMOUS/USER GET admin must be denied | Depends on fallback chain: verify real HTTP |
| `ROLE-01` | `hasRole("ADMIN") → hasAuthority("ADMIN")` | ADMIN GET admin must return 200 | ADMIN receives 403 when authority is `ROLE_ADMIN` |
| `ROLE-02` | Mapper emits `ROLE_ROLE_ADMIN` | Mapper unit test + Basic admin credentials | Mapper test fails or request returns 403 |
| `TEST-01` | Disable MockMvc filters | ANONYMOUS GET admin must return 401 | Controller may return 200 |
| `JWT-01` | Scope rule → `authenticated()` only | JWT missing scope must return 403 | May return 200 |
| `JWT-02` | Decoder stops rejecting forged signatures | Bad-signature Bearer JWT must return 401 | Real decoder test must catch |
| `OIDC-01` | Callback drops `state` check | Wrong callback `state` must fail | Requires protocol integration, not `mockOidc` |
| `REACTIVE-01` | WebFlux admin `hasRole → authenticated` | Reactive USER must return 403 | USER receives 200 |

Entries marked **"Depends on fallback chain"** must not be assigned a single guessed status. Identify the active boundary and target policy before classifying the mutant.

## 21. Group Hands-On Exercise

Perform this exercise inside a reversible test branch.

### Part A — Establish Baseline

1. Create the Servlet `SecurityFilterChain` and controller from section 3.
2. Write the tests from section 4 and confirm GREEN on the valid configuration.
3. Document all three actors ANONYMOUS/USER/ADMIN and expected statuses 200/201/401/403.
4. Ensure `MockMvc` runs Spring Security filters without class-level `@WithMockUser` corrupting actors.

### Part B — Inject and Kill Three Authorization Mutations

1. Apply Mutation A: change `hasRole("ADMIN")` to `authenticated()`.
2. Run relevant tests and verify `ordinaryUserCannotReadAdminReport` fails with **403 → 200**.
3. Revert and confirm GREEN.
4. Test Mutation B: `permitAll()`. Check both anonymous and USER.
5. Test Mutation C: `denyAll()`. Check the admin positive case.
6. For each mutation, record ID, affected policy, killer test, and outcome.

### Part C — Test CSRF and Matcher Mutations

1. Keep valid `.with(csrf())` on POST tests measuring roles.
2. Temporarily disable CSRF per Mutation D; the **tokenless** admin POST test must turn red.
3. Revert and confirm GREEN.
4. Reorder matchers so `/api/**` precedes admin; the USER negative test must catch it if the mutation took effect.
5. If tests stay green, inspect which chain/rule executed rather than changing expected statuses.

### Part D — Extend to Real Authentication and Reactive

1. Add a Basic credentials test if the app uses `UserDetailsService` and `AuthenticationManager`. Send real credentials rather than only `with(user())`.
2. If using JWT, distinguish scope-authorization mutations from decoder mutations; include at least one real signed Bearer test to catch signature errors.
3. If using WebFlux, run `WebTestClient` with `mockUser` USER/ADMIN and try mutating `hasRole → authenticated` on the Reactive chain.
4. If using OAuth2/OIDC, test wrong callback `state` against an IdP stub; never treat `oidcLogin()` as callback verification.

### Part E — Revert and Sign Off

1. Remove **all** intentional faults and inspect diffs/working tree.
2. Re-run regression on the clean baseline and require green.
3. Never commit mutated code to release branches.
4. Archive the **KILLED / SURVIVED / INVALID / EQUIVALENT** table with evidence.
5. For any surviving mutant that genuinely widens access, add the missing tests and re-verify in an isolated working copy.

## 22. Self-Assessment Questions

1. Why does an ADMIN 200 test fail to catch `hasRole("ADMIN") → authenticated()`?
2. Why do admin endpoints need both USER 403 and ANONYMOUS 401 tests?
3. If a POST returns 403 due to missing CSRF, does that prove `hasRole("ADMIN")` works? How should the test change?
4. Why does `hasRole("ADMIN") → denyAll()` require a **positive test**?
5. Can a test using `with(jwt())` detect a decoder that skips JWT signature verification? If not, what boundary must be added?
6. If a mutation prevents the Spring context from booting, should it be classified as KILLED?
7. Why might mutating `hasRole("ADMIN")` to `hasAuthority("ROLE_ADMIN")` be an equivalent mutant?
8. Once the experiment finishes, what should be kept and what must be reverted?

**Completion criteria:** Learners can specify a concrete security policy, verify a GREEN baseline, introduce **one active fault intentionally**, observe at least one **negative or positive test fail for the exact right reason**, then **revert** and confirm GREEN again. Learners can separate killed mutants from unrelated build errors, understand why mock principals cannot verify JWT/OAuth2 protocols, and never treat a faulty configuration left in production as a passing test outcome.
