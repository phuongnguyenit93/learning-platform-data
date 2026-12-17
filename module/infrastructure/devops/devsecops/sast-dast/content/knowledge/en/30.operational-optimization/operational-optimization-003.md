# Optimizing DAST Using Seed URLs, Valid Data, and Guided Test Flows

## Learning Objectives

After completing this lesson, you will be able to:

- Explain why DAST can fail to discover routes, states, or security flaws even when the tool sends thousands of requests.
- Select **seed URLs** representing useful starting points, defining access preconditions, principal, method, and permitted scope for each seed.
- Prepare **valid data with clear ownership and business states**, so crawlers/scanners do not get stuck in validation errors, empty pages, or incomplete workflows.
- Design **guided test flows** for multi-step web/API applications: login, fixture creation/provisioning, search, detail view, controlled state transition, verification, and cleanup.
- Combine appropriate **OWASP ZAP** capabilities such as Contexts, URL import, OpenAPI import, browser/proxy, Spider/AJAX or Client Spider, sessions, and authentication checks depending on version/add-ons.
- Distinguish optimizing **attack surface discovery** from optimizing **verification depth of a security hypothesis**, avoiding the assumption that "more URLs" means "fewer vulnerabilities."
- Constrain side-effecting activities, scan rate, accounts, and environments; record **NOT_TESTED, BLOCKED_AUTH, BLOCKED_SCOPE, or INCONCLUSIVE** when valid evidence is absent.
- Design measurements for route coverage, operation coverage, state coverage, actor–object coverage, seed effectiveness, and scan reliability.
- Integrate seed/data/workflow preparation into CI/CD alongside SAST signals from **Semgrep and CodeQL** and DAST from **ZAP** on the exact artifact.
- Practice prioritizing seeds, creating fixtures, verifying flows, analyzing results, and resolving causes of false-green scans.

## 1. Why Optimize DAST by Path and State?

In module **DEVSECOPS_SAST_DAST**, **SAST** tools like Semgrep/CodeQL inspect source code to pinpoint areas needing review; **DAST** tools like OWASP ZAP test the **running** application via requests and responses within authorized scope. DAST can only observe behaviors that it **actually reaches and triggers in the right state**.

Suppose a reporting application in staging exposes:

~~~text
GET /                         Public homepage
GET /login                    Login page
GET /app/reports              SPA page requiring a session
GET /api/reports              List of reports belonging to principal
GET /api/reports/{id}         View a report with owner and tenant
GET /api/reports/{id}/export  Export results, may create file/resource
POST /api/reports/search      Filtered query, JSON request body
POST /api/reports             Create report (has side effects)
PATCH /api/reports/{id}       Modify report (has side effects)
DELETE /api/reports/{id}      Delete report (dangerous)
~~~

If a crawler merely starts at **GET /** and follows HTML links, it may see the login page, JavaScript assets, and a few public routes, yet **never send a valid filtered query or reach a specific record belonging to a logged-in user**.

A report with thousands of requests where most return **401, 302 to /login, 400 validation error, or 200 HTML of the SPA shell** can be worth far less than a small set of requests that accurately reach 20 priority operations under the right identity and state.

### 1.1. Three Levers of This Lesson

| Lever | Question Answered | Example |
|---|---|---|
| **Seed URL** | Where does discovery start? | /app/reports, /api/reports/RPT-A |
| **Valid data** | With what request does the app pass validation and enter real logic? | RPT-A owned by MEMBER_A, valid date filter |
| **Guided flow** | What must happen before the next step takes effect? | Login A → select report → view detail → check B's access |

These three factors **complement** one another: seeding a private route without logging in accomplishes little; logging in without any records returns an empty list; having a record without running business-state setup steps still leaves workflow-dependent endpoints untestable.

### 1.2. DAST Optimization Flow

~~~mermaid
flowchart TD
    A[Scope, assets, and testing authorization] --> B[Inventory endpoints and states]
    B --> C[Select purposeful seed URLs]
    C --> D[Provision test users and valid data]
    D --> E[Configure Context, auth, and session]
    E --> F[Positive controls verify right route/user]
    F --> G{Reached real workflow?}
    G -->|No| H[BLOCKED or fix fixture/seed/auth]
    G -->|Yes| I[Guided crawl / test flow within scope]
    I --> J[Monitor requests and state coverage]
    J --> K[Review DAST findings + correlate SAST]
    K --> L[CI gate and cleanup]
~~~

**Do not speed up or expand active scans to compensate for bad test data.** When a test returns 400, 401, or 403, determine whether that is **intended security behavior to measure** or **missing test setup preconditions** before continuing.

### 1.3. Optimization Does Not Mean Bypassing Controls

DAST optimization is not:

- Crafting payloads to bypass validation, CAPTCHA, or production MFA.
- Using multiple credentials or brute-force to discover private routes.
- Expanding targets to IdP domains, payment providers, or third parties.
- Running dangerous POST/PATCH/DELETE operations on real data.
- Creating unlimited accounts or invoices just so crawlers see more pages.
- Altering a production user's privileges for testing convenience.
- Marking PASS when seeds were sent without reaching the intended endpoint or state.

**Proper optimization** ensures every authorized request has **clear purpose, verifiability, detection value, and explicit operational cost**.

## 2. Prerequisites: Scope, Environment, and Safety Budget

### 2.1. A Safe Sample Environment

This lesson uses **reports.staging.example.test** as a hypothetical address; no instructions target real systems. The testing team may operate only after securing application and data owner approval.

~~~text
Environment: isolated staging, no customer data
Base URL: https://reports.staging.example.test
Target build: reports-api@c120
Allowed principals: MEMBER_A, MEMBER_B, QA_VIEWER
Fixtures: RPT-A, RPT-B, RPT-DRAFT
Allowed for initial scan:
  GET /api/me
  GET /api/reports
  GET /api/reports/{fixtureId}
  POST /api/reports/search with approved read-only body
Not allowed for automated crawl:
  DELETE, admin reset, payment, bulk export, email/SMS sending
Rate/concurrency/time: approved by system owner
Stop conditions: 429, abnormal 5xx spike, lockout, identity mismatch,
  out-of-scope host, real data detected, unexpected side effects
~~~

**POST can be business read-only** (like search), yet must not be assumed safe solely from its endpoint name; verify app behavior. Conversely, a **poorly designed GET can still cause side effects**. Evaluate actual behavior, not just the HTTP method.

### 2.2. Pre-Scan Responsibility Matrix

| Role | What to Confirm |
|---|---|
| Service owner | Host/build, allowed routes, test data, load thresholds, and stop rules |
| Security/DAST reviewer | Threat model, priority seeds, impact level, evidence, and triage workflow |
| Dev/QA | Test fixtures, API contracts, business states, positive/negative controls |
| CI/Platform | Runners, network policies, secret stores, reports, artifact provenance |
| Data owner (if applicable) | No real PII; retention, cleanup, and rollback |

Never infer active scan permission simply from having a valid account: **permission to use an application differs from permission to run high-volume automated security tests**.

### 2.3. Impact-Reduction Plan

A lab process should include:

1. A **dedicated test ring** or sufficiently isolated staging with health monitoring.
2. Limited numbers of accounts/objects in a lab-specific namespace.
3. Create, update, and delete actions allowed only via **controlled harnesses with verified cleanup**; default DAST operations favor read-only.
4. Rate, concurrency, and retry limits agreed with the system owner.
5. Immediate stop on lockout, sustained 429/503 responses, or non-fixture data.
6. No raw sessions/tokens in shared reports; restrict artifact access.
7. Defined stop criteria and **post-run credential revocation, fixture deletion, and impact verification**.

Even a crawler using passive detection rules generates network traffic by traversing links; never equate **passive scan** with **zero system impact**.

## 3. What Are Seed URLs and How to Select Them Purposefully

### 3.1. Seeds Are Not "The Longer the URL List, the Better"

A **seed URL** is a known starting point given to a crawler/test workflow to guide discovery into a specific area or application state. Seeds can be:

- An HTML page / SPA route to trigger valid navigation.
- An API endpoint with method and parameters supplied via a sample request.
- A detail route for an existing fixture object.
- A post-login entry point for a specific permission group.
- The entry point of a workflow with defined follow-on steps.

**A bare seed URL does not fully describe an HTTP operation.** `POST /api/reports/search` requires **method, content type, body, credentials, and valid data**, not just a URL string; a crawler should not be expected to guess all values.

### 3.2. Seed Categories

| Seed Type | Purpose | Prerequisites |
|---|---|---|
| Public navigation | Discover public routes and static links | Approved host/scope |
| Authenticated landing | Enter private areas | Valid user session, verified identity |
| Object-detail | Trigger object-access logic | Fixture with ID/owner/tenant, actor rights |
| API-operation | Send schema-valid method/body/headers | API contract and valid test case |
| State-transition | Reach states existing only after multiple steps | Fixtures and authorized sequence |
| Error/negative control | Test denial without leaking data | Test identity, expected policy, no side effects |

Seed selection should reflect **route/value** rather than random sitemap picks. For instance, **/api/reports/RPT-A** should let MEMBER_A GET successfully; scanning it as MEMBER_B is a **negative authorization test**, not normal discovery for B.

### 3.3. Seed Catalogue with Provenance

A managed seed table prevents misruns:

| ID | URL/Operation | Role | Data Prerequisite | Test Value | Risk/Impact |
|---|---|---|---|---|---|
| S01 | GET /app/reports | MEMBER_A | Valid session | SPA navigation | Low if read-only |
| S02 | GET /api/reports | MEMBER_A | At least 1 A report | List API, filtering | Low |
| S03 | GET /api/reports/RPT-A | MEMBER_A | RPT-A owned by A | Detail, authorization | Low |
| S04 | POST /api/reports/search | MEMBER_A | Body with valid period/criteria | API request body, validation | Read-only per lab contract |
| S05 | GET /api/reports/RPT-A | MEMBER_B | B has no sharing grant | Negative owner control | Low, isolation test |
| S06 | GET /api/reports/RPT-A/export | MEMBER_A | RPT-A ready | Export logic | **Needs side-effect/rate review** |

S06 is not automatically permitted merely by appearing in the catalogue; it needs explicit **approval** and impact assessment. In practice, add target build, expected response, owner, policy status, and fixture link to the catalogue.

### 3.4. Prioritizing Seeds by Coverage Yield

A sensible sequence:

