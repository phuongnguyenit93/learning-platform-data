# Using Threat Modeling to Select Test Cases

In DevSecOps, the crucial question is not only “how do we run Semgrep, CodeQL, or ZAP?” but also **what needs to be tested, why, and where?** If a team simply turns on default rule sets and counts alerts, it may miss business-oriented authorization flaws, test non-exposed features, or spend too much time on low-relevance findings. **Threat modeling** links a system's protection requirements to well-founded attack scenarios, enabling you to choose appropriate test cases, SAST/DAST techniques, and priorities.

This lesson belongs to the **Testing Scope** chapter of the **DEVSECOPS_SAST_DAST** module. The focus is a practical workflow: from assets, actors, and trust boundaries to a threat list, security hypotheses, verifiable test cases, and placement of checks in CI/CD using Semgrep, CodeQL, and OWASP ZAP. Threat modeling does not replace security testing; it helps **decide to test the right things that need protection**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **asset**, **threat actor**, **entry point**, **trust boundary**, **threat**, **weakness**, **risk**, and **test case**.
2. Draw a simple data flow diagram and use STRIDE to ask questions about attack behaviors at each flow or component.
3. Convert a threat into a test case with preconditions, actions, expected results, and evidence.
4. Choose SAST, DAST, manual API testing, or automated tests based on the **nature of the threat**, rather than tool habit.
5. Prioritize test cases, verify false alerts, and trace test results back to identified threats in CI/CD.

## 2. From Threat Model to Testing Scope

A **threat model** is a structured description of the system to be protected, how data and privileges traverse its components, who can interact with them, what behaviors could violate security requirements, and what protections already exist. A good model is concrete enough for the team to align on assumptions and test them.

| Concept | Meaning | Example Questions |
| --- | --- | --- |
| **Asset** | Data, functionality, or capability needing protection | What value do orders, customer info, tokens, and payment states hold? |
| **Actor** | Person or system interacting with the application; legitimate or malicious | Who are unauthenticated guests, customer A, customer B, admins, and the payment system? |
| **Entry point** | Where actors or data can enter the system scope | What are the public APIs, webhooks, file uploads, and queues? |
| **Trust boundary** | Where data or privilege crosses between two domains of different trust levels | Client → API; account A → B's data; external provider → internal service |
| **Threat** | Potential for a harmful action against an asset | User B reads user A's order by swapping the ID |
| **Weakness** | Design, code, or configuration flaw allowing a threat to materialize | API only checks login status, not order ownership |
| **Risk** | Likelihood and consequence in a specific system context | Customer data could be exposed on an Internet-facing endpoint |
| **Test case** | Repeatable check to verify a security hypothesis | Log in as account B, call GET on order A, expect denial |

**Important distinction:** a threat is what could happen; a vulnerability is a weakness creating an attack opportunity in a specific system; a test case is how we gather evidence on whether a security requirement is met. Do not record “vulnerability exists” simply because a trust boundary exists on a diagram or because STRIDE suggests an attack possibility.

For example, “an attacker spoofs a payment webhook” is a **threat**. “The service does not verify webhook signatures” is a **potential weakness** requiring code and behavioral checks. “Sending a forged webhook that transitions an order to paid” is a **test case**. If verification in an authorized environment shows the forged action is accepted and state changes, the team has evidence of a **vulnerability**.

## 3. Process for Selecting Test Cases from a Threat Model

A concise six-step workflow:

```mermaid
flowchart TD
    A[Select features and assets to protect] --> B[Draw data flows and trust boundaries]
    B --> C[List threats via STRIDE and business logic]
    C --> D[Assess impact, attack conditions, and priority]
    D --> E[Write test cases and choose SAST / DAST / business tests]
    E --> F[Execute, verify, record evidence, and update model]
    F -->|Design, flow, or controls change| B
```

### Step 1: Scope a High-Value Feature

Start with features handling sensitive data, access privileges, or financial impact: login, ordering, payment, role changes, report exports, file uploads. Record the version scope, environment, APIs, user types, and dependent systems.

You do not need to model the entire architecture at once. You can start with a single flow like “customer views order,” then expand to “payment and webhook.” This keeps each threat tied to an entry point and a verifiable test case.

### Step 2: Draw Data Flows and Trust Boundaries

