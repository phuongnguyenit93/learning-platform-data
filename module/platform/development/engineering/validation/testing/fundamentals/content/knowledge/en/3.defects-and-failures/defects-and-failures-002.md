# Root Cause and the Chain from Error to Observable Failure

**Chapter:** Defects and Failures  
**Module:** VALIDATION_TESTING_FUNDAMENTALS

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **error**, **defect/fault/bug**, **failure** (erroneous behavior manifested during execution), **symptom**, and **root cause**.
2. Describe the causal chain from an error in analysis, design, implementation, or configuration to a failure observed by users or monitoring systems; explain why this chain does not always occur.
3. Identify **trigger conditions**, **error propagation paths**, **impact**, and **evidence** in a testing scenario.
4. Perform a grounded root cause investigation using an event timeline, causal hypotheses, and the **5 Whys** method without simply blaming an individual.
5. Turn investigation findings into test cases, regression tests, corrective actions, preventive actions, and post-release monitoring.

## 1. Starting from an Incorrect Result, Tracing Back What Happened

An online store specifies: **carts with an item subtotal of 200,000 VND or more** qualify for a 10% discount code. For a cart of exactly 200,000 VND, the checkout page reports it is ineligible, even though carts of 250,000 VND still receive the discount.

The buyer sees only the **wrong result**: the promotion does not appear. The tester needs to trace these questions:

- What data did the system receive, and where does the actual result differ from the expected result?
- Is there a condition causing the wrong result to appear only at the exact 200,000 VND threshold?
- How is the discount calculation rule currently implemented?
- Who or what introduced the defect into the requirements, source code, or configuration?
- Why did safeguards such as requirement clarification, reviews, and prior test cases fail to catch it?
- What needs to be fixed immediately to restore functionality, and what needs to change in the process to limit recurrence?

These questions lead to three distinct layers of analysis: **the observed symptom**, **the direct technical mechanism**, and **the deeper causes that allowed that mechanism to exist and escape detection**.

> Testing does not stop at recording “Actual differs from Expected”. Valuable investigation uncovers the conditions that make the discrepancy appear, separates evidence from hypotheses, and helps the team choose suitable remediation and prevention measures.

## 2. Foundational Concepts: Error, Defect, Failure, and Root Cause

### 2.1. Four concepts that must be kept separate

| Concept | Nature | Where does it appear? | Illustration with discount code |
|---|---|---|---|
| **Error** | Human action, judgment, or interpretation leading to an incorrect result; can happen during requirements analysis, design, coding, testing, or deployment. | In human activities and decisions. | The programmer interprets “from 200,000 VND” as “greater than 200,000 VND”. |
| **Defect / fault / bug** | Deviation residing in an artifact: requirements doc, design, source code, test case, deployment script, or configuration. | In the product or related documentation/configuration. | The condition in the function is **subtotal > 200000** instead of **subtotal >= 200000**. |
| **Failure** | The system or component fails to deliver the expected behavior/result during a specific execution. | At runtime, in the UI, API, output data, state, or service. | A cart of exactly 200,000 VND is rejected from applying the code. |
| **Root cause** | A deeper condition, decision, or factor causally linked to the issue that can be acted upon to prevent similar issues from appearing or recurring. May involve multiple factors. | In system design, working practices, processes, information, and operating conditions. | Ambiguous business rule, missing boundary value examples, and lack of boundary checks in the test suite, **if confirmed by investigation**. |

**Key point:** A failure does not automatically reveal who made an error, nor does it prove a specific root cause hypothesis. These links must be investigated and verified against evidence.

In practice, the term “bug” or “error” is often used loosely for all three levels. When writing test documentation or defect reports, specify whether it is a **human error**, a **defect in an artifact**, or a **runtime failure**, to avoid off-target debates.

### 2.2. Symptoms, incidents, and proximate causes

Related concepts:

- **Symptom:** an observable sign, such as an “invalid code” message or a drop in checkout success rate. A symptom may reflect a failure, yet is insufficient on its own to explain why.
- **Incident:** an event that disrupts or degrades service quality or threatens disruption; an incident may encompass multiple failures and affect many users.
- **Proximate cause:** the closest mechanism explaining the failure. In the example above, the **>** comparison operator excludes values equal to the threshold.
- **Trigger condition (trigger):** the input, state, or event required for a defect to manifest; here, a cart of exactly **200,000 VND** with a valid discount code.
- **Contributing factor:** a condition that makes the flaw easier to introduce, harder to detect, or more impactful, such as missing boundary tests, unrepresentative test data, or lack of monitoring alerts.