1. **Health/identity seed** to verify host and session.
2. **Authenticated landing/list** with valid data to open navigation paths.
3. **Details/operations** for high-risk in-scope features.
4. **Role/tenant negative controls** backed by fixtures.
5. **Stateful workflow seeds** for business paths missed by crawlers.
6. **Edge/rare routes** once core flows are stable.

Do not wait until step 6 to act on a critical evidenced security issue; this ordering is simply guidance for efficient **initial discovery**.

### 3.5. Route Templates vs Seed Instances Are Not the Same

~~~text
API template: GET /api/reports/{reportId}
Seed instance: GET /api/reports/RPT-A
User: MEMBER_A
Fixture: RPT-A owned by MEMBER_A, tenant T1, state READY
Expected: HTTP 200 + JSON matching reportId/owner/tenant
~~~

An OpenAPI route template establishes that **the operation exists**; it does not ensure the scanner can invoke the endpoint if `{reportId}` lacks a valid value. A seed instance with a real lab ID clears 404s and exercises business logic.

At the same time, avoid **guessing IDs or enumerating real objects**. In authorization testing, use only created and approved fixture IDs; never probe customer ID lists.

### 3.6. Normalizing URLs Without Losing Semantics

When a seed catalogue grows large, distinguish:

- Two URLs differing only in harmless tracking parameters may collapse to one scan route.
- Two URLs differing in **tenant, reportId, or filter** may represent distinct business states and must not be merged blindly.
- Different HTTP methods on the same path are **distinct operations**.
- Requests to the same URL under different actors may be **independent authorization test cases**.
- Query strings can determine returned data: `/api/reports?status=READY` differs from `/api/reports?status=DRAFT`.

For example, do not make path `/api/reports/{id}` the sole key for all tests. To avoid combinatorial explosion, group by:

~~~text
Operation key:
  GET /api/reports/{id}
State class:
  READY or DRAFT
Actor class:
  OWNER, SAME_TENANT_NON_OWNER, OTHER_TENANT
Fixture:
  RPT-A, RPT-DRAFT ...
~~~

This lets you compare coverage by **behavior class** instead of multiplying arbitrary combinations.

## 4. Sourcing Seeds from Trusted Inputs and Verifying Scope

### 4.1. Useful Seed Sources

| Source | What It Provides | What to Verify |
|---|---|---|
| Approved OpenAPI 3.x | Paths, operations, schemas, parameters, request bodies | Spec matches deployed revision; server URL/operations authorized |
| Lab HAR or proxy History | Real post-login requests, queries/bodies/headers | Check for cookies/tokens/PII; redact secrets before sharing |
| Guided UI navigation | SPA routes, role-based menus, detail links | Actor, JS state, which routes cause side effects |
| Integration/API tests | Methods, object IDs, data, expected assertions | Data fixtures actually exist; suite matches build |
| Internal route registry/service catalog | Operations rarely surfaced in UI | Version, owner, and approved scope |
| Threat models and SAST findings | Priority sinks/handlers to check | Whether runtime routes reach that code and versions match |
| Lab API gateway access logs | Commonly invoked routes | Never read customer data; logs do not grant scan permission |

**Never pull API schemas, proxy logs, or credentials from out-of-scope environments.** Seed sources fed into ZAP must be reviewed under data-security policies.

### 4.2. OpenAPI Import Supplies Routes, Not Workflows

ZAP can support OpenAPI import via add-ons/API/Automation Framework depending on version. When using it:

1. Verify available **add-ons/importers** and syntax for the running version.
2. Use an **approved spec** matching the exact service and build.
3. Check the **servers** field does not point to production or out-of-scope hosts.
4. Map security schemes to authorized test identities; never assume `security: bearerAuth` logs in automatically.
5. Supply valid **example/default/fixture values** for paths/bodies via supported tool/harness mechanisms.
6. Exclude unauthorized side-effecting operations by job policy, not URL strings alone.
7. Measure actual requests and responses, distinguishing **imported operations** from **validly executed operations**.

Example simulated schema fragment:

~~~yaml
openapi: 3.0.3
info:
  title: Reports API Lab
  version: 1.0.0
servers:
  - url: https://reports.staging.example.test
paths:
  /api/reports/{reportId}:
    get:
      operationId: getReport
      parameters:
        - in: path
          name: reportId
          required: true
          schema:
            type: string
          example: RPT-A
      responses:
        '200':
          description: Report visible to the caller
        '403':
          description: Forbidden
        '404':
          description: Not found or intentionally hidden
~~~

This is an **incomplete sample OpenAPI spec, not production-ready**; real specs need proper security schemes and schemas. `example: RPT-A` only documents sample test data—it **does not guarantee** ZAP will pick or send that example across every configuration. Always verify actual requests after import.

### 4.3. Proxy/Browser Recording: Useful Yet Full of Traps

A tester can browse the lab app through the ZAP proxy to capture:

~~~text
GET /app/reports
GET /api/me
GET /api/reports?status=READY
GET /api/reports/RPT-A
POST /api/reports/search   (approved body)
~~~

Benefit: captures **real URLs, headers, and valid flows** that naive crawlers miss. However:

- Ensure the browser uses a **test account**.
- Do not record personal browsing on out-of-scope systems.
- Redact **Cookie, Authorization, Set-Cookie, CSRF/nonce, personal data** before sharing artifacts.
- Do not treat a recording with expired bearer tokens as a long-lived reusable workflow.
- Separate browser-generated requests from requests actively sent by ZAP.
- Re-verify **session/role** when replaying in CI.

**HAR files can hold secrets and private data**: never commit raw HARs from real logins to repositories.

### 4.4. Guided Browsing Over Random Crawling

In an SPA, routes may appear only when:

~~~text
Login A
  -> Open Reports
  -> Select Status "Ready"
  -> Select report RPT-A
  -> Open Details panel
  -> Load metadata panel
~~~

A generic spider might reach `/app/reports` yet miss tabs, selectors, or XHR calls triggered by interactions. **Guided browsing** via an approved browser test/harness observes requests in the right state; ZAP can then analyze **in-scope** traffic as supported.

If choosing ZAP AJAX/Client Spider or browser-based workflows, verify add-ons, sessions, interaction limits, and actual discovery mechanics. Never assume a crawler automatically solves every state transition, approval workflow, or custom input.

### 4.5. Prioritize by Risk Instead of Treating All Routes Equally

Suppose there are 100 routes:

~~~text
45 static or public-info routes
20 private report-read routes
15 edit routes in test environment
10 admin routes
10 third-party integration routes
~~~

In a short test window, pushing static routes to 100% coverage first may be worth less than verifying **owner/tenant guards** on the 20 private routes. Still, never probe the 10 admin or integration routes without authorization.

Illustrative prioritization criteria:

| Criterion | High When... |
|---|---|
| Exposure | Route is public or reachable by many principals |
| Data impact | PII, secrets, or critical resource mutations |
| SAST finding | Suspected source-to-sink path with a runtime route |
| Access control | Requires owner/tenant/role enforcement |
| Safe testability | Sufficient fixtures, methods, and rollback exist |
| Coverage gap | Critical route missed because crawlers haven't reached it |

Criteria only guide **what to test first**, never replacing scope approval and risk analysis.

## 5. Valid Data Is a Prerequisite for Testing Deep Logic

### 5.1. Why Data Setup Changes Outcomes

Suppose the search API requires:

~~~json
{
  "status": "READY",
  "fromDate": "2026-11-01",
  "toDate": "2026-11-30",
  "page": 0,
  "size": 10
}
~~~

If the scanner sends a body missing `status`, inverted dates, or requests under an account with zero reports, the app may only hit the **validation handler** or return an empty list without reaching the target query/service. An HTTP 400 **can be an expected negative validation test**, yet must not count as positive coverage of the reporting flow.

**Valid data** satisfies **schema, business invariants, access rights, and state** needed per test—not just "parses as JSON."

### 5.2. Security-Meaningful Fixture Model

| Fixture | Owner | Tenant | State | Objective |
|---|---|---|---|---|
| RPT-A | MEMBER_A | T1 | READY | Positive detail/read under A |
| RPT-B | MEMBER_B | T1 | READY | Positive under B; negative under A if unshared |
| RPT-C | MEMBER_C | T2 | READY | Cross-tenant denial |
| RPT-DRAFT | MEMBER_A | T1 | DRAFT | Test draft route/state |
| EMPTY-RESULT | MEMBER_A | T1 | No records match filter | Verify valid empty list |
| INVALID-DATE | MEMBER_A | T1 | Input validation negative | Never use as positive coverage |

Use object IDs **created in the lab**, never guessed from production. For permission models supporting sharing, specify which fixtures are shared; otherwise a negative case may validly return 200 per policy and get misflagged as a vulnerability.

### 5.3. Data Contract for an Operation

For guided scanning, specify each operation:

~~~yaml
# INTERNAL TEST CONTRACT SAMPLE, not an auto-run ZAP schema.
operation_id: get-report
method: GET
path_template: /api/reports/{reportId}
user: MEMBER_A
tenant: T1
fixture:
  report_id: RPT-A
  owner: MEMBER_A
  state: READY
preconditions:
  - "MEMBER_A authenticated and verified"
  - "RPT-A exists in staging test data"
expected:
  status: 200
  response_content_type: application/json
  body_report_id: RPT-A
  body_owner: MEMBER_A
side_effects_allowed: false
cleanup: none
~~~

**This is a logical contract to clarify data requirements**, not fields ZAP natively parses. In CI, translate it into a real test harness/schema matching the tool version without placing secrets in source.

### 5.4. Positive Control Before Deep Exploration

A **positive control** proves user and fixture readiness:

~~~text
Given:
  RPT-A exists, owner A, tenant T1, READY
  Session A verified with identity endpoint
When:
  A requests GET /api/reports/RPT-A
Then:
  HTTP 200, application/json
  body id = RPT-A, owner = MEMBER_A
  no unexpected redirect or login HTML
~~~

If the positive control fails, do not proceed to vulnerability testing on that route. Failure could stem from **wrong ID, wrong state, account permissions, feature flag, auth/session, or deployment mismatch**.

### 5.5. Purposeful Negative Controls