A Data Flow Diagram (DFD) must show **actors, processes, data stores, data in transit, and trust boundaries**. Whenever an input crosses a boundary, the application must re-establish whether the data is trustworthy, who is allowed to operate, and which impacts are acceptable.

### Step 3: Generate Threat Hypotheses

Systematically ask: who can send malformed data, spoof identities, alter content, view unauthorized data, invoke out-of-role functions, or degrade availability? Use STRIDE to avoid overlooking broad threat classes, then add **business logic** scenarios that generic scanners struggle to understand.

### Step 4: Assess and Prioritize

For each threat, record the affected asset, impact level, who can reach the entry point, required privileges, existing controls, and unverified assumptions. Prioritize scenarios with high impact, easily reachable attacker inputs, or missing critical controls. Do not infer risk solely from a CWE ID or raw SAST alert count.

### Step 5: Convert into Test Cases and Select Techniques

Each test case must answer: **what are the preconditions, what action will be performed, which control must block which behavior, and what observation constitutes pass or fail?** Then choose SAST to locate root causes in code, DAST to probe running application behavior, or business-context API tests to evaluate permissions and workflows.

### Step 6: Record Results and Update

Maintain bidirectional links between **Threat ID ↔ Test ID ↔ Finding ↔ remediation ↔ verification run**. If testing uncovers a data path missing from the diagram, update the model. When APIs, authorization rules, or providers change, review the related threats and checks.

## 4. The STRIDE Thinking Tool: Asking Questions at the Right Boundary

STRIDE is a prompting methodology covering six threat categories. Not every category applies to every component, and **STRIDE does not automatically produce a complete test case list**.

| STRIDE Category | System Question | Example Test Hypothesis | Suggested Check Type |
| --- | --- | --- | --- |
| **S — Spoofing** | Can a user, session, or sender origin be spoofed? | A webhook lacking a valid signature is still accepted as coming from the payment provider | DAST/API signature testing; review auth checks in code |
| **T — Tampering** | Can data be modified without authorization in transit or on the server? | User alters `amount` in the request and the server trusts the client price | Negative API testing; SAST/code review of pricing calculation paths |
| **R — Repudiation** | Can a sensitive action be denied due to missing audit evidence? | Role change occurs without an appropriate audit event | Inspect events, traceability, integration tests |
| **I — Information Disclosure** | Which component can read or return data beyond authorization? | Customer B accesses customer A's order by swapping ID | Two-account authorization testing; review access policies |
| **D — Denial of Service** | Can resources be exhausted or a feature rendered unavailable? | Search endpoint lacks page-size limits and triggers overly expensive queries | Check limits, timeouts, and controlled load in a dedicated environment |
| **E — Elevation of Privilege** | Can operations be performed beyond the current role? | Regular customer invokes an admin-only API to modify an order | Role-based authorization testing; inspect server-side checks |

STRIDE broadens perspective, but it must be supplemented with product-specific questions: can a coupon be redeemed multiple times; does a duplicate webhook credit funds twice; can a user in org A read org B's data; does password reset invalidate old sessions per policy? This is typically where **context-aware business testing** is needed.

## 5. End-to-End Example: Order API and Payment Webhook

Suppose an e-commerce application exposes `GET /api/orders/{id}`, `POST /api/orders`, `POST /api/payments/webhook`, and an order storage service. Customers have individual accounts; the system has support staff; the payment provider delivers asynchronous events. All accounts, IDs, and requests below are **synthetic data in an authorized staging environment**.

### 5.1. Scope, Assets, and Diagram

The primary assets are order data and customer addresses, payment amounts and statuses, login tokens, webhook secret keys, and sensitive action history. Security concerns include **confidentiality** of customer data, **integrity** of pricing and payments, **availability** of APIs, and **auditability** of changes.

```mermaid
flowchart LR
    subgraph External[External Zone - Not Trusted by Default]
        U[Customer A / B Browser]
        P[Payment Provider]
    end
    subgraph Internal[Application Zone]
        API[Order API and Payment Webhook]
        AUTH[Identity and Authorization Check]
        DB[(Order Store)]
        LOG[(Audit Log)]
    end
    U -->|HTTPS: session, order ID, order data| API
    P -->|HTTPS: event, signature, event ID| API
    API -->|Verify identity and permissions| AUTH
    API -->|Read/write orders| DB
    API -->|Sensitive events| LOG
```

