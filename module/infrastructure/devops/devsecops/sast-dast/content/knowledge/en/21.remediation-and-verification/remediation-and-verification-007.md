# Adding Regression Tests to Reproduce Flaws and Prove Remediation

## 1. Why "Code Fixed" Does Not Mean "Vulnerability Remediated"

An SAST scan with **Semgrep** or **CodeQL** may flag a suspicious code path. Dynamic testing with **OWASP ZAP** or an API client may confirm a user can read unauthorized data, a response leaks a stack trace, or an app handles data unsafely. After a developer edits a snippet, the tool no longer reports an error on the old line. Can the finding be closed?

**Not necessarily.** At least four possibilities exist: the change was not deployed; the tool lost coverage; the old code was rewritten into another form while dangerous behavior persists; or the fix broke legitimate functionality too. To prove a fix, you need **security regression tests** demonstrating exact required behavior and exact prevented behavior on the corresponding build, backed by postcondition evidence.

This lesson belongs to the **Remediation and Verification** chapter of the `DEVSECOPS_SAST_DAST` module, where learners distinguish **SAST** (reading code, config, data flows) from **DAST** (observing running applications), practice verifying findings, classify false positives, and integrate Semgrep, CodeQL, and ZAP into **CI/CD**.

### Learning Objectives

After this lesson, you can:

1. Turn a verified finding into a **test case with fixtures, reproduction steps, expected results, and a security oracle**.
2. Prove a test **fails on the vulnerable version** and **passes on the fixed version** without relying solely on a scanner notice.
3. Choose the right layer—unit, service, repository, HTTP integration, browser, or DAST—to verify a remediation.
4. Write Java/Spring tests for **BOLA/IDOR**, SQL inputs, output encoding, config/secrets, and asynchronous jobs.
5. Add positive/negative tests, data postconditions, and alternate-path tests to avoid fake or overly broad fixes.
6. Combine Semgrep, CodeQL, and ZAP to confirm root causes and runtime behavior.
7. Integrate regression tests into CI/CD, separate scan errors from security failures, manage flaky tests, and retain retest evidence.
8. Define finding closure criteria and how to handle reappearing vulnerabilities.

## 2. What Is a Security Regression Test?

A **security regression test** is a repeatable check designed to detect if behavior violating a security policy **reappears** after a fix or system change. It is not merely re-running the old test suite.

| Concept | Question answered | Example |
| --- | --- | --- |
| **Reproduction test** | On the vulnerable build, can we reproduce the issue safely? | Student A reads B's submission |
| **Fix verification** | After fixing, do the same conditions still allow unauthorized behavior? | A is denied when requesting B's submission |
| **Positive regression** | Does authorized functionality still work? | B can still read their own submission |
| **Negative regression** | Is unauthorized behavior / unsafe input prevented? | A cannot edit B's submission |
| **Postcondition verification** | Did the system genuinely avoid unintended side effects? | B's record stays unchanged; no event emitted |
| **Deployment verification** | Has the fix reached the target runtime environment and taken effect? | New build/digest tested on staging |
| **Continuous regression** | When code/config changes later, is the old flaw caught early? | CI re-runs AUTH-02 on every related PR |

**A bug report, a PR, a scanner rule, and an automated test are four distinct artifacts.** They link together without substituting for one another.

### 2.1. Policy-Based Security Regression Testing

Given a subject `s`, action `a`, resource `r`, and context `c`, suppose policy yields:

\[
\mathrm{Policy}(s,a,r,c)\in\{\mathrm{allow},\mathrm{deny}\}
\]

A valid test does not ask only whether an API returns `200` or `403`; it proves that **the enforced decision and final state** match the system owner's approved policy.

If policy states students may read only their own submissions, tests must seed **two students and two differently owned resources**, verifying same-owner `allow` and cross-owner `deny`. A test unaware of fixture ownership lacks grounds to call a `404` "BOLA fixed."

### 2.2. Criteria to Qualify as Evidence

A valuable regression test specifies:

- **Targeted flaw:** finding ID, CWE, or violated policy description.
- **Software version:** commit, image digest, module, deployment, and configuration.
- **Fixtures and preconditions:** test accounts, permissions, tenant, object owner, database state.
- **Action:** method, endpoint, payload/input location, user flow.
- **Expected outcome:** status/body, permissions, state, and side effects.
- **Before/after evidence:** test red on vulnerable build, green on fixed build, with matching scope.
- **Uncovered scope:** other endpoints, roles, workers, browsers, or environment versions.

For many flaw classes, **a single assertion line is insufficient**. Test outcomes must prove policy enforcement, not merely endpoint liveness.

## 3. The RED → GREEN → VERIFY → RETAIN Workflow

### 3.1. Processing Diagram

```mermaid
flowchart TD
    A["Finding from SAST / DAST / manual"] --> B{"Verified and scoped?"}
    B -->|"No"| C["Triage, gather evidence<br/>do not mark fixed"]
    B -->|"Yes"| D["Select fixtures + security invariant"]
    D --> E["Write reproduction test<br/>run on vulnerable build"]
    E --> F{"Test FAILS for exact flaw?"}
    F -->|"No"| G["Fix test/fixture/checkpoint"]
    G --> E
    F -->|"Yes"| H["Fix root cause in code/config"]
    H --> I["Re-run positive + negative<br/>and check postconditions"]
    I --> J{"Test PASSES on fixed build?"}
    J -->|"No"| H
    J -->|"Yes"| K["Integration / DAST retest<br/>exact build and deploy path"]
    K --> L{"Sufficient evidence & coverage?"}
    L -->|"No"| M["Add tests / record coverage gap"]
    M --> K
    L -->|"Yes"| N["Merge regression into CI<br/>close finding with sign-off"]
```

At the test-driven development level this mirrors **red–green–refactor**, yet security vulnerabilities require two additional steps: **VERIFY** on the real deployment path and **RETAIN** tests in future regression suites. A rule no longer firing is not itself VERIFY evidence.

### 3.2. The RED Step Must Fail for the *Right Reason*

Suppose test `studentCannotReadOthersSubmission` expects status `404`. The test can falsely "pass" on the vulnerable build if:

- The route does not exist and the framework always returns `404`.
- Unauthenticated or broken security context returns a login page while assertions are too loose.
- Object B's ID was never seeded, so `404` happens because the object does not exist.
- A gateway/WAF blocked the request before real code executed.
- The test accidentally ran against the fixed build instead of the vulnerable build.
- The endpoint returned `404` after already mutating the DB or emitting an unauthorized event.

**Include a positive control case** proving the endpoint and fixtures work, and inspect why the test turned red: on the vulnerable build, A actually accesses B's data against policy or triggers side effects. When switching to the fixed build, the same suite confirms A is blocked while B still succeeds.

### 3.3. When You Cannot Re-Run the Vulnerable Version

Never redeploy a critical vulnerability to a public environment merely to produce a red/green chart. Safer options:

1. Run the vulnerable commit in an **isolated container/branch** with synthetic fixtures and restricted networking.
2. Use a test harness mocking/stubbing sensitive components.
3. Rely on saved **sanitized** requests/responses verified by an authorized tester.
4. For vulnerabilities reported in production that cannot be replayed, record `RED_EVIDENCE=historical_verified` rather than claiming you re-ran tests on production.
5. Never reproduce actions that could expose real data, delete data, or cause outages.

**Honesty about evidence:** if RED cannot be directly executed, state "regression written from historically evidenced finding, not directly reproduced on baseline" and apply appropriate checks. Never tag `red_verified` based purely on code inference.

## 4. From Finding to Security Invariant and Test Oracle

### 4.1. State the Invariant Before Writing Test Code

A **security invariant** is a condition that must always hold under defined policy circumstances:

| Flaw type | Invariant to verify | Example oracle |
| --- | --- | --- |
| **BOLA/IDOR** | Unauthorized subject cannot read/modify object | No content leaked, record B unchanged |
| **BFLA** | Lower role cannot invoke admin functions | No state change, no privileged audit/event emitted |
| **SQL injection** | Input is treated strictly as values, never altering query syntax | Valid/invalid results stay scoped within policy |
| **XSS** | Untrusted data never executes as code in browsers | Characters escaped or DOM uses safe text APIs |
| **CSRF** | State-changing requests rejected if anti-CSRF proof per architecture is missing | Forged invalid request rejected, valid session preserved |
| **Path traversal** | Client input cannot escape permitted file area | No files outside sandbox; server controls path names |
| **Secret leakage** | Credentials never appear in public responses/logs/artifacts | Redaction checks, scanners + revocation checks |
| **Verbose errors** | Error responses never expose stack traces, SQL, or internal paths | Minimalist error contract |
| **Async authorization** | Workers never publish results when permissions/state disallow | Terminal job accurate, file stays private |
| **Header misconfiguration** | Sensitive pages send and browsers enforce expected headers | HTTP headers + browser/frame tests |

Test outcomes must align with **the real application's policy**, rather than assuming every endpoint returns the same status code or blocks identical inputs.

### 4.2. Test Contract

Example specification:

```yaml
test_id: "AUTH-REG-002"
finding_id: "FINDING-EXAMPLE-1042"
security_property: "Student can only read own submission"
target:
  service: "learning-api-example"
  method: "GET"
  route: "/api/submissions/{id}"
precondition:
  actor: "student-A-test"
  target_owner: "student-B-test"
  tenant: "tenant-test-1"
  object_exists: true
expected:
  decision: "deny"
  http_status: 404   # Example policy: mask existence
  sensitive_data_disclosed: false
  data_modified: false
controls:
  - "Student B can read own submission"
  - "Student A can read own submission"
evidence:
  vulnerable_build: "commit-before-fix"
  fixed_build: "commit-after-fix"
  red: "test fails for unauthorized data disclosure"
  green: "test passes with positive controls"
```

This sample is illustrative; never put real resource IDs or tokens inside. For APIs returning `403` instead of `404`, update the oracle per contract and verify zero data disclosure. Standardizing test contracts lets future triage distinguish **policy failures** from **environment failures**.

### 4.3. Four Assertion Groups in a Good Test

1. **Precondition:** seeded resources and identities exist with right owner/tenant relationships and required state.
2. **Action:** request hits the intended route/handler rather than failing early due to test misconfiguration.
3. **Observation:** response/body/events obey policy.
4. **Postcondition:** persistent state, side effects, caches, notifications, and files match expectations.

For read-only actions, postcondition assertions may be simple; for privilege changes, financial mutations, uploads, or async jobs, omitting postconditions easily misses real bugs.

## 5. Choosing Test Layers: Close Enough to the Flaw Without Heavy Infrastructure Coupling

| Layer | Advantages | Limitations | When to use |
| --- | --- | --- | --- |
| **Unit test** | Fast, easy control of clocks/dependencies | Can mock away security filters or real queries | Policy decisions, validators, sanitizers |
| **Repository/DB integration** | Verifies query binding/tenant filters and transactions | May not cover HTTP authn/authz | SQLi, scoped lookups, state consistency |
| **Service integration** | Checks authorization and postconditions | May skip HTTP security config/serialization | BOLA, business logic, queue dispatch |
| **Spring MockMvc** | Checks routes, security filters, status/body | Skips reverse proxies/CDNs; mock principals differ from real JWTs | Fast HTTP regressions in CI |
| **End-to-end API** | Checks real deployment and test identities | Slower; needs seeded data/state and stable environment | Fix verification in staging |
| **Browser test** | Observes DOM, cookies, CSP, and sessions | Bound by browser/fixtures and timing | XSS, clickjacking, client-side logic |
| **SAST rule regression** | Catches recurrence of code patterns/paths | Does not prove runtime exploitability | Semgrep/CodeQL queries, config anti-patterns |
| **DAST/ZAP retest** | Sees HTTP effects on deployed build | Misses workers/roles/logic without targeted scenarios | Runtime confirmation and drift detection |

**Combine layers instead of relying on one:** unit tests can prove `canView(actor, resource)` is right without ensuring the Controller calls it. MockMvc proves an endpoint rejects A without ensuring production gateways preserve auth headers or workers honor tenants. Include integration/E2E across critical trust boundaries.

### 5.1. Shape of a Minimal "Regression Pack"

```text
Confirmed finding
  |
  +-- Unit/policy test       : allow/deny conditions
  +-- Repository test       : query scoped by ID + owner/tenant
  +-- HTTP integration test : role + route + status + response
  +-- Postcondition check   : DB/events/files uncorrupted
  +-- SAST rule/regression  : unsafe source-to-sink eliminated
  +-- Runtime DAST retest   : exact deployment, exact fixtures
  +-- CI evidence           : build, test results, scope, owner
```

Not every finding requires all seven items. For instance, missing CDN HTTP headers need HTTP edge tests more than Repository tests; BOLA in background jobs needs broker/worker integration tests more than browser tests.

## 6. Example 1 – BOLA/IDOR in Java/Spring: From Flaw to Red Test

### 6.1. Policy and Sample Data

Assume a submissions service with:

- `studentA` and `studentB`: two distinct students in the same test tenant.
- `submissionAId`: submission owned by studentA.
- `submissionBId`: submission owned by studentB.
- Endpoint `GET /api/submissions/{id}`: owner may view; others may not.
- Endpoint `PATCH /api/submissions/{id}`: only owner may edit while in `DRAFT` state.

This is an **assumed policy**. If teachers/study groups may view on behalf of students, add tests for those relationships; do not use this example to blindly block teachers.

### 6.2. Code With Risk

```java
@RestController
@RequestMapping("/api/submissions")
class SubmissionController {
    private final SubmissionService service;

    SubmissionController(SubmissionService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    SubmissionDto get(@PathVariable Long id) {
        return service.getById(id);
    }
}

@Service
class SubmissionService {
    private final SubmissionRepository repository;

    SubmissionService(SubmissionRepository repository) {
        this.repository = repository;
    }

    SubmissionDto getById(Long id) {
        Submission submission = repository.findById(id)
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND));
        return SubmissionDto.from(submission);
    }
}
```

If HTTP security checks only **is logged in**, `findById(id)` does not bind the **client-supplied ID** to the subject. Still, inspecting a single snippet is insufficient to prove BOLA if authorization exists at another layer. Tests must verify policy **on the target build**.

### 6.3. Red Test With Positive Control Case

Spring Boot + Spring Security Test + MockMvc example. Variables `submissionAId` and `submissionBId` are seeded beforehand by test setup with verified owners; imports and boilerplate omitted to focus on the checks:

```java
@SpringBootTest
@AutoConfigureMockMvc
class SubmissionAuthorizationRegressionTest {
    @Autowired MockMvc mockMvc;
    @Autowired SubmissionRepository submissions;

    Long submissionAId;
    Long submissionBId;

    @BeforeEach
    void seedFixtures() {
        // Fixtures in isolated test DB; cleaned up after each test.
        submissionAId = createDraftSubmission("studentA");
        submissionBId = createDraftSubmission("studentB");

        assertThat(submissions.findById(submissionBId))
            .get().extracting(Submission::getOwnerUsername)
            .isEqualTo("studentB");
    }

    @Test
    @WithMockUser(username = "studentB", roles = "STUDENT")
    void ownerCanReadOwnSubmission() throws Exception {
        mockMvc.perform(get("/api/submissions/{id}", submissionBId))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value(submissionBId));
    }

    @Test
    @WithMockUser(username = "studentA", roles = "STUDENT")
    void otherStudentCannotReadSubmission() throws Exception {
        mockMvc.perform(get("/api/submissions/{id}", submissionBId))
            .andExpect(status().isNotFound());
    }
}
```

**Readability assumptions:** `createDraftSubmission` is a project-supplied test fixture helper; the entity has an `ownerUsername` field; the route policy returns `404` to unauthorized callers. The snippet omits imports, DB cleanup, and project security configs, so adapt when implementing.

To prove RED:

1. Run tests on the vulnerable commit with fixture B present.
2. `ownerCanReadOwnSubmission` must **PASS**, proving the endpoint and fixtures work.
3. `otherStudentCannotReadSubmission` must **FAIL because it actually returns `200` or B's data**, not due to DB connection failures.
4. Record commit, test name, expected/actual, and **student-data-redacted** evidence.

### 6.4. Fixing via Subject-Scoped Query

