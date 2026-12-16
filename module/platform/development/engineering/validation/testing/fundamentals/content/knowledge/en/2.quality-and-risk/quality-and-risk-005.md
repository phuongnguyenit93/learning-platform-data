# Project Risk and How It Differs from Product Risk

## 1. Why Distinguish the Two Types of Risk?

In software testing, saying "this project has many risks" is not enough to guide action. The same project can face two very different situations:

- **The test environment is not ready**, putting the team at risk of missing the release deadline. This is primarily a **project risk**.
- **The system might miscalculate checkout totals** when customers apply promo codes. This is primarily a **product risk**.

The first kind of risk threatens **the ability to execute and deliver the work**; the second kind threatens **the quality and value of the delivered software**. The two types can interact, yet require separate assessment and responses.

In the **VALIDATION_TESTING_FUNDAMENTALS** module, learners have covered *error, defect, failure*, *verification, validation*, test levels and types, test case design, data, environments, execution, and defect reporting. This lesson adds the **risk** perspective: knowing **what to test first**, **where the test plan faces obstacles**, and **which evidence helps the team make decisions**.

After this lesson, you will be able to:

1. Define risk, and distinguish risk from an active *issue* and from an already-discovered defect.
2. Identify project risks and product risks within the same context.
3. Describe risk using the structure **cause/condition → uncertain event → consequence**.
4. Assess likelihood and impact, prioritizing actions by danger level and factual evidence.
5. Select corresponding responses: reducing project delivery risks or reducing product quality risks through design, testing, and other controls.
6. Build a small *risk register*, tracing from product risks to test cases and recording residual risks.

> **Running Scenario:** A team is developing an e-commerce platform and preparing to release a promo code and checkout feature. All business rules, deadlines, and risk scores in these examples are **hypothetical learning assumptions**, not data from a real project.

## 2. First, Understand "Risk" Properly

### 2.1. Risk Is Uncertainty That Can Cause Consequences

Within testing and quality management, **risk** is the possibility that an uncertain event or condition could adversely impact an objective. A risk is commonly examined along two dimensions:

- **Likelihood / probability:** how likely is the situation to occur?
- **Impact / consequence:** if it occurs, how large is the damage to the objective?

Examples:

- "We may not receive staging environment access before integration testing starts, reducing time available for test execution." The threatened objective is the **project plan**.
- "The system may allow applying a promo code twice to a single order, leading to wrong collectible amounts." The threatened objective is **product and business quality**.

Two key elements when writing risks are **the uncertainty** and **the concrete consequence**. Saying "lack of time" is too generic; saying "if the partner delivers the payment API two weeks late, the team will lack time for integration testing before release" is far more actionable.

In general project management, uncertainty can also carry positive opportunities; in this lesson, **risk** refers to threats against schedule or software quality.

### 2.2. How Do Risk, Active Issue, and Defect Differ?

| Term | Status | Example | Primary Handling |
| --- | --- | --- | --- |
| **Risk** | An uncertain possibility that may occur | "The staging environment might lose connectivity during test week." | Assess likelihood/impact, set preventive measures and contingency plans |
| **Issue** | An event that has already occurred and is affecting work | "Staging has been down since this morning." | Assign an owner, track remediation progress and current impact |
| **Defect / bug** | A discovered discrepancy in requirements, design, code, or another artifact | "Function stacks discounts twice when the API receives duplicate requests." | Log, analyze, fix, and confirm the fix |
| **Failure** | Runtime execution deviating from expected behavior | "Order gets discounted twice after clicking Apply twice." | Save evidence, reproduce, investigate cause, link defect if applicable |

An incident occurring right now does not eliminate related risks: staging currently being broken is a **current issue**, while the chance of **missing the release date because the system cannot be tested** remains a risk to manage. Likewise, finding a pricing defect requires fixing it while continuing to assess risks remaining in untested flows.

### 2.3. Formula for Writing a Good Risk Statement

Use the template:

**Due to [condition/cause], there is a possibility that [uncertain event], leading to [impact on objective].**

Project risk example:

> Because the provider has not committed a date for opening the payment sandbox, the team may fail to run integration tests on schedule, leading to shortened regression testing and a delayed release milestone.

Product risk example:

> Because promo rules involve multiple states and may receive duplicate requests, the system may apply a discount twice to one order, leading to incorrect customer charges and reconciliation discrepancies.

