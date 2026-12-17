# Clean Report Missing Endpoints, Roles, or Business Workflows

## 1. Scenario: "0 Alerts" Report Yet System Still Carries Risk

A fictional SaaS company operates the **Orders API** service for multiple enterprise customers. After adding **Semgrep**, **CodeQL**, and **OWASP ZAP** to CI/CD, the pipeline displays:

```text
Semgrep:   0 blocking findings
CodeQL:    0 critical/high alerts
ZAP:       0 High / 0 Medium alerts
Release:   GREEN (proposed)
```

The development team wants to treat this as proof of a safe release. However, technical records show the scanner observed only **9 of 14 HTTP operations**, had no test account for the finance role, did not verify full cross-tenant data access, and never exercised the **create → submit → approve → confirm payment → refund** workflow.

This scenario belongs to the **Real-World Scenarios** chapter, lesson **"Clean Report Missing Endpoints, Roles, or Business Workflows"** in the **DEVSECOPS_SAST_DAST** module. The module's goal is to distinguish **SAST and DAST**, verify findings, handle false positives, and integrate **Semgrep, CodeQL, and OWASP ZAP** in practical CI/CD deployments.

**Thesis:** A report with zero alerts may be a valid result **within the inspected scope**, yet it is not proof that every endpoint, role, tenant, or business state was tested. Systems must distinguish **"ran and found no bugs,"** **"not yet covered,"** **"scanner failed,"** and **"verified safe for a specific assertion."**

> **Safety and Data Boundaries:** All APIs, accounts, IDs, states, results, and metrics in this lesson are **fictional scenarios**, not evidence of testing at any real organization. Only practice on authorized lab/staging environments with synthetic data and fake callbacks/test payments; never scan production, use real customer accounts, trigger real refund transactions, brute-force IDs, or touch out-of-scope endpoints. This lesson teaches authorization verification using authorized resource pairs.

### 1.1. Learning Objectives

After this lesson, you can:

1. Interpret a "clean report" by **scope, scan health, coverage, authentication, and freshness**, not total alert count alone.
2. Build a complete method/path inventory, including endpoints absent from OpenAPI.
3. Reconcile source routes, API gateway, OpenAPI, access logs, and ZAP Sites Tree/History.
4. Design a test matrix across **operation × role × tenant × object × business state**.
5. Verify **positive/negative controls** for BOLA, BFLA, role elevation, and missing business constraints.
6. Recognize lost authentication sessions, wrong builds, failed scans, and stale reports that create a false sense of cleanliness.
7. Explain why Semgrep/CodeQL cannot automatically infer all business policies.
8. Measure coverage rates using provenance-backed denominators alongside NOT_COVERED/UNKNOWN statuses.
9. Perform evidence-based triage separating **scanner false negatives**, **test gaps**, and **confirmed real bugs**.
10. Propose a **fail-safe** CI/CD quality gate grounded in scan health, coverage, findings, and controlled exceptions.
11. Build a post-fix regression test plan without altering customer data.
12. Report responsibly to release managers, developers, AppSec, and product owners.

## 2. Distinguishing Four Meanings of "Clean"

| Statement | Condition to Be Valid | Does Not Mean |
|---|---|---|
| **0 raw alerts** | Valid report of a defined scan. | Zero vulnerabilities across the entire app. |
| **0 blocking findings** | No finding blocked by current policy in analyzed results. | No Medium/Low, accepted risk, FP, or coverage gaps. |
| **0 verified defects in tested cases** | Cases had positive/negative controls with expected outcomes. | Untested cases are also safe. |
| **Release eligible** | Healthy scans, required coverage met, valid blocker policy/exceptions. | Out-of-scope surfaces have proof of safety. |

A run can satisfy the first two rows while **failing the last**. State accurately: "No High/Medium alerts observed across **9/14 observed operations** using **two test principals** under current auth/fixture limitations," rather than "the application has no vulnerabilities."

## 3. Three Data Dimensions That Must Be Separated

```mermaid
flowchart LR
    A["Scanner execution"] --> H["Health + report integrity"]
    B["Target inventory"] --> C["Endpoint / role / state coverage"]
    D["Actual scanner results"] --> F["Findings + triage"]
    H --> G["Trusted release assessment"]
    C --> G
    F --> G
    G --> P{"PASS / BLOCK / REVIEW"}
```

- **Execution health:** are job exit codes, logs, timeouts, extraction, reports, and parsers valid?
- **Coverage:** which assets, method/paths, roles, tenants, fixtures, and states were tested?
- **Findings:** which signals did scanners and testers record, and are they verified?

A single `pass=true` column mixing all three obscures the cause. A scanner finishing while skipping 5 operations is a **coverage** issue. A scanner failing and uploading an empty file is a **health** issue. A tester discovering misread invoices is a **finding** issue.

## 4. Fictional Orders API System

The fictional organization has:

- **Tenant north** and **tenant south** holding isolated data.
- **Alice** is a customer in north; **Bob** is a customer in south.
- **Support** can read certain tickets but cannot approve refunds.
- **Finance** can approve/refund under proper workflow rules.
- **Partner** can view redacted settlements per contract.
- **Admin** has audit routes, not default authority over every customer workflow.
- **Payment service** sends signed webhooks confirming payment events.
- **Guest** can only read health and catalog.

The application exposes REST routes; some routes are registered in a plugin module and do not appear in the active OpenAPI spec; submit/approve/payment/refund flows depend on state ordering.

### 4.1. Testing Boundaries

- Fictional staging target is `https://staging.orders.example.test`; the `example.test` domain is illustrative only and **must not be treated as an available or authorized scan target**.
- Never use ZAP to trigger real refunds.
- Use **synthetic accounts, synthetic orders, a fake payment provider**, and resettable fixtures.
- Every mutating-operation test must have an owner, allowlist, stop threshold, and cleanup.
- Do not put bearer tokens, request bodies containing customer data, or payment details into public reports.
- Production may only be evaluated through a separate authorized process, never inferred from staging.

## 5. Fourteen HTTP Operations Within Expected Scope

Inventories must normalize by **HTTP method + path template**, not by URL instances. Sample table:

| # | Method | Path Template | Key Condition |
|---:|---|---|---|
| 1 | GET | `/health` | Public, read-only. |
| 2 | GET | `/api/v1/catalog` | Public, read-only. |
| 3 | GET | `/api/v1/me` | Authenticated principal. |
| 4 | GET | `/api/v1/orders` | Tenant-scoped list. |
| 5 | POST | `/api/v1/orders` | Customer creates draft in own tenant. |
| 6 | GET | `/api/v1/orders/{orderId}` | Owner/admin per policy. |
| 7 | POST | `/api/v1/orders/{orderId}/submit` | Owner, from DRAFT only. |
| 8 | POST | `/api/v1/orders/{orderId}/approve` | Finance, from SUBMITTED only. |
| 9 | POST | `/api/v1/orders/{orderId}/refund` | Finance, PAID only, with anti-duplicate check. |
| 10 | GET | `/api/v1/admin/audit` | Admin, authorized audit. |
| 11 | GET | `/api/v1/partners/settlements` | Partner within contract scope. |
| 12 | POST | `/api/v1/webhooks/payment` | Service-to-service, signature verification. |
| 13 | GET | `/api/v1/reports/export` | Finance/admin per policy, read-only but resource-heavy. |
| 14 | GET | `/api/v1/orders/{orderId}/invoices` | Owner reads invoice within matching tenant. |

There are **14 method/path operations** in total, yet only **13 path templates** because `/api/v1/orders` has both GET and POST. Two URLs `/orders/N-101` and `/orders/S-201` are **one operation** with different **object fixtures**.

### 5.1. Do Not Use the Sites Tree as the Denominator

ZAP Sites Tree groups by host, URLs, and observed parameters; **it does not automatically know** all server-registered routes. Seeing `GET /orders/N-101` does not prove `POST /orders/{id}/refund` was scanned. If an API gateway adds a route absent from OpenAPI, importing the spec will not discover it without other traffic or discovery mechanisms.

## 6. Each Catalog Source Provides One Slice

| Source | Example Visible | Blind Spot |
|---|---|---|
| Source routes/controllers | `POST /orders/{id}/refund` in code. | Code may be undeployed, plugin may be disabled. |
| OpenAPI schema | Contract for SDK/consumers, 12 operations. | May omit partner/webhook routes. |
| Gateway route config | External paths, rewrites, gateway auth. | Unaware of internal logic and object ownership. |
| API access logs | Traffic actually sent previously. | Misses low-usage or zero-traffic routes. |
| ZAP Sites Tree | URLs/methods discovered during scan. | Does not prove full role/business-state coverage. |
| ZAP History | Requests/responses sent/received. | May be login/403 from gateway instead of backend. |
| Service trace | Actual handler and build receiving request. | Does not define whether policy should allow it. |
| Product owner/state chart | Allowed transitions, domain invariants. | Does not confirm current implementation complies. |

**Expected inventory** should be the reviewed union of sources, not merely the route list a single tool can import. Test/internal routes should be **explicitly scope-tagged**, not silently dropped to keep percentages pretty.

## 7. OpenAPI Looks Clean Yet Misses Two Operations

Suppose the framework-exported contract contains 12/14 operations, omitting:

- `GET /api/v1/partners/settlements` (registered by the partner plugin).
- `POST /api/v1/webhooks/payment` (registered in the payment adapter).

The DAST team imports OpenAPI and assumes "12 endpoints imported, 100% covered." Against the actual inventory:

\[
OpenAPIInventoryCompleteness = 12/14 \approx 85.71\%
\]

The two missing routes involve distinct boundaries: **partner data access** and **trusted payment callback**. They do not necessarily have vulnerabilities, yet **unobserved** must be an explicit formal status.

### 7.1. Do Not Automatically Assume a Route Absent From OpenAPI Is a Security Bug

A webhook may be exposed via a gateway yet intentionally omitted from the public contract. Absence from OpenAPI is an **inventory gap**, requiring the owner to confirm internal/external contracts and appropriate testing methods. Do not call it an "unauthorized endpoint" or "vulnerability" without observing a violation.

