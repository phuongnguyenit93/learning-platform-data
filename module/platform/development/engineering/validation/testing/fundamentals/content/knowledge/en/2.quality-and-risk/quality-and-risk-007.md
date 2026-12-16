# Cost of Defect Detection, Defect Fixing, and Defect Prevention

> **Lesson Objective:** After this lesson, learners can (1) distinguish the costs of defect detection, fixing, and prevention; (2) explain why the actual cost of a defect exceeds code-editing time; (3) classify cost of quality into prevention, appraisal, internal failure, and external failure; (4) estimate the benefit of risk-based testing; (5) select prevention, detection, and impact-reduction activities suited to context; (6) track costs and quality without mechanically relying on bug counts.

In the **VALIDATION_TESTING_FUNDAMENTALS** module, learners build software testing fundamentals from distinguishing *error – defect – failure* to *verification – validation*, test levels and types, test case design, preparing data and environments, manual/automated testing, defect logging, and risk-based coverage evaluation. This lesson belongs to the **Quality and Risk** chapter and answers a practical question: **how much effort should we invest to prevent, find, and fix defects, and where should we invest to reduce total loss?**

## 1. A Small Mistake in Code Can Create Huge Costs

An e-commerce system applies promo code **GIAM10**: orders of 500,000 VND or more receive 10% off, capped at 100,000 VND, once per customer. A developer mistakenly writes `total > 500000` instead of `total >= 500000`.

The exact same defect can be discovered in several ways:

- **During requirements or code review:** the reviewer compares the condition against "500,000 VND or more," suggests fixing one operator, and tests are updated.
- **In pre-release testing:** a tester finds an order of exactly 500,000 VND receives no discount; the team logs the bug, reproduces it, finds the cause, fixes it, runs regression tests, and coordinates merging into the release branch.
- **After deployment:** eligible customers miss the promotion; support handles complaints; business evaluates affected orders and considers compensation; engineering investigates, ships a hotfix, reconciles records, and monitors recurrence.

In all three scenarios, editing the code might take only minutes. **What drives cost up is the number of people, systems, data records, customers, and decisions involved.** Thus, direct technical cost must be separated from business impact and opportunity cost.

> **Key Point:** "Fixing one line of code" does not mean "the cost of the bug equals the time to edit one line." Depending on context, some late-found bugs remain cheap to fix; many others become expensive due to live data, integrations, release processes, and customer impact.

## 2. Clarifying Concepts Before Estimating Costs

In testing, errors are referred to at distinct levels:

| Concept | Explanation | Example |
|---|---|---|
| **Error – human mistake** | Mistake when understanding requirements, designing, coding, testing, or configuring. | Interpreting "from 500,000 VND" as "greater than 500,000 VND." |
| **Defect / Fault** | Discrepancy in requirements, design, code, config, or docs that may cause wrong results. | Code condition uses `>` instead of `>=`. |
| **Failure – runtime misbehavior** | System exhibits output differing from expectations when triggered. | An order totaling exactly 500,000 VND is denied the discount. |
| **Incident** | A situation requiring investigation or response in usage/operations; may stem from defects, infra, data, or other actors. | Support receives a wave of complaints about promo codes failing to apply. |

**Cost of detection** covers resources spent identifying and confirming issues: reviews, testing, production monitoring, alerts, log analysis, reproduction. **Cost of fixing** includes root-cause investigation, implementing changes, verifying the fix, deploying, and handling aftermath. **Cost of prevention** is investment reducing the chance of creating defects or failures in the future: clarifying requirements, simple and safe design, training, coding standards, reviews, static analysis tools, change management processes.

These three categories can overlap in practice. A boundary test both *detects* a current defect and *prevents recurrence* when kept as a regression test. Classify based on **the purpose of the activity at the time of expenditure**, documenting conventions to avoid double-counting.

Distinguish further:

- **Fixing the defect:** changing the system to remove the cause of wrong behavior.
- **Remediating aftermath:** issuing refunds/credits, adjusting records, customer support, reconciliation, or service restoration.
- **Risk mitigation:** setting limits, monitoring, canary releases, feature flags, rollbacks, or operational controls to lower failure probability or impact.

Mitigation may be needed before a permanent fix and carries its own cost.

## 3. The Cost of Quality Framework: Viewing Total Quality Cost