Both clearly name the affected target, making it easy to assign owners and choose responses.

## 3. Direct Comparison: Project Risk vs. Product Risk

| Criterion | Project Risk | Product Risk |
| --- | --- | --- |
| **Central question** | What could prevent the team from completing or delivering work as planned? | What could cause the software to fail requirements, user needs, or expected quality? |
| **Threatened objectives** | Schedule, budget, scope, resources, execution capability, delivery plan | Correctness, reliability, performance, security, data safety, usability, accessibility |
| **Directly affected targets** | Project team, plans, resources, collaborators, delivery milestones | Users, data, transactions, business operations, dependent systems |
| **Examples** | QA staffing shortage, late requirement changes, no staging, delayed partner integration | Wrong payment, data leak, dropped orders, hangs under heavy load, confusing UI |
| **Typical management owners** | Project manager, delivery lead, test manager, dependency owners; varies by team model | Product owner, developers, QA/test lead, architects, security; often cross-functional |
| **Typical responses** | Adjust schedule/resources, resolve dependencies, prepare fallbacks, improve coordination | Clarify requirements, improve design, code review, risk-based testing, monitoring, recovery |
| **Tracking evidence** | Progress, environment uptime, blocked days, available staffing, partner commitments | Test results, defects, logs, performance metrics, security findings, complaints, ops telemetry |
| **Decision question** | "What do we do to still finish and test adequately under real constraints?" | "Which quality aspect is at risk and how do we prove or reduce that risk?" |

**Key takeaway:** One story can contain **both** types. Classify by the **threatened objective in the risk statement**, not merely by the name of the cause.

For example, "Partner API is delayed" can be expressed as:

1. **Project risk:** partner delivers API late → team cannot complete integration testing on schedule.
2. **Product risk:** app does not handle timeouts when calling the API → user clicks pay and has no idea whether the order was created.

Both involve the same partner, yet their consequences and management differ.

## 4. Identifying Risks in Practice

### 4.1. Common Categories of Project Risk

| Category | Signs / Circumstances | Potential Consequences | Suggested Responses |
| --- | --- | --- | --- |
| **Schedule and estimation** | Tight feature deadlines, many dependencies stacked in the final week | Insufficient testing time or delayed release | Identify critical path, set early check milestones, add time buffers |
| **Staffing and skills** | Only one person understands payment API or owns automation | Bottleneck if that person is away; slow reviews and execution | Knowledge sharing, pairing, designate backups |
| **Changing requirements** | Discount conditions change repeatedly after test design | Outdated test cases; rework across code and docs | Freeze requirement versions, run impact analysis, update test oracles |
| **Environments and tools** | Unstable staging, missing devices or test accounts | Tests cannot run or failures cannot be reproduced | Monitor environment health, standardize data, maintain fallback plans |
| **External dependencies** | Waiting on partner APIs, certificates, configs, or approvals | Blocked integration tests and release schedule | Lock delivery contacts/dates, temporary mocks, contract testing |
| **Test data** | No representative datasets, hard to reset state | Wasted prep time, noisy test results | Controlled data seeding, reset scripts, ensure access rights |
| **Coordination and decisions** | Unclear who approves requirements or prioritizes defects | Stalled triage, slow confirmation of right/wrong behavior | Assign owners, escalation paths, explicit acceptance criteria |
| **Process quality** | Many unstable (*flaky*) test scripts | False alarms, wasted reruns, delayed evaluations | Stabilize fixtures, reduce timing dependencies, analyze root causes |

Not every difficulty above automatically constitutes an active risk. Teams must examine **context, degree of uncertainty, and consequences**. For instance, "no environment yet" may be normal early in a project if readiness milestones are agreed and ample time remains.

### 4.2. Common Categories of Product Risk

| Quality Attribute | Identification Questions | Example Consequences |
| --- | --- | --- |
| **Functional correctness** | Where could business rules be miscalculated or wrongly enforced? | Discounts exceeding cap; displayed price differs from charged amount |
| **Data integrity & consistency** | Can data be lost, duplicated, out of sync, or written twice? | Two orders for one payment; missing reconciliation records |
| **Security & privacy** | What data can unauthorized users view or modify? | Customer addresses exposed; modifying another account's order |
| **Performance & scalability** | Does the system meet expected latency and load? | Checkout times out under concurrent users |
| **Reliability & recovery** | When services fail or networks drop, does state stay consistent? | Retrying payment charges twice |
| **Usability & accessibility** | Can users understand, operate, and complete critical flows? | Unclear error messages; promo cannot be applied via keyboard |
| **Compatibility** | Does it work across supported devices, browsers, and API versions? | Pay button unclickable on specific devices |
| **Applicable compliance** | Are there mandatory regulations, contracts, or internal standards? | Failing transaction audit trails or data-handling rules |

