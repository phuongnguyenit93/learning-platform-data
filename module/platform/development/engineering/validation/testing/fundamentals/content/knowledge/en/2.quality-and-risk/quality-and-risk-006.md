# Linking Risk Areas to Test Objectives and Test Scope

## 1. Why Start from Risk Areas?

A team is preparing to release a new version of an online retail system. They have three weeks to test. The feature list includes login, product search, shopping cart, promo codes, checkout, inventory, notifications, and order administration. If the team splits time evenly across every screen, they might test the cart UI exhaustively yet miss a scenario where the payment gateway sends a success callback twice, causing the system to process one transaction multiple times.

Risk-based testing solves this effort-allocation problem: **first identify what can go wrong and its consequences, then select test objectives, scope, techniques, and depth accordingly**.

In the **VALIDATION_TESTING_FUNDAMENTALS** module, learners build foundations from error, defect, and failure through verification, validation, test levels/types, test case design, and risk-based coverage assessment. This lesson connects those concepts into a practical decision chain: **risk area → test objective → test scope → evidence → residual risk**.

After this lesson, learners can:

- Distinguish **risk area**, **test objective**, **test scope**, and **test case**.
- Analyze failure-prone areas across business flows, data, state, integrations, security, and operating conditions.
- Translate a risk statement into an observable test objective and clear evaluation criteria.
- Decide what must be tested, what stays untested, and result boundaries given priorities and available resources.
- Build a traceability table from risks to test cases, results, and residual risk acceptance decisions.

### Four Concepts Often Mixed Up

| Concept | Core Question | Online Store Example |
| --- | --- | --- |
| **Risk area** | Where or through which mechanism could a concerning problem arise? | Handling duplicate, delayed, or out-of-order payment callbacks. |
| **Test objective** | What evidence must we gather to evaluate that risk? | Verify the same transaction does not cause the system to record successful payment twice. |
| **Test scope** | Which components, scenarios, environments, types, and test levels will be executed? | Callback API, event handler, order DB, sequential and parallel duplicate callbacks in integration env. |
| **Test case** | Specifically what do we prepare, execute, and expect? | Send the same success callback twice; verify one payment record and one order status update. |

A feature name like "payment" is too broad to serve directly as an objective. Saying "test the payment feature" also fails to state what needs proving, which scenarios are examined, or how to judge a pass.

## 2. Understanding Risk and Risk "Areas" Properly

**Risk** is the possibility of an unwanted event or condition occurring, along with the consequences it may inflict on product or project goals. In software testing, a product risk is commonly described as:

> Under **[context / trigger condition]**, **[wrong behavior may occur]**, leading to **[consequence for users or business]**.

Example: "When two customers order the last item in stock nearly simultaneously, inventory may be deducted twice and accept more orders than physical stock, forcing the seller to cancel orders and issue refunds."

A **risk area** is where such scenarios concentrate. It can be a feature, a step in a user journey, a business rule, a service boundary, a data group, or an operating condition. One area may contain **multiple distinct risks**; one risk may span **multiple components and multiple test levels**.

### 2.1. Distinguishing Product Risk and Project Risk

| Risk Type | Example | Impact on Test Plan |
| --- | --- | --- |
| **Product risk** | Users can view orders belonging to other accounts. | Must test authorization in API and UI flows, including privilege escalation attempts. |
| **Product risk** | Two retries cause duplicate charges/orders. | Must test idempotency, fault tolerance, and data state. |
| **Project risk** | Payment integration environment is not ready. | May defer E2E portions, use stubs for some checks, and document evidence limits. |
| **Project risk** | Missing supported Android devices. | Must adjust schedule, devices, compatibility scope, or seek risk acceptance for untested targets. |

Project risk can **reduce the ability to verify** product risk. For instance, lacking a real payment gateway sandbox creates an evidence gap for callback flows. Simulating callbacks helps, yet cannot fully replace integration evidence with the real partner.

### 2.2. Dimensions for Identifying Risk Areas

| Perspective | Prompting Questions | Example Areas |
| --- | --- | --- |
| **Journeys & business value** | Which failures lose user money, lose data, or block task completion? | Ordering, checkout, refunds. |
| **Roles & access control** | Who may read, edit, or approve which data? | Order detail API, admin console. |
| **Data & business rules** | Where are boundaries, bad inputs, invalid states, or repeated actions? | Pricing, promotions, inventory checks. |
| **State & timing** | What do timeouts, retries, late or out-of-order events cause? | Order canceled before late payment callback arrives. |
| **Integrations & dependencies** | What happens when external services are slow, fail, or send unexpected payloads? | Payment gateway, warehouse, email/SMS. |
| **Non-functional qualities** | Are there performance, security, reliability, compatibility, or usability risks? | Checkout latency, sensitive data leaking into logs. |
| **Churn & defect history** | Which areas had major recent edits, high complexity, or frequent incidents? | Refactored pricing engine. |
| **Environment & operations** | How do config differences, load, network, or partitions affect behavior? | Connection recovery, event queues, DB. |

