# Limitations of DAST Without Source Code or Internal State Visibility

## 1. Why Can a Successful DAST Scan Still Miss Vulnerabilities?

**DAST (Dynamic Application Security Testing)** evaluates the security behavior of a **running application** by sending requests, monitoring responses, and sometimes observing verifiable effects. Tools such as **OWASP ZAP** can discover URLs, craft test requests, and spot signs of certain flaws: insecure HTTP/cookie configurations, input vulnerabilities, information-leaking responses, or abnormal session handling. They typically **do not need to read source code** to generate signals.

However, viewing an application purely from the outside leaves DAST uncertain which code branch a request hit, what data was written to a database, which events landed on a queue, or how business conditions fired. An HTTP `200 OK` answer can mask a failure in a downstream worker; a `500` response may stem from an environment fault rather than proving SQL injection; an endpoint missed by a crawler can still exist and harbor severe flaws.

In the `DEVSECOPS_SAST_DAST` module, this topic under **DAST Mechanisms** distinguishes the strengths and limitations of **DAST** versus **SAST** (source analysis with Semgrep, CodeQL), teaches how to read and verify results, handle false alerts, and integrate the right checks into CI/CD. The goal is not obtaining an alert-free report, but understanding **what was tested, what went unseen, and what supplemental evidence is needed**.

### Learning Objectives

After this lesson, you can:

1. Distinguish external observation (black-box), spec/account-assisted testing (gray-box), and source analysis (SAST/white-box).
2. Explain DAST's limitations when lacking source code, execution-path info, or internal state visibility.
3. Identify causes preventing ZAP from reaching endpoints, roles, business branches, or asynchronous behavior.
4. Build a state–role–entry-point matrix, verify coverage, and separate "no vulnerabilities found" from "untested".
5. Supplement with SAST, API/integration tests, controlled observability, and manual testing to reduce false positives and missed flaws.
6. Design evidence logging and CI/CD DAST integration without impacting unauthorized data or systems.

## 2. What Does DAST See and Not See?

### 2.1. Observation Boundaries of External Testing

| What DAST can observe | What DAST typically cannot see directly | Impact on evaluation |
| --- | --- | --- |
| Sent/received URLs, methods, queries, headers, cookies, bodies | Controller → Service → Repository structure in source | Hard to pinpoint the exact function or fix location from responses alone |
| HTTP statuses, redirects, response bodies, headers, timing | Branch conditions, in-memory state, uncommitted transactions | Hard to tell if requests hit core logic or exited early |
| Actions with visible UI/API effects and re-query permissions | Hidden record edits, cache state, internal permission flags | A success response does not guarantee server state is right |
| Pages/entry points revealed by crawlers or API specs | Unlinked endpoints, queue consumers, cron jobs, CLIs | Undiscovered attack surfaces may be skipped completely |
| Bugs reproducible via HTTP inputs/responses | Rare states, race conditions, or long workflows | Requires state-controlled tests and extra observation |
| Behavioral evidence on the running env, account, and timestamp | Other deployed builds or production configs differing from staging | Results from one environment cannot be extrapolated to all |

DAST visibility can be raised using **OpenAPI, role accounts, fixture data, auth scripts, scan contexts, and developer collaboration**. Testing then becomes more *gray-box*, yet the tool still does not automatically know every code branch or full business state.

### 2.2. SAST, DAST, and Integration Testing Have Different Perspectives

| Method | Perspective | Strengths | Gaps needing supplementation |
| --- | --- | --- | --- |
| **SAST: Semgrep, CodeQL** | Source code, program models, tool-modeled data flows | Finds `source → sink` paths in code, including branches unexecuted in DAST | May flag unreachable code, misread frameworks, struggle to infer business authz logic |
| **DAST: ZAP** | HTTP/browser interaction with running app | Verifies actual behavior, headers, sessions, input errors on reachable endpoints | Cannot fully see DB/queue state or know all code paths |
| **API/integration tests** | Calls APIs with defined data, fixtures, and privileges | Checks business expectations and post-operation state | Requires authored scenarios; covers only written cases |
| **Unit/security tests** | Specific functions, services, policies, or modules | Tests branches, error conditions, and internal handling in detail | Does not replace runtime security config or real integration |
| **Access-restricted internal observability** | Logs, traces, metrics, audit events, sample state checks | Confirms requests reached services/queues and real outcomes | Must protect sensitive data; missing telemetry doesn't prove non-execution |