These categories suggest *where to look for risks*, not that one test case covers everything. Combine domain understanding, architecture, operational data, and user feedback to pinpoint risks truly worth prioritizing.

### 4.3. Where to Look for Risks

A short discussion among product owner, developer, tester, operations, and security can start from:

- **Goals and requirements:** What must work for acceptance? Which rules touch money, access control, or data?
- **Architecture and integration flows:** Which components rely on external services, state handling, or async transactions?
- **History:** Where did past production bugs, complaints, environment incidents, and schedule slips happen?
- **Current changes:** Which features are new, complex, poorly understood, heavily edited, or wide in blast radius?
- **Exposure:** How many users and transactions traverse that path? Are there sudden traffic spikes?
- **Detectability / recoverability:** If something goes wrong, can the team observe it and roll back or recover?

Testers do not need to decide all risk levels alone. Assessing financial or legal impact requires people with the corresponding expertise and authority.

## 5. Project Risk Can Increase Product Risk

Distinguishing the two types does not mean they are completely disconnected.

~~~mermaid
flowchart TD
    A["Payment sandbox delivered late"] --> B["Project risk: less time for integration testing"]
    B --> C["May miss timeout and duplicate-request error cases"]
    C --> D["Remaining product risk: double charges or wrong order state"]
    B --> E["Project response: backup environment and schedule adjustment"]
    D --> F["Product response: design idempotency and integration tests"]
~~~

Read the diagram as a **chain of hazard**, not a claim that "late delivery definitely causes double charges." When environments are blocked, test evidence shrinks; unobserved product risks may **fail to decrease** as planned.

The reverse direction also happens: discovering a critical defect near release causes fixing, retesting, and impact assessment work that creates **schedule slip risk**. Teams must then manage both the defect/product risk and the newly surfaced project risk simultaneously.

A sound decision usually answers two independent questions:

1. **Are we able to complete planned testing activities?**
2. **Even with testing performed, is the product's residual risk acceptable?**

Answering "on schedule" alone does not prove product quality. Answering "many tests passed" alone does not prove the release plan is risk-free.

## 6. Assessing Likelihood and Impact

### 6.1. Minimum Assessment Process

After writing clear risk statements, proceed step by step:

1. Identify the **threatened objective/target**: schedule, cost, transaction money, user data, etc.
2. Estimate **likelihood** from evidence: incident history, complexity, usage frequency, dependencies, churn.
3. Estimate **impact if it occurs**: how much delay, how many users impacted, how severe the damage or outage.
4. Identify **priority risks**, alongside factors like mandatory rules, detectability, recoverability, and mitigation cost.
5. Assign **owner, action, and review checkpoint**.

During learning stages, a **1–5 ordinal scale** helps teams discuss consistently; it does not turn subjective judgment into exact probability measurements.

| Score | Likelihood (P) | Impact (I) |
| --- | --- | --- |
| **1 — Very low** | Rare, little evidence it will appear | Negligible effect, easy to recover |
| **2 — Low** | Unlikely given current data | Minor inconvenience or slight slowdown, few affected |
| **3 — Medium** | Possible under certain conditions | Requires rework/deferral of part of work, visible effect |
| **4 — High** | Multiple warning signs or occurred recently | Significant impact on key milestones or many users |
| **5 — Very high** | Nearly certain under current conditions | Severe impact: critical flow outage, major loss, or unmet mandatory obligations |

**P = 4** does not mean "80% chance of happening." **I = 5** for a project risk and a product risk do not necessarily share the same damage unit. Align scale descriptions within the team before using them.

### 6.2. Illustrative Prioritization Matrix

A common initial screening calculation:

**Screening Score R = P × I**

