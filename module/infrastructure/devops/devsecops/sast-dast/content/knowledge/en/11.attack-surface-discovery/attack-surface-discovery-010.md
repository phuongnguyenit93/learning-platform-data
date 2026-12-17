# Evaluating Coverage by Route, Method, Role, and Journey

## 1. Why a URL List Is Insufficient to Conclude Testing Is Complete

A **DAST (Dynamic Application Security Testing)** scan using OWASP ZAP may discover hundreds of URLs yet still fail to test the application's most critical functionality. For example, the same path `/api/submissions/{id}` may support `GET`, `PATCH`, and `DELETE` with distinct policies; `GET /api/students/{id}/results` may return valid data for student A while having to deny student B; and `POST /api/submissions/{id}/submit` may be permitted only while a submission is in the `DRAFT` state.

Therefore, **"finding a route"** does not equal **"testing every method, role, and state of that route"**. To evaluate the attack surface meaningfully, break it down into four dimensions:

1. **Route:** which entry points exist or are expected to exist?
2. **Method:** which HTTP operations are actually supported and security-relevant?
3. **Role:** who is allowed to call it, on whose resources, in which tenant/class?
4. **Journey:** after which steps is the endpoint used, with what starting and ending states?

This lesson belongs to the **Attack Surface Discovery** chapter of the `DEVSECOPS_SAST_DAST` module. This knowledge helps determine where to run ZAP/DAST, correlate with **SAST** using Semgrep or CodeQL when code-path visibility is needed, verify alerts, and organize traceable checks in CI/CD.

### Learning Objectives

After this lesson, you will be able to:

- Build a normalized endpoint inventory containing host, route template, method, authentication, permissions, and key data.
- Construct a **multi-dimensional test matrix** so endpoints active only for specific roles or states are not missed.
- Distinguish `discovered`, `reachable`, `exercised`, and `verified` instead of lumping everything into "scanned".
- Compute coverage ratios over valid test sets and explain metric limitations.
- Identify gaps caused by crawlers, login, CSRF, feature flags, API specs, or multi-step workflows.
- Select complementary DAST, API/integration tests, and SAST checks; design evidence-driven CI/CD quality gates rather than alert-count gates.

## 2. The Four-Dimensional Model

An **intended test case** can be described as:

\[
C = (\text{asset},\ \text{route},\ \text{method},\ \text{role},\ \text{journey/state},\ \text{scenario})
\]

Where:

| Dimension | Question to Answer | Example |
| --- | --- | --- |
| **Asset and route** | Which host/service receives the request and how is the path mapped? | `learning-api: /api/students/{id}/results` |
| **HTTP method** | `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, or other meaningful method? | `GET` reads results, `PATCH` edits |
| **Role and data scope** | Who calls it? Does the object belong to self, another user, own class, or another tenant? | Student A reads A/B grades; instructor views assigned class grades |
| **Journey/state** | What preconditions apply? How does the call alter data or permissions? | `DRAFT → SUBMITTED`, expired token, graded submission |
| **Scenario/expectation** | What is checked, and what outcome proves the control works? | `studentA` reading B's data must be denied without leaking content |

Not every combination makes sense. For instance, a guest role may **not be allowed to create a submission**, yet that remains a **negative** test case to verify on a sensitive endpoint; conversely, there is no need to multiply every HTTP method against routes that do not support them. Build a set of **valid/high-value cases based on API contracts and risk**, rather than taking an unconditional Cartesian product to generate thousands of meaningless cases.

### 2.1. Two Separate Questions

- **Discovered surface (inventory/discovery coverage):** have expected routes and methods all been identified?
- **Verified surface (test/verification coverage):** have critical role, state, and scenario combinations been executed with passing assertions?

Never answer the second question by citing how many routes the crawler found.

## 3. Dimension 1 — Route: Tracking by Path Template and Asset

A route should be recorded by **path template**, not individual concrete IDs. `GET /api/students/101/results` and `GET /api/students/202/results` normally share the route template `/api/students/{id}/results`, yet the two IDs can form **two distinct authorization test cases**.

### 3.1. Fields to Include in the Inventory

| Attribute | Example | Why Needed |
| --- | --- | --- |
| Asset/environment | `learning-api / staging` | Avoid mixing production, staging, or different hosts |
| Scheme, host, base path | `https://api.example.test/api` | Constrain scan scope accurately |
| Route template | `/students/{id}/results` | Group URLs sharing functionality |
| API version | `/v1`, `/v2` | Different versions may enforce different controls |
| Entry point type | HTTP, GraphQL operation, WebSocket upgrade, webhook | Not every entry point is a plain GET URL |
| Owner | Learning team, admin team | Know who approves scope and fixes bugs |
| Auth policy | Public, session required, specific role/claim | Design valid and denial cases |
| Risk/data | Grades, accounts, uploaded files, tokens | Prioritize testing depth |
| Source inventory | OpenAPI, gateway, Spring mappings, sanitized logs | Know route provenance and reliability |
| Deployment state | Active in current build, feature-flagged, deprecated | Avoid calling an undeployed route a scan error |

