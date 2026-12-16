# Distinguishing Test Case Prioritization from Asserting the Remainder Is Safe

## 1. Running the Most Critical Cases Does Not Mean the Untested Remainder Is Safe

A team prepares to release a shipping fee calculation change. Testing time is constrained, so QA prioritizes high-consequence cases: Gold customers right at the free-shipping threshold, Standard customers below the threshold, vouchers modifying the net amount, and multi-item orders. Every selected case PASSES. During the release meeting, someone concludes: "The important cases are green, so the rest is safe."

That conclusion goes beyond the evidence. The selected cases provide information about the executed conditions. They do not prove that every combination of customer tier, voucher, shipping zone, browser, configuration, or order state works correctly. What went unexecuted still harbors unobserved risk.

This highlights a crucial distinction between two activities:

- **Test prioritization:** selecting cases with the highest risk-detection value within limited time, staffing, and environment capacity.
- **Asserting the untested remainder is safe:** concluding that unexecuted conditions contain no defects or carry acceptably low risk. That conclusion requires additional grounds, explicit assumptions, and an authorized person accepting residual risk.

Prioritization is a resource allocation decision. Asserting safety is a conclusion about evidence and risk. The second cannot be deduced merely from completing the first.

**Untested remainder** refers to requirements, conditions, partitions, states, combinations, environments, or behaviors lacking appropriate test evidence within the evaluated scope. **Residual risk** is the risk remaining after applying existing controls and testing measures.

In the **VALIDATION_TESTING_FUNDAMENTALS** module, learners build testing foundations from distinguishing error, defect, and failure through verification, validation, test levels, and test types; they learn to design test cases, prepare data/environments, choose manual or automated testing, log defects, and evaluate risk-based coverage. This lesson belongs to the **Scope Balance** chapter, focusing on prioritizing test cases soundly while communicating honestly the limits of what went untested.

After this lesson, learners can:

- Distinguish prioritized case selection from full-scope coverage evidence.
- Identify the untested remainder across requirements, risks, data, states, environments, and interactions.
- Estimate risk exposure and potential consequences.
- Explain the limitations of sampling and representative values.
- Compute and interpret coverage without turning percentages into guarantees.
- Assess residual risk and confidence levels of evidence.
- Present clearly what was tested, what went untested, assumptions, and release conditions.
- Communicate risks so authorized stakeholders make informed decisions.

## 2. Test Prioritization and Coverage Answer Different Questions

When time is limited, teams rank tests by risk, probability of catching defects, severity, change novelty, and execution cost. That determines run order. Coverage answers a different question: which scope has evidence, and which does not?

### 2.1. Comparing the Two Concepts

| Aspect | Test prioritization | Coverage / evidence scope |
| --- | --- | --- |
| Question | Which cases should run first? | Which conditions have been tested? |
| Inputs | Risk, change impact, severity, detectability, cost | Requirements, risks, partitions, states, interfaces, environments |
| Output | Ordering or selected subset of tests | Map of tested vs. untested conditions and statuses |
| Meaning | Sensible allocation of time | Shows scope of available evidence |
| Limitation | High-priority tests can still miss defects | High coverage can still have weak oracles or ineffective tests |

A suite may complete all high-priority tests while covering only a fraction of requirements. Conversely, count-based coverage may look high while critical risks remain untested.

### 2.2. Example: One Release, Two Perspectives

A checkout change identifies 20 test conditions. The team runs the 8 highest-risk conditions first:

| Condition group | Total conditions | Executed | Unexecuted |
| --- | ---: | ---: | ---: |
| Pricing and free-shipping threshold | 5 | 5 | 0 |
| Vouchers and promotions | 4 | 2 | 2 |
| Permissions and tenants | 3 | 1 | 2 |
| Browsers / devices | 4 | 0 | 4 |
| Payment retries and callbacks | 4 | 0 | 4 |
| **Total** | **20** | **8** | **12** |

All eight selected conditions PASS. Execution coverage by condition count is `8/20 = 40%`. You can state: "8 high-priority conditions PASSED." You cannot state: "checkout is fully tested" or "the remaining 12 conditions are safe."

If those 12 unexecuted conditions include payment retries and tenant isolation, residual risk may stay high even though every selected test is green.