| P \ I | 1 | 2 | 3 | 4 | 5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| **1** | 1 | 2 | 3 | 4 | 5 |
| **2** | 2 | 4 | 6 | 8 | 10 |
| **3** | 3 | 6 | 9 | 12 | 15 |
| **4** | 4 | 8 | 12 | 16 | 20 |
| **5** | 5 | 10 | 15 | 20 | 25 |

An **example-only convention**: 1–5 = monitor; 6–11 = planned action needed; 12–25 = priority discussion and handling. Real organizations must define their own risk acceptance criteria.

**Important limitation:** P and I here are **ordinal scales**, so P × I is only a *rough ranking* tool, not true probability times quantified monetary loss. Two risks scoring 15 (P=3, I=5 and P=5, I=3) may need very different actions. A risk with severe impact on safety, sensitive data, or mandatory obligations may still demand priority despite low assessed likelihood.

### 6.3. Distinguishing Initial Risk and Residual Risk

- **Inherent / initial risk:** risk level before considering effectiveness of relevant controls in the current assessment.
- **Residual risk:** risk level after applying and evaluating the effectiveness of controls.

Hypothetical example: staging outage risk has P=4, I=4, screening score 16. After setting up a backup environment and rehearsing failover, the team re-evaluates to P=2, I=4, residual score 8. This is a **reasoned estimate**, not proof that actual probability dropped exactly by half.

One **Pass** test case provides evidence only within that case's scope. Do not drop product risk to 0 without examining untested branches, environments, loads, and conditions.

## 7. Running Practice Scenario: Releasing a Promo Code Feature

The team prepares to release a feature with **hypothetical requirements**:

| Requirement ID | Conditions to Meet |
| --- | --- |
| B1 | Code **SAVE10** applies only when eligible item subtotal is at least **500,000 VND**; shipping fee does not count toward threshold |
| B2 | Discount equals **10% of eligible subtotal**, capped at **100,000 VND**, rounded down to whole VND |
| B3 | The same order cannot receive the discount twice on repeated user actions or resent requests |
| B4 | When payment service does not respond, the system must handle order state and notify users per business-approved rules |

On the project side, the team has **three weeks** to integrate the partner service, complete testing, and prepare release. The payment sandbox readiness date is uncertain. These conditions create an example featuring both project and product risks.

### 7.1. Listing and Classifying Risks

| ID | Risk Statement (Short) | Type | P | I | Score R |
| --- | --- | --- | ---: | ---: | ---: |
| **PJ-01** | Partner sandbox may arrive late, leaving insufficient integration test time | Project | 4 | 4 | **16** |
| **PJ-02** | Discount rules may change close to deadline, causing repeated updates to oracles and tests | Project | 3 | 3 | **9** |
| **PD-01** | System may accept orders below 500,000 VND, granting discounts against policy | Product | 3 | 4 | **12** |
| **PD-02** | Duplicate promo requests may apply discount twice, corrupting payable total | Product | 3 | 5 | **15** |
| **PD-03** | Payment timeout may leave inconsistent order state, causing duplicate orders or charges | Product | 2 | 5 | **10** |

These P and I scores are **illustrative assessments** to practice the method, not real metrics or forecasts. Notably, **PD-03 has I=5**, demanding attention even though its screening score of 10 is below PJ-01.

**Analysis:** PJ-01 prioritizes unblocking test conditions so the team obtains evidence before release; PD-02 prioritizes reviewing design and testing resistance to duplicate actions/requests. A generic action like "run more tests" fails to solve both properly.

### 7.2. Selecting Responses Suited to Each Risk Type

| ID | Measures to Reduce Likelihood or Impact | Contingency Plan If Risk Occurs | Evidence for Reassessment |
| --- | --- | --- | --- |
| PJ-01 | Lock sandbox milestones, use mocks/contract tests early, prep staging configs | Escalate to partner, adjust integration scope/schedule and release decision | Delivery dates, real connection checks, executed integration count |
| PJ-02 | Freeze rule versions, assign change approver and impact analysis | Replan affected cases, update requirements and oracles before concluding | Change log, open unclear requirements, % updated tests |
| PD-01 | Clarify threshold, review comparison operators, boundary and math tests | Block feature release or disable faulty code via designed kill switch | Unit/API/system results at 499,999, 500,000, 500,001 VND |
| PD-02 | Design idempotency/deduplication, verify state synchronization | Halt faulty code, safely reverse transactions, fix and retest | Duplicate/concurrent integration tests, logs, final discount total |
| PD-03 | Define timeout, state, and retry rules; design reconciliation | Block unsafe retries, query status and reconcile before proceeding | Timeout simulation tests, reconciliation results, final states |

