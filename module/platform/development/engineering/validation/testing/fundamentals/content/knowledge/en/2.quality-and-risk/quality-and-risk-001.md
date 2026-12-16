# Software Quality from the User, Business, and Development Team Perspectives

> **Lesson Objective:** Understand why a software product can be technically correct yet still fail to achieve quality; identify the expectations of users, the business, and the development team; turn those expectations into verifiable criteria; and use risk to prioritize testing activities.

In the **VALIDATION_TESTING_FUNDAMENTALS** module, we build a testing foundation ranging from distinguishing *error – defect – failure* and *verification – validation*, testing levels and types, to test case design, test data, test environments, choosing between manual and automated testing, defect reporting, and evaluating risk-based coverage. This lesson lays the groundwork for all those techniques: **what is quality, and to whom does quality matter?**

## 1. Quality Is Not Just "Software Works Correctly"

Consider an online ordering application:

- The system calculates the total amount accurately according to the programmed formula.
- Buyers must go through six confusing screens to complete an order.
- When the network is unstable, a buyer clicks "Pay" twice and is charged twice.
- Every time the payment feature is modified, the development team spends several days retesting because the codebase is hard to change.

Even if the price calculation feature passes every unit test, the product still has serious quality problems. A correct calculation formula solves only **part** of the need: buyers also need an easy-to-use and safe experience; the business needs orders and revenue to be recorded reliably; and the development team needs to maintain the system and handle incidents effectively.

**Software quality** can be understood pragmatically as the degree to which a system satisfies the important needs and expectations of stakeholders **in its actual context of use**. Needs may be explicitly stated in requirements, regulations, or contracts; they may also be implicit expectations such as not losing data, not leaking personal information, and knowing how to recover when an operation fails.

Therefore, we should not ask solely "does the software have bugs?" We also need to ask:

1. Can users achieve their goals safely, understandably, and reliably?
2. Are business processes and outcomes accurate, compliant with constraints, and delivering value?
3. Can the development team operate, observe, change, and fix the system with acceptable risk?

These three questions are closely related, yet not identical. A feature can "pass tests" against the current specification while still solving the wrong need. Conversely, an attractive and well-liked interface is not enough if financial transactions can be lost.

## 2. Three Perspectives on Quality

| Perspective | Core Question | Signs of Good Quality | Example Risk If Ignored |
|---|---|---|---|
| **User** | "Can I complete my task conveniently and safely?" | Clear workflows; understandable feedback; reasonable wait times; support for different devices and accessibility needs; protected data. | The payment button gives no feedback, so the user clicks again and worries whether they were already charged. |
| **Business / Enterprise** | "Does the system enforce rules properly, protect operations, and produce the desired outcomes?" | Accurate pricing and promotions; consistent orders, inventory, and revenue; reconcilable records; compliance with legal requirements and applicable policies. | A promo code is applied twice, or an order is charged without being created. |
| **Development / Operations Team** | "Can we build, verify, deploy, and fix the system reliably?" | Understandable code; trustworthy regression tests; consistent configuration; logs, metrics, and alerts; safe recovery and deployment. | Failed transactions cannot be traced; a small change triggers cascading defects and prolongs recovery time. |

These three stakeholders do not always want the exact same thing immediately. Users want fast registration; the business wants to collect enough data to satisfy processes; the development team wants to limit complex dependencies. **Quality management is about clarifying those trade-offs with evidence and risk levels**, rather than defaulting to prioritizing one side.

### 2.1. Quality from the User Perspective: Completing Goals in Real Contexts

Users care about the *experience outcome*, not how many functions have been tested. A good login flow typically requires:

- **Effectiveness:** Log in successfully and land in the expected place.
- **Usability:** Know what to enter, understand why an action failed, and know how to recover.
- **Accessibility:** Operable via keyboard, screen reader, or on small screens when appropriate for the target audience.
- **Reliability:** No arbitrary session drops; network error states are clearly communicated; sensitive actions have safeguards.
- **Perceived performance:** Shows processing indicators; does not leave the user waiting indefinitely without status feedback.

Quality can vary by context: an internal desktop application has different requirements from a customer-facing app used over mobile networks. Therefore, you must identify **who uses it, for what purpose, and under what conditions** before setting acceptance criteria.

### 2.2. Quality from the Business Perspective: Right Rules and Right Outcomes

For a store, "payment succeeded" does not stop at an on-screen message. The workflow must ensure related states are handled consistently: charge, order, inventory, receipt, and reconciliation. Beyond happy paths, the business also cares about exceptions: out-of-stock during checkout, declined transactions, refunds, order cancellations, and support requests.