### 2.3. PASS Applies Only to Executed Conditions

A `PASS` result holds only within:

- The recorded build and configuration.
- The configured input data and initial state.
- The executed steps.
- The verified oracle / expected result.
- The actual environment and dependencies of that run.

`PASS` does not automatically extend to other inputs, states, environments, or behaviors unchecked by assertions.

## 3. Identifying the Untested Remainder Precisely

Residual risk cannot be managed without knowing where gaps sit. The untested remainder is not merely unexecuted test cases; it can be an untested requirement, an unrepresented partition, an unreached state, an unintegrated dependency, or an underpowered assertion.

### 3.1. Coverage Dimensions to Inspect

| Dimension | Question to identify gaps | Example |
| --- | --- | --- |
| Requirement | Which requirement/acceptance criterion lacks evidence? | Refund rules not yet tested |
| Risk | Which critical failure mode remains untested? | Duplicate callbacks could record two transactions |
| Input partition | Which partition lacks representation? | Unicode emails not tested |
| Boundary | Which boundary was not run? | Exact shipping fee threshold |
| State / transition | Which state or transition is missing? | Canceling an order after payment |
| Interface / dependency | Which integration boundary is unverified? | Provider timeouts and retries |
| Role / tenant | Which permission and ownership pair is untested? | Staff accessing another tenant's orders |
| Environment / client | Which environment or device lacks evidence? | Mobile browser or different timezone |
| Non-functional | Which performance, security, or durability aspect is unmeasured? | High concurrent load |
| Assertion / oracle | Which behavior ran without a strong enough verification? | Checked only HTTP 200 without verifying persisted data |

### 3.2. Distinguishing NOT RUN, BLOCKED, and NOT COVERED

| Status | Meaning | Example |
| --- | --- | --- |
| **NOT RUN** | Test designed but not yet executed | Safari test has not run |
| **BLOCKED** | Cannot execute due to missing precondition or dependency | Payment sandbox is down |
| **NOT COVERED** | No suitable test condition designed for a requirement/risk | No test designed for late callbacks |
| **INCONCLUSIVE** | Executed, yet evidence is insufficient to conclude | Oracle failed to accurately check expiration time |
| **PASS** | Test ran and met expected result | Single callback handled accurately |
| **FAIL** | Actual result failed expected under valid conditions | Duplicate callbacks created two payment records |

Never flip `NOT RUN` or `BLOCKED` to `PASS` just to close a report. A test may `PASS` while the requirement remains under-covered if only one branch was tested.

### 3.3. Creating an Actionable Gap List

Each gap should record:

- Requirement/risk ID.
- Untested condition or scenario.
- Reason it was not tested.
- Risk severity and potentially affected subjects.
- Related existing evidence.
- Alternative control measures (if any).
- Owner and review timeline.

This list makes release discussions concrete instead of saying "a few tests didn't run."

## 4. Prioritizing by Risk Without Concealing Unexecuted Parts

Prioritization is essential when not everything can run. Yet ordering must reflect risk, not merely test count or ease of execution.

### 4.1. Ranking Factors

Consider:

- **Impact / severity:** consequences if behavior is wrong.
- **Likelihood:** probability of failure under operating conditions.
- **Exposure:** number of users, transactions, tenants, or duration potentially affected.
- **Change impact:** extent and blast radius of the change.
- **Defect history:** past bugs in that area.
- **Detectability:** ability to detect via monitoring or users.
- **Uncertainty:** ambiguity in requirements, implementation, or dependencies.
- **Test cost:** time, data, and environment needed to run.

Do not rank solely by low cost. A cheap, low-risk test is not more important than a costly test checking a severe payment bug.

### 4.2. Risk Scores Are Aids, Not Absolute Truth

A team can use a simple scale:

\[
\text{Risk Priority} = \text{Likelihood} \times \text{Impact}
\]

Illustrative 1–5 scale:

| Failure mode | Likelihood | Impact | Illustrative score |
| --- | ---: | ---: | ---: |
| Wrong fee at threshold | 3 | 5 | 15 |
| Wrong status label displayed | 2 | 2 | 4 |
| Duplicate callback creates duplicate payment | 3 | 5 | 15 |
| Font issue on an older browser | 2 | 1 | 2 |