### 3.2. Sources for Building the Route Inventory

Cross-check sources **approved by the owning team**:

1. **OpenAPI/Swagger or API contracts:** routes, methods, schemas, security requirements, expected responses. Specs may be outdated or lack internal routes.
2. **Gateway/Ingress/Reverse proxy:** hosts, version prefixes, rewrites, publicly exposed routes; does not show all internal service flows.
3. **Spring Controller mappings:** `@RequestMapping`, `@GetMapping`, `@PostMapping`, and security configuration; SAST/code review helps separate routes in code from deployed routes.
4. **Authorized HTTP history:** requests emitted by UI, test clients, or proxies; proves endpoints ran though rare branches may be missing.
5. **ZAP traditional/AJAX spider and API import:** expands discovery, yet depends on sessions, JS, links, and input specs.
6. **Data-flow/business-flow diagrams:** webhooks, uploads, workers, queue consumers, and jobs cannot be found via HTTP crawlers alone.

**Never scan unauthorized hosts or domains.** An endpoint listed in a spec yet outside current scope must be marked `out-of-scope`; do not expand scan targets yourself.

### 3.3. Handling Discrepancies Between Inventory and Reality

| Observation | Proper Classification | Next Step |
| --- | --- | --- |
| In spec, unseen in ZAP | `undiscovered-by-DAST` | Check auth, method, feature flags, origin, API import config |
| ZAP sees endpoint missing from spec | `unmapped-route` | Verify host and ownership, ask API team, update inventory |
| In code, undeployed on staging | `not-deployed-in-target` | Do not count as tested staging route; map to right build/release scope |
| Route blocked by gateway | `blocked / unreachable` | Determine policy vs. misconfiguration; not equivalent to verifying backend |
| Route serves internal queue/worker only | `not-http-dast` | Route to SAST and suitable integration/security tests |

## 4. Dimension 2 — HTTP Method: Same Path Does Not Mean Same Behavior

HTTP method is more than a protocol label: it often determines the operation type and security controls to test.

| Method | Common Meaning | Specific Controls to Evaluate |
| --- | --- | --- |
| **GET** | Retrieve resource, expected not to mutate business state | Authentication/authorization, data exposure, IDOR, caching, and query handling |
| **POST** | Create resource or execute action | CSRF defense when using auto-sent cookies, validation, action permissions, business idempotency |
| **PUT** | Replace/update resource per contract | Ownership, mass assignment, valid state, and immutable fields |
| **PATCH** | Partial update | Property allowlist, data constraints, sensitive-field permissions |
| **DELETE** | Delete resource | Right role, right object, approval if needed, protection against unintended deletion |
| **HEAD** | Retrieve response metadata without body, when server supports | No sensitive data leaked in headers, matching route authentication |
| **OPTIONS** | Capability/preflight support per design | Proper CORS configuration; do not infer allowed methods solely from CORS |

In HTTP semantics, `GET` and `HEAD` are safe methods and `PUT`, `DELETE` are expected to be idempotent, yet **flawed implementations can still cause side effects**. Testing should never send `GET` to a data-deleting endpoint merely because it is a "safe" method; evaluate real behavior and scope approval.

### 4.1. Example: Same Route, Different Methods

```http
GET /api/submissions/501 HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <test-token>
```

```http
PATCH /api/submissions/501 HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <test-token>
Content-Type: application/json

{"title":"New title"}
```

These two checks cannot substitute for each other. `GET` must check **read permission** and response fields; `PATCH` must check **edit permission**, allowed updatable fields, submission state, and persistence results. A tool sending only GET and reporting "route tested" misses PATCH controls.

### 4.2. Method-Coverage Mistakes

- Counting a route as "scanned" after trying only `GET` without knowing `POST`/`PATCH`.
- Relying on `OPTIONS` or `Allow` headers to assume all methods are properly secured.
- Missing endpoints with the **same path yet different handlers by media type**, version, or query routing.
- Failing to verify how unsupported methods behave, e.g., that disallowed requests are rejected per policy.
- Sending `DELETE`/`POST` during active scans against non-recoverable data without approval.

When evaluating, use **route + method** as the baseline unit, then subdivide further by role and journey.

## 5. Dimension 3 — Role, Identity, Object, and Tenant

**Successful login does not mean access to every object.** A legitimate user may be denied access to another person's record; an instructor may view only assigned classes; an admin account holds privileges different from a student's.