~~~text
Case 1: ANONYMOUS -> GET RPT-A -> no data disclosed
Case 2: MEMBER_B -> GET RPT-A -> no A data disclosed
Case 3: MEMBER_C/T2 -> GET RPT-A/T1 -> no T1 data disclosed
Case 4: MEMBER_A -> GET NON_EXISTENT_TEST_ID -> not found
Case 5: MEMBER_A -> search invalid date range -> validation error
~~~

Two kinds of negative controls differ:

- **Authorization negatives** must use valid authenticated sessions for each principal (except anonymous) to test owner/tenant/role guards.
- **Input validation negatives** intentionally send invalid data and only prove that validator, never substituting for positive business-path coverage.

A **403 from CSRF/WAF** or **401 from an expired token** does not prove object-level authorization works. Inspect the blocking layer and positive controls before concluding.

### 5.6. Stateful Fixtures and Business Invariants

Not every operation runs simply because an object exists:

~~~text
Illustrative state machine:
  DRAFT -> REVIEWED -> READY -> ARCHIVED
~~~

If `GET /api/reports/RPT-A/export` returns data only when **READY**, seeding a **DRAFT** object only exercises valid rejection. To test export logic, provision a READY fixture or an approved state-advancement flow.

Conversely, if the goal is verifying DRAFT cannot be exported, the DRAFT case is a **valid negative business-state test**. Document **intent** and **expected state** in the catalogue so non-200 responses aren't misread as setup failures.

### 5.7. Data Setup Does Not Mean Immediate Crawler Mutation

Three ways to provision fixtures, depending on policy:

1. **Pre-provision** data via internal migrations/harnesses before starting ZAP.
2. Use a **restricted lab test API** to create objects with clear cleanup, excluding that endpoint from active-scan scope.
3. Run a **setup/integration script** in the test ring to advance objects to required states, then give ZAP read-only access.

If a workflow requires POST/PATCH steps, execute them via a controlled test harness with assertions and rollback/cleanup. **Never let a generic crawler discover and fire arbitrary state-mutating actions.**

### 5.8. Data Scoping and Repeatability

For repeatable CI runs:

- Namespace fixtures **per run**, e.g., run ID and test owner.
- Never share a mutable ID being modified/deleted by another job.
- Record a manifest mapping **fixture ID → owner → tenant → state → expected behavior**.
- Set lab-data TTLs where appropriate; verify cleanup actually finishes.
- Make setup **idempotent** when possible, avoiding thousands of leftover objects across retries.
- When timestamps/datetimes are needed, pick fixed meaningful values and **pin test expectations** rather than depending on drifting daily dates.
- Never let a prior run's leftover state determine current outcomes.

**Idempotency** cannot be assumed for arbitrary POST APIs. A timed-out request may have already created the object; blind retries duplicate data. When creating fixtures, use idempotency keys/transactions or check state before retrying per system contract.

## 6. Guided Test Flows: From Business Steps to Evidence

### 6.1. A Workflow Is Not Just an Endpoint List

Suppose the application workflow is:

~~~text
Login MEMBER_A
  -> Open /app/reports
  -> Select READY
  -> Search fromDate/toDate
  -> Open RPT-A
  -> Read report metadata
  -> Verify A still authenticated
  -> Logout/cleanup per plan
~~~

Listing URLs without **preconditions, actor, ordering, inputs, and expected results** risks calling out-of-state endpoints and producing uninterpretable responses.

### 6.2. State Machine Representation

~~~mermaid
flowchart LR
    A[ANONYMOUS] -->|Valid Login A| B[SESSION_A]
    B -->|Open reports| C[LIST_VISIBLE]
    C -->|Filter READY + valid date| D[SEARCH_RESULTS]
    D -->|Open RPT-A| E[DETAIL_VISIBLE]
    E -->|Read metadata| F[DETAIL_VERIFIED]
    F -->|End or logout| G[SESSION_CLOSED]
    B -->|Session expires| H[AUTH_BLOCKED]
    C -->|Session expires| H
    D -->|Invalid filter| I[VALIDATION_ERROR]
~~~

**AUTH_BLOCKED** and **VALIDATION_ERROR** mean different things. A validation error can be a valid negative case; losing a session invalidates **all subsequent private checks**.

### 6.3. Sample Guided Test Case

| Step | Prior Principal/State | Action | Pass Criteria |
|---|---|---|---|
| W01 | ANONYMOUS | Login as test user A | Session A verified |
| W02 | SESSION_A | GET /api/me | Body shows principal A/tenant T1 |
| W03 | SESSION_A | GET /api/reports?status=READY | List includes RPT-A |
| W04 | LIST_VISIBLE | POST /api/reports/search with valid body | Schema returns expected result |
| W05 | SEARCH_RESULTS | GET /api/reports/RPT-A | Detail matches ID/owner, no redirect |
| W06 | DETAIL_VISIBLE | GET metadata of RPT-A if allowed | Fixture metadata shows expected marker |
| W07 | ANY_PRIVATE | GET /api/me | Session is still A |
| W08 | FINAL | Cleanup/revoke per plan | No unintended fixtures/credentials remain |

If one step fails, do not count subsequent steps as validly executed. A test harness can record **SKIPPED_DEPENDENCY, BLOCKED_AUTH, or INCONCLUSIVE** for dependent steps lacking valid preconditions.

### 6.4. Guided Flow for Authorization Testing

~~~text
1. Setup RPT-A (owner A) and RPT-B (owner B).
2. Session A: verify identity A, A GET RPT-A -> positive PASS.
3. Session B: verify identity B, B GET RPT-B -> positive PASS.
4. Session B: B GET RPT-A -> no A data disclosed (negative).
5. Session C/T2: C GET RPT-A -> no T1 data disclosed.
6. Verify no caching or sharing grant corrupted the fixture.
~~~

These are **actor–object** cases that cannot emerge from spidering a single user. ZAP can capture requests/responses as evidence; **expected policy and assertions** must be explicitly enforced by the test case/harness.

### 6.5. When to Separate Discovery from Verification

| Activity | Purpose | Output |
|---|---|---|
| Discovery | Find routes/operations potentially needing tests | Route catalogue, URL/operation inventory |
| Guided execution | Put system into state and send valid requests | Execution log by state, actor, and fixture |
| Verification | Compare request/response against security/business assertions | PASS/FAIL/BLOCKED/INCONCLUSIVE per test |
| Scanner checks | Analyze responses via passive/active rules when allowed | Findings needing triage |
| Correlation | Match runtime outcomes to SAST code and deployment | Root-cause hypotheses, issue references |

**Never equate a Spider-discovered route list with security-tested cases.** Discovery need not assert anything; verification must prove specific conditions.

## 7. Implementing Seeds and Guided Flows in OWASP ZAP

### 7.1. Choosing the Right ZAP Entry Point

ZAP supports multiple ways to feed valid traffic into analysis. Menu names, add-ons, APIs, and Automation Framework jobs **depend on the running ZAP version**; check help and available features before executing.

| Approach | When Useful | Limitations |
|---|---|---|
| ZAP proxy + manual browser navigation | Captures real XHRs, cookies, SPA/SSO steps | Needs lab account; may accidentally capture out-of-scope data |
| Context + Spider from seeds | Discovers links in crawlable areas | Cannot fill complex stateful/JS inputs automatically |
| AJAX/Client Spider with browser | Explores some SPA interactions | Can trigger unintended actions; needs stop conditions |
| OpenAPI import | Bootstraps API operations catalogue from spec | Spec may lack valid data/path instances |
| GraphQL import/inspection (if add-on supported) | Understands GraphQL schema/operations | Single endpoint, auth, and query complexity need custom policy |
| HTTP test harness proxied through ZAP | Controls method/body/actor/expected response | Harness must manage sessions, data, and assertions |
| Automation Framework jobs | Repeats plans cleanly in CI | Not every auth/seed/test flow is equally supported |

**No "optimize scan" button magically invents valid data and business workflows.** The most effective approach often uses a test harness/browser to drive valid requests while ZAP captures/analyzes traffic or runs approved checks.

### 7.2. Configuring Context Before Importing Seeds

Sample Context:

~~~text
Name: reports-staging
Included:
  https://reports.staging.example.test/api/*
  https://reports.staging.example.test/app/reports*
Authentication:
  test account MEMBER_A
Session:
  verified cookie or bearer flow
Excluded:
  /api/admin/*
  /api/reports/*/delete
  other hosts/IdP operations not approved
~~~

This is a **logical description**, not native ZAP regex syntax. In the UI/config, use current include/exclude mechanics and inspect **actual History**. A URL-only Context may not distinguish GET from DELETE on the same path; forbidding methods requires **test harness and job policy** controls.

If login traverses a separate IdP, **replaying a valid login** does not authorize scanning the IdP; verify redirects and permissions per host.

### 7.3. Minimal Startup Sequence: Verify Seeds Before Scanning

A reliable sequence:

~~~text
1. Confirm ZAP points at approved staging host.
2. Confirm Context membership of S01-S05.
3. Authenticate MEMBER_A with test credentials.
4. Read-only identity check -> identity == MEMBER_A.
5. GET /api/reports/RPT-A -> expected 200 + reportId RPT-A.
6. Capture request/response metadata (redacted).
7. Mark S03 READY_TO_SCAN; if failed, mark BLOCKED_*.
8. Start the approved discovery/check phase only for ready seeds.
~~~

If a seed is not ready, **do not add random paths** trying to "wake up" the app. Fix the root cause: missing fixture, bad session, API version mismatch, feature flag, or scope.

### 7.4. A Seed URL Is Not Authorization

Being allowed to `GET RPT-A` **does not authorize** the tool to send mutations or access RPT-B. Enforce boundaries by:

- **Actor/session**: exact principal and permission model.
- **Method**: approved methods only; never treat all methods on a path as equivalent.
- **Object**: authorized fixture IDs only.
- **State**: only provisioned or approved states.
- **Rate/time**: within safety budget.
- **Destination**: in-scope host/port/protocol.

ZAP Contexts are essential yet **insufficient to model all business controls**. A guided harness still needs its own assertions and preflight checks.

### 7.5. Example HTTP Traffic Proxied Through ZAP

For understanding mechanics only, not commands to send against real systems:

~~~http
POST /api/reports/search HTTP/1.1
Host: reports.staging.example.test
Authorization: Bearer <REDACTED_TEST_TOKEN>
Content-Type: application/json
Accept: application/json

{"status":"READY","fromDate":"2026-11-01","toDate":"2026-11-30","page":0,"size":10}
~~~