The **proximate cause** and the **root cause** can differ. Fixing the comparison operator restores current behavior; if the team keeps writing ambiguous requirements and skipping boundary tests, the same kind of discrepancy can recur in another feature.

### 2.3. Does an error always lead to a failure?

No. Several conditions typically have to align:

1. An error creates a defect capable of affecting behavior. Not every error enters the product; some are caught and corrected before finalizing the artifact.
2. The defect persists until runtime or is activated in the relevant evaluation.
3. Actual data, state, configuration, or events traverse the defective part.
4. The internal discrepancy **propagates** to an observable result or service, instead of being controlled and handled properly.

A defect can remain dormant for a long time without manifesting because no one hit the faulty branch. Conversely, a single defect can cause many different failures; and a single failure can result from **multiple defects or external factors** combined, so there is not always one single linear chain.

## 3. Causal Model: From Initial Decision to Observed Impact

~~~mermaid
flowchart TD
    A["Context: requirements, process, knowledge, pressure for change"] --> B["Error: misunderstanding or misoperation"]
    B --> C["Defect: discrepancy in an artifact"]
    C --> D{"Does trigger condition occur?"}
    D -- "Not yet" --> E["Latent defect, not yet manifested"]
    D -- "Yes" --> F["Erroneous internal state or calculation"]
    F --> G{"Is the error blocked/handled properly?"}
    G -- "Yes" --> H["No failure at the observation boundary"]
    G -- "No" --> I["Failure: incorrect behavior/result"]
    I --> J["Impact on users, data, or service"]
    J --> K["Detected via tests, logs, metrics, feedback"]
    K --> L["Investigate, fix, and prevent recurrence"]
    L -. "Improvement feedback" .-> A
~~~

This diagram shows only **one typical path**. In a real investigation, examine other branches too: configuration errors, dependency changes, corrupted data, concurrency behavior, resource conditions, or unsuitable business assumptions.

### 3.1. Event chain and observation boundary

Consider a simple discount function:

~~~python
def discount(subtotal):
    # Right rule: applies to item subtotals from 200_000 VND.
    if subtotal > 200_000:  # Defect: wrongly excludes value equal to threshold.
        return subtotal * 0.10
    return 0
~~~

With **subtotal = 250,000 VND**, the faulty branch still returns the right result: no failure from this defect. But with **subtotal = 200,000 VND**, the function returns a discount of **0 VND**, whereas the rule requires **20,000 VND**. Calling the function right at the threshold **triggers** the defect and produces a failure in the calculation result.

If the UI also displays the wrong result and the order is persisted with the wrong total, the discrepancy has **propagated across multiple components**. If an independent control layer detects the total mismatch and properly rejects completing the transaction, the internal error may not become a billing discrepancy; however, the system still needs to fix the defect and assess the impact of rejected transactions.

**Observing no failure in one run does not prove no defect exists.** To find the defect in this example, one must choose data immediately below, right at, and immediately above the boundary.

### 3.2. Another scenario: a flaw appears only upon interaction

In an appointment booking system, two users book the same time slot with the same doctor. Each request works correctly on its own; the failure appears only when both read the “available” state nearly simultaneously and then both save bookings.

- **Failure:** two valid appointments exist for the same doctor and time slot.
- **Possible proximate mechanism:** checking availability and writing the booking are not atomic.
- **Trigger condition:** two competing requests arrive within the critical timing window.
- **Potential defect:** missing data constraint, transaction, or proper synchronization mechanism.
- **Potential root cause:** requirements did not specify concurrent booking behavior and design did not consider write contention; conclude only after verification.

Repeating a single-user test 1,000 times might still miss the failure. This case requires concurrency testing at integration/system level, verifying storage state and response behavior for each request.

### 3.3. A failure does not necessarily start from a bug in source code

For example, the system runs according to design, but production configuration points to a deprecated endpoint. Users encounter failures when calling the service; the defect may lie in **configuration or the deployment process**. If an external service stops responding, the system may fail even though source code did not just change. Still ask:

- Under quality commitments, is the system required to handle timeouts or fall back to a degraded state?
- Do configuration, integration contracts, and recovery scenarios meet requirements?
- Which part is an external actor, and which part is a controllable weakness within the system?

The goal of investigation is to identify the mechanism and ways to reduce risk, not necessarily to find a “wrong” line of code in every incident.

## 4. Distinguishing Three Questions During Investigation

| Question | Focus | Expected output |
|---|---|---|
| **What happened?** | Failure, affected users, timestamp, inputs, state, expected/actual results. | Observation description and reproducible evidence. |
| **How did it happen?** | First point of deviation, trigger conditions, data path, propagation mechanism, or error handling. | Verifiable technical explanation. |
| **Why could that mechanism form and escape control?** | Requirements, assumptions, design, reviews, tests, deployment, alerts, collaboration. | Verified root cause hypotheses and feasible preventive actions. |

Do not jump straight from “the customer was overcharged” to “the developer was careless”. That label neither explains the trigger condition, proves causality, nor builds stable preventive safeguards.

### 4.1. Three common layers in an RCA conclusion

**Layer 1 — Symptom:** “The 200,000 VND order did not receive the discount.” This is what was observed.

**Layer 2 — Mechanism:** “The function compares subtotal using the **>** operator instead of **>=**.” This can be confirmed by reading the code and running a controlled test.

**Layer 3 — Underlying causes:** “Acceptance examples lacked a value right at the threshold; the test suite lacked boundary value partitioning; review checked only the happy path.” These are **hypotheses to verify** against requirements docs, the test suite, and review history, not automatic conclusions merely because a bug occurred.

Sometimes a single root cause cannot be isolated. Report **the substantiated causes**, contributing factors, and level of confidence; do not force a multi-causal model into one simplistic answer.

## 5. Grounded Root Cause Investigation Process

### Step 1. Confirm the failure and contain the impact

Document the facts clearly:

- **Expected:** behavior defined from business rules, acceptance criteria, or a reliable technical contract.
- **Actual:** observed runtime result; distinguish UI display bugs from data actually saved or transactions actually processed.
- **Environment:** application/build, configuration, API version, OS/browser if relevant, database, integrated services, and test data.
- **Timing/scope:** when it started, which features and users are affected, whether frequent or triggered only under rare conditions.
- **Impact severity:** financial loss, corrupted data, operational disruption, poor UX, information security risk.

Before deep analysis, prioritize **containing ongoing impact**: e.g., temporarily disabling the faulty promo code, pausing the feature, switching to a safe configuration, or rolling back per approved procedure. Do not let root cause hunting delay necessary harm reduction.

### Step 2. Build a timeline of changes and events

Illustrative example for a checkout incident:

| Hypothetical time | Event | Evidence to collect |
|---|---|---|
| Day T-5 | Promotion rule finalized. | Requirements, acceptance criteria, discussions on the meaning of “from”. |
| Day T-3 | Promotion calculation function edited. | Source code diff, pull request, build history. |
| Day T-2 | Existing test suite passed. | Test list, data, and execution report. |
| Day T | Customer reports no discount at threshold. | Transaction timestamp, redacted order ID, logs, and running version. |
| Day T+1 | Team reproduces and identifies wrong condition. | Reproduction test case, before/after fix outputs, rule comparison evidence. |

A timeline establishes **before/after** order, yet proximity of two events alone does not prove causality. Connect the change to the mechanism generating the failure.

### Step 3. Reproduce under control and isolate trigger conditions

Hold unrelated variables steady; vary one factor under test at a time. For the discount code:

| Item subtotal | Expected rule | Faulty function result | What is learned? |
|---:|---:|---:|---|
| 199,999 VND | 0 VND discount | 0 VND discount | Below-threshold region is still right. |
| **200,000 VND** | **20,000 VND discount** | **0 VND discount** | Reproduces discrepancy at the boundary point. |
| 200,001 VND | 20,000.1 VND before rounding rules | 20,000.1 VND before rounding | Above-threshold region enters the discount branch. |
| 250,000 VND | 25,000 VND discount | 25,000 VND discount | Happy path does not expose the defect. |