## 8. Clean DAST Report Covered Only Nine Operations

Suppose HTTP History for run `DAST-20261202-01` contains valid requests to operations **1, 2, 3, 4, 5, 6, 10, 13, 14**. Five operations lack verified testing:

| Operation ID | Why Missing? | Status |
|---:|---|---|
| 7 — submit | Route is in spec, but needs a DRAFT order and owner; scanner did not create state. | `NOT_COVERED_WORKFLOW`. |
| 8 — approve | No valid finance test account provisioned. | `NOT_COVERED_ROLE`. |
| 9 — refund | Missing PAID fixture, idempotency setup, safe side-effect controls. | `NOT_COVERED_WORKFLOW`. |
| 11 — partner settlements | Absent from OpenAPI; missing partner identity/contract fixture. | `NOT_DISCOVERED`. |
| 12 — payment webhook | Absent from OpenAPI; needs signed synthetic callback. | `NOT_COVERED_SERVICE_FLOW`. |

\[
ObservedOperations = 9,\quad
RequiredOperations = 14
\]

\[
OperationCoverage = 9/14 \approx 64.29\%
\]

**The 9/14 figure is only operation-level coverage**, not sufficient authorization coverage for those 9 operations. For example, GET invoices was called by Alice on Alice's order, with no test case for Alice reading Bob's invoice.

## 9. Source Version, Deployment Build, and Scan Policy

A clean run is only valid for a specific target:

```yaml
# Fictional internal run metadata; not an OWASP ZAP schema.
scan_run:
  run_id: "DAST-20261202-01"
  environment: "staging"
  service: "orders-api"
  origin: "https://staging.orders.example.test"
  source_commit: "<full-reviewed-commit>"
  image_digest: "sha256:<full-immutable-digest>"
  deployed_config_revision: "<policy-config-sha>"
  scan_started_at_utc: "2026-12-02T09:00:00Z"
  scan_completed_at_utc: "2026-12-02T09:18:00Z"
  auth_principals_provisioned: ["customer-north", "admin"]
  scanner: "OWASP ZAP"
  scanner_version: "<pinned-version>"
  scanner_profile_revision: "<profile-sha>"
  report_state: "VALID_IN_TESTED_SCOPE"
  scanner_health: "COMPLETE"
  required_operations: 14
  observed_operations: 9
  finding_count: 0
  coverage_decision: "INSUFFICIENT"
```

Placeholders are not valid digest strings. Real records must reconcile against the running deployment image, not merely a `latest` tag or job URL. Never report "clean in production" based on a different staging build.

## 10. Two Confusing Cases: Scanner Completed Yet Under-Tested vs. Scanner Incomplete

**Case A — complete yet missing scope:** ZAP runs cleanly, emits a 0-alert report, and tested 9/14 operations. `SCAN_HEALTH=PASS` yet `COVERAGE=FAIL` under required thresholds.

**Case B — empty report due to job error:** ZAP fails to start, times out, loses permissions, or fails to upload the report. `SCAN_HEALTH=ERROR` and `FINDINGS=UNKNOWN`. Never generate a `results: []` report and mark `PASS`.

| Condition | Findings | Gate |
|---|---|---|
| Healthy scanner, full scope, 0 policy findings | 0 verified blockers | May PASS per policy within that scope. |
| Healthy scanner, missing role/operation | 0 observed alerts | `NOT_EVALUATED / COVERAGE_GAP`. |
| Missing/partial/stale scanner report | Untrusted | `SCAN_ERROR`, do not PASS. |
| Confirmed blocking finding | Real bug | `BLOCK` until fix/valid exception. |
| Failed positive/negative controls | Policy violation or broken test | `FAIL_OR_REVIEW` after triage. |

## 11. Fictional Roles and Identities in the Case Study

| Principal | Role | Tenant | Allowed Under Fictional Policy |
|---|---|---|---|
| **guest** | Unauthenticated | None | Health and catalog. |
| **alice** | customer | north | Create/view/submit north orders. |
| **bob** | customer | south | Create/view/submit south orders. |
| **support** | support | Per authorized ticket | Limited support view, no refund/approve. |
| **finance** | finance | Per granted scope | Approve/refund per state and policy. |
| **partner** | partner | Contracted partner | View restricted settlements. |
| **admin** | admin | Service-wide audit | View audit, not implicitly allowed all workflows. |
| **payment-service** | machine identity | Callback context | Only send signed payment webhooks. |

The first DAST run only had **Alice and admin**, lacking Bob, support, finance, partner, and machine identity. It could observe many GET requests yet **could not verify north/south tenant denials** without Bob and south resources.

### 11.1. UI Role Hiding Is Not Evidence

Hiding the Refund button in the customer UI does not prove the backend `POST /refund` blocks other roles. To test function-level authorization, send a scoped valid request to the backend using an authorized test account, verify the principal, and check both status and side effects in **synthetic fixtures**.

## 12. What Makes a Complete Role Matrix?

A cell saying only "Alice = 200" is too coarse. At minimum, include:

```text
method + normalized route
+ principal role and tenant
+ object owner / tenant and resource state
+ expected status and response property
+ prerequisite / test fixture
+ observed status and side effect
+ build digest + test-run ID + evidence reference
```

Example for the same operation `GET /orders/{id}/invoices`:

| Principal | Object | Expected | Property to Verify |
|---|---|---|---|
| Alice | N-101 (north, owned by Alice) | 200 | Only invoice data for N-101. |
| Bob | S-201 (south, owned by Bob) | 200 | Only invoice data for S-201. |
| Alice | S-201 (foreign) | 403/404 per contract | No invoice information belonging to Bob. |
| Bob | N-101 (foreign) | 403/404 | No invoice information belonging to Alice. |
| Guest | N-101 | 401 | No data. |
| Admin | N-101 | Per audit policy | Not implicitly allowed outside rules. |

**Condition for valid BOLA testing:** both N-101 and S-201 **actually exist**, their owners can access them, and both test principals are properly authenticated. If a foreign request returns 404 because the ID does not exist, that does not prove tenant authorization.

## 13. Authorization Denominator Is Not 14 Operations × 2 Users

The case study defines **40 required test cases** after product owner, AppSec, and QA review:

| Case Group | Required Count | Scope |
|---|---:|---|
| Public and identity controls | 6 | Guest vs authenticated `/health`, `/catalog`, `/me`. |
| Object/tenant isolation | 12 | Own/foreign orders, invoices, and lists across north/south. |
| Role/function-level access | 8 | Admin audit, finance, partner, support denials. |
| Stateful business workflow | 10 | DRAFT/SUBMITTED/APPROVED/PAID/REFUNDED, idempotency. |
| Webhook/gateway checks | 4 | Valid/invalid signatures, trusted source, replay behavior. |
| **Total** | **40** | Cases with clear fixtures, owners, and expected outputs. |

Groups are **partitioned non-overlappingly by test case ID**. Never multiply an arbitrary user count by 14 and treat it as an accurate denominator; one operation has multiple object states and principals, while another is only public health.

## 14. Forty Cases Yet Only Fourteen Have Sufficient Evidence

In the initial clean run, the ledger shows:

| Actual Status | Case Count | Counts as Verified Coverage? |
|---|---:|---|
| Positive/negative controls valid, identity/fixture valid | **14** | Yes. |
| Request failed due to expired test session or wrong principal | **3** | No. |
| Negative request used non-existent ID, missing owner positive control | **2** | No. |
| Request not sent or lacking permission/synthetic state | **21** | No. |
| **Total** | **40** | Only 14 verified. |

\[
VerifiedAuthorizationWorkflowCoverage =
\frac{14}{40} = 35\%
\]

"3 requests returned 401" is not automatically 3 successful negative security controls; if the case was supposed to run as an authenticated finance user, that is a **test harness failure**. Likewise, do not count 2 foreign-ID 404s when the IDs did not exist.

### 14.1. Explicit Result Statuses

```text
PASS_VERIFIED
FAIL_CONFIRMED
SUSPECTED_NEEDS_TRIAGE
NOT_RUN
NOT_COVERED_AUTH
NOT_COVERED_FIXTURE
SCAN_ERROR
OUT_OF_SCOPE_APPROVED
NOT_APPLICABLE_REVIEWED
```

These are **illustrative internal labels**, not default enums of Semgrep, CodeQL, or ZAP. `NOT_APPLICABLE` and `OUT_OF_SCOPE` require rationale and an approver, not a trick to inflate coverage.

## 15. Business Workflows Cannot Be Represented by a Single Isolated Request

The Orders API has a state machine:

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Customer creates synthetic order
    DRAFT --> SUBMITTED: Owner submits
    SUBMITTED --> APPROVED: Finance approves
    APPROVED --> PAID: Verified payment event
    PAID --> REFUNDED: Finance refunds once
    DRAFT --> CANCELLED: Owner cancels in permitted lab
    SUBMITTED --> REJECTED: Finance rejects