Scores support relative comparison within the same model. They are not exact statistical probabilities when Likelihood and Impact are qualitative judgments. Document scoring criteria and review them as new facts emerge.

### 4.3. Prioritizing by Risk and Information Value

Beyond risk score, a test can be prioritized because it:

- Verifies an unconfirmed assumption.
- Touches a brittle service boundary.
- Can uncover a severe defect at low cost.
- Distinguishes between two root-cause hypotheses.
- Verifies a release gate condition.

A high-information-value test reduces uncertainty even when defect probability cannot be estimated precisely.

## 5. Sampling: Reducing Effort While Acknowledging Limits

When input domains are huge, teams select representative samples instead of testing every value. This is sampling. Sampling is practical, yet supports conclusions only within the bounds of the sampling assumptions.

### 5.1. Common Sampling Methods

| Selection method | How it works | Strengths | Limitations |
| --- | --- | --- | --- |
| Representative / purposeful sampling | Selects values representing known partitions and behaviors | Effective for requirement-based test design | Does not automatically represent cases outside partitions |
| Boundary-focused sampling | Selects just below, at, and just above boundaries | Strong at finding off-by-one, rounding, threshold bugs | Misses defects unrelated to boundaries |
| Random sampling | Selects randomly within a defined domain | Can uncover unanticipated cases | Needs seeds, distributions, and sufficient sample size; small random samples miss rare regions |
| Stratified sampling | Splits into strata, then samples inside each group | Reduces risk of overlooking critical subgroups | Depends on quality of strata and sample allocation |
| Risk-based sampling | Samples more heavily in high-risk groups | Focuses resources on high consequences | Cannot generalize to lightly sampled groups |
| Pairwise / combinatorial sampling | Picks combinations covering pairs per criteria | Shrinks configuration combinations | Can miss defects triggered by higher-order combinations or specific sequences |

### 5.2. Representative Samples Do Not Equal Full Coverage

Suppose the system supports 12 device models and 5 browsers. The team tests one Android device with Chrome and one iPhone with Safari. Those two samples provide evidence for the two executed pairs. They do not prove all 60 device/browser combinations work.

If technical grounds exist that certain combinations share rendering engines and layout behavior, the team can use equivalence classes to reduce cases. Still, equivalence assumptions must be recorded and may require extra checks for high-risk groups.

### 5.3. Sampling Does Not Eliminate Rare Yet Critical Conditions

An event with low probability yet critical impact still demands targeted testing:

- Payment retries after timeouts.
- Two concurrent requests updating the same account.
- Callback arriving after order cancellation.
- Tenant A user accessing Tenant B data.
- Data right on monetary or deadline thresholds.

Do not rely on random sampling hoping these conditions surface. Design explicit scenarios.

## 6. Limits of Statistical Inference from Samples

Statistical sampling can help estimate defect rates across a population, provided applicability conditions are understood. Purposefully chosen functional tests designed to trigger rules are not independent random draws from production traffic. Do not attach statistical confidence intervals to them when assumptions do not hold.

### 6.1. Sample Size and Probability of Missing a Defect

Suppose a defect affects 1% of transactions in a stable population. Drawing \(n\) independent random transactions, the probability of observing zero defective transactions is:

\[
P(\text{miss}) = (1-p)^n
\]

with \(p=0.01\).

| Random sample size | Probability of missing a 1% defect |
| ---: | ---: |
| 10 | ~90.4% |
| 50 | ~60.5% |
| 100 | ~36.6% |
| 300 | ~4.9% |

This example assumes independent draws, a uniform 1% defect probability, and a suitable population and sampling mechanism. If the defect occurs only for one tenant, a rare state, or a specific configuration, uniform probability fails and the formula no longer reflects actual risk.

### 6.2. Observing Zero Defects Does Not Prove Zero Defect Rate

If 100 samples are checked with zero defects found, the valid conclusion is: "no defects observed across 100 samples under this sampling method." You cannot conclude "there are no defects."

In certain statistical settings where assumptions hold, the "rule of three" (`3/n`) approximates a 95% upper bound when zero failures are observed for estimating small defect rates. For instance, `n=100` gives an approximate upper bound of 3%. That is not a guarantee that software has a defect rate below 3%; it depends on sampling design, independence, representativeness, and defect definitions.

