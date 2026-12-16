# Residual Risk After Testing and Communicating Uncertainty

> **Chapter:** Quality and Risk  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — software testing fundamentals, from distinguishing error, defect, and failure to verification, validation, test case design, test data and environments, manual/automated testing, defect management, and risk-based coverage.

## 1. Why Talk About Risk Even After Testing?

A team is preparing to release an **inventory reservation at checkout** feature on an e-commerce platform. The automated test suite shows "green"; 34 test cases passed, 4 failed, 2 are blocked, and 8 have not run. However, the scenario where multiple customers simultaneously order a product with only one item left in stock has not been tested at realistic load.

The release manager asks: **"Is the system safe enough to ship?"**

Testers should not answer "100% safe" or merely recite the pass rate. Instead, state clearly:

- Which important behaviors were tested and what the evidence shows?
- Which defects remain open, what consequences could occur, and how well do mitigations work?
- Which scenarios remain **untested**, were tested under conditions differing from production, or yielded unreliable results?
- Which risks still exist **after applied measures**, and who holds authority to accept them?
- Should the next decision be fix and retest, run additional checks, limited rollout, or defer release?

Testing provides evidence to **reduce uncertainty** about quality—it can never mathematically prove a system is completely bug-free. Remaining risk must be identified, articulated, and managed openly.

### Learning Objectives

After this lesson, learners can:

1. Explain **inherent risk**, **residual risk**, and the true role of testing in risk control.
2. Distinguish **observed risk**, **plausible risk**, **missing evidence**, and **conclusion confidence**.
3. Analyze risks by consequence, likelihood/exposure, controls, and evidence quality.
4. Recognize limits of test pass rates, coverage percentages, test-environment results, and probability estimates.
5. Write a concise, traceable risk report clear enough to support release decisions.
6. Propose next actions aligned with risk levels, post-release monitoring, and clear risk-acceptance ownership.

## 2. From Hazard to Residual Risk

### 2.1. Distinguishing Core Concepts

**Risk** is the possibility of an adverse event or condition occurring, accompanied by its consequences if it happens. In software development, risk can involve wrong functionality, data loss, data leaks, service outages, poor UX, or unmet business obligations.

| Term | Meaning | Inventory Reservation Example |
|---|---|---|
| **Hazard / risk scenario** | What could go wrong and lead to harm. | Two concurrent order requests both succeed when only one item remains. |
| **Impact** | Damage if the event occurs. | Overselling inventory, order cancellations, refunds, reputational loss. |
| **Likelihood / exposure** | Conditions and frequency under which users or the system encounter that scenario. | Multiple shoppers buy simultaneously when stock is nearly depleted. |
| **Inherent risk** | Risk level before considering specific control measures. | Race conditions updating inventory under parallel requests. |
| **Control** | Mechanism lowering likelihood, blast radius, or impact of an incident. | Atomic transactions, record version checks, order limits, alerts, and compensation. |
| **Residual risk** | Risk remaining after controls **have been applied and proven effective**. | Remaining risk under traffic spikes, external warehouse integration, or disconnect recovery. |
| **Risk acceptance** | Accountable decision that residual risk sits within tolerable limits, with documented conditions. | Product owner approves 5% rollout after confirming controls and monitoring. |

**Never equate "no bugs found" with "zero risk."** Test results only support evaluation within tested conditions.

### 2.2. How Does Testing Reduce Risk?

Testing activities can:

1. **Detect failures:** observe system execution diverging from expected behavior, providing grounds to investigate defects.
2. **Prevent issues from reaching production via feedback:** the team fixes defects, retests, and runs regression checks.
3. **Verify control effectiveness:** confirm transaction locks, authorization, retries, rollbacks, or alerts work as designed.
4. **Shrink unknown areas:** test states, inputs, integrations, and operating conditions representing major hazards.
5. **Clarify evidence limits:** point out untested spots, blocked tests, differences from production, or low confidence.

**Running tests alone does not fix defects.** Risk decreases through actual changes, controls, and actions taken; tests confirm how effective they are. A failing test both flags a notable risk and gives the team a chance to eliminate its cause before release.

### 2.3. Product Risk vs. Process / Project Risk

| Group | Question | Example |
|---|---|---|
| **Product risk** | If software misbehaves, what harm do users and the system suffer? | Faulty reservation causes overselling inventory. |
| **Project / process risk** | What blocks building and verifying a product that meets requirements? | Unready integration environment, missing test data, compressed test schedule. |