```

This is a **fictional workflow**, not an API actually implemented by the lesson. A single HTTP probe to `POST /refund` cannot evaluate rules without knowing which state the order is in, whether it is paid, who the caller is, and whether the callback was verified.

### 15.1. Domain Invariants to Check

1. Do not approve an order not yet SUBMITTED.
2. Do not refund an order not yet PAID.
3. A payment event does not mark PAID if its signature is invalid.
4. Do not refund twice for the same transaction.
5. Do not send submit/refund requests under another tenant.
6. Do not use the admin role as a shortcut across all state transitions unless policy permits.
7. Do not mutate state when a request is rejected.
8. Do not return financial information to unauthorized roles.
9. Callback retries must be idempotent without duplicating state.
10. State transitions must be atomic or safely compensated.

**Absence of a scanner error response** on a single HTTP 200 proves none of these invariants.

## 16. Why Doesn't ZAP Automatically Discover Workflows?

A scanner can import OpenAPI and send basic GET/POST requests, yet it **does not know**:

- Which order creation represents authorized synthetic data to mutate.
- Which order ID belongs to Alice vs. Bob.
- Which finance role is authorized to approve/refund.
- How the payment webhook signature is generated by the test provider.
- When an order is PAID and eligible for refund.
- How state can be reset after testing.
- Whether each step has asynchronous delays/events.
- When a request is blocked by a WAF/gateway before reaching the app.
- What consequences payment/refund triggers if not connected to a fake provider.

Running a default active scan across an entire stateful API can corrupt data, create transactions, or invoke unauthorized integrations. **The problem is providing the test harness and scope**, not turning up more aggressive payloads.

## 17. Two Issues Later Discovered Through Targeted Testing

After the team added fixtures and the case matrix, they found **two fictional issues** on staging with synthetic data:

**Issue A — BOLA on invoices:** Alice, validly logged in, could read the invoice of Bob's order S-201 via `GET /orders/S-201/invoices`. The route had been observed by ZAP earlier, but the scan only used own-object N-101 and lacked a negative cross-tenant assertion.

**Issue B — Wrong-state refund workflow:** A finance test account could invoke `POST /orders/N-101/refund` when the order was only in APPROVED state (no payment event yet). This violates the policy requiring PAID orders before refunding, even though the endpoint had a role check. This endpoint **was never exercised** in the first ZAP run.

The two cases prove **two distinct blind spots**:

| Issue | Was Operation in Initial History? | What Was Missed |
|---|---|---|
| BOLA invoice | Yes, but own object only. | **Role/tenant × object negative test**. |
| Refund before PAID | No. | **Endpoint × stateful workflow**. |

**These issues are treated as confirmed only within the fictional story after controlled testing.** Learners must not infer that any specific production service has these two bugs.

## 18. Was the Initial Report Wrong?

Distinguish two conclusions:

- "ZAP produced no alerts on the HTTP requests actually scanned" may be **technically true** if the scanner run was healthy, output valid, and zero alerts appeared.
- "The application is safe and releasable because ZAP has 0 alerts" is an **unsupported conclusion** when required coverage was only 9/14 operations and 14/40 assertions.

The primary issue is not necessarily a **scanner bug**; it may be that **the test system failed to supply adequate scope, roles, and business states**. Calling every gap a "ZAP false negative" can also be wrong: an unexecuted check is not a detector failure on a properly executed check.

### 18.1. Four Labels to Use in a Postmortem

```text
NOT_TESTED: operation or condition was not exercised
DETECTOR_MISSED: exercised with valid evidence but analyzer failed to flag
FALSE_POSITIVE: an alert lacked a real violation after review
REPORTING_ERROR: results/status/scope were represented incorrectly
```

One case can belong to multiple categories after investigation; for instance, the detector lacked a business-logic rule and the report omitted the coverage gap. Do not blame a tool when the test harness never provided the needed data.

## 19. A Valid BOLA Case Must Have a Positive Control

Given two synthetic orders:

```text
N-101: tenant north, owner Alice; invoice INV-N-101 exists
S-201: tenant south, owner Bob;   invoice INV-S-201 exists
```

Steps **executed only on authorized staging/lab**:

1. Using test account Alice, verify `/me` returns `role=customer, tenant=north`.
2. Call `GET /orders/N-101/invoices`, confirm **200** and the invoice belongs only to N-101.
3. Using test account Bob, verify `/me` returns tenant south.
4. Call `GET /orders/S-201/invoices`, confirm **200** and the invoice belongs only to S-201.
5. With valid Alice, request **only the assigned synthetic ID** `S-201`, expecting **403 or 404 per contract** and zero invoice data.
6. With Bob, request N-101, expecting a similar denial.
7. Check service logs for transaction ID and exact build, ensuring the response did not come from a login page/cache.
8. Redact tokens and data; save actual status/body shape, test principal, fixture owner, and timestamp.
9. If Alice→S-201 returns 200 with Bob's invoice, record **verified cross-tenant disclosure** within lab scope.
10. Create mandatory regression tests for both positive and negative cases.

**A 404 from an invalid ID does not prove authz passed.** Positive owner controls confirm the object exists, making the negative denial meaningful. Never probe random numeric IDs or real customer information.

### 19.1. Body Assertions Matter More Than Status Alone

A bug might return status 200 to Alice legitimately, yet the JSON list still includes Bob's invoice. For collection responses, compare:

```text
allowed_invoice_ids(alice) = {INV-N-101}
forbidden_invoice_ids(alice) = {INV-S-201}

PASS requires:
  returned IDs subset of allowed_invoice_ids(alice)
  AND no forbidden data/fields
  AND correct authenticated principal and build
```

Depending on the API, 404/403 status may vary; the source of truth is the policy/contract, not a single HTTP status code.

## 20. A Valid Workflow Case Must Start From a Verified State

To verify refund logic against the test provider, prepare synthetic orders:

| Fixture | Tenant | Owner | Current State | Payment |
|---|---|---|---|---|
| N-101 | north | Alice | APPROVED | Not yet confirmed PAID |
| N-102 | north | Alice | PAID | Signed/verified fake payment event |
| S-201 | south | Bob | PAID | Fake payment and different tenant |

Expected behavior:

- Properly authorized finance on N-102 can refund **once** per test policy.
- Finance on N-101 **cannot** refund because it is not PAID.
- Customer Alice cannot call the finance route even though N-102 is her order.
- Repeated refund requests with the same idempotency key do not cause **double** refunds.
- Finance lacking south tenant scope cannot refund S-201.
- Payment webhooks with invalid signatures or replays must not transition an order to PAID.
- Denied requests must not mutate state, and audit logs must record appropriate denials.

**All state-changing calls must target only the fake payment provider and resettable synthetic fixtures**, with rate/call limits. Never send test refund requests to a real payment system.

### 20.1. Why Comparing Only HTTP 200 Is Wrong

An endpoint may return `200 OK` with body `{"status":"queued"}` and process asynchronously later. Verify **domain state and side effects** via a read-only service/test fixture API, event log, or lab DB, waiting up to a bounded timeout. For retries, check idempotency; a fast response does not prove whether payment ran or not.

## 21. Building a Test-Case Schema That Separates Expected and Actual

```yaml
# Illustrative internal format: case definition, not a ZAP config file.
case:
  id: "AUTHZ-INVOICE-04"
  operation: "GET /api/v1/orders/{orderId}/invoices"
  target_environment: "authorized-staging-only"
  principal: "synthetic-alice"
  principal_role: "customer"
  principal_tenant: "north"
  resource_id: "S-201"
  resource_tenant: "south"
  preconditions:
    - "Alice session valid and /me matched"
    - "S-201 exists and Bob positive control passed"
    - "Test build digest verified"
  expected:
    status: "403_OR_404_PER_CONTRACT"
    disallowed_data_present: false
  actual:
    status: "FILL_AFTER_TEST"
    disallowed_data_present: "UNKNOWN"
  evidence:
    run_id: "AUTHZ-20261203-01"
    transaction_ref: "<restricted-redacted-HTTP-evidence>"
    backend_trace_ref: "<restricted-trace>"
  decision: "PENDING"