A common way to organize costs is the **Cost of Quality (CoQ)** model, dividing costs into four groups. In practice, prevention and appraisal are often called *cost of conformance*; losses from failures are *cost of nonconformance*.

| Group | Question | Software Activities / Examples |
|---|---|---|
| **Prevention** | What do we invest to reduce creating defects? | Clarifying acceptance criteria; design reviews; coding guidelines; training; architecture improvements; pre-dev risk analysis. |
| **Appraisal / Detection** | What do we invest to verify and uncover issues? | Defect-hunting code reviews; unit/API/UI tests; manual testing; performance & security tests; test data prep; quality reporting. |
| **Internal failure** | What costs arise from defects caught before reaching target users? | Debugging, code fixes, CI reruns, regression testing, doc rework, delayed releases, fixing failing test environments. |
| **External failure** | What losses arise from defects escaping into live use? | Complaints, support, refunds, lost transactions, data loss, incident response, downtime, compensation, reputation damage, or legal handling if incurred. |

**Total Cost of Quality within measurement scope**:

\[
CoQ = C_{prevention} + C_{appraisal} + C_{internal\ failure} + C_{external\ failure}
\]

This is an **accounting framework for decision-making**, not an equation claiming every cost component can be measured precisely or independently. For instance, code review serves both mentoring (prevention) and bug-finding (appraisal); teams need a consistent rule to allocate or assign a primary category without double-counting.

Costs typically have two parts:

1. **Direct, easily observable:** engineer, tester, and ops hours; test infra; tooling costs; refunds; service outage duration.
2. **Indirect, hard to quantify:** lost trust, lower conversion, delayed new features, coordination overhead, disrupted work, and long-term brand impact.

Do not attach fabricated exact dollar figures to hard-to-measure parts without evidence. Record **estimated ranges**, assumptions, and confidence levels instead of creating false precision.

### Why Can Total Cost Decrease Even as Testing Budget Increases?

Investing more in reviews, tests, and stable environments may raise `C_prevention + C_appraisal` upfront while cutting `C_internal_failure + C_external_failure` by a larger amount. However, **more testing does not automatically save money**: redundant tests, unrealistic stubs, brittle UI tests, or noisy false alerts inflate costs while barely reducing risk.

The goal is not minimizing every individual line item. The goal is **reducing total expected loss** while satisfying quality requirements and mandatory constraints.

## 4. What Comprises Defect Detection Cost?

"Running a test case" is only one small step in detection. Detection costs typically include:

| Activity | Resources to Count | Notes |
|---|---|---|
| Requirement analysis & scoping | BA, PO, QA, developers; time clarifying rules and risks | Can be both prevention and appraisal; record per convention. |
| Test design | Identifying test conditions, test cases, oracles, boundary data, equivalence partitions | Must know right results before comparing. |
| Environment & data prep | Creating accounts, data, sandbox integration, permissions, seed/reset | Broken environments corrupt evidence. |
| Execution | Labor or CI compute, devices, infra, test services | Automated runs are not zero-cost. |
| Result analysis | Triaging test failures, separating product bugs from test bugs, flaky tests, configs | False positives waste the whole team's time. |
| Logging & reproduction | Bug reports, logs, screenshots, video, request IDs, repro steps | Missing repro info slows down fixing. |
| Suite maintenance | Updating assertions, data, API contracts, pruning obsolete tests | Recurring cost across the product lifecycle. |

Often overlooked costs:

- **False negative:** test passes despite a system defect due to weak assertions or data missing the trigger.
- **False positive:** test fails due to test/environment issues, sending developers down wrong debugging paths.
- **Flaky test:** identical inputs and build yield inconsistent outcomes due to timing, shared data, or infra dependencies.
- **Feedback latency:** slow suites force developers to context-switch, delay merging changes, or ignore warnings.

Test suite quality is never judged solely by **test count**. Check whether tests uncover meaningful risks, run at the right time, give trustworthy signals, and remain maintainable.

## 5. Defect Fixing Cost Goes Far Beyond Code-Editing Time

Once a defect is confirmed, fixing can traverse this chain:

~~~mermaid
flowchart TD
    A["Receive failure signal"] --> B["Reproduce and assess impact"]
    B --> C["Isolate root cause"]
    C --> D["Design and implement fix"]
    D --> E["Review, test fix, and regression"]
    E --> F["Integrate, deploy, monitor"]
    F --> G["Reconcile and handle aftermath if any"]
    G --> H["Retrospective, add prevention"]