**Methodological conclusion:** "Not detected over HTTP" differs from "no vulnerabilities in code." Conclude strictly within what was tested and evidenced.

## 3. First Limitation: Lacking Source Code Obscures Root Cause

Suppose a student search endpoint responds abnormally slowly when receiving special characters. DAST might flag **suspected unsafe input handling**, yet cannot tell whether the app used:

- `EntityManager.createNativeQuery` with directly concatenated SQL strings;
- safe JPA parameter binding paired with expensive search logic;
- costly full-text queries;
- a query waiting on a DB lock;
- reverse proxy/WAF throttling or processing.

Observing timing deltas or an HTTP error alone does not confirm SQL injection. You need code inspection, sanitized query logs, data-path analysis, and/or targeted staging tests. When code access is authorized, SAST answers **which layers carry input to which sink**.

### 3.1. Comparing Two Spring Implementations

Two endpoints can return **identical HTTP responses** for normal inputs:

```java
// Risky example: external data concatenated into SQL structure.
String sql = "SELECT * FROM enrollments WHERE email = '" + email + "'";
return em.createNativeQuery(sql, Enrollment.class).getResultList();
```

```java
// Proper example: value passed via parameter binding.
return em.createNativeQuery(
        "SELECT * FROM enrollments WHERE email = ?1",
        Enrollment.class)
    .setParameter(1, email)
    .getResultList();
```

If DAST tests only ordinary email strings, **both implementations yield the same result**. SAST spots SQL concatenation in the first snippet; an integration test with valid special characters verifies correctness post-fix. Actual vulnerability severity still requires examining context, API reachability, and DB permissions.

### 3.2. What Can Still Be Done Without Source Code?

1. Confirm URL scope, environment, and app version with the owner.
2. Gather OpenAPI or authorized UI docs; configure sample accounts with differing permissions.
3. Record reproducible requests/responses, timestamps, and outcomes using test data.
4. Describe **risk hypotheses** rather than guessing code causes without evidence.
5. Hand findings to teams with code/trace access to verify; separate `suspected` from `confirmed` in reports.

Never use destructive or out-of-scope probes to compensate for missing source code. When root cause cannot be confirmed, state the limitation clearly and recommend appropriate internal checks.

## 4. Second Limitation: Crawlers Miss Parts of the Attack Surface

ZAP normally discovers requests by following links, spidering, observing browser/user flows, or importing API specs. **Not every endpoint has a link for crawlers to reach**, especially APIs invoked only by JavaScript under special conditions, admin routes, WebSockets, webhooks, or background actions.

### 4.1. Why Can an Endpoint Be Skipped?

| Case | Example | Gap |
| --- | --- | --- |
| Unlinked from crawled pages | `POST /api/admin/publish` | Spider sees only homepage and a few GETs |
| Exposed only post-auth | `GET /api/teacher/reports` | Missing/expired cookies/tokens leave ZAP at login page |
| UI needs specific actions | JS button firing requests after multiple steps | Spider fails to run full flows or UI events |
| API lacks HTML navigation | REST/GraphQL, RPC, WebSocket | Must import schemas/operations or capture traffic properly |
| Endpoint gated by role/feature flag | Beta feature or admin role | Crawler lacks the role or active flag state |
| Non-HTTP event flows | Queue workers, scheduled jobs | ZAP will not invoke consumers via HTTP directly |
| Anti-automation controls | CAPTCHAs, OTP, signed requests, short-lived CSRF tokens | Cannot sustain sessions or valid tokens |
| Host/route outside configured scope | API on separate subdomain | DAST properly bounded or config missed target |

**A URL spotted by a crawler isn't necessarily thoroughly tested.** The tool might only log it passively without proper input data or active checks.

### 4.2. Coverage Depth Matrix

| Level | Description | Evidence |
| --- | --- | --- |
| `discovered` | Tool knows the URL/operation | Endpoint appears in tree/schema and request logs |
| `reachable` | Valid requests reach the feature | Responses are not bounced to login or unexpectedly blocked |
| `exercised` | In-scope test scenarios and data sent | Request, role, session, data state, check type |
| `observed` | Verifiable behavior or effects observed | Response plus traceable state readback/trace/audit |
| `verified` | Specific control conclusion verified | Acceptance criteria, before/after evidence, reviewer |

