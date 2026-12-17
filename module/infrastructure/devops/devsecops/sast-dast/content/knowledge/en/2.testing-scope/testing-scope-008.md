# Defining the Limits of Automated Scanning for Business Logic

## 1. Why Can an Application with “Zero Alerts” Still Be Insecure?

An e-commerce system can pass functional tests and show zero SQL injection or cross-site scripting (XSS) alerts from scanners, yet still allow buyers to redeem the same discount code multiple times. A ticketing system can validate input fields thoroughly yet let two people reserve the same seat simultaneously. An API with valid authentication can still let user A modify user B's order.

These flaws share a common trait: the application processes requests with syntactically valid code and normal-looking HTTP responses, yet **actual behavior violates business rules**.

In the **DEVSECOPS_SAST_DAST** module, we use **SAST (Static Application Security Testing)** to spot vulnerability signals in source code and **DAST (Dynamic Application Security Testing)** to probe running applications with tools like **Semgrep, CodeQL, and OWASP ZAP**. However, the security of a business workflow also depends on **who** acts, **when**, **in what order**, **on whose resource**, and **system state before and after the operation**. That is why we must define the boundaries of automated scanning.

### After This Lesson, Learners Will Be Able To

1. Describe **business logic vulnerabilities** and explain why generic SAST/DAST easily miss them.
2. Distinguish **scanner reported nothing**, **untested**, and **rule verified as protected**.
3. Identify cases requiring multi-role, multi-step, stateful, boundary-data, and concurrency testing.
4. Translate business rules into verifiable test conditions checked via requests, state, and persisted data.
5. Decide which tests to automate in CI/CD and which require targeted manual review/testing.

## 2. What Are Business Logic and Business Logic Vulnerabilities?

**Business logic** is the set of rules governing *what a system is permitted to do* in a specific context. For example:

- A customer may receive a sign-up bonus only once.
- A paid order must not have its price or item list altered outside controlled adjustment workflows.
- Support staff may view parts of a profile, yet must not approve payout requests they created themselves.
- Users may modify only resources owned by their account or organization unless explicitly granted permission.
- One seat in a showtime can be sold to only one successful transaction at a time.

A **business logic vulnerability** arises when the system permits a sequence of actions violating those rules with unintended consequences: improper privileges, asset loss, reward abuse, corrupted state, or broken data integrity.

Unlike familiar technical signatures such as concatenated SQL strings, many logic flaws lack a fixed code pattern or “suspicious” HTTP response. A **200 OK** response can itself be proof of the bug: the server accepted an operation the business rule was supposed to reject.

### 2.1. Three Check Layers to Distinguish

| Check Layer | Question | Example |
|---|---|---|
| **Syntax / implementation** | Does code contain dangerous patterns or miss obvious safeguards? | Concatenating input directly into a SQL query. |
| **Protocol & runtime behavior** | How does the application respond to requests/probes? | Cookies missing security flags; endpoint returning errors on malformed input. |
| **Business rules & invariants** | Is behavior valid given *roles, data, states, and action sequences*? | A voucher credits points only once, even when the client retries or sends two concurrent requests. |

A **business invariant** is a condition that must always hold across valid system states—for example, “each voucher creates at most one credit ledger entry per account.” Clear invariants let you write pass/fail tests even when every API call returns HTTP success.

## 3. Limits of SAST and DAST Against Business Logic

### 3.1. SAST Sees Source Code, Not Enterprise Policy Automatically

Semgrep finds code patterns and tracks dataflow per its rules; CodeQL runs queries and dataflow models to trace how values move through a program. These strengths suit findings like untrusted data reaching dangerous sinks or risky API calls.

However, when source code contains a call like:

```python
# Pseudocode: simplified business logic handler.
if order.status == "DRAFT":
    apply_discount(order, voucher)
```

generic tools **have no built-in knowledge** that a voucher is valid only for a certain customer tier, within a date window, above a minimum order value, and unused previously. Missing those checks can be a severe bug, yet an analyzer needs *additional models/policies* to evaluate them.

SAST can assist by spotting missing authorization checks on known endpoint patterns, reading client-supplied prices, skipping status checks in a handler, or performing updates outside transactions. Still, concluding “the workflow enforces all rules” requires understanding domain requirements and system context.

### 3.2. DAST Sees Runtime Behavior, Not What Behavior Should Have Occurred

OWASP ZAP discovers URLs, records requests/responses, checks security signals, and—when configured—runs active scans or authenticated scripts. With the right data and probes, DAST can **observe** symptoms of logic flaws.