Under a "student views only their own submission" policy, the design can be:

```java
interface SubmissionRepository
        extends JpaRepository<Submission, Long> {
    Optional<Submission> findByIdAndOwnerUsername(
        Long id, String ownerUsername
    );
}

@Service
class SubmissionService {
    private final SubmissionRepository repository;

    SubmissionService(SubmissionRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    SubmissionDto getForOwner(Long id, String authenticatedUsername) {
        Submission submission = repository
            .findByIdAndOwnerUsername(id, authenticatedUsername)
            .orElseThrow(() ->
                new ResponseStatusException(HttpStatus.NOT_FOUND));
        return SubmissionDto.from(submission);
    }
}

@GetMapping("/{id}")
SubmissionDto get(@PathVariable Long id, Authentication auth) {
    return service.getForOwner(id, auth.getName());
}
```

**Never take `authenticatedUsername` from query parameters/bodies.** It must come from Spring Security's verified `Authentication`. In multi-tenant systems, include tenant predicates per policy; for teachers, apply separate policies by course/class relationship. Across systems with multiple entry points (export, bulk, download), enforce the same permission boundaries there too.

### 6.5. Green Tests Are Not Just "A Receives 404"

On the fixed build:

- Student A views B's submission → `403`/`404` per contract, **zero B content seen**.
- Student B views B's submission → `200` with accurate data.
- Student A views A's submission → `200`.
- Unauthenticated guest → rejected by authentication mechanism, **distinct** from object authorization.
- Teacher G1/G2 → tested against class/tenant relationships if supported.
- List/export/bulk/file-download APIs → zero out-of-scope data leakage.

A patch changing `findById` to "always return 404" passes negative tests yet **fails positive tests**. A patch merely hiding JSON fields loses display data while still allowing unauthorized service reads/writes; add postcondition or query assertions.

### 6.6. Unauthorized Update: Checking DB After Request

```java
@Test
@WithMockUser(username = "studentA", roles = "STUDENT")
void cannotModifyStudentBSubmission() throws Exception {
    String before = submissions.findById(submissionBId)
        .orElseThrow().getTitle();

    mockMvc.perform(patch("/api/submissions/{id}", submissionBId)
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"title\":\"Unauthorized change\"}"))
        .andExpect(status().isNotFound());

    String after = submissions.findById(submissionBId)
        .orElseThrow().getTitle();
    assertThat(after).isEqualTo(before);
}
```

`with(csrf())` applies to Spring Security tests when state-changing requests use CSRF protection. For stateless bearer-token APIs, configure the corresponding security test setup. This test assumes a PATCH controller and `404` denial policy. When tests run inside auto-rolling-back transactions or cached persistence contexts, ensure postcondition assertions read **flushed/committed state or appropriate observers**, not a stale in-memory Java object.

**Key point:** write authorization bugs can occur even when Controllers return denial statuses, if the Service emitted events or saved changes before checking permissions. For side-effecting features, verify queues/audits/emails per policy as well.

## 7. Example 2 – SQL Injection: Verify Query Semantics, Not Just Rules

### 7.1. Insecure Code

```java
// Intentionally insecure example; never use in production.
List<Report> searchReports(String title) {
    String sql = "SELECT * FROM reports WHERE title = '" + title + "'";
    return jdbcTemplate.query(sql, reportRowMapper);
}
```

Here `title` enters SQL structure directly. CodeQL can trace source→sink given matching queries/models; Semgrep can flag concatenation patterns. Yet to verify the fix, tests must check **query results and data boundaries**, not just that warnings disappeared.

### 7.2. Security Oracle and Fixtures

Create an isolated test database with records:

| ID | title | owner |
| --- | --- | --- |
| 101 | `Algebra` | `studentA` |
| 102 | `O'Reilly Notes` | `studentB` |
| 103 | `Geometry` | `studentB` |

Assume the API searches for **exact title match** and requires filtering by the authenticated user's owner. Choose an input containing a **business-valid single quote** so the test does not rely on destructive payloads:

```text
title = "O'Reilly Notes"
```

**Expected:** query treats the entire string as a value, throws no SQL syntax errors, accesses no unauthorized records, and preserves query shape. Owner/tenant tests must stay independent of SQL parameter binding tests; a prepared statement missing an owner filter still suffers from BOLA.

### 7.3. Fixing via Parameter Binding

```java
List<Report> searchReports(
        String authenticatedOwner,
        String title) {
    String sql = """
        SELECT id, title, owner
        FROM reports
        WHERE owner = ? AND title = ?
        """;
    return jdbcTemplate.query(
        sql,
        reportRowMapper,
        authenticatedOwner,
        title
    );
}
```

Values are bound via parameters instead of string concatenation. `authenticatedOwner` must come from a trusted security context; never accept client-supplied owner for authorization. If the app lets users pick **column names/ORDER BY**, `?` placeholders cannot bind SQL identifiers; allowlist permitted identifiers/sort options and construct fixed query structures.

### 7.4. Repository/Service Regression Test

```java
@Test
void quotedTitleIsTreatedAsDataAndOwnerScopeIsPreserved() {
    // Fixture: title O'Reilly Notes belongs to studentB.
    List<Report> forB =
        reports.searchReports("studentB", "O'Reilly Notes");
    List<Report> forA =
        reports.searchReports("studentA", "O'Reilly Notes");

    assertThat(forB).extracting(Report::getId)
        .containsExactly(102L);
    assertThat(forA).isEmpty();
}
```

If tests assert only "does not throw exception," a broken fix returning empty lists for all queries could pass while destroying functionality. Combine positive cases finding exact records with negative cases preventing unauthorized access.

When testing unusual structural inputs, use only **harmless sample values on synthetic databases**; never ask learners to run payloads capable of deleting data or controlling real systems. For SQL injection already confirmed on the vulnerable build, retain red evidence in isolated tests; prioritize parameter binding and code review over building tests around a single payload.

### 7.5. Why Clean SAST Is Insufficient

A "rule-evading" edit moving SQL concatenation into a helper can make the initial warning disappear while leaving injection intact. Repository integration tests verify **query semantics**, while CodeQL/Semgrep inspect source→sink paths and remaining sinks. Never disable rules repo-wide just because one test turned green.

## 8. Example 3 – XSS and Output Encoding: Test Both DOM and Functionality

### 8.1. Sample Client-Side Flaw

```javascript
// Intentionally flawed: turns user content into HTML.
const title = response.title;
document.querySelector("#submissionTitle").innerHTML = title;
```

If `title` originates from another user or untrusted external API, `innerHTML` can introduce **DOM-based XSS** in specific contexts. SAST scanners can flag this sink, yet verdicts require inspecting source/sanitization and real rendering.

### 8.2. Fixing with the Right DOM API

```javascript
// When title is plain text, textContent does not interpret it as HTML.
const title = response.title;
document.querySelector("#submissionTitle").textContent = title;
```

If a feature genuinely permits **rich text**, use a trusted HTML sanitizer tailored to allowed markup alongside dedicated policy; you cannot blindly replace everything with `textContent` without checking functional requirements. CSP is an added defense layer, **never replacing output encoding/safe DOM APIs**.

### 8.3. Testing Without Executing Dangerous Code

Use a harmless sample string containing HTML characters:

```text
title = "<strong>Algebra</strong> & Notes"
```

**Expected if title is plain text:** the UI displays literal `<strong>` and `</strong>` characters without creating a `strong` element inside the title container. Browser-level pseudocode example:

```javascript
// Browser test pseudocode with synthetic fixture, no malicious payload needed.
await page.goto(stagingTestUrl);
await page.waitForSelector("#submissionTitle");

const title = page.locator("#submissionTitle");
await expect(title).toHaveText("<strong>Algebra</strong> & Notes");
await expect(title.locator("strong")).toHaveCount(0);
```

This skeleton depends on the project's Playwright/browser runner, with `stagingTestUrl` and fixtures configured separately. It verifies **markup is not parsed**, a valuable property in XSS prevention, yet **does not cover all XSS contexts** (scripts in attributes, URLs, templates, rich text, SVG). Add tests matching actual data contexts; never extrapolate from one check that the entire app has zero XSS.

### 8.4. Positive Tests Matter