**An endpoint merely at `discovered` is not `verified`.** Any `verified / total endpoints` ratio must also explain its denominator: out-of-scope routes, non-HTTP paths, and multi-state workflows should be tracked separately.

## 5. Third Limitation: Authentication and Authorization Reshape the "World" DAST Sees

A learning management system commonly has guests, students, instructors, admins, and service roles. Each role holds distinct permissions and data. DAST using one account sees only **one slice** of the system.

### 5.1. Same URL, Different Outcomes

```http
GET /api/students/101/results HTTP/1.1
Host: staging.learning.example.test
Cookie: __Host-sid=<session-of-student-101>
```

The identical request from `student-202` must be denied if lacking rights to record 101. Scanning one valid account and seeing `200 OK` does not test **BOLA/IDOR**. Safe testing requires two distinct test accounts and pre-owned sample records.

| Scenario | Account | Target data | Expected outcome |
| --- | --- | --- | --- |
| View own grades | Student A | A's grades | Allowed per policy |
| View another's grades | Student A | B's grades | Denied, e.g., `403`/`404` per API contract |
| View assigned class grades | Instructor G | Grades in G's class | Allowed if policy permits |
| View unassigned class grades | Instructor G | Grades outside G's class | Denied |
| Unauthenticated API call | Guest | A's grades | Denied or redirected to login |

**Never assume auth middleware equals per-record authorization.** Automated DAST does not know relationships among students, classes, instructors, and tenants without supplied fixtures/scenarios.

### 5.2. Auth Failures That Skew Scan Results

- DAST cookies expire mid-scan, causing all requests to receive `302` to login. The tool may assume endpoints have "zero flaws."
- Page/session-bound CSRF tokens fail when the scanner replays stale tokens, getting `403` and missing the feature.
- MFA/CAPTCHA/SSO flows require interactive steps automation cannot handle natively.
- Systems issue short-lived access/refresh tokens while scan configs fail to refresh them.
- Cookie `SameSite`, `Domain`, `Path`, or cross-subdomain setups drop sessions from expected requests.
- Redirects or generic error pages return `200` without executing the target endpoint.

Thus, after configuring **ZAP Contexts/Users/Authentication/Session Management**, verify the scanner reaches **post-login-only content** and preserves privileges throughout the scan. Auth scripts must use sample accounts, fetch secrets via CI secret stores, and keep real tokens out of logs.

## 6. Fourth Limitation: Business State Lives Outside HTTP Responses

Many vulnerabilities surface only across **a sequence of states** rather than single isolated requests. Orders move `draft → approved → paid → delivered`; submissions move `created → uploaded → submitted → graded`. DAST probing URLs independently may fail to establish prerequisite states needed to hit sensitive branches.

### 6.1. Submission State Machine Example

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Create submission
    DRAFT --> FILE_UPLOADED: Upload sample file
    FILE_UPLOADED --> SUBMITTED: Confirm submit
    SUBMITTED --> GRADING: Worker receives event
    GRADING --> GRADED: Save score
    GRADED --> [*]