The diagram shows two entry points carrying data that **cannot be automatically trusted**: requests from browsers and callbacks from the provider. There are also boundaries for **customer A ↔ customer B's data** and **customer privileges ↔ staff/admin privileges**. Even though the API shares a network with the database, authorization checks must still run before returning data.

### 5.2. Traceable Threat Table

| Threat ID | Threat Hypothesis | Asset / Boundary | Expected Control | Initial Priority |
| --- | --- | --- | --- | --- |
| **T-01** | Customer B swaps ID to read A's order | Personal data; user ↔ another user's record | Server-side ownership check by identity | High |
| **T-02** | Client-controlled filter/search data enters SQL query structure | Order store; HTTP input ↔ DB query | Parameterized queries and allowlisting of expressions/attributes | High if input reaching DB is actually controllable |
| **T-03** | Attacker spoofs a “paid” event | Payment integrity; external ↔ webhook | Signature/origin verification per provider protocol, transaction reconciliation | High |
| **T-04** | Same payment event processed causes duplicate effect | Payment state; async event ↔ business handler | Idempotent handling by event ID/transaction | High for financial transactions |
| **T-05** | Regular customer calls staff API to change order status | Admin privilege; lower role ↔ privileged operation | Server-side role and object-level authorization | High |
| **T-06** | Logs store tokens or sensitive payment info | Auth secrets; request flow ↔ logs | Data masking and restricted log read permissions | Medium to high depending on data/access |
| **T-07** | Order query lacks size or rate limits | Availability; client ↔ DB resources | Pagination limits, timeouts, rate controls as needed | Depends on load and exposure |

These priorities are **assumptions for designing tests**, not final risk conclusions. For example, T-02's priority may shift if queries turn out to be parameterized or the feature is unimplemented. T-03 requires checking how the provider signs events and how the app verifies them; never assume “having a webhook means signature validation is missing.”

## 6. Turning Threats into a Test Case Suite

A security test case should include at minimum: **ID; threat and protection requirement; entry point and scope; data/preconditions; action; expected result; evidence; technique and environment**. Expected results must be observable—avoid vague phrases like “API is secure.”

### 6.1. Test Case Selection Matrix for the Example

| Test ID ↔ Threat ID | Specific Check | Expected Result | Suitable Technique |
| --- | --- | --- | --- |
| **TC-01 ↔ T-01** | Account A creates order; B sends `GET /api/orders/{id_A}` | B receives `403` or `404` per design; A's data not returned; A can still read own order | Dual-identity API testing; session-configured DAST; authorization review |
| **TC-02 ↔ T-02** | Trace data flow from `filter`, `sort` to SQL; send safe test inputs to staging | Code uses proper parameters/allowlists; input not interpreted as unauthorized query syntax | **Semgrep/CodeQL** for patterns and data flow; **ZAP** for bounded behavioral checks |
| **TC-03 ↔ T-03** | Send test webhook with missing or invalid signature | Payment status unchanged; rejection returned per API contract | Review signature verification code; specialized API/webhook testing |
| **TC-04 ↔ T-04** | Replay a valid event ID in test environment | One transaction produces one business effect; repeat response matches idempotency contract | Integration/data-state testing; CI-integrable |
| **TC-05 ↔ T-05** | Regular customer calls staff-only endpoint | Server denies operation; data unchanged | Role matrix testing; authorization condition review |
| **TC-06 ↔ T-06** | Execute simulated login and payment, then inspect test-generated logs | No tokens/secrets or sensitive data outside logging policy | Semgrep for logging patterns; runtime log inspection |
| **TC-07 ↔ T-07** | Send requests with large `pageSize` or repeated at a **low, controlled** rate | System enforces limits, timeouts, and predictable error responses | Integration API testing; dedicated performance testing when approved |

The matrix highlights an essential distinction: **multiple tests can serve one threat**, and one test can provide evidence for multiple controls. For instance, with T-01, SAST can locate where authorization checks are invoked, but **cannot inherently know** which orders A and B are allowed to view; dual-identity API testing usually yields the decisive evidence.

### 6.2. Detailed Specification of TC-01: Unauthorized Order Read