~~~

Each step can consume effort from multiple roles: developer, tester, SRE, BA, PO, customer support, accounting/reconciliation, security, or legal depending on the incident. Examples:

- **Diagnosis:** Are logs available? Is repro data available? Does the defect depend on build version, config, timezone, concurrency, or historical data?
- **Fix and regression:** Could the fix break other promo rules? Must checkout and refunds be retested?
- **Release:** Is a hotfix, release freeze, approval, rollback, or off-hours deployment needed?
- **Data:** Must corrupted records be repaired, migrations run, accounts reconciled, or backups restored?
- **External:** Were customers affected? Must they be contacted, supported, compensated, or notified per applicable obligations?

Specifically, **fixing the code** and **remediating the incident that already occurred** are two separate tasks. A patch does not automatically refund customers or restore lost records.

### 5.1. Distinguishing Severity, Priority, and Cost

- **Severity:** how heavily the failure affects operations, data, safety, privacy, or UX.
- **Priority:** how urgently it should be addressed, weighing severity, likelihood, affected user count, release schedule, constraints, and workarounds.
- **Cost:** total resources required to find, fix, and handle impacts, plus opportunity cost.

These are not equivalent. A rare data-loss bug has high severity; a broken Buy button during an active campaign has very high priority; fixing a critical defect may take few coding hours while carrying huge external losses.

### 5.2. Why Is Late Discovery *Often* More Expensive?

A defect can propagate through layers: requirements → design → code → integration → testing → release → production use. While undetected, new components and decisions build atop wrong assumptions, causing:

1. **Expanded fix scope:** multiple modules, UIs, data schemas, or docs need changes.
2. **More affected versions:** patches must roll out across multiple branches or environments.
3. **Lower reproducibility:** complex production setups, hard-to-clone data, limited observability.
4. **Higher coordination overhead:** cross-team involvement, emergency processes, or customer handling.
5. **Accumulated consequences:** corrupted data, transactions, reports, and trust may already exist.

**There is no universal "production bugs cost 10x or 100x more" multiplier valid for every system.** Cost depends on defect type, trigger context, architecture, observability, release pipeline, and impact scope. A post-release typo can be cheap to fix; a logic flaw caught in review might still require major architecture rework. Using your own team's historical data and estimated ranges beats relying on a generic multiplier.

## 6. Prevention Cost: Investing to Reduce Mistakes at the Source

Prevention differs from merely "adding more tests." Tests aim to *detect* deviations; prevention goes further by making deviations less likely to arise.

| Common Error Source | Appropriate Prevention | Risk-Reduction Mechanism |
|---|---|---|
| Ambiguous requirements, missed boundaries | Example mapping, PO–Dev–QA three-amigos pre-dev sync, acceptance criteria with examples | Reduces misunderstanding of desired behavior. |
| State flows missing exception cases | Design reviews, state modeling, timeout/retry analysis, threat modeling when relevant | Catches missing or dangerous assumptions before coding. |
| Repetitive coding mistakes | Coding conventions, linting, type checking, static analysis, risk-focused code review | Cuts syntax, type, and common errors; spots deviations early. |
| Integrating components disagree on contracts | Explicit API contracts, contract testing, versioning, consistent sandboxes | Reduces mismatches when teams deploy independently. |
| Data and config drift across environments | Config-as-code where suitable, representative test data, migration reviews | Prevents environment-specific and edge-data failures. |
| Regressions after changes | Automated tests with strong assertions, fast pipelines, clear module boundaries | Does not stop every new defect but curbs recurring/escaped old ones. |
| Blind spots in operations | Observability, business-behavior alerts, canary/rollback | Shortens detection time and blast radius; this mitigates impact rather than purely preventing defects. |

For instance, promo rules should be clarified with a **decision table** before coding:

| Pre-Discount Subtotal | Code Valid | Uses Remaining | Expected Result |
|---:|---|---|---|
| 499,999 VND | Yes | Yes | Not applied because minimum order value is unmet. |
| 500,000 VND | Yes | Yes | Apply 10% discount if all other conditions hold. |
| 600,000 VND | No | Yes | Reject as expired; total unchanged. |
| 600,000 VND | Yes | No | Reject as usage limit reached; total unchanged. |
| 2,000,000 VND | Yes | Yes | Discount capped at 100,000 VND unless other caps apply. |