Do not confine a risk area to one UI screen. For example, "creating exactly one order" spans UI, API, payment handler, database, and retry mechanisms.

### 2.3. A Defect Does Not Automatically Reveal All Risks

In testing fundamentals, **error** is a human mistake, **defect** is a flaw in a work product, and **failure** is actual misbehavior when triggered.

Risks can be identified **before knowing for certain which defects exist**. Testers anticipate concerning failures, then gather evidence through verification (spec conformance) and validation (real need fit). You do not need to wait for a bug report before putting an area into the test plan.

## 3. The Chain from Risk to Scope and Results

~~~mermaid
flowchart TD
    A["Business goals / requirements / usage context"] --> B["Identify risk areas and scenarios"]
    B --> C["Prioritize by consequences and likelihood"]
    C --> D["Write observable test objectives"]
    D --> E["Define scope, types, levels, environment, and data"]
    E --> F["Design and execute test cases"]
    F --> G["Evidence: pass, fail, not run, inconclusive"]
    G --> H["Evaluate coverage and residual risk"]
    H --> I["Fix bugs / test further / mitigate / authorized acceptance"]
    I -->|Product or info changes| B
~~~

The diagram is a **loop**: test results can update risk understanding, prompting scope or objective revisions. Business objectives are the vital starting point because consequences of the same bug vary across products.

### Step-by-Step Transformation Example

**Scenario:** The payment gateway may resend webhooks when it does not receive a success acknowledgment from our system.

1. **Risk area:** Asynchronous payment integration, webhook handling, and order state.
2. **Concrete risk:** Two notifications for the same transaction could record payment twice or trigger post-payment side effects twice.
3. **Test objective:** Verify the system handles duplicate success events per business rules without duplicate payment recording or duplicate side effects.
4. **Scope:** Event handling at API and consumer, storage constraints, two sequential notifications, two nearly concurrent notifications, retries after timeout, inspecting order status and emitted events. Tested at integration and system levels.
5. **Test case:** Given a new order and valid transaction, send the same success event ID twice; check record counts and final state.
6. **Evidence:** Request IDs, scrubbed event IDs, handler logs, DB queries, and assertion outcomes.
7. **Residual risk:** Out-of-order events under high load may remain untested, or the live partner's retry policy may differ from the simulator.

Crucial distinction: **the objective states what needs to be known; the scope states where evidence will be sought; the test case states how to find it**. All three must link together, yet none replaces the others.

## 4. Deciding Which Risks to Prioritize

Identification sources should combine requirements, architecture, data flows, code changes, past logs/incidents, user complaints, and input from developers, ops, security, and product owners. Once listed, prioritize qualitatively using:

- **Likelihood:** is the trigger common or rare, feature new or mature, integration complex or simple, have bugs occurred before?
- **Impact:** finance, data loss, privacy, service outage, legal, reputation, or user experience.
- **Uncertainty:** how much information is missing regarding behavior, oracles, integrations, data, and environment fidelity?
- **Detectability / control before harm:** are monitoring, automated blocks, or timely recovery in place?

### 4.1. Example Relative Estimation Matrix

Teams can agree on 1–5 scales for **likelihood (L)** and **impact (I)**:

| Level | Likelihood L | Impact I |
| --- | --- | --- |
| 1 | Very unlikely in current context | Minor discrepancy, easy recovery, few affected |
| 2 | Infrequent | Causes inconvenience, simple workaround exists |
| 3 | Possible | Noticeably affects one flow or user group |
| 4 | Driven by multiple risk factors | Major business disruption, significant loss or data damage |
| 5 | Highly likely under current conditions | Severe consequences to money, safety, privacy, or critical obligations |

**L × I** scores help structure discussion, yet represent multiplying two subjective ratings—**not true damage probability**. Never assume a score-12 risk is automatically worse than a score-10 risk; data, obligations, and concrete consequences drive priority.

Illustrative release example:

| ID | Risk | L | I | Illustrative Score | Initial Direction |
| --- | --- | ---: | ---: | ---: | --- |
| R-01 | Duplicate payment recorded on repeated webhook | 3 | 5 | 15 | Test early at integration and system levels, including concurrency |
| R-02 | Customer views another customer's order | 2 | 5 | 10 | Check API authorization even without prior bug history |
| R-03 | Two orders claim the last item in stock | 4 | 4 | 16 | Test write contention and consistency constraints |
| R-04 | Promo code miscalculated at time boundary | 3 | 3 | 9 | Check boundaries, timezones, and condition combinations |
| R-05 | Checkout exceeds latency threshold under high load | 3 | 4 | 12 | Performance test with clearly defined load and environment |
| R-06 | Secondary button spacing slightly shifted | 3 | 1 | 3 | Quick check if time allows or during compatibility pass |

These scores are **learning assumptions**, not real system data. R-02 may still be mandatory despite scoring lower than R-03 because personal data exposure carries severe consequences and dedicated constraints. When estimates conflict, record confidence/unknowns, reviewers, and review dates.

### 4.2. High Priority Does Not Mean Just Writing More Test Cases

For R-01, adding 50 identical UI tests delivers less value than exercising mechanisms prone to duplicate writes: retries, timeouts, parallel callbacks, out-of-order messages, and DB updates during failures. **Priority should change the type of evidence and depth sought**, not merely test count.

A low-likelihood yet catastrophic-impact area may still require mandatory tests, defensive design safeguards, and operational monitoring. Risks you cannot test directly do not vanish from the register simply for lack of tooling.

## 5. Running Scenario: Checkout Release for Web and Android

Suppose a team prepares to release ordering on **web and Android**. The system comprises frontend, ordering API, inventory service, promo service, third-party payment gateway, and database. Requirements below are **practice assumptions**:

1. Each successful payment transaction is recorded once per order; retries of the same event create no duplicate side effects.
2. Two orders competing for the last stock item cannot both be confirmed when only one item is available.
3. Only the order owner or properly authorized roles can read order details.
4. Promo codes apply only when product/user/time rules are met; start, end, and timezone rules are defined in the spec.
5. In a predefined performance environment, 95% of order confirmation API calls must finish within **2 seconds** at **300 concurrent requests**, using an agreed test data distribution.
6. This release officially supports only the finalized list of web browsers and Android devices; iOS is planned for a later phase.

If a real product lacks any of these clarifications, confirm with product owner/architect before finalizing oracles and acceptance criteria. "Correctness" always depends on the product contract.

### 5.1. From Risk Areas to Concrete Test Objectives

| ID | Risk Area and Scenario | Observable Test Objective | Primary Test Scope |
| --- | --- | --- | --- |
| R-01 | Payment callback resent or processed concurrently | Verify one successful transaction is not recorded or post-processed twice | Callback consumer/API, DB, queue/events, retries, integration & system tests |
| R-02 | Account A accesses B's order via ID or API | Verify all read/edit requests from unauthorized accounts are denied without leaking order data | API auth, ID tampering, expired tokens, user/admin roles; security tests |
| R-03 | Two orders compete for last stock item | Verify confirmed order count never exceeds available stock and data stays consistent | Inventory service, transactions, order API, parallel requests, rollback |
| R-04 | Promo code applied under wrong conditions | Verify eligibility and exclusion rules across thresholds, states, and business combinations | Pricing rules, timestamps, timezones, accounts, carts, unit/integration tests |
| R-05 | High load causes checkout timeouts | Measure latency and error rate under defined load; spot bottlenecks and degradation | Order confirm API, real-like dependencies, 300 concurrent reqs, perf tests |
| R-06 | Secondary button layout shifted on a screen size | Confirm layout never hides content or blocks completing primary flows on supported devices | Visual/usability check across prioritized screen sizes |

Not every objective takes the form "system must always pass." R-05 is an objective to **measure** a non-functional attribute under defined conditions. Writing only "performance test" leaves the team clueless on thresholds, data, load rate, or what to report.

### 5.2. An Objective Must Be Clear Enough to Pick Tests and Judge Results

Compare three phrasings:

| Clarity Level | Phrasing | Issue or Strength |
| --- | --- | --- |
| Vague | "Test payments." | Names only a feature; lacks risk and oracle. |
| Directional but incomplete | "Check no duplicate payments." | Unclear which ID defines duplicates, which side effects, and under what conditions. |
| Executable | "Given the same transaction ID and success event, when the system receives two sequential or concurrent callbacks, verify only one success record exists and business side effects run once." | States triggers, observable state, and evaluation criteria. |

The final objective does not magically prove all payment mechanisms are safe. It provides evidence specifically for the **two stated duplication patterns**.

### 5.3. Distinguishing Test Types and Test Levels per Area