Process risk can make **product risk harder to evaluate**. For instance, a broken test environment does not prove the reservation feature has a defect, yet deprives the team of evidence needed to lower uncertainty around that risk.

## 3. What Does "Uncertainty" Mean in Testing?

**Uncertainty** is the degree to which system behavior, likelihood, and consequences of an event remain unknown or unconfirmed. Risk and uncertainty relate yet differ: risk addresses adverse scenarios and impact; uncertainty describes the limits of our knowledge about them.

### 3.1. Two Common Sources of Uncertainty

- **Lack of knowledge / evidence (epistemic uncertainty):** timeouts untested, missing logs, unrepresentative data, unclear failure root cause. Can be reduced by measuring, analyzing, experimenting, and gathering targeted evidence.
- **Inherent operational variability (aleatory variability):** traffic patterns, callback arrival timing, network latency, or duplicate events vary in live usage. Can be studied via distributions, tested across diverse conditions, and mitigated with fault-tolerant design; variability cannot be eliminated completely just by running more tests.

No need to attach academic labels to every issue. What matters is knowing **where more information can be gathered to understand better** and **where resilient mechanisms must be built and maintained to tolerate variability**.

### 3.2. Four Evidence States That Must Not Be Equated

| Status | What Can Be Concluded | What Cannot Be Concluded |
|---|---|---|
| **Pass:** executed, behavior meets criteria | Test case passed in recorded build, data, and environment. | Every input and config works; zero defects remain. |
| **Fail:** executed, behavior deviates | An observable failure occurred; evaluate impact and investigate cause. | All users hit the bug; root cause is already certain. |
| **Blocked:** could not finish due to impediment | Missing evidence from this test case; record cause and impact on confidence. | System passes or fails. |
| **Not run / out of scope:** unexecuted or excluded | No direct evidence for this scenario in this cycle. | Risk is low or scenario never occurs. |

In particular, **blocked does not imply an implicit pass**, nor does it automatically mean a defect exists. For high-impact scenarios, missing evidence may warrant delaying decisions or narrowing release scope.

### 3.3. Sources Creating Evidence Gaps

A "green" result can still leave uncertainty due to:

- **Scope:** missing tests for rare state transitions, permissions, concurrency, rollbacks, or data recovery.
- **Test design techniques:** testing only happy paths, missing boundary values, equivalence partitions, or decision tables.
- **Data:** tiny, clean datasets lacking history, duplicate transactions, or realistic distributions.
- **Environment:** sandboxes skipping partner limits, staging with less capacity or differing production configs.
- **Tooling and execution:** weak assertions, *flaky* automated tests, skipped cases, insufficient log detail.
- **Timing and version:** tested on an older build prior to config, library, or logic changes.
- **New risks:** fixing one defect may alter other flows; corresponding retesting and regression are required.
- **Stochastic timing:** concurrency race failures may not surface within a finite number of runs.

These gaps are **information to report**, not things to hide so reports look prettier.

## 4. Evaluating Residual Risk by Scenario and Evidence

### 4.1. Write Risks as Cause–Event–Consequence Chains

Avoid vague labels like "database risk" or "performance risk." Instead, use:

> **Under** [context/trigger], **if** [failure or unwanted condition], **then** [impact on users/system/business].

Example:

> During a flash sale, if two reservation requests execute concurrently while stock checking and deduction are non-atomic, the system may confirm both orders despite only one item remaining, causing overselling and mandatory order cancellations.

Scenario-based wording helps testers pick the right tests, engineers design controls, and decision-makers grasp consequences.

### 4.2. Recording Risks Across Assessment Dimensions

Each scenario should capture:

| Assessment Dimension | Questions to Answer |
|---|---|
| **Impact / severity** | Who is affected? Money loss, data loss, data leak, outage, breached SLAs? Recoverable? |
| **Likelihood / exposure** | Are trigger conditions common? Are real frequencies or traffic loads measured? |
| **Existing controls** | What preventive, detective, mitigating, and recovery mechanisms exist? Actually deployed? |
| **Evidence of effectiveness** | Which test cases, logs, metrics, builds, and environments prove the control works? |
| **Evidence limits** | Any failed/blocked/not-run tests? Do test conditions match production? |
| **Residual risk** | After verified controls, what can still happen, with what impact and exposure? |
| **Assessment confidence** | How direct, representative, and fresh is the evidence; what could change the conclusion? |
| **Actions and owner** | What to fix, test, or monitor; who decides and when to re-evaluate? |

