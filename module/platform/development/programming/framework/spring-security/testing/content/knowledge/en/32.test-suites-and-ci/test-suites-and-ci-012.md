# Code Coverage Does Not Automatically Prove Policy Coverage

A CI pipeline can report **100% line coverage**, **100% branch coverage**, and all green tests while an unauthorized user can still read another person's documents. The issue is that **code coverage** and **security policy coverage** answer two different questions:

- **Code coverage** asks: which lines, conditional branches, or instructions executed during test runs?
- **Security policy coverage** asks: which *allow* and *deny* decisions have been proved correct for each principal type, operation, resource, context, and critical authentication boundary?

No line/branch coverage tool can infer the full access policy a business intends. That is why a solid Spring Security test suite must combine **technical coverage**, **a policy matrix**, **negative cases**, **real authentication protocol tests**, and **CI gates checking actual outcomes**.

This lesson belongs to the **Test Suites and CI** chapter of the **SPRING_SECURITY_TESTING** module. Examples use `spring-security-test`, `MockMvc`, `@WithMockUser`, `SecurityContext`, and `@PreAuthorize`, then extend to `WebTestClient`, JWT/OAuth2/OIDC, CSRF, real HTTP tests, and JaCoCo. The goal is not hitting a pretty number, but possessing **test evidence strong enough to catch changes that break policy**.

## 1. 100% branch coverage can still miss vulnerabilities

Consider this authorization function:

```java
boolean canRead(
        String requester,
        String owner,
        boolean isAdministrator) {

    if (isAdministrator) {
        return true;
    }
    return requester.equals(owner);
}
```

Suppose there are only two test cases:

```java
@Test
void adminMayRead() {
    assertThat(canRead("root", "alice", true)).isTrue();
}

@Test
void ownerMayRead() {
    assertThat(canRead("alice", "alice", false)).isTrue();
}
```

Both tests ran the true and false branches of the `if`, achieving very high line/branch coverage — even 100% on this snippet. Yet neither test asked:

> What if Bob is neither owner nor admin?

A single buggy change:

```java
boolean canRead(
        String requester,
        String owner,
        boolean isAdministrator) {

    if (isAdministrator) {
        return true;
    }
    return true; // BUG: every user can read every document!
}
```

Both initial tests **still pass**. The suite never objects to "everyone reads every document" because its assertions only checked **allow** cases.

Add the negative case:

```java
@Test
void nonOwnerWithoutAdminRoleMustBeDenied() {
    assertThat(canRead("bob", "alice", false)).isFalse();
}
```

Now if the non-admin branch is changed to `return true`, the test fails.

**Takeaway:** line/branch coverage signals that code executed; it does not prove authorization conditions were verified across the right inputs. Even at 100% branch coverage, input dimensions like *owner != caller*, *cross-tenant*, *expired tokens*, or *requests missing CSRF* can still go untested.

## 2. Distinguishing five layers of evidence in Spring Security Testing

```mermaid
flowchart TD
    P["Security policy to protect"] --> M["Matrix: subject × action × resource × context"]
    M --> A["Allow / deny decision tests"]
    A --> S["MockMvc / WebTestClient + security filter chain"]
    S --> I["HTTP integration + real credentials / tokens"]
    A --> R["JaCoCo line / branch coverage"]
    I --> R
    A --> CI["CI gates: tests + policy matrix + mutation checks"]
    I --> CI
    R --> CI
    CI --> E["Scoped evidence, not an absolute safety certificate"]
```

| Layer | Question answered | Illustrative tools | What must not be inferred |
| --- | --- | --- | --- |
| Code coverage | Which code ran? | JaCoCo, line/branch reports | Does not know whether a security rule is right |
| Unit policy test | Does the function/policy return allow/deny for given inputs? | JUnit, Mockito, AssertJ | Does not guarantee Spring Security invoked the policy |
| HTTP authorization test | Does the security chain block requests in the right place? | `MockMvc`, `WebTestClient`, `@WithMockUser`, `mockJwt()` | Does not prove real password/signature/token authentication |
| HTTP authentication integration | Are real credentials handled properly by parser/decoder/IdP? | `@SpringBootTest(RANDOM_PORT)`, Basic/Bearer, fake IdP | Does not prove unstated policies outside the spec are complete |
| Policy evidence/CI | Do critical decisions have tests and fail gates? | Requirement IDs, test reports, review, policy mutation | Does not replace threat modeling/independent audits |

Never collapse these five layers into a single metric and call it "95% secure". Software with plenty of tests can still miss a critical business rule that was never specified.

## 3. Policy is a multi-dimensional combination, not just roles

An access decision can depend on:

```text
decision = policy(
    subject,       // anonymous, user, admin, service account
    action,        // GET / POST / DELETE / approve
    resource,      // document, order, account
    relationship,  // owner, shared recipient, outsider
    tenant,        // tenant A, tenant B
    attributes,    // scope, account state, subscription
    context        // time, MFA, IP/device, CSRF/session
)
```

Example document policy:

- **P-01:** Unauthenticated users cannot read private documents.
- **P-02:** A document's owner may read that document.
- **P-03:** Logged-in users who are neither owner nor admin cannot read it.
- **P-04:** Internal admins may read documents within their defined administrative scope.
- **P-05:** No user may use a tenant B document ID to cross tenant A boundaries without approved cross-tenant authority.
- **P-06:** Only editors may create documents; if the app uses sessions/cookies, creation requests must also satisfy CSRF rules.
- **P-07:** Missing, wrongly signed, expired, wrong-issuer/audience, or revoked Bearer tokens must be rejected per the authentication mechanism.
- **P-08:** Endpoints not declared public must have protective fallbacks, even when the team adds new routes.

These are **hypothetical requirements for the learning example**; real projects must confirm them with product/security owners. Never invent cross-tenant admin policies or `404`/`403` codes and treat them as production specifications.

### 3.1. Building a policy matrix from requirements

| Policy ID | Subject | Action + resource | Context | Expected outcome | Test evidence |
| --- | --- | --- | --- | --- | --- |
| P-01 | Anonymous | GET private document | No credentials | `401` or login redirect per entry point | `anonymousCannotReadDocument` |
| P-02 | Alice | GET doc-A | Alice is owner | `200` | `ownerMayReadOwnDocument` |
| P-03 | Bob | GET doc-A | Bob is not owner/admin | `403` | `outsiderCannotReadDocument` |
| P-04 | Admin with right authority | GET doc-A | Admin authority within permitted tenant | `200` | `adminCanReadAllowedDocument` |
| P-05 | Alice tenant A | GET doc-B tenant B | No cross-tenant permission | Denied or `404` per contract | `crossTenantAccessDenied` |
| P-06 | Editor | POST document | CSRF mandatory in cookie app | `403` when missing CSRF | `postWithoutCsrfDenied` |
| P-07 | Client sending expired JWT | GET resource | Real JWT decoder | `401` | `expiredJwtRejected` |
| P-08 | Regular user | DELETE admin-only route | No admin role | `403` | `deleteRequiresAdmin` |

Every cell in the matrix must specify **inputs, expected outcome, and evidence**. Writing only "GET requires authentication" is insufficient to test whether an authenticated caller can read *someone else's resource*.

A thorough matrix also tracks **requirement source** (security design, ticket, policy document), risk tier, owner, and test ID. CI can check which tests belong to mandatory security groups; reviews can cross-check policy changes against cells needing addition or update.

### 3.2. Avoiding combinatorial explosion

You do not need the full Cartesian product of every role, endpoint, tenant, token state, HTTP method, and browser. A sensible selection:

1. Pick **equivalence classes**: anonymous, owner, non-owner, admin, service account.
2. Pick **boundary cases**: just-expired token, expiry well past skew, recently transferred ownership, recently revoked permission.
3. Prioritize **cross-boundary cases**: tenant A user accessing tenant B, token meant for another audience, POST missing CSRF, newly added route missing explicit rules.
4. Pick at least one **allow** case and one **deny** case per critical rule.
5. Use `@ParameterizedTest` to express structurally identical combinations, not to obscure semantically distinct requirements.

**Policy coverage** means verifying the decisions selected from the threat model and specification; it is not a claim of exhausting every conceivable input.

## 4. Practical example: code executes while policy is bypassed

Build a Spring MVC API:

```http
GET /api/documents/{id}
```

Simplified rule for the example: a **logged-in** user may read a document if they are the owner or hold `ROLE_ADMIN`. The initial code omits tenant isolation; section 7 explains why that is a **separate** requirement requiring dedicated code/tests in multi-tenant apps.

### 4.1. Model and repository

```java
record DocumentRecord(
    String id,
    String owner,
    String content
) {}

record DocumentView(
    String id,
    String content
) {}

interface DocumentRepository {
    Optional<DocumentRecord> findById(String id);
}
```

The repository is a project-defined boundary. In initial unit/HTTP security tests, we mock the repository to return fixed data without depending on a database.

### 4.2. Keeping the policy as a real bean

```java
@Component("documentPolicy")
class DocumentPolicy {

    private final DocumentRepository repository;

    DocumentPolicy(DocumentRepository repository) {
        this.repository = repository;
    }

    public boolean canRead(Authentication auth, String documentId) {
        if (auth == null ||
                auth instanceof AnonymousAuthenticationToken) {
            return false;
        }

        boolean isAdmin = auth.getAuthorities().stream()
            .anyMatch(authority ->
                "ROLE_ADMIN".equals(authority.getAuthority()));

        return repository.findById(documentId)
            .map(doc -> isAdmin || doc.owner().equals(auth.getName()))
            .orElse(false);
    }
}
```