### 6.3. Software Testing Samples Are Rarely Pure Random Samples

Test cases are typically chosen by requirements, risks, partitions, boundaries, and defect history. That purposeful design excels at finding bugs yet does not produce a random sample representative of all user behavior.

Therefore:

- Use requirement/risk coverage to describe test-design scope.
- Use statistical sampling only when population, sampling method, and assumptions are explicit.
- Never replace tests for known critical rules or states with random sample counts.
- Never infer safety of the unexecuted remainder from the PASS rate of the selected subset.

## 7. Exposure: How Much Risk Can Reach Users

Risk depends not just on failure probability and theoretical impact. Assess how many users, transactions, or systems can come into contact with the defect, and for how long.

**Exposure** describes the extent to which systems, users, or assets can be affected by a failure under expected deployment conditions.

### 7.1. Exposure Factors

- Percentage of users/tenants with the feature enabled.
- Percentage of transactions traversing the modified path.
- Duration the feature runs before detection/rollback.
- Volume of resources or data potentially impacted.
- Propagation across services or integrations.
- Detectability via monitoring.
- Ability to roll back, disable a flag, or repair data.

### 7.2. Feature Flag Example

A new pricing change is enabled for 5% of customers in a canary:

- If a defect triggers, initial exposure is bounded to the 5% group per rollout configuration.
- If monitoring misses it and the flag auto-expands to 100%, exposure climbs rapidly.
- If the bug overcharges, per-transaction impact can remain high despite a low user percentage.

Canarying limits initial exposure, but does not prove the remaining 95% of users are safe. They simply have not executed the new implementation under corresponding conditions yet.

### 7.3. Do Not Confuse Low Exposure with Negligible Risk

A defect can:

- Occur rarely yet cause severe data loss.
- Affect only one major enterprise tenant.
- Affect few users yet violate privacy.
- Cause cumulative financial drift over time.

Exposure assessment must weigh impact, likelihood, scope, and duration—not merely percentage of users.

## 8. What Is Residual Risk?

**Residual risk** is the risk remaining after mitigations are applied—including design, code reviews, testing, monitoring, rollout controls, and operational procedures.

Testing cannot eliminate every risk. The objective is understanding remaining risk, determining acceptability, and ensuring authorized decision makers know what they are accepting.

### 8.1. Risk Before and After Controls

~~~text
Inherent risk
  = Risk prior to control measures

Controls
  = Design review + code review + tests + monitoring
    + canary + rollback + operational safeguards

Residual risk
  = Risk remaining after accounting for control effectiveness
~~~

This is a conceptual model. Never subtract a coverage score from a raw risk score as an arithmetic formula without a validated quantitative model.

### 8.2. What Reduces Residual Risk

- Adding tests for high-consequence gaps.
- Increasing fidelity at relevant dependencies or environments.
- Independent review of requirements and oracles.
- Using canary/feature flags to bound exposure.
- Enhancing monitoring and alerts by failure mode.
- Preparing rollback, kill switches, or compensation workflows.
- Limiting initial target audiences.
- Gathering additional post-release evidence.

### 8.3. Controls Do Not Substitute for One Another

Monitoring can detect bugs after they happen, but does not replace testing bad transactions prior to release. Rollback limits exposure duration, yet cannot automatically undo external side effects such as sent emails, settled payments, or exported data.

Record explicitly which risk category each control reduces and its limitations.

## 9. Confidence: Reliability of Conclusions

**Confidence in test conclusions** is the reasonable degree of trust decision makers can place in a conclusion given evidence quality, scope, and consistency.

Confidence is not simply the PASS rate. It depends on:

- Whether tests map to requirements/risks.
- Whether test data represents important conditions.
- Whether oracles are independent and accurate.
- Whether environments match relevant production dimensions.
- Whether outcomes are reproducible.
- Whether assertions check intended behavior and side effects.
- Whether coverage gaps remain unaddressed.
- Whether severe defects or unclassified failures remain open.

### 9.1. Same PASS Rate, Different Confidence