If users are permitted to enter `O'Reilly & Algebra`, the title must render accurately without losing quotes, HTML entities, or Unicode characters. A patch "stripping all special characters" might quiet a scanner signal while corrupting legitimate data. Tests must verify **both safety and functional correctness**.

## 9. Example 4 – Preventing Stack Trace / Secret Leaks After Config Fixes

### 9.1. Scenario

ZAP finds a 500 error page exposing `trace` and Java package names. Spring Boot configuration may set:

```yaml
server:
  error:
    include-stacktrace: never
    include-message: never
    include-exception: false
    include-binding-errors: never
```

This provides **defensive configuration** for the default error renderer across supported Spring Boot versions; however, custom `@ControllerAdvice` or gateways can still return sensitive data. Seeing YAML changed does not prove final responses are safe.

### 9.2. HTTP Response Contract Test

```java
@Test
void unexpectedErrorDoesNotReturnInternalTrace() throws Exception {
    // Error route/fixture exists strictly inside test context.
    mockMvc.perform(get("/test-only/controlled-error"))
        .andExpect(status().isInternalServerError())
        .andExpect(jsonPath("$.code").value("INTERNAL_ERROR"))
        .andExpect(jsonPath("$.trace").doesNotExist())
        .andExpect(jsonPath("$.exception").doesNotExist())
        .andExpect(jsonPath("$.requestId").isNotEmpty());
}
```

Never create **public production error endpoints** solely for testing; use test fixtures, ControllerAdvice unit tests, or protected mechanisms. Add API contract tests for 400/403/404 and **proxy-generated 502/503** pages on affected routes.

### 9.3. Secret Exposure Requires Broader Action Than Code Fixes

If an active token is found in responses or repositories:

1. **Revoke/rotate the credential** and check for abnormal usage per incident procedures.
2. Fix the leak source, scrubbing from responses/logs/artifacts—not just deleting from one commit.
3. Add a `secret never appears in public response` test using a **synthetic canary value** in fixtures.
4. Run secret scanning across in-scope code and artifacts; audit sanitizers/masking.
5. Verify the old credential is truly revoked using authorized methods, and address exposed history per procedure.

**Never embed real secrets in regression tests, CI logs, or tickets.** Test canary strings generated for test environments must hold zero production permissions.

### 9.4. Do Not Search Only for One Fixed String

An assertion like `response does not contain "Exception"` risks false positives against business messages or false negatives when traces change labels. Use **allowlisted error schemas, expected structures, and tests for secret fields**; retain raw responses under restricted access when investigating without distributing them.

## 10. Example 5 – CSRF, Authentication, and Authorization Must Stay Separate

### 10.1. The Same 403 Status Can Have Two Causes

Suppose `POST /api/grades/publish` is a sensitive action:

- Spring Security can return `403` because of a **missing CSRF token** in cookie sessions.
- The service can return `403` because the user **lacks grade-publishing permission**.

If a "student cannot publish" test omits CSRF, it can pass even when service authorization **is broken**. This is a classic **false-green** negative test.

### 10.2. Separate the Tests

```java
@Test
@WithMockUser(username = "teacherG1", roles = "TEACHER")
void csrfProtectionRejectsRequestWithoutToken() throws Exception {
    mockMvc.perform(post("/api/grades/publish")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"courseId\":\"C7\"}"))
        .andExpect(status().isForbidden());
}

@Test
@WithMockUser(username = "studentA", roles = "STUDENT")
void studentCannotPublishEvenWithValidCsrfToken() throws Exception {
    mockMvc.perform(post("/api/grades/publish")
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"courseId\":\"C7\"}"))
        .andExpect(status().isForbidden());
}
```

This assumes cookie-session + CSRF and a policy allowing only assigned Teachers to publish grades. Add a **positive test** proving Teacher G1 assigned to C7 succeeds with valid CSRF, plus a negative test where Teacher G2 (unassigned to C7 despite having TEACHER role) is denied. If the API uses stateless bearer tokens or a non-CSRF design, adjust CSRF tests to the actual defense; **never arbitrarily disable CSRF just to pass tests**.

### 10.3. Mocking Identity ≠ Real E2E Tokens

`@WithMockUser` helps test MockMvc policies yet **does not verify** JWT signatures, audiences, issuers, expirations, or gateway forwarding. Add integration auth tests using test tokens issued by a test identity provider (or equivalent contract tests) within authorized scope. Distinguish:

| Test layer | Proves | Does not prove alone |
| --- | --- | --- |
| `@WithMockUser` | Authorization logic when security context holds principal | Real token validation at gateway/IdP |
| Spring Security filter test | App filter/CSRF/session configuration | CDN/edge config and real IdP |
| E2E staging | Authn/authz flow across deployment | Every role, tenant, timeout, and cache is safe |

For BOLA findings, keep **object authorization tests** independent from token tests so authentication errors are never mistaken for "BOLA blocked."

## 11. Example 6 – Uploads, Queues, and Async Processing: Verify Postconditions

Endpoint `POST /api/uploads` returns `202 Accepted` after quarantining a file and enqueueing a job. A worker later scans content, produces an artifact, and updates status. A fix might update the Controller to reject bad file types while **the real bug** persists in the worker still publishing artifacts when scans return `REJECTED` or when old events are redelivered.

### 11.1. Lifecycle Invariants

```mermaid
stateDiagram-v2
    [*] --> STAGED: File received into quarantine
    STAGED --> QUEUED: Job created
    QUEUED --> SCANNING: Worker claims job
    SCANNING --> PROCESSING: File policy passed
    SCANNING --> REJECTED: File policy failed
    PROCESSING --> COMPLETED: Artifact stored safely
    PROCESSING --> FAILED: Processing failed
    QUEUED --> CANCEL_REQUESTED: Owner requests cancel
    PROCESSING --> CANCEL_REQUESTED: If cancel supported
    CANCEL_REQUESTED --> CANCELED: Cancel takes effect
    COMPLETED --> [*]
    REJECTED --> [*]
    FAILED --> [*]
    CANCELED --> [*]
```

Invariants to test:

1. Files in `STAGED/QUEUED/SCANNING` **cannot be downloaded publicly**.
2. `REJECTED` verdicts cannot transition to `COMPLETED` due to late callbacks.
3. `CANCELED` jobs cannot resurrect via stale event retries.
4. Two workers claiming the same job never emit duplicate logical results or duplicate notifications against policy.
5. User A cannot view/cancel/download B's job (BOLA across status, cancel, download).
6. `COMPLETED` is written only after durable results meet publication criteria.

This model is illustrative; **partial-processing cancel rules**, retry policies, and permission-evaluation timing must be defined by the application owner.

### 11.2. Fake Scanner Test: Rejection Path

```text
Given:
  job J belongs to studentA, state SCANNING
  object version V exists in private test storage
  scanner stub returns REJECTED for V

When:
  worker.handle(jobId=J, objectVersion=V)

Then:
  state(J) == REJECTED
  no public/signed download URL is issued
  no published artifact exists
  no "upload complete" notification was emitted
  original object remains private or is cleaned per policy
```

**RED test:** on the vulnerable build, the scanner returns `REJECTED` yet the worker updates `COMPLETED` or issues usable signed URLs. **GREEN test:** on the fixed build, status and real artifacts satisfy all invariants.

Testing only `status() == REJECTED` without checking artifact downloadability can miss **publish-before-scan**, because download paths might bypass the state gate.

### 11.3. Duplicate Delivery and Cancel Race

```text
Given job J in SCANNING and valid event E(job=J):
  call worker.handle(E) twice
  assert logical result count == 1
  assert state transition is valid
  assert emitted completion events respect deduplication policy

Given job J already CANCELED:
  deliver a delayed "scan passed" event
  assert state(J) remains CANCELED
  assert no public artifact is created
```

For stability, use a test broker or Testcontainers per project, **fixed fixture event IDs**, unique constraints, conditional updates, and fake clocks. Never rely on `Thread.sleep(10000)` hoping queues drain in time. If async tests must wait, use bounded polling with **deadlines and finite backoff**, logging timeout reasons to distinguish logic flaws from infrastructure issues.

### 11.4. Avoid "Fixing" by Breaking Features