In a real system, **currency rounding rules** must be confirmed; the 200,000.1 VND example illustrates only the mathematical value **before rounding**. When reporting bugs, avoid comparing rounded amounts under unagreed rules.

Reproduction should prefer safe test environments, synthetic data, and sandbox accounts; use permitted production data only when authorized and minimized/redacted per policy.

### Step 4. Propose hypotheses and try to falsify them

For a failure at the threshold, multiple hypotheses may exist:

| Hypothesis | Supporting signs | Discriminating check |
|---|---|---|
| **H1:** Comparison operator is wrong | Error occurs only right at the threshold. | Read processing branch, run unit test at threshold, test operator fix in controlled environment. |
| **H2:** UI sends wrong amount | Backend receives a subtotal lower than displayed. | Compare payload, server-received value, and redacted logs. |
| **H3:** Promotion is no longer valid | Time-based expiration config exists. | Check validity data/config at the time of reproduction. |
| **H4:** Another rule modifies the discount base | Backend calculates after deducting another amount. | Check pricing contract, promotion application order, passed data. |

If **H1** is verified and competing hypotheses are refuted within the tested scope, there is basis to conclude the proximate cause. To determine systemic root causes, inspect requirements history, tests, and reviews.

### Step 5. Trace underlying factors and defense gaps

The **5 Whys** technique (asking “Why?” consecutively) helps broaden investigation; the number 5 is just a guide, not a fixed requirement and not proof by itself.

| Question tier | Question | Answer / status |
|---|---|---|
| 1 | Why didn’t a 200,000 VND cart get discounted? | Function returned 0 VND at the exact threshold value; **measured**. |
| 2 | Why did the function return 0 VND? | Condition **subtotal > 200000** excluded the threshold value; **reproduced**. |
| 3 | Why was the wrong condition put in code? | Possibly the implementer read “over 200,000 VND” instead of “from 200,000 VND”; **must check spec and prior discussions**. |
| 4 | Why didn’t review catch it? | Possibly acceptance criteria lacked a threshold example; **must check PR, checklist, and review history**. |
| 5 | Why didn’t the test suite block the bug? | Possibly tests only checked 150,000 VND and 250,000 VND; **must check actual test list and run data**. |

**Do not label rows that are still hypotheses as “root cause found”.** If history shows the requirements were clear and boundary tests existed but were skipped because the test was disabled, follow the new evidence. A fishbone (Ishikawa) diagram can examine categories in parallel: **requirements**, **design/code**, **test data**, **tooling/CI**, **process and collaboration**, **environment/operations**.

### Step 6. Distinguish immediate remediation from long-term prevention

| Purpose | Illustrative action | How to verify effectiveness |
|---|---|---|
| **Containment** | Pause the affected promo code or switch to a safe flow if an approved fallback exists. | Reduction in new incorrect transactions; no unintended disruption to other flows. |
| **Correction** | Replace **>** with **>=**, deploy updated build, and handle affected orders per business decision. | Retest exact threshold case and check actual amounts saved/sent for payment. |
| **Corrective action** | Add threshold rules and examples to acceptance criteria; review similar conditional functions. | Requirements include verifiable examples; regression tests cover key conditions. |
| **Preventive action** | Standardize boundary test design templates and review checklists for monetary rule changes. | Track adoption, review findings, and recurring defects over time. |
| **Detection/mitigation** | Alert on abnormal promo rejection rates, reconcile order amounts and states. | Alerting tests, noise levels, and incident detection time. |

Assign **owners and effectiveness metrics** to each action. A “lessons learned” meeting does not automatically resolve root causes unless it produces verifiable changes.

### Step 7. Evaluate the fix and check residual risk

After fixing:

1. **Retest:** rerun the previously failing case to confirm the symptom has disappeared.
2. **Regression:** test adjacent values, discount combinations, rounding behavior, totals, and unintended side effects.
3. **Integration verification:** compare data across UI, API, database, orders, and payment service.
4. **Operational readiness check:** review rollout scope, monitoring, rollback plan, and handling of already affected transactions.
5. **Close RCA when justified:** record what is confirmed, what remains unconfirmed, and how prevention effectiveness will be tracked.

“No longer reproduced on the latest run” is **limited evidence**, insufficient to declare all causes and risks eliminated.

## 6. Complete Illustration: Error → Defect → Failure → Root Cause Analysis