The difficulty is that standard scanners do not inherently know:

- Which two accounts must have isolated resources?
- Which step must precede an approval step?
- How displayed price, payable total, and rounding relate?
- Whether a promo code becomes reusable after order cancellation?
- Which states permit refunds or edits?
- What the maximum counts, quotas, and time windows are?

Without those rules and test datasets, normal responses prove nothing about workflow correctness. DAST also sees only discovered paths, configured login privileges, and states created during the scan.

### 3.3. Limitations and Supplementation Table

| Scenario | What a Generic Scanner Sees | Risk Missed | Supplemental Check |
|---|---|---|---|
| User A calls API to fetch user B's order | HTTP 200/403 and response body once URL is known. | No oracle determining whether A owns B's order. | **BOLA/IDOR** testing with accounts A/B and explicit ownership data. |
| Skipping approval and calling payment API directly | Endpoint exists and returns a valid response. | Scanner does not know the valid business sequence. | State modeling; attempt forbidden state transitions. |
| Applying a voucher multiple times | Repeated calls may return HTTP 200. | Unaware of usage caps, voucher lifecycle, and cumulative effects. | Before/after data checks, repeated actions, eligibility rules. |
| Two concurrent requests spend the same balance | Individual responses may look valid. | Sequential scanners do not simulate context-specific race conditions. | Concurrency testing and asserting final data invariants. |
| Editing price/items after payment | Whether the endpoint returns success. | Unaware of immutability of finalized orders. | PAID/REFUNDED state testing and authorization checks. |
| Splitting transactions to evade cumulative limits | Each individual request carries a valid amount. | Unaware of daily/account/linked-group totals. | Multi-transaction sequence testing and cumulative sum assertions. |
| Cookie missing Secure or classic SQL injection | Matching rules or technical probes exist. | False positives/negatives remain, yet scanners fit better here. | SAST/DAST paired with finding verification. |

**Key conclusion:** “scanner reported zero errors” describes the *tool's output under its run scope and configuration*. It does not mean “business logic has been thoroughly tested.”

## 4. Logic Vulnerability Classes to Include in Testing Scope

### 4.1. Object-Level Authorization and Tenant Boundaries

An API like **GET /api/orders/{orderId}** may require login, yet check only “caller is authenticated” without comparing the order against owner or tenant. Then A can view B's orders even though both hold valid tokens.

This is a classic **Broken Object Level Authorization (BOLA)** flaw; when object references lack checks, the term **IDOR** is also commonly used. Unpredictable UUIDs do not replace server-side authorization checks.

Test pattern:

1. Create **order_A** for account A and **order_B** for B.
2. Use A's token to read **order_A**: must succeed if A is authorized.
3. Still using A's token, read **order_B**: must be denied or disclose none of B's data, per API policy.
4. Repeat for edit/cancel/invoice-export permissions, not just GET.
5. Verify DB/audit logs record no unauthorized mutations even when responses return errors.

Scanners usually need two authenticated sessions, a real pair of resources, and an **ownership assertion** to distinguish authorized from unauthorized access.

### 4.2. Step Skipping or Invalid State Transitions

Consider a refund request workflow:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> APPROVED: Authorized approver
    REQUESTED --> REJECTED: Rejected
    APPROVED --> REFUNDED: Refund processed
    REJECTED --> [*]
    REFUNDED --> [*]