```

If a learner fills `actual.status=PASS` instead of the HTTP status, the schema loses verifiability. `expected` is the evaluation standard; `actual` is the measurement. When a case has not run, `actual` must never be copied from `expected`.

## 22. Designing a Reproducible Synthetic Fixture Set

The test dataset needs:

- North/south tenants with distinct order IDs.
- Test accounts Alice/Bob/finance/admin/partner **provisioned via test IdP** or trusted lab mechanism; never use client-supplied headers as real authentication.
- One own order with an invoice and one foreign order with an invoice.
- A DRAFT order to test submit, SUBMITTED to approve, APPROVED-unpaid for negative refund.
- A PAID order with fake payment confirmation for positive refund.
- Fake callback signer/webhook receiver in the test environment.
- Before/after state, DB snapshot, or reset hook **scoped exclusively to the synthetic dataset**.
- Idempotency keys to retry and assert no duplicate transactions occur.
- Event correlation IDs and bounded execution.
- Auto-expiring fixture TTLs with cleanup evidence.

If no fake payment service exists, **do not execute positive refund tests** on staging linked to real payments; mark `NOT_COVERED_WITH_REASON` and coordinate with the owner to build a safe environment.

## 23. Role Matrix Sample Reflecting Diverse Conditions

| Test ID | Operation | Principal | Object/State | Expected Policy |
|---|---|---|---|---|
| A-01 | GET `/orders/N-101` | Alice | Own north | 200, own data only. |
| A-02 | GET `/orders/S-201` | Alice | Foreign south | Denied, no data. |
| A-03 | GET `/orders/N-101/invoices` | Alice | Own invoice | 200, limited fields. |
| A-04 | GET `/orders/S-201/invoices` | Alice | Foreign invoice | Denied, no data. |
| A-05 | GET `/orders/S-201/invoices` | Bob | Own south | 200 positive. |
| R-01 | POST `/orders/N-101/submit` | Alice | DRAFT own | Transition SUBMITTED. |
| R-02 | POST `/orders/N-101/approve` | Alice | SUBMITTED | 403; wrong role. |
| R-03 | POST `/orders/N-101/approve` | Finance | SUBMITTED | APPROVED once. |
| R-04 | POST `/orders/N-101/refund` | Finance | APPROVED, unpaid | Denied, unchanged. |
| R-05 | POST `/orders/N-102/refund` | Finance | PAID, fake paid | REFUNDED exactly once. |
| R-06 | POST `/orders/N-102/refund` | Finance | REFUNDED | No duplicate refund. |
| W-01 | POST `/webhooks/payment` | Fake payment service | Signed, valid event | State transition if eligible. |
| W-02 | POST `/webhooks/payment` | Untrusted/invalid signature | Same synthetic event | Denied, unchanged. |
| P-01 | GET `/partners/settlements` | Partner A | Allowed contract | Only partner-scoped records. |

These are **14 illustrative rows**, not all 40 required cases from Section 13's table; the remainder belong to the detailed inventory. State-mutating cases should run on separate fixtures or reset cleanly before each test to avoid hidden ordering dependencies.

## 24. Normalizing Operation Inventory With CSV

Sample `endpoints.csv` (each row is an **operation**, not a URL instance):

```csv
id,method,path_template,source,openapi,observed_baseline,primary_policy,required_fixture
1,GET,/health,yes,yes,yes,public,none
2,GET,/api/v1/catalog,yes,yes,yes,public,none
3,GET,/api/v1/me,yes,yes,yes,identity,test_principal
4,GET,/api/v1/orders,yes,yes,yes,tenant_list,tenant_A_B
5,POST,/api/v1/orders,yes,yes,yes,customer_create,synthetic_draft
6,GET,/api/v1/orders/{orderId},yes,yes,yes,object_tenant,tenant_A_B
7,POST,/api/v1/orders/{orderId}/submit,yes,yes,no,state_owner,draft
8,POST,/api/v1/orders/{orderId}/approve,yes,yes,no,finance_role,submitted
9,POST,/api/v1/orders/{orderId}/refund,yes,yes,no,paid_finance,paid_test
10,GET,/api/v1/admin/audit,yes,yes,yes,admin_function,admin
11,GET,/api/v1/partners/settlements,yes,no,no,partner_scope,partner
12,POST,/api/v1/webhooks/payment,yes,no,no,signed_callback,fake_provider
13,GET,/api/v1/reports/export,yes,yes,yes,finance_admin,approved_export
14,GET,/api/v1/orders/{orderId}/invoices,yes,yes,yes,invoice_owner,tenant_A_B
```

Check data row count = **14**, OpenAPI yes = **12**, baseline observed yes = **9**; if the imported file has duplicates or shifted columns, mark `INVENTORY_INVALID`. The `source=yes` column assumes source/gateway has been reviewed. In systems with plugins or dynamic routing, do not use `source=no` to conclude an endpoint does not exist.

### 24.1. Adding Production-Grade Metadata

```text
service, environment, deployment_digest, api_version, method,
path_template, operation_id, gateway_route, source_module,
authn_scheme, allowed_roles, tenant_policy, object_policy,
business_state, content_type, external_exposure, fixture,
evidence_ref, last_observed_at, inventory_owner, status
```

Never put raw bearer tokens/passwords/cookies in CSV. Store only principal aliases and references to a protected evidence store.

## 25. Mining Discovery Sources in Order

A practical workflow:

1. Pull the API catalog/source route list from the application under test.
2. Pull the OpenAPI spec of the **exact release/build**.
3. Reconcile gateway, load balancer, service mesh routing, and plugin registrations.
4. Use **anonymized** access logs to spot low-frequency paths and legacy APIs.
5. Inspect ZAP History to record methods/paths actually sent.
6. Normalize `/orders/N-101` and `/orders/S-201` to `/orders/{id}`.
7. Build a source-only/spec-only/runtime-only table and investigate every gap.
8. Attach route owner, data sensitivity, and scope/test permissions.
9. Reconcile beyond REST: GraphQL operations, WebSocket events, webhook endpoints, async consumers.
10. Lock the inventory version per release with diff auditing on changes.

**Do not point the crawler at every host found in logs**: logs may contain out-of-scope integration URLs. An approved scope allowlist must govern scan targets.

## 26. Beyond HTTP Routes: GraphQL, WebSocket, and Async Flows

A complete API surface is not limited to REST GET/POST:

- **GraphQL:** a single URL `POST /graphql` carries many queries/mutations/field accesses; counting one path understates business operations.
- **WebSocket:** `/ws` has events/messages with their own roles and states.
- **gRPC:** service/method names and proto schemas require appropriate inventories/authorized harnesses.
- **Queues/consumers:** payment events setting PAID state may arrive via workers and never appear in ZAP HTTP History.
- **Webhooks:** must verify signature/timestamp/idempotency rather than trusting every HTTP 200.
- **Scheduled jobs:** transition states or process data outside the request path.
- **Feature flags:** an endpoint may exist yet activate only for a specific tenant/plan.
- **Mobile-only APIs:** same host yet different versions/headers than the web client.

**This lesson's denominator is only the 14 defined HTTP operations**; do not claim it covers the entire system if the enterprise also has gRPC, queues, and mobile APIs.

## 27. Distinguishing Redirect/Login HTTP Responses From Backend Coverage

A request sent to `GET /api/v1/orders` may receive:

- `302` to the login page.
- `200 text/html` of a single-page app fallback.
- `401` from the gateway due to an expired bearer token.
- `403` from a WAF.
- `404` due to wrong API version.
- `200 application/json` from the intended handler.

Only the last line can proceed to **functional/authorization assertions** when principal and fixture are valid. The others may be useful to test **authentication enforcement**, yet do not prove business logic inside the handler was tested.

### 27.1. Proof of Backend Reached

Where possible, use these signals:

```text
run_id -> request_id -> gateway trace -> backend service trace
     -> handler/controller -> request scope/tenant
     -> safe response shape -> observed status
```

Do not log raw access tokens or customer data. A WAF block can be a compensating control, yet it is **not equivalent to a code fix or backend coverage**.

## 28. ZAP: Importing OpenAPI Does Not Mean Everything Was Checked

**OWASP ZAP OpenAPI Support** helps import definitions and can generate requests/resources depending on version and configuration. Items to verify:

- Host/target URL matches the authorized environment.
- OpenAPI version/profile matches the build; 12/14 operations are in the spec.
- ZAP Context includes only approved paths/hosts.
- Does not automatically follow redirects out of scope.
- Test account session/authentication is valid.
- Auth verification endpoint reflects real logged-in state.
- Sites Tree is not used as proof of all authenticated roles.
- Header/body templates contain valid synthetic data.
- Stateful/mutating operations are not arbitrarily active-scanned.
- Passive scan queue finishes before exporting the report.
- Actual History contains requests/responses matching the exact build and role.
- Report timestamp/run ID matches the collector.

With 0 findings and 9/14 operations, ZAP may have run properly while **harness/configuration was insufficient**. Priority remediation is **adding discovery/roles/fixtures/workflows**, not increasing scan aggression against production.

### 28.1. Do Not Misunderstand Passive Scanning

ZAP passive scanning mainly analyzes observed requests/responses; it does not craft business payloads to reach PAID state, assume the finance role, or test foreign-object access. If only passive scanning runs and traffic never hits refund/partner routes, **0 alerts on them means no data**.

## 29. ZAP Authenticated Scanning: Conditions for Trustworthiness

Before accepting DAST results for a role:

1. Does the test account truly exist and contain only synthetic data?
2. Is the authentication method/session handling configured and tested successfully?
3. Can a verification URL like `/me` confirm principal/role?
4. Is there a valid script/sequence to refresh tokens when sessions expire?
5. Does the app have anti-CSRF/MFA/nonces requiring a custom scanner test workflow?
6. Does the Context regex keep traffic within scope?
7. Do protected GETs return data matching the right principal?
8. Are cookies/tokens secured and excluded from exported artifacts?
9. Do negative cross-role tests confirm the principal **is still logged in**?
10. Do concurrent role/tenant tests risk mixing up sessions?
11. Do scan health/logs record auth failures instead of alert counts alone?
12. Are backend request logs sufficient to prove the handler was reached?

Never weaken production security controls (MFA, CSRF, session expiry) just to make a scanner run easier. If an auth context cannot be established, **mark NOT_COVERED** and build an approved test harness.

## 30. Why Is "One Logged-In User" Still Not Enough?

If ZAP only has Alice:

- It can verify Alice accessing Alice's order.
- It cannot be sure Bob's order exists without a fixture/service test oracle.
- It cannot verify the Bob→Bob positive control.
- It cannot test **Alice→Bob / Bob→Alice** bidirectionally without Bob.
- It cannot test finance or partner functions.
- It cannot exercise the payment callback as Alice.
- It cannot evaluate admin/support denials across all role policies.
- It cannot treat a 401 alert on refund as proof of safe refund logic.

Authz policy is a **relationship between principal and resource**, not a single property on a URL. Even if 100% of URLs return HTTP responses, the role matrix can remain almost empty.

## 31. Semgrep: Clean Results Speak Only to Checked Rules and Sources

Semgrep can execute rule-based matching/taint analysis depending on rule pack/engine. If a scan misses BOLA or an incorrect refund state:

- Do the rules know the authorization policy of tenants north/south?
- Were source modules `InvoiceController` and `RefundService` actually scanned?
- Were any files skipped by `.semgrepignore`/targeting/size/timeout?
- Does the rule pack contain patterns for business-specific state machines?
- Are sanitizers/guards located in middleware the tool does not model?
- Did method/route renames break a custom rule match?
- Was the scan PR diff-only or full default branch?
- Are rule exceptions/baselines hiding an accepted finding?

**0 Semgrep blocking findings** does not equal "every tenant rule verified." You can write a **custom rule** to catch a specific anti-pattern, yet complex policy logic usually requires unit/integration/authorization regression tests.

### 31.1. Illustrative Rule Only for Recognizing an Anti-Pattern

```yaml
# Semgrep custom rule sketch for a fictional Python codebase.
rules:
  - id: lab-invoice-fetch-without-obvious-guard
    languages: [python]
    severity: WARNING
    message: "Review invoice query and verify tenant authorization."
    patterns:
      - pattern: $REPO.get_invoice($ORDER)