| Attribute | Content |
| --- | --- |
| **ID / link** | TC-01 / T-01 / record-level authorization control |
| **Objective** | Users can only view orders they are authorized to view |
| **Environment** | Staging with synthetic data, endpoint `/api/orders/{id}` |
| **Preconditions** | Accounts A and B belong to different principals/tenants; order `ORD_A` belongs to A; both can log in |
| **Positive test step** | A calls API to read `ORD_A` using A's token |
| **Positive expectation** | A receives the order per granted permissions, e.g., HTTP `200` |
| **Negative test step** | B calls API to read the same `ORD_A` using B's token |
| **Negative expectation** | B receives `403` or `404` per API spec; no fields of A's order disclosed |
| **Evidence** | Commit/version, two test roles, redacted request/response, synthetic order ID, outcome, and timestamp |
| **False-failure possibilities** | Expired token, A/B in same tenant, nonexistent order, deleted test data, gateway blocking request unrelated to authorization |

Here is an example using Playwright API testing; **tokens and IDs must be test data**, supplied via secure CI environment variables, never hard-coded in the repository:

```js
// tests/security/order-access.spec.js
import { test, expect } from '@playwright/test';

test('customer B cannot read customer A order', async ({ request }) => {
  const baseURL = process.env.STAGING_BASE_URL;
  const tokenA = process.env.TEST_TOKEN_A;
  const tokenB = process.env.TEST_TOKEN_B;
  const orderA = process.env.TEST_ORDER_ID_A;
  if (![baseURL, tokenA, tokenB, orderA].every(Boolean)) {
    throw new Error('Missing staging test data configuration');
  }

  const url = `${baseURL}/api/orders/${encodeURIComponent(orderA)}`;

  const own = await request.get(url, {
    headers: { Authorization: `Bearer ${tokenA}` },
  });
  expect(own.status()).toBe(200);

  const other = await request.get(url, {
    headers: { Authorization: `Bearer ${tokenB}` },
  });
  expect([403, 404]).toContain(other.status());
});
```

This sample illustrates **object-level authorization testing**, not a replacement for the product specification. In systems allowing support staff to view orders by role, build a separate permission matrix to avoid faulty tests. Expected `403` or `404` must match the API consistently; `404` may be used to reduce disclosure of resource existence.

### 6.3. Specifying TC-03 and TC-04: Webhook Authenticity and Anti-Replay

These two threats are related but require two independent sets of assertions:

- **Authenticity:** webhooks with invalid/missing signatures must cause no state changes. Verify strictly according to the actual provider's algorithm, headers, secrets, and processing flow; do not invent an arbitrary comparison.
- **Anti-replay / duplicate handling:** re-sending the same valid event must not double-credit funds, issue duplicate services, or re-transition state. A system may return `2xx` for an already processed event as long as business effects remain idempotent per contract; do not rigidly require the second delivery to return `4xx`.

Testing both catches bugs that generic SAST/DAST scanners rarely flag automatically. If a valid webhook cannot yet be constructed in staging, explicitly record **hypothesis unverified**; never mark “pass” simply because ZAP raised no alerts.

## 7. Choosing SAST, DAST, or Business Testing Based on Needed Evidence

No single tool fits every threat. Select techniques based on **what can be observed** and **how results are verified**.

| What Needs Verification? | SAST: Semgrep, CodeQL | DAST: OWASP ZAP | Specialized API / Manual Testing |
| --- | --- | --- | --- |
| Untrusted input reaching SQL, OS commands, or file paths | **Strong:** code patterns and source-to-sink dataflow analysis | **Useful:** shows behavior of reachable endpoints | **Useful:** confirms exploit path and concrete impact |
| Does the endpoint enforce object/tenant authorization? | Can help find known missing checks | Automated scans usually lack privilege and data context | **Best fit:** dual-user, multi-role, multi-resource matrix |
| Does the webhook verify signatures and prevent replay? | Reviews verification and state-update branches | Helpful only if valid requests and exact context are constructed | **Best fit:** forged events, bad signatures, replays, state reconciliation |
| Are HTTP headers/policies missing or misconfigured publicly? | Can detect configs in code/IaC if rules exist | **Good fit:** observes live responses and config alerts | Confirms requirements applicable to app and environment |
| Are secrets logged or hardcoded in code? | **Good fit:** log patterns, secrets, sensitive data in repository | Poor visibility into internal logs | Inspects real logs with authorized access |
| Does the system handle invalid/replayed business inputs properly? | Limited to explicitly modeled patterns | Can send requests but does not understand business states | **Best fit:** stateful, multi-step tests with reconciled data |