| Case | Reported result | Evidence quality | Confidence |
| --- | --- | --- | --- |
| A | 100/100 PASS | Happy path only, shared data, oracle calls production code | Low |
| B | 80/100 PASS | 80 high-risk tests with independent oracles; 20 unexecuted tests explicitly listed | Higher for tested scope; gaps must be assessed separately |
| C | 95/100 PASS | 5 FAILs are unresolved critical authorization bugs | Insufficient to release the affected scope |
| D | 100/100 PASS | Risk-covered tests, right environment, stable outcomes, yet production load untested | Good for tested functionality; insufficient for performance claims |

Confidence must bind to a specific scope. You can hold high confidence in tested pricing formulas while holding low confidence in behavior during payment provider timeouts.

### 9.2. Do Not Invent Arbitrary Confidence Percentages

Do not claim "we are 95% confident" without a statistical model or validated quantitative method. For most release decisions, grounded qualitative descriptions are more honest:

- High for requirements/risks verified independently and reproducibly.
- Medium where evidence exists alongside stated assumptions or environment differences.
- Low where major gaps, weak oracles, or flaky tests persist.

Always document the rationale and scope behind any confidence rating.

## 10. Risk-Weighted Coverage and Limits of Aggregate Percentages

Count-based coverage can mask gaps in high-risk areas. One supplement is tracking weighted coverage.

### 10.1. Risk-Weighted Coverage

An internal calculation approach:

\[
\text{Risk-weighted coverage} =
\frac{\sum \text{Weights of risks with passing evidence}}
{\sum \text{Weights of risks in scope}}
\times 100\%
\]

Weights must be predefined based on the team's risk model. Example:

| Risk ID | Description | Weight | Evidence status |
| --- | --- | ---: | --- |
| R-01 | Wrong fee at threshold | 5 | PASS |
| R-02 | Duplicate callback creates duplicate transaction | 5 | NOT RUN |
| R-03 | Customer accesses another tenant's order | 5 | PASS |
| R-04 | Minor label displayed inaccurately | 1 | PASS |
| R-05 | Layout glitch on an older browser | 2 | NOT RUN |

Total weight = 18; passing evidence weight = 11. Risk-weighted coverage = `11/18 ≈ 61.1%`.

This figure is still not a probability of safe release. It summarizes the share of risk weight with passing evidence under an internal convention. A single untested Critical risk may still block release despite a respectable overall percentage.

### 10.2. Never Count BLOCKED or NOT RUN as Passed

For verified coverage, count a risk/condition only when valid evidence meets defined criteria. `BLOCKED`, `NOT RUN`, and `INCONCLUSIVE` must be reported separately.

Some dashboards show "execution coverage" covering executed tests regardless of `PASS`/`FAIL`. That differs from "risk-verified coverage." Name them distinctly to prevent confusion.

### 10.3. Report Both Coverage and Gaps

For example:

- 80% of requirements have at least one executed test.
- 65% of risk weight has `PASS` evidence.
- 2 High risks remain unexecuted due to sandbox dependency.
- 1 Critical risk `FAIL`ed and currently blocks release.

Those four statements deliver far more value than a single "80% coverage" number.

## 11. End-to-End Example: Release Decision for a Checkout Change

Suppose a release updates shipping fee calculations and voucher handling.

### 11.1. Scope and Risks

| Risk ID | Failure mode | Likelihood | Impact | Priority |
| --- | --- | ---: | ---: | --- |
| R-01 | Gold user charged wrong fee right at threshold | 3 | 5 | High |
| R-02 | Standard user wrongly receives free shipping | 3 | 4 | High |
| R-03 | Voucher deducted twice on retry | 3 | 5 | High |
| R-04 | Duplicate payment callback creates duplicate transaction | 2 | 5 | High |
| R-05 | Minor label wrong on older browser | 2 | 1 | Low |
| R-06 | One locale shows wrong separator | 2 | 2 | Medium |

### 11.2. Prioritized Tests

Within available time, the team runs:

- R-01: `PASS` just below, at, and just above threshold.
- R-02: `PASS` for Standard customers.
- R-03: `NOT RUN` due to lack of stable sandbox retry scenario.
- R-04: `NOT RUN` because duplicate callbacks are not yet simulated.
- R-05: `NOT RUN`.
- R-06: `PASS` on default locale.

You can say:

> Threshold pricing tests, Standard tier branches, and default locale tests PASSED on the recorded build and environment.

You cannot say:

> Checkout is safe because all important tests PASSED.