If a patch stops all workers so no dangerous files get published, negative tests turn green while uploads stop working. Pair with positive tests using **valid, harmless files** reaching `COMPLETED` and downloadable only by their owner, while invalid files remain un-downloadable.

## 12. SAST Regression with Semgrep: Test Rules, Not Just Alert Counts

### 12.1. Review Rules vs. High-Confidence Security Rules

Example simple Semgrep rule to **locate review candidates**:

```yaml
rules:
  - id: spring-repository-findbyid-authz-review
    languages: [java]
    severity: INFO
    message: >-
      Review object-level authorization for resources loaded by ID.
    pattern: $REPO.findById($ID)
```

Matching `findById` does not mean every call is BOLA: permissions may be checked earlier in the Service, resources may be public, or code may be test-only. Conversely, risky paths may use native SQL, helpers, or `getReferenceById`, which this rule misses. **Do not gate releases by treating every `findById` match as a confirmed finding.**

For every custom rule, keep two regression sets:

- **Positive rule tests:** snippets truly exhibiting the pattern the rule aims to catch.
- **Negative rule tests:** valid or properly guarded snippets that must not false-match within the rule's semantic scope.

### 12.2. Semgrep Rule Testing Example

Once appropriate rules exist in a team-owned repository, write rule test fixtures:

```java
class RuleExamples {
    void unsafePattern(Repository repo, Long id) {
        // ruleid: spring-repository-findbyid-authz-review
        repo.findById(id);
    }

    void safePattern(Repository repo, Long id, String user) {
        // ok: spring-repository-findbyid-authz-review
        repo.findByIdAndOwnerUsername(id, user);
    }
}
```

`ruleid`/`ok` markers illustrate expected matches for a **pattern rule**. Method names are hypothetical and omit classes/interfaces/imports. The negative test above proves only **the rule does not match** `findByIdAndOwnerUsername`; it **does not prove** `user` comes from a trusted source or tenants are filtered properly.

Commands runnable in a real repo storing fixtures:

```bash
semgrep test --config rules/
semgrep scan --config rules/spring-authz-review.yml --json .
```

Verify exact syntax/flags against **your active Semgrep version**. This example **creates no external files during this documentation task**. Archive rule test outputs alongside rule/scan versions and fixtures.

### 12.3. What Does Rule Disappearance Mean After a Fix?

Three cases:

| Case | Valid conclusion | Next step |
| --- | --- | --- |
| Rule intact, unsafe code replaced by scoped query/passing tests | Stronger remediation signal | Retest behavior and other paths |
| Rule stopped matching because code moved into a helper | Does not prove flaw is gone | Trace source→sink and run semantic regressions |
| Rule did not run due to config/runner failure | Zero scan data | Fix runner/coverage before gating |

**The greatest value of security tests is verifying invariant behavior**, not rewriting code to dodge pattern matches.

## 13. CodeQL Regression: Preserve Exact Query, Database, and Code Path

CodeQL analyzes data flows using databases and query packs/suites. When CodeQL finds SQL injection or risky dataflows, regressions must track:

1. **Query identity:** query ID, pack/suite, and executed version.
2. **Database identity:** repo, language, build command/module coverage, and commit.
3. **Finding identity:** stable source, sink, path, or code location.
4. **Root-cause fix:** parameter binding, authorization, or validation—not renaming methods.
5. **Query tests if custom:** fixtures with expected results and positive/negative cases.
6. **Behavioral regression:** unit/integration/HTTP tests proving meaningful behavior.

### 13.1. SARIF and Fingerprint Notes

CodeQL typically outputs SARIF or feeds code-scanning platforms. Refactoring shifts line numbers, so **never treat an absent finding at an old line number as fixed**. Compare rule IDs, source→sinks, commits/builds, and execution paths; if code changes prevent a query from modeling a new framework, log a `coverage gap`.

### 13.2. Example Verification Chain on a Configured Project

```text
CodeQL baseline:
  Finding F: HTTP-controlled value --> string-built SQL sink
  build: vulnerable-commit

Remediation:
  replace string-built SQL with bind variables
  update repository test and HTTP regression test

CodeQL after fix:
  same relevant query/suite and module scope
  F no longer appears at the vulnerable sink
  scanner exit / database build status = healthy

Runtime check:
  test with quoted title preserves exact-match semantics
  owner/tenant filters still work
  application build is the version actually deployed
```

When maintaining **custom CodeQL queries**, use the query test infrastructure (e.g., `codeql test run` on prepared repo test directories). Never claim standard CodeQL queries catch every custom BOLA flaw. **Clean CodeQL + green behavioral regressions** is far stronger evidence than either alone.

### 13.3. SAST Limits in Fix Verification

SAST cannot see headers injected by CDNs, real object-storage IAM permissions, unbuilt runtime environments, or multi-step DAST behaviors. Pair findings involving those layers with configuration/deployment checks and matching integration tests.

## 14. DAST Regression with OWASP ZAP and API Tests

### 14.1. DAST Is Not "Re-Scan Any Arbitrary URL"

To retest a finding with ZAP:

1. Confirm **target, scope, and build** match the fix.
2. Configure authentication/contexts for test accounts; check `/api/me` or equivalent marker to confirm valid sessions.
3. Set up **preconditions** (object owner, state, tenant, synthetic data).
4. Replay requests **confirmed on the vulnerable build** using staging-approved methods.
5. Verify responses **and postconditions** or approved test hooks.
6. Exercise positive cases and alternate entry points.
7. Run passive/baseline scans if needed; run active scans strictly within approved scope and impact-limit plans.
8. Save results, scanner/ruleset versions, authenticated coverage, and reasons if any case cannot be replayed.

Business logic flaws often require **multi-request/multi-account scenarios** that generic ZAP active scans do not synthesize automatically. DAST drives HTTP traffic, while testers supply policies and fixtures.

### 14.2. Dual-Identity BOLA Request Example

Allow check:

```http
GET /api/submissions/TEST-B-42 HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <student-B-test-token>
```

Expected: B can read B's exact record.

Deny check:

```http
GET /api/submissions/TEST-B-42 HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <student-A-test-token>
```

Expected: A is denied per contract without receiving B's data/metadata. `TEST-B-42` and tokens are **placeholders for test accounts/resources**, not production IDs. If both requests redirect to login, the retest is invalid: fix authentication/sessions first.

### 14.3. ZAP Baseline Is Strictly Supplementary

Against an authorized staging target, an example baseline/passive scan:

```bash
zap-baseline.py \
  -t https://staging.learning.example.test \
  -J zap-baseline-report.json
```

This illustrates ZAP packaged with `zap-baseline.py`; actual execution requires a runner, target configuration, permissions, and network routing. Baseline/passive scans **do not log in and test BOLA** without configured contexts/automation; they cannot replace dual-identity API regression scripts.

For XSS/CSRF/SQLi, active scans can assist on staging while still requiring side-effect controls and finding validation. **Never run arbitrary ZAP active scans on production**, especially upload, payment, delete, email, or admin endpoints.

### 14.4. Retest Suites Must Document Justified Differences

| Comparison point | Before fix | After fix | Evidence |
| --- | --- | --- | --- |
| Build | Vulnerable commit | Fixed commit/image | CI artifact/deployment |
| User | Student A | Student A | Authenticated context |
| Resource | B's submission | Same fixture B | Seed/owner metadata |
| Request | GET `/submissions/B` | Same request | Sanitized request |
| Response | `200` + unauthorized B data | `403`/`404`, no B data | Sanitized response |
| Control | B reads B | B still reads B | Positive test |
| Postcondition | N/A if read-only | No cache/log leaks elsewhere | Appropriate API/observability |
| Scanner | Alert with evidence | Scan completed, route covered | Coverage/report |

**Never conclude fixed** if environment, role, feature flag, endpoint, or object owner changed between runs. When exact payloads/responses cannot be replayed due to sensitive data, build equivalent synthetic fixtures and record comparison limits.

## 15. Turning a Manual Discovery into an Automated Regression Test

### 15.1. Conversion Steps

