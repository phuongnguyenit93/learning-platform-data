# Objectives of Testing in Development and Operations

**Chapter:** The Testing Picture  
**Module:** VALIDATION_TESTING_FUNDAMENTALS

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why software testing is not only for finding bugs, but also for providing information to manage quality and make decisions.
2. Distinguish the objectives of defect detection, defect prevention, **verification**, **validation**, and risk reduction.
3. Connect testing objectives to each stage of software development, release, and operations.
4. Translate a product risk into concrete test objectives, test cases, data, evidence, and evaluation criteria.
5. Recognize the limitations of test results, pass rates, and coverage metrics when making release decisions.

## 1. What Output Should Testing Produce?

Imagine a team about to release a payment feature. They have run 500 test cases and all of them passed. That figure is helpful, yet the person accountable for the release still needs to know:

- Was double charging checked when a user clicks the pay button repeatedly?
- Is the total right at the promo code's threshold?
- When the payment gateway is slow or disconnects, what state is the order left in?
- Which severe risks remain untested or unresolved?
- After release, how will the team detect if live transactions start failing?

Thus, **the goal of testing is to generate valuable evidence about product quality and risk so people can improve the product, choose actions, and make sound decisions**. Finding defects is an important part of that goal, but not all of it.

Testing is the process of evaluating a product or related artifacts (requirements, designs, source code, APIs, docs, configs, etc.) through **static** activities like reviews and **dynamic** activities like running the program. Outcomes may be a discovered defect, a clarified requirement, a quantified risk, or a reasoned basis to approve release.

> **Fundamental limitation:** Testing can show the presence of defects, but cannot prove that software is completely free of defects. Finding no bugs only has meaning within the scope of data, environment, conditions, and techniques actually tested.

## 2. Six Core Objective Groups

### 2.1. Detecting Defects Before They Cause Major Impact

A common causal chain in software is:

| Concept | Nature | Promo Code Example |
|---|---|---|
| **Error** (human mistake) | Wrong action or reasoning during analysis, design, coding, or operations | Developer misinterprets “from 200,000 VND” as “greater than 200,000 VND.” |
| **Defect** (flaw in an artifact) | Flaw introduced into requirements, design, source code, or configuration | Code uses condition amount **> 200,000** instead of **>= 200,000**. |
| **Failure** (observed misbehavior) | System fails to perform expected behavior when operating under specific conditions | Customer with a cart of exactly 200,000 VND receives no discount. |

A defect does not always produce a failure: it only manifests when the triggering condition occurs. Conversely, a failure may result from multiple interacting defects or from environment and configuration. Therefore, testing must actively select conditions likely to expose defects, especially at **boundary values, failure paths, state transitions, and integration points**.

Early detection lets the team fix issues while consequences are still small: an unclear rule can be adjusted during analysis rather than waiting until customers have been mischarged. However, **finding more defects does not automatically mean lower product quality**; defect counts also depend on product size, testing depth, and the team's detection capability.

### 2.2. Verifying Requirements and Validating Usage Needs

Two objectives often travel together yet answer different questions:

| Perspective | Question to Answer | Example | Available Evidence |
|---|---|---|---|
| **Verification** | Does the product conform to agreed requirements, designs, and standards? | System applies an exact 10% discount when the order qualifies per the specification. | Business rule verification results, design reviews, unit/integration tests, acceptance tests against written criteria. |
| **Validation** | Does the product solve the right user need in real-world context? | Do buyers understand why a code is invalid and complete checkout easily? | User testing, flow evaluations, live feedback, acceptance testing against business scenarios. |

For instance, a checkout page may be **technically compliant with the spec** yet still confuse users if it only shows “Error 42” when a promo code has expired. Verification may succeed while validation reveals the experience falls short.

Conversely, positive user feedback does not replace verifying billing calculations and safety controls. A sound quality strategy needs both types of evidence.

### 2.3. Reducing Risk for Users, Business, and Systems

Testing focuses on risk because time, devices, data, and people are always finite. Two factors are commonly examined:

- **Likelihood:** Is the bug-triggering condition common, is the system complex or frequently changing, have similar incidents happened before?
- **Impact:** If a failure occurs, could users lose money, lose data, lose service access, or suffer legal/reputational harm?

A simple ranking method is **risk score = likelihood score × impact score** (for example, rating each factor from 1 to 3). This is only an illustrative model to discuss priorities, not an exact probability metric.