```

A bug occurs if the “process refund” API checks only that the transaction ID exists without requiring state **APPROVED**, or if the requester can self-approve despite separation-of-duties rules.

Tests must actively attempt **disallowed transitions**: REQUESTED → REFUNDED, REJECTED → REFUNDED, REFUNDED → REFUNDED—and verify only authorized accounts perform valid transitions. URL-hunting DAST alone will not generate these scenarios.

### 4.3. Trusting Client-Supplied Financial Data

An app might let the client send **quantity**, **unitPrice**, **discount**, and **total**. If the server trusts client-computed **total** or **discount**, a structurally valid JSON request yields an improperly reduced price.

Verify the server computes totals from trusted product data, active promotions, taxes, and eligibility rules; test boundary values like zero, negative, excessive quantities, currency units, and rounding. Note: **not every zero or negative value is wrong**; actual product requirements define valid value domains.

### 4.4. Action Replay and Idempotency

If a “claim reward” request is sent twice due to double-clicks, network retries, or duplicate client calls, the system must prevent issuing rewards beyond policy. It may return the same success payload for duplicates or a business error; what matters is that the **final effect** obeys the rule.

That is why assertions must not rely solely on status codes. Inspect reward record counts, balance deltas, idempotency keys, and downstream system events.

### 4.5. Concurrency and Transaction Boundaries

Two separate calls may both pass a “sufficient balance” check before either deducts from the balance. If checking and updating are not atomic, balances or inventory counts become corrupted.

This covers **time-of-check to time-of-use (TOCTOU)** and race condition flaws. Sequential scanners rarely trigger failure-inducing interleavings. Testing requires controlled concurrent load on fresh data while observing **final persisted state**, rather than judging from HTTP 200 counts.

In design, solutions involve transactions, locks, unique constraints, optimistic concurrency, atomic updates, or appropriate queueing. Mechanism choice depends on the database engine and consistency requirements.

### 4.6. Event-Sequence Quotas and Anti-Abuse Limits

A limit of “at most 5 million VND per transaction” differs from “at most 5 million VND total per day.” A scanner sending isolated transactions may ignore cumulative history. Limits per account, device, organization, or time window must be clearly specified, including timezone boundaries and reset schedules.

Such tests require controlled datasets and clocks, checking outcomes across a *sequence* of requests.

## 5. Why Request Coverage Does Not Equal Business Coverage

A DAST tool can hit 100% of listed URLs while calling each endpoint with only one role, one state, and one default dataset. That coverage helps, yet says little about whether business paths were verified.

Consider **POST /orders/{id}/cancel**:

| Dimension of Variation | Sample Values to Consider |
|---|---|
| Role | Order owner, another account, support staff, administrator. |
| Order state | DRAFT, PAID, SHIPPED, CANCELED, REFUNDED. |
| Timing | Before cancellation deadline, exactly at boundary, after deadline. |
| Prior actions | Unpaid, paid, refund requested, already canceled once. |
| Related data | Order with physical goods, digital service, promotions, or shipping integration. |
| Frequency | Single call, repeated call, two simultaneous requests. |

If the rule is “customers may cancel orders only before transitioning to SHIPPED,” a successful call on a DRAFT order does not verify that rule.

Combinatorially, scenarios explode across roles × states × data × sequence × time. Do not test every combination blindly. **Prioritize high-risk combinations** and boundary conditions leading to severe consequences.

### Distinguishing Three Test Result Statuses

| Status | Proper Meaning |
|---|---|
| **PASS on a test case** | Given tested data and conditions, the observed rule held true. |
| **NOT COVERED / NOT TESTED** | No suitable test existed, required data/state wasn't prepared, or the flow wasn't reached. |
| **FAIL / FINDING** | Concrete evidence shows an expected rule/condition was violated. |

Never mark “PASS” when sessions couldn't be created, endpoints failed to open, or scanners returned empty reports. Record those as **infrastructure failures or coverage gaps**.

## 6. Turning Business Rules into Security Tests

A practical workflow describes the rule first, then identifies actions capable of breaking it.

```mermaid
flowchart LR
    A["Business policy"] --> B["Invariants to preserve"]
    B --> C["Roles + states + data"]
    C --> D["Valid / invalid action sequences"]
    D --> E["Observe API and final data"]
    E --> F["Confirm, fix, re-test"]
```

### Step 1. Gather Policies, Object Definitions, and Stakeholders

Read feature specs, product policies, flow diagrams, API contracts, and domain expert input. Clarify terms like “voucher used,” “successful refund,” “authorized person,” and “end of day.” Ambiguous rules cannot be tested consistently.

### Step 2. Write Invariants in Verifiable Form

Instead of “vouchers must be secure,” write:

> For a given account and single-use voucher, regardless of how many valid or repeated requests are sent, at most one reward credit entry is created.

For access control:

> Account A must not read or modify an order owned solely by account B, even when A knows that order's ID.

Each invariant needs an **applicable scope**, **permitted exceptions**, **precondition states**, and **way to observe effects**.

### Step 3. Map Valid Flows and Forbidden Paths

For refunds, know which step spawns the request, who may approve, transition rules to refunded, and rejection behavior. Mapping states/paths reveals “shortcuts” worth testing.

### Step 4. Prepare Test Data and Identities

Provision at least the data variants required by the invariant: two accounts with distinct owners, orders in meaningful states, unused/used vouchers, states before and after expiration. Data must verify *final outcomes*, not just HTTP responses.

### Step 5. Execute Actions, Inspect State, and Store Evidence

For each test case, record:

- **Precondition:** records, caller, permissions, states, initial balances.
- **Action:** requests, operation sequence, repetition count, ordering, or concurrent clients.
- **Expected:** acceptable HTTP/business status and invariant conditions.
- **Observed:** secret-redacted requests/responses, final database records, audit logs, and downstream events where relevant.
- **Result:** PASS, FAIL, or NOT COVERED, with environment and commit/build.

After fixing bugs, re-run affected tests and promote them into the regression suite.

## 7. End-to-End Example: Single-Use Voucher Redemption

Suppose a test system lets users redeem code **WELCOME100** for **100 points** per account. Specific business requirements:

1. Authenticated accounts may redeem the voucher within its validity window.
2. Each account receives **100 points at most once** for that code.
3. Re-sending or sending multiple concurrent requests must not award extra points.
4. Other accounts may redeem the voucher if they meet policy conditions.
5. The system must keep an audit trail for reconciliation.

Illustrative API request:

```http
POST /api/vouchers/redeem HTTP/1.1
Authorization: Bearer <test_account_token>
Content-Type: application/json