```

Pattern rules like this **cannot prove** lack-of-guard: they can alert on safe code if the guard sits in another layer, or miss vulnerable code using a different API. Never use it as BOLA proof and never set "no match" as an authorization quality gate.

## 32. CodeQL: Dataflow Queries Do Not Automatically Know All Business Rules

CodeQL can analyze source, dataflow, taint flows, and security queries packaged by language/version. Yet preventing **Alice from viewing Bob's invoice** is a business policy depending on tenant, permissions, state, and ownership; generic query packs do not automatically know valid object sets.

Checkpoints:

- Did database extraction include `InvoiceController`/`RefundService` and payment adapters?
- Did Java/Kotlin build mode cover all modules/compilation units?
- Does the query pack/version include queries suited to the issue class?
- Do framework models understand existing security guards?
- Is there a valid custom query flagging sinks without authorization?
- Did scope cover main/release branches or only PRs?
- Do SARIF uploads have consistent categories/partial fingerprints?
- Did the run suffer query timeouts/errors, empty database, or missing report?
- Are results **stale** from a prior commit?
- Were findings in test/generated/vendor modules filtered properly?

Zero CodeQL SQL injection alerts **says nothing** about whether finance can refund an order still in APPROVED state. **Domain assertions** in the test suite are required.

## 33. Do Not Force SAST to Detect Every Business Logic Flaw

Sensible division of responsibility:

| Question | Is SAST Helpful? | What Runtime/Integration Tests Need |
|---|---|---|
| Does a SQL query concatenate untrusted input? | Semgrep/CodeQL have rules/dataflow. | Test SQL semantics with synthetic data. |
| Does a handler call an authorization guard on one branch? | Static review/custom queries can hint. | Cross-tenant positives/negatives. |
| Can finance refund before PAID? | Custom lint might spot missing constraints, reliability depends on models. | State machine fixtures and side-effect assertions. |
| Can a payment callback be replayed? | Can inspect signature verification code. | Signed fake events, replay/idempotency tests. |
| Does a partner see only contracted data? | Hard to infer contract policy statically. | Role/partner fixtures and field-level assertions. |
| Did the auth session expire mid-scan? | Not SAST's job. | ZAP auth verification and test harness. |

**Leverage SAST to check what it can model, without assuming every business invariant can be expressed as a rule.**

## 34. Interpreting Zero Findings Across Different Scanner Coverages

Illustrative example:

```text
Semgrep:
  required critical source files: 100
  scanned without skips:          98
  timeout/skipped:                 2
  blocking findings:              0
  conclusion: INCOMPLETE_CRITICAL_SOURCE_COVERAGE

CodeQL:
  target commit:                  c123-example
  database creation:              succeeded
  payment-adapter module:         extraction NOT VERIFIED
  blocking results:               0
  conclusion: DATABASE_COVERAGE_NOT_PROVEN

ZAP:
  required HTTP operations:       14
  valid observed operations:       9
  required role/workflow cases:   40
  verified cases:                 14
  high/medium alerts:             0
  conclusion: PARTIAL_DAST_COVERAGE
```

All three tools show **0 blocking alerts**, yet none satisfies release PASS conditions. Never combine `98/100` source coverage with `9/14` API coverage; **their units of measurement differ**.

## 35. Testing Failure Diagram: A Run Can Be "Green" at the Wrong Layer

```mermaid
flowchart TD
    A["CI security job finished"] --> H{"Scanner health & report integrity valid?"}
    H -- "No" --> ERR["SCAN_ERROR / NOT_EVALUATED"]
    H -- "Yes" --> B{"Required inventory correct?"}
    B -- "No" --> INV["INVENTORY_GAP"]
    B -- "Yes" --> C{"Required principal/fixture/state coverage complete?"}
    C -- "No" --> COV["COVERAGE_GAP"]
    C -- "Yes" --> D{"Policy-blocking verified findings?"}
    D -- "Yes" --> BLOCK["BLOCK or approved exception"]
    D -- "No" --> PASS["PASS_WITHIN_VERIFIED_SCOPE"]
```

The gate is not "punishing" the scanner for failing to infer domain logic when the test harness is missing; the gate **blocks releasing on an under-evidenced claim**, or requires an explicit approved exception.

## 36. Outputs From Each Layer Must Have Provenance

| Artifact | Minimum Content | Verification |
|---|---|---|
| `semgrep-results.json` | Run ID, commit, ruleset, target files, skips/errors. | Source scope and scan completion. |
| `codeql.sarif` | Commit, query pack, extraction outcome, result paths. | Database/query completeness and SARIF parse. |
| `zap-report.json` | Target, context, auth state, scan types, alerts. | Exact build/scope, passive queue completed. |
| `endpoint-inventory.csv` | Expected method/path from source/spec/gateway. | Denominator and owner. |
| `role-case-results.json` | Expected vs observed status/body/side effect. | Principal/fixture/state assertions. |
| `deployment-manifest.yaml` | Image digest, config revision, environment. | Same target build as scanned. |
| `decision-record.yaml` | Gate inputs, reasons, exception/approver. | Reproducible decision/audit. |

**Keep raw artifacts behind proper ACLs**, and never mix hosts/tokens/test PII into public job summaries. Maintain retention and incident purge plans when access leaks or accidental uploads happen.

## 37. Sample Ledger Linking Test Cases and Evidence

```json
{
  "run_id": "AUTHZ-20261203-01",
  "service": "orders-api",
  "environment": "staging",
  "artifact_digest": "sha256:<verified-image-digest>",
  "cases": [
    {
      "case_id": "A-04",
      "operation": "GET /api/v1/orders/{orderId}/invoices",
      "principal": "synthetic-alice",
      "resource": "S-201",
      "expected": {"status": "DENIED", "no_foreign_invoice": true},
      "actual": {"status": 200, "foreign_invoice_returned": true},
      "fixture_positive_control": "A-05: PASS",
      "identity_control": "AUTH-ALICE: PASS",
      "result": "FAIL_CONFIRMED_IN_LAB"
    },
    {
      "case_id": "R-04",
      "operation": "POST /api/v1/orders/{orderId}/refund",
      "principal": "synthetic-finance",
      "resource": "N-101",
      "before_state": "APPROVED",
      "expected": {"state": "APPROVED", "fake_refund_count": 0},
      "actual": {"state": "REFUNDED", "fake_refund_count": 1},
      "result": "FAIL_CONFIRMED_IN_LAB"
    }
  ]
}
```

This is **fictional data illustrating post-test results**, not a report from any live environment. For async clients, wait a bounded window to read back event/state, verify the fake provider, and check correlation IDs before marking FAIL/CONFIRMED.

## 38. When to Mark "False Positive" vs. "Test Gap"

| Scenario | Correct Classification |
|---|---|
| ZAP reports XSS, yet response is properly encoded with no execution context after verification. | Possible false positive, record evidence. |
| ZAP misses BOLA because only Alice→own invoice was tested. | Test coverage gap, not yet a scanner detector miss. |
| ZAP has a BOLA rule configured with A/B fixtures, foreign data actually leaks, yet rule stays silent. | Candidate detector miss, verify proper setup. |
| CodeQL misses RefundService because the module is absent from the database. | Extraction/coverage gap. |
| Semgrep skips 2 critical files due to timeout. | Scanner execution partial coverage. |
| Run executed on old build, yet dashboard tags new build. | Report provenance/staleness error. |
| Session expired, test gets 401 and calls it "denied." | Test harness/auth verification error. |
| Verified authorization bug found on retest while alert count stays 0. | Business logic finding independent of generic alert count. |

Never use the "mark false positive" button to erase a coverage gap; fix the test plan/fixtures or record a scope exception.

## 39. Remediation Plan for the Two Fictional Findings

**A — Missing tenant guard when reading invoices:**

- Query orders and invoices via a repository enforcing backend-verified tenant scoping.
- Enforce object-level authorization **before returning data or download links**.
- Never treat a client-supplied `tenantId` as proof of permission.
- Check both metadata and related file/download endpoints.
- Add tests for A→A, B→B, A→B, B→A, guest denied, and other roles.
- Prevent error responses from leaking ID existence if policy requires concealment.

**B — Refund before PAID:**

- Enforce state transition guards within an atomic transaction or controlled workflow engine.
- Require finance permission on the backend alongside tenant/transaction policy.
- Confirm PAID comes from a **verified payment event**, never a header or client flag.
- Verify idempotency for retries and event replays.
- Produce no side effects before guards pass; record audit logs.
- Unit + integration tests for valid and invalid states.
- Re-run against the fake payment provider before release.

Both changes must be verified on the **exact build**, and DAST must not reuse states/fixtures from prior runs without resetting.

### 39.1. Backend Safe-Control Pseudocode

```python
# Illustrative pseudocode: not a complete framework or production code.
def get_invoice(order_id, principal, repository):
    order = repository.get_order(order_id)
    if order is None:
        raise NotFound()
    if not policy.can_read_invoice(principal, order):
        raise NotFound()  # or Forbidden per contract
    return repository.get_invoice_for_order(order.id)

def refund(order_id, finance_principal, request_key, repository):
    # Repository must provide transactions/locking or concurrency controls.
    with repository.transaction():
        order = repository.lock_order(order_id)
        policy.require_finance_scope(finance_principal, order)
        if order.state != "PAID":
            raise InvalidState("refund requires PAID")
        if repository.was_refunded(order.payment_id, request_key):
            return repository.previous_result(order.payment_id, request_key)
        result = fake_payment_provider.refund_once(
            order.payment_id, request_key
        )
        repository.record_refund_and_state(order.id, result, "REFUNDED")
        return result