### 6.1. Specification, implementation, and point of deviation

Suppose the confirmed requirement is:

> For item subtotals of **200,000 VND or more**, code GIAM10 gives **10% off the item subtotal**, up to a maximum of **50,000 VND**. Shipping fee of **20,000 VND** is excluded from promotion calculation.

A defective implementation snippet:

~~~python
def calculate_total(subtotal, shipping_fee=20_000):
    if subtotal > 200_000:  # Wrong condition at the boundary point.
        discount = min(subtotal * 0.10, 50_000)
    else:
        discount = 0
    return subtotal - discount + shipping_fee
~~~

Key results:

| Item subtotal | **Right** payable total | **Actual** total from snippet | Assessment |
|---:|---:|---:|---|
| 199,999 VND | 219,999 VND | 219,999 VND | PASS |
| **200,000 VND** | **200,000 VND** | **220,000 VND** | **FAILURE** |
| 250,000 VND | 245,000 VND | 245,000 VND | PASS |
| 600,000 VND | 570,000 VND | 570,000 VND | PASS |

Calculation at the threshold: **200,000 − 20,000 + 20,000 = 200,000 VND**. Despite the same operator defect, a typical value like 250,000 VND still yields the right result, so happy-path tests struggle to expose this defect.

### 6.2. Analysis from evidence to conclusion

**Step A — Record the failure:** on staging with a 200,000 VND cart and valid code, both UI and API return a total of 220,000 VND; save application version, sanitized request/response, and comparison against requirements.

**Step B — Isolate:** vary cart to 199,999 VND and 200,001 VND and inspect the data path; results show the discrepancy ties strictly to the exact threshold. If API results were right while UI was wrong, investigation would pivot to client-side rendering/interaction.

**Step C — Verify mechanism:** unit test on the isolated function fails at 200,000 VND; code inspection confirms operator **>**. Testing a change to **>=** in a controlled environment and rerunning the suite shows the boundary condition passes.

**Step D — Investigate deeper causes:** inspect requirement versions, decisions about the “from” rule, whether reviews checked the boundary, and why test data only had values below/above. Conclude missing checklists or misunderstanding only after gathering corresponding evidence.

**Step E — Prevention:** add boundary cases to the regression suite, standardize test oracles in business specs, review all uses of discount rules, and add price discrepancy monitoring in deployed environments.

### 6.3. Minimal reproducible test case

| Attribute | Value |
|---|---|
| Illustrative ID | DISC-BOUNDARY-001 |
| Objective | Detect discrepancy at the eligibility threshold for GIAM10 |
| Preconditions | Valid code; test account permitted to purchase; item subtotal exact 200,000 VND, shipping fee 20,000 VND |
| Actions | Open cart → apply GIAM10 → check result → save test order in sandbox |
| Oracle | Approved spec: from 200,000 VND discount 10%; result must discount 20,000 VND, total 200,000 VND |
| Actual on faulty build | No discount; total 220,000 VND |
| Evidence | Build version, request ID, redacted logs/responses, screenshots, and persisted values |
| Conclusion | FAIL at boundary; investigate comparison condition and related processing layers |

Here, the **test oracle** is the source used to determine expected results. If business documentation contradicts itself — for example, one page says “from 200,000 VND” and another says “over 200,000 VND” — the tester must clarify before asserting which code is right. **Unclear requirements are themselves defects that can be caught early via review.**

## 7. Operational Scenario: Duplicate Payment After Timeout

Unlike threshold comparison errors, some failures appear only when multiple components interact.

**Hypothetical scenario:** A buyer clicks pay once. The payment gateway processes it successfully, but the response is lost due to a network timeout. The order service retries the request; two requests can create two charges if the design fails to enforce **idempotency** for the same business operation.

~~~mermaid
sequenceDiagram
    participant U as Buyer
    participant O as Order service
    participant P as Payment gateway
    U->>O: Confirm payment
    O->>P: Charge request A
    P--xO: Charged, but response lost
    Note over O: Timeout, final state unknown
    O->>P: Retry request B
    P-->>O: Charges again if deduplication missing
    O-->>U: Inconsistent result notification
~~~

**Layered investigation:**