```

Suppose `POST /api/submissions/{id}/grade` is permitted only for workers/instructors in `SUBMITTED` or `GRADING` state. If ZAP hits it while `DRAFT`, the app returns `409 Conflict`. That response may be **correct for DRAFT**, yet proves nothing about authorization once `SUBMITTED`.

| Prior state | Action | Role | Security expectation |
| --- | --- | --- | --- |
| `DRAFT` | Confirm submit | Submission owner | Transitions to `SUBMITTED` if data valid |
| `DRAFT` | Grade | Student | Denied; state and score unchanged |
| `SUBMITTED` | Grade | Authorized worker/instructor | Allowed per policy and business rules |
| `SUBMITTED` | Grade | Student | Denied; no score recorded |
| `GRADED` | Overwrite score | Student | Denied, even if submission ID is known |

Meaningful tests must **set initial state**, send the request, and **read back final state** (via API or approved fixtures/test hooks). DAST cannot infer which state is "right" without a business contract.

### 6.2. Why Relying Only on HTTP Status Can Mislead

An API returns `202 Accepted` after queuing work. Afterward, the worker might:

- reject processing due to invalid input;
- fail without surfacing an error to the original HTTP caller;
- write states or files with wrong permissions;
- run twice on retries and create duplicate records;
- send sensitive data to an improper service.

DAST seeing `202` cannot see **asynchronous outcomes**. Verify via status endpoints, accessible events/audits, integration tests, or test-environment observations. Keep real queue payloads, credentials, and user profiles out of reports.

### 6.3. Concurrency and Timing Bugs

Race conditions, time-of-check to time-of-use (TOCTOU) permission flaws, session expiry, retries, and cache invalidations can depend on **request order and timing**. Scanners issuing sequential independent requests miss them. Dedicated synchronized tests, fixtures, assertions, and rate controls are required. Load-inducing or mutating probes must be tightly approved and bounded in staging.

## 7. Fifth Limitation: No Direct Source–Sink and Exploitability Evidence

DAST can spot injection indicators, yet without source code struggles to answer:

- Which parameter delivered input, through which functions, to which sink?
- Is data properly bound, HTML-encoded, or allowlisted for the exact context?
- Does code branch only under specific feature flags, roles, or edge data?
- Did the request hit the DB, shell, or filesystem, or get stopped by a proxy at ingress?
- Was an alert triggered by scanning artifacts rather than a genuine app flaw?

### 7.1. Two Opposing Sources of Bias

| Situation | Initial classification | Verification step |
| --- | --- | --- |
| ZAP sees HTTP `500` on special input and flags injection | **Suspected finding**; not yet proof of injection | Compare control input, sanitized logs, query code, safe test results |
| ZAP finds no issues on search endpoint | **No finding within executed scope** | Check endpoint reachability with right data/roles; compare SAST source–sink |
| ZAP gets `403` on all requests due to bad CSRF token | **Limited coverage** | Fix token/login setup in authorized test |
| SAST flags SQL string concatenation in internal API; DAST fails to reproduce | **Insufficient to call false positive** | Check code path, access boundaries, and input states |
| DAST confirms student A reads B's data; SAST silent | **Evidenced runtime bug** | Authorization tests, review service/policy; check if SAST models this flaw type |

**False positive** applies only when proving an alert misdescribes risk. **False negative** applies to a specific rule/scope when a flaw falls within what it should detect. Missing coverage from unauthenticated crawls or absent logic tests should be tracked separately rather than blaming all SAST/DAST rules.

### 7.2. SQL Query Comparison Example

SAST inspects code:

```java
// Risk: query concatenated with untrusted data.
String sql = "SELECT * FROM scores WHERE student_id = '" + input + "'";
return entityManager.createNativeQuery(sql).getResultList();
```

DAST tests the API and staging responses, yet from normal responses cannot confirm **whether input is safely bound**. Conversely, SAST seeing concatenation does not prove the endpoint is deployed or what DB privileges it holds. Together, both evidence sources give a fuller picture.

## 8. ZAP: Understanding Passive Scan vs. Active Scan

| Mechanism | Main job | What it can catch | Limitations |
| --- | --- | --- | --- |
| **Passive scanning** | Analyzes observed requests/responses without intentionally sending attack payloads to target | Missing headers, cookie flags, response info leaks | Cannot fully verify injection/logic flaws needing probe inputs |
| **Traditional spider** | Follows web links and resources to discover | URLs/routes and direct link relations | Struggles with SPAs, JavaScript, and multi-state flows |
| **AJAX spider/browser-assisted exploration** | Executes browser behavior to discover JS routes when configured properly | Some SPA UIs and XHR/fetch requests | Still bound by UI, roles, states, and triggered actions |
| **OpenAPI/GraphQL/URL import** | Loads endpoints/operations from specs or lists | Expands discovery of unlinked APIs | Lacks fixtures, sessions, privileges, and business states |
| **Active scanning** | Sends payload-bearing requests to in-scope targets | Certain input, injection, and runtime config flaws | Can mutate data, generate load, yield FPs/FNs; needs approval |
| **Manual/API workflow tests** | Testers script role- and state-driven scenarios | Object authorization, business logic, effect verification | Depends on scenario accuracy and fixtures |

**Active scans are not inherently safe on production.** Probes can inject odd data, spike load, trigger workflows, or mutate records. Define URL allowlists, low-privilege accounts, rate caps, exclude high-impact routes, and run in approved environments.

### 8.1. Organizing a Controlled Scan Configuration

1. Declare the **exact staging hostname/origin** owned or authorized for testing.
2. Set up ZAP Context and scope; check exclusions to avoid logouts, deletes, transfers, or unauthorized actions.
3. Configure users/roles and auth sessions; store tokens/credentials via CI or tool secret managers.
4. Provide OpenAPI or endpoint catalogs while letting crawlers observe needed flows.
5. Verify post-login endpoints return test-account data rather than `302` back to login.
6. Run passive/baseline first to observe safely; carefully review scope before enabling active scans.
7. Supplement with role- and state-machine API scripts crawlers cannot infer.
8. Save reports masking cookies, tokens, and PII; document what ran and what did not.

### 8.2. Example HTTP and State Flow

```http
POST /api/submissions HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <test-token>
Content-Type: application/json