Mocks help projects start testing early, yet **never fully replace** evidence of talking to the real sandbox. If dependencies remain unresolved, explicitly document unexecuted integration scope and residual risk.

### 7.3. Linking Product Risks to Test Cases

The team uses **risk-based testing** to prioritize design and execution. Every test case needs an *oracle* derived from approved requirements, not copied from current output.

| Test ID | Risk | Suggested Level | Data / Conditions | Expected Result |
| --- | --- | --- | --- | --- |
| **T-01** | PD-01 | Unit + API | Items 499,999 VND; shipping 20,000 VND; valid SAVE10 | No discount; shipping does not push order over threshold |
| **T-02** | PD-01 | Unit + API | Items 500,000 VND; valid SAVE10 | Discount exactly 50,000 VND |
| **T-03** | PD-01 | Unit + API | Items 1,200,000 VND; valid SAVE10 | Discount capped at 100,000 VND |
| **T-04** | PD-02 | Integration + system | Apply SAVE10 twice sequentially on 500,000 VND order | Total discount remains 50,000 VND, not stacked |
| **T-05** | PD-02 | Integration | Send two concurrent requests applying the same code on the same order | Final state and discount recorded only once |
| **T-06** | PD-03 | Integration + system | Simulate timeout during payment processing then query/retry | System follows agreed retry, order state, and reconciliation rules; no duplicate charges |

For T-06, "no duplicate charges" is a **minimum safety goal**; defining the full expected result requires clarifying the API contract, transaction recording timing, and order state rules with business owners. **Never fabricate expected results** for an unconfirmed rule.

Test case T-05 must actually dispatch two near-concurrent requests and check **final persisted state**, not just two UI/API response messages. Concluding in a real-like environment requires proper API/database/log evidence with proper access and no sensitive data exposure.

### 7.4. Should T-01 Through T-06 Run Strictly in Order of Score R?

Not mechanically. A sensible priority order is:

1. **Clarify PD-02 and PD-03 first** because money/reconciliation defects carry severe, hard-to-reverse impact even when screening scores are not highest.
2. **Run T-01, T-02, T-03 early** at unit/API levels because they are cheap and give fast boundary feedback; then expand to system level.
3. **Prepare T-04 and T-05 via simulation and integration environments**, while resolving PJ-01 to verify on the real system.
4. **Run T-06 once timeout rules are locked** and an observable environment is available; otherwise log a blocker and uncovered risk.

Exact ordering depends on time, executability, test value, and release criteria. Risk assessment guides where to invest effort; it **does not replace** an executable test plan.

## 8. Risk Management: Beyond "Coloring Cells Red"

### 8.1. Lifecycle of a Risk

Manage risks cyclically:

1. **Identify:** spot what could go wrong and which objective is threatened.
2. **Analyze:** clarify causes, consequences, P/I, evidence, and uncertainties.
3. **Evaluate / Prioritize:** compare against acceptance criteria and other risks.
4. **Treat:** avoid, reduce likelihood, reduce impact, share/transfer part of impact if fitting, or accept with justification.
5. **Monitor:** track trigger signals, ongoing mitigations, and residual risk.
6. **Communicate:** report to decision-makers, especially before release milestones.

Risk identification is not a one-off table locked forever. When requirements, integrations, environments, or new defects change, risk levels can shift.

### 8.2. Fields Needed in a Risk Register

| Field | Meaning |
| --- | --- |
| **Risk ID / title** | Unique identifier for referencing and tracking |
| **Type and risk statement** | Project/Product; cause → event → consequence |
| **Threatened objective / target** | Delivery milestone, payment money, data, etc. |
| **P, I, and rationale** | Estimates and supporting evidence or assumptions |
| **Owner** | Coordinator/driver of handling, not necessarily the person who caused the risk |
| **Response / mitigation** | Concrete actions, assignees, and due dates |
| **Trigger / indicator** | Warning signs, escalation thresholds |
| **Status** | Open, Monitoring, Mitigating, Accepted, Closed per team convention |
| **Residual risk** | Remaining impact/likelihood after controls and evidence |
| **Review date / decision** | Last assessment date, decision, and risk acceptor |