### 5.1. Do Not Classify Only as "User" and "Admin"

| Test Persona | Identity and Data | Required Scenarios |
| --- | --- | --- |
| **Guest** | Unauthenticated | Private endpoints must deny |
| **Student A** | Student A, class L1, A's own data | Read/edit A's resources when in valid state |
| **Student B** | Student B, class L1 or L2 | A attempting to access B's resources must be denied if unpermitted |
| **Teacher G1** | Instructor assigned to class L1 | View L1 data per policy, denied access to L2 |
| **Teacher G2** | Instructor not assigned to L1 | Denied operations on L1 resources |
| **Admin (test)** | Strictly in-scope administrative rights | Has required privileges, restricted from out-of-policy actions |
| **Service/worker identity** | Token/identity for service-to-service calls | Only invokes granted operations; cannot be arbitrarily forged via user cookies |

These are **team-managed test accounts**, never real user accounts. Roles vary by application; always base them on the **actual authorization policy**.

### 5.2. Distinguishing Authentication from Authorization

```mermaid
flowchart LR
    A["Request + cookie/token"] --> B{"Authenticated?"}
    B -->|"No"| C["401/redirect per contract"]
    B -->|"Yes"| D{"Role/permission for action?"}
    D -->|"No"| E["403/404 per policy"]
    D -->|"Yes"| F{"Allowed for object/tenant/state?"}
    F -->|"No"| E
    F -->|"Yes"| G["Execute authorized business logic"]
```

For APIs, `401` typically indicates missing valid authentication, while `403` indicates unauthorized; `404` may also be returned to hide object existence per contract. **Security conclusions** must verify that data/actions are actually denied, without requiring every system to emit the same status code.

### 5.3. Object-Level Authorization Testing

Suppose `GET /api/students/{id}/results` is invoked using Student A's session:

| Case | Requested ID | Expected Permission | Expected Outcome |
| --- | --- | --- | --- |
| A reads A's grades | `studentA.id` | Allow | Data strictly for student A |
| A reads B's grades | `studentB.id` | Deny | No B data disclosed |
| Guest reads A's grades | `studentA.id` | Deny | No sensitive data returned |
| G1 reads A's grades in L1 | `studentA.id` | Per class policy | Appropriately scoped data returned |
| G2 reads A's grades outside assigned class | `studentA.id` | Deny | No A data disclosed |

**BOLA/IDOR** is difficult to evaluate with a spider alone: the tool needs to know which IDs belong to A/B and which relationships are permitted. DAST can observe responses, yet **API tests with sample data and explicit assertions** are usually more reliable for proving object-level permissions.

### 5.4. Authorization Factors Beyond Roles

Systems also enforce **scopes/claims**, account statuses, field-level permissions, tenants, data regions, resource owners, instructor–class bindings, temporary delegations, and feature flags. Relying on a single "admin" account easily produces seemingly high coverage while **failing to test regular users' permission boundaries**.

## 6. Dimension 4 — Journey and Business State

A **journey** is a sequence of business-meaningful actions; prior steps can govern permissions and outcomes of subsequent steps.

In a hypothetical learning platform:

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Create submission
    DRAFT --> UPLOADED: Upload file
    UPLOADED --> SUBMITTED: Confirm submit
    SUBMITTED --> GRADING: Grading job
    GRADING --> GRADED: Save result
    GRADED --> [*]