{"assignmentId":"sample-101","title":"Exercise"}
```

Response may be:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"submissionId":"sample-501","status":"QUEUED"}
```

DAST observes this request/response. To verify business logic, tests must wait **via bounded polling with clear criteria** in the test environment, then query final state via API:

```http
GET /api/submissions/sample-501 HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <test-token>
```

If final state is `FAILED` or data was created with wrong permissions, a report stopping at `202 Accepted` missed critical facts. Inspect logs/traces/workers when authorized; never access internal systems or others' data beyond agreed scope.

## 9. Surface–Role–State Matrix to Spot Gaps

To avoid mistaking "0 alerts" for "everything tested," build a matrix from architecture and risk before running ZAP. Example for a hypothetical learning platform:

| Entry point/flow | Role | Required state | Check | Coverage evidence |
| --- | --- | --- | --- | --- |
| `POST /login` | Guest | Logged out | Cookies, redirects, abuse controls per policy | Login response, cookie flags, sample account |
| `GET /api/me` | Student A | Active session | Basic session/authorization | Matches exact person, no raw tokens in report |
| `GET /api/students/{id}/results` | A and B | Grade data for A/B exists | Object authorization/BOLA | Two-account test, same/cross object |
| `POST /api/submissions` | Student | Submission open | Validation, upload, and authorization | Request, post-op state |
| `POST /api/submissions/{id}/grade` | Student/Instructor | `SUBMITTED` | Auth bypass or unauthorized state change | Properly staged fixture, post-request data check |
| Event-processing worker | Worker | `submission.created` event | Parser, service authz, async errors | Integration test, authorized trace, queue output |
| Admin API | Admin | Feature flag on | Authorization and safe data mutation | Sample admin account, real request to route |

In reports, statuses should mirror reality:

- `covered`: scenario ran and passed check criteria with evidence.
- `partial`: partially explored/checked roles or states.
- `not-tested`: in-scope scenario not yet run or unreachable.
- `out-of-scope`: unauthorized to test; document reason and owner confirmation.
- `blocked`: scanner failed login, environment errored, or missing sample data.

**Never count `out-of-scope` or `blocked` as "secure."** When reporting coverage percentages, publish the denominator alongside build, roles, and environment.

## 10. Coordinating DAST with SAST, Tests, and Observability

### 10.1. Combining Evidence by Origin

```mermaid
flowchart TD
    A["Asset, entry point, role, and state map"] --> B["DAST / ZAP on staging"]
    A --> C["SAST / Semgrep, CodeQL on matching commit"]
    A --> D["API, integration, security tests"]
    B --> E["HTTP evidence, exercised endpoints"]
    C --> F["Code paths and source → sink"]
    D --> G["Expected state vs actual state"]
    E --> H["Joint triage with evidence and coverage"]
    F --> H
    G --> H
    H --> I["Fix root cause + retest + update CI/CD"]
```

| Finding/suspicion | DAST supplies | SAST supplies | Supplemental tests/observation |
| --- | --- | --- | --- |
| SQL injection | HTTP responses, suspicious behavior | String-concatenated queries, request path to sink | Tests with valid special data, controlled DB traces |
| XSS | Browser rendering behavior on tested endpoints | Data reaching DOM/HTML sinks | Context-aware HTML encoding tests |
| SSRF | Calls to **team-controlled** targets | URL input to HTTP clients and allowlist checks | Mocked HTTP client tests, egress policy |
| BOLA/IDOR | Cross-access outcomes A/B | Permission check locations, service/repository code paths | Object-level policy tests, state fixtures |
| Unsafe worker parser | ZAP may not reach consumer | Queue/file source → parser/sink | Worker unit/integration tests, anonymized logs |
| Session fixation/logout | Cookies and post-logout access behavior | Session creation/rotation/revocation logic | Server-side session store tests |
| Retry/idempotency bugs | HTTP `202` or duplicate requests | Event handling, transaction code | Async tests asserting record counts/transitions |