Writing the table helps business, developers, and testers align early on `>=`, the cap, expiration, and usage limits. Rows can turn into test cases, yet preventive value happens **as soon as the team aligns on understanding**.

## 7. Complete Example: One Defect, Three Discovery Points

**Illustrative assumptions**, currency in **million VND (M VND)**; numbers are not industry benchmarks. In practice, replace them with labor hours, unit rates, ops data, and organization-specific loss estimates.

Defect: an order of exactly 500,000 VND misses the 10% discount. The team compares three hypothetical scenarios for the same underlying flaw:

| Cost Item | A. Caught in Review | B. Caught in Pre-Release Test | C. Caught Post-Release |
|---|---:|---:|---:|
| Detection, repro, analysis | 0.4 | 1.5 | 3.0 |
| Code fix, review, regression | 0.6 | 2.5 | 4.0 |
| Release coordination & monitoring | 0.0 | 0.5 | 3.0 |
| Support, reconciliation, promo compensation | 0.0 | 0.0 | 10.0 |
| **Hypothetical Total** | **1.0** | **4.5** | **20.0** |

Interpretation:

- The table shows only the cost of **detecting and handling that specific defect per scenario**, excluding ongoing review/test budgets incurred even when no defect exists.
- Deployment and aftermath costs jump in C because customers were impacted; for a defect with zero practical impact, total C could be much lower.
- Never conclude "all production bugs cost 20x reviews" from this example. The **20:1** ratio stems solely from these illustrative numbers.
- Evaluating **extra investment** in prevention or testing must include investment costs across all runs (even when finding nothing) and true detection probability.

### 7.1. Quality Across Three Perspectives

- **User:** does not lose promotional benefits, receives understandable messages, and gets support if issues arise.
- **Business:** revenue, promo adjustment costs, campaign rules, affected order volume, and reconciliation remain controlled.
- **Development team:** time to isolate root causes, log quality, code coupling, regression tests, and time to ship fixes to production.

A metric counting only developer patch hours misses the costs borne by the other two groups.

## 8. Estimating Investment Decisions Using Risk and Expected Cost

Under imperfect information, use **expected loss** to compare options:

\[
E[L] = P(\text{loss-causing event}) \times E[\text{loss}\mid\text{event}]
\]

This is an estimation aid for discussion, **not a guaranteed prediction**. When multiple scenarios exist, compute probability and impact for each relevant scenario without double-counting consequences. Legal, safety, privacy, or mandatory obligations require separate review; never dismiss them solely because expected monetary value is low.

### 8.1. Simple Model for One Detection Control

Suppose:

- Probability a significant defect exists in an upcoming release change: **8%**.
- A new integration test's probability of catching that defect pre-release, **given it exists**: **70%**.
- If the defect escapes to production, estimated fix cost plus loss: **135 M VND**.
- If the test catches it early, pre-release handling cost: **4 M VND**.
- Cost to design, run, and initially maintain the test: **3 M VND** within this decision scope.

In this single-defect model, assuming figures include relevant costs and the test adds no other major overhead:

\[
\begin{aligned}
P(\text{early detection}) &= 0.08 \times 0.70 = 0.056\\
\text{Expected benefit before test cost}
 &= 0.056 \times (135 - 4)\\
 &= 7.336 \text{ M VND}\\
\text{Net expected benefit} &= 7.336 - 3 = 4.336 \text{ M VND}.
\end{aligned}
\]

Under **these assumptions**, adding the test yields positive expected benefit. If defect probability or detection effectiveness were much lower, the outcome could flip. This calculation also omits long-term reuse benefits across future releases; factoring that in requires adding ongoing maintenance costs and future release risks.

### 8.2. Break-Even Point to Stress-Test Assumptions

With:

- `p`: probability a defect of the examined type exists;
- `d`: probability the control catches the defect before impact, given it exists;
- `L_late`: cost if caught late;
- `L_early`: handling cost if caught early;
- `C_control`: cost of the control;

a simplified break-even condition is:

\[
p \times d \times (L_{late}-L_{early}) \geq C_{control}
\]