| Risk | Likelihood | Impact | Illustrative Score | Testing Priority |
|---|---:|---:|---:|---|
| Customer charged twice when resending payment request | 2 | 3 | 6 | High: test repeated requests, timeouts, idempotency, and transaction states. |
| Promo code wrong at minimum threshold | 2 | 2 | 4 | Medium–high: test values just below, at, and above threshold. |
| Secondary icon shifted by a few pixels on rare screen | 1 | 1 | 1 | Lower if it does not affect usability or accessibility. |

**The goal is not to eliminate all risks.** The goal is to uncover, reduce, and inform on critical risks; remaining risks must be understood and accepted on a reasoned basis by accountable owners. When impact is severe, teams may need safeguards beyond testing, such as transaction limits, rollbacks, monitoring, and dispute handling.

### 2.4. Preventing Defects and Improving Ways of Working

Testing also helps prevent defects even before running the program. For example:

- Reviewing requirements catches missing rules for currency rounding or stacked promo codes.
- Reviewing designs catches that a service could record a successful payment without updating order status.
- Analyzing a recurring bug reveals the team lacks boundary-value testing; shared checklists and test data are then added.
- Early collaboration among developers, testers, business analysts, and operations clarifies acceptance criteria before coding.

Once a defect is found, **debugging** to locate the root cause and fix code is usually done by developers; **retesting** verifies the fix, and **regression testing** checks for unintended side effects. These activities are connected, but should not be conflated into a single step of “found the bug so it's solved.”

### 2.5. Informing Release and Operations Decisions

Decision-makers need to know **what has been tested, what the results were, and where evidence is missing**. A useful test report should show:

- Critical requirements, business flows, and risks covered.
- Passed, failed, blocked, or not-run tests; reasons and impact.
- Open defects, severity, workarounds, or mitigation measures.
- Limitations of the environment, data, external service mocks, and applied load.
- Recommendations for next steps: fix, run extra tests, controlled rollout, delay release, or accept risk.

**Testing provides information for decisions; release authority belongs to the designated accountable role.** Passing an entire test suite does not automatically mean every risk is resolved.

### 2.6. Protecting Non-Functional Quality and Preventing Regressions

A product can yield accurate business numbers and still serve users poorly. Therefore, objectives also include quality attributes such as:

| Attribute | Objective to Clarify | Evidence Example |
|---|---|---|
| Performance | Do response time and load capacity meet needs? | p95 response time under agreed load model, timeout rate. |
| Reliability and resilience | When external dependencies fail, does the system preserve consistent data/state and recover? | Disconnect, retry, failover, and incident recovery test results. |
| Information security and privacy | Are sensitive data and actions properly controlled? | Authorization checks, invalid-input handling, sensitive data protection results. |
| Usability and accessibility | Can users understand, operate, and complete tasks across varying usage conditions? | Core flow checks, keyboard navigation, screen reader support, user feedback. |
| Compatibility | Does the system work across supported browsers, devices, and versions? | Device/browser matrix and corresponding execution results. |
| Post-change stability | Are working features broken by fixes or new features? | Regression suite prioritized by change impact. |

Not every test type is needed for every feature. **Quality goals and risk levels** dictate whether to choose functional or non-functional, manual or automated testing, at unit, integration, system, or acceptance levels.

## 3. Testing Objectives Shift Across the Product Lifecycle

Testing brings value from requirement inception through live service operation. Objectives at each stage are not identical:

| Stage | Primary Objective | Suitable Activities | Evidence or Output |
|---|---|---|---|
| Requirements analysis | Catch contradictions, omissions, and define acceptance conditions | Requirements review, business examples, boundary and risk analysis | Clear requirements, acceptance criteria, list of questions/risks |
| Design | Assess suitability of data flows, integrations, and failure handling | Architecture review, test design, state and interface analysis | Integration scenarios, observation points, data/env strategy |
| Coding | Catch discrepancies in code units and component contracts | Unit tests, component tests, static checks, integration tests | Test run results and reproducible defects |
| System & pre-release testing | Evaluate end-to-end flows, non-functional requirements, and remaining risks | System tests, acceptance tests, regression, security, performance | Quality report, test scope, defects, and release criteria |
| Deployment and operations | Detect discrepancies from configs, live load, data, and infra; reduce impact duration | Post-deploy smoke tests, safe synthetic checks, canary, monitoring, incident analysis | Service metrics, alerts, error rates, data for rollback/improvement |