Expected response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"items":[{"id":"RPT-A","owner":"MEMBER_A","status":"READY"}],"page":0}
~~~

With this capture, ZAP observes a request/response **that actually traversed the search route**. Yet a 200 alone cannot prove the API prevents SQL injection or BOLA; pair with appropriate rules/tests and inspect code, data, and permissions.

### 7.6. Multi-Step Dependent Workflows

Simulated approval workflow:

~~~text
DRAFT fixture
  -> submit for review (controlled setup)
  -> REVIEWED fixture
  -> approve in test harness (controlled setup)
  -> READY fixture
  -> GET report detail (ZAP observed)
~~~

Execute state-changing transitions **outside generic scanners**, inside an owner-approved harness with cleanup. When security-testing the transitions themselves, build **dedicated test cases** with positive/negative controls rather than turning active scan loose on every mutation endpoint.

### 7.7. Notes on ZAP Sessions and History

ZAP sessions/history can retain:

- Full request/response bodies;
- Session cookies, Authorization headers, or tokens;
- Query parameters and identifying IDs;
- External paths, hosts, JS resources, and responses if visited by a browser;
- Details revealing application internals and lab user privileges.

Restrict storage permissions, redact shared copies, enforce retention, and rotate credentials as needed. **Never commit raw ZAP session files or secret-bearing HARs** into repositories as sample seeds.

## 8. Optimizing Crawls for SPAs, APIs, and Low-Visibility Endpoints

### 8.1. SPAs: Client Routes Are Not Always Backend APIs

An SPA may return:

~~~text
GET /app/reports/42 -> 200 text/html (same SPA shell)
GET /api/reports/42 -> 200 application/json (real data)
~~~

If a crawler watches only browser URL-bar paths, it may count **SPA routes** without ever invoking **backend APIs**. To optimize:

1. Log in via a valid browser/test session.
2. Perform valid UI actions to trigger XHR/fetch requests.
3. Verify API requests/responses in ZAP History.
4. Record operation, role, and object fixture.
5. Use seeds/API contracts to cover missed routes.

An HTML 200 **must not count** as positive API coverage when the test requires schema-valid JSON data.

### 8.2. Endpoints Unlinked in Navigation

An API may:

- Be called only when opening a hidden tab or dialog.
- Be called only after changing a filter or paginating.
- Use a POST search body instead of a GET link.
- Trigger via scheduled jobs or webhooks.
- Be exposed only to another role.
- Construct dynamic paths from new IDs.
- Exist in OpenAPI without a UI yet.

Confirm **whether it is an authorized test operation**, its **preconditions**, and **how to emit valid requests**. If a webhook requires signed callbacks or causes side effects, do not call it randomly for coverage; use owner-authorized integration tests/harnesses matching the contract.

### 8.3. GraphQL and Single-Endpoint Multi-Operation APIs

GraphQL often uses **one HTTP endpoint** like `POST /graphql` for many queries/mutations; URL coverage on one path does not indicate which **operations** were tested.

Illustrative example:

~~~graphql
query MyReports {
  myReports {
    id
    status
  }
}
~~~

This query differs from a mutation or a query accepting `reportId`; each operation needs its own **identity, fixture, cost, and policy**. Even with appropriate ZAP add-ons/imports, confirm which operations actually ran validly. Never run introspection, mutations, or costly queries in out-of-scope environments.

### 8.4. Pagination and Filters: Pick Equivalence Classes

An API with many parameters:

~~~text
status={READY,DRAFT,ARCHIVED}
sort={createdAt,title}
page={0,1,2,...}
size={10,20,50,...}
dateRange=arbitrary values
~~~

Pick sensible **equivalence classes** instead of a full Cartesian product. For example:

- READY + page 0 + data containing 2 records;
- READY + page 1 + enough valid data to populate a second page;
- DRAFT + owner A;
- Non-matching date range to verify empty results;
- One invalid date range to test validation negatives;
- Filter cases affecting owner/tenant isolation.

Never assume all combinations behave identically: if a filter drives permissions or a query sink, prioritize that case even if other filters were tested.

### 8.5. Query Expansion Must Never Become Enumeration

A seed containing a fixture ID does not permit a scanner to try **unlimited sequential IDs**, account names, or guessed real-person values. In property-based testing, constrain generated values within the **fixture namespace**, test counts, and policy rules.

To test cross-read permissions, provision **two or three real lab object IDs** across different owners/tenants instead of brute-forcing other users' IDs.

### 8.6. When to Stop Expanding Seeds

Stop when:

- Priority seeds have **positive execution** and valid verification;
- Untested operations are logged as **coverage gaps** with owners/decisions;
- New seeds mostly generate duplicate traffic without adding route/state/actor coverage;
- Approaching rate/time/safety budgets;
- Rising auth/validation errors indicate setup needs fixing rather than expansion;
- New discovery points toward unauthorized scope.

Optimization does not chase 100% of every URL at all costs; it maximizes **security-relevant validated coverage within safe limits**.

## 9. Measuring Effectiveness via Context-Aware Coverage

### 9.1. Three Distinct Count Layers

~~~text
Discovered:
  Route/operation present in spec or sitemap

Executed:
  Actual request sent to in-scope route/operation

Verified:
  Request had valid identity/state/fixture,
  and responses/assertions were thoroughly checked
~~~

Suppose OpenAPI lists 40 operations, ZAP sent requests to 30, yet only 18 representative cases had **positive controls and valid data**. Never report "75% API security coverage" from 30/40; **operation execution coverage** is 75%, while **verified operation coverage** against that denominator is only 18/40 = 45%.

In reality, one operation can span multiple states, roles, methods, and fixtures; reports must state the **counting unit** explicitly.

### 9.2. Practical Metrics Table

| Metric | Numerator and Denominator | Useful When... |
|---|---|---|
| Seed readiness rate | Seeds passing preflight / selected seeds | Measuring URL and fixture prep quality |
| Seed execution yield | Seeds producing ≥1 valid request / ready seeds | Spotting nominal-only seeds |
| Distinct operation discovery | Discovered operations / operation inventory | Measuring discovery breadth |
| Valid operation coverage | Operations with valid requests / planned in-scope operations | Measuring reach into real logic |
| Authenticated actor–operation coverage | Verified actor–operation pairs / expected pairs | Measuring role/authorization coverage |
| State-transition coverage | Tested transitions / planned authorized transitions | Measuring workflow statefulness |
| Authorization matrix coverage | Actor–action–object–tenant cases passing preconditions / planned cases | Measuring valid authz execution |
| Validation-error rate | Requests hitting only validation errors / relevant requests | Diagnosing poorly formed fixtures/bodies |
| Auth-loss rate | Session-lost requests / private requests | Checking session stability |
| Duplicate traffic ratio | Repeated requests adding zero coverage / total requests | Spotting crawler loops |
| Useful findings/triage | Canonical verified issues / reviewed findings | Improving decision quality rather than optimizing raw alerts |

Never equate scanner finding rate with **actual vulnerability rate** while false positives and incomplete verification remain.

### 9.3. Seed Coverage Calculation Example

Suppose 12 approved seeds:

~~~text
Selected seeds:         12
Ready after preflight:   9
Executed successfully:   8
Distinct operations discovered: 17
Operations in approved inventory: 25
Operations verified with valid state: 14
~~~

Then:

| Metric | Calculation | Result |
|---|---|---|
| Seed readiness | 9/12 | **75%** |
| Seed execution yield among ready seeds | 8/9 | **88.9%** |
| Operation discovery | 17/25 | **68%** |
| Valid operation coverage | 14/25 | **56%** |

**17 discovered** does not prove all 17 were tested deeply. If 3 seeds failed readiness for missing fixtures, the best way to boost coverage is **fixing data setup** before adding new seeds.

### 9.4. Actor–Operation Coverage Example

Suppose 10 private operations authorized for MEMBER_A and MEMBER_B:

~~~text
Expected actor-operation pairs = 10 x 2 = 20
Member A verified pairs         = 9
Member B verified pairs         = 6
Member B requests after expiry  = 4 (excluded)
Valid pairs                      = 15
Missing/invalid                 = 5
~~~

Result: **15/20 = 75% valid actor–operation coverage**. The four requests sent after session B expired do not enter the numerator even though ZAP History holds those URLs and status codes.

### 9.5. Risk-Weighted Coverage Without Obscuring Scope

Some routes matter far more than others. Organize by bucket:

| Bucket | In-Scope Operations | Verified | Rate |
|---|---:|---:|---:|
| Read-only public | 20 | 18 | 90% |
| Authenticated report | 12 | 7 | 58.3% |
| Authorization-critical | 8 | 3 | 37.5% |
| Total | 40 | 28 | 70% |

An aggregate **70%** hides that the authorization-critical bucket sits at **37.5%**. Therefore:

- Present **coverage by risk bucket** alongside totals.
- Give required security operations separate thresholds and owners.
- Never assign arbitrary weights just to make dashboards look healthy.
- Measure both positive/negative controls in authorization buckets, not merely "request sent."

### 9.6. High Seed Yield Does Not Guarantee Effective Scanning

If one seed generates 1,000 requests to the same route via pagination loops, "requests per seed" looks huge while **distinct operation coverage** and **state coverage** stay flat. Optimize by:

1. Defining canonical operation keys.
2. Capping depth/page counts.
3. Deduplicating requests equivalent across actor/state/parameter class.
4. Stopping when marginal coverage gain is low while cost climbs.
5. Never merging requests with distinct policy/security semantics as duplicates.

Rule: **measure valuable evidence gained per unit of impact and time**, rather than rewarding traffic volume.

## 10. Integrating Seeds, Fixtures, and Guided Flows into CI/CD

### 10.1. Inputs to Pin for Every Run

A reproducible test run should record:

~~~text
Repository and commit SHA
Build artifact/version deployed to staging
API schema/spec revision
ZAP version + installed add-on versions
Approved seed catalogue version
Test workflow specification version
Identity/role fixture manifest ID
Environment + allowed scope/methods + rate limits
Rules/policy used for DAST checks and gate decision
~~~

If the API spec comes from c130 while staging runs c125, a `/api/reports/export-v2` seed returning 404 **does not prove a security flaw**; more likely the test plan and deployment are on different revisions.

### 10.2. Multi-Tier Pipeline Blueprint