A feature that is technically valid yet violates business rules is still a defect with real-world impact. For example, the system allows a promo code after its expiration date even though the API processes it without crashing. To test properly, testers need to understand **business rules, boundary conditions, exceptions, financial impact, and the parties responsible for reconciliation**.

### 2.3. Quality from the Development Team Perspective: Sustaining Reliability

Internal software quality is often invisible from the UI, yet strongly affects future quality:

- Separation of concerns in design makes changing pricing rules less likely to cause side effects.
- Stable automated tests detect regressions early, whereas flaky tests erode team trust.
- Logs with correlation IDs and metrics along business flows help pinpoint which transaction failed.
- Verified service contracts reduce mismatches during independent deployments.
- Clear release and recovery procedures help limit the blast radius of incidents.

**Maintainability is not synonymous with just "clean code."** It encompasses how well the software can be understood, tested, changed, observed, and operated over the long term.

## 3. Mapping Perspectives to Quality Characteristics

Common software quality characteristic groups can serve as a **question-prompting map**, rather than a checklist where every product must test every item equally:

| Characteristic | Questions to Ask | Typical Evidence / Verification Activities |
|---|---|---|
| **Functional suitability** | Does the feature do the right things and enough of what is needed? | Rule testing, data boundaries, success and error flows, acceptance testing. |
| **Performance** | How does the system respond and use resources under expected load? | Measure percentile response times, throughput, concurrency, and resource utilization. |
| **Usability, ease of use, and accessibility** | Can users understand, operate, and recover from errors? | Observe users performing tasks, evaluate accessibility, exploratory UI testing. |
| **Reliability** | Does the system maintain service, preserve data, and recover when components fail? | Test timeouts, retries, connection loss, restarts, data recovery, incident analysis. |
| **Security and privacy** | Are access permissions and sensitive information appropriately protected? | Authorization testing, input validation, log inspection, data flow review, and abuse cases. |
| **Compatibility / integration** | Do supported devices, browsers, and related systems work together? | Test API contracts, versions, configurations, devices, and browsers within support scope. |
| **Maintainability** | Can the system be diagnosed, tested, and modified at reasonable cost? | Code review, regression test quality, observability, time to isolate root causes. |
| **Deployability / adaptability** | Can it be configured, migrated across environments, or deployed under target conditions? | Installation testing, configuration, migrations, rollback, and cross-environment consistency. |

These characteristics are related but do not substitute for one another. For instance, running fast does not prove security; high code coverage does not prove a checkout flow is usable; zero bugs logged in a week does not prove the system has no remaining defects.

## 4. From Vague Expectations to Testable Criteria

Statements such as "the app must be fast," "payment must be secure," or "easy to maintain" are only initial wishes. To make them verifiable, clarify:

1. **Stakeholders and goals:** Who needs what, and why does it matter?
2. **Context and conditions:** Which data, devices, load, configurations, and system states are considered?
3. **Expected behavior/outcome:** What is observable on success, failure, and retry?
4. **Acceptance thresholds:** Which metric, rule, or criterion measures it, and who agreed on it?
5. **Evidence:** Which test cases, user observations, logs, reports, or measurements prove the result?

Consider the requirement: **"Buyers must not be charged twice when retrying a payment."**

| Perspective | Turning the Question into Acceptance Criteria |
|---|---|
| User | When resending a request because no response was received, the buyer sees a clear payment status and is not double-charged for the same transaction. |
| Business | For the same valid payment request being retried, only one successful charge is recorded and reconciled; exceptions must follow the agreed procedure. |
| Development team | The API handling duplicate requests has an appropriate deduplication mechanism, state is traceable via a correlation ID, and regression tests run in a safe environment. |

Example criteria in **Given – When – Then** format:

~~~gherkin
Scenario: Resend the same payment request when response is delayed
  Given order A is awaiting payment
    And the test payment gateway supports an idempotency key
  When two valid payment requests with the same idempotency key are sent nearly concurrently
  Then only one successful charge transaction is created
    And order A is not recorded as paid twice
    And the final outcome can be traced and displayed clearly
~~~

This is an **illustrative scenario**, not a guarantee that every payment provider shares the same mechanism. In a real system, confirm the API contract, timeout cases, transaction identifiers, and reconciliation mechanism. If a different deduplication mechanism is used, the business goal remains the same while the test design changes.

### Distinguishing Verification and Validation in the Example