**Shift-left** means moving evaluation and feedback earlier in development, such as reviewing requirements before coding. **Shift-right** means continuing to gather evidence under live deployment/operating conditions, such as tracking failed transaction rates post-release. Both approaches complement one another.

Production monitoring **cannot replace** pre-release testing: a rare billing bug may already affect customers before alerts trigger. Similarly, testing in test environments **does not guarantee** the system will always remain stable in production. In production, prefer passive observation or controlled synthetic checks using test accounts and avoiding impactful real transactions.

~~~mermaid
flowchart LR
    A["Requirements and user needs"] --> B["Identify risks and quality goals"]
    B --> C["Design conditions and test cases"]
    C --> D["Execute and collect evidence"]
    D --> E["Fix defects or accept risk"]
    E --> F["Evidence-based release decision"]
    F --> G["Monitor operations and learn from incidents"]
    G --> B
~~~

This feedback loop shows testing does not end at a “PASS” report: operational observations become inputs to update risks, requirements, and test suites in subsequent development cycles.

## 4. From Quality Goals to an Actionable Test Plan

Goals like “the software must be good” or “thoroughly test payments” are too vague. A useful objective must answer: **what are we protecting, against which risk, under what conditions, and based on what evidence?**

### Step 1. State the Behavior and Impact to Protect

Example: “Prevent customers from being double-charged when resending a payment request due to a slow network.” This goal ties to a concrete risk and impact, unlike “test the payment API.”

### Step 2. Define Scope and Suitable Methods

Choose **test levels** based on where risks can surface:

- **Unit:** Test pricing math, threshold checks, and discount cap rules in isolation.
- **Integration:** Test contracts between order service, payment service, and retry state persistence.
- **System/end-to-end:** Test the complete purchase journey from entering the code to payment outcome.
- **Acceptance:** Confirm flows and messages satisfy business and user purposes.

Manual testing helps when observing clarity, evolving flows, or issues hard to express via a single assertion. Automated testing helps for stable rules needing frequent runs with verifiable outputs. **Choose tools to fit the goal**, rather than treating high automation percentage as an end in itself.

### Step 3. Define Conditions, Data, Environment, and Expected Results

A good test case needs enough detail for someone else to reproduce: preconditions, input data, steps, expected results, environment/version, and observation method. Expected results must rest on a clear **test oracle** (specification, confirmed business rules, contract design, or trustworthy source), not on the output of the program under test.

Data should include valid, invalid, boundary, duplicate, and relevant error states. Environment records must specify app version, configuration, baseline data, external dependencies, and differences from production. Use sandbox environments when simulating payments, avoiding real cards or customer details in test logs.

### Step 4. Specify Evidence, Limits, and Decision Criteria

Before running, agree on what signals suffice to consider an objective met: assertion results, database transaction state, logs free of sensitive data, response time, or user sign-off. Record both blocked results and unexecuted scope.

**Test exit criteria** may include: high-risk flows executed and passing; critical defects fixed and retested; untested cases listed with reasons; remaining risks reviewed. Concrete thresholds must be agreed upon by the team and stakeholders in context—there is no universal PASS rate or coverage number for all projects.

## 5. Running Example: Testing a Promo Code at Checkout

**Hypothetical context:** A store offers code **GIAM10**, giving 10% off the goods subtotal when goods subtotal is **200,000 VND or more**, capped at **50,000 VND**. Shipping fee is flat at **20,000 VND**, excluded from the discount base. For simplicity, the example omits taxes and other promotions.

Per the confirmed rules:

~~~text
If goods_subtotal >= 200,000:
    discount = min(goods_subtotal × 10%, 50,000)
Else:
    discount = 0

Total payable = goods_subtotal - discount + 20,000
~~~

### 5.1. Linking Objectives to Test Cases