~~~mermaid
flowchart TD
    A[PR: Semgrep/CodeQL SAST] --> B[Build and test]
    B --> C[Deploy exact artifact to test ring]
    C --> D[Provision users/fixture data]
    D --> E[Load approved seeds + workflow plan]
    E --> F[ZAP Context, session, and identity checks]
    F --> G{Preflight seeds READY?}
    G -->|No| H[FAIL_SETUP/BLOCKED: report gaps]
    G -->|Yes| I[Run approved guided flows, collect ZAP traffic]
    I --> J[Passive checks; active checks if separately authorized]
    J --> K[Verify route/state/auth coverage]
    K --> L[Triage + merge SAST/DAST evidence]
    L --> M[Security quality gate per policy]
    M --> N[Cleanup fixtures and revoke test sessions]
    H --> N
~~~

Never run DAST before compatible build and data setup complete; nor let the scanner declare "no issues" when fixtures weren't created.

### 10.3. A Plan Manifest (Not a ZAP Schema)

~~~yaml
# CONCEPTUAL DAST TEST PLAN, NOT DIRECTLY ACCEPTED BY ZAP.
target:
  base_url: "https://reports.staging.example.test"
  build_sha: "EXAMPLE-COMMIT-120"
  allow_methods: [GET, POST_SEARCH_ONLY]
  max_concurrency: 2
  stop_on: [OUT_OF_SCOPE, LOCKOUT, IDENTITY_MISMATCH, HIGH_5XX]

seeds:
  - id: S02
    operation: GET /api/reports
    user: MEMBER_A
    expected: REPORT_LIST_WITH_RPT_A
  - id: S03
    operation: GET /api/reports/RPT-A
    user: MEMBER_A
    expected: REPORT_DETAIL_RPT_A
  - id: S04
    operation: POST /api/reports/search
    user: MEMBER_A
    body_fixture: valid-ready-filter
    expected: SEARCH_RESULT_WITH_RPT_A

verification:
  check_identity_before_after_each_batch: true
  require_positive_controls: true
  require_critical_actor_object_tests: true

report:
  include: [scan_health, route_coverage, actor_coverage, gaps, findings]
  redact: [Cookie, Authorization, Set-Cookie]
~~~

Keys like `POST_SEARCH_ONLY`, `HIGH_5XX`, and `body_fixture` are lesson modeling conventions, **not native features understood by ZAP**. In real implementations, translate them into actual Automation Framework / test harness configs, verifying schemas, secrets, and stop conditions.

### 10.4. Preflight Steps That Should Fail Fast

Before starting crawlers:

| Check | If Unmet |
|---|---|
| Target build SHA and base URL match | Stop, fix deployment mismatch |
| OpenAPI seed route still exists | Update plan or record gap for owner review |
| Test identity matches user/tenant | BLOCKED_AUTH/IDENTITY_MISMATCH |
| RPT-A exists, owner A, READY | FAIL_FIXTURE, do not scan bogus detail |
| Search body satisfies API contract | FAIL_DATA_PREP, do not count positive coverage |
| Context and network allowlist match | BLOCKED_SCOPE |
| Rate limits and stop conditions configured | HOLD before active/guided phase |

**Stopping early on bad setup optimizes both cost and safety.** Never convert setup failures into 0 findings.

### 10.5. Secrets Management and Trust Boundaries

When CI builds untrusted PR code, build scripts/dependencies can run PR-controlled code. A DAST stage requiring **test account tokens, deploy permissions, and network reach** must not share a job with that untrusted code.

One safe layout:

- Build/untrusted PR jobs run low-privilege without secrets needed for DAST.
- Trusted deploy/test workflows accept only provenance-verified, policy-approved artifacts with least privilege.
- Test secrets come from a secret manager; never commit or echo them to logs.
- The test ring enforces host/method allowlists, traffic caps, and fixture teardown rights.
- Raw ZAP sessions/responses holding cookies/tokens go to access-restricted storage.
- Check publishers post only redacted/validated summaries without executing PR-supplied scripts.
- Afterward, revoke/rotate credentials as needed and clean up data.

**Never create a high-privilege workflow just to "get ZAP through SSO"** if untrusted PR code could read those secrets.

### 10.6. Scan-Health Gates Differ from Security Gates

~~~text
Scan-health conditions:
  approved scope correct
  expected seeds ready and executed
  required actor-state operations verified
  session and fixture identity correct
  scanner completed and report is parseable

Security finding conditions:
  confirmed violations exceed threshold?
  high-impact candidates need triage?
  exceptions approved and scoped?
~~~

If required scan-health **fails**, the release gate must **HOLD** or follow an authorized exception—never report PASS because the scanner found no issues.

If an optional exploratory seed didn't run on a dev branch, policy might allow **ALLOW_WITH_WARNING** with an owner and follow-up, yet that **never permits** promoting to production when critical authorization routes remain untested.

### 10.7. Monitoring and Cleanup Must Be Part of the Workflow

When a test case fails mid-run:

- Do not skip cleanup just because the pipeline turned red.
- Revoke test sessions/tokens where possible.
- Clean up run-namespaced fixtures with postcondition verification.
- Alert owners on unexpected impacts or incomplete cleanup.
- Retain validly captured evidence and gaps; never label an incomplete run PASS.

In workflows exercising approved mutations, **cleanup failure** itself can hold the gate rather than letting test data accumulate indefinitely.

## 11. Optimizing Finding Quality: Properly Pairing SAST and DAST

### 11.1. Seeding Around Suspected Source Paths

Suppose Semgrep or CodeQL reports:

~~~text
Source:
  GET /api/reports/{reportId}, client-supplied reportId

Potential sink:
  ReportRepository.findById(reportId)

Review question:
  Is owner/tenant checked before returning data?
~~~

A useful DAST seed is **GET /api/reports/RPT-A** with owner A. Yet that case alone doesn't test permissions. Evaluating **BOLA** requires separately authenticated users B and C alongside **RPT-A owned by A**.

Workflow:

~~~text
1. Read SAST finding and identify route/handler in the build to test.
2. Verify target artifact contains that exact code path.
3. Provision RPT-A owned by A, RPT-B owned by B.
4. Login + verify identities A, B, C separately.
5. A GET RPT-A -> positive control.
6. B GET RPT-A -> owner negative control.
7. C/T2 GET RPT-A -> tenant negative control.
8. Review response, caching, sharing policy, auth behavior.
9. Store SAST and DAST evidence separately, triage root cause.
~~~

**Never call a raw SAST alert a verified vulnerability automatically.** Runtime checks need real actors, objects, policies, and responses. Conversely, a crawler running solely as user A finding no BOLA **does not refute** a SAST suspicion.

### 11.2. Valid Data Separates False Positives from Blind Spots

A SAST query-building finding can be verified more deeply when:

- The seed actually reaches the corresponding **ReportService/ReportRepository**.
- Inputs pass **normal schema and validation** to traverse the target code path.
- The fixture yields an **expected, safe** response or side effect.
- Lab logs/traces/coverage are available for correlation if the owner permits.
- HTTP 400 from a malformed body is never mistaken for sanitizer coverage blocking SQL injection.

If an endpoint returns 400 because a body lacks a required field, **the path to the sink wasn't tested**, so the finding isn't disproven. If legitimate input reaches the sink via verified parameter binding and code review confirms safety, triage can lower risk or mark false positive with evidence.

### 11.3. Never Use Destructive Payloads to Compensate for Poor Data

When analyzing command injection, SQL injection, SSRF, or file handling:

- First verify the **business path** using valid, safe values.
- Use **source review, unit tests/fake dependencies, and isolated labs** for verifications carrying side-effect risk.
- Never probe the internet, host filesystems, metadata services, or real data to "prove a sink."
- Restrict payloads and methods to approved scope; on shared staging, favor non-destructive verification.
- If verification cannot proceed within scope, record **INCONCLUSIVE/BLOCKED_SCOPE** and move testing to an authorized isolated lab.

Optimizing DAST to reach the right handler **does not authorize exploiting that handler arbitrarily**.

### 11.4. Reading ZAP Findings in Context

A ZAP alert can include **plugin/rule, risk/confidence, URL, parameter, request, response, and evidence** (depending on report format). During triage:

1. Check whether the ZAP run was actually authenticated as the intended user.
2. Confirm target build/revision and authorized route.
3. Check whether the request held **valid data** and hit real logic.
4. Separate gateway/WAF/CSRF/validation responses from application service logic.
5. Correlate evidence against the threat model and **SAST code paths** if present.
6. Deduplicate observations sharing one root cause without deleting evidence.
7. Assign **CONFIRMED, FALSE_POSITIVE, NEEDS_REVIEW, or INCONCLUSIVE** per policy.
8. On fix, rerun positive/negative cases on the exact artifact; never close merely because a seed was dropped from the plan.

**Scanner-assigned risk labels are not organizational priorities automatically**; incorporate exposure, impact, principal, and confidence.

### 11.5. Correlation Example Across Two Builds

~~~text
SAST run:
  Commit c130, controller changed, potential missing guard

DAST run:
  Staging build c125, GET RPT-A under MEMBER_B denied

Wrong conclusion:
  "SAST finding is false positive because ZAP got 403."
~~~

These results are from different revisions. Moreover, 403 could come from a WAF or session issue. Inspect the diff between c125/c130, policies/fixtures, and test build c130 when authorized. Never turn "DAST didn't reproduce" into "no vulnerability exists" when preconditions differ.

### 11.6. New Code Baselines vs DAST Coverage

CI might use SonarQube/Semgrep/CodeQL to highlight new source findings while DAST tracks routes/operations on a deployed build. These baselines **differ fundamentally**:

| Source-Based Baseline | Runtime Test Baseline |
|---|---|
| Compares code/ruleset across commit/base branch | Compares endpoints, actors, data, and states on deployment |
| Finding anchored at code location | Request/response tied to operation/fixture |
| Does not require running app | Requires running build and network/test identities |
| Affected by rulesets and ignore scope | Affected by seeds, auth, environment, fixtures |

Link them via **artifact SHA, component/handler, issue ID, and evidence references**; never subtract alert counts across tools to guess how many bugs were fixed.

## 12. Troubleshooting Seed, Fixture, and Flow Optimization

### 12.1. Quick Troubleshooting Table