R-03 and R-04 remain High risks lacking evidence.

### 11.3. Assessing Residual Risk

Before release, the team must examine:

- Can a sandbox scenario or alternative integration test check idempotency?
- Can rollout be constrained to limit exposure?
- Do metrics/alerts detect anomalous voucher usage or duplicate payments?
- Do reconciliation and compensation mechanisms exist?
- Can the feature flag be shut off rapidly?
- Who holds authority to accept residual risk if tests remain incomplete?

Without robust controls for duplicate payments, delaying release may be prudent. If exposure controls exist and an authorized owner accepts the risk, record conditions and expiration explicitly.

### 11.4. Conditional Release Statement

Example:

> **Verified scope:** R-01, R-02, and part of R-06 PASSED on build `4.8.0-rc2`, staging config snapshot `S-104`, pricing policy `V3`.
>
> **Gaps:** R-03 and R-04 (voucher retry and duplicate payment callback) remain untested because sandbox lacks stable retry/duplicate simulation. R-05 on legacy browsers is also unexecuted.
>
> **Residual risk:** R-03/R-04 can cause financial discrepancies or duplicate transactions; this is a High risk. Current monitoring tracks duplicate transactions but does not substitute for idempotency tests.
>
> **Recommendation:** Consider limited rollout only if an authorized owner explicitly accepts R-03/R-04, the feature flag can be disabled immediately, reconciliation is confirmed, and alerts have an active on-call owner. Otherwise, keep release marked not ready.

This exemplifies risk communication, not a release recommendation for a live system.

## 12. Communicating Scope and Risk in a Release

Release communication must enable decision makers to distinguish:

1. What was tested and what were the outcomes?
2. What went untested or remains inconclusive?
3. What residual risks remain and who could be impacted?
4. Which control measures currently exist?
5. Who accepts residual risk and under what conditions?
6. What triggers will halt rollout or trigger rollback?

### 12.1. Sample Release Test Summary

~~~text
Release / build:
Test window:
Environment / configuration:
Scope:

Tested:
  - Requirement/risk IDs:
  - Test cases and outcomes:
  - Evidence/report links:

Untested / inconclusive:
  - Requirement/risk IDs:
  - NOT RUN / BLOCKED / INCONCLUSIVE:
  - Reasons:

Coverage:
  - Requirement execution coverage:
  - Risk-weighted verified coverage:
  - High/Critical gaps:

Defects:
  - Open defects:
  - Severity / impact:

Residual risks:
  - Failure mode:
  - Likelihood / impact / exposure:
  - Existing controls:
  - Known limitations:

Release conditions:
  - Rollout scope / feature flag:
  - Monitoring / alert owner:
  - Rollback / disable conditions:
  - Follow-up test and due date:

Decision:
  - Approver / risk owner:
  - Accepted / rejected / deferred:
  - Rationale and timestamp:
~~~

### 12.2. Using Accurate Phrasing

Say:

- "Test conditions A, B, and C PASSED."
- "Browser matrix slice X has not executed."
- "Duplicate callback risk remains unverified due to sandbox limitations."
- "Monitoring can detect some duplicate transactions post-hoc; we lack evidence that all cases are prevented."
- "Release decision depends on accepting residual risk R-04."

Avoid saying:

- "Fully tested" while gaps remain.
- "The rest is probably safe" without evidence.
- "No bugs" simply because no failures were observed.
- "90% coverage, so the release is 90% safe."
- "Low risk" without grounds and an owner.

### 12.3. Who Accepts Residual Risk?

QA/testers are responsible for supplying evidence, highlighting gaps, and explaining limits. Who holds authority to accept risk depends on organizational governance—commonly Product Owner, Engineering/Service Owner, Release Manager, or Risk Owner. Never assume the person running tests holds authority to accept business, security, or compliance risk.

Acceptance requires:

- Explicitly stating risk ID and failure mode.
- Stating impact/exposure.
- Documenting controls and limits.
- Naming an owner/approver.
- Setting an expiration or review condition.
- Having a post-release risk reduction plan.

## 13. Exposure-Reduction Measures When Full Testing Is Not Yet Possible

If untested parts carry risk, several controls can be considered. They lower exposure or speed detection, yet never convert a gap into a `PASS`.