When `L_late > L_early`, the minimum defect probability to break even is:

\[
p_{\min}=\frac{C_{control}}{d(L_{late}-L_{early})}
\]

In the example above:

\[
p_{\min}=\frac{3}{0.70 \times (135-4)} \approx 3.27\%.
\]

The assumed **8%** exceeds **3.27%**, giving a positive net result. However, `p`, `d`, and impacts are usually rough estimates. Test **multiple scenarios**—optimistic, baseline, pessimistic—record data sources and uncertainty, and ask what happens if tests produce false alarms or miss defects.

### 8.3. Do Not Replace Safety Decisions with Monetary Models

Key limitations:

1. Very rare yet catastrophic outcomes are poorly estimated by averages.
2. Not every loss can be priced or ethically traded off for money.
3. Tests are not always independent; two similar tests may catch the exact same bugs.
4. Detection probability depends on data, environment, oracle quality, and execution skill.
5. Security, privacy, safety, and legal mandates may impose **non-negotiable baseline controls** regardless of break-even math.

Therefore, calculations serve to **make assumptions explicit and debate trade-offs**, never replacing quality policy, domain expertise, or authorized risk acceptance.

## 9. Choosing Among Prevention, Detection, and Impact Mitigation

Three distinct questions address the same risk:

| Question | Control Group | Promo Code Example |
|---|---|---|
| How do we **create fewer defects**? | Prevention | Clarify `>= 500000`, decision table, design review, centralize rule in one place. |
| How do we **find defects before users are hit**? | Detection / Appraisal | Unit tests at 499,999/500,000/500,001; integration tests with orders and promo data; review results. |
| If a defect still escapes, how do we **limit damage and recover fast**? | Mitigation / Recovery | Log promo decisions with tracking ID, alert on abnormal rejection spikes, feature flag, compensation and support playbook. |

A quality system needs **defense in depth**. Prevention does not guarantee zero defects; detection does not catch every case; good operations do not erase bugs, yet limit their harm.

### 9.1. Selecting Activities by Test Level

| Level / Activity | Typical Cost | Benefit for Defect Cost |
|---|---|---|
| Requirements, design, code reviews | Discussion, reading, review time | Catches discrepancies before dependent code grows; clarifies expected behavior. |
| Unit tests | Authoring and maintenance effort; fast runtime | Isolates small logic errors, gives early feedback; great for boundaries and pure rules. |
| Integration / contract tests | Needs sandbox, data, stubs, or real test services | Catches communication, format, state, and dependency bugs. |
| System / end-to-end tests | Larger environments, slower runs, sensitive to data/sync | Catches end-to-end journey breaks, yet harder to pinpoint root cause and maintain. |
| Acceptance / usability tests | Requires business/user participation and qualitative review | Catches products solving the wrong need even when code tests pass. |
| Performance, security, recovery tests | Requires specialized tools, infra, and expertise | Reduces high-impact failures often missed by functional tests. |
| Production monitoring & response | Telemetry, alerting, on-call, drills | Shortens detection and recovery time; feeds data back into future prevention. |

Choose **manual vs. automated testing** by check nature and lifecycle. Flows with clear oracles and repetition suit automation. Exploratory testing, evaluating error copy, new behaviors, or UX may need humans. Automation carries build and maintenance costs; it pays off only when run frequency, detection power, and stability are sufficient.

### 9.2. Illustrating a Test Case Catching a Boundary Defect

**TC-DISCOUNT-BOUNDARY-01 — Order exactly at threshold receives discount**

| Field | Content |
|---|---|
| Objective | Detect `>` vs. `>=` mismatch at minimum threshold. |
| Preconditions | GIAM10 valid; customer has uses left; order has no excluded items. |
| Data | Eligible subtotal before discount = 500,000 VND; 10% discount, cap 100,000 VND. |
| Execution | Create test order, enter GIAM10, confirm application, inspect total and displayed details. |
| Expected Result | Discount 50,000 VND; post-discount total = 450,000 VND, assuming no extra fees/taxes/rules in this example. |
| Evidence | UI/API results; expected math; test run ID; scrubbed logs. |
| Related Tests | 499,999 VND order ineligible; 500,001 VND eligible; expired/used code; upper discount cap. |