One risk typically calls for multiple testing angles:

| Risk | Test Levels | Test Types | Example Evidence |
| --- | --- | --- | --- |
| R-01: duplicate callbacks | Unit → integration → system | Functional, reliability, fault recovery | Idempotency rules, non-duplicated DB rows, post-retry states |
| R-02: unauthorized order reads | Integration → system | Security, functional | API returns proper denial without leaking payload data |
| R-03: overselling stock | Unit → integration → system | Functional, data consistency, concurrency | Only one request succeeds when one item remains |
| R-04: promo calculation | Unit → integration | Functional, boundary data | Correct allow/deny decisions at thresholds and timezones |
| R-05: latency | System | Performance, reliability | p95 and error rate under agreed load model |
| R-06: layout | System, acceptance | Usability, compatibility | Screenshots/notes on target devices |

Unit tests are usually cheap, fast, and easy to isolate. Integration and end-to-end tests add evidence on cross-component coordination, requiring richer environments and data. Choose levels capable of **exposing the risk's critical failures**, instead of forcing everything through one UI end-to-end suite.

## 6. Turning Objectives into Transparent Test Scope

Test scope is more than a "feature list." A solid scope statement addresses these dimensions:

| Scope Dimension | What Must Be Clarified? | Checkout Release Example |
| --- | --- | --- |
| **Functions / rules** | Which business behaviors are in scope? | Ordering, inventory updates, promo application, callback handling. |
| **Roles / permissions** | Which user groups and permission matrix? | Logged-in shoppers, order owners, authorized admins. |
| **Data / boundaries** | Data types, extremes, rounding rules, bad inputs? | Last item in stock, just-expired code, already-redeemed code. |
| **States / sequences** | Timeouts, retries, ordering, concurrency, rollback, recovery? | Late callback, retry after network error, two parallel orders. |
| **Components / integrations** | Which services and boundaries use real vs. simulated instances? | Staging API, DB, real inventory service, sandbox payment gateway. |
| **Environments / platforms** | Build, config, versions, devices, network, load? | Release candidate build, supported web & Android, perf test env. |
| **Test levels / types** | Unit, integration, system, acceptance; functional, security, performance...? | Integration for race conditions, system for checkout journeys. |
| **Limits / out of scope** | Excluded items, rationale, approver, and revisit schedule? | iOS app unsupported; live partner production check handled separately. |

A high-risk objective may be tested with narrow yet very deep scope: precisely simulating two concurrent callbacks and inspecting the DB. Conversely, a compatibility requirement may require wide device scope running a focused set of core journeys.

### 6.1. Writing Risk-Based In-Scope / Out-of-Scope / Deferred Tables

| Area | In Scope This Release | Out of Scope or Unexecuted | Consequences & Actions |
| --- | --- | --- | --- |
| R-01 payment | Duplicate callbacks, timeouts, parallel handling, DB reconciliation in sandbox | Full provider network behavior in production | Review partner retry docs, monitor live transactions, keep discrepancy plan |
| R-02 authorization | Regular users changing order IDs; invalid/expired tokens; defined admin roles | Not claiming full system penetration test completion | Route deep security assessment to dedicated assigned engagement |
| R-03 inventory | Last-item contention, rollback, order state updates | Not simulating every prolonged DB/network partition | Document limit and plan fault-tolerance tests once infra exists |
| R-04 promo codes | Rules and validity boundaries for currently launching code types | Unactivated future promo programs | Confirm new programs require added testing before enabling |
| R-05 performance | 300 concurrent requests with standard dataset and resources | Do not extrapolate to 1,000 concurrent requests or peak sale days | Document measured capacity; plan separate capacity sizing |
| R-06 UI | Screen sizes on finalized supported device list | iOS and unlisted browsers | Explicitly state support scope in release notes/criteria |

Three statuses must be distinguished:

- **In scope:** planned for execution and evidence review in the current cycle.
- **Out of scope:** explicitly excluded from this cycle's testing commitments, with rationale and owner.
- **Deferred / blocked:** valuable or planned, yet unexecuted due to dependencies, time, environment, or decisions; must continue to be tracked.

Never label out-of-scope items as "no risk." Excluding something from testing is a **testing activity decision**—it does not erase product risk.

### 6.2. Example of a Clear-Sounding Yet Incomplete Scope

"Test payments on staging" omits:

1. Which payment methods and transaction states?
2. Real integration with partner sandbox or mocks?
3. Are retries, timeouts, out-of-order events, and concurrent actions tested?
4. Check results only in UI or also DB, queues, invoices, and logs?
5. Any constraints on load, data, permissions, config, and version?