### 13.1. Limiting Rollout

- Canary to a small percentage of users.
- Enable feature flags by specific tenant or internal group.
- Restrict regions, transaction types, or transaction amounts.
- Expand scope gradually after observing sufficient signals.

### 13.2. Increasing Detection Capability

- Alerts on duplicate transactions, refund anomalies, or error rates.
- Tracking metrics segmented by feature flag/tenant.
- Cross-service correlation IDs and traces.
- Synthetic checks for critical flows.
- On-call owner and escalation paths.

### 13.3. Preparing Recovery

- Feature flag kill switch able to disable rapidly.
- Rehearsed artifact/config rollback.
- Reconciliation for mismatched data or transactions.
- Compensation workflows for irreversible side effects.
- Suitable backup/restore or data repair plans.

### 13.4. Recognizing Limits of Compensating Controls

Canaries do not test every condition. Monitoring does not prevent bugs from occurring. Rollback does not always undo external payments, emails, or exported data. Treat these measures as supplementary controls with explicit limits.

## 14. When to Halt Release Even When Prioritized Tests All PASS

Signals that a release may not be ready include:

- Unresolved Critical/High defects within the impact zone.
- High risks lacking tests or credible compensating controls.
- Critical tests `BLOCKED` or `INCONCLUSIVE`.
- Unreliable test oracles or test data.
- Flaky behavior in suites guarding critical gates.
- Environment diverging from target on dimensions that mask failures.
- Insufficient monitoring/rollback to contain exposure.
- No authorized owner accepting residual risk.
- Unmet mandatory legal, security, or contractual requirements.

Conversely, not every `NOT RUN` test automatically blocks release. Decisions depend on risk, impact scope, controls, mandatory obligations, and governance. What must be avoided is turning "not run" into "safe."

## 15. Common Mistakes

| Mistake | Consequence | Better practice |
| --- | --- | --- |
| High-priority tests PASS, so treating remainder as safe | Overgeneralizing beyond evidence | State both passing scope and gaps clearly |
| Reporting only overall coverage percentage | Masks unexecuted High/Critical risks | Report risk-weighted coverage and severity-broken gaps |
| Using small random samples to represent all behaviors | Misses rare conditions or skewed distributions | Use purposeful partitions, boundaries, and scenarios |
| Treating zero observed failures as zero defects | Creates false certainty | State sample limits and observation window |
| Treating risk scores as exact probabilities | Creates false precision | Publish rating scales and assumptions |
| Failing to distinguish NOT RUN from BLOCKED | Obscures why evidence is missing | Record status, root cause, and owner |
| Treating monitoring as a substitute for tests | Detects bugs only after failure occurs | Combine prevention, testing, detection, and recovery |
| Missing an authorized approver for residual risk | Release accountability becomes unclear | Record approver and rationale |
| Reporting "bug-free" when no defect was logged | Confuses absence of evidence with evidence of absence | Phrase as "no defects observed within scope..." |
| Using canary pass as proof for 100% rollout | Over-extrapolates from narrow exposure | Gate rollout stages and gather further signals |
| Omitting the observation window | Skews cohort comparisons | Define measurement windows and conditions |

## 16. Process for Balancing Scope and Reporting Residual Risk

1. **Define test basis:** requirements, acceptance criteria, change impact, and risk register.
2. **Enumerate scope:** conditions, partitions, states, roles, dependencies, environments, and non-functional requirements.
3. **Assess risk:** likelihood, impact, exposure, uncertainty, and detectability.
4. **Prioritize tests:** pick tests with highest information value and risk reduction within available capacity.
5. **Execute and capture evidence:** build, config, data, oracle, result, and evidence.
6. **Build coverage gap list:** separate `PASS`, `FAIL`, `NOT RUN`, `BLOCKED`, `INCONCLUSIVE`, and `NOT COVERED`.
7. **Evaluate sampling:** record sampling method, assumptions, limits, and unrepresented areas.
8. **Evaluate residual risk:** inspect controls, exposure, severity, and recoverability.
9. **Communicate release:** state clearly tested scope, untested scope, risks, and conditions.
10. **Authorized decision:** accept/reject/defer risk with rationale and owner.
11. **Monitor post-release:** monitoring, canary, incidents, feedback, and follow-up tests.
12. **Update test strategy:** add tests or controls based on real-world outcomes.