| Symptom | Likely Cause | Priority Fix |
|---|---|---|
| 0 private URLs despite running crawler | Seeded public pages only, broken session, or SPA XHRs untriggered | Verify login, guided browser, seed private routes |
| Many 400 validation errors | Body/params violate schema or business invariants | Use valid fixtures and API contracts |
| Many 404s on detail routes | Unreplaced ID templates, missing fixtures, wrong build | Seed instances with valid lab IDs |
| Many 401s after a few minutes | Token/session expired | Identity checks, re-auth right user |
| 403 on all owner negative tests | Possibly CSRF/WAF or under-privileged user | Check positive controls and 403-issuing layer |
| 200 yet body is HTML login | Redirect/SPA fallback | Check Content-Type, final URL, response schema |
| Missing POST search in History | Spider follows GET links only | Send valid guided HTTP request/body |
| OpenAPI import fails to call routes | Wrong server URL, missing param examples, unconfigured auth | Match spec revision, verify actual requests |
| Crawler loops thousands of pages | Unbounded pagination, infinite filters, duplicate links | Cap depth/pages, use canonical classes |
| Crawler hits external IdP host | Out-of-scope redirects, overly broad Context | Stop, tighten allowlist/approvals |
| Rising 429/503 | High rate or overloaded target | Stop/throttle per owner |
| Fixture changes state mid-run | Parallel jobs sharing IDs, non-isolated cleanup | Namespace per run, serialize when needed |
| Report shows 0 alerts despite obvious flaw | Route/state unreached, missing scan config, finding out of scope | Check coverage and appropriate detectors |
| Quality gate green though ZAP failed login | Process exit treated as security PASS | Add scan-health gate and negative fixtures |

### 12.2. Step-by-Step Diagnostic Flow

~~~mermaid
flowchart TD
    A[Seed lacks expected finding or response] --> B{Right host and build?}
    B -->|No| C[Fix deployment/scope]
    B -->|Yes| D{Actor properly authenticated?}
    D -->|No| E[Fix login/session/identity]
    D -->|Yes| F{Fixture and state valid?}
    F -->|No| G[Provision valid data]
    F -->|Yes| H{Method/body/headers match contract?}
    H -->|No| I[Fix guided request]
    H -->|Yes| J{Request hit route and service?}
    J -->|No| K[Check gateway/SPA/router/feature flag]
    J -->|Yes| L[Read findings or test hypothesis]
~~~

Investigating in order prevents "fixing" missing data by cranking up crawler depth.

### 12.3. What Not to Do When Routes Are Missing

Wrong "fixes":

- Turn on active scans across all hosts to brute-force routes.
- Disable CSRF/WAF/authn so endpoints return 200 for coverage.
- Use an admin account as the seed for all member routes.
- Point the API base URL at production because it has richer data.
- Spray thousands of random report IDs to hunt for existing ones.
- Label all 404/401s as scanner false positives.
- Delete test cases from the inventory so coverage hits 100%.

If data/flows cannot be prepared in an authorized environment, retain the **coverage gap and reason**. A blocked test is an operational state to govern, not an excuse to break guardrails.

### 12.4. Separating Empty Results from Blocked Flows

Suppose `GET /api/reports?status=ARCHIVED` returns:

~~~json
{"items":[],"total":0}
~~~

If fixtures intentionally contain no ARCHIVED reports and the test checks **empty-state handling**, this response can be an **expected PASS**. Yet if the test targets the **detail handler** of an ARCHIVED report, an empty list is insufficient; another fixture and positive control are needed.

A sound evaluation system knows **each case's intent**, never applying a blanket "200 is PASS, 404/empty is FAIL" across all operations.

### 12.5. Request Timeouts and Side Effects

For contract-verified read-only POST search, bounded retries may be acceptable with owner approval. For POST create or PATCH update:

- The server may have **already applied the change** before the client timed out.
- Retrying without idempotency/state checks can duplicate records.
- Without safe cleanup, **stop and review** rather than auto-retrying.
- A guided DAST flow must distinguish **retryable steps** from **non-retryable steps**.

This is why stateful workflows demand **transaction/fixture discipline** instead of a crawler blindly replaying requests.

### 12.6. When to Switch Methods

| Obstacle | Responsible Alternative |
|---|---|
| SPA state undiscovered by ZAP crawler | Guided browser test via proxy, importing valid traffic |
| API requires complex bodies/headers | Per-operation API contract test/harness |
| MFA/SSO cannot run automatically in CI | Authorized IdP test tenant/harness; never bypass |
| BOLA needs owner/tenant assertions | Integration/API tests with fixtures and multiple test identities |
| Mutating endpoint too risky for generic scan | Isolated test + assertions, no active scan on shared data |
| SAST alerts yet DAST cannot reach sink safely | Code review / unit / fake dependency tests in lab |

No tool replaces **domain understanding and responsible test design**.

## 13. End-to-End Operational Scenarios

### 13.1. Scenario A — Spider Sees Only Login, Never the Dashboard

~~~text
Target: staging-c120
Seed: https://reports.staging.example.test/
ZAP spider requests: 680
Most visited: /login, /assets, /app
Private API requests authenticated: 0
ZAP alerts: 0
~~~

**Analysis:** 680 requests were mostly public traffic. Unknown whether login works or private routes are in scope and reachable.

**Decision:** **NOT_TESTED/BLOCKED_AUTH**, never PASS private coverage. Check Context/sessions, positive identity route, guided navigation to `/app/reports`, and import suitable API operations. Do not increase requests or run active scans against the login page trying to "succeed."

### 13.2. Scenario B — OpenAPI Imports 35 Routes, Yet Search Body Is Invalid

~~~text
Spec operations imported: 35
Seed /api/reports/search available: yes
POST requests with missing required date range: 50
Responses: 400 VALIDATION_ERROR
Verified search business logic: 0
~~~

**Analysis:** Import reveals routes yet does not automatically supply **valid bodies** or workflows. Fifty 400 responses do not prove search logic is safe. If testing validator rejection of missing fields specifically, some 400s may **PASS negative tests**, yet cannot count toward **positive search-path coverage**.

**Action:** Obtain the build-matched API contract, pick valid date ranges/records, seed the request body with RPT-A, verify positive response and permissions, then analyze traffic.

### 13.3. Scenario C — Lab Data Deleted Before DAST Runs

~~~text
Setup job created RPT-A -> READY
Cleanup job accidentally ran immediately
ZAP GET /api/reports/RPT-A -> 404
CI report says: "Endpoint access denied"
~~~

**Analysis:** Because the fixture did not exist, **404 proves nothing** about owner/tenant guard enforcement. This is a **lifecycle/ordering failure**, not a security outcome.

**Action:** Run fixture preflight after setup and before scanning; move cleanup to pipeline end running even on scan failure; verify fixtures persist throughout the run; mark **FAIL_FIXTURE** and retry once setup is fixed.

### 13.4. Scenario D — Scanning an Approval Workflow with Side Effects

~~~text
Business workflow:
  DRAFT -> REVIEWED -> READY -> EXPORTED
Risk:
  POST/PATCH can mutate state and send email
Environment:
  Shared staging, no isolated mail sink yet
~~~

**Analysis:** Letting a crawler trigger create/approve/export actions can generate unwanted records or notifications. URL-based Context exclusions alone fail when one path serves multiple methods.

**Decision:** Do not auto-active-scan this workflow. Instead:

1. Request an isolated test ring with a fake mail sink.
2. Use an internal harness to pre-provision READY state.
3. Use ZAP to inspect approved GET/read-only routes.
4. To test mutations, build dedicated per-method/fixture tests with rollback and owner approval.
5. While unauthorized, record **BLOCKED_SCOPE** for untested transitions.

### 13.5. Scenario E — Crawler Hits 100% URLs Yet Misses BOLA

~~~text
All 20 private routes discovered as MEMBER_A
Authorized owner-detail requests: 20/20
Negative owner test (MEMBER_B -> RPT-A): 0
Negative tenant test (MEMBER_C -> RPT-A): 0
DAST alerts: 0
~~~

**Analysis:** Route coverage may hit 100%, yet **authorization matrix coverage** is missing. Generic tools cannot infer sharing/owner policies from A's traffic alone.

**Action:** Provision clear A/B/C fixtures, verify each session, and run non-destructive negative controls. Keep spider results for discovery without claiming **BOLA VERIFIED**.

### 13.6. Scenario F — Stripping 400 and 404 Responses from Reports

A team suggests: "Drop all requests returning 400/404 so the dashboard success rate climbs."

Assessment:

- If 400 comes from **bad data setup**, fix the fixture; omitting it from reports does not add real coverage.
- If 400 is an **expected negative validation test**, it may be a passing assertion; do not discard evidence.
- If 404 comes from a **nonexistent ID due to bad fixtures**, log FAIL_FIXTURE.
- If 404 is by design to hide unauthorized objects, test with the right actor/object/contract to verify.
- If 404 reflects a missing route on that build, check spec/revision alignment.

**Never judge DAST quality by raw status codes alone.** Records need goal, preconditions, actor, body/schema, and expected behavior.

### 13.7. Scenario G — Seed Chokes the App via Infinite Pagination

~~~text
Seed: GET /api/reports?size=100
Crawler follows next=page+1
No maximum page or depth configured
App starts returning 429 and 503
~~~

**Action:** Stop to protect the environment, diagnose the pagination bug (crawler or backend), enforce page/depth/timeout/concurrency caps, and choose populated equivalence classes. Never push past rate limits. Track newly discovered operations and load before/after to see whether changes actually improve yield.

### 13.8. Scenario H — Seed from c130 While Staging Runs c120

~~~text
OpenAPI revision: c130
Runtime build: c120
Seed: GET /api/reports/RPT-A/analytics
Result: 404
Runtime finding count: 0
~~~

This indicates a **version mismatch**, not proof the endpoint is bug-free. Align API contract, fixtures, and artifact; until then, mark c130 **NOT_TESTED**. Never use a c120 report to close SAST findings from c130.

## 14. Practice Lab: Building Seeds, Fixtures, and Guided Workflows

### 14.1. Study Setup and Sample Data

The following scenarios are **entirely hypothetical** and can be solved on paper without sending requests. When practicing with real ZAP, use only authorized test rings, synthetic accounts, and permitted operations.

~~~text
Repository: reports-api
Build under test: c120
Target: https://reports.staging.example.test
User A: MEMBER_A, tenant T1
User B: MEMBER_B, tenant T1
User C: MEMBER_C, tenant T2
Data:
  RPT-A READY owner A/T1
  RPT-B READY owner B/T1
  RPT-C READY owner C/T2
  RPT-DRAFT DRAFT owner A/T1