### 10.2. Using Correlation IDs While Protecting Data

When instrumenting test environments, a **secret-free correlation ID** ties HTTP requests to logs, traces, and worker activity. For instance, ZAP sends `X-Test-Trace: test-run-001` if accepted by the test system; internal logs store that ID for developers to match. Never embed real user IDs, tokens, or sensitive info inside correlation IDs.

Useful telemetry:

- HTTP route/method, request ID, timestamp, and status code;
- service/operation name or worker job executed;
- state transitions and authorization check results on sample data;
- commit/build matching the scanned environment.

Never log full request bodies or cookies merely to "debug easily": that creates a fresh leak. Collect only necessary fields with proper access controls and retention limits.

## 11. Reading Alerts Properly Without Internal State

A ZAP report lists requests, responses, and alert rules. To move from **alert** to **conclusion**, check:

1. **Target:** are host, environment, endpoint, method, role, session, and scanned version accurate?
2. **Scan condition:** did the request reach the feature or get stopped by login, WAF, rate limit, CSRF failure, or feature flag?
3. **Alert hypothesis:** did the tool rely on response headers, reflected data, timing, or observable behavior?
4. **Control evidence:** is there a valid request to compare against the probe? Was state read back?
5. **Root cause:** do source code/traces confirm the logic or sink? If not, keep `suspected`.
6. **Reproducibility:** does it reproduce on staging with test accounts/data without out-of-scope impact?
7. **Recommendation and owner:** who can fix code, policy, config, or tests; what will retesting verify?

### 11.1. Transparent Classification

| Status | Operational definition | Required evidence |
| --- | --- | --- |
| `confirmed` | Verified flaw within scope | Behavioral test or code/trace proving flaw condition |
| `suspected / needs-investigation` | Signal present without sufficient proof | Sanitized request/response, open hypothesis |
| `false-positive` | Alert misinterpreted or real controls eliminate claimed risk | Control, code/trace, or test refuting hypothesis |
| `not-reproduced` | Failed to reproduce under test conditions | Tested conditions and limits; **never default to false positive** |
| `coverage-gap` | Failed to reach route, role, state, or observe effect | Missing scenario, cause, and assignee |
| `fixed-and-retested` | Root cause fixed and re-verified | Commit/release, equivalent test, and result |

For severe alerts lacking proof, never mark `false-positive` merely because the scanner gave no full exploit. Conversely, never declare a bug confirmed solely from a `500` response or odd latency.

## 12. Practice: Verifying DAST Gaps in a Learning App

**Context:** Team owns staging of a learning platform, authorized to scan `https://staging.learning.example.test` with two test student accounts. Grade-processing workers run via queues. All data consists of fixtures; never test production or third parties.

### Task A: Verify Authentication Coverage

1. Run passive/approved discovery and log endpoints seen by ZAP.
2. Verify `GET /api/me` under account A returns A's data, not login HTML.
3. For account B, verify separate session and headers; never share cookies or profiles.
4. Compare routes in the API spec against ZAP's tree; mark missing endpoints.
5. Identify why each endpoint was missed: no links, other role, CSRF token, feature flag, or out of scope.

**Expected deliverable:** a table `route – role – discovered/reachable/exercised – evidence – gap`, rather than one total alert count.

### Task B: Check Permissions Across Different States

1. Create two grade records belonging to students A/B with clear IDs and ownership.
2. Call the grade-read API as account A for A's record: expect allowed.
3. Call the grade-read API as account A for B's record: expect denied per app contract.
4. For grading, stage a submission in `SUBMITTED` state via authorized API/fixtures and try an unauthorized role.
5. Read back sample data confirming zero unintended mutations; record responses and before/after states.

**Expected deliverable:** catches missing object-level or state-level permission checks even when automated ZAP spiders raise zero alerts.

### Task C: Verify Asynchronous Behavior