**Compact sample entry:**

| Field | Value |
| --- | --- |
| Risk ID | PJ-01 |
| Risk statement | Partner sandbox may not be ready before integration test week, leaving insufficient time for E2E tests |
| Owner | Integration lead |
| Initial P / I | 4 / 4 (R = 16) |
| Mitigation | Lock delivery date; run contract tests against mocks; prepare staging configs |
| Trigger | No confirmed sandbox access by agreed checkpoint |
| Contingency | Escalate, adjust plan; do not treat mock passes as real integration passes |
| Evidence | Sandbox confirmation date and successful connection logs |
| Residual assessment | Reassess after receiving and verifying sandbox; do not lower score without evidence |

### 8.3. Relationship Among Prevention, Detection, and Recovery

A strong plan combines three types of controls:

- **Prevention:** requirements reviews, authorization checks, idempotent design, backup staffing or environments.
- **Detection:** automated tests, exploratory testing, error monitoring, metrics, and alerts.
- **Mitigation / recovery:** rollback, controlled feature flag kill switches, data restoration, reconciliation, schedule and staffing contingencies.

Testing is crucial, yet it **does not fix software by itself** and **does not eliminate all risks**. For example, T-05 can catch duplicate stacking; reducing product risk still requires fixing design/code, retesting, and checking remaining uncovered scenarios.

### 8.4. Which Metrics Can Be Tracked?

**For project risks:** blocked environment days, % activities delayed by dependencies, unconfirmed requirements count, turnaround time for test-blocking issues, % test cases ready to run by milestone.

**For product risks:** % critical requirements linked to executed test cases, open severe defect count, boundary and payment flow test outcomes, test run stability, related operational incidents.

These indicators are only **decision-support evidence**. A 100% pass rate does not mean product risk is 0 if critical scenarios are missing; "enough QA staff" does not mean project risk vanished if sandbox remains blocked.

## 9. From Risk to Release Decision

Suppose on the pre-release review day:

- T-01, T-02, T-03, and T-04 Passed on the target build.
- T-05 has not run because the environment does not support concurrent requests.
- T-06 has not run end-to-end because the partner sandbox is not ready.
- No evidence confirms the product handles retries after timeouts properly.

The team **must not report "payment testing complete"** just because the first four cases passed. A transparent report separates:

| Report Section | Evidence-Backed Conclusion |
| --- | --- |
| **Available evidence** | Discount boundaries and sequential duplicate-code checks passed within recorded scope and build |
| **Quality gaps** | Concurrent requests and timeout/reconciliation handling remain insufficiently tested |
| **Project risk** | Unready dependency environment impacts the integration test schedule |
| **Residual product risk** | Insufficient evidence on consistency under retries and connection errors |
| **Proposed actions** | Resolve blockers, add missing tests; escalate hold/delay/limited-release decision to authorized owner per risk acceptance criteria |

Release decisions must weigh **impact**, **evidence reliability**, **monitoring/recovery mechanisms**, and **risk acceptance authority**. There is no universal R score or pass percentage threshold across all products.

### 9.1. When Can a Risk Be Closed?

Do not close a risk simply because a ticket was created or someone says "handled." Verify team-defined closure criteria:

- **PJ-01:** Sandbox is stably accessible, required integration tests executed or fallback plan approved, delay threat from this dependency is no longer significant.
- **PD-02:** Anti-duplication design implemented, sequential and concurrent cases verified, residual risk assessed and decided appropriately.
- **PD-03:** Timeout/retry rules confirmed, state and reconciliation tests have evidence, or untested risk is explicitly accepted by authorized owner. *Accepted* does not mean *completely solved*.

Organizations may keep an **Accepted** status for still-existing risks instead of "Closed" so awareness of remaining hazards is not lost.

## 10. Common Thinking Errors