A more complete scope statement:

> "On build X in staging, test order payment confirmation via provider P's sandbox, including sequential and near-concurrent duplicate success callbacks, retries after lost response, order status updates, and uniqueness of payment confirmation records; inspect API, DB, and scrubbed event logs. Do not extrapolate results to production network links or unintegrated payment methods."

## 7. Designing Test Cases to Cover the Right Risks

Once areas and objectives are clear, pick test techniques matching failure mechanisms, then document test cases with defined preconditions and oracles.

| Case ID | Linked Risk | Key Conditions and Actions | Expected Result / Observation Points | Technique |
| --- | --- | --- | --- | --- |
| T-01 | R-01 | Send two success callbacks with the same transaction ID shortly apart | Order state correct, single success record and single side-effect chain | State transition, duplicate events |
| T-02 | R-01 | Two identical callbacks arrive concurrently | Business outcome still not duplicated | Concurrency, integration testing |
| T-03 | R-01 | DB updated but callback response lost; partner retries | Completed side effects not re-executed | Fault injection, recovery |
| T-04 | R-02 | User A calls order detail API with B's valid order ID | Denied per API contract; response body leaks none of B's private data | Permission partitioning, security testing |
| T-05 | R-02 | User A attempts editing delivery address on B's order | DB unchanged, returns appropriate denial | Authorization decision table |
| T-06 | R-03 | One item left in stock; send two valid order requests nearly simultaneously | Confirmed orders never exceed available quantity; inventory data consistent | Concurrency, data invariants |
| T-07 | R-04 | Code valid immediately before expiration per spec timezone | Discount decision and amounts follow rules | Time boundary value |
| T-08 | R-04 | Code exactly at expiration cutoff per confirmed rule | Not applied if cutoff timestamp is excluded by spec | Boundary value, oracle |
| T-09 | R-05 | Run 300 concurrent requests over agreed sample duration | Record p95, throughput, error rate; evaluate 2s threshold plus error-rate criteria | Performance testing |
| T-10 | R-06 | Complete ordering flow across prioritized screen sizes | No critical content/buttons clipped or inoperable | Compatibility, usability |

These examples are not the whole test suite. In real planning, every case also needs build ID, test data, state isolation, execution steps, environment info, and evidence capture steps.

### 7.1. Which Technique Addresses Which Risk Group?

| Risk Situation | Often Helpful Techniques | Limitations to Remember |
| --- | --- | --- |
| Errors at age, date, amount, quantity thresholds | Equivalence partitioning, boundary value analysis | Does not prove correctness for every value inside partitions |
| Many conditions governing permissions/promos | Decision tables, condition combinations | Missing rules in table yield missing tests |
| Multi-state order workflows | State transitions, action sequences | State models may omit unexpected events |
| Combinations of devices, networks, user types, codes | Pairwise or risk-weighted combinations | Bugs requiring 3+ interacting factors may escape |
| Retries, concurrency, lost responses | Fault injection, concurrency tests, idempotency checks | Cannot guarantee triggering every execution schedule |
| Performance and degradation under rising load | Load/stress/soak tests with explicit models | Valid only for tested environment, load, and duration |
| Unanticipated gaps outside scripted paths | Exploratory testing, targeted security review | Experience-dependent; must record charters and evidence |

### 7.2. Test Oracles Must Watch Risk Consequences

If R-03 is "overselling stock," checking two HTTP 200/409 responses is **not enough**. An API might report one failure while the DB still deducted stock twice. Observation points must follow the consequence: confirmed order count, remaining inventory after transaction, status of the failed order, and rolled-back reservations if applicable.

A good oracle often combines **external outcomes** (API/UI responses) with **internal side effects** (DB, events, logs, system state). Still, avoid coupling tests to unnecessary implementation details where every internal refactor breaks tests. Choose observation depth matched to the test objective.

### 7.3. Example Risk-Aligned Test Case Template

~~~text
ID: T-06
Risk ID: R-03 — two orders claim the last stock item
Objective: Never confirm more orders than available inventory
Level/type: Integration; functional + concurrency
Precondition:
  - Build and DB configuration recorded
  - Product SKU-01 has available quantity = 1
  - Two accounts eligible and permitted to place orders
Data: Two valid requests, both for SKU-01, quantity 1 each
Steps:
  1. Synchronize sending both order creation requests nearly simultaneously
  2. Record responses, request IDs, and processing timestamps
  3. Query confirmed order count and inventory status
Expected:
  - Confirmed quantity does not exceed 1
  - Inventory data and order states remain consistent per business contract
  - No orphaned stock-hold or wrong deduction records remain