Note: `isAdmin` only bypasses the **owner** check in this example; it does not mean bypassing tenant/organization boundaries in production. Never use a generic `ADMIN` role if an app has per-tenant admins; scoped admin authorities are required there.

### 4.3. Method security placed on the real service

```java
@Service
class DocumentService {

    private final DocumentRepository repository;

    DocumentService(DocumentRepository repository) {
        this.repository = repository;
    }

    @PreAuthorize("@documentPolicy.canRead(authentication, #p0)")
    public DocumentView getDocument(String id) {
        DocumentRecord doc = repository.findById(id)
            .orElseThrow(() ->
                new ResponseStatusException(
                    HttpStatus.NOT_FOUND,
                    "Document not found"
                )
            );

        return new DocumentView(doc.id(), doc.content());
    }
}
```

`#p0` references the method's first parameter in SpEL, avoiding reliance on parameter-name compilation flags. More importantly, `@PreAuthorize` takes effect only when **Spring method security is enabled** and the method is called through the bean proxy. Never instantiate `new DocumentService(...)` in a unit test and call it a method-security test; direct self-invocation also bypasses the AOP proxy.

Controller:

```java
@RestController
class DocumentController {

    private final DocumentService service;

    DocumentController(DocumentService service) {
        this.service = service;
    }

    @GetMapping("/api/documents/{id}")
    DocumentView read(@PathVariable String id) {
        return service.getDocument(id);
    }
}
```

Security configuration:

```java
@Configuration
@EnableMethodSecurity
class DocumentSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {

        return http
            .authorizeHttpRequests(requests -> requests
                .requestMatchers(
                    HttpMethod.GET,
                    "/api/documents/**"
                ).authenticated()
                .anyRequest().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

We intentionally split responsibilities:

- The HTTP chain blocks anonymous traffic at the edge, keeping unauthenticated requests away from the controller.
- The real `DocumentService` uses `@PreAuthorize` to check **owner/admin**.
- The real `DocumentPolicy` queries the repository and compares identities.
- `DocumentRepository` is a mockable dependency for testing security logic, whereas `DocumentService` must not be mocked when proving service method security.

**Never mistake `anyRequest().denyAll()` for meaning declared GET routes are safe:** authenticated GETs still need service-side owner policy. If method security is removed, an authenticated Bob can read Alice's document.

## 5. A MockMvc test suite proving allow and deny

The test uses `@SpringBootTest`, `@AutoConfigureMockMvc`, and `@MockitoBean DocumentRepository`. `@WithMockUser`/`user(...)` only builds simulated authentication for inbound requests; real password authentication providers are not the target here.

```java
@SpringBootTest
@AutoConfigureMockMvc
class DocumentPolicyHttpTest {

    @Autowired MockMvc mvc;

    @MockitoBean DocumentRepository repository;

    @BeforeEach
    void documents() {
        when(repository.findById("doc-a"))
            .thenReturn(Optional.of(
                new DocumentRecord("doc-a", "alice", "A's report")
            ));

        when(repository.findById("doc-b"))
            .thenReturn(Optional.of(
                new DocumentRecord("doc-b", "bob", "B's report")
            ));
    }