- **Verification – "Did we build the system right according to the specification?"** Checking that the API rejects or merges duplicate requests per the designed rules, and that data fields and state transitions match the specification.
- **Validation – "Do the specification and product solve the right need?"** Confirming that users understand the transaction status, the reconciliation team can handle ambiguous cases, and the workflow does not lead to duplicate charges.

A system can pass verification yet fail validation if the specification missed a real-world need. The two activities complement each other: validation helps choose the right thing to build; verification helps detect deviations from what was agreed.

## 5. Relationship Between Error, Defect, Failure, and Quality Impact

In testing, three concepts must be separated:

| Concept | Meaning | Example in the Payment Flow |
|---|---|---|
| **Error (human mistake)** | A mistake in analysis, design, programming, or operation. | The designer assumes a buyer will never send two requests at the same time. |
| **Defect / Fault** | A flaw existing in requirements, design, code, or configuration that can lead to incorrect behavior. | The service lacks control over creating duplicate charges for the same request. |
| **Failure (incorrect runtime behavior)** | Observable behavior that differs from requirements or expected results under execution conditions. | A buyer is actually charged twice when resending the request. |

A defect may not cause a failure until a triggering condition occurs. A failure may also involve multiple defects or environmental factors. Therefore, **the number of defects found** and **the impact on users/business** are two different kinds of information.

Quality evaluation must consider failure likelihood, severity of damage, detectability, and recovery speed simultaneously. A punctuation error may appear frequently with low impact; a duplicate-charge bug may be rare yet cannot be ignored simply because it is rare.

## 6. Using Risk to Decide What to Test First

Testing resources are finite, so it is impossible to test every combination of inputs, environments, and behaviors. A sensible approach is to start with risks that could hinder stakeholders' goals.

A common preliminary model:

**Risk Priority = Likelihood × Impact**

Each dimension can be scored from 1 (low) to 3 (high) to facilitate discussion. This is a **qualitative prioritization scale**, not a probability or exact measurement.

| Scenario | Likelihood (1–3) | Impact (1–3) | Score | Testing Direction |
|---|---:|---:|---:|---|
| A transaction is charged twice on retry | 2 | 3 | 6 | High priority: retries, concurrency, timeouts, reconciliation, and error handling. |
| Shopping cart is lost after session expiration | 2 | 2 | 4 | Check session management, state recovery, and user notification. |
| Secondary label on product page has wrong spacing | 2 | 1 | 2 | Check UI within support scope; fix at appropriate priority. |
| Logs expose sensitive payment information | 1 | 3 | 3 | Even if rare, mandatory controls are required per security policy and applicable regulations. |

Scores prompt questions; they **do not replace judgment**. Risks with particularly high impact or tied to security, safety, or compliance requirements must be controlled even if the simple multiplied score is not high. Reassess when architecture, traffic, or business context changes.

Steps for risk-based test prioritization:

1. **List core journeys:** login, search, ordering, payment, refund, support.
2. **Identify meaningful failures:** users cannot complete tasks, wrong revenue, lost data, unauthorized access, inability to recover.
3. **Estimate likelihood and impact with stakeholders:** based on past incidents, architecture, change magnitude, transaction value, and number of affected users.
4. **Design purposeful test suites:** normal paths, boundaries, exceptions, interruptions, concurrency, abuse, and risk-based regression.
5. **Document what has and has not been verified:** clearly state residual risks before release decisions.

## 7. From Three Perspectives to a Testing Strategy

No single test type can prove overall quality. Each test level and approach gathers a different kind of evidence:

| Activity | Primary Value | Application Example |
|---|---|---|
| **Requirements / design review** | Catch flawed assumptions before writing code. | Ask "what if the user clicks Pay twice?" before finalizing the API contract. |
| **Unit test** | Verify small logic quickly and reliably. | Price calculation, promo code rules, order state conditions. |
| **Integration / contract test** | Verify interactions between components. | Order service communicates properly with payment gateway and database. |
| **System / end-to-end test** | Verify complete journeys from system/user viewpoints. | Create order, test payment, receive receipt, and verify order status. |
| **Acceptance test** | Confirm rules and outcomes fit business/user needs. | Operations reconciles a successful payment with a delayed response. |
| **Performance / reliability test** | Evaluate behavior under load, latency, and infrastructure faults. | Measure response time, simulate timeouts, and verify recovery after disconnect. |
| **Security / accessibility / usability test** | Uncover risks that functional tests often miss. | Check authorization, keyboard navigation, error messages, and payment flow comprehension. |