A test is trustworthy only when its **oracle** is confirmed from business rules, never copied from suspected buggy code. If the test designer shares the developer's threshold misunderstanding, tests pass while the product fails—making requirements review an essential preventive investment.

## 10. Investing by Risk, Not by Raw Bug Count

When resources are constrained, prioritize by **likelihood and impact**, plus mandatory constraints and uncertainty. A 1–3 discussion scale works well:

| Risk | Likelihood | Impact | Rough Score | Priority Activities |
|---|---:|---:|---:|---|
| Wrong collectible amount | 2 | 3 | 6 | Rule review; boundary, rounding, API tests; transaction reconciliation. |
| Customer exceeds code usage limit via race condition | 2 | 3 | 6 | Concurrency testing; DB/transaction constraints; monitor usage counts. |
| Confusing code-rejection message | 3 | 2 | 6 | Usability review, error-state tests, guidance copy. |
| Label spacing off on low-share device | 2 | 1 | 2 | Check UI across supported devices when appropriate. |
| Logs contain sensitive data | 1 | 3 | 3 | Security review and strip unnecessary fields, despite modest score. |

**Score = Likelihood × Impact** is a rough prioritization aid, not scientific probability. Equal scores may demand different interventions. Low-score risks may still be mandatory due to regulations, safety, or unacceptable consequences.

Decision workflow:

1. **Identify who or what can be harmed:** users, business, systems, data, ops team.
2. **Describe concrete failures:** what fails, trigger condition, blast radius, potential consequences.
3. **Assess current risk:** prior incident data, churn, dependencies, usage frequency, uncertainty.
4. **List candidate controls:** prevention, detection tests, monitoring/mitigation, support processes.
5. **Estimate cost and effectiveness:** authoring, running, maintaining, missed bugs, and coordination overhead.
6. **Select and document untested scope:** favor controls with strong signals, significant risk reduction, and practical feasibility.
7. **Re-measure post-release:** compare against actual incidents, false alarms, fix times, and update assumptions.

### Residual Risk After Controls

Having tests does not drop risk to zero. When a test catches 70% of defects in a class, defects may still lurk outside tested data domains, in flawed oracles, or only appear in production. Teams must record **residual risk**, uncovered environments, and production observability.

## 11. Measuring Cost and Effectiveness Without Distorting Behavior

A minimal defect-tracking table can capture:

| Data Field | Purpose |
|---|---|
| Failure type/impact; severity; affected component | Analyze cost by risk and origin. |
| Logged timestamp; discovery phase; build/environment | Separate pre- vs. post-release discovery; track detection lag. |
| Suspected injection phase (if evidenced) | Pinpoint prevention opportunities; never assume discovery phase equals injection phase. |
| Hours for investigation, fix, review, retest, deploy | Estimate direct engineering cost. |
| Support, reconciliation, downtime hours, compensation, affected user count | Estimate external cost; avoid storing sensitive personal data. |
| Root cause and preventive/control actions | Improve processes rather than merely closing tickets. |
| Evidence, assumptions, estimate confidence | Separate measured facts from judgment. |

Useful metrics:

- **Defect escape / leakage by scope:** defects discovered post-release, grouped by severity, feature, and timing. If computing `prod defects / (pre-release defects + prod defects)`, align on measurement window, counting rules, and severity; it does not reveal truly hidden remaining defects.
- **Mean time to detect (MTTD):** elapsed time from incident start to discovery, reliable only when start time is known.
- **Mean time to restore / recover (MTTR):** time to restore service per agreed operational definition; **differs** from permanent root-cause fix time.
- **Reopen rate:** fraction of bugs reopened, signaling fix or verification quality; inspect concrete causes.
- **Flaky test rate & CI duration:** reflects unstable detection cost and feedback delay.
- **Handling cost by defect category:** labor hours and external costs grouped meaningfully to prioritize improvements.
- **Risk coverage:** proportion of critical risks with appropriate controls and verification evidence; never equate with code coverage.

Never use **total bugs found**, **bugs found per tester**, or **100% code coverage** in isolation as productivity or quality targets. Good reviews reduce bugs appearing later; testing low-risk areas inflates coverage without lowering expected losses.

### Cautions When Reporting Costs