Evidence: API results, request IDs, anonymized DB snapshot/query
Cleanup: Restore test data
~~~

If clear reservation or rollback rules do not exist yet, clarify requirements instead of inventing arbitrary expected results. A wrong oracle can pass a broken business behavior or fail a correct design.

## 8. Data and Environment Are Part of the Scope

Sometimes teams select the right risk yet the environment cannot trigger it. Examples: running T-02 sequentially instead of triggering parallel callbacks; using an in-memory DB lacking production transaction locks; or stubbing payments to always reply instantly. In those cases, **test cases carry the right names, yet evidence fails to prove the objective**.

A sound plan clarifies:

1. **Version:** build ID, config, and diff from previous test run.
2. **Data:** accounts, roles, stock quantities, order states, dummy transaction IDs, effective dates; isolated and resettable data.
3. **Integrations:** real systems, sandboxes, stubs, or mocks at each boundary; differences from production.
4. **Triggers:** slow network, timeouts, retries, duplicate callbacks, concurrent sessions, controllable clocks.
5. **Observations:** responses, DB, queues, audit logs, events, pricing outputs, timing metrics.
6. **Data safety:** test accounts, synthetic/anonymized data, logs free of secrets.
7. **Reproducibility & cleanup:** seed/reset scripts, test isolation, controlling randomness/time, and detecting flaky tests.

If required conditions cannot be built, mark that evidence **BLOCKED/NOT RUN** and log residual risk. Never mark PASS simply because a nearby component's unit tests succeeded.

## 9. Measuring Risk Coverage Honestly

Risk coverage is not identical to code coverage or test pass percentage. It answers: **which critical risks have clear objectives, appropriate test cases, actual execution, and trustworthy evidence?**

### 9.1. Project Traceability Table

| Risk ID | Linked Objective | Test ID | Illustrative Execution Status | Evidence and Gaps |
| --- | --- | --- | --- | --- |
| R-01 | No duplicate records on retry/concurrent callbacks | T-01, T-02, T-03 | T-01 PASS; T-02 FAIL; T-03 NOT RUN | Concurrency defect found; lacks evidence for lost-response case |
| R-02 | No unauthorized order reads/edits | T-04, T-05 | PASS, PASS | Checked two escalation vectors; does not rule out all vulnerabilities |
| R-03 | No overselling inventory | T-06 | PASS | Tested last-item contention in integration environment |
| R-04 | Correct promo at time boundaries | T-07, T-08 | PASS, PASS | May need extra timezone checks across code types if applicable |
| R-05 | Measure p95 under specified load | T-09 | BLOCKED | No representative perf environment; risk remains |
| R-06 | UI usable on supported devices | T-10 | PASS | Applies only to tested devices |

In this example:

- **6/6 risks have at least one linked objective and test case**: this reflects **design coverage of known risks**, not proof that risks are resolved.
- **4/6 risks have all linked cases executed and passed** (R-02, R-03, R-04, R-06); R-01 has a failing and an unrun case, R-05 is blocked. Numbers are meaningful only when "all linked cases pass" criteria are defined.
- Unlisted risks, unthought-of variants, and oracle gaps **sit outside the denominator**. Therefore, a high coverage percentage does not mean the whole system is safe.

One test can link to multiple risks, and one risk often needs multiple tests. Do not add up test counts and pretend they equal resolved risks. For high risks, specify **depth achieved**: normal cases, boundaries, connection errors, concurrency, load, etc.

### 9.2. Statuses That Must Be Reported Separately

| Status | Meaning Against Objective |
| --- | --- |
| PASS | Executed under valid conditions and current oracle; outcome satisfies criteria |
| FAIL | Observed deviation from expected result; root cause analysis required |
| NOT RUN | Designed yet not executed |
| BLOCKED | Cannot execute due to dependency, environment, data, or infra issues |
| INCONCLUSIVE | Attempted yet unable to conclude due to insufficient evidence or oracle |

Never count NOT RUN, BLOCKED, or INCONCLUSIVE as PASS. If reporting pass rate, state the denominator explicitly—e.g., "7 PASS / 8 concluded cases (PASS or FAIL)"—and report the two unexecuted cases separately. Inconclusive runs may also exist; never hide them inside an aggregate percentage.

### 9.3. How Test Evidence Changes Risk Assessments

When T-02 FAILS, the team has **evidence of a failure**, allowing bug logging, investigation, fixing, and retesting. When T-02 PASSES, the team **raises confidence** that the system handles the tested condition, though it does not guarantee every concurrent schedule is safe. While T-09 is BLOCKED, performance uncertainty remains high.