**Automation** fits repeatable checks with deterministic expected outcomes and controllable environments: unit tests, API regression, pricing rule checks. **Manual and exploratory testing** are valuable when observing understandability, experience consistency, novel situations, or unpredicted behavior. The two approaches complement each other; automating everything is costly and does not guarantee finding critical issues.

A quality feedback loop can be visualized as follows:

~~~mermaid
flowchart LR
    A["User, business, and development team goals"] --> B["Acceptance criteria and risks"]
    B --> C["Design, review, and testing"]
    C --> D["Evidence: test results, observations, metrics"]
    D --> E["Decisions: fix, accept risk, or release"]
    E --> F["Monitor real usage and incidents"]
    F --> B
~~~

### Example Test Case Integrating Quality Objectives

**TC-PAY-RETRY-01 — Resending a transaction when payment response is delayed**

| Component | Content |
|---|---|
| Objective | Prove no duplicate charge occurs, the user sees a clear status, and reconciliation evidence exists. |
| Preconditions | Test account; unpaid order; payment gateway in sandbox mode; deduplication mechanism configured per contract. |
| Data | Unique order ID; test amount; same request identification key across retries; transaction tracking ID. |
| Step 1 | Submit a valid payment request, simulating a delayed or lost response back to the client. |
| Step 2 | Resend the exact same request per retry policy; if in scope, send two nearly concurrent requests. |
| Step 3 | Inspect UI/API, order status, transaction records, and sandbox reports. |
| Expected Result | Two successful charge transactions do not appear for one payment intent; order status is consistent; feedback is not misleading; transaction is traceable via correlation ID. |
| Evidence | Return payloads, status screenshots, logs with sensitive data masked, sandbox transaction reconciliation. |

**Environment note:** Do not run tests capable of creating real charges using real cards or customer data. Use a sandbox, test accounts and data, repeatable configurations, and post-test data cleanup. Ensure simulated fault conditions reflect the real conditions requiring verification.

## 8. Measuring Quality: Metrics Must Tie to Decisions

Metrics are useful when they specify **which experience or outcome is measured**, have a reliable collection method, and someone uses the results to make decisions. There is no simple "overall quality score" sufficient to represent all stakeholders.

| Perspective | Example Metrics or Evidence | Caution When Interpreting |
|---|---|---|
| User | Task completion rate, completion time, abandonment rate, support feedback, usability test results. | User abandonment may stem from pricing rather than a UI bug. |
| Business | Order completion rate, rate of transactions needing manual reconciliation, total amount discrepancies, revenue-impacting incidents. | Conversion rate is also influenced by product, marketing, and seasonality. |
| Development team | Incident detection/resolution time, change failure rate, test execution duration, flaky test rate, escaped defects in production. | More tests or longer test runs do not automatically mean higher quality. |
| Service quality | Request success rate, p95/p99 response time, availability over a defined period. | Must know calculation method, measurement window, traffic volume, and request types; averages can hide slow user cohorts. |
| Coverage | Coverage of requirements, business flows, boundary conditions, risks; plus code coverage where appropriate. | Code coverage only shows executed code; it does not prove assertions are right or business needs are verified. |

For example, a team agrees on the criterion **"p95 of the order confirmation API under 2 seconds at 100 requests/second load in the specified environment."** This is an **illustrative threshold**, not a universal standard. Results are meaningful only when configuration, data, measurement duration, error handling, and load level are clarified. If users primarily connect over weak networks, server-side measurements alone do not fully reflect end-user experience.

Pre-release metrics (e.g., risk-based test results, performance measurements) help forecast; post-release measurements (e.g., real failure rates, complaints) test assumptions. Combine **quantitative metrics** with **qualitative observations**, while noting unmeasured gaps.

## 9. Making Decisions When Perspectives Conflict

Scenario: the product team wants to release a quick-buy feature in time for a campaign. Happy paths work well, but testing shows unstable networks can cause duplicate charges.

- **Users** need easy checkout and protection from erroneous transactions.
- **The business** wants to hit the campaign deadline, yet is also obligated to handle refunds, complaints, and reconciliation.
- **The development team** needs sufficient time to fix duplicate handling, test interactions, and prepare monitoring.

A responsible decision must state defect evidence, blast radius, expected probability, severity, mitigation options, and who holds authority to accept the risk. For risks involving financial loss or mandatory compliance violations, schedule pressure alone should not be treated as sufficient reason to ignore them. For minor cosmetic issues with low impact, the team may log and prioritize them later if stakeholders agree.