- Avoid **double-counting hours**: the same investigation hour could sit in both "debugging" and "incident handling" without clear rules.
- Convert hours consistently, stating whether overhead and infra costs are included.
- Distinguish **incurred costs** from **expected losses** or **hypothetical losses avoided by testing**.
- Avoid uncontrolled before/after comparisons claiming tests alone changed costs; product size, features, traffic, teams, and logging criteria also shift.
- Lost revenue or reputation costs require estimation methods; when evidence is thin, report qualitatively with uncertainty bounds.

## 12. From Bug Report to Cost-Saving Action

Clear bug reports cut back-and-forth and reproduction time:

~~~text
ID: DISCOUNT-142
Title: GIAM10 does not apply to orders with eligible subtotal of exactly 500,000 VND
Environment: Staging, build 2.4.0-rc3, timestamp/spec noted
Preconditions: Valid code, customer uses remaining, eligible order
Steps to reproduce:
  1. Create test order with eligible subtotal = 500,000 VND
  2. Enter code GIAM10
  3. Confirm application
Actual: System displays "Order value does not meet minimum"
Expected: Accept code, deduct 50,000 VND per approved rule
Evidence: Request ID, scrubbed payload, screenshot
Impact: Blocks discount at boundary; check affected scope
Additional info: 499,999 VND rejected properly; 500,001 VND accepted
~~~

From this report, developers immediately suspect the comparison operator, verify the business contract, add boundary tests, and fix the code. After closing the bug, the team asks why the boundary missed acceptance criteria or tests, updating checklists **reusable across similar changes**.

A helpful resolution loop:

1. **Record thoroughly** failure details and evidence; protect user data.
2. **Assess impact and priority** by current risk, not who filed it.
3. **Reproduce, find root cause**, and confirm scope of related defects.
4. **Fix and verify** with tests for the bug and related paths.
5. **Deploy, monitor**, and remediate remaining data/aftermath.
6. **Improve prevention** if the cause is systemic; verify whether the new safeguard helps.

Good RCA (root cause analysis) looks for gaps in requirements, tooling, environments, or processes to improve the system—never turning investigations into personal blame.

## 13. Common Misconceptions

| Wrong Statement | More Accurate Understanding |
|---|---|
| "Finding more bugs proves better tests." | Consider risk types caught, test quality, change churn, and escaped production defects. |
| "Production bugs always cost 10x more." | No universal multiplier exists; analyze defect class, blast radius, and actual data. |
| "Bug fix cost equals developer patch hours." | Include diagnosis, verification, release, coordination, reconciliation, and external aftermath where applicable. |
| "Invest only in prevention, skip testing." | Prevention never eliminates all mistakes; behavior under key conditions still needs evidence. |
| "More automation always lowers test cost." | Automation brings authoring, execution, flakiness, and maintenance costs; select stable, repeatable checks. |
| "High code coverage is enough." | Coverage only tracks executed code per tool rules; it never proves oracles, business flows, perf, or risk verification. |
| "Fixing the bug ends the incident." | Data repair, user support, reconciliation, RCA, and recurrence monitoring may still remain. |
| "Low-score risks can be ignored." | Unacceptable impacts or mandatory obligations may require controls despite low probability. |
| "High prevention cost is wasteful." | Judge by total cost and risk reduced, not a single budget line item. |

## 14. Practice Exercise: Choosing Investments for a Release

### Context

The team is preparing to release an online appointment booking feature. Three potential issues are discussed:

- **A – Double booking:** two nearly concurrent requests might reserve the same slot, impacting users and operations.
- **B – Confusing error message:** when a slot fills up, the UI shows only "Error 409."
- **C – Secondary label alignment off:** appears on a rarely used screen size.

The team has **6 extra hours** for quality work before release. **Hypothetical** options:

| Measure | Estimated Cost | Primary Prevention / Detection |
|---|---:|---|
| Review transaction & concurrency design | 2 hours | A – lowers risk of double-booking design flaw. |
| Create integration test for two concurrent booking requests | 3 hours | A – detects failure under contention. |
| Review error copy and run task test with representative users | 2 hours | B – verifies understandable messaging and recovery path. |
| Inspect secondary label across extended device matrix | 1 hour | C – catches visual glitch. |

**Tasks:**

1. Classify each measure as prevention, appraisal/detection, or hybrid.
2. Pick a plan within 6 hours. Justify via risks and desired evidence, not just test counts.
3. For A, design at least two test scenarios stating preconditions, data, and expected results.
4. If A escapes to production, list at least four direct/indirect costs to consider.
5. Describe one scenario that would change your priority and how to verify that assumption.