### 7.1. Using Semgrep to Inspect Source Code Rules

Semgrep can detect suspicious patterns, such as string concatenation in SQL queries, reading price directly from a request body, passing sensitive data to loggers, or calling dangerous functions. You can use language-appropriate community rules and **write custom rules** grounded in the project's threat model. Rules should specify the code path, condition, and associated threat rationale.

For example, a model hypothesis: “client can send `price`, server reads `req.body.price` and uses it directly as payment amount.” A Semgrep rule can flag code paths accessing `req.body.price` inside transaction-update logic to kick off investigation. However, a pattern match **does not itself prove** the amount can be tampered with, because actual processing might recalculate the price from the product table before saving.

### 7.2. Using CodeQL to Trace Data Paths

CodeQL excels when investigating flows from **untrusted sources** to **sensitive operations** (database queries, file system, command execution, HTTP responses) across multiple functions or classes. When a threat scenario depends on data flow, CodeQL helps pinpoint where to read code and insert regression tests.

Results depend on language, framework, source/sink model quality, and queries used. Thus, a clean CodeQL report **does not prove** the entire business flow is safe, especially for object-based authorization and multi-step states.

### 7.3. Using ZAP to Verify Running Applications

ZAP observes requests/responses of the deployed application and can surface signs such as missing security headers, misconfigurations, or certain injection classes along scanned paths. **Passive scan** analyzes observed traffic; **active scan** proactively sends test requests and can impact data or services.

To make ZAP test what the model calls for, configure **URL scope**, authentication points, user sessions, target paths/APIs, and test data. Crucially, scanning with one identity cannot default to concluding permissions for all accounts are correct. Constraints between two users or multiple order states require separate tests.

Run active scans only on authorized systems/environments and scopes. A scan returning “0 high alerts” is not equivalent to “all threats verified”; the scanner may have missed endpoints, lacked an authenticated session, or failed to trigger business flows.

## 8. Prioritizing Test Cases by Risk and Coverage

Resources are limited, so not every input combination can be tested. You can prioritize using a **qualitative** scale applied consistently within a team:

1. **Consequences:** PII exposure, privilege modification, financial loss, service outage, or only low-sensitivity info leak?
2. **Reachability:** public endpoint, login required, staff role, internal network, or developer tooling only?
3. **Actor control:** can the actor control parameters, object IDs, operation order, or webhooks?
4. **Existing controls:** are authentication, authorization, parameterization, rate limiting, webhook signing, and transaction checks present at the right points?
5. **Uncertainty and change:** do new features, recent architectural changes, or never-tested areas need earlier verification?

In the sample application, assuming an Internet-facing API returns customer data and a webhook updates financial state, **TC-01, TC-03, TC-04, and TC-05** should be tested prior to release. **TC-02** can run SAST on every pull request and DAST verification on staging; **TC-06** inspects both code patterns and runtime logs; **TC-07** tests limits under controlled conditions. This order must change if evidence shows assets, access paths, or safeguards differ from assumptions.

A simple practice is to record **High / Medium / Low** with a written rationale rather than inventing numbers that look precise without data. Technical severity scores like CVSS can assist when a matching vulnerability exists, but **do not replace** risk assessment based on assets, deployment context, and exploitability.

### 8.1. Distinguishing Priority from Verification Status

A “high priority” threat may still be an **unverified hypothesis**. A “confirmed” finding may have **low impact**. A “false positive” alert is a conclusion about **alert accuracy in context**, not another way to say “hard to exploit.” Record three items separately: *expected risk level*, *evidence status*, and *remediation decision*.

## 9. Putting Threat-Model-Driven Testing into CI/CD

A threat model delivers more value when every code change triggers the relevant checks. An illustrative pipeline:

```text
Design / architectural change
    └─ Update DFD, STRIDE, assets, and Threat IDs
Pull request
    ├─ Semgrep: general rules + project threat-based rules
    ├─ CodeQL: source-to-sensitive-sink analysis
    └─ Automated API tests: authorization, signatures, idempotency, price checks
Build → staging deployment
    ├─ ZAP passive scan on authenticated HTTP flows
    ├─ ZAP active scan within authorized scope, synthetic data
    └─ Multi-account / multi-step business tests with state reconciliation
Pre-release
    └─ Consolidate Threat ID ↔ Test ID ↔ Finding and disposition decisions
Post-fix
    └─ Regression tests, verification scan, and model update if new flows exist
```

Practical implementation steps:

- **Identification and traceability:** every threat has a stable ID, owner, version, and entry point; every test links Threat ID, tool, run schedule, and environment. IDs can be embedded in test descriptions or test management metadata.
- **Speed optimization:** prioritize Semgrep/CodeQL and core API tests on PR open; run DAST on staging deployments, on a schedule, or pre-release depending on runtime and change magnitude.
- **Data preparation:** use test accounts across roles/tenants, restorable synthetic data, tokens stored in CI secrets, and scan scopes limited to authorized targets.
- **Reasonable gates:** block release on confirmed vulnerabilities matching blocking criteria or failed critical security-boundary tests; route new unverified alerts into fast triage per policy. Never use raw warning count alone as a quality gate.
- **Controlled exclusions:** record justification and evidence for false positives; scope suppressions narrowly with approvers and review deadlines—avoid disabling a rule project-wide.
- **Tracking post-change:** when adding endpoints, roles, data types, or providers, add corresponding threats, tests, and coverage before considering CI “complete.”

### 9.1. Example Results Traceability Table

| Threat ID | Test ID | Check / Evidence Source | Status | Next Action |
| --- | --- | --- | --- | --- |
| T-01 | TC-01 | Dual-identity API test, redacted request/response | **PASS** on staging version X | Run regression when modifying authorization |
| T-02 | TC-02 | Semgrep flagged suspicion, CodeQL assisted dataflow trace | **NEEDS REVIEW** | Verify in code and deployed application |
| T-03 | TC-03 | Tested invalid-signature webhook, checked synthetic order state | **FAIL** | File ticket, fix signature check, re-run |
| T-04 | TC-04 | Valid test event not yet constructed | **NOT TESTED** | Finish fixture; do not mark PASS |

These are **hypothetical results illustrating reporting practices**, not a real system. Distinguish `PASS`, `FAIL`, `NEEDS REVIEW`, `NOT TESTED`, and `NOT APPLICABLE` (with proof of non-applicability). When a scanner reports no errors, record “no findings within scanned scope/rules” rather than turning it into a blanket safety claim.

## 10. Handling False Alerts and Coverage Gaps

SAST/DAST can yield **false positives** (alerts inaccurate in context) and **false negatives** (missed existing issues). Threat models help investigate both directions.

### 10.1. When Semgrep Flags a SQL Injection Risk

Cross-check with T-02: is the input controlled by an external actor; is the code block on an execution path of the deployed build; does the variable reach a SQL-building sink or is it passed as a **safe parameter**? If the code properly uses parameterized queries and the alert fires due to an overly broad pattern, save evidence and tune the rule. If controllable data reaches the sink, treat it as a priority investigation rather than closing because the app “still works normally.”

### 10.2. When ZAP Finds No Authorization Flaws

Cross-check with T-01: did ZAP scan that API, could it reach post-login routes, and did it use **two sessions belonging to different principals**? If scanned with only one account, the result does not cover the hypothesis “B reads A's data.” Add TC-01 with an authorization matrix and dedicated dataset; record this as a **testing gap**, not evidence that no vulnerability exists.

### 10.3. When a Tool Reports HTTP Errors Without Impact Evidence

A `500` status, response time shift, or error message may only be a signal. Verify repeatability, differences between valid and invalid data, environment factors, proxies/WAFs, and concrete impact on protected assets. Avoid destructive payloads or out-of-scope testing just to “prove” an alert.

### 10.4. Finding Conclusion Template

```text
Threat ID: T-01
Test ID: TC-01
Asset / trust boundary: order / customer B → customer A's data
Environment / version: staging / specific commit or build
Observed: request outcome and test data state, tokens removed
Expected: B cannot read order A
Classification: confirmed / suspected / false positive / not tested
Impact & preconditions: affected objects, required privileges, access path
Decision: fix / further verify / time-bound risk acceptance
Owner & retest: assignee, regression test, verification run
```