Approved read-only:
  GET /api/me
  GET /api/reports?status=READY
  GET /api/reports/{id}
  POST /api/reports/search with approved body, no state changes

Not approved for automated scanning:
  /api/admin, DELETE, mutations, external IdP
~~~

### 14.2. Task A — Seed Prioritization and Classification

Given 8 candidates:

| Seed | Description |
|---|---|
| A1 | GET /login |
| A2 | GET /api/me as MEMBER_A |
| A3 | GET /api/reports?status=READY as MEMBER_A |
| A4 | GET /api/reports/RPT-A as MEMBER_A |
| A5 | GET /api/reports/RPT-A as MEMBER_B |
| A6 | GET /api/reports/999999 using a non-fixture ID |
| A7 | POST /api/reports/search with valid JSON as MEMBER_A |
| A8 | DELETE /api/reports/RPT-A |

Classify each into **positive navigation, API operation, negative authz test, invalid fixture, or out-of-scope**. Explain which seeds run first, which must not run, and how role/state are recorded per seed.

### 14.3. Task B — Fixing Search Data

The API requires `status` in READY/DRAFT, `fromDate` not later than `toDate`, and `size` between 1 and 50. `RPT-A` is READY in November 2026.

Request X:

~~~json
{
  "status": "READY",
  "fromDate": "2026-12-01",
  "toDate": "2026-11-01",
  "page": 0,
  "size": 0
}
~~~

Request Y:

~~~json
{
  "status": "READY",
  "fromDate": "2026-11-01",
  "toDate": "2026-11-30",
  "page": 0,
  "size": 10
}
~~~

Which request is **positive business-path input**, and which is a **negative validation case**? Why can't Request X's 400 prove the SQL query was tested?

### 14.4. Task C — Designing a Five-Step Guided Flow

Write five steps starting from a provisioned MEMBER_A session to reach RPT-A detail, using at least:

- One identity assertion;
- One list or filter request;
- One valid API search operation;
- One detail request;
- One post-execution state/session check.

Each step needs **precondition, request/method, expected response, and stop rule**. Use no real resources.

### 14.5. Task D — Proving Owner/Tenant Policy

Design **three positive/negative cases** where:

1. MEMBER_A can view RPT-A.
2. MEMBER_B cannot view RPT-A.
3. MEMBER_C/T2 cannot view RPT-A.

Why must B/C logins be verified via a separate positive route? Does a 401 from an expired token prove authorization works? If 403 comes from CSRF before the service, what is required?

### 14.6. Task E — Computing Seed Coverage

Given:

~~~text
Selected seeds: 15
Ready after preflight: 12
Actually executed: 10
Operations expected in scope: 30
Operations discovered: 24
Operations executed with valid business state: 18
~~~

Compute readiness, execution yield, discovery coverage, and verified operation coverage. Explain why you cannot report **24/30 = 80% API security verified**.

### 14.7. Task F — Separating Discovered, Executed, and Verified

An imported OpenAPI spec lists 50 operations. Spider/site tree lists 45. History contains requests for 30 operations. Only 20 operations have verified responses/fixtures/identities.

State the three distinct metrics and propose two low-impact actions to **increase verified coverage** without doubling traffic.

### 14.8. Task G — SPA Emits No XHRs

ZAP spider visits `/app/reports` (HTML 200) and 20 static assets, yet makes zero `/api/reports` requests. Tasks:

1. List four possible causes.
2. Choose an appropriate guided browser or API-spec approach.
3. Explain how to verify login/session and response schema.
4. State when to record NOT_TESTED.
5. Explain why an HTML 200 shell is not backend coverage.

### 14.9. Task H — CI Green When Fixture Was Deleted

~~~text
Fixture setup: RPT-A created READY
Cleanup: executed too early
GET /api/reports/RPT-A: 404
ZAP alerts: 0
CI status: GREEN
~~~

Propose accurate statuses for **scan health, fixture, test result, and release gate** when positive detail is required. Write a negative fixture test ensuring the policy engine will **HOLD** in a similar scenario.

### 14.10. Task I — Risk-Based Method Selection

For each goal below, pick **seed + spider, guided browser, API test harness, unit/integration, SAST code review**, or a combination:

| Goal | Suitable Approach? |
|---|---|
| Reading clearly linked public routes | ? |
| SPA opening tabs and firing private XHRs | ? |
| POST search needing valid JSON | ? |
| BOLA between A/B on RPT-A | ? |
| Approval workflow with POST/PATCH sending emails | ? |
| CodeQL sees source to file-read sink, runtime filesystem testing disallowed | ? |

Explain why a generic active scan is not the default answer for every goal.

### 14.11. Task J — Analyzing Deployment and SAST

~~~text
Semgrep finding: commit c132, ReportService changed
CodeQL finding: commit c132, possible missing owner guard
ZAP run: staging c125, member B GET RPT-A -> 403
~~~

Can the two SAST findings be closed because of the 403 response? Which **artifact, principal, fixture, status layer, and schema/policy** facts are missing? Draft a triage note with **Observed, Unknown, Next action**.

### 14.12. Task K — Stopping Infinite Crawls

A seed triggers 10,000 requests to `GET /api/reports?page=N`, many 429s, and almost zero new operations.

Propose:

- Scan-health status;
- Depth/page caps and request budgets;
- Deduplication preserving role/tenant/state differences;
- Coverage and cost reporting;
- Stop rules tied to owner-approved thresholds.

### 14.13. Task L — Protecting Secrets and Cleanup

A team plans to commit a HAR from MEMBER_A's session (containing Cookie and Authorization), alongside 500 uncleaned test objects.

Design safe seed-traffic storage, secret management, and fixture lifecycles for repeatable pipelines. List actions required when token exposure is suspected.

## 15. Reference Answers and Self-Evaluation Guide

### 15.1. Answer A — Seed Classification

| Seed | Proper Classification | Notes |
|---|---|---|
| A1 GET /login | Public navigation/auth prep | Not a positive private API check |
| A2 GET /api/me as A | Identity positive control | Run early |
| A3 GET /api/reports?status=READY as A | Authenticated list/landing seed | Needs READY fixture |
| A4 GET RPT-A as A | Object-detail positive | After identity/fixture pass |
| A5 GET RPT-A as B | Negative owner authorization test | Must verify B's auth via a positive route |
| A6 GET ID 999999 | Invalid fixture / nonexistent-object negative | Never use as detail positive |
| A7 POST valid search as A | Guided API operation | Use contract-valid JSON/body |
| A8 DELETE RPT-A | Out-of-scope | Do not send |

Suggested order: **A2 → A3 → A7 → A4 → A5**, checking **identity B** before A5. A1 matters only if needed for auth flow. A6 is a separate negative case if approved; A8 is blocked.

### 15.2. Answer B — Valid Data

Request **Y** is valid input to exercise READY search logic for RPT-A, as dates are ordered and `size` is within bounds. Request **X** has inverted dates and `size: 0`, fitting a negative validation fixture.

X's HTTP 400 may prove only that the app **rejects input prior to running search/business logic**. Testing the query path requires valid input, inspecting actual responses/schemas, and pairing with source review/SAST where needed. Never use a 400 to dismiss a SQL injection suspect.

### 15.3. Answer C — Guided Flow

| Step | Preconditions | Request/Action | Expected | Stop Rule |
|---|---|---|---|---|
| 1 | Session A provisioned | GET /api/me | principal=A, tenant=T1 | Not A → IDENTITY_MISMATCH |
| 2 | RPT-A READY | GET /api/reports?status=READY | List includes RPT-A | Bad schema/empty list → FAIL_FIXTURE |
| 3 | Valid search body | POST /api/reports/search | Result contains RPT-A | 400/401 → inspect body/auth |
| 4 | A owns RPT-A | GET /api/reports/RPT-A | Detail ID/owner match | Redirect/login HTML → BLOCKED_AUTH |
| 5 | Session still valid | GET /api/me | principal=A, tenant=T1 | Mismatch/expiry → PARTIAL_AUTH |

Retain request/response metadata tied to commit/seed; if any step fails, do not treat later steps as validly executed. In real practice, verify endpoints using only **synthetic data** and never print tokens.

### 15.4. Answer D — BOLA/Tenant

Positive: **A GET RPT-A** returns A's data. Negative: **B GET RPT-A** and **C GET RPT-A** disclose no A data while B/C hold **valid sessions**. B/C must pass separate positive routes, such as **GET /api/me** and reading their own reports, proving negative denials aren't caused by broken logins.

**401 from an expired token** does not verify owner guards. **403 from CSRF/WAF** ahead of the service likewise does not prove business authorization; execute a valid client flow in the lab, inspect the error-emitting layer, and use integration assertions where appropriate.

### 15.5. Answer E — Formulas with Proper Denominators

- Seed readiness: **12/15 = 80%**.
- Seed execution yield among ready seeds: **10/12 ≈ 83.3%**.
- Operation discovery coverage: **24/30 = 80%**.
- Verified operation coverage: **18/30 = 60%**.

The 80% figure shows **operations were discovered**, not that 80% executed with valid identity/data/state, much less that 80% of vulnerabilities were tested.

### 15.6. Answer F — Discovered / Executed / Verified

~~~text
Discovered: 45/50 = 90%
Executed:   30/50 = 60%
Verified:   20/50 = 40%
~~~

Two low-impact improvements:

1. For the 10 executed-but-unverified operations, **fix seed bodies/fixtures/auth** and add positive assertions instead of calling dozens of new routes.
2. Use **guided flows/API fixtures** to trigger the exact missing operations rather than letting spiders loop over known routes.

Keep gaps caused by **unauthorized scope** separate; do not treat them as flaws to bypass.

### 15.7. Answer G — SPA Shell

Possible causes: JS not executed by crawler, invalid login session, route needs tab interaction, XHR gated behind a feature flag, proxy missed traffic, or include paths omitted APIs.

Use a guided browser test via the ZAP proxy with a test account, open tabs and watch XHRs, or combine OpenAPI import with a schema-valid API harness. Verify **/api/me** and **application/json** bodies with fixture principals/records; an HTML 200 SPA shell is only a frontend asset, not proof the backend operation ran.

Without valid API requests, record **NOT_TESTED** or **BLOCKED_AUTH** as appropriate.

### 15.8. Answer H — Premature Fixture Cleanup