| Layer | Example |
|---|---|
| Symptom/failure | Two successful transactions for a single purchase action; customer charged twice. |
| Trigger condition | First attempt was processed by the gateway but response did not reach the service, followed by a retry. |
| Mechanism that can fail | Retry creates a new charge operation without the same idempotency key or without checking the first attempt’s status. |
| Possible defect | Integration contract does not guarantee safe retry handling; missing transaction state persistence or consistent update coordination. |
| Root causes to verify | Retry rules were overlooked during design, missing timeout tests after successful charge, missing early reconciliation alerts. |

One cannot simply conclude “slow network is the root cause”. Timeouts can be a common, expected **trigger**. If the same operation gets charged twice, check whether the system met retry safety requirements.

An appropriate design may use an **idempotency key** representing the payment attempt, persist transaction state, and include a query/reconciliation mechanism for ambiguous results, depending on the gateway contract. Tests must simulate timeouts **after the gateway has processed the charge**, not only timeouts **before the gateway receives the request**. The two scenarios carry different risks.

**Risk-based test suite:**

1. Normal single request → exactly one transaction, right order state.
2. Resend same request with same idempotency key → no additional charge per contract.
3. Timeout before gateway receives request → retry processes accurately per actual state.
4. Timeout after gateway has charged → no second charge created; order reconciled properly.
5. Two competing requests for the same business operation → consistent final state, no duplicate transaction.
6. Duplicate or out-of-order callbacks → controlled state updates, no duplicate charge triggered.

Run these scenarios in a safe sandbox/simulator; do not deliberately trigger real-money charges to hunt for bugs in production.

## 8. How Do a Defect Report and a Root Cause Investigation Record Differ?

A **defect report** prioritizes providing enough information to reproduce, assess impact, fix, and verify. An **RCA record** explains the causal chain, contributing factors, corrective/preventive actions, and effectiveness tracking. For minor incidents, both may live in the same ticket; however, verified facts must remain distinct from hypotheses.

### 8.1. Sample fields in a defect report

| Field | Example for GIAM10 |
|---|---|
| Title | Code GIAM10 does not apply when item subtotal is exactly 200,000 VND |
| Version/Environment | Recorded staging build and configuration |
| Preconditions | Valid GIAM10 code; cart 200,000 VND; shipping fee 20,000 VND |
| Reproduction steps | Set item subtotal to exact threshold → enter code → apply → view total |
| Expected | 20,000 VND discount, total 200,000 VND |
| Actual | No discount, total 220,000 VND |
| Frequency & scope | Reproducible with this data; actual customer scope still needs assessment |
| Impact/severity | Eligible customers charged more than expected; classify severity per project standard |
| Evidence | Test result, redacted screenshots/figures, request ID, and logs |
| Links | Original requirement, test case, fix commit, retest/regression results |

**Severity** reflects the seriousness of impact; **priority** is the urgency of resolution, depending additionally on deadlines, scope, and context. High bug counts or ease of reproduction are not the sole basis for assigning severity.

### 8.2. Short RCA summary template

~~~text
INCIDENT:
  Promotion GIAM10 does not apply when item subtotal is exactly 200,000 VND.

IMPACT:
  Customers at the threshold condition may overpay relative to the rule.
  Actual affected order count: undetermined; requires reconciliation.

TRIGGER CONDITION:
  Valid code and item subtotal equal to 200,000 VND.

VERIFIED MECHANISM:
  Function uses comparison subtotal > 200000.
  Test at threshold FAILS; changing to >= PASSES in test environment.

ROOT CAUSE:
  Not yet concluded pending inspection of specification, review history, and test suite.

ACTIONS:
  Fix condition, retest/regression; audit boundary data and affected orders.

FOLLOW-UP:
  Assign owner for reconciliation, verify effectiveness of boundary tests and alerts.
~~~

This template avoids claiming “root cause found” when only a faulty line of code has been located. A good investigation report states clearly **what is known, what is still suspected, and what evidence is missing**.

## 9. Turning Root Cause Analysis into Testing Strategy

RCA is most valuable when it improves how test conditions are selected and strengthens early detection:

| Cause/condition type | Techniques to consider | Key evidence |
|---|---|---|
| Wrong condition at boundary values | Boundary value analysis; equivalence partitioning | Below, at, and above threshold, and results against oracle |
| Missing business branch | Decision tables, branch coverage, acceptance criteria review | Every significant condition/risk combination has a corresponding test |
| Wrong state transition | State transition testing; integration tests | Event ordering, before/after state, behavior on invalid events |
| Concurrency contention | Concurrency tests, integration tests, data constraint checks | No duplicate state/transactions when requests interleave |
| Timeouts, retries, and state drift | Controlled fault injection, contract tests, resilience tests | Service recovers without duplicating business actions |
| Wrong environment configuration | Configuration verification, post-deploy smoke tests | Validated config, endpoints, permissions, and health checks |
| Bugs exposed only when code changes | Change impact analysis, regression testing | Related features remain correct after modification |
| Misunderstood user needs | Requirements review, example mapping, acceptance tests, usability tests | Clear acceptance criteria and feedback from usage context |

**Coverage** shows only how far a scope was executed/checked. For example, high code coverage does not guarantee results were verified at the 200,000 VND threshold; a high pass rate does not compensate for missing high-risk scenario tests. Allocate effort by **likelihood × impact** (a simple risk assessment model) and update priorities using real incident data.

### 9.1. Is a flaky test a product defect?

Not necessarily. If a test fails intermittently, the cause could belong to:

- A real race condition or timing dependency in the product.
- Tests sharing mutable data or failing to clean up state.
- Unstable test environment, flaky network, or poorly mocked dependencies.
- Assertions depending on system clock, event ordering, or inappropriate timeouts.

Do not immediately label it “app bug” or “test bug”. Record frequency, conditions, build, timing, and logs, and compare runs; isolate by separating data, load conditions, or environment. **Indefinite ignoring/flaky quarantine** can mask serious failures, so assign an owner and test restoration criteria.

### 9.2. Do not measure investigation quality solely by closed defect count

A fix might turn a red test green while missing the same cause in another API. Conversely, a valuable RCA might uncover requirement ambiguity before a failure occurs. When evaluating effectiveness, inspect time to detect, time to recover, impact level, recurrence rate, effectiveness of preventive actions, and remaining untested risks.

## 10. Common Mistakes When Tracing Root Causes

| Mistake | Consequence | Better approach |
|---|---|---|
| Equating symptom with root cause | Fixes UI message while underlying data stays wrong. | Trace inputs, processing, storage, and outputs; locate first point of deviation. |
| Seeing recent commit and assuming it is the cause | Wrongly blames an unrelated change. | Compare versions and confirm the mechanism via reproduction/control checks. |
| “Careless programmer” as final conclusion | Produces no measures to stop recurring errors. | Inspect requirements, reviews, tests, tooling, and collaboration for improvements. |
| Using 5 Whys as a ritual requiring five steps | Forces every situation into a single unverified causal chain. | Stop or branch according to data; explicitly note confidence levels. |
| Fixing only the symptom and closing the ticket | Another defect in a different path may keep causing failures. | Retest, regress, examine impact scope and similar trigger conditions. |
| Dismissing user reports because test cannot reproduce | Misses incidents depending on data, load, timing, or environment. | Gather timeline, anonymized data, state, and compare test conditions. |
| Treating every failure as a source code bug | Overlooks configuration, integration protocols, data, and ops issues. | Expand hypotheses along component chains and responsibility boundaries. |
| Using only PASS/FAIL to make release decisions | Unknown whether high-risk conditions were tested. | Link tests to risks, oracles, environments, and residual risk. |

**Blameless analysis** encourages sharing facts and surfacing systemic gaps. It **does not eliminate accountability for corrective actions**; responsibilities must be specified with concrete tasks, deadlines, and completion evidence.

## 11. Practice Exercises

### Exercise 1 — Identify layers of causality

**Context:** A banking app allows users to transfer up to 100,000,000 VND per transaction. A transaction of exactly 100,000,000 VND is rejected with “Limit exceeded”. The specification states “not exceeding 100,000,000 VND”; a validation function uses **amount >= 100000000** to reject.

Answer the following:

1. Identify the failure, defect, trigger, and proximate cause.
2. State **two hypotheses** for the root cause and how to verify each hypothesis.
3. Design at least three test values to detect discrepancy at the boundary.
4. State what needs to be verified after fixing beyond the “Transfer successful” message.

**Suggested solution:**