**Impact and confidence are independent dimensions.** A risk can carry huge impact yet low confidence because it could not be tested; a clearly reproducible failure can be assessed with high confidence even when live production frequency remains unknown.

### 4.3. Using Appropriate Rating Scales, Avoiding False Precision

**High / Medium / Low** works well for prioritizing discussions when statistical data is scarce. Align criteria beforehand:

| Impact Level | Illustrative Convention Examples |
|---|---|
| **High** | Critical data loss, wrong charges, personal data leak, loss of core business availability. |
| **Medium** | User cohort experiences disruption with workarounds; core workflows noticeably slow. |
| **Low** | Minor presentation glitch, slight impact, easy workaround, core transactions unaffected. |

| Exposure Level | Illustrative Convention Examples |
|---|---|
| **High** | Scenario sits on frequently used flows or hits many customers. |
| **Medium** | Surfaces only when several relatively uncommon conditions converge. |
| **Low** | Possible only in rare configs, clearly controlled with operational evidence. |
| **Unknown** | Insufficient data, testing, or metrics to classify responsibly. |

Some teams use a **risk matrix** combining impact and likelihood to rank priorities. It is a coordination and communication tool, **not an exact probability formula**. Specifically, never turn "High = 3, Medium = 2" into a product of 6 and call it a "60% probability."

When reliable probability data and quantifiable harm exist, estimate expected loss via:

\[
\text{Expected Loss} = P(\text{incident in assessment period}) \times \text{Loss if incident occurs}
\]

**Calculation illustration only:** if evidence supports a 2% incident probability per period with 100M VND harm, expected loss is 2M VND/period. This calculation never replaces evaluating extreme losses, legal obligations, reputational damage, or unquantifiable risks. Without evidence for that 2% figure, do not invent probabilities from intuition.

### 4.4. Residual Risk Is Not Just an Open Bug List

At least four sources must be examined together:

1. **Known unaddressed defects:** e.g., tests observed two orders reserving the same single item.
2. **Controls present yet insufficiently effective:** e.g., bounded retries still emit duplicate records under heavy load.
3. **Evidence gaps:** e.g., disconnect recovery tests are blocked, or authorization lacks integration-level tests.
4. **Real-world limits and dynamics:** e.g., unusually slow warehouse partner, shifting traffic, different builds, or unexpected user actions.

One hazard may span multiple groups. When analyzing defects, recall the basics: **error** is a human mistake, **defect/fault** is an artifact flaw, and **failure** is runtime misbehavior. Never infer root cause immediately from a single observed failure. Residual risk is described at the level of **events and consequences still plausible after controls**, not solely bug IDs.

## 5. Confidence in Conclusions: How Strong Is the Evidence?

### 5.1. A Pragmatic Evaluation Rubric

To avoid statistically baseless claims like "95% confidence," pair qualitative labels with explanations:

| Conclusion Confidence | Evidence Quality Examples | Phrasing |
|---|---|---|
| **High** | Clear test oracle; reproducible outcomes; matching build and config; representative data; multiple independent checks agree. | "Verified case X on build Y, env Z; results consistent across recorded runs." |
| **Medium** | Appropriate tests and logs exist, yet noticeable gaps remain in data, load, or partner systems. | "Current evidence supports the conclusion in staging; limits at production load remain unconfirmed." |
| **Low** | Tests unrun/blocked, weak assertions, conflicting results, or untrusted data sources. | "Insufficient evidence to conclude; must check A, B before rating risk." |

This is a **team communication convention**, not a universal statistical standard. Saying "high confidence" requires stating **confident about which claim**. You may be highly confident a failure happens on staging while remaining uncertain about its production frequency or damage.

### 5.2. Separating Three Levels of Claims

| Level | Example | Appropriate Interpretation |
|---|---|---|
| **Direct observation** | "On build `rc-7`, two parallel requests both received success reservation status when stock equaled 1." | A failure observed under specific conditions. |
| **Supported inference** | "Current design risks overselling inventory under concurrent contention." | Risk conclusion grounded in failure and mechanism analysis; scope requires verification. |
| **Hypothesis / unknown** | "At 5,000 orders/minute, oversell rate may climb." | Lacks measurements to confirm frequency or magnitude; propose load tests or monitoring. |