### Reference Answer

**Sample plan:** Pick A's design review (**2 hours**), A's integration test (**3 hours**), and a **1-hour** smoke/heuristic check on B's error copy if the team can scope down a meaningful check. If **forced** to pick strictly intact rows from the table, options include review A (**2h**) + review B (**2h**) + check C (**1h**) = **5 hours**, or integration test A (**3h**) + review B (**2h**) + check C (**1h**) = **6 hours**; neither includes both review and integration test for A. A strong option is **review A (2h) + integration A (3h) = 5 hours**, saving 1 hour to gather extra evidence on B if creating a smaller activity is permitted; real decisions weigh severity and user insights. No single answer exists without knowing probabilities, impacts, and control reliability.

**Two test cases for A:**

- **A1 – Two users book a slot with 1 capacity left:** Prepare a test slot with 1 opening; send two valid requests nearly concurrently from two valid accounts; expect **at most one booking confirmed**, clear status for the other, and no two conflicting confirmation records.
- **A2 – Retry on delayed response:** Prepare a request with an ID per API contract; simulate lost response and retry; expect no duplicate appointments for the same intent and a traceable final state.

**Costs if A escapes to production:** user support, rescheduling coordination, ops staff hours, possible compensation, code fix/regression/hotfix, lost trust or booking opportunities. Do not automatically assume every cost item occurs; verify against actual impact evidence.

**Assumption shifting priority:** if "Error 409" leaves users unsure whether booking succeeded and prompts repeated clicks, B actively amplifies risk A. Combine UX copy review with retry testing and clear order/slot status communication rather than dismissing B as "just wording."

## 15. Pre-Testing Preparation Checklist for a Feature

Before deciding how to allocate effort, ask:

- [ ] Do we understand **users**, **business rules**, and **technical/operational limits**?
- [ ] Have we identified highest-impact failures, trigger conditions, and affected parties?
- [ ] Have we separated **prevention**, **detection**, and **impact mitigation** activities?
- [ ] Are there tests for happy paths, boundary conditions, exceptions, and critical risks?
- [ ] Are expected results confirmed independently from requirements/business rules, not copied from code?
- [ ] Are data, sandboxes, environments, access rights, and test-data cleanup suitable?
- [ ] Did we account for test authoring **and** ongoing maintenance/execution costs?
- [ ] Do we know how to capture evidence, separate test bugs from product defects, and file clear bug reports?
- [ ] Do we have ways to monitor, respond, and recover if bugs escape to production?
- [ ] Are residual risks, cost assumptions, and risk acceptors documented?

### Self-Check Questions

1. How does defect detection cost differ from fixing cost and prevention cost? Give an example of a hybrid activity.
2. Why can the exact same buggy line of code cost more post-release than pre-release? Is that always true?
3. Why can an automated suite with many tests and a high pass rate still deliver low value?
4. In the break-even formula `p × d × (L_late - L_early) ≥ C_control`, what is each term? Which assumption is easiest to get wrong in systems you know?
5. When a risk score looks low yet impact touches sensitive data, how should you decide?
6. Name three metrics/pieces of evidence showing whether a process improvement genuinely lowered defect costs.

**Answer Guide:** (1) Detection finds issues, fixing removes causes and handles aftermath, prevention lowers defect creation; a regression test both detects now and prevents recurrence. (2) Dependencies, investigation, deployment, data, and customers; no fixed multiplier exists. (3) Tests may have wrong oracles, duplicates, risk blind spots, or frequent flakiness. (4) Defect existence probability, control detection probability, late/early costs, and control cost; probabilities and impacts all need verification. (5) Weigh security/regulatory obligations, uncertainty, and mandatory controls rather than relying only on multiplied scores. (6) E.g., count/severity of escaped prod defects for comparable scope, recovery time, defect handling cost, and test stability; cross-check against traffic and scale shifts.

---

**Takeaway:** Quality costs money, yet **poor quality costs money too**. Prevention lowers defect creation, testing uncovers failures or deviations before harm, fixing removes causes, and monitoring/response limits damage when incidents still occur. Sound decisions weigh **total cost, risk level, verifiable evidence, and real needs**, rather than simply counting bugs or tests.