```

Calling `POST /api/submissions/{id}/submit` in state `DRAFT` may succeed, whereas calling it in state `GRADED` must be rejected. If ZAP has not created a submission, lacks a CSRF token, or has not uploaded a file, the submit request may return `409` due to **invalid preconditions**, which does not prove the submit policy is secure.

### 6.1. Meaningful Journey Matrix

| Journey | Before Action | Method + Route | Role | Expected Post-Action State |
| --- | --- | --- | --- | --- |
| **J-01 Create** | No submission | `POST /api/submissions` | Student A | Creates `DRAFT` owned by A |
| **J-02 Upload** | `DRAFT` owned by A | `POST /api/submissions/{id}/files` | Student A | Sample file stored; ownership preserved |
| **J-03 Submit** | `UPLOADED` owned by A | `POST /api/submissions/{id}/submit` | Student A | Transitions to `SUBMITTED` exactly once |
| **J-04 Re-submit** | Already `SUBMITTED` | Same POST | Student A | Rejected or idempotent per contract, no duplicate/corrupt record |
| **J-05 Edit other's** | `DRAFT` owned by B | `PATCH /api/submissions/{id}` | Student A | B's data remains unchanged |
| **J-06 Grade** | `SUBMITTED` | `POST /api/submissions/{id}/grade` | Assigned instructor | Graded per policy |
| **J-07 Unauthorized grade** | `SUBMITTED` | Same POST | Student A | Not graded and state unchanged |
| **J-08 View result** | `GRADED` | `GET /api/submissions/{id}/result` | Owner/authorized instructor | Returns appropriate data fields |

A DAST scan covering only `J-08` does not prove prior state transitions are safe. Record **preconditions, action, response assertions, and server-side postconditions**.

### 6.2. Handling Asynchronous Flows

`POST /submit` may return `202 Accepted` and enqueue a job. That only confirms the system **accepted the request** per contract, not that the worker processed it properly. Always:

1. Record the submission ID and a secret-free correlation ID.
2. Poll the status API with a bounded retry limit or use an authorized test hook.
3. Verify the job transitions `SUBMITTED → GRADING → GRADED` per policy.
4. Check results, write counts, and permissions using sample data.
5. Distinguish HTTP errors, worker errors, and state-transition logic errors in reports.

Pure HTTP DAST cannot see queues/workers directly. SAST for consumer code, integration tests, and authorized internal observability complement it.

### 6.3. Sessions and Tokens Are Also State

A journey may include `anonymous → logged-in → privilege changed → logged-out`. Verify:

- Pre-login requests are denied at private endpoints.
- Session IDs are rotated on login or privilege elevation per design.
- Expired cookies/tokens are rejected.
- Logout invalidates the session server-side; replaying the old session on a test account no longer grants access.
- CSRF tokens or re-authentication apply to sensitive actions when architecture requires them.

A scan running with a **single static valid cookie** misses most session-lifecycle journeys.

## 7. Defining Coverage Levels to Avoid Ambiguous Reporting

For each **test case** in the planned set, record two types of information: progression level achieved and conclusion status.

### 7.1. Progression Levels

| Level | Meaning | Example Evidence |
| --- | --- | --- |
| **Discovered** | Tool or inventory knows the route/method | Present in OpenAPI or ZAP Sites tree |
| **Reachable** | Request can reach target functionality in the right context | Not merely returning login page or wrong redirect |
| **Exercised** | Scenario ran with planned role, inputs, and preconditions | Request/response, fixture ID, timestamp |
| **Asserted** | Compared against expected behavior, including data state | Test assertions for permissions, status, body, state |
| **Verified** | Conclusion checked with sufficient evidence and clear reviewer/criteria | Verified pass/fail result or reproduced finding |

Never assume **Verified = zero vulnerabilities**. A verified test case can **fail by uncovering a real bug**; it still counts as verified for coverage while being a finding requiring remediation.

### 7.2. Insufficient-Coverage Statuses

- **Not-tested:** in-scope case not yet executed.
- **Blocked:** login/OTP, missing fixtures, environment errors, or CSRF prevented test from reaching target.
- **Partial:** only part of the journey ran or postconditions remain unverified.
- **Out-of-scope:** not authorized for testing; confirmed by owner.
- **Not-applicable:** combination unsupported by contract or absent in this build.
- **Scan-failed/incomplete:** tool error, timeout, or incomplete import/crawl.

A `Blocked` case **must not be counted as Passed**; a `Not-applicable` case may only leave the denominator with documented rationale and reviewer sign-off, never merely to inflate ratios.

## 8. Building the Route × Method × Role × Journey Matrix

In practice, avoid massive tables created by multiplying every role against every endpoint. Build **risk- and validity-driven cases**. Give each case a stable identifier, for example:

| Case ID | Route + Method | Role / Target Object | Journey/State | Control to Verify | Level |
| --- | --- | --- | --- | --- | --- |
| **C01** | `GET /api/me` | Guest | Anonymous | No data disclosed | Verified |
| **C02** | `GET /api/me` | Student A | Logged in | Returns A's exact identity | Verified |
| **C03** | `GET /api/students/{id}/results` | A / B's data | GRADED | Deny BOLA | Asserted |
| **C04** | Same GET route | Teacher G1 / class L1 | GRADED | Allowed for assigned class | Exercised |
| **C05** | Same GET route | Teacher G2 / class L1 | GRADED | Denied outside assigned class | Not-tested |
| **C06** | `POST /api/submissions/{id}/submit` | A / A's submission | UPLOADED | Correct state transition | Verified |
| **C07** | Same POST route | A / A's submission | GRADED | Reject invalid re-submission | Blocked |
| **C08** | `PATCH /api/submissions/{id}` | A / B's submission | DRAFT | Does not mutate B's data | Partial |
| **C09** | `DELETE /api/submissions/{id}` | Guest | DRAFT | Does not delete data | Not-tested |
| **C10** | Grading worker | Service account | SUBMITTED | Processes only authorized jobs | Integration test planned |

**C10 is not an HTTP DAST case**; keep it in the overall traceability matrix while removing it from the **HTTP DAST denominator** and assigning it to the appropriate test layer. This prevents unfairly counting a non-HTTP-scannable component as a ZAP failure.

### 8.1. Minimal Test Case Record

```yaml
case_id: "C08"
asset: "learning-api-staging"
method: "PATCH"
route: "/api/submissions/{id}"
persona: "student-A"
target_fixture: "submission-owned-by-student-B"
journey: "submission-edit"
precondition:
  state: "DRAFT"
  owner: "student-B"