Prefer phrasing such as **"observed," "verified," "current evidence supports," "insufficient data," "needs further checking."** Avoid absolutes like "definitely bug-free," "completely safe," or "all cases tested."

### 5.3. Minimum Information for Traceable Conclusions

Every key statement in a report should trace to:

- **Requirements and expected criteria:** requirement IDs, business rules, quality attributes.
- **Test cases and outcomes:** test IDs, steps, expected/actual, pass/fail/blocked/not run.
- **Version:** build or commit, feature flags, involved components.
- **Environment and data:** staging/sandbox, resource configs, real/mock integrations, input datasets.
- **Artifacts:** logs, transaction/request IDs, relevant images or videos, traces, measurements, timestamps.
- **Scope and applicability:** user cohorts, load, browsers, rollout regions, and limits.
- **Defects and actions:** defect IDs, fix status, retest/regression outcomes, owners.

Ensure shared logs and data are **anonymized/redacted**. Evidence must never expose credentials, tokens, personal data, or real payment details.

## 6. Running Example: Pre-Release Report for Inventory Reservation

Assume the team prepares to release `inventory-reservation rc-7`, tested on staging with a database and simulated warehouse service. These are **hypothetical teaching figures**, not measurements from a live product.

### 6.1. Summary Results

| Metric | Hypothetical Figure | Accurate Reading |
|---|---:|---|
| Planned test cases | **48** | Set of cases planned for this test cycle. |
| Pass | **34** | Outcomes satisfied test criteria. |
| Fail | **4** | Incorrect behavior observed; inspect each failure and impact. |
| Blocked | **2** | Could not complete due to blockers. |
| Not run | **8** | Unexecuted as of report time. |
| Execution completed (pass + fail) | **38/48 = 79.2%** | Reflects only execution progress with verdicts, not full-system coverage. |
| Pass rate on completed tests | **34/38 = 89.5%** | Denominator defined as pass + fail, excluding blocked/not run. |

If test management tools use different counting rules, **state the denominator explicitly**. Never claim "89.5% quality" because pass rates do not directly represent product safety or quality.

The team separately tracks **12 high-priority scenarios**: 8 pass, 2 fail, 1 blocked, and 1 not run. The pass count is 8/12, yet far more crucial are **the impact of the two failing scenarios, what blocked/not-run cases affect, and whether controls were verified**.

### 6.2. Compact Residual Risk Register

| ID, Scenario, and Impact | Existing Evidence | Limits / Uncertainties | Assessment and Actions |
|---|---|---|---|
| **R-01:** Reservation race confirms two orders for one item; causes cancellations and refunds. | `RES-11` failed and reproduced twice on staging `rc-7`; logs confirm both requests got success. | Production frequency unmeasured; technical root cause under investigation. | **High impact; high residual risk; high confidence failure exists under tested conditions.** Fix atomic update, retest, and regress. |
| **R-02:** External warehouse disconnect leaves order status unclear; customer retries cause duplicates. | `RES-18` blocked because sandbox cannot simulate connection drops. | Unknown whether system self-recovers or prevents duplicates properly. | **Potentially high impact; likelihood/exposure unknown; low confidence.** Build controlled network fault injection, test, and verify recovery. |
| **R-03:** UI displays wrong remaining stock count on one browser. | `UI-09` failed on a supported browser, with screenshots and repro steps. | Affected user count unknown; underlying DB inventory remained accurate in test. | **Medium impact under current assumptions; high confidence in observed failure.** Fix UI and evaluate UX impact. |
| **R-04:** Order confirmation latency spikes during flash sales. | Load tests met p95 target on staging at 200 orders/min. | Untested at expected 1,000 orders/min; production infra differs. | **High-load risk inconclusive; medium confidence at tested load, low when extrapolating.** Run representative load test, assess limits, and monitor. |
| **R-05:** Unauthorized user accesses another customer's reservation history. | Unit tests for authorization passed. | Integration tests with real tokens, caches, and APIs not yet run. | **High potential impact; E2E authorization control lacks evidence.** Prioritize unauthorized access tests before release. |

In this table, **"unknown" is a valid assessment outcome**. Never force every row into "low/medium/high" when data is lacking. Risks with high potential impact and weak evidence usually merit priority investigation, control, or isolation.