    @Test
    void anonymousCannotReadDocument() throws Exception {
        mvc.perform(get("/api/documents/doc-a"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    @WithMockUser(username = "alice")
    void ownerMayReadOwnDocument() throws Exception {
        mvc.perform(get("/api/documents/doc-a"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value("doc-a"));
    }

    @Test
    @WithMockUser(username = "bob")
    void outsiderCannotReadDocument() throws Exception {
        mvc.perform(get("/api/documents/doc-a"))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "admin", roles = "ADMIN")
    void adminCanReadAllowedDocument() throws Exception {
        mvc.perform(get("/api/documents/doc-a"))
            .andExpect(status().isOk());
    }
}
```

In Spring Framework 6.2+ (e.g., Spring Boot 3.4+), `@MockitoBean` is `org.springframework.test.context.bean.override.mockito.MockitoBean`; on older Spring Boot versions lacking this annotation, use `@MockBean`. The example assumes the controller, service, policy, and security config are picked up by Spring Boot component scanning.

Because `@WithMockUser` is handled by Spring Security Test and the HTTP chain enables the Basic entry point, typical outcomes are:

- Anonymous ⇒ `401 Unauthorized`.
- Alice owner ⇒ `200 OK`.
- Bob authenticated, neither owner nor admin ⇒ `403 Forbidden`.
- Admin ⇒ `200 OK`.

This suite is far more valuable than an "every line ran" test because it explicitly tests **denial branches**. Also remember `@WithMockUser` **does not verify real Basic passwords or JWT signatures**.

### 5.1. Using parameterized tests as a readable matrix

Authenticated user access cases can be grouped into one test with clear inputs and expected statuses:

```java
@ParameterizedTest(name = "{0} GET {1} => {3}")
@MethodSource("accessCases")
void documentedAccessCases(
        String username,
        String documentId,
        String authority,
        int expectedStatus) throws Exception {

    mvc.perform(
        get("/api/documents/{id}", documentId)
            .with(user(username).authorities(
                new SimpleGrantedAuthority(authority)
            ))
    )
    .andExpect(status().is(expectedStatus));
}

static Stream<Arguments> accessCases() {
    return Stream.of(
        Arguments.of("alice", "doc-a", "ROLE_USER", 200),
        Arguments.of("alice", "doc-b", "ROLE_USER", 403),
        Arguments.of("bob",   "doc-a", "ROLE_USER", 403),
        Arguments.of("bob",   "doc-b", "ROLE_USER", 200),
        Arguments.of("admin", "doc-a", "ROLE_ADMIN", 200),
        Arguments.of("admin", "doc-b", "ROLE_ADMIN", 200)
    );
}
```

This can be placed **inside `DocumentPolicyHttpTest` above**, reusing `@BeforeEach` to stub both documents. `user(username)` is `SecurityMockMvcRequestPostProcessors.user(...)`; it attaches a simulated principal to a MockMvc request. Ensure Spring Security Test is integrated with MockMvc (via `@AutoConfigureMockMvc` and standard Spring Boot security auto-configuration).

When tenants, departments, states, or actions are added, expand the matrix accordingly rather than adding only one `200` test line. Each row can include a policy ID in its display name or `@DisplayName` so reviewers see which requirement is protected.

### 5.2. Why test the real service itself?

A common anti-pattern:

```java
@WebMvcTest(DocumentController.class)
class ControllerOnlyTest {

    @MockitoBean DocumentService service;

    @Test
    @WithMockUser(username = "bob")
    void mayLookSuccessfulWithoutCheckingOwnership() {
        when(service.getDocument("doc-a"))
            .thenReturn(new DocumentView("doc-a", "A's report"));

        // If the HTTP chain only requires authenticated(),
        // the controller calls the mock service and can return 200.
    }
}
```

When `DocumentService` is mocked, `@PreAuthorize` on the real service **no longer runs during that call**. MVC slice tests remain useful for mapping/JSON/HTTP rules, yet a green pass must never be used to claim method security on `DocumentService` protects ownership. Tests must load the real service through the Spring proxy or have a dedicated integration test verifying method security.

### 5.3. Adding assertions for side effects

For writes, deletes, transfers, or approvals, asserting `403` alone is insufficient: the service may have written to the DB before raising an exception. Verify **zero side effects** when requests are denied:

- No records created or modified.
- No messages/events published to queues.
- No emails/webhooks sent.
- No state-mutating downstream API calls made.
- No transaction committed before `@PostAuthorize` denies.

For sensitive logic, prefer authorizing **before executing side effects**. Tests should inspect repositories or fake downstream collaborators to assert zero writes/calls rather than checking only response status.

## 6. Matrices must cover authentication, authorization, and HTTP context

In real applications, dimensions exist beyond owner/admin. Expand the test suite into purpose-built groups:

| Group | Allow cases | Deny cases | Required evidence |
| --- | --- | --- | --- |
| Anonymous/authenticated | Valid user reads resource | No credentials → `401` | Real security filter chain |
| Role/scope | Right scope | Wrong scope → `403` | Proper authority mapping |
| Ownership/IDOR | Owner GETs own resource | Non-owner GETs same ID → `403/404` per contract | Real policy invoked |
| Tenant isolation | Tenant A user reads tenant A record | Tenant A user reads tenant B record | Check owner + tenant together |
| HTTP methods | Read-only GET allowed | Unauthorized POST/DELETE denied | Do not test only one HTTP method |
| CSRF | Browser session + valid token | POST missing/invalid CSRF → `403` | CSRF filters active in chain |
| JWT | Properly signed JWT, right issuer/audience/scope | Bad signature, expired, wrong iss/aud → `401` if validators configured | Real decoder and validators |
| Opaque token | `active:true` with right scope | `active:false` → `401` | Real HTTP introspection or clear fixture |
| OAuth2/OIDC login | Valid callback state/code/ID token | Wrong state/nonce/signature → login fails | Do not rely solely on login mutators |
| Custom API key/filter | Valid key | Missing/revoked key → `401` | Real filter invoked, not just injected principal |
| Fallback/default deny | Routes with explicit policy | New route outside allowlist | Security matchers and fallback chain |
| Session & logout | Valid session cookie | Expired/revoked cookie, wrong CSRF | HTTP integration, session state |

Never treat every `403` as the same failure. An authenticated user lacking permission typically produces `403`, yet a POST missing CSRF can also return `403` before permission checks. Verify **the cause** and, where relevant, that the service was never invoked.

### 6.1. 401, 403, or 404 depends on contract

- `401 Unauthorized`: no valid authentication per the active entry point.
- `403 Forbidden`: authenticated with insufficient authority, or rejected by another mechanism like CSRF.
- `404 Not Found`: some systems intentionally hide the existence of resources the caller may not see; this must be an explicit policy decision, not an accidental default everywhere.
- Redirect to login: happens with form/OAuth2 login, not necessarily a test error.

A quality-gate matrix should never hardcode that **every anonymous request returns 401**. To test accurately, inspect the entry-point/exception-handling policy and the security contract for each endpoint.

### 6.2. JWT mutators test policy, not cryptography

With `MockMvc`, `.with(jwt())`; with `WebTestClient`, `.mutateWith(mockJwt())` supplies a pre-authenticated `JwtAuthenticationToken`. Even if claims carry an old `exp` or wrong `iss`, the mutator does not invoke a real decoder to verify them.

If the security policy inspects a `scope` claim, mutators are great for verifying authority mapping/evaluation **when you supply specific authorities**. Still, to verify signature/issuer/audience/expiration, add tests sending a Bearer header through a real `JwtDecoder`/`ReactiveJwtDecoder` with test-key-signed JWS tokens. For opaque tokens, add HTTP introspection or real introspector implementation tests. Never report "JWT validation covered" solely because you have many `mockJwt()` tests.

## 7. Policy coverage must record scope and traceability

A policy report should include:

- **Policy ID** and decision description, e.g., P-03 "non-owner cannot read".
- **Subject + action + resource + context**, not just the endpoint.
- **Expected outcome** and how status/body/headers/side effects are interpreted.
- **Test name**, test tier (unit, MockMvc, WebTestClient, HTTP integration), fixtures, and how credentials are constructed.
- **CI outcome**, failure history, owner, and quarantine status if any.
- **Untested gaps**: tenant isolation, token revocation, event side effects, new HTTP methods.

You can compute a reference ratio:

```text
policy_case_coverage =
    count of cataloged policy cases with executed/passing tests
    ----------------------------------------------------------
    total count of cataloged policy cases
```

**Never treat this ratio as a security certification.** If the catalog omits the rule "Bob cannot read Alice's document", `policy_case_coverage = 100%` can still coexist with a critical vulnerability. Review the catalog against the threat model and product changes, not just the percentage.

When a policy has multiple conditions, beyond basic allow/deny rows include **condition-boundary** cases: same user with changed owner, same role in another tenant, same token after scope removal, same request with invalid CSRF.

### 7.1. Prioritizing by risk

When CI time is constrained, prioritize the highest-impact policy cases: personal data exposure, cross-tenant access, transaction approvals, admin operations, forged/expired tokens, SSRF, or invalid delegation. A low-risk response-formatting check cannot substitute for a non-owner deny test on a sensitive endpoint.

A **security regression suite** should run fast on every pull request; multi-service integration tests can run in an additional pipeline, yet critical authorization regressions must not be caught only in a rarely executed job.

## 8. Mutation testing: does weakening policy make tests turn red?

A more practical question than code coverage is:

> If someone accidentally makes a policy **more permissive**, does a test fail?

In the section 4 example, try replacing:

```java
// Original:
@PreAuthorize("@documentPolicy.canRead(authentication, #p0)")

// Dangerous mutation:
@PreAuthorize("isAuthenticated()")
```

If the suite only has Alice reading Alice's document, both versions stay green. The case where Bob reads Alice's document expecting `403` catches this mutation.

Security mutations worth testing:

| Hypothetical buggy change | Test that must catch it |
| --- | --- |
| `hasAuthority("SCOPE_reports.read")` → `authenticated()` | Logged-in user lacking scope still gets `403` |
| Remove `@PreAuthorize` | Non-owner cannot read/write data |
| `tenantId.equals(resource.tenantId)` → always `true` | Cross-tenant access is denied |
| `denyAll()` fallback → `permitAll()` | Undeclared routes remain denied |
| Disable `csrf()` | Browser-credential POST missing token is rejected |
| Remove JWT `exp` validator | Expired token gets `401` in real-decoder integration test |
| Grant `ROLE_ADMIN` to all clients | Regular users cannot call admin endpoints |
| Invoke service before denying | Zero DB writes/events occur on deny |

Tools like PIT generate mutations at the Java bytecode level and report killed mutants. However, **never assume mutation tools automatically mutate every `@PreAuthorize` annotation, SpEL expression, DSL config, or database-driven rule**. Review areas untouched by tools and run controlled experiments on a separate branch before reverting. Never alter production policies directly on a release branch just to test.

A mutation score is also not proof of zero vulnerabilities: generated mutants only cover the mutation operators defined by the tool or team.

### 8.1. Distinguishing "a test exists" from "the test is sensitive enough"

A test named `cannotReadOtherTenant` that only asserts response != `500` is weak. If changing the policy to `permitAll` keeps the test green, it does not enforce the requirement. Prefer asserting contract-accurate status, checking identity/tenant in the body when allowed, and verifying zero side effects when denied.

A high test count or high line coverage percentage cannot compensate for overly loose assertions.

## 9. JaCoCo in Gradle: useful, yet only one gate

For a Gradle project, an illustrative configuration:

```groovy
plugins {
    id 'java'
    id 'jacoco'
}

tasks.named('test') {
    useJUnitPlatform()
}

tasks.named('jacocoTestReport') {
    dependsOn tasks.named('test')
    reports {
        xml.required = true
        html.required = true
    }
}

tasks.named('jacocoTestCoverageVerification') {
    dependsOn tasks.named('test')
    violationRules {
        rule {
            limit {
                counter = 'BRANCH'
                value = 'COVEREDRATIO'
                minimum = 0.80
            }
        }
    }
}

tasks.named('check') {
    dependsOn tasks.named('jacocoTestCoverageVerification')
}
```

This is an **example configuration**, not a recommended threshold for every system. `minimum = 0.80` merely illustrates configuring a branch coverage gate. Systems with thin controllers, generated code, or complex domain security logic need tailored measurement rules and class exclusions.

Important limitations:

- JaCoCo measures instruction/line/branch counts of instrumented bytecode; it **does not understand security policy semantics**.
- A method with full branch coverage can still lack an *outsider deny* case.
- `@PreAuthorize` is metadata/SpEL processed by Spring AOP; measuring service bytecode alone does not prove the interceptor ran.
- If only unit tests run, reports may **omit integration tests** named `*IT`.
- A CI job calling `jacocoTestReport` without `jacocoTestCoverageVerification` only emits a report and **never fails** when coverage drops.

Never use a coverage threshold as the **sole** merge criterion. Keep security tests mandatory and verify that critical tests actually execute.

## 10. Splitting unit tests and integration tests without CI dropping them

Many teams name integration tests `*IT` and split them into an `integrationTest` task. Yet when CI runs only `./gradlew test`, those tests may not be selected.

Simple Gradle example reusing `sourceSets.test` (larger projects may use a separate source set):

```groovy
tasks.named('test') {
    useJUnitPlatform()
    exclude '**/*IT.class'
}

tasks.register('integrationTest', Test) {
    description = 'Run HTTP/security integration tests'
    group = 'verification'

    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform()
    include '**/*IT.class'
    shouldRunAfter tasks.named('test')
}

tasks.named('check') {
    dependsOn tasks.named('integrationTest')
}
```

**Note:** this snippet extends a build that already has the `java` plugin and `test` task. Test classes named `PolicyHttpIT`/`JwtDecoderIT` must exist in the compiled test output. If using JUnit Platform tags instead of class naming, configure include/exclude tags per convention and run both groups properly.

With this split, the JaCoCo report attached to `test` by default **does not automatically include coverage from `integrationTest`**. To measure combined coverage, merge execution data from both tasks into one report. Even if combined coverage increases, security policy cases still need independent verification gates.

You can test CI effectiveness by running an **intentionally failing negative security test on a test branch** and confirming the job actually fails. Never trust "BUILD SUCCESSFUL" logs without verifying whether `*IT` suites actually ran.

## 11. CI must block security regressions, not just publish pretty dashboards

A recommended pipeline:

```mermaid
flowchart LR
    A["Pull request"] --> B["Compile + unit tests"]
    B --> C["MockMvc / WebTestClient policy tests"]
    C --> D["HTTP integration: authn + authz"]
    D --> E["JaCoCo report + verification"]
    E --> F{"Mandatory security cases PASS?"}
    F -->|"No"| X["FAIL build / block merge"]
    F -->|"Yes"| G["Publish JUnit/coverage artifacts"]
    G --> H["Security review if policy changed"]
```

An illustrative GitHub Actions workflow assuming Gradle already declares `integrationTest` and JaCoCo verification as above:

```yaml
name: Security tests

on:
  push:
  pull_request:

jobs:
  security:
    runs-on: ubuntu-latest

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
          cache: gradle

      - name: Run unit, policy and HTTP integration tests
        run: |
          chmod +x ./gradlew
          ./gradlew --no-daemon clean test integrationTest jacocoTestReport jacocoTestCoverageVerification

      - name: Publish test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: security-test-reports
          path: |
            build/test-results/
            build/reports/tests/
            build/reports/jacoco/
          if-no-files-found: warn
```

Action versions and task names are **illustrative**; verify your organization's action/version policy before adopting them in a real repo. If tests need Postgres, Redis, or a mock Authorization Server, configure Testcontainers or dedicated service containers rather than production databases or secrets.

In CI, fail gates should include:

1. **Compile/test failure ⇒ red build.**
2. **Critical deny test failure ⇒ red build**, not just a warning.
3. **Intended integration tests must execute**, never silently skipped due to unwired tags/patterns/tasks.
4. **Coverage thresholds**, if configured, must be verified rather than report-only.
5. **Policy review** whenever code modifies `SecurityFilterChain`, `SecurityWebFilterChain`, `@PreAuthorize`, converters, or roles/scopes; require updating the matrix and test evidence.
6. **Clean test artifacts:** never leak bearer tokens, client secrets, raw API keys, session cookies, or personal data.

Never "fix" a red CI run with `@Disabled`, dropping a test from a task, or lowering thresholds without clear justification and risk sign-off. Flaky tests require investigation, isolation, and active tracking — indefinite quarantine is not a passing state.

## 12. Testing Servlet and Reactive under the same policy

The same requirement "Bob cannot read Alice's document" can be enforced across different stacks:

| Servlet stack | Reactive stack |
| --- | --- |
| `HttpSecurity`, `SecurityFilterChain` | `ServerHttpSecurity`, `SecurityWebFilterChain` |
| `MockMvc`, `@WithMockUser`, `jwt()` | `WebTestClient`, `mockUser()`, `mockJwt()` |
| `SecurityContextHolder` | `ReactiveSecurityContextHolder`/Reactor Context |
| `JwtDecoder`, `OpaqueTokenIntrospector` | `ReactiveJwtDecoder`, `ReactiveOpaqueTokenIntrospector` |
| `@EnableMethodSecurity` | `@EnableReactiveMethodSecurity` |
| `@SpringBootTest(RANDOM_PORT)` + `TestRestTemplate` | `@SpringBootTest(RANDOM_PORT)` + `WebTestClient.bindToServer()` |

In WebFlux, `mockUser()` attaches simulated authentication to a reactive request. When testing method security/reactive context, you need a real Spring-managed bean and a properly subscribed publisher. A test calling `StepVerifier.create(service.method())` on a manually `new`-ed service bypasses the method security proxy.

### 12.1. A WebFlux test checking only post-authentication authorization

Example for a reactive JWT API with policy `SCOPE_reports.read`:

```java
client.mutateWith(mockJwt()
        .jwt(jwt -> jwt.claim("sub", "alice"))
        .authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read")
        )
    )
    .get()
    .uri("/api/reports")
    .exchange()
    .expectStatus().isOk();

client.mutateWith(mockJwt()
        .jwt(jwt -> jwt.claim("sub", "bob"))
        .authorities(
            new SimpleGrantedAuthority("SCOPE_other.read")
        )
    )
    .get()
    .uri("/api/reports")
    .exchange()
    .expectStatus().isForbidden();
```

This snippet belongs in an **in-process** `@WebFluxTest`/`@SpringBootTest` loading the real `SecurityWebFilterChain` and applying `springSecurity()` when binding the client manually. It proves policy accepts/rejects based on simulated authentication; it **does not prove** JWTs were signed/verified or the bearer filter parsed headers.

To test real authentication in WebFlux, send a compact JWT in an HTTP header using a real `ReactiveJwtDecoder`, or test HTTP introspection for opaque tokens. A security suite must document these as **complementary evidence tiers**, not interchangeable.

## 13. Vulnerabilities commonly hidden behind high coverage

### 13.1. Testing roles while forgetting ownership/tenants

A "ROLE_USER can GET" test can pass for any ID while the app permits IDOR (Insecure Direct Object Reference). Test owner, non-owner, appropriately scoped admin, and cross-tenant access using distinct real resource IDs.

### 13.2. Testing GET while forgetting POST/PUT/DELETE

Protecting read endpoints does not guarantee write endpoints are protected. With multiple HTTP methods, define permissions per action and test sensitive methods too. A rule like `requestMatchers("/api/documents/**").authenticated()` does not replace business permissions for create/update/delete.

### 13.3. Measuring controller coverage when policy lives in service/AOP

A `@WebMvcTest` controller test with a mocked service can cover 100% of the controller while never running `@PreAuthorize` on the service. Add tests using the real service through the Spring proxy or integration tests.

### 13.4. Disabling CSRF in tests

If production uses sessions/cookies with CSRF enabled, a test config disabling the filter to make tests pass hides CSRF vulnerabilities. Supply `csrf()` on valid `MockMvc`/`WebTestClient` in-process requests and add tokenless requests expecting `403`. Over real HTTP, use tokens/cookies issued by the test server.

### 13.5. Calling simulated JWT/OIDC helpers "end-to-end authentication"

`jwt()`, `mockJwt()`, `oauth2Login()`, or `mockOidcLogin()` skip decoder/IdP login steps. When coverage is high yet those steps remain untested, issuer/audience misconfigurations, bad signatures, or callback state bugs can still lurk.

### 13.6. Missing tests for side effects on denied requests

For instance, `@PostAuthorize` denies after the method executes. If the method sent a webhook or committed DB writes, an HTTP `403` does not mean no side effects occurred. Observe records/events/downstream calls and consider moving authorization before side effects.

### 13.7. Tests running only in the IDE and missed by CI

`*IT` classes, JUnit `integration` tags, or separate source sets can be skipped when CI only runs `test`. Verify executed test counts and the real task graph, and fail merges if mandatory security suites did not execute.

### 13.8. Tests returning the right status for the wrong reason

A `403` might come from missing CSRF rather than a missing role; a `401` might come from sending no token rather than a bad signature. Isolate each cause, keep all other conditions valid, and assert appropriately (including verifier/decoder invocation when testing that boundary).

## 14. Recommended review workflow for policy changes

When a pull request adds an endpoint or modifies rules, reviewers can apply a short checklist:

1. **What is the new/changed policy?** Identify subject/action/resource/context, allow/deny, and fallback.
2. **What bypass risks exist?** Different owner, different tenant, different method, broader role, invalid token/credentials.
3. **Which tests protect it?** Confirm tests run with the real Spring Security chain and policy beans, not just mocked controllers.
4. **Are there negative tests?** Tests must fail if the policy is relaxed.
5. **Are there side effects?** On denial, zero unintended DB writes/events/HTTP calls occur.
6. **Is authentication verified at the right layer?** Simulated principal vs. real credentials; are expiry/issuer/audience verified?
7. **Does CI run these tests?** Which task, which job, which artifacts; does failure block merge?
8. **Is test data isolated?** Accounts/tenant IDs/clocks/sessions/caches are isolated and cleaned up.

Security reviews do not need massive dashboards if individual requirements lack tests. Conversely, a concise matrix with IDs and clear negative cases helps reviewers evaluate policy changes far better than aggregate percentages.

## 15. Practice exercises

1. Implement `canRead` from section 1. Run the admin and owner tests, then add Bob (non-owner). Temporarily change `return requester.equals(owner)` to `return true` on a scratch branch and confirm the negative test fails.
2. Create `DocumentController`, `DocumentService`, and `DocumentPolicy` as in section 4. Enable `@EnableMethodSecurity`, keep real service/policy, and mock `DocumentRepository`.
3. Write `MockMvc` tests for anonymous `401`, owner `200`, non-owner `403`, and admin `200`. Build a parameterized matrix covering Alice, Bob, and admin.
4. Temporarily mock `DocumentService` or remove `@PreAuthorize` on a scratch branch. Observe which tests stay green and which turn red; explain the difference between controller coverage and method-security coverage.
5. Add a `tenantId` field to resource/identity fixtures and a cross-tenant denial rule. Write at least one test where Alice in tenant A accesses tenant B's doc and is denied per contract.
6. Add a CSRF-protected POST or a Resource Server JWT to the sample app. Write negative tests: POST missing CSRF `403`, or expired/wrongly signed JWT `401` with a real decoder.
7. Configure JaCoCo branch coverage and the `integrationTest` task. Ensure `check` and the CI pipeline execute critical security tests rather than only generating HTML reports.
8. Attach policy IDs to the matrix and fill in test evidence. If a newly added rule lacks deny tests, call it out explicitly as a **coverage gap** rather than inflating confidence from JaCoCo percentages.

**Completion criteria:** You can explain why 100% code coverage still does not prove full security policy coverage, translate requirements into an allow/deny matrix, write HTTP tests exercising the right security layers, and configure CI gates that catch regressions. Any final claim must always stay scoped to **the rules and boundaries actually tested**, never declaring "an absolutely safe application" based on a single metric.

## References

- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): `SecurityFilterChain`, `requestMatchers`, and fallback authorization.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`, `@PreAuthorize`, and Spring AOP.
- [Spring Security — Testing with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html): `@WithMockUser` and request post-processors.
- [Spring Security — Reactive WebTestClient Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): `springSecurity()` and WebFlux security tests.
- [Spring Security — Reactive OAuth2 Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html): `mockJwt()`, `mockOidcLogin()`, and simulation boundaries.
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): full-context/slice tests, RANDOM_PORT, and HTTP test execution.
- [JaCoCo — Coverage Counters](https://www.jacoco.org/jacoco/trunk/doc/counters.html): meaning of instruction, line, branch, and coverage counters.
- [Gradle JaCoCo Plugin](https://docs.gradle.org/current/userguide/jacoco_plugin.html): report and coverage verification tasks.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): permission checks, deny-by-default, and least privilege.