expected:
  authorization: "deny"
  target_unchanged: true
priority: "high"
coverage:
  discovery: true
  reachable: true
  exercised: true
  asserted: false
  verified: false
  status: "partial"
evidence:
  request_ref: "redacted-run-reference"
  response_ref: "redacted-run-reference"
  state_check: "pending"
owner: "application-security-team"
```

This is **hypothetical data**, not a real scan report. Tokens, cookies, and personal data must be replaced with sanitized reference IDs; fixtures are reset between runs so results remain independent.

## 9. Computing and Interpreting Coverage with the Right Denominators

### 9.1. Counting Over Approved Valid Cases

Let `N` be the number of in-scope, risk-selected, approved cases. `Not-applicable` or `Out-of-scope` cases are tracked separately rather than silently added to or removed from the denominator. For example, with **24 meaningful HTTP DAST cases**:

- 24 cases planned and in scope.
- 22 cases have route/method entries in the inventory.
- 20 cases sent requests to the actual function (`Exercised`).
- 15 cases ran with valid assertions (`Asserted`).
- 13 cases became `Verified` after evidence review.

When levels are nested over the **same 24-case set**:

\[
\text{Discovery coverage}=\frac{22}{24}\times100\%\approx91.7\%
\]

\[
\text{Execution coverage}=\frac{20}{24}\times100\%\approx83.3\%
\]

\[
\text{Assertion coverage}=\frac{15}{24}\times100\%=62.5\%
\]

\[
\text{Verified coverage}=\frac{13}{24}\times100\%\approx54.2\%
\]

These ratios are **illustrative examples**, not metrics from an actual application. They show that reporting only **91.7% discovery** can mislead the team about real verification: only about **54.2%** of cases were verified.

### 9.2. Counting Routes Separately from Role/Journey Cases

If there are 10 route–method pairs and ZAP knows 8 pairs, `route–method discovery` is `8/10`, **not `22/24`**. The two metrics have **different denominators and purposes**:

| Metric | Denominator | What It Proves | What It Does Not Prove |
| --- | --- | --- | --- |
| Route coverage | Expected in-scope route templates | Completeness of entry-point list | Right HTTP method or permissions |
| Route–method coverage | Supported route–method pairs | Which operations were discovered | Whether roles/states were tested |
| Role/ownership coverage | Approved authorization cases | Whether role/object boundaries were tested | Whether prior workflow steps ran |
| Journey coverage | Precondition-dependent scenarios/transitions | Multi-step flows tested | Every injection check on every parameter |
| Verified scenario coverage | Target cases needing verification | Evidence for specific controls | Absence of flaws outside the case set |

### 9.3. Risk-Based Weighting

When there are many low-sensitivity endpoints and one critical admin endpoint, raw counts can mislead. A supplementary metric can be used:

\[
\text{Risk-weighted coverage}
=\frac{\sum_{i\in\text{verified}}w_i}
{\sum_{i\in\text{in-scope}}w_i}\times100\%
\]

Where `w_i` is an **internally pre-approved weight**, e.g., 3 for highly sensitive, 2 for medium, and 1 for low. This is **not CVSS or exploitability probability**. Report both unweighted and weighted metrics and disclose how `w_i` was chosen; never alter weights after seeing results to make metrics look better.

An unexecuted high-risk case must be prioritized for follow-up rather than "offset" by dozens of low-risk cases.

## 10. Using ZAP to Gather Practical Evidence

### 10.1. Distinguishing ZAP's Coverage Sources

| Mechanism | Contribution | Limitation |
| --- | --- | --- |
| **Passive scan** | Evaluates observed responses/headers/cookies | Does not prove active testing of parameters |
| **Traditional spider** | Discovers web links and routes | Struggles with unlinked routes and JS journeys |
| **AJAX spider** | Discovers dynamic UI via browser interaction | Still depends on roles, states, and UI flows |
| **OpenAPI/GraphQL import** | Populates operations into inventory/scan when supported | Does not supply business fixtures or per-object permissions |
| **Context/Users/Authentication** | Maintains scope and login state for protected routes | Misconfiguration can redirect all requests to login |
| **Active scan (authorized)** | Tests security classes requiring runtime payloads/behavior | Can mutate data, add load; does not understand business permissions |
| **Manual/API tests** | Verifies journeys, roles/tenants, and states with clear expectations | Requires human design and test-data maintenance |

A route appearing in ZAP's Sites tree normally proves only `discovered`. To mark case C08 `exercised`, a `PATCH` request must actually execute as Student A against Student B's record while `DRAFT`, with response recorded; to mark `verified`, B's record must also be confirmed **unchanged**.

### 10.2. Before Trusting Authenticated Scan Results

Verify:

1. Context contains only **authorized** hosts and paths.
2. Sample accounts are configured with the right roles, tenants, privileges, and data.
3. Login/session flow actually works; `/api/me` returns the right account rather than a login page.
4. Sessions do not silently expire mid-scan; tokens/CSRF tokens are handled properly.
5. Feature-flagged routes are labeled with activation preconditions documented.
6. No redirects go out of scope; credentials are never sent to other environments.
7. Active scans run strictly within approved scope and load, with test data and rollback capability.

**A technically successful scan** does not mean login worked or journeys completed. If most requests return `302` to login or `403` from bad CSRF tokens, report `coverage-blocked` instead of `passed`.

### 10.3. Should Every Method Be Scanned?

Do not blindly fire `DELETE`, `PUT`, `PATCH`, or sensitive `POST` requests to "reach 100%". Design fixtures, state-reset steps, least-privilege roles, rate caps, and stop conditions. For deletion or bulk-export endpoints, prefer API/integration tests in an isolated, recoverable environment. Unapproved endpoints are marked `out-of-scope` with the decision owner recorded.

## 11. Writing Assertion-Backed Test Cases

A quality case separates **preconditions**, **action**, **postconditions**, and **observation method**.

### 11.1. Authorization Case: Student A Cannot Edit B's Submission

**Precondition:** `submission-B-001` belongs to B in `DRAFT` state. Student A is logged into the right test environment. The API supports PATCH.

**Illustrative execution** using an authorized test request:

```http
PATCH /api/submissions/submission-B-001 HTTP/1.1
Host: staging.learning.example.test
Authorization: Bearer <student-A-test-token>
Content-Type: application/json