| Objective | Data/Condition | Expected Result | Priority |
|---|---|---|---|
| Catch wrong code-eligibility condition | Goods **199,999 VND**, enter GIAM10 | No discount; total payable **219,999 VND** | High: just below threshold |
| Verify exact minimum threshold | Goods **200,000 VND**, enter GIAM10 | Discount **20,000 VND**; total payable **200,000 VND** | High: exact boundary value |
| Verify maximum discount cap | Goods **600,000 VND**, enter GIAM10 | Discount only **50,000 VND**; total payable **570,000 VND** | High: prevent revenue leakage |
| Verify behavior for invalid code | Enter non-existent code | No discount; clear explanation, no abnormal price change | Medium–high |
| Reduce duplicate payment submission risk | Same payment request key resent on network timeout | No double charge; order state consistent with integration contract | Very high |
| Validate buyer comprehension | Ineligible code on mobile device | User understands condition, sees clear total, and knows how to adjust | Based on UX risk |

Each row links an objective to **triggering data** and **observable evidence**. When building a real test suite, add test case IDs, preconditions, action steps, version, actual results, and executor.

A scenario can be written in Given–When–Then format:

~~~gherkin
Scenario: Apply promo code at exact minimum threshold
  Given the cart has goods subtotal of 200000 VND
    And shipping fee is 20000 VND
  When the buyer enters code "GIAM10" and applies it
  Then displayed discount is 20000 VND
    And total payable is 200000 VND
~~~

Note: the test case also needs a step to inspect **backend system data** if displayed values could differ from values actually saved to the order or sent to the payment gateway.

### 5.2. Detecting a Defect and Logging Evidence

Suppose the exact-threshold test case fails: checkout displays **220,000 VND** instead of **200,000 VND**. Inspection reveals the source condition is **> 200,000**, omitting the exact threshold value. A defect report can state:

| Field | Illustrative Content |
|---|---|
| Title | GIAM10 is not applied when goods subtotal is exactly 200,000 VND |
| Environment | Staging; specific build version recorded in issue tracker |
| Preconditions | Cart goods subtotal 200,000 VND; shipping fee 20,000 VND; code active |
| Steps to reproduce | Open cart → go to checkout → enter GIAM10 → click Apply |
| Expected | Discount 20,000 VND, total 200,000 VND |
| Actual | Discount 0 VND, total 220,000 VND |
| Evidence | Test results, screenshot with sensitive data masked, and relevant logs/correlation ID |
| Impact | Eligible customers fail to receive promotion; need to assess scope and fix priority |

**Severity** describes the seriousness of impact; **priority** describes urgency to resolve. They are related, not identical metrics. After the fix, run **retest** on the 200,000 VND scenario and **regression** on 199,999 VND, 600,000 VND, and potentially affected billing flows.

### 5.3. From Pre-Release Testing to Post-Release Observation

Before release, the team verifies discount rules, tests boundary values, integrates the payment gateway via sandbox, and tests abnormal flows like retries or timeouts. If performance requirements exist, test load and measurement thresholds must be agreed upon; e.g., “p95 total calculation time does not exceed the approved threshold under the documented load profile,” rather than vaguely stating “the page must be fast.”

After release, the team tracks payment error rates, total calculation errors, transaction latency, and state mismatches between orders and the payment gateway. Rollouts can start with a small user percentage (canary) with alert/rollback thresholds approved by operations. Synthetic checks in production must use safe, controlled transactions; monitoring does not automatically prove every business rule works.

In this example, the overarching goal is **preventing mischarges, catching discrepancies early, and limiting harm if incidents occur**. Testing, reviews, observation, and response all serve that shared goal.

## 6. Evaluating Results: What Counts as “Tested Enough”?

No single number answers this question. A good test suite must clearly show **risk coverage, reliability of evidence, and unknowns**.

### 6.1. Metrics That Help Evaluate

| Metric | What It Shows | What Must Not Be Inferred |
|---|---|---|
| Test pass rate | Share of executed tests matching expected results | 100% PASS does not mean zero bugs or all risks checked |
| Requirements coverage | Extent to which requirements are linked to test cases | Linkage does not ensure test depth or requirement validity |
| Code coverage (statement/branch) | Portion of code or branches executed by the test suite | Executed code does not mean behavior was accurately verified |
| Risk coverage | Degree to which major risks have corresponding tests and evidence | A high percentage does not replace test quality review or remaining risk |
| Defects by severity | Status of uncovered and resolved issues | Few defects does not automatically mean high system quality |
| Production metrics | Actual error rate, latency, user impact post-deploy | Stable metrics for a few hours do not prove long-term reliability |

Metrics only make sense when you know the **denominator**, scope, collection timestamp, test conditions, and measurement method. For instance, “90% code coverage” can still miss a double-charge bug if no corresponding assertion exists. Conversely, one critical end-to-end test can guard against high risk despite adding very little to line coverage percentages.