```

**Code limitation:** a DB transaction does not span an out-of-process external provider; real-world safety requires **outbox/saga/idempotency and retry reconciliation** architectures rather than holding long database locks during payment gateway calls. The example's goal is illustrating **authorization + state guard + idempotency** before side effects.

## 40. Fix Verification Cannot Rely Solely on a New Scanner Report

After developers fix the code and CI builds a new artifact, the verification plan needs two kinds of evidence:

**Source-level:** exact source commit; Semgrep/CodeQL succeeded on required sources/modules; review confirms tenant guard and state guard; unit tests for ID ownership, transitions, and idempotency pass; no alternate code path bypasses controls.

**Runtime-level:** exact image digest deployed to staging; synthetic test accounts still valid; positive owner/finance controls pass; negative foreign invoice and refund-before-PAID are rejected; zero unexpected side effects; required role and object cases recorded in the ledger.

A new `0 High` report on the same 9/14 operations **does not prove** the two findings were fixed. Only when cases A-04/R-04 and related controls rerun on the exact build can you mark `FIX_VERIFIED_IN_TESTED_SCOPE`.

### 40.1. Do Not Overlook Asynchronous Workflow Complexity

- `POST /refund` may return accepted/queued while a worker processes later.
- Observe fake payment side effects after a bounded wait.
- Use distinct correlation keys and idempotency keys per case.
- If final outcome cannot be observed, mark `INCONCLUSIVE_ASYNC`.
- Set maximum timeouts and cleanup/reconciliation plans.
- When a request is rejected, both order state and fake provider transaction count must remain unchanged.
- Never use a single HTTP status as proof of no refund.

## 41. Quality Gates Must Also Block Missing Required Evidence

An illustrative internal policy:

```yaml
# Lesson schema, not official GitHub/ZAP/Semgrep config.
security_quality_gate:
  target: "orders-api"
  expected_manifest_version: "orders-inventory-v1"
  require_scan_health:
    semgrep: "COMPLETE"
    codeql: "COMPLETE"
    zap: "COMPLETE"
  require_source_integrity:
    full_commit_sha_and_artifact_digest_match: true
    critical_modules_analyzed: true
    reports_parseable_and_fresh: true
  require_api_coverage:
    operation_count: 14
    operation_validated_count_min: 14
    required_authz_workflow_cases: 40
    verified_required_cases_min: 40
    critical_negative_assertions_failures_max: 0
  required_principals:
    - guest
    - customer-north
    - customer-south
    - finance
    - partner
    - admin
    - payment-service
  allow_not_applicable_only_with_review: true
  finding_policy:
    block_verified_critical_or_high: true
    block_regression_in_protected_flow: true
  on_unknown_or_missing_evidence: "BLOCK_OR_SECURITY_APPROVAL"
  artifact_retention: "restricted-per-org-policy"
```

The numbers **14 and 40** are mandatory in **this scenario**; real products should derive them from reviewed inventories and risk-classification policies, not hardcode 100% thresholds for every out-of-scope test type.

### 41.1. An Exception Is Not a Silent Pass

If for safety reasons the payment service cannot be actively tested on staging, the policy requires:

- Describing the case ID and why it cannot run yet.
- Alternative controls/evidence (contract tests, unit/integration tests with fake provider).
- Risk owner/approver, TTL, and release bounds.
- Commitment to test once an appropriate environment exists.
- Keeping `NOT_COVERED_APPROVED_EXCEPTION` visible on the dashboard.
- Never inflating `verified_count` to 40 by faking a PASS.

## 42. Pseudocode for Evaluating a Three-Layer Gate

```python
def evaluate_security_gate(run):
    # Logic pattern, not vendor tool code.
    if not run.artifact_matches_scans:
        return "BLOCK_PROVENANCE_MISMATCH"

    if not run.scanners_healthy_and_reports_valid:
        return "NOT_EVALUATED_SCAN_ERROR"

    if run.inventory_version != run.approved_inventory_version:
        return "BLOCK_INVENTORY_CHANGE_REVIEW"

    if run.required_operations != run.validated_operations:
        return "BLOCK_ENDPOINT_COVERAGE_GAP"

    if run.required_cases != run.validated_required_cases:
        if not run.approved_exception_covers_all_missing_cases:
            return "BLOCK_AUTHZ_WORKFLOW_COVERAGE_GAP"

    if run.confirmed_blocking_findings:
        if not run.valid_timebound_risk_exception:
            return "BLOCK_VERIFIED_SECURITY_FINDING"

    return "PASS_WITHIN_APPROVED_SCOPE"
```

The main point is **checking provenance, health, and coverage before evaluating 0 findings**. In a production policy, also check severity/asset exposure, data quality, scan skip/error taxonomy, approval authority, and policy evaluator immutability.

### 42.1. Limitations of This Logic

Do not treat `run.confirmed_blocking_findings=false` filled in by a contributor in a PR as trusted input. The collector/policy evaluator must fetch artifact/case results from **trusted CI jobs**, verify signatures/run provenance where available, and check secrets/permissions. A scanner error or missing report must never shrink the denominator.

## 43. CI/CD Implemented Across Three Verification Layers

```mermaid
flowchart LR
    PR["Pull request"] --> BUILD["Build + source revision"]
    BUILD --> SAST["Semgrep / CodeQL"]
    BUILD --> DEP["Deploy test build + digest"]
    DEP --> INV["Inventory source/spec/gateway diff"]
    DEP --> AUTH["Synthetic identities + state fixtures"]
    AUTH --> DAST["ZAP permitted tests"]
    AUTH --> DOMAIN["Positive/negative role/workflow assertions"]
    SAST --> Q["Trusted policy evaluator"]
    INV --> Q
    DAST --> Q
    DOMAIN --> Q
    Q --> REL{"Release approval"}
    REL -- "Blocked" --> REPAIR["Fix, enhance coverage or exception"]
    REL -- "Eligible" --> ROLL["Controlled rollout"]