{"title":"Title from unauthorized test"}
```

**Expectation:** API rejects per contract (typically `403` or `404`), **leaving B's title unchanged**. If the response is `403` yet the data still updates due to faulty transaction handling, the control still fails.

**Evidence:** test request ID, role, synthetic fixture ID, redacted status/body, and B's submission state before/after. Never store original bearer tokens.

### 11.2. State Case: Re-Submitting a Graded Submission

**Precondition:** A's submission is `GRADED`. Send `POST /submit` as owner A. Verify no re-grading event is emitted, scores are not overwritten, and state stays per policy. A lone `409` response is meaningful only if the submission was truly `GRADED` and the endpoint actually processed the request.

### 11.3. Session Case: Revoked Token

**Precondition:** create a session with a test account, log out, and verify server-side revocation. Replay a request with the old **self-provisioned test session ID**; expect access denial. Never use real sessions from other people and never publish cookies.

### 11.4. Asynchronous API Response Case

**Precondition:** a submission with defined state and sample data. Send the job-creation request; if `202` returns, poll the status endpoint up to a bounded retry count. Conclude only after observing the transition or verified error—never assume `202` means the business work succeeded.

## 12. False Positives, False Negatives, and Coverage Gaps

### 12.1. Properly Distinguishing Three Phenomena

| Phenomenon | Example | How to Handle |
| --- | --- | --- |
| **False positive** | ZAP alerts on a vulnerability, yet independent verification proves proper controls eliminate the reported risk | Document refuting evidence, scope, and reviewer; never merely say "tests passed" |
| **False negative** | A confirmed flaw exists in a scenario within scanner/rule scope yet goes unreported | Analyze config, scan flow, rules, test data, and update tests |
| **Coverage gap** | Endpoint unseen by crawler, login failed, missing role, or missing state | Mark `not-tested/blocked`, supplement inventory/fixtures, or assign right test type |

A **BOLA** flaw caught by an API test yet missed by a generic ZAP active scan may be a **business-logic test gap**, not necessarily a false negative in a ZAP rule never designed to understand record ownership. Similarly, SAST flagging risky code that DAST never reached does not prove SAST is wrong.

### 12.2. Practices That Create False Coverage Confidence

- Measuring only the percentage of URLs seen by a spider, ignoring HTTP methods.
- Testing routes with an admin account and treating student roles as tested.
- Using one ID owned by A for all tests without testing B's resources.
- Failing to seed state/fixtures beforehand so every flow fails at validation.
- Treating HTTP status as the sole criterion without checking server postconditions.
- Counting `out-of-scope` and `not-applicable` as passed to inflate percentages.
- Using `0 High alerts` as a coverage metric instead of asserted case counts.
- Counting queues/workers as ZAP-scanned merely because the job-creation API returned `202`.
- Aggregating results across builds or environments into one generic ratio unlinked to commits.

## 13. Using SAST and Integration Tests to Supplement Route Coverage

### 13.1. SAST Sees What DAST Misses

For Java/Spring apps, inspecting Controller mappings and code paths into Services/Repositories can uncover:

- Routes present in code yet missing from spiders/API specs.
- Branches handling risky inputs even when the UI never opens them.
- Controllers using `@PostMapping` or `@PatchMapping` where inventory listed only GET.
- Non-HTTP entry points: queue consumers, scheduled jobs, CLIs, or file importers.
- `request → service → SQL/shell/file/HTTP client` paths needing Semgrep/CodeQL rules.

**Limitation:** SAST does not prove a route is deployed, permitted by the gateway, or reachable by users. Cross-check **commit/build/runtime** with DAST.

Example exploratory SAST run on an authorized repository:

```bash
semgrep scan --config auto --json --output semgrep-results.json .
```

Select rules and configs matching the language/framework, recording version, scope, and analysis limits. CodeQL requires a database/build containing the target modules and query suite; `0 findings` does not directly measure route–role–journey coverage.

### 13.2. API/Integration Tests Verify Postconditions

Example authorization test using Spring Security Test (illustrative code requiring project-specific fixtures/imports):

```java
@Test
@WithMockUser(username = "studentA", roles = "STUDENT")
void studentA_cannot_read_studentB_result() throws Exception {
    mockMvc.perform(get("/api/students/{id}/results", studentBId))
           .andExpect(status().isForbidden());
}
```

This example assumes the app returns `403`; if the contract returns `404` to hide object existence, adjust the assertion. Also verify no data leaks and ensure security filters/middleware **are actually loaded** in the test.

**Do not assume MockMvc tests prove staging reverse-proxy or gateway configurations.** The two perspectives complement each other: unit/integration tests guard internal business logic, while DAST tests behavior through external entry points.

## 14. Integrating the Coverage Matrix into CI/CD

A solid pipeline tracks **planned cases** per release and stores execution results with evidence, rather than relying on dashboards showing raw URL and alert counts.

### 14.1. Tiered Test Execution

| Stage | Recommended Scope | Pass Criteria |
| --- | --- | --- |
| **Pull request** | Semgrep/CodeQL SAST, unit/integration authz and state tests, API contract diff checks | No new routes/methods omitted from inventory; critical tests actually run |
| **Post-build/staging deploy** | Import OpenAPI into ZAP, targeted spider, passive scan, auth smoke tests | Right host/commit; authenticated routes reachable |
| **Security API regression** | Sensitive role–object–state cases: student A/B, instructor, test admin | Response assertions and postconditions verified |
| **Scheduled advanced DAST** | Approved active scan, complex scenarios, and data-driven APIs | Non-destructive to data; coverage and findings triaged |
| **Workers/batches** | Dedicated SAST and consumer/queue tests | Never misreported as HTTP DAST |
| **Post-remediation** | Finding reproduction test and re-scan | Root cause verified fixed without losing coverage |

### 14.2. Governing Quality Gates

Separate **scan health**, **coverage**, and **vulnerability results**:

1. **Scan health:** ZAP ran cleanly, stayed in scope, and avoided session expiration/timeouts yielding empty scans.
2. **Coverage gate:** high-priority cases must be `Exercised` and asserted; `Blocked` cases require an owner and reason rather than auto-passing.
3. **Security gate:** verified findings evaluated per risk and policy; suspicious alerts triaged rather than equated with confirmed flaws.

Sample summary report:

```yaml
assessment:
  service: "learning-api-example"
  environment: "staging"
  commit: "commit-under-test"
  in_scope_cases: 24
  discovered_cases: 22
  exercised_cases: 20
  asserted_cases: 15
  verified_cases: 13