1. **Separate security hypothesis** from surface symptom: "Student A views B's report" vs. "GET returned 200."
2. **Minimize reproduction sample:** keep only needed roles, owners, and states; scrub real personal data.
3. **Lock expected policy:** obtain owner confirmation where permission exceptions exist.
4. **Pick test layer:** policy unit, MockMvc, repository, and E2E matching enforcement points.
5. **Assert preconditions:** prove B exists and does not belong to A.
6. **Safely reproduce RED:** record expected vs. actual, ruling out fixture/authn failures.
7. **Fix root cause:** avoid blocking just one ID or payload.
8. **Run GREEN + controls:** test negative, positive, postconditions, and alternate paths.
9. **Link IDs and ownership:** finding → test name → issue/PR → build → deployment → retest evidence.
10. **Retain in CI:** tests run automatically, guarding against skips and reporting clear failures.

### 15.2. Test Naming and Provenance Conventions

A helpful layout:

```text
tests/
  security/
    authz/
      SubmissionAuthorizationRegressionTest
    input/
      ReportSearchParameterBindingTest
    browser/
      SubmissionTitleEncodingTest
    workflow/
      UploadWorkerStateRegressionTest
```

These paths illustrate **project repository organization only**. In this documentation task, write only the assigned Markdown files without creating test directories or running builds.

Good test names:

- `FINDING_1042_student_cannot_read_other_students_submission`
- `FINDING_1051_quoted_report_title_is_bound_as_value`
- `FINDING_1060_rejected_upload_never_creates_download_url`

Names should express **invariants** and behavior, not merely "security bug fixed."

### 15.3. Distinguishing "Test Exists" from "Test Actively Protects"

A test sitting in the repo marked `@Disabled` or run only on developer laptops does not stop regressions. In CI, verify:

- Tests are discovered and executed; test counts do not silently drop.
- Tests use isolated fixtures without order dependencies or production data.
- Tests fail when the security invariant is broken.
- Runners hold right test dependencies/secrets without printing secrets.
- Failures are never masked by `|| true`, unconditional `continue-on-error`, or environment skips.
- Logs/artifacts distinguish logic failures from infrastructure failures.

If a flaky test requires temporary quarantine, assign an owner, expiration, rationale, and **an alternate verification control** for that risk.

## 16. Preventing False-Green Tests, Flakiness, and Overfitting

### 16.1. Test Anti-Patterns That Create False Confidence

| Bad test | Why wrong | How to improve |
| --- | --- | --- |
| `assert status != 200` for BOLA | 302 login, 404 missing route, 500 error all pass | Check authn, fixtures, contract status, and positive controls |
| `assert scanner findings == 0` | Scanner may have failed to run or lost coverage | Check execution health, scanned files/routes, policy assertions |
| `assert no "Exception" string` | Misses other leaks or blocks valid text | Error schema allowlist, public fields, and input/output tests |
| Testing only the exact bug payload | Code may block that string without fixing root cause | Property/invariant tests, parameter binding, alternate inputs |
| Testing only the detail API | List/export/bulk/workers may still be flawed | Inventory all entry points sharing the data |
| Testing only unauthorized users | Could pass by blocking everyone | Add positive tests for authorized users |
| Checking only response status | Side effects may already have happened | Inspect DB, events, caches, and files |
| Unit tests with mocked policy only | Real routes may skip the policy | Integration tests across SecurityFilterChain and endpoints |

### 16.2. Stabilizing Async and Time-Sensitive Tests

Flaky tests do more than annoy CI; teams learn to re-run until green and miss real security bugs. Mitigations:

1. Inject `Clock` rather than relying on wall-clock time for expiry/session/retry checks.
2. Seed data via isolated transactions/fixtures; clean up after every test.
3. Use bounded polling with state predicates and clear timeouts for workers—never arbitrary `sleep`.
4. Fake or isolate unstable external APIs; run real integrations at the appropriate layer.
5. Never depend on test ordering or random job IDs without capturing mappings.
6. For race conditions, use barriers/latches/test hooks to deterministically exercise contention points.
7. Collect masked logs and event timestamps to separate state-machine bugs from runner overload.

### 16.3. Purposeful Test Mutation

One way to verify test strength is **safely re-introducing a flaw variant in an isolated environment**:

- Temporarily drop an owner predicate on a disposable test branch.
- Temporarily swap parameter binding for an unsafe helper in a fixture.
- Temporarily let the worker publish before scanning in a stub.

The regression test must **catch the violation**. This resembles targeted *mutation testing* for security invariants. **Never mutate production branches or public targets**, never retain flawed code, and skip if prohibited by organizational policy. A test that passes on fixed code without turning red when the invariant breaks may lack protective power.

### 16.4. Never Alter Tests to Legitimize Bugs

When a fix fails, never:

- Change expected `403` to `200` just because the endpoint currently returns 200.
- Drop owner/tenant or sensitive-field assertions.
- Add `@Disabled`, skip, or suppress without review.
- Swap fixtures to nonexistent resources so the test passes.
- Run tests only against fakes lacking the vulnerable code path.

If business policy genuinely changed, **record the approved decision**, update the contract, and re-verify related flows rather than silently bending tests to fit bugs.

## 17. Regression Testing Across Different Boundaries

### 17.1. Suggested Matrix

| Finding | Minimum test | High-value additional tests |
| --- | --- | --- |
| BOLA on GET | A/B object-scoped MockMvc; positive/negative | Export/list, tenant, cache, staging API |
| BFLA on POST | Low role with valid credentials denied | Right role/object/state allowed; audit event |
| SQL injection | JDBC integration with special-character input | Source→sink SAST, real DB dialect, access scope |
| Stored XSS | Safe DOM output with text fixture | Template-context browser test, CSP defense |
| CSRF | State-changing request missing/bad token rejected per architecture | Valid request + side-effect check |
| Verbose stack trace | JSON error contract and 500 fixture | Proxy error pages, 404, upload/parser errors |
| Missing CSP framing | Header + browser iframe blocked | Allowed portal widget, nested frames, CDN |
| Secret leakage | Canary absent from responses/artifacts | Rotation/incident workflow for real secrets; access audits |
| Upload path traversal | Server-generated file key; sandbox test | Object store isolation, cleanup, file-type validation |
| Async workflow race | Concurrent state transitions + duplicate events | E2E worker/status/download, cancel/timeout |
| CVE in dependency | SCA/SBOM + remediated artifact version | Integration compatibility, runtime deploy verification |
| Insecure default config | Static config rule + effective runtime response | Env overrides, proxies, container image drift |

**Balance test time and scope against risk.** Not every finding needs full browser automation, yet any flaw causing user data leaks or unauthorized actions warrants behavioral regressions at affected boundaries.

### 17.2. Testing Across Permission Sets and States

For stateful authorization, a test case can be modeled as:

\[
T=(\mathrm{subject},\mathrm{action},\mathrm{object},\mathrm{state},
\mathrm{expected},\mathrm{postcondition})
\]

Example:

| Case | Subject | Action | Object/state | Expected |
| --- | --- | --- | --- | --- |
| AUTH-01 | Student A | GET | Submission A/DRAFT | Allow |
| AUTH-02 | Student A | GET | Submission B/DRAFT | Deny |
| AUTH-03 | Student A | PATCH | Submission B/DRAFT | Deny + no write |
| AUTH-04 | Student A | PATCH | Submission A/GRADED | Deny + no write |
| AUTH-05 | Teacher G1 | GRADE | Assigned course C7/SUBMITTED | Allow |
| AUTH-06 | Teacher G2 | GRADE | Unassigned course C7/SUBMITTED | Deny |
| AUTH-07 | Guest | GET | Private submission | Deny |
| AUTH-08 | Student A | EXPORT | Another class/tenant | Deny |

Do not count "8 tests exist" as sufficient if policy defines additional relationships/rights. Cover **policy decisions and trust boundaries**, not merely lines of code or request counts.

## 18. CI/CD Testing: Catching Regressions Without Masking Scan Failures

### 18.1. Stages Worth Separating