1. Submit a sample assignment and record `submissionId`, correlation ID, and HTTP status.
2. Use a status API or approved test hook to confirm the worker processed the job.
3. Check final data, record counts, and audit events using appropriate test privileges.
4. Link results to source/sink via SAST or code review if authorized.
5. If ZAP logged only `202` without checking final state, mark coverage `partial`.

**Expected deliverable:** recognizes `202 Accepted` confirms protocol acceptance, **not guaranteed job success**.

## 13. Report Template Including an "Unobserved" Section

```yaml
assessment_id: "DAST-STAGING-EXAMPLE-001"
service: "learning-api-example"
environment: "staging"
build: "commit-under-test"
tool: "OWASP ZAP"
scope:
  approved_hosts:
    - "staging.learning.example.test"
  roles:
    - "student-A-test"
    - "student-B-test"
  active_scan_permitted: false
coverage:
  - endpoint: "GET /api/me"
    role: "student-A-test"
    state: "authenticated"
    level: "exercised"
    evidence: "sanitized-response-reference"
  - endpoint: "POST /api/submissions/{id}/grade"
    role: "student-A-test"
    state: "submitted"
    level: "not-tested"
    reason: "needs role/state fixture"
  - component: "submission-worker"
    level: "not-covered-by-http-dast"
    follow_up: "integration test and SAST"
findings:
  - id: "OBS-001"
    category: "authorization"
    status: "needs-investigation"
    evidence_redacted: true
    reviewer: "security-team"
limitations:
  - "No internal database or queue state observed by ZAP"
  - "Only test identities and routes above were used"
next_actions:
  - "Confirm role-based API tests"
  - "Link source-code review and worker integration tests"
```

This is a structural report example, not a real scan result. In real systems, add timestamps, tool versions, context configs, scan modes, request caps, artifact IDs, and secret-redacted evidence. For external sources (CodeQL, Semgrep, API tests), store links to corresponding outputs without copying sensitive data.

## 14. Integrating DAST into CI/CD Without False Security

### 14.1. Assigning the Right Tasks to Each Stage

| Stage | Recommended checks | Completion criteria |
| --- | --- | --- |
| **Pull request** | Semgrep/CodeQL on changed code, policy and source–sink unit/security tests | In-scope code analyzed and tests actually ran |
| **Post-staging deploy** | Scoped ZAP baseline/passive and discovery, with test users if needed | Endpoints/roles validly accessed; not stuck on login |
| **Role-based API tests** | BOLA/IDOR, CSRF, sessions, state transitions, sample data ops | Assertions verify exact post-request state |
| **Scheduled/pre-release** | Approved active DAST, deep rate-limited testing | Scan truly completed without skipping critical routes |
| **Workers/queues** | SAST, integration tests, retry and service-authz checks | Consumers and internal state independently tested |
| **Post-fix** | Targeted rescan, API regression tests, code and runtime reconciliation | Fix evidence and no loss of coverage |

### 14.2. Gating Beyond Alert Counts

A good quality gate distinguishes outcomes:

- **Scanner failure:** ZAP failed to start, lacked context, or couldn't reach target → pipeline indicates failure or `incomplete`.
- **Authentication failure:** all requests return `302` to login or `401` → mark coverage blocked, never "pass".
- **No findings in exercised scope:** zero alerts on tested routes, roles, and states → report exact scope without extrapolating app-wide.
- **Confirmed finding:** policy-violating risk verified → file fix work, block release if gate conditions trigger.
- **Coverage gap:** untested route/role/state/worker → assign owner, due date, and matching tests.

If stable auth scripts aren't ready yet, start with passive baseline plus independent API tests for critical flows. When expanding active scans, assign owners, approved targets, impact caps, and test-data rollback.

### 14.3. Metrics Worth Reporting

| Metric | Interpretation | Condition for proper use |
| --- | --- | --- |
| **Route coverage** | Share of in-scope routes `exercised` | Publish denominator, roles, feature flags, and build |
| **State/role coverage** | How many key combinations tested | Use pre-approved state–role matrix |
| **Detection rate** | Verified findings in tested scope | Never equate "few findings" with "secure" |
| **False-positive rate** | Share of triaged alerts proven false | Classify with evidence; never count unreviewed alerts as FP |
| **Time to triage/remediate** | Time to verify and fix genuine flaws | Separate by priority and context |
| **Unobserved components** | Workers, queues, batch jobs, internal routes missed by HTTP DAST | Maintain SAST/integration test alternatives |
| **Scan health** | Did scan have auth, config, sessions, and zero timeouts? | Never count incomplete runs as successes |