**Testing alone does not always reduce failure likelihood in the product.** Fixing defects, altering architecture, adding controls, or narrowing release scope actually reduces risk. Passing test runs primarily reduce *uncertainty* within the scope of collected evidence.

## 10. Handling Residual Risk and Making Release Decisions

Every test cycle has staffing, time, and environment constraints. Before release, review **inherent risk**, **applied controls**, and **residual risk**.

| Actual Outcome | Possible Actions | Example |
| --- | --- | --- |
| Severe failure found | Fix defect, confirm fix, regress surrounding changes | R-01 writes duplicate records on concurrent callbacks |
| High risk yet untestable | Remove environment blockers, schedule targeted check, or defer affected scope | R-05 lacks load environment |
| Cannot fully resolve yet | Add safeguards and monitoring, cap feature/traffic, prepare rollback | Limit concurrent orders until full inventory solution lands |
| Accept residual risk | Authorized owner records scope, consequences, rationale, and monitoring terms | Secondary layout slightly off on rare device without blocking tasks |

Decisions require accountable owners and evidence. QA or testers provide information and assessments; release decisions typically require alignment across product, engineering, and risk owners per organizational governance. Never let a "PASS" status on a subset of tests trigger automatic release if severe bugs or major blind spots remain.

### Sample Risk-Based Exit Report

~~~text
Version: Checkout build X, staging and integration test environment
Scope: Web + Android; ordering, inventory, payment, access control,
       promo codes, and order confirmation API

R-01 Payment: T-01 PASS, T-02 FAIL, T-03 NOT RUN
  - Failure: concurrent callbacks trigger duplicate business processing
  - Residual risk: HIGH; requires fix and retest prior to release decision
R-02 Authorization: T-04 and T-05 PASS
  - Does not replace dedicated security assessment
R-03 Inventory: T-06 PASS
  - Tested last-item contention in integration environment
R-04 Promo codes: T-07 and T-08 PASS
  - Future promo campaigns not yet tested
R-05 Performance: T-09 BLOCKED
  - No evidence yet for p95 at 300 concurrent requests
R-06 UI: T-10 PASS within supported device list

Decisions needed:
  - Fix and re-verify R-01 defect
  - Resolve R-05 performance dependency or make explicit risk acceptance decision
  - Document untested scope and post-release operational safeguards
~~~

Read reports by **risk ID**, not just total bug counts. One R-01 defect can outweigh dozens of cosmetic issues; conversely, "zero bugs" on unexecuted R-05 is no quality signal.

## 11. Maintaining Risk – Objective – Scope Links as the System Changes

Risks are not static. Changes to business flows, code, external services, traffic, data, or user groups can turn a previously low-risk area into a high priority. Revisit the traceability table at key milestones:

1. **On receiving requirements:** identify business consequences, data obligations, users, and extreme scenarios.
2. **During system design:** inspect service boundaries, states, dependencies, and integration assumptions.
3. **On major changes or defects:** update risk IDs, objectives, linked tests, and regression scope.
4. **Before release:** review execution results, untested items, open defects, monitoring setup, and accountable sign-offs.
5. **After incidents or user feedback:** add real-world scenarios into the risk map and appropriate test cases.

Example: if the team switches from sequential payment callbacks to a multi-consumer queue, re-evaluate R-01. Tests passing under the old architecture provide insufficient evidence against race conditions in the new design.

### Assigning Accountability to Avoid "Ownerless Risks"

| Role | Appropriate Contributions |
| --- | --- |
| Product owner / business rep | Define real consequences, value priorities, and acceptance criteria |
| Developers / architects | Surface data paths, dependencies, assumptions, technical weaknesses, and existing controls |
| Testers / QA | Translate risks into objectives, scope, test cases, oracles, and evidence reports |
| Ops / security / data (as needed) | Clarify environment limits, monitoring, sensitive data, load capacity |
| Release decision-maker | Review residual risk, choose fix, defer, reduce scope, or accept within authority |

Roles can overlap in small teams, yet every critical risk still needs **a designated tracker and decision-maker**.

## 12. Common Pitfalls