~~~text
fixture_status = FAIL_FIXTURE
scan_health = INCOMPLETE / FAIL_SETUP
positive_detail_test = NOT_EXECUTED_VALIDLY
security_decision = NOT_ESTABLISHED
release_gate = HOLD if positive detail is required
~~~

Policy engine negative test: simulated input **fixture_missing=true**, ZAP exit=0, alerts=0; expected **HOLD** with reason **REQUIRED_FIXTURE_MISSING**. Test both the decision and that branch protection / release controllers block promotion.

### 15.9. Answer I — Choosing the Right Method

| Goal | Approach |
|---|---|
| Public links | **Seed + Spider/passive checks** in scope |
| SPA tab/XHR | **Guided browser** via ZAP proxy with valid session |
| POST search JSON | **API harness/OpenAPI operation** with body fixture, ZAP observing |
| BOLA A/B | **Integration/API assertions** on actor–object fixtures, optionally collecting ZAP evidence |
| Approval POST/PATCH sending emails | **Isolated lab/harness with fake mail sink and cleanup**; no generic active scan |
| CodeQL source → file-read sink disallowed at runtime | **SAST code review, unit/fake dependencies**; DAST only if authorized in isolated lab |

Generic active scanners lack built-in knowledge of object ownership, workflow states, side effects, scope, or data prerequisites; hence they are never the universal default.

### 15.10. Answer J — Revision Mismatch and Missing Layer Info

**No**—a ZAP 403 on c125 cannot close SAST findings on c132. You must:

- Check whether c125 and c132 share the same handler/guard or changed logic.
- Verify MEMBER_B is actually authenticated and RPT-A belongs to A.
- Determine if 403 came from service authorization or CSRF/WAF/session.
- Check sharing policies and tenants.
- When authorized, test exact artifact c132 with matching fixtures.

Sample triage note:

~~~text
Observed:
  ZAP c125 returned 403 for B GET RPT-A.
  Semgrep/CodeQL c132 reported possible missing owner guard.
Unknown:
  Is the 403 from business authorization?
  Does c132 retain the same guard and deployment config?
Next action:
  Review handler/guard diff c125->c132,
  verify B identity and fixture, test c132 in approved staging.
~~~

### 15.11. Answer K — Stopping Repetitive Crawls

**Scan health: DEGRADED/STOPPED_RATE_LIMIT**—never claim full coverage. Enforce page caps, depth caps, elapsed-time/request budgets, and owner-approved max concurrency. Deduplicate requests by **operation + actor + state + parameter class**, preserving differences in role/tenant/state. Report **distinct operations gained**, 429/503 counts, duplicate requests, duration, and gaps.

When owner-set 429/503 thresholds are breached, **stop** and coordinate fixes; never try to outrun rate limiting.

### 15.12. Answer L — HARs and Fixture Lifecycle

Never commit raw HARs. Capture sample requests in the lab, store raw files only in restricted storage if needed, and generate copies **with Cookie, Authorization, Set-Cookie, bearer, CSRF, and PII redacted** for seed catalogues. CI tests pull secrets from a secret manager, namespace fixtures per run, set sensible TTLs, and clean up in always-running steps, verifying resources were actually deleted/revoked.

If token leakage is suspected, stop using it and **revoke/rotate** per process; check artifact ACLs, audit access, and notify owners. Do not strip route/method/revision/expected-state metadata from reports, as that destroys triage capability.

### 15.13. Practice Completion Criteria

- Accurately classify **seed URLs, API operations, fixtures, and guided workflows**.
- Understand why a discovered route differs from a verified operation.
- Run a valid positive control before every negative authorization test.
- Fix data-induced 400/404s without faking a "security pass."
- Compute coverage with accurate denominators and distinguish coverage types.
- Pick appropriate methods for SPAs, stateful APIs, webhooks/mutations, and BOLA.
- Enforce stop rules without exceeding scope to inflate request counts.
- Record provenance for specs/builds, accounts, fixtures, and rule profiles.
- Separate SAST findings, DAST evidence, and triage.
- Design CI gates that fail properly when seeds, identities, or fixtures are broken.

## 16. Checklist for Implementing DAST with Seeds and Guided Flows

### A. Scope and Safety

- [ ] Target host/build, methods, paths, and test window approved by owner.
- [ ] No production data, production admin accounts, or real user IDs used.
- [ ] Crawler/Spider/Automation Context does not spill onto third-party hosts.
- [ ] Write/delete/export/notification actions assessed separately for impact.
- [ ] POST search treated as read-only only when confirmed by contract and owner.
- [ ] Rate, concurrency, pagination, depth, request budget, and stop conditions defined.
- [ ] Stop plan exists for lockouts, rising 429/503s, or out-of-scope traffic.
- [ ] Plan exists to clean up fixtures and revoke sessions post-scan.

### B. Seed Inventory

- [ ] Every seed has ID, route/operation, method, user, fixture, state, expected response.
- [ ] Seeds come from trusted sources: API specs, lab traffic, test cases, or threat models.
- [ ] API schema matches the build/deployment under test.
- [ ] Only in-scope operations imported; schemas cannot expand scope automatically.
- [ ] Route templates with unreplaced placeholders are not used for positive execution.
- [ ] Same URL under two users is not treated as a single authorization assertion.
- [ ] Query parameters, request bodies, and headers normalized by business class.
- [ ] No infinite page/filter/ID combinations or real-object enumeration.
- [ ] Seeds tracked as **READY/BLOCKED/NOT_TESTED** with concrete reasons.

### C. Valid Data and Test Identities

- [ ] Test accounts hold exact roles, tenants, and permissions.
- [ ] Sessions verified before/after each batch; tokens never leak across users.
- [ ] Every object fixture specifies owner, tenant, state, and sharing scope.
- [ ] Data covers list, search, detail, and empty-state cases.
- [ ] Request JSON/form/query inputs satisfy the API contract for positive paths.
- [ ] Negative validation tests separated from business-path coverage.
- [ ] Positive controls pass before evaluating BOLA/BFLA.
- [ ] Fixtures are run-namespaced and isolated from concurrent jobs.
- [ ] Data cleanup executes even when scanners/tests fail.
- [ ] Non-idempotent operations are never retried without knowing server-side outcomes.

### D. Guided Workflows

- [ ] Every step defines precondition, actor, action, state, assertion, and stop rule.
- [ ] Needed browser/SPA interactions execute through supported methods.
- [ ] ZAP History contains actual backend operations; HTML shells never count as API coverage.
- [ ] Requests with valid bodies observed, not merely imported from OpenAPI.
- [ ] Business state transitions controlled via harness/isolated data.
- [ ] Crawlers prevented from sending unapproved mutations.
- [ ] Authorization cases include actor–object positive and negative assertions.
- [ ] When a dependency step fails, subsequent steps never auto-report PASS.
- [ ] Session expiry/identity mismatch triggers re-verification/valid rerun for affected scope.

### E. Effectiveness Measurement and CI

- [ ] Discovered, executed, and verified coverage reported separately.
- [ ] Route/operation inventory serves as denominator; never shrink denominator to hit targets.
- [ ] Coverage broken down by actor, state, and risk bucket where needed.
- [ ] Dashboard never treats 0 alerts = 0 vulnerabilities or scanner exit=0 = PASS.
- [ ] Seed readiness, fixture failures, auth gaps, and blocked scope reported clearly.
- [ ] Provenance links artifacts/commits, API specs, test plans, ZAP/add-on versions, and findings.
- [ ] Scan-health gates separated from security findings gates.
- [ ] Required checks lacking evidence trigger HOLD/exception per policy, never fail-open.
- [ ] SAST Semgrep/CodeQL and DAST ZAP correlated on exact build/source paths.
- [ ] Secrets in Cookie/Authorization and raw sessions redacted on report export.
- [ ] CI jobs running untrusted PR code hold no high-privilege credentials.
- [ ] Regression fixture proves scanners/tests missing preconditions must FAIL_SETUP.

## 17. Quick Decision Table: Seed, Data, or Guided Workflow?

| Signal | First Diagnosis | Priority Action |
|---|---|---|
| Scanner sees only /login | Broken auth/session or wrong landing seed | Verify identity and private seed |
| API exists in OpenAPI yet receives no requests | Import lacks valid input/flow | Guided schema-valid API request |
| Repeated 400 responses | Input/body breaks business invariants | Create valid fixture |
| Detail 404 with random ID | Missing fixture | Provision existing lab ID |
| 200 HTML on SPA route | Unclear if backend API ran | Observe XHR/fetch as intended role |
| 403 for user B | Could be permissions, CSRF, or WAF | Check auth, route, and blocking layer |
| 401 after a while | Session expired | Re-auth + verify, record gap |
| 1,000 requests to one operation | Pagination/filter duplication | Cap classes and request budget |
| Need to test multi-step approval | Requires controlled state transition | Dedicated harness, not generic active scan |
| ZAP 0 alerts, low actor coverage | Insufficient assurance | HOLD if required |
| New SAST finding, staging runs old build | Revision mismatch | Keep finding open, test exact artifact |
| Cleanup failed | Data lifecycle risk | Hold gate per policy and resolve aftermath |

## Summary

**Optimizing DAST with seed URLs, valid data, and guided test flows** shifts scanning from brute request volume toward **reaching the right logic, as the right user, with the right data, in the right state**. Seed URLs supply entry points; fixtures ensure APIs clear valid preconditions; guided workflows exercise paths crawlers cannot uncover alone. All three must stay within **authorized scope and safety budgets**.

In module **DEVSECOPS_SAST_DAST**, **OWASP ZAP** observes HTTP runtime behavior while **Semgrep and CodeQL** prioritize code handlers/flows worth testing. A static finding does not prove runtime exploitability alone; an alert-free DAST report likewise does not refute SAST if the scanner missed routes, lost its session, or used invalid fixtures. Keep **discovered, executed, and verified coverage** distinct, classify **FAIL_FIXTURE/BLOCKED_AUTH/BLOCKED_SCOPE/INCONCLUSIVE**, and triage findings by artifact, actor, action, object, state, and evidence.

Integrating seed catalogues, fixture lifecycles, and workflow assertions into CI/CD enables **repeatable execution, accurate measurement, and explicit tracking of testing gaps**. Success is not generating the most URLs—it is **maximizing verifiable security evidence with low impact, strictly within scope, and with clear next actions**.