| Wrong Statement | Why Dangerous | Right Mindset |
| --- | --- | --- |
| "Broken staging is a product risk." | Confuses project environment issues with product defects | Classify by threatened objective; broken staging is usually a project issue/risk, though products also have config/operability risks |
| "Having a defect means it is a project risk." | Overlooks user and quality impact | A defect is an identified flaw; assess both quality impact and schedule impact if relevant |
| "Score R=20 must always precede R=10." | Ordinal scores do not fully capture catastrophic harm or mandatory obligations | Use scores for discussion; weigh extreme impact, exposure, and decision authority separately |
| "100 tests executed means risk is low." | Tests may repeat identical conditions while missing critical flows | Trace tests to requirements, states, fault scenarios, and risks |
| "Test pass means risk equals zero." | One execution provides finite evidence | Check environment, data, oracle, scope, and residual risks |
| "Testers own handling all risks." | Exceeds one role's authority and expertise | QA contributes identification and evidence; fixes and acceptance require product, engineering, delivery, and operations |
| "Mocks eliminate partner dependency." | Mocks cannot confirm real integration behavior | Treat mocks as schedule-risk mitigations; still verify real interactions |
| "No bugs found in testing means stop monitoring." | Risks may surface under different load, data, timing, or versions | Update assessments with changes and new data |

## 11. Practice: Building a Risk Table Yourself

### Prompt

A team is building an online medical appointment booking app. In the week before release:

- History shows the confirmation email service occasionally responds slowly.
- Nobody has been granted permissions to create test data on staging yet.
- The booking feature lets users click Confirm multiple times on slow networks.
- Business specialists may update cancellation rules over the weekend.
- Users operate the product on phones over weak mobile networks.

**Tasks:**

1. Write **at least two project risks and two product risks** using cause → likelihood → consequence.
2. Assign P and I from 1 to 5, explaining at least **one piece of evidence/assumption** per score. Do not invent probability percentages.
3. Pick **one project risk** and propose a preventive action, a trigger, and a contingency plan.
4. Pick **one product risk** and create a test case including ID, preconditions, steps, data, expected result, and evidence to collect.
5. State two things you still cannot conclude about quality even if your test case Passes.

### Reference Guide

| Situation | Possible Classification | Why |
| --- | --- | --- |
| No permissions to create staging data | Project risk or current issue | May block testing and threaten deadline; missing permissions right now is itself an issue |
| Business updates cancellation rules near deadline | Project risk | Risk of reworking requirements, code, tests, and slipping milestones |
| Clicking Confirm multiple times on slow network | Product risk | May create duplicate bookings or inconsistent state |
| Confirmation email sends slowly | Product risk if users miss expected notices; project risk if unready dependency delays testing | Classify by how consequences are framed; both may apply |

**Sample test case for comparison:**

- **ID:** BOOK-DOUBLE-01.
- **Risk:** duplicate booking requests may create multiple appointments for one intent.
- **Preconditions:** test account, one open time slot, slow-network simulator, and authorized appointment data query access.
- **Steps:** select slot → click Confirm → while response is pending, resend same request per supported flow → check server response and stored data.
- **Expected:** business must specify exact idempotency and status rules; core goal is **no unintended duplicate appointments**.
- **Evidence:** request IDs, timestamps, responses, appointment record count and final states, logs free of real personal data.

Writing only "the app must work right" without observable outcomes makes a weak test case. If retry rules remain unconfirmed, log **clarification questions** instead of arbitrarily marking the product Fail.

### Post-Lesson Self-Check

Try answering without looking back at the tables above:

1. "Partner service may be delivered late leaving insufficient test time" is which type? **Project risk.**
2. "On user retry, the system may create two orders" is which type? **Product risk.**
3. "Sandbox is currently down" is a risk or an issue? **A current issue; may also create project delay risk.**
4. Does one Passing test case prove the product has zero risk? **No; it only provides evidence for the executed scope.**
5. Who should accept residual product risk at release? **Authorized person/group per org process, informed by product, engineering, QA, and stakeholders.**

## 12. Takeaway and Workplace Application

When reading a risk statement, ask: **"What is uncertain, and if it happens, which objective does it threaten?"**

- If the primary objective is **completing the project**—schedule, cost, scope, staffing, dependencies, or test executability—manage it as a **project risk**.
- If the primary objective is **software quality and usage consequences**—functionality, data, security, performance, reliability, UX, and applicable requirements—manage it as a **product risk**.
- If one cause creates both consequences, write **two separate statements with distinct owners and actions**, while noting the link between them.

The practical workflow is **identify → state clearly → assess P/I and basis → choose actions → generate evidence → evaluate residual risk → communicate decisions**. In risk-based testing, the goal is not proving "zero bugs," but delivering reliable evidence on **the most important consequences**, while remaining transparent about what has not been tested.