| Misconception | Consequence | Correction |
| --- | --- | --- |
| "Risk = feature name." | "Payment" is too broad to know what scenarios to test. | State trigger, failure, and consequence: duplicate callbacks may record twice. |
| "Objective = run 100 tests." | Measures quantity instead of evidence value. | State behavior/attribute to evaluate, conditions, and oracle. |
| "'In scope' means tested enough." | Masks unrun tests or happy-path-only testing. | Separate design, execution, results, and unexamined variants. |
| "'Out of scope' means zero risk." | Risk drops off reports with no owner accepting it. | Record consequence, exclusion rationale, owner, and review point. |
| "Risk score is real probability." | Decisions driven by false precision. | Use scores for discussion; examine impact, uncertainty, and specific conditions. |
| "No bugs found means risk is gone." | Conclusions exceed evidence. | Report scope, oracles, environments, and gaps. |
| "One UI E2E test covers all risks." | Misses races, API auth, data integrity, load, and infra faults. | Pick test levels and types matching each failure mechanism. |
| "Passing on mocks proves live integration works." | Misses contract drift, retries, and partner behaviors. | Distinguish mock, sandbox, and live integration evidence. |

## 13. Practice: Building a Risk-Area Plan Yourself

### Exercise 1 — Clinic Appointment Booking System

A booking app lets users pick a doctor, appointment slot, pay a booking deposit, and cancel appointments. Only **one open slot** remains at 9:00. Two patients can select that slot at the same time. The system also sends notifications upon cancellation.

Complete four items:

1. Identify two risk areas and state **condition → plausible failure → consequence**.
2. For each risk, write one **observable test objective**.
3. Define scope including at least one test level, test type, data, and environment.
4. State one thing that **cannot be concluded** even if all proposed tests PASS.

**Suggested Solution:**

| Risk Area | Objective | Feasible Scope | Evidence Limits |
| --- | --- | --- | --- |
| Two users concurrently book the last slot | Only one user is confirmed when one slot remains; DB contains no double bookings | Booking & DB integration test; two parallel requests, one initial slot, inspect final state | Does not prove all load levels, every thread schedule, or all network paths |
| Canceling while notification is queued | Do not send misleading confirmation notice after cancellation takes effect per agreed rule | System/integration test of state transitions and queue, simulating late events | Requires confirming notification policy and verifying with live provider |

### Exercise 2 — Filling the Traceability Table

Given:

- R-11: risk of personal data leak via API returning another user's info.
- O-11: regular users must not read unauthorized data.
- T-11: attempt fetching another user's profile with a valid token.
- T-11 is PASSING, yet the team checked only one role and has not tested expired tokens.

State whether R-11 should be marked **fully resolved** or **partially evidenced**, and propose two follow-up steps.

**Hint:** R-11 has partial evidence only; add tests across the role/permission matrix, invalid/expired tokens, and protected write/delete actions if applicable. Also verify error responses/bodies leak no private fields.

### Exercise 3 — Deciding Under Tight Constraints

Only one testing day remains. Two items are unexecuted:

- A: retry payment flow after timeout, risking double charges.
- B: check secondary icon spacing across 12 screen sizes.

Choose priority based on impact/likelihood, state assumptions, and propose handling for the remaining item.

**Hint:** Unless special evidence dictates otherwise, A typically has higher impact and should be prioritized for timeout/retry, DB state, and transaction outcome checks. For B, test a representative screen subset quickly if time remains, or document unexecuted scope and obtain owner acceptance. However, if the secondary icon is an emergency button or blocks an essential function, reassess its impact.

## 14. Project Application Checklist

Before concluding "enough testing for this release," verify:

- [ ] Each priority area has a risk statement with **condition, wrong behavior, and consequence**.
- [ ] Risks draw from requirements, changes, past incidents, architecture, and users.
- [ ] Prioritization has clear reasoning on impact, likelihood, and uncertainty.
- [ ] Each major risk has **concrete test objectives**, oracles, and observation points.
- [ ] Scope states components, roles, data, states, test levels, test types, and environment.
- [ ] Test cases cover **normal paths, boundaries, errors, and interactions** matched to each risk mechanism.
- [ ] Traceability table links risk ID → objective → test case → status/evidence.
- [ ] PASS, FAIL, NOT RUN, BLOCKED, and INCONCLUSIVE are kept distinct.
- [ ] Out-of-scope or unexecuted items retain rationale, consequences, and accountable owners.
- [ ] Exit report states **residual risk** and authorized fix, mitigate, defer, or acceptance decisions.

## 15. Takeaway

**Risk areas show what is concerning; test objectives turn concerns into verifiable questions; test scope defines where and under what conditions to gather evidence.** Test cases and execution outcomes complete the traceability chain, while residual risk assessment empowers accountable decision-makers.

A useful test plan never promises to test everything. It explains **why these scenarios were chosen, what has been proven within tested scope, and what critical unknowns remain**. That is the foundation for test design, blending manual/automated testing, and honest risk-based quality evaluation.