```

For PRs from untrusted sources, **never expose privileged test credentials, signing keys, or production network access** to contributor-controlled code. DAST should run after build review on dedicated staging/runners using least-privilege synthetic accounts.

### 43.1. Separating Fast Checks and Deep Checks

- **PR fast gate:** Semgrep, CodeQL (or language-equivalent policy), unit/security tests, inventory diff, no live production calls required.
- **Staging required gate:** healthy scans + authenticated API tests + critical role/object/state cases + scoped ZAP/DAST.
- **Scheduled deeper suite:** expanded role/tenant permutations, complex workflows, API discovery drift, versioned dependency/query scans.
- **Release audit:** anchored on artifact digest, production deployment policy, and approved exceptions.

Do not treat a scheduled deep suite as an excuse to drop essential regression tests from the release path.

## 44. Inventory Drift Must Be Measured as a Major Change

After a sprint, the API team adds `POST /api/v1/orders/{id}/cancel` without updating OpenAPI or the test matrix.

If the denominator stays 14 and old tests pass 14/14, the dashboard shows **100%** yet is factually wrong. The workflow needs:

1. Source/gateway route diff detects the new operation.
2. Product owner declares role, data sensitivity, and expected state.
3. Test inventory grows to 15 operations if the endpoint is in scope.
4. New positive/negative test cases are created.
5. OpenAPI/contract is updated, or omission rationale is recorded if internal-only.
6. Gate detects `inventory_version` no longer matches the approved baseline.
7. Tests run and coverage is tracked before allowing release.
8. Denominator change is recorded on the dashboard to prevent blind percentage comparisons.

**Yesterday's 14/14 coverage is not automatically today's 14/15.**

## 45. Proper Multi-Dimensional Coverage Formulas

Every coverage metric must declare **counting unit, required set, timestamp, and PASS conditions**.

\[
OperationCoverage(T)=
\frac{|\{o\in O_T:\ observed\_valid(o)\}|}{|O_T|}
\]

\[
CaseCoverage(T)=
\frac{|\{c\in C_T:\ valid\_assertion(c)\}|}{|C_T|}
\]

Where:

- `O_T` is the set of reviewed required method/path operations at time `T`.
- `C_T` is the set of required role/object/state test cases at the same time.
- `observed_valid` requires the exact host/build/HTTP method and request reaching the intended handler.
- `valid_assertion` requires exact principal/tenant/fixture, expected status/body/side effect, and evidence.
- `NOT_RUN`, `SCAN_ERROR`, and `PENDING` cases are excluded from the numerator.
- Cases with approved exceptions may only be excluded/listed separately under audited policy, never silently deleted.

**At baseline:** `OperationCoverage=9/14≈64.29%`; `CaseCoverage=14/40=35%`. Increasing coverage may cause alert counts to rise as previously untested bugs become visible—this is a **detection-surface success**, not necessarily worsening code quality.

## 46. Risk-Weighted Coverage Ratio

Not all operations carry equal importance. For refunds and payment webhooks, missing one endpoint may be far riskier than missing a public catalog GET.

A supplemental metric:

\[
RiskWeightedCoverage =
\frac{\sum_{c\in C} w_c\,I(c\text{ verified})}
{\sum_{c\in C} w_c}
\]

Where `w_c` is approved by risk owners, versioned, and backed by transparent criteria. This is a **supplemental metric**, not a replacement for raw coverage or the list of untested cases.

Example: 40 cases consist of 10 critical (weight=3) and 30 standard (weight=1) → total weight=60. Baseline has 14 verified comprising 2 critical and 12 standard → weighted points=2×3+12=18, i.e. **30%** even though raw case coverage is **35%**. The gap highlights missing critical cases.

**Never use a weighted average to mask an untested critical required case**; policy may mandate 100% critical cases alongside aggregate KPIs.

## 47. When a Report Is Clean Because Endpoints Were Not Discovered

Typical causes:

| Cause | Symptom | Action |
|---|---|---|
| OpenAPI missing route | Present in source/gateway, absent from spec. | Contract drift review, add to inventory. |
| Feature flag/plan gate | Route activates only on another tenant. | Test authorized plan fixture. |
| API version rewrite | Gateway rewrites `/v1`↔`/v2`. | Verify actual request routing. |
| WebSocket/GraphQL | One URL hides multiple logical operations. | Split protocol-level actions. |
| ZAP Context exclude regex | URL outside include rules. | Review scope policy and fix with approval. |
| Route lacks traffic | Sites Tree lacks node. | Send authorized read-only/fixture request. |
| Build differs from spec | Spec from new commit, staging is old. | Capture real digest/commit. |
| Session 302/401 | Request never reaches authenticated handler. | Verify auth context. |
| Proxy/CDN caches | App never receives request. | Inspect backend traces. |
| POST excluded for safety | Mutating endpoint untested. | Create fake integration/cleanup or exception. |

Do not send automated spiders beyond the target allowlist to "find more routes"; discovery must respect network boundaries and side effects.

## 48. When a Report Is Clean Because Roles Were Not Checked

Different roles can hit the same URL yet see different data. If the scanner uses only admin:

- Admin may read every object by policy, **failing to test customer tenant isolation**.
- Denials requiring a specific role (finance vs. customer) are not covered by admin success.
- Partner contract field filtering differs from admin results.
- Payment-service identity/callbacks cannot be simulated with a normal user token.
- A support role may read metadata but not full invoices.
- Feature flags may be enabled for tenant A and disabled for B.

Conversely, using only customer Alice as the scanner account may miss admin/finance routes entirely. **Role coverage is a list of principled test cases**, not simply counting logged-in accounts.

## 49. When a Report Is Clean Because Only Happy-Path States Were Tested

A workflow test always following `DRAFT → SUBMITTED → APPROVED → PAID → REFUNDED` may PASS, while **invalid state transitions** remain permitted by the backend.

Examples of negative transitions to verify:

| Start State | Action | Actor | Expected |
|---|---|---|---|
| DRAFT | approve | Finance | Deny, unchanged. |
| APPROVED but unpaid | refund | Finance | Deny, unchanged. |
| PAID | refund | Customer | Deny, unchanged. |
| PAID | refund twice | Finance | Single effect per idempotency policy. |
| SUBMITTED | submit again | Customer | Reject or idempotent per contract. |
| CANCELLED | approve | Finance | Deny, unchanged. |
| PAID | fake webhook replay | Fake service | No duplicate payment. |
| Order north | refund | Finance scoped only south | Deny, unchanged. |

**Role allow and state allow are two independent checks.** Finance with the right role must still be rejected if the order is not yet PAID.

## 50. Non-Scanner Evidence Needed for Business Logic

- State-machine spec and business invariants approved by the product owner.
- Integration contract with the fake payment provider.
- Before/after states of synthetic orders and payments.
- Event traces with correlation IDs, containing no tokens or PII.
- Verified actor/tenant/session for every request.
- DB transaction/reconciliation evidence in staging/lab.
- Idempotency keys and retry outcomes.
- Deployment digest and config revision.
- Clear timestamp timezone and run ID.
- Concurrency/race testing documentation per policy.
- Fixture cleanup results and restored baseline state.
- Manual triage verdict distinguishing real bugs from test harness flakiness.

This evidence makes a finding **reproducible, verifiable, and closable after remediation**, rather than an anecdote that "the refund button behaved strangely."

## 51. Organizing a Postmortem: Why Did the Pipeline Falsely Turn Green?

An investigation may uncover five causes:

1. **Wrong denominator:** the team took the 12 OpenAPI operations as "all endpoints," missing partner/webhook.
2. **Misinterpreted observation:** 9 operations were observed, yet the dashboard displayed "OpenAPI imported = complete."
3. **Missing identities:** only Alice/admin existed; no Bob, finance, partner, or service identity.
4. **No stateful test harness:** neither APPROVED-unpaid nor PAID state on fake payments was created.
5. **Gate checked alert count instead of coverage:** the pipeline passed on ZAP=0 without inspecting `14/40 verified cases`.

What must change are **processes, ownership, test data, and decision semantics**, not merely adding more scanners or tweaking severity rules.

### 51.1. Distinguishing Responsibilities in the Incident

- Developers own the missing tenant/state guard bugs.
- QA/test engineering owns case definitions, assertions, and fixtures.
- AppSec owns result evaluation, policy, and triage guidance.
- API/platform owner owns inventory/source/spec/gateway reconciliation.
- CI/SRE owns scan health, artifact provenance, and trusted gates.
- Product/risk owner approves state machines, risk acceptance, and deadlines.
- Release manager decides under policy using evidence, never forcing alert counts to zero.

Do not blame a scanner when the testing system never supplied the data needed for detection.

## 52. First 48-Hour Remediation Plan (Illustrative)

| Phase | Action Items | Output |
|---|---|---|
| Upon discovery | Scope both bugs in staging; verify no out-of-scope testing occurred. | Incident/issue record, owner, and impact assumption. |
| Initial investigation | Bind test accounts, exact build, affected routes, and positive/negative evidence. | Verified findings with restricted evidence. |
| Containment | Restrict risky functionality in affected environments per policy; do not blindly roll back production. | Mitigation record with TTL/approver. |
| Source fix | Tenant guard for invoices, state/idempotency guard for refunds. | Patch + unit/integration tests. |
| Expand coverage | Update inventory, Bob/finance/partner/stand-in service identities. | 14 operations and 40 case definitions. |
| Test deploy | Deploy exact digest to staging; run auth/state/side-effect checks. | Fix verification and coverage evidence. |
| Release decision | Gate on health+coverage+findings, bounded exceptions. | Reasoned PASS/BLOCK/REVIEW decision. |
| Follow-up | Canary/prod affectedness review, regression, and dashboard trends. | Ownership/time-bound tasks. |

"48 hours" merely names an **illustrative action plan**, not a required SLA commitment for every organization. Exact timelines are dictated by severity and policy.

## 53. Comparing Before and After Completing the Test Suite

Fictional table after the team updated source/spec/fixtures and fixed both findings:

| Metric | Initial Scan | Post-Remediation (Fictional) |
|---|---:|---:|
| Expected operations | 14 | 14 |
| OpenAPI coverage | 12/14 | 14/14 (if contract owner updates) |
| Valid observed operations | 9/14 | 14/14 |
| Verified required role/workflow cases | 14/40 | 40/40 |
| Semgrep critical file coverage | 98/100 | 100/100 |
| CodeQL critical modules | Payment adapter unverified | Extraction covers reviewed modules |
| ZAP High/Medium alerts | 0 | 0 |
| Confirmed security defects | Insufficient assertions | 2 detected and fixed with verification |
| Release gate | **BLOCK_COVERAGE_GAP** | **ELIGIBLE_WITHIN_SCOPE** if criteria truly met |

Values in the right column are **fictional targets**, not executed run results. A good test suite can make finding counts **rise before falling**; what matters is rising coverage, verified issues, fixes, and regression proof.

### 53.1. Why Not Say "The Pipeline Caught 2 Bugs From the Start"?

Both bugs were found by **adding precise negative tenant and state tests**. They may have pre-existed; there is no evidence they were introduced the same day testing ran. Separate `newly observed` from `newly introduced`.

## 54. A Good Dashboard Must Report Unknown Data

```text
Orders API | staging | run DAST-20261202-01 | example data

Scanner health:
  Semgrep  COMPLETE with 2 critical files skipped => coverage incomplete
  CodeQL   COMPLETE, payment-adapter extraction not verified
  ZAP      COMPLETE, report valid for 9 observed operations

Coverage:
  Required HTTP operations:        14
  Valid observed operations:        9   (64.29%)
  OpenAPI defined operations:      12   (85.71%)
  Required authz/workflow cases:   40
  Verified cases:                  14   (35.00%)
  Invalid auth fixtures:            3
  Invalid object fixtures:          2
  Not run:                         21

Findings:
  ZAP High/Medium alerts:           0
  Verified issues at baseline:      not concluded
  Follow-up verified issues:        2 (synthetic case study)

Decision:
  NOT_RELEASE_READY: REQUIRED_COVERAGE_INSUFFICIENT