### 6.3. Sample Test Case Generating Evidence for Risk R-01

```gherkin
Feature: Prevent reserving beyond available inventory

  Scenario: Two customers order the last item simultaneously
    Given product SKU-001 has available stock of 1
    And customer A and customer B have separate shopping sessions
    When both customers request reserving 1 unit nearly concurrently
    Then at most one request is confirmed as reserved successfully
    And available stock quantity is non-negative
    And total successfully reserved quantity does not exceed 1
    And the failed request returns a status letting the customer understand the result
```

For trustworthy conclusions, inspect both **API responses** and **reconcilable storage state**. A "success" response does not prove inventory is accurate; a single DB query might also miss interactions with an external warehouse. Log timestamps, both request IDs, transaction IDs, before/after quantities, and build version. For concurrency bugs, run multiple iterations under controlled conditions alongside code/mechanism analysis; seeing zero failures across a handful of runs is **insufficient** to declare the risk gone.

### 6.4. Reassessing After a Fix

Suppose the team fixes `R-01` using a conditional inventory update inside a transaction. Verification must distinguish:

1. **Retest:** rerun `RES-11` to confirm the failure is resolved under the original repro conditions.
2. **Regression testing:** check related flows such as multi-item orders, reservation cancellation, expiration, failed payments, retries, and DB errors.
3. **Control effectiveness check:** confirm DB never oversells, error messages are accurate, and no stuck transactions or recovery failures occur.
4. **Update limits:** if tested at only 10 concurrent threads on staging, note the lack of evidence at higher production load.
5. **Update risk register:** adjust residual risk and confidence **based on new evidence**; never auto-drop to "no risk" simply because a ticket moved to Done.

## 7. Communicating Uncertainty So Readers Can Act

### 7.1. A Good Statement Has Five Parts

> **[Finding]** regarding **[risk/scenario]**, based on **[evidence + conditions]**; **[limits or unknowns]**; therefore **[next action or decision condition]**.

Vague example:

> "The reservation feature is basically stable, just a few minor risks left."

Verifiable example:

> "Single-order flows on `rc-7` passed 12/12 executed functional tests in staging. However, `RES-11` reproduced a failure when two shoppers reserve the last item concurrently; the high-load environment does not yet represent production. Recommend holding broad rollout until the concurrency issue is fixed, retested, and agreed load tests complete."

The first clause states **what was tested and observed**; the second highlights **issues/limits**; the final clause gives **actionable conditions**. Reports should follow this structure even when news is generally positive.

### 7.2. Presenting Two Dimensions: Risk Level and Confidence

| Residual Risk | Confidence | Appropriate Action / Message |
|---|---|---|
| High | High | Strong evidence of danger; prioritize control or defer affected scope. |
| High or potentially high | Low | Insufficient info; test further, limit exposure, or block high-danger release. |
| Low per current evidence | High | Can consider accepting within agreed thresholds, maintain monitoring, document scope. |
| Low per rough estimate | Low | Do not treat as "safe"; verify assumptions, impact, and limits before approval. |

Never paint **low risk** and **lack of information** the same "green" color. Dashboards can add a separate `Evidence confidence` or `Open uncertainty` column so readers are never misled.

### 7.3. Explicitly Stating What Remains Unverified

A thorough report paragraph might read:

> "Tested reservation flow at 200 orders/min for 20 minutes on staging; p95 latency met the set target. **No data exists** at 1,000 orders/min, nor when the partner warehouse disconnects; thus performance and recovery targets under those conditions remain unconfirmed. Prioritize corresponding load tests and fault injection before rolling out to all customers."

Distinguish **coverage blind spots** from **observed incidents**. A blind spot does not prove a failure exists, yet lowers confidence. Conversely, an observed failure must be reported even when production probability is unknown.

### 7.4. Recording Conditions and Validity Scope of Conclusions

Conclusions should specify:

- **Version and timestamp:** build/commit, cut-off date/time, subsequent changes.
- **Environment:** staging/production-like, real vs. simulated services, configs, load, and data.
- **Scope:** modules, journeys, user segments, markets/browsers tested.
- **Applicability conditions:** feature flags on/off, rollout caps, maintenance windows, external dependencies.
- **Triggers invalidating conclusions:** code edits, config changes, infra shifts, library upgrades, load growth, API contract updates.