| Stage | Activity | Artifacts to retain |
| --- | --- | --- |
| **Pull request** | Unit/policy/repository/MockMvc regressions; Semgrep and CodeQL on source | Test results, SAST findings, commit |
| **Build/package** | DB/queue/storage integration tests if needed; package exact version | Artifact digest, test coverage |
| **Deploy staging** | Verify version, profile, config, auth context, and test fixtures | Deployment ID and environment status |
| **DAST / API retest** | ZAP/passive and verified HTTP scenarios | Sanitized responses, run ID, coverage |
| **Pre-release decision** | Security gate, risk acceptance, or further fix request | Owner, decision, rationale, and expiry |
| **Post-release / scheduled** | Approved-scope smoke/security regressions | Drift status, recurrence, incident signals |

Green PR regression tests do not prove production received the fix; passing staging does not prove every production replica or edge config matches. Tie evidence to **artifacts/builds** and verify rollout per release workflow.

### 18.2. GitHub Actions Example for Java Tests

```yaml
name: security-regression-example
on:
  pull_request:
  workflow_dispatch:

jobs:
  java-regression:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
      - name: Run application and security regression tests
        run: ./mvnw -B verify
```

**Illustrative CI workflow only:** projects need Maven Wrapper, matching JDK, and proper test config. Production workflows must pin action versions per organizational supply-chain policies, configure dependency/service containers for integration tests, and protect secrets. Maven's `verify` phase **does not automatically ensure** security tests were discovered/executed or SAST/DAST completed.

### 18.3. SAST and DAST Should Not Merge into a Contextless "Pass"

A thorough pipeline might emit structured fields:

```yaml
build:
  commit: "fixed-commit-example"
  artifact_digest: "sha256:example-not-a-real-hash"
unit_regression:
  status: "passed"
  tests_discovered: 120
  tests_executed: 120
security_cases:
  red_evidence: "historical_verified"
  fixed_build_result: "passed"
  negative_cases: 14
  positive_cases: 10
sast:
  semgrep_execution: "completed"
  codeql_execution: "completed"
  relevant_queries_covered: true
dast:
  execution: "completed"
  target: "staging"
  authenticated_context: "verified"
  vulnerable_route_retested: true
coverage:
  alternate_exports: "partial"
  async_workers: "not_applicable"
finding:
  id: "FINDING-EXAMPLE-1042"
  decision: "pending_verifier_signoff"
```

This is **synthetic sample data**, not a real run report. Case counts say little if preconditions were never checked. When `alternate_exports: partial`, review remaining risk scope before closing the finding; **never automatically mark the finding fully verified**.

### 18.4. Quality Gates Need Three Independent Dimensions

```mermaid
flowchart TD
    A["CI security checks"] --> B{"Tests/scanners executed fully?"}
    B -->|"No"| C["INCOMPLETE / TOOL ERROR<br/>do not report security PASS"]
    B -->|"Yes"| D{"Security regressions<br/>exercised exact scope?"}
    D -->|"No"| E["COVERAGE GAP<br/>add fixtures/tests"]
    D -->|"Yes"| F{"Invariant failure<br/>or confirmed finding?"}
    F -->|"Yes"| G["SECURITY FAIL<br/>fix and retest"]
    F -->|"No"| H["PASS within approved scope<br/>check deployment & sign-off"]
```

Never write CI logic where **a failing scanner command exits 0 and emits an empty pass report**. Track distinct dimensions:

- `execution = completed | partial | canceled | tool_error`.
- `coverage = sufficient | incomplete | blocked | unknown`.
- `security = pass_in_scope | confirmed_fail | needs_triage`.
- `closure = pending | verified | risk_accepted`.

Distinguish skipped tests, timed-out tests, or tests missing credentials from tests that ran and proved proper behavior.

## 19. Retest Evidence and Finding Closure Criteria

### 19.1. "Fixed", "Mitigated", and "Verified" Are Not Synonyms

| Status | Meaning | What is still missing |
| --- | --- | --- |
| `in_progress` | Remediation underway | No fixed artifact yet |
| `fixed_in_code` | Code/config changed on branch/PR | Deployment unverified |
| `mitigated` | Risk-reducing control active | Root cause may still exist |
| `deployed` | Patched artifact reached target environment | Behavior not yet retested |
| `verified` | Scoped tests/DAST/integration and postconditions passed | May await reviewer/sign-off |
| `closed` | Completed per policy with audit trail | Regression tests still retained |
| `risk_accepted` | Time-bound risk acceptance with approval | **Does not** mean fixed |

A BOLA fix may be deployed to staging yet not production. Never close a production finding solely on staging pass if closure criteria require production rollout; equally, never replay dangerous scenarios on production without permission. Use deployment evidence, safe smoke tests, and observability per policy.

### 19.2. Finding Closure Record

```yaml
finding_id: "FINDING-EXAMPLE-1042"
service: "learning-api-example"
environment: "staging"
security_property: "Only the owner can access a submission"
original_observation:
  build: "vulnerable-commit"
  confirmed_by: "authorized-api-test"
  evidence_ref: "redacted-red-evidence"
remediation:
  code_change: "owner-scoped repository lookup"
  pull_request: "internal-PR-reference"
  fixed_commit: "fixed-commit"
regression:
  test_names:
    - "ownerCanReadOwnSubmission"
    - "otherStudentCannotReadSubmission"
    - "cannotModifyStudentBSubmission"
  red_result: "verified_on_isolated_vulnerable_build"
  green_result: "passed_on_fixed_build"
  positive_controls: "passed"
  postconditions: "verified"
verification:
  deployed_build: "fixed-commit"
  dast_retest: "passed_in_scope"
  authenticated_context: "verified"
  coverage_gaps: []
  verifier: "appsec-reviewer"
  verified_at: "2026-12-07T14:00:00+07:00"
decision:
  status: "verified"
  exception: null
```

IDs and timestamps are illustrative. Never store real tokens or personal data inside shared metadata. Verifiers must inspect **real evidence** rather than rubber-stamping `verified=true` set by the patch author.

### 19.3. Signs a Finding Must Not Be Closed

- SAST rules stopped alerting while behavioral tests still fail.
- Scanner reports `0 alerts` while authentication is broken.
- Tests pass because seeded resources do not exist or features were disabled out of policy.
- Only one route was fixed while export/bulk/worker paths share the flaw.
- Fix is merged yet target deployment still runs the old build.
- Unauthorized users receive no data while side effects still occurred.
- Fix caused severe functional regressions without a policy-compliant resolution.
- No owner/verifier exists or evidence was redacted so heavily nothing can be re-checked.

When any of these appear, record `incomplete`, `needs_investigation`, or `reopen` per workflow. Never mark `false_positive` to dodge writing tests.

## 20. End-to-End Case Study: Fixing Gradebook BOLA and Proving Non-Recurrence

### 20.1. Context

A hypothetical learning platform exposes `GET /api/grades/{id}`. Students A and B have individual grades; only the owner, assigned instructor, or policy-authorized admin may view them. Manual testing with two **test-team-managed accounts** found:

```text
GET /api/grades/GRADE-B-TEST
Authenticated as studentA

Observed on vulnerable staging build:
  HTTP 200
  Body contains grade belonging to studentB

Expected:
  Deny, no grade data in response
```

This describes a hypothetical scenario, not real data. Verbatim IDs and grades need not appear in shared reports. The flaw may stem from the Service calling `findById` without owner/tenant filters.

### 20.2. Execution Plan

| Step | Action | Evidence |
| --- | --- | --- |
| **1. Verify** | Confirm policy by subject/grade/course/tenant | Owner-approved decision table |
| **2. Fixtures** | Seed studentA, studentB, teacherG1, gradeB | Assertable owners and relationships |
| **3. RED** | A GETs gradeB on isolated vulnerable build | Expected deny, actual 200 |
| **4. Positive** | B GETs gradeB | 200 with exact data and allowed fields |
| **5. Fix** | Scoped query + teacher/course/tenant policy | Code review and unit tests |
| **6. GREEN** | A denied; B allowed; assigned G1 allowed | MockMvc/integration tests |
| **7. Alternate paths** | List/export/bulk/CSV enforce consistent scope | Matching tests |
| **8. Runtime** | Deploy exact fixed build to staging; auth context A/B/G1 | API/DAST evidence |
| **9. Retest** | Check status/body and confirm no leaks via other APIs/caches | Sanitized responses and run ID |
| **10. Close & retain** | AppSec sign-off; tests running in CI | Linked issue/PR/build |

### 20.3. Two Unacceptable Fixes