{"code":"WELCOME100"}
```

### 7.1. What Might a Generic Scan Miss?

- **SAST:** checks bad patterns or common handler bugs, yet if code validly calls `wallet.credit(100)`, generic rules cannot know a lock is needed per `(account, voucher)` pair.
- **DAST:** one request from a test account returning 200 and the expected points does not show whether two consecutive calls credit twice.
- **Business testing:** checks *total points gained* and *actual reward ledger entries* across policy-driven request sequences.

### 7.2. Appropriate Test Matrix

| Case | Preconditions and Actions | Expected Result |
|---|---|---|
| Valid redemption | A hasn't used code; sends one request. | A gains exactly 100 points with one valid reward entry. |
| Sequential replay | A re-sends the same code after the first attempt. | No second entry generated, no extra points added. |
| Concurrent redemption | A sends two near-simultaneous requests from two clients. | At most one successful reward entry; total gain at most 100. |
| Independent account | B hasn't used code and is eligible. | B receives reward per policy; A is unaffected. |
| Unauthenticated | No valid session/token. | No reward entry created for that request. |
| Expired code | Test clock is past expiration time. | No points awarded; response matches API contract. |

**Distinguish response from effect:** an idempotent system may return 200 for a retried request using the prior result; another may return 409. Both can be valid if the API contract permits and data is not double-credited. Thus, asserting only “second request must be 409” is overly brittle.

### 7.3. Pseudocode Testing an Invariant

Below illustrates assertions using hypothetical test clients/fixtures. This is a **test skeleton** to adapt to your real API, fixtures, test database, and response contract:

```python
def test_redeem_same_voucher_twice_does_not_double_credit(
    api_as_alice, wallet_store, reward_ledger, fresh_voucher
):
    before = wallet_store.points_of("alice")

    for _ in range(2):
        api_as_alice.post(
            "/api/vouchers/redeem",
            json={"code": fresh_voucher.code},
        )

    after = wallet_store.points_of("alice")
    credits = reward_ledger.count_credits(
        account_id="alice",
        voucher_code=fresh_voucher.code,
    )

    assert after - before == 100
    assert credits == 1