Old evidence does not expire solely because time passes, yet **its validity must be re-evaluated** whenever conditions or the system change.

## 8. From Residual Risk to Release Decisions

### 8.1. Setting Criteria Before Looking at Results

A **release gate** is a condition agreed upfront by accountable parties, for example:

- No unresolved failures in flows capable of losing money or critical data, unless a verified alternative control and specific risk sign-off exist.
- High-risk scenarios in release scope have sufficiently reliable test evidence; blocked/not-run cases are reviewed individually.
- Applicable smoke, regression, integration, security, or load checks meet criteria defined for the release candidate build.
- Monitoring, incident response, kill-switch/rollback, and data-recovery plans exist where applicable.

These are **example criteria**, not a rigid template for every organization. Thresholds depend on domain, user impact, contracts, regulations, and organizational risk appetite. Testers supply evaluations and evidence; authorized owners make risk acceptance decisions.

### 8.2. Risk Handling Options

| Option | When Appropriate | What Must Be Proven |
|---|---|---|
| **Avoid or defer** | Feature carries severe uncontrolled risk exceeding acceptable thresholds. | Exactly which part is withheld and conditions to reconsider. |
| **Mitigate** | Possible to fix defects, strengthen controls, add tests, or monitor. | Changes deployed, retest/regression, and control effectiveness evidence. |
| **Limited release** | Risky users/features/flows can be isolated. | Feature flags or caps tested, observability active, kill switch verified. |
| **Documented acceptance** | Residual risk sits within agreed thresholds with justification and owner. | Scenario, consequences, assumptions, owner, and review date recorded. |
| **Share / partially transfer** | Contracts, insurance, partners, or ops mechanisms help handle aftermath. | Clear responsibility boundaries; product team obligations and live risks still tracked. |

**Rollback cannot undo every consequence**: created orders, captured charges, or leaked data may still require reconciliation, repair, or dedicated remediation. Never label an untested rollback button as "completely eliminating risk."

### 8.3. Risk-Based Decision Flowchart

```mermaid
flowchart TD
    A["Gather requirements, risks, and release gates"] --> B["Aggregate evidence by build and environment"]
    B --> C["Assess impact, exposure, controls, and limits"]
    C --> D{"Sufficient evidence for critical risks?"}
    D -->|No| E["Add tests/metrics or narrow rollout scope"]
    E --> B
    D -->|Yes| F{"Residual risk within threshold?"}
    F -->|No| G["Fix, add controls, or defer release"]
    G --> B
    F -->|Yes| H["Present recommendation and record approval"]
    H --> I["Release within approved scope"]
    I --> J["Monitor indicators, respond, and re-evaluate"]
```

Note: the "Sufficient evidence" branch does not mean "every test passed." It means stakeholders understand the **state and limits** of evidence needed for a decision; remaining risks may still be addressed via suitable controls or conditional acceptance.

### 8.4. Example Conclusion from Section 6's Report

With `R-01` reproducing overselling and `R-02` untested due to being blocked, the sound recommendation is to **hold launching inventory reservation to all users**. Fix concurrency contention, retest, and regress; add disconnect tests, integration authorization tests, and representative load checks. Consider limited rollout only if isolation controls are verified and an authorized owner signs off in writing on the remaining risk.

Recommendations must include **re-evaluation criteria** rather than ending at "do not release." Example: "Re-evaluate after `RES-11` passes on a new build, disconnect-recovery tests complete, and no stock discrepancies appear across agreed concurrency runs."

## 9. One-Page Template for Risk and Uncertainty Reporting

Use this outline in release readiness meetings:

```text
RESIDUAL RISK / RELEASE READINESS REPORT
Feature & scope: [ ... ]
Build / config / environment: [ ... ]
Evidence cutoff timestamp: [ ... ]
Author / approver: [ ... ]

1. DECISION QUESTION & RELEASE GATES
   [Release to whom, at what scope, which gates must pass?]

2. AVAILABLE EVIDENCE
   [Test IDs, outcomes, risk coverage, metrics, log links]
   [Which build, load, data, and environment do results apply to?]

3. PRIORITIZED RESIDUAL RISKS
   [Risk ID] [Event -> consequence] [Controls with proven effectiveness]
   [Impact / exposure / confidence level]

4. UNKNOWNS / EVIDENCE LIMITS
   [Failed, blocked, not run, mocks, prod gaps, missing data]
   [Which scenarios could change the conclusion?]

5. RECOMMENDATION & OPTIONS
   [Release / defer / limit]
   [Prerequisites, owners, re-evaluation milestone]

6. POST-RELEASE MONITORING & RESPONSE
   [Alert signals, trigger thresholds, on-call owner, response playbook]

7. RISK ACCEPTANCE
   [Decision-maker, accepted assumptions, next review date]
```