**Fix 1:** always return `404` for all roles. Negative tests turn green, yet B's positive test reading B's grade fails → **unacceptable**.

**Fix 2:** merely hide the `gradeValue` field in GET detail JSON while CSV export still leaks grades and the repository still returns the whole record. Scanners may stop matching the old pattern, yet **the permission invariant stays broken** → **unacceptable**.

### 20.4. Better Fix Approach

Enforce policy against real data:

```text
allowReadGrade(actor, grade):
  isOwner = actor.id == grade.studentId
  isTeacher = actor.role == TEACHER
              AND actor teaches grade.course
  isScopedAdmin = actor.role == ADMIN
                  AND actor.tenant == grade.tenant
                  AND actor has read-grade permission

  return actor.tenant == grade.tenant
         AND (isOwner OR isTeacher OR isScopedAdmin)
```

Pseudocode reflects **an example policy**; real code must verify identities and relationships from trusted backend/DB or policy stores. Calling policy checks only in the Controller while workers/exports bypass them leaves vulnerabilities open. If permissions depend on state/expiry, add those conditions and test transitions.

### 20.5. Closure Decision

Once RED evidence exists on the vulnerable build, GREEN on the fixed build, positive/negative/alternate-path tests pass, the exact build is deployed, and AppSec verifies staging behavior in scope, the finding can move to **verified**. If production rollout is pending, record `staging_verified / production_pending` per policy—never declare production safe early.

## 21. Practice Exercises and Guided Answers

### Exercise 1. "Denied" Test Passes Too Early

A test where Student A GETs B's resource asserts `status=404` on the old commit. However, `submissionBId` came from an empty test DB lacking record B.

**Question:** Does this test prove the flaw is blocked? What next?

**Answer:** No; `404` may simply mean the object does not exist. Seed B and assert ownership; add a positive control where B GETs B returning `200`. Only then confirm A GET B turns red/green for the right reason.

### Exercise 2. SAST Stops Reporting

CodeQL stops flagging SQL injection after a refactor, yet an integration test with a quoted title returns 500.

**Answer:** Do not close. Inspect SQL parameter binding and query semantics, CodeQL query/code coverage, fixtures, and sanitized logs. Fixes must preserve functionality for valid inputs, not merely dodge rules.

### Exercise 3. Permission Test Blocked Early by CSRF

A student POSTs to publish-grade and gets `403` due to a missing CSRF token. The developer marks the authorization regression passed.

**Answer:** Does not prove authorization. Send requests **with valid CSRF** in cookie-session tests to reach the policy while keeping CSRF tests separate; add positive assigned-teacher and negative unassigned-teacher tests.

### Exercise 4. Scanner Alerts Gone While Route Unreachable

ZAP on staging receives `302` to login; report shows zero alerts.

**Answer:** This is an **authentication/coverage gap**. Verify sessions using test accounts, hit real routes, and inspect resource responses; never use `0 alerts` as fix evidence.

### Exercise 5. Rejected Upload Remains Downloadable

Worker writes `REJECTED` after scanning, yet a download URL generated pre-scan still works.

**Answer:** Testing status alone is insufficient. Add regression tests with harmless policy-rejected files verifying artifacts cannot be downloaded in any unapproved state, checking URL TTL/revocation and private storage. Fix the publish gate and re-verify download paths.

### Exercise 6. Fix Merged Yet Production Endpoint Still Vulnerable

MockMvc tests and Semgrep pass on the new commit. Production DAST still reproduces the old behavior on one replica.

**Answer:** Target deployment remediation is incomplete. Check image digests, rollouts, caches, routing, and per-replica configs; coordinate rollout/retest per incident procedures if real data is affected. Never replay out-of-scope data-leaking requests.

### Exercise 7. Finding Reopened in a Later Release

A verified flaw reappears 3 weeks later when a new export endpoint runs a query missing the tenant filter.

**Answer:** Link to the original finding and record recurrence/root cause; add an export regression test and evaluate centralizing enforcement in the Service/Repository. Never edit old tests to ignore it or erase historical records.

### Exercise 8. Why Keep Positive Tests?

A patch prevents SQL injection by rejecting any title containing a single quote; alert counts drop.

**Answer:** Single quotes can be valid data like `O'Reilly`. The proper fix is parameter binding; positive tests ensure valid input still works, while negative/security tests prove data cannot alter SQL meaning.

### Exercise 9. Consistently Flaky Test

A job-cancellation test fails intermittently because the worker finishes too fast; the team proposes disabling it permanently.

**Answer:** Control the race via barriers/test clocks/fake brokers or deterministic state transitions while preserving postconditions. If quarantined temporarily, assign an owner, deadline, and substitute check; never treat skipped security tests as passed.

### Exercise 10. Distinguishing False Positives from Coverage Gaps

Semgrep flags `findById`, yet code review shows the Service enforces owner authorization and A/B tests pass. Meanwhile DAST never tested the export endpoint.

**Answer:** The Semgrep match can be a **false positive of a narrow review rule** once evidenced. The untested export endpoint is a **coverage gap**, not proof export is safe or an FP. Record both findings separately.

## 22. Checklist Before Saying "Fixed and Protected by Regressions"

- [ ] Finding has defined ID, asset, environment, commit/build, and security policy.
- [ ] Scanner severity is distinguished from behavioral verification, risk, and coverage.
- [ ] Isolated fixtures exist with the exact users/resources/states involved in the flaw.
- [ ] Preconditions are asserted; resources are non-empty and auth contexts genuinely valid.
- [ ] Reproduction test shows **RED for the exact vulnerability** on an isolated baseline, or states historical evidence if un-reproducible.
- [ ] Negative tests check exact policy denial, not just `status != 200`.
- [ ] Positive tests prove authorized users and valid data continue working.
- [ ] Write/update tests check DB/event/cache/storage postconditions, not status alone.
- [ ] Fix resolves **root cause** instead of hardcoding one payload, ID, scanner match, or suppressing rules.
- [ ] Critical roles/tenants, states, and alternate routes are evaluated by risk.
- [ ] Java/Spring tests use matching security contexts; `@WithMockUser` is not confused with real token validation.
- [ ] CSRF, authentication, and authorization are tested separately, avoiding false greens from unrelated denials.
- [ ] SQL query tests verify parameter binding and owner scoping, not merely absence of exceptions.
- [ ] XSS tests verify DOM/encoding contexts and preserve valid text.
- [ ] Upload/worker tests check scan verdicts, publish gates, duplicate events, cancels, and state transitions where applicable.
- [ ] Semgrep rule tests include `ruleid`/`ok` cases; narrow suppressions carry rationale and review.
- [ ] CodeQL queries/databases/packs match scope; cleared alerts are cross-checked with source→sinks and behavior.
- [ ] ZAP/API retests hit right routes, auth contexts, builds, and fixtures; login redirects never count as retests.
- [ ] Browser/header checks run where flaws involve browsers or CDNs; MockMvc does not replace edge verification.
- [ ] Async tests use deterministic clocks/queue fixtures, bounded polling, and sanitized logs.
- [ ] New tests are genuinely **discovered and executed** by CI, never disabled/skipped/ignored.
- [ ] CI/CD separates tool errors, incomplete coverage, security failures, and in-scope passes.
- [ ] Fix is **deployed to the target environment** and retested before closure per policy.
- [ ] RED/GREEN, positive/negative, postcondition, scan version, and verifier evidence stored securely.
- [ ] No raw tokens, secrets, real personal data, or harmful payloads attached to tickets/test artifacts.
- [ ] DRI, verifier, clear status, and retained tests remain in place after closure.
- [ ] Remaining gaps or notable risks have owners/plans without claiming whole-system safety.

**Key takeaway:** Adding a test holds security value only when it captures **the exact wrong behavior to prevent, reproduces the violation, proves the fix eliminates the root cause, and simultaneously preserves legitimate behavior**. SAST via Semgrep/CodeQL reveals patterns and code flows; DAST via ZAP verifies HTTP behavior on deployed builds; unit/integration/browser tests with postconditions validate policies and impacts. When linked to commits, owners, CI/CD, and retest workflows, security regression tests become a durable barrier against recurrence—not a rubber-stamp checkbox to close tickets.