```

Tests must isolate accounts and vouchers per run to avoid contamination from stale data. For asynchronous processing, wait on a deterministic final-state signal with a timeout rather than treating HTTP completion as proof that accounting finished.

### 7.4. Concurrency Testing

Launch two test clients firing two redemption requests for the same code closely together, then reconcile reward entry counts and final balance. Either both return success or one is rejected depending on API contract; the invariant remains **only one credit**.

For race bugs, a single passing run does not prove all interleavings are safe. Use multiple iterations with fresh data, start-barrier synchronization, and direct DB/audit checks as needed. Data-layer safeguards (such as unique constraints on account–voucher pairs and transactions) usually preserve invariants far more reliably than pre-write application checks.

### 7.5. What Each Technique Actually Contributes

| Technique | Verifiable Contribution |
|---|---|
| Semgrep/CodeQL | Finds missing modeled controls, analyzes data paths/rules, and locates relevant code. |
| ZAP | Captures/observes traffic, checks runtime security signals, and helps replay requests in authorized flows. |
| Business-aware API security regression tests | Verifies single credit, A/B accounts, expiration, replays, and state chains. |
| Architecture and data review | Checks transactions, unique constraints, idempotency keys, consistency, and downstream retry handling. |

Do not ascribe absolute business-logic detection capability to Semgrep, CodeQL, or ZAP. Effectiveness depends on custom rules/queries, scripted scenarios, authentication, and team-defined coverage.

## 8. Systematically Supplementing Automated Scans

### 8.1. Threat Modeling and Abuse Cases

During risk analysis, ask questions from an abuser's viewpoint:

- Can the same asset be created or spent twice?
- Can an action execute with lower privileges than required?
- Can approval, payment, or verification steps be bypassed?
- Can data be altered once state no longer permits edits?
- Can limits be evaded via multiple accounts, split operations, or rapid bursts?

Convert each consequential scenario into an invariant and test case. Never simulate attacks against live production; use authorized test environments and datasets.

### 8.2. Matrix-Based Authorization Testing

Build a role × action × resource table. For example:

| Role / Resource | View Own Order | View Other's Order | Cancel Own Order | Approve Refund |
|---|---|---|---|---|
| Customer | Allow | Deny | Conditional on state | Deny |
| Support staff | Per policy | Per granted permission | Per policy | Only if assigned appropriate permission |
| Refund approver | Per assigned scope | Per assigned scope | Per policy | Allow when eligible with separation of duties |

This matrix is an **illustrative model**, not a mandatory policy for every product. The key verification step is comparing against your system's actual policy and executing with representative accounts per role.

### 8.3. State Transition Testing

List all states, valid transitions, and invalid transitions. For each edge, check who holds permission, preconditions, and resulting state. Add shortcut probes: calling the final step first, repeating the final step, moving backward from terminal states, or re-calling after cancellation.

### 8.4. Property-Based and Metamorphic Testing

**Property-based testing** generates varied input combinations to hunt for invariant violations: payable total never negative per product rules, total redeemed points never exceeding caps, or sold seats never exceeding capacity.

**Metamorphic testing** compares pairs with known relationships even without fixed expected values. For example, given the same valid cart, reordering product display items must not change the total price if pricing policy is order-independent.

Both techniques work only when properties are accurately defined. Never assume all domains share identical invariants.

### 8.5. Targeted Exploratory Testing

Testers explore unusual paths armed with business knowledge, workflow maps, and anonymized realistic data: hitting Back after checkout, opening two tabs in different states, canceling then retrying, switching roles mid-flow. Reproducible findings should be automated into regression tests rather than relying on future manual checks.

## 9. Organizing Testing Scope and CI/CD

### 9.1. Layering by Automability

| Tier | Example | Suitable Placement |
|---|---|---|
| **Automatable generic scans** | SAST with Semgrep/CodeQL, ZAP passive/baseline on staging | Pull requests, builds, post-staging deploy. |
| **Scripted automated business tests** | A/B authorization, voucher replay, forbidden state transitions, server-side pricing | Integration/API tests in CI, staging with stable fixtures. |
| **Coordinated or scheduled tests** | Concurrency, time-window limits, multi-service workflows, rare flows | Nightly, isolated staging, resettable test environments. |
| **Expert manual review / testing** | Novel fraud paths, business exceptions, complex privilege splits | Threat modeling, before major releases, or on policy changes. |

A suggested pipeline:

```mermaid
flowchart TD
    A["PR: code/policy change"] --> B["SAST + unit/property tests"]
    B --> C["Build and deploy test environment"]
    C --> D["Seed accounts, states, data"]
    D --> E["ZAP baseline + API workflow tests"]
    E --> F{"High-risk invariants verified?"}
    F -- "Yes" --> G["Review findings and release decision"]
    F -- "No / Fail" --> H["Investigate, fix, expand coverage"]
    H --> A