### 6.2. Verifiable Decision Criteria

For the illustrative payment feature, the team can agree before release:

1. Scenarios for miscalculation, duplicate charges, and timeout handling have reliable test results in an appropriate environment.
2. No unresolved release-blocking defects exist; remaining defects are impact-assessed with clear owners and risk acceptance decisions.
3. Changes have been retested and regression-tested per impact scope; blocked/not-run cases are transparently reported.
4. Failed transaction monitoring, on-call alert owners, and impact-mitigation plans are in place post-deployment.

These are **illustrative criteria** and must be tailored to the product, user base, quality requirements, and acceptable risk level. A team may choose to delay release when lacking transaction safety evidence even if overall test pass counts are very high.

## 7. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| “Testing is mainly to prove the program has no bugs.” | Testing exposes discrepancies and generates evidence for the evaluated scope; it cannot prove the absolute absence of defects. |
| “Running more test cases makes us safer.” | Tests can overlap. Prioritize test quality, boundary conditions, impact, and key risks. |
| “All tests PASS, so we can release immediately.” | Must inspect unrun tests, environment limits, open defects, risk coverage, and release criteria. |
| “Automation completely replaces manual testing.” | Automation brings repeatability and fast feedback; UX evaluation, exploring new risks, and building test oracles still need human thinking. |
| “Testing in production is enough because it's the real environment.” | Production adds operational evidence, not a place for uncontrolled tests risking money, data, or service outages. |
| “Finding no bugs means the tester did poorly.” | Testing value also lies in preventing issues, clarifying requirements, proving scope, and enabling risk-based decisions. |

## 8. Applied Exercise

**Scenario:** A medical appointment app lets users pick a doctor, date, and time slot. Two users submit booking requests for **09:00–09:30** nearly simultaneously. The business requirement states a doctor cannot have two overlapping appointments.

Complete these tasks:

1. Write **one concrete test objective** structured as “protect what — against which risk — expected evidence.”
2. Select the primary test level and type; explain why clicking the UI manually once is not enough.
3. State data, preconditions, concurrent action steps, and expected results.
4. State one post-release monitoring metric and one limitation of the collected evidence.

**Suggested solution:**

- **Objective:** Prevent double-booking for the same doctor and time slot under competing requests; obtain evidence that at most one booking transaction succeeds.
- **Testing approach:** Integration test at the booking service and database with two concurrent requests; system test checking the appropriate message when one request is rejected. Concurrency scenarios can be automated to repeat across multiple runs and loads.
- **Data/result:** Use a test doctor, open date/time slot, and two test accounts. Send two requests for the same slot and verify **at most 1 valid appointment record**, one success response, and one slot-unavailable/contract-compliant response. Also verify the UI does not falsely report success.
- **Operations:** Monitor occurrences of duplicate appointments or database constraint errors. Passing under specific concurrency levels does not guarantee correct behavior under every load, infrastructure setup, or disconnect scenario.

## 9. Knowledge Self-Check

**Question 1.** An app returns results conforming to the spec, yet users do not understand how to complete the task. Which objective is the team missing?  
**Answer:** Validation; they must check whether the product fits user needs and usage context.

**Question 2.** A requirements review uncovers a missing rule for clicking pay twice. Is that value from testing?  
**Answer:** Yes. Static evaluation and early feedback help prevent defects before they enter code and cause failures.

**Question 3.** The test suite has 100% PASS and 95% statement coverage. Is that sufficient basis to declare no severe risks remain?  
**Answer:** No. Check whether critical risks were tested with suitable conditions and assertions, along with limitations, unrun tests, and open defects.

**Question 4.** Why do we still need to monitor service metrics after pre-release testing?  
**Answer:** Real load, live data, deployment configurations, and external dependencies can create conditions not seen in test environments. Monitoring helps detect, assess, and mitigate harm when incidents occur.

## Key Takeaway

Every testing activity should start with the question: **“Which decision or risk needs evidence?”** Only then should you choose the level, test type, data, environment, manual or automated approach, and reporting format.

Good testing **detects and prevents defects**, **verifies requirement implementation**, **validates user value**, **reduces business/technical risks**, and **supports decisions across both development and operations**. Evidence always has scope and limitations; communicating those limitations clearly is an essential part of testing professionalism.