## 11. Common Mistakes When Selecting Scope

| Common Mistake | Consequence | Threat-Model Correction |
| --- | --- | --- |
| Scanning all endpoints with one admin session | Misses privilege escalation among regular users | List roles and principal boundaries; build dual-account test suite |
| Choosing tests solely by popular CWE names | Misses pricing, payment state, and business logic | Start from assets, impact, and per-flow permissions |
| Treating “ZAP reported no errors” as system is safe | Misses undiscovered paths and multi-step states | Measure endpoint, session, role, and Threat ID coverage |
| Running unplanned active scans on production | Can alter data or hurt availability | Isolate staging, create synthetic data, approve scope and timing |
| Closing findings as “hard to exploit” | Confuses risk level with false alerts | Record vulnerability, preconditions, and mitigations clearly |
| Writing tests without expectations and evidence | Cannot tell whether verified or merely sent a request | Specify preconditions, outcomes, state reconciliation, and logs |
| Not updating the model when adding features | New threats lack CI tests | Tie threat model updates to design reviews and PRs |

## 12. Hands-On Exercise

**Scenario:** The system adds `POST /api/orders/{id}/refund` for support staff. The request takes `amount` and `reason`; refund status is updated asynchronously after the payment provider responds. Model the hypotheses and select minimum tests before release.

**Requirement:** Identify at least three assets, two trust boundaries, four threat hypotheses, and for each threat pick a test case with expected outcome and appropriate verification technique.

### Reference Solution

**Assets:** refund amount and balance; transaction state; customer information; staff account privileges; provider verification secret. **Boundaries:** customer/staff → API; lower-privilege staff → refund action; payment provider → webhook; user in org X → order in org Y.

| Hypothesis | Proposed Test Case | Expected Result | Verification Approach |
| --- | --- | --- | --- |
| Non-staff user can issue refunds | Call API with a regular customer account | Denied, state unchanged | Dual-role API testing; review server permission checks |
| Staff refunds an order outside their management scope | Use org B staff to refund org A order | Denied per policy, no refund transaction created | Object/tenant-level authorization testing |
| `amount` can exceed remaining refundable total | Test negative amounts, over-limit, or multiple refunds on synthetic data | Server-side business rules enforced; total refunded does not exceed limit | API and state tests; SAST assists tracing calculation paths |
| Forged or replayed webhook response is accepted | Send invalid signature and replay valid event | Forgery rejected; no double refund | Integration webhook testing, state reconciliation; code review |
| Tokens/card details are written to logs | Run simulated refund and inspect generated logs | No data leaked beyond logging policy | Semgrep log-pattern search; runtime inspection |

**Priority hint:** test authorization and amount controls first because they can directly affect financial transactions. Signature and idempotency checks are required before trusting payment events. When a suitable webhook environment is not ready yet, mark `NOT TESTED` and record the follow-up task rather than marking `PASS`.

## 13. Checklist for a Test Planning Session

Before running Semgrep, CodeQL, ZAP, or writing API test suites, confirm:

- [ ] Assets and corresponding **confidentiality, integrity, availability, authorization, and auditability** requirements are stated.
- [ ] Actors, roles, entry points, data flows, and trust boundaries are identified.
- [ ] Each threat has an ID, harmful behavior description, preconditions, and affected asset.
- [ ] Both STRIDE **and** domain-specific business rules (payments, limits, ownership, state) have been considered.
- [ ] Priorities, rationale, and assumptions lacking evidence are recorded.
- [ ] Each test case has preconditions, action, expected result, synthetic data, environment, and evidence capture method.
- [ ] Techniques are selected by observability: SAST, DAST, API testing, or manual review.
- [ ] Links exist for Threat ID ↔ Test ID ↔ result ↔ remediation ↔ regression test.
- [ ] Active scan scope, access permissions, and test environments are authorized and clearly bounded.
- [ ] Untested items, unverified alerts, and false positives are tracked separately with assigned owners.

**Key takeaway:** start with the question “which asset can be affected by whom across which boundary?”, and only then select **test cases** and **tools**. SAST reveals suspicious code patterns and flows; DAST observes the running application; business tests verify concrete privileges and states. When every test traces back to a threat, test results carry far more meaning than an isolated list of alerts.