```

**Core point:** after running scanners, run **rule-driven** tests. Never use “ZAP pass” as substitute evidence for missing voucher or order-authorization tests.

### 9.2. Managing Data, Scope, and Impact

- Use an **authorized staging/test environment** with synthetic data and rollback capabilities. Operations like payments, emails, money transfers, and SMS need proper sandboxes/mocks.
- Provision test users across roles/tenants, “owned” and “unowned” datasets, and controllable test clocks/fixtures for time-bound checks.
- Cap concurrency and rate on race/abuse tests; monitor backing services to prevent shared-system disruption.
- Mask tokens, PII, and sensitive data in requests/responses, logs, DAST reports, and CI artifacts.
- Separate **test execution errors** (unreachable host, expired token, broken fixture) from **invariant failures** (behavior genuinely violates policy).
- Maintain an exception list with owners and review deadlines; never close findings merely because scanner rules don't see them.

### 9.3. Measurable Release Criteria

You don't need a meaningless “100% total coverage” target. Gate releases on **pre-identified critical flows**:

1. High-consequence invariants (financial, access control, approvals, sensitive data) have corresponding regression tests.
2. Tests execute with valid data/environments and observable outcomes—not skipped tests.
3. FAIL cases are fixed or covered by formal risk acceptance under organizational policy.
4. Untested paths are explicitly recorded as gaps with owners and remediation plans.

Helpful metrics include: number of modeled high-risk flows, number of automated invariant tests, tested role × resource combinations, skipped test rate, and post-fix recurring logic bugs. The best metrics expose **unverified scope**, not just URL counts visited by a scanner.

## 10. Reading and Verifying Results When Suspecting Logic Bugs

A logic finding demands clearer evidence than “scanner reported High” or “API returned 200.” During triage, verify:

1. **Exact rule:** what is forbidden, to whom does it apply, what exceptions exist?
2. **Preconditions:** account, role, tenant, data, state, and timing.
3. **Action:** single request, request sequence, or concurrent actions?
4. **Observed effect:** did data/points/balances/access change contrary to policy?
5. **Reproducibility:** does it repeat in a clean test environment on the same version?
6. **Impact:** which assets are lost, leaked, or altered, and what prerequisites does the caller need?

Example well-evidenced ticket:

| Field | Illustration |
|---|---|
| Rule | Voucher WELCOME100 grants at most 100 points per account. |
| Environment | Staging build X, test account A, unused voucher. |
| Steps | Send two requests redeeming the same voucher; observe ledger and point wallet. |
| Expected | One reward entry, exact 100-point increase. |
| Actual | Two reward entries, total points increased by 200. |
| Impact | Can award points beyond limit; assess repeatability and practical caps. |
| Planned fix | Guarantee single credit via server/data-layer control; add regression test. |

Conversely, if the tester lacks access to the ledger or does not know whether policy permits reuse after refund/cancellation, record **INSUFFICIENT DATA** rather than guessing false positive or confirmed vulnerability.

## 11. Hands-On Scope Self-Check Exercise

A development team exposes three endpoints in a test environment:

- **POST /api/orders/{id}/pay** — confirm order payment.
- **POST /api/orders/{id}/cancel** — cancel eligible order.
- **POST /api/vouchers/redeem** — redeem voucher for points.

Assumed policy: only the order owner may pay/cancel; paid orders cannot be canceled via self-service API after moving to SHIPPED; each account receives reward points once per voucher code.

**Practice prompt:** design tests that an automated URL scan typically fails to verify. For each feature, specify policy, test accounts, setup states, request sequences, invariants to verify, and evidence sources.

| Feature | High-Risk Test Case | Required Data | PASS Condition |
|---|---|---|---|
| Payment | A attempts to pay for order_B | Tokens A/B, two separately owned orders | B's order state/assets unchanged by A's request. |
| Cancellation | A attempts to cancel own order in SHIPPED state | Test order transitioned to SHIPPED | State and downstream effects unchanged against policy. |
| Voucher | A replays repeatedly and sends two concurrent requests | Fresh voucher, initial ledger, account A | At most one point entry for the (A, voucher) pair. |

Compare results against the limitation table in Section 3: use Semgrep/CodeQL to locate suspicious code or control patterns; ZAP to observe/capture endpoint traffic; API/security tests carrying domain rules and data to run assertions. Whenever privileges or states are lacking to run a case, mark it **untested**.

### Self-Evaluation Questions

1. Why doesn't an API returning 200 on both voucher redemption calls automatically prove a bug? What extra data must you check?
2. Why does scanning 100% of URLs not equal fully testing owner-based access control?
3. In the refund workflow from Section 4.2, which state transitions must be rejected?
4. Does a single passing concurrency test rule out race conditions? Why or why not?
5. Which cases suit running on every PR, and which belong in nightly or isolated staging runs?

## 12. Conclusion

Automated scanning is vital for **early detection of technical signals and runtime behaviors**, yet business logic cannot be fully deduced from code patterns, URLs, or HTTP responses alone. Object authorization, multi-step workflows, states, usage limits, pricing, and concurrency demand **policies translated into invariants**, purposeful test data, and final-state verification.

In DevSecOps practice, use **Semgrep/CodeQL** to inspect source code, **ZAP** to examine the running application surface, and supplement them with **threat modeling, authorization tests, API workflow tests, state transition tests, and concurrency tests** on high-risk flows. Report clearly which cases PASS, which FAIL, and which remain **uncovered**. Only with matching evidence can you state that a specific business rule has been verified.