No ratio replaces understanding **business flows and asset sensitivity**. Prioritize role/state pairs handling grades, personal profiles, tokens, and admin controls.

## 15. Common Mistakes When Reading DAST Reports

| Wrong claim | Why it is wrong | Correction |
| --- | --- | --- |
| "ZAP has zero alerts so the app is safe" | Crawler may have missed key routes/roles/states | Report coverage, add API tests and SAST |
| "HTTP 500 means SQL injection" | Many causes trigger server errors | Verify with code/traces and safe controls |
| "Scanned admin paths" | May have seen only login or `403` | Confirm sample admin role actually entered features |
| "Just run active scan on production for high coverage" | Can mutate data, add load, cause unwanted effects | Prefer staging; enforce approvals, scope, and caps |
| "No source code means nothing can be evaluated" | DAST still observes HTTP behavior and runtime controls | State limits; request API specs/fixtures and collaborate with owners |
| "DAST tested workers too" | ZAP HTTP spiders do not inject queue events directly | Add SAST and consumer integration tests |
| "Endpoint returned 202 so processing succeeded" | Workers and DB may fail later | Monitor final state and audits on sample data |
| "Couldn't reproduce so mark false positive" | May lack role, preconditions, timing, or path | Use `needs-investigation`, log evidence and limits |
| "SAST flagged a bug DAST missed so SAST is wrong" | Code branch may be unreachable in DAST scenarios | Check code paths, deployment, and trigger conditions |

## 16. Self-Assessment Exercise

**Scenario:** ZAP finishes scanning learning-platform staging and returns "0 High alerts." Tool auth logs show most requests to `/api/teacher/**` received `302` to login. Meanwhile, SAST flags potential missing authorization in the grading Service. The grading-event worker has no independent tests.

Answers:

1. **Can the system be concluded secure?** No. Instructor and worker coverage are missing; the SAST alert is unverified.
2. **What is DAST's biggest gap?** Failed to enter post-auth flows under the proper role; cannot see internal job state.
3. **What is needed before increasing scan depth?** Provision a sample instructor account, verify ZAP maintains the session, and bring API specs/fixtures into scope.
4. **How to verify the SAST alert?** Trace Controller → Service → Repository, object/class permission policies, build multi-role API tests, and check sample data.
5. **What checks does the worker need?** SAST on event-handling code, queue/DB integration tests, retry/idempotency tests, and post-processing state checks.
6. **What status should CI/CD show?** DAST scan may have completed technically yet **coverage incomplete**; never use "0 alerts" to pass the overall gate.

## 17. Checklist Before Signing Off on DAST Results

- [ ] Approved scope exists: hosts, endpoints, roles, environment, scan modes, and impact limits.
- [ ] Asset catalog, entry points, and API specs reconciled against tool-discovered URLs.
- [ ] Test accounts/sessions work without silent interruption from redirects/CSRF/OTP.
- [ ] Distinguished `discovered`, `reachable`, `exercised`, `observed`, and `verified`.
- [ ] Critical roles and states tested with sample data, not just one admin or default user.
- [ ] Async operations have dedicated methods to verify final state and consumers/workers.
- [ ] Every alert includes sanitized request/response evidence and reproduction conditions.
- [ ] `false-positive` or `confirmed` verdicts verified via supplemental sources when needed.
- [ ] Gaps from missing source code/internal state visibility documented as observation limits.
- [ ] Semgrep/CodeQL SAST or code review covers critical source–sink flows alongside integration tests for authz logic.
- [ ] Reports separate `no findings` within executed scope from `not-tested`, `blocked`, and `out-of-scope`.
- [ ] Pipelines never mark failed scans or auth failures as pass; owners assigned for gaps.
- [ ] Post-fix, equivalent scenarios re-run on matching build version and test data.

**Key takeaway:** DAST is invaluable for evaluating **a running application's behavior**, yet an HTTP observation window never exposes all source code, data paths, record-level permissions, or states inside DBs, caches, queues, and workers. To avoid false conclusions, always state **what was tested, under which roles/states, which effects were observed, and what went unseen**. Pairing ZAP with Semgrep, CodeQL, API/integration tests, and controlled internal observability enables evidence-based risk assessment and sustains CI/CD coverage.