### 9.1. Sample Summary Paragraph

> "On `rc-7`, 38/48 tests completed execution and 34/38 passed. Two tests are blocked and eight have not run. Test `RES-11` showed two concurrent reservation requests can both succeed when only one item remains; this poses a high business risk. Production-load likelihood is unmeasured; disconnect-recovery testing also lacks evidence. We recommend holding full launch, fixing and retesting concurrency contention, completing fault-injection and load tests, and re-evaluating on the target release build."

This paragraph delivers **numbers, observed failures, unknowns, and concrete actions**. It never merges "blocked" into passes, declares a quality percentage, or turns subjective guesses into probabilities.

### 9.2. Every Risk Needs a Follow-Up Question

| Unknown Area | Actionable Question |
|---|---|
| Unknown failure likelihood at higher load | Which ops telemetry or load test is needed to estimate better? |
| Test blocked by sandbox | Can faults be simulated via fault injection or an appropriate integration environment? |
| Passes from an older build | Which changes require rerunning tests on the new build? |
| Control exists yet unmeasured | Which test case directly proves the control reduces impact/exposure? |
| Open defect | What is its impact, and can the affected scope be isolated? |
| Considering limited rollout | Have caps, alerts, kill switches, and recovery been tested? |

Turning "unknowns" into **verifiable questions with owners** helps teams spend testing time effectively.

## 10. Prioritizing Testing by Risk Under Time Pressure

You cannot test every input, state, browser, device, timing sequence, and integration. Instead of arbitrarily running the easiest tests to boost pass rates, teams should:

1. **Map critical risks:** money flows, data integrity, access control, recoverability, main user paths.
2. **Link scenarios to requirements and tests:** use traceability IDs to see which risks have evidence and which do not.
3. **Prioritize high-impact cases with missing info:** e.g., concurrency bugs, connection loss, access controls, and boundary data.
4. **Pick suitable test levels and types:** unit for logic; integration for communication; system/E2E for workflows; acceptance for business rules; non-functional for load, security, and reliability.
5. **Choose manual vs. automated by goal:** automate repeatable checks with clear expected results; use manual/exploratory testing when observing unpredictable behaviors and UX.
6. **Prepare representative data and environments:** verify starting states, duplicate/boundary data, network errors, multi-role accounts, and post-test cleanup.
7. **Update risks with every new piece of evidence:** failures trigger investigation and fixes; passes raise confidence within tested scope; blocked/not run become backlog items or approved exceptions.

### Selecting Tests by Information Value

Suppose time remains for only one of two activities:

- Rerun 50 UI tests that already passed with no relevant changes.
- Run 5 untested retry, concurrency, and data-recovery scenarios on the high-impact reservation flow.

Barring special UI regression signals, the second option typically delivers greater **decision-making information value**, despite fewer tests. Priorities must reflect recent changes, impact severity, representativeness of existing evidence, and release goals.

## 11. Post-Release: Residual Risk Must Continue to Be Managed

Release approval does not erase risk. For controlled rollouts, specify:

| Item | Inventory Reservation Example |
|---|---|
| **Signals to monitor** | Stock-out order cancellations, inventory discrepancies, reservation latency, warehouse call errors, retry queue depth. |
| **Action thresholds** | Thresholds agreed by ops and product owner based on baseline norms and business impact; never fabricate generic numbers. |
| **Action when threshold breached** | Pause feature, throttle traffic, isolate affected orders, trigger reconciliation or recovery playbook. |
| **Traceability** | Protected correlation/request IDs and logs linking reservation events to orders. |
| **Accountable owners** | On-call operator, responding engineer, product owner deciding whether to continue or halt rollout. |
| **Re-evaluation checkpoints** | After new builds, rollout percentage increases, incidents, or data/load shifts. |