### 16.1. Pre-Release Checklist

- [ ] Prioritized tests selected according to risk/change impact.
- [ ] Every `PASS` documents build, environment, data, and oracle.
- [ ] Tested scope is explicitly listed.
- [ ] Gaps recorded by requirement/risk/partition/state/environment.
- [ ] `NOT RUN`, `BLOCKED`, and `INCONCLUSIVE` are not counted as `PASS`.
- [ ] Sampling methods and inference limits are documented.
- [ ] High/Critical residual risks are highlighted separately.
- [ ] Post-release exposure and controls are evaluated.
- [ ] Monitoring, rollback, and owners are identified.
- [ ] Authorized person accepts residual risk when needed.
- [ ] Release communication never claims safety beyond evidence.

## 17. Practice Exercises

### Exercise 1 — Distinguishing Prioritization from Coverage

A team has 30 test conditions. They select 10 high-risk conditions and all 10 PASS.

**Question:** What can be concluded? What cannot be concluded?

**Hint:** You can state that the 10 selected conditions PASSED under the recorded run conditions. You cannot state the remaining 20 conditions are safe or all requirements are covered. Create a gap list and evaluate residual risk.

### Exercise 2 — Computing Coverage and Stating Limits

A feature has 12 risk conditions; 9 had tests executed, with 8 PASS and 1 FAIL. Three conditions were not run.

**Question:** Calculate execution coverage and verified-pass coverage by condition count. Why do they differ?

**Hint:** Execution coverage = `9/12 = 75%`. Verified-pass coverage = `8/12 ≈ 66.7%`. A condition that executed yet FAILED cannot count as verified passing. Three unexecuted conditions remain gaps.

### Exercise 3 — Limits of Random Sampling

A team randomly selects 20 transactions from a large dataset and observes zero defects. In reality, a defect occurs only for transactions of one tenant representing 0.5% of traffic.

**Question:** Why could the sample miss the bug? What methods should be added?

**Hint:** A small random sample has a high chance of missing a rare tenant. Use stratified/risk-based sampling and targeted test scenarios for that tenant; state clearly that the sample does not represent rare cohorts.

### Exercise 4 — Evaluating Residual Risk

Duplicate payment callbacks remain untested because the sandbox lacks support. The system has idempotency keys, duplicate-transaction monitoring, and a reconciliation process.

**Question:** Which risks do these controls reduce? What remains unproven?

**Hint:** Idempotency can prevent duplicate side effects; monitoring catches anomalies; reconciliation supports post-hoc repair. Yet no evidence proves the implementation handles every duplicate/timing case properly. Seek alternative tests or conditional residual-risk acceptance.

### Exercise 5 — Writing Release Communication

A release reports 90% of test conditions PASS, 5% FAIL, and 5% NOT RUN. One failure involves cross-tenant access permissions.

**Question:** Draft an honest release summary stating what was tested, gaps, residual risks, and decision conditions.

**Hint:** Do not state only "90% PASS." Highlight the tenant-boundary failure, severity/impact, test IDs, `NOT RUN` slice, controls, and decision owner. If that failure remains unresolved, an aggregate PASS percentage is not valid grounds for release.

### Exercise 6 — Designing a Scope-Balancing Plan

Pick a change in a product you know. Create a table containing:

- Risk/failure mode.
- Prioritized test conditions.
- Selected sampling or representatives.
- Achieved coverage and gaps.
- Residual risk and exposure.
- Controls/monitoring/rollback.
- Release message and risk approver.

**Hint:** Pick at least one untested High risk and explain why other passing tests cannot prove that risk is safe.

## 18. Key Takeaways

**Test case prioritization decides where to invest effort first; it is not proof that the untested remainder is safe.** Sampling reduces execution volume yet always carries limits tied to selection method, data distribution, and equivalence assumptions. A high coverage or PASS percentage cannot erase a gap in a critical risk.

Map both tested areas and missing areas, assess exposure and residual risk, state evidence quality alongside limitations, and communicate release conditions plainly. When accepting risk, require an owner, rationale, controls, and review deadline. **Credible conclusions do not claim everything is safe—they state accurately what was verified, what remains unknown, and who takes accountability for the remaining risk.**