Example **go/no-go** criteria for a payment release:

1. Critical payment and refund/cancellation journeys meet agreed acceptance criteria.
2. No unresolved critical defects regarding duplicate charges, lost orders, wrong amounts, or authorization.
3. Integration, regression, and key load/resilience tests have results and evidence.
4. Observability, alerting, reconciliation, incident handling, and rollback mechanisms have clear owners.
5. Residual risks and untested areas are documented, assessed, and accepted by the appropriate authority.

These criteria are a **template to tailor per product**, not a rigid process for every organization. What matters is that release decisions are made based on what is known, what is unknown, and expected consequences.

## 10. Common Misconceptions

| Misconception | Better Understanding |
|---|---|
| "No bugs found means the product has good quality." | That result only reflects the scope and detection capability of the activities performed. |
| "Matching the specification guarantees user satisfaction." | The specification may omit needs or contain wrong assumptions; validation with users/business is required. |
| "Only QA/testers are responsible for quality." | Analysis, design, development, product, operations, and testing all contribute; specific responsibilities must be assigned. |
| "Automate as much as possible." | Prioritize tests providing reliable signals at reasonable maintenance cost; exploration, reviews, and user research are still needed. |
| "100% code coverage guarantees no bugs." | Coverage does not guarantee right assertions, sufficient cases, or assured UX, security, and business logic. |
| "Risk prioritization is just multiplying two columns." | Scores are discussion tools; mandatory obligations, cascading impacts, uncertainty, and recoverability must also be weighed. |
| "Development team concerns are internal and don't affect customers." | Hard-to-change code, unreliable tests, and poor monitoring increase defect risk and prolong customer downtime. |

## 11. Practice: Evaluating the Quality of a Promo Code Feature

**Context:** The application allows entering a promo code at checkout. The specification states: "Valid code gives 10% off." The team prepares to write tests before release.

**Task:** Write at least three acceptance criteria and five test scenarios, and identify high-priority risks. Consider all three perspectives.

Analysis hints:

- **User:** Do messages explain expired, ineligible, or already-applied codes? Does the total update clearly?
- **Business:** What does "valid" mean: validity period, eligible products, usage limits, minimum order, stacking discounts, rounding?
- **Development team:** When two requests using the same code arrive concurrently, can usage limits be exceeded? Are there logs and regression tests for the agreed rules?

A reference solution:

| Acceptance Criterion | Corresponding Test Scenario |
|---|---|
| Eligible code deducts exactly 10% on the business-defined calculation base, with clear rounding rules. | An eligible order has a subtotal causing the discount to produce decimals; verify the final charged amount against the rounding rule. |
| Expired code does not change the amount and returns an understandable user message. | Apply the code immediately before, at, and after the expiration timestamp per the agreed timezone/cutoff rule. |
| Usage-limited code cannot be redeemed past its limit even under concurrent requests. | Two accounts attempt to redeem the last usage simultaneously; check total usage count and order totals. |
| Only authorized users can apply codes within permitted scope. | Apply a code restricted to another customer segment and verify rejection in both UI and API. |
| Network failures or retries do not consume extra code uses or apply duplicate discounts. | Simulate a timeout and resend the request; check usage count and order data. |

Prioritized risks typically include **miscalculated totals, redeeming promotions beyond eligibility, privilege/scope manipulation, and concurrency bugs**, as they directly impact customers, revenue, and reconciliation. Final prioritization still depends on the specific product and policies.

### Self-Check Questions

1. Why can a feature pass every unit test and still be judged poor quality?
2. Who can detect the "customer charged twice" problem, and what kind of evidence does each stakeholder need?
3. What is the difference between verifying against a specification (verification) and validating against real needs (validation)?
4. Why cannot code coverage replace risk coverage evaluation?
5. When testing resources are limited, what should guide deciding what to test first?

**Answer Guide:** (1) Unit tests only verify specified logic scope; UX, business rules, and operations may still be wrong. (2) Users see charges, business reconciles transactions, and devs inspect states and logs; evidence must be correlated. (3) Verification compares against the spec; validation compares against real needs. (4) Executed code does not mean correct behavior and impact were verified. (5) Prioritize by likelihood, impact, mandatory obligations, and risk uncertainty.

---

**Takeaway:** Software quality is an outcome viewed from multiple sides. Users care about **accomplishing goals**; the business cares about **rules and value**; the development team cares about **reliability and maintainability**. Good testing turns those expectations into **observable criteria, verifiable evidence, and risk-based prioritization decisions**.