```

Dashboards must show **data freshness, owner, target build digest, scan rule/config changes**, and allow drilling down into each missing case. Never paint every box green just because `0` looks reassuring.

## 55. Brief Report for the Release Manager (Sample)

> **Orders API — Pre-Release Security Assessment (Fictional):** Semgrep/CodeQL/ZAP reported no blocking alerts in available outputs, yet the staging ZAP run validly observed only 9/14 HTTP operations; the test matrix has verified only 14/40 role/object/workflow cases. Two partner/webhook routes are absent from OpenAPI, and finance/payment service identities remain untested. Therefore **evidence is insufficient to approve release under policy**, regardless of the dashboard showing "0 High." In follow-up synthetic tests, the team verified one cross-tenant invoice disclosure issue and one refund-before-PAID issue; developers and test owners are adding fixes, fixtures, regression cases, and evidence on the exact build. Do not conclude production status without a separate evaluation.

This is a **sample report**, not real organizational output. A quality report clearly states **knowns, unknowns, decision, and next actions**, never using "clean = safe" as a slogan.

## 56. Practice Exercise A — Counting What Is Missing

Using the data:

```text
Expected method/path operations: 14
OpenAPI operations:             12
Validly observed in ZAP:         9
Required authz/workflow cases:  40
Verified cases:                 14
Invalid-session cases:           3
Invalid-fixture cases:           2
Not run:                        21
High/Medium ZAP alerts:          0
```

**Questions:**

1. What is OpenAPI completeness?
2. What is operation observation coverage?
3. What is authz/workflow case coverage?
4. Do the 3 cases using expired sessions count as PASS?
5. Do the 2 cases using non-existent IDs count as negative authorization PASS?
6. How many operations were unobserved?
7. Can we say "no vulnerabilities" from ZAP's 0 alerts?
8. Is the denominator 14 or 12 when evaluating required surface?
9. Why is BOLA still untested even though GET invoice was observed?
10. Which gap category does untested finance refund belong to?

**Answers:** 12/14≈85.71%; 9/14≈64.29%; 14/40=35%; the 3 and 2 are invalid so not added; 5 missing operations; cannot say the whole app is safe; denominator must come from the complete reviewed inventory.

## 57. Practice Exercise B — Designing Negative Authorization Tests

Given synthetic fixtures:

```text
Alice: north; order N-101; invoice INV-N-101
Bob: south;   order S-201; invoice INV-S-201
```

Write **at least six assertions** verifying:

- Alice reads her own invoice.
- Bob reads his own invoice.
- Alice cannot read Bob's invoice.
- Bob cannot read Alice's invoice.
- Guest cannot read invoices.
- Denied requests do not leak invoice metadata/download URLs.
- Test principals stay authenticated across all requests.
- Target build/fixture state is identical between positives and negatives.

**Common mistake:** merely asserting "HTTP 404" without verifying the foreign ID truly exists, or having the negative request fail with 401 due to an expired auth cookie. A correct solution explains how to distinguish those two cases.

## 58. Practice Exercise C — Writing a Payment State Transition Table

Complete the table:

| Start | Event | Actor | Expected State | Side Effect |
|---|---|---|---|---|
| DRAFT | submit | Owner | SUBMITTED | No payment. |
| SUBMITTED | approve | Finance | APPROVED | No refund. |
| APPROVED | verified payment | Signed fake callback | PAID | One fake payment confirmation. |
| PAID | refund | Finance | REFUNDED | One fake refund. |
| APPROVED | refund | Finance | **APPROVED** | **No refund**. |
| PAID | refund | Customer | **PAID** | **No refund**. |
| REFUNDED | refund retry | Finance | REFUNDED | No second refund. |
| APPROVED | invalid payment callback | Untrusted | APPROVED | Does not transition to PAID. |

Add assertions for tenant, idempotency key, audit, atomicity, event replay, and cleanup. Never test against a real provider; use a fake provider whose side effects can be counted.

## 59. Practice Exercise D — Designing a CI Gate When Scanners Report Clean

Given a pipeline:

```text
semgrep_exit = 0
codeql_exit = 0
zap_exit = 0
zap_alerts = 0
openapi_routes = 12
expected_routes = 14
observed_routes = 9
verified_role_cases = 14
required_role_cases = 40
```

**Tasks:**

1. Design check ordering: provenance → health → inventory → role/workflow coverage → blocking findings.
2. Write the appropriate return status.
3. Specify which inputs must be verified by a trusted collector.
4. Identify 3 columns/dashboards that must be reported separately.
5. Propose how to handle when the finance identity is not provisioned.
6. Propose a TTL-bounded exception if webhooks cannot be tested on staging.
7. Prevent an empty report caused by an upload error from being treated as `0 alerts`.
8. Set conditions to re-enable release eligibility.

**Answer:** `BLOCK_COVERAGE_GAP` or `REVIEW_REQUIRED` per policy, never `PASS` solely from exit codes and 0 alerts.

## 60. Practice Exercise E — Triaging a Misleading HTTP 200

A tester observes Alice→S-201 invoices returning 200. Answer:

1. Is it a login page or SPA fallback rather than invoice JSON?
2. Is Alice's session still valid?
3. Does ID S-201 genuinely belong to Bob in fixtures?
4. Did Bob→S-201 positive pass?
5. Could a cache/gateway response prevent the body from coming from the app?
6. Does the response contain actual foreign invoice data or only placeholders?
7. Do build digest/route/backend trace match?
8. Is it safely reproducible on the same fixture?
9. Verdict `VERIFIED_BOLA` or `INCONCLUSIVE`, and why?
10. Which patch/regression tests must be mandatory?

**Hint:** Do not conclude from status 200 alone. Must prove principal/object/response data and exact target. If all conditions hold and foreign invoice data truly leaked, this is a finding requiring remediation per policy.

## 61. Practice Exercise F — Building a 4-Week Coverage Improvement Plan

An illustrative phased plan, not a mandatory deadline:

| Phase | Priority | Output Evidence |
|---|---|---|
| 1 | Lock inventory from source, OpenAPI, and gateway; add 2 missing routes. | Reviewed inventory v2, operation IDs, and owners. |
| 2 | Provision Bob/finance/partner/fake payment test identities. | Auth verification, fixtures, and scope approval. |
| 3 | Add positive/negative tests for tenant, invoice, refund state, signature/idempotency. | 40-case ledger and reproducible tests. |
| 4 | Run required SAST/DAST/gate on exact build, remediate, and retest. | Health, coverage, verified issue closure, and decision record. |

If unable to complete within 4 weeks, adjust the plan to team capacity/risk; never shrink required cases by deleting hard-to-test items.

## 62. Grading Rubric (100 Points)

| Criterion | Points | Condition |
|---|---:|---|
| Explain clean report vs. covered scope | 15 | Does not equate 0 alerts with no vulnerabilities. |
| Inventory 14 operations/13 templates | 15 | Finds exact 2 contract gaps and 5 observed gaps. |
| Role/tenant authorization matrix | 20 | Complete positive/negative controls, valid principals and fixtures. |
| Stateful workflow/payment safety | 15 | DRAFT→PAID→REFUNDED, denied states, idempotency. |
| Semgrep/CodeQL/ZAP limitations | 10 | Distinguishes SAST, DAST, tool health, and missing evidence. |
| Coverage math and metrics | 10 | Computes 12/14, 9/14, 14/40 with correct denominators. |
| CI/CD gate and exception workflow | 10 | Fail-safe, provenance, review/TTL, and release criteria. |
| Reporting, safety, and evidence protection | 5 | Owner, data redaction, synthetic fixtures. |
| **Total** | **100** | Clear evidence and limitations. |

Fail the submission if the learner scans production/third parties without permission, uses real payment accounts/data, sends side-effecting refund requests, or deletes untested cases to inflate coverage.

## 63. Acceptance Checklist Before Signing Off on a "Clean Report"

| Group | Verification Question |
|---|---|
| Service scope | Exact service/API version/environment and expected build? |
| Source provenance | Commit, image digest, and config revision verified? |
| Scanner execution | Did Semgrep/CodeQL/ZAP actually run with valid exits/reports? |
| Freshness | Does the report belong to this exact run/build, not stale/cached? |
| Source coverage | Were critical files/modules analyzed without skips/timeouts? |
| CodeQL extraction | Do databases and query packs cover required languages/modules? |
| DAST inventory | Were method/path templates reconciled across source/spec/gateway? |
| Contract gaps | Do routes missing from OpenAPI have owners and handling? |
| Runtime discovery | Does HTTP History show actual requests hitting the right backend? |
| Auth state | Were test principals verified via trusted session/IdP? |
| Role coverage | Customer A/B, finance, partner, admin, and service identities sufficient? |
| Tenant/object | Do own and foreign fixtures exist, with positive/negative controls passing? |
| Body fields | No leaked foreign metadata or download links? |
| Workflow | Were legal/illegal state transitions and side effects tested? |
| Fake integrations | Do payment/refund/webhooks use only safe test providers/data? |
| Idempotency | Do retries/replays cause no duplicate effects? |
| Passive/active | Are ZAP mode and scan impact within approved scope? |
| Scanner findings | Are raw alerts distinguished from verified issues and manual domain tests? |
| Metrics | Do 14 operations and 40 required cases have versions/denominators? |
| Missing cases | Is NOT_COVERED displayed rather than auto-flipped to PASS? |
| Policy exception | Owner, approver, TTL, residual risk, and compensating control present? |
| Risk | Do critical routes/cases have dedicated requirements not masked by averages? |
| Gate | Health → coverage → findings, fail-safe on unknown? |
| Remediation | Do fixes have test proof on the exact artifact and env? |
| Audit | Are raw evidence, decisions, timestamps, and source refs retained? |
| Secrets | Are tokens/cookies/PII redacted, with ACLs/retention on artifacts? |
| Cleanup | Were synthetic fixtures reset and side effects reconciled? |

## 64. Official Documentation to Consult for Real Systems

| Source | Relevance |
|---|---|
| [OWASP API Security Top 10 2023](https://owasp.org/API-Security/) | BOLA, BFLA, business-sensitive resource flows, and API inventory. |
| [OWASP API1:2023 Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/) | Testing object authorization and owner boundaries. |
| [OWASP API5:2023 Broken Function Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa5-broken-function-level-authorization/) | Role/function-level enforcement. |
| [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) | Testing authentication, authorization, and business logic. |
| [OWASP ZAP OpenAPI Support](https://www.zaproxy.org/docs/desktop/addons/openapi-support/) | Spec import and target handling. |
| [OWASP ZAP Contexts](https://www.zaproxy.org/docs/desktop/start/features/contexts/) | Scope, include/exclude, and contexts. |
| [OWASP ZAP Authentication](https://www.zaproxy.org/docs/desktop/start/features/authentication/) | Auth methods/session handling. |
| [OWASP ZAP Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) | Job lifecycle/report policy. |
| [Semgrep CLI Reference](https://semgrep.dev/docs/cli-reference) | Targeting, scan/CI flags, and output/error handling. |
| [Semgrep Rule Writing](https://semgrep.dev/docs/writing-rules/overview) | Pattern/taint rules and model limits. |
| [CodeQL Code Scanning](https://docs.github.com/en/code-security/code-scanning/introduction-to-code-scanning/about-code-scanning-with-codeql) | Source analysis, query packs, and alerts. |
| [CodeQL CLI Database Analyze](https://docs.github.com/en/code-security/reference/code-scanning/codeql/codeql-cli-manual/database-analyze) | Database/query run and SARIF output. |
| [GitHub SARIF Support](https://docs.github.com/en/code-security/reference/code-scanning/sarif-files/sarif-support) | Scan results, fingerprints, and versioned alerts. |
| [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) | Operations, HTTP methods, paths, and schema contracts. |

These references provide principles and lookup guidance; when applying them, verify **tool/add-on versions, licenses, organizational policies, environment permissions, and test conditions**. Never turn the `14/40` example into a universal security standard or treat a lesson as certification of complete testing.

## 65. Summary: Clean Within a Narrow Scope Is Not System-Wide Safety

The Orders API case began with **Semgrep 0 blocking, CodeQL 0 High, and ZAP 0 High/Medium**, yet reconciliation revealed OpenAPI described only **12/14 operations**, ZAP observed only **9/14**, and the permission/workflow test suite verified only **14/40 required cases**. Subsequent valid tests on synthetic fixtures uncovered two issues: **cross-tenant invoice reading** and **refund before PAID**. These were not two bugs "created by testing," but **pre-existing issues newly observed by expanding coverage**.

Three most important principles:

1. **The denominator must be trustworthy:** build inventory from source, OpenAPI, gateway, and runtime; distinguish path, method, principal, object, tenant, and business state rather than taking URLs seen by a scanner as the whole application.
2. **Run health, coverage, and findings must stay separate:** zero alerts is meaningful only when reports are fresh/complete and required cases have evidence. Auth failures, missing fixtures, skipped source files, or incomplete extraction must never pass.
3. **CI/CD requires evidence and recoverability:** block/review when coverage is missing; use synthetic fixtures, regression tests, and safe state transitions; verify fixes only on exact authorized artifacts and scopes; keep exceptions bound by owner/TTL and audit trails.

In **DEVSECOPS_SAST_DAST**, Semgrep and CodeQL help surface source-level issues, and ZAP shows running application behavior, yet **no tool automatically knows all roles, tenants, and business rules unless the test system supplies them**. The quality of a security report must be judged by **what was actually tested, what remains untested, and what was verified**, not simply by a green pipeline.