- **Failure:** a transaction right at the limit is rejected contrary to specification. **Defect:** condition **>=** blocks the value equal to the limit; per the illustrative rule it should reject when **amount > 100000000**. **Trigger:** amount equal to the threshold along with valid business conditions. **Proximate cause:** the comparison operator in the limit-checking branch.
- **RCA Hypothesis 1:** acceptance criteria lacked an example equal to the limit — inspect docs, clarification comments, and test cases. **RCA Hypothesis 2:** unit/integration tests only had values below/above the threshold — inspect the test suite and pre-release run history.
- **Data:** 99,999,999 VND → valid; 100,000,000 VND → valid; 100,000,001 VND → invalid, assuming no other business constraints. Check currency units and numeric precision too.
- **After fix:** confirm transaction status and amount in the processing system, no duplicate transfer, no wrong debit, consistent logs/reconciliation; regress related limit rules.

### Exercise 2 — Multi-cause analysis in operations

**Context:** After a deployment wave, login failure rates spike. Logs show some requests timing out when calling the authentication service; the infrastructure dashboard records high CPU. The team has not determined whether high CPU is a cause, a consequence, or merely an accompanying sign.

Propose an investigation plan with at least four evidence sources, two competing hypotheses, and a temporary mitigation action.

**Suggested solution:**

1. Collect deployment timeline, before/after release versions/configs, error rate per endpoint, latency distribution, CPU, and dependency response times; correlate sanitized request/correlation IDs.
2. **Hypothesis A:** a code change introduced an expensive query, raising CPU and timeouts. Verify by comparing profiles/load and before/after builds in a safe environment.
3. **Hypothesis B:** the external auth service slowed down, backing up queues and increasing internal resource usage. Verify via dependency traces, upstream timing, connection pool saturation, and dependency-isolation tests.
4. Mitigate via rollback or adjusting traffic/configuration per approved procedures; conclude root cause only after stabilization. Do not declare “high CPU caused the outage” simply because two chart lines rose at the same time.

## 12. Self-Check Questions

**Question 1.** Can a defect in a code branch that has never been triggered be considered to have caused a failure?  
**Answer:** No. The defect exists in the artifact, whereas a failure is a discrepancy manifested when the system operates under appropriate conditions.

**Question 2.** After changing an operator from **>** to **>=**, can the team conclude the root cause was “developer mistyped”?  
**Answer:** Insufficient grounds. Only the proximate mechanism has been verified; requirements, interpretation, reviews, and tests—with supporting evidence—must be examined to understand why the defect was introduced and escaped detection.

**Question 3.** The payment service timed out; the customer was charged twice on retry. Is the timeout the sole root cause?  
**Answer:** Not necessarily. The timeout may be a trigger; check idempotency, state persistence/querying, retry contracts, and reconciliation flows.

**Question 4.** Why is a PASS test case insufficient to claim an issue is completely resolved?  
**Answer:** A test provides evidence only within the executed conditions, data, oracle, and environment; retesting, regression, impact assessment, and monitoring other risks are still required.

**Question 5.** When an RCA has multiple hypotheses, what is a trustworthy way to report it?  
**Answer:** Separate verified facts, hypotheses, and evidence still needed; prioritize experiments capable of distinguishing or falsifying each hypothesis.

## 13. Key Takeaways and Application

- **Error** is a mistake in action/judgment; **defect** is a flaw in an artifact; **failure** is an incorrect manifestation at runtime; **root cause** refers to deeper causal factors where intervention can prevent or reduce recurrence.
- A defect manifests only when **trigger conditions** occur and the discrepancy propagates far enough; multiple defects can cause one failure and one defect can cause multiple failures.
- Good investigation moves from **Expected/Actual → trigger condition → technical mechanism → deeper cause hypotheses → confirming evidence → remediation and prevention**.
- **5 Whys, timelines, and causal diagrams** are tools for generating hypotheses; reproduction evidence, logs, contracts, and change history determine conclusion reliability.
- RCA outcomes must translate into **high-risk test cases, boundary data, regression tests, requirements reviews, operational controls, and effectiveness tracking**; close defects only with appropriate verification grounds.

Understanding this causal chain enables testers to design tests more proactively, communicate bugs more accurately, and help improve software quality from requirements writing all the way through live service operations.