Do not merely count post-rollout errors. Consider **exposure** (how many orders, sessions, or requests) when interpreting incident rates. One incident in 100 requests means something very different from one in a million requests, alongside severity and data quality.

If incidents occur, feed operational evidence into investigation, fixes, verification, and updated risk models for future versions. Reports must capture lessons learned rather than treating pre-release results as immutable guarantees.

## 12. Common Pitfalls When Interpreting Risk

| Misleading Statement | Problem | Better Phrasing |
|---|---|---|
| "100% tests pass, so no risk remains." | May lack tests, assertions, representative data, and environment. | "Tests in scope X passed on build Y; remaining limits are Z." |
| "Untestable, so count it as pass." | Blocked/not run provide zero behavioral evidence. | "Scenario X unverified; risk and follow-up steps logged at Y." |
| "Bug ticket filed, so risk is handled." | Logging neither fixes the defect nor reduces impact. | "Defect open; requires fix, retest, regression, or proven compensating control." |
| "95% code coverage means only 5% risk." | Code coverage measures executed lines, not failure probability or impact. | "95% code coverage per stated metric; lacks evidence for risks A, B." |
| "Staging met p95, so production definitely will." | Load, data, infra, and integrations differ. | "Met target under tested load/env; differing production conditions unverified." |
| "Risk is low because no bugs were seen." | Missing data can hide risks. | "No failure seen in test scope; assessment confidence is ... because ..." |
| "30% bug probability" without data | Creates false precision, easily misleads. | "Likelihood undetermined; needs metrics/extra testing." |
| "We can roll back, so totally safe." | Some impacts are irreversible; data may already be corrupted. | "Rollback tested for X; reconciliation and plan Y still needed." |
| "QA signed off, so all risks are accepted." | Confuses analytical role with acceptance authority. | "QA provides assessment; authorized owner records decisions and conditions." |

## 13. Guided Scenario Exercise

**Scenario:** A customer data export API has 24 test cases: 20 pass, 1 fail, 1 blocked, 2 not run. The failing test shows a "read-only" account occasionally downloads another team's report file on staging. The blocked test checks access after token expiration; the two unexecuted tests involve large data files. The product team wants to release because "over 80% of tests pass."

**Practice Task:** Write a recommendation stating:

1. The most critical residual risk and consequences for user data.
2. What was **observed**, what remains **unknown**, and corresponding confidence levels.
3. Required tests or controls before decision, and who holds risk acceptance responsibility.

**Suggested Solution:**

> "The staging build has 20 passing tests, 1 failure, 1 blocked, and 2 unrun; the 20/24 ratio does not reflect overall risk. The observed authorization failure shows a read-only account can access another team's report, risking data leakage. Direct evidence confirms the failure under test conditions, while production frequency and blast radius remain undetermined. Expired-token checks are blocked and large-file cases have not run. Recommend holding release of the export API, investigating and fixing authorization, retesting across the role and resource matrix, completing expired-token tests, and verifying unauthorized access at integration level. Results and limits must go to the authorized product/security owner for risk decisions."

What matters is not the raw count of tests, but **a high-consequence failure and its associated evidence gaps**.

## 14. Checklist Before Sending Reports to Decision-Makers

- [ ] Are risk scenarios phrased as **condition → event → consequence**?
- [ ] Are **observed failures** separated from **supported inferences** and **hypotheses**?
- [ ] Does every key conclusion trace to test IDs, expected/actual, build, environment, data, and evidence?
- [ ] Are pass, fail, blocked, and not run reported separately with explicit denominators for every rate?
- [ ] Are gaps explained across requirements, test types, levels, data, and environments?
- [ ] Have impact, exposure, control effectiveness, and **assessment confidence** been evaluated?
- [ ] Is there any unknown that, if learned, would change the decision?
- [ ] Are handling options, owners, re-evaluation conditions, and monitoring signals stated?
- [ ] Does the risk acceptor hold proper authority and understand the limits?

## 15. Core Takeaway

**Residual risk is the risk remaining after implemented controls; testing supplies evidence on the effectiveness of those controls and on remaining unknowns.** Good reporting separates **risk level** from **confidence in the assessment**, states tested scenarios and blind spots clearly, and ties them to concrete actions and decision-makers.

When data is insufficient, the honest answer can be **"unknown, and here is how to reduce the uncertainty."** That is valuable decision-making information, provided potential consequences, next steps, and risk-acceptance conditions are explicitly stated.