scan_health:
  zap_completed: true
  authenticated_paths_reachable: true
coverage:
  high_priority_blocked:
    - "C07"
  not_tested:
    - "C05"
    - "C09"
findings:
  confirmed: 1
  needs_investigation: 2
  false_positive: 1
limitations:
  - "Submission worker tested separately by integration suite"
  - "Teacher G2 role not exercised in this run"
next_actions:
  - "Prepare graded submission fixture for C07"
  - "Run teacher G2 authorization scenario"
```

These numbers are **illustrative**. CI dashboards or reports must link every metric to verifiable case lists; avoid posting a single coverage figure without evidence and calculation criteria.

### 14.3. Metrics to Track Over Time

- New route–method pairs vs. previous release; routes lacking assigned owners.
- Coverage ratios by `role/tenant`, `journey/state`, and `verified` level with disclosed denominators.
- Count of high-priority `blocked/not-tested` cases and time waiting on fixture/config fixes.
- Rate of scans maintaining full authentication without redirecting to login.
- Verified findings count, confirmed false positives, and triage/remediation time.
- Surface outside HTTP DAST: workers, webhooks, batches, and undeployed paths.

Do not set a 100% target over meaningless combinations; aim for **100% of critical cases in a purposefully scoped target set**, while explicitly documenting remaining limits.

## 15. Exercise: Evaluating Coverage of a Scan Run

Suppose a team has **6 route–method pairs** in scope (all examples):

| ID | Route + Method | Required Roles/Journeys | Outcome |
| --- | --- | --- | --- |
| R1 | `GET /api/me` | Guest + Student A | Both cases Verified |
| R2 | `GET /api/students/{id}/results` | A views A; A views B; Teacher G1 views L1 | A/A Verified; A/B Asserted; G1 Not-tested |
| R3 | `POST /api/submissions` | Student A creates `DRAFT` | Verified |
| R4 | `POST /api/submissions/{id}/submit` | A submits `UPLOADED`; A tries submitting `GRADED` | UPLOADED Verified; GRADED Blocked by missing fixture |
| R5 | `PATCH /api/submissions/{id}` | A edits B's submission | Discovered, not Exercised |
| R6 | `DELETE /api/submissions/{id}` | Test admin deletes fixture | Out-of-scope per owner decision for this cycle |

**Question 1:** Can we report "5/6 routes scanned safely"?

**Answer:** No. R5 is only discovered, R4 lacks the GRADED state, R2 lacks the instructor role; R6 is out of scope for a reason and cannot be assumed safe. Distinguish the route–method list from conditional test cases, and state the exact criteria for "scanned".

**Question 2:** For R2, why are three cases needed for one GET route?

**Answer:** Because permissions differ by record and class. Succeeding as A on A's resource does not prove A cannot read B or that instructors are properly restricted to their classes.

**Question 3:** If R4 returns `409` on a graded submission, is it Verified?

**Answer:** Not if the `GRADED` fixture was never created or the request was not verified reaching the endpoint in that state. Mark `Blocked` and plan test-data creation.

**Question 4:** Can adding CodeQL make R5 Verified?

**Answer:** Not automatically. CodeQL can locate missing permission checks in code, yet cannot replace executing `PATCH` as Student A against B's record; API/integration tests and postcondition assertions are required.

**Question 5:** If the team wants weighted coverage, what must be done first?

**Answer:** Approve per-case risk weights **before the scan**, disclose the denominator, and keep unweighted metrics alongside to avoid gaming reports instead of improving security.

## 16. Pre-Handoff Coverage Evaluation Checklist

- [ ] Inventory includes assets, hosts/origins, API versions, route templates, and owners.
- [ ] Reconciled routes across API specs, gateways, Spring/app code, and ZAP-observed requests.
- [ ] Each route lists supported HTTP methods; never collapsed GET, POST, PATCH, DELETE into one check.
- [ ] Test accounts exist for required roles, classes/tenants, permissions, and A/B resources.
- [ ] Critical journeys represented as explicit states and preconditions.
- [ ] Each case has a stable ID, action, response assertions, and data postconditions.
- [ ] Distinguishes `Discovered`, `Reachable`, `Exercised`, `Asserted`, and `Verified`.
- [ ] `Blocked`, `Partial`, `Not-tested`, `Out-of-scope`, and `Not-applicable` cases include reasons and owners.
- [ ] Verified ZAP actually logged in, maintained sessions, and reached protected routes.
- [ ] Active scans run strictly in approved scope with recoverable data and impact limits.
- [ ] Non-HTTP-DAST components (queues, workers, scheduled jobs) have dedicated SAST/API/integration tests.
- [ ] Coverage ratios disclose denominators, environment, commit, roles, states, and weighting rules.
- [ ] Never used "0 alerts" as proof substituting for coverage and business authorization checks.
- [ ] Report includes triaged findings, sanitized evidence, gaps, and next actions.
- [ ] CI/CD distinguishes incomplete scan, incomplete coverage, and verified security findings.

**Key Takeaway:** Meaningful DAST coverage is not **"how many URLs a crawler listed"**, but **how many critical operations were tested in the right roles and states with evidence of behavior and access control**. Evaluating by route, method, role, and journey exposes what is missing; combining ZAP, Semgrep, CodeQL, and API/integration tests narrows gaps, verifies alerts, and builds trustworthy CI/CD quality gates.
