# Limits of Inferring Quality from Another Test Type

**Chapter:** Test Types  
**Module:** VALIDATION_TESTING_FUNDAMENTALS

## Learning Objectives

After this lesson, learners can:

1. Explain why results from one test type only support conclusions within the scope of the objectives, conditions, data, and evidence actually collected.
2. Distinguish test types, test levels, test design techniques, and execution methods to prevent invalid cross-concept inferences.
3. Recognize invalid claims such as "unit tests PASS means the system is right", "high code coverage means high quality", or "functional tests PASS means the product is secure and fast".
4. Assess evidence limits from static/dynamic testing, manual/automated testing, functional/non-functional testing, unit/integration/system/E2E, and other testing activities.
5. Combine multiple evidence sources by risk, maintain traceability from requirements to criteria and tests, and clearly state what remains untested.
6. Present scoped, evidence-backed test conclusions without claiming more than results genuinely prove.

## 1. What Does a Test Result Actually Prove?

Suppose a team develops a checkout feature. Every unit test for the total-calculation function passes. That is a good signal: for the inputs, expected results, and branches checked, the calculation function behaves as expected. Yet can the team conclude:

- The checkout API integrates properly with the payment gateway?
- Orders can never be charged twice?
- Users cannot view another account's transactions?
- The checkout page works well across all devices?
- The system handles heavy traffic spikes on promotion days?
- Live production transactions always complete accurately?

No. Unit tests on the total-calculation function do not provide evidence for such broad claims. Those claims demand entirely different bases and testing activities.

**Core principle:** a test result only supports conclusions within the bounds of the behaviors, quality attributes, conditions, data, versions, environments, and criteria actually tested. One test type can answer one question well without automatically proving others.

Testing reduces uncertainty and informs decisions; it does not prove software is defect-free. Therefore, testers must explicitly state:

- What was tested?
- Based on which requirements or criteria?
- Under what conditions and scope was it executed?
- What results were observed?
- Which conclusions are supported?
- What limitations and residual risks remain?

## 2. Distinguishing Test Types, Levels, Techniques, and Execution Methods

Many flawed conclusions begin by mixing up terms. Before comparing results, identify which classification dimension you are discussing.

| Concept | Question Answered | Examples |
|---|---|---|
| **Test type / objective** | What are we trying to evaluate? | Functional, performance, security, usability, compatibility, regression |
| **Test level** | What scope of software is tested? | Unit, component, integration, system, acceptance |
| **Test design technique** | How are test cases selected? | Equivalence partitioning, boundary value analysis, decision tables, state transition |
| **Execution method** | Who or what executes the test? | Manual, automated, exploratory, scripted |
| **Status / outcome** | What happened during the run? | PASS, FAIL, BLOCKED, INCONCLUSIVE |
| **Coverage metric** | Which portion of scope was exercised? | Requirement coverage, condition coverage, branch coverage, risk coverage |

These dimensions combine freely. For instance, a team can run security testing at the API level via automated scripts, using equivalence partitioning, and record a FAIL. Performance testing can run at component or system level. Manual exploratory testing can assess usability at the product level.

You cannot claim one test type substitutes for another merely because both ran on the same build. Nor is automation a quality type, or E2E a test design technique.

## 3. From Evidence to Conclusion: Preserving the Reasoning Chain

A credible test conclusion links every link in this chain:

1. **Need or risk:** what must be protected?
2. **Requirements / criteria:** what behavior or attribute is expected?
3. **Test conditions:** which aspects are testable?
4. **Test cases and data:** which concrete cases ran?
5. **Environment and version:** where and on which build were results gathered?
6. **Evidence:** how was actual behavior observed?
7. **Outcome:** were criteria met, missed, or inconclusive?
8. **Scoped conclusion:** what claims are supported, and what remains unsupported?

~~~mermaid
flowchart TD
    A["Need / risk"] --> B["Requirements and quality criteria"]
    B --> C["Conditions and test cases"]
    C --> D["Data + version + environment"]
    D --> E["Execution and observation"]
    E --> F["Evidence / outcomes"]
    F --> G["Conclusion within tested scope"]
    G --> H["Limitations and residual risks"]
~~~

Missing a single link inflates conclusions. For instance, checking only HTTP 200 without verifying persisted data cannot prove business completion. Testing on a sandbox cannot automatically extrapolate to every condition of a live production provider.

## 4. Limits of Inferring Across Test Levels

Each test level offers a distinct vantage point. Lower levels provide speed and tight fault isolation; higher levels check broader coordination with more moving parts.

| Observed Outcome | Supports Concluding | Insufficient to Conclude |
|---|---|---|
| Unit tests PASS | Tested units meet assertions for the data and dependencies used | Integrations, configs, UI, full system flows, or production work |
| Component tests PASS | Component meets behavior within its scope and configured dependencies | Other components honor compatible contracts or operate cleanly |
| Contract tests PASS | Both sides match tested contract slices | Cross-system business flows finish or handle real load |
| Integration tests PASS | Connected components interact properly in tested scenarios | All E2E journeys, all data inputs, and all dependency faults work |
| System tests PASS | Checked system criteria pass in that specific environment | All user needs, platforms, and operational conditions pass |
| E2E tests PASS | Selected journeys complete assertions in the executed environment | All features, combinations, internal logic, or other flows are bug-free |
| Acceptance tests PASS | Agreed acceptance criteria were satisfied | All real users are delighted, product fits all markets, or zero bugs exist |

### 4.1. Unit Tests Do Not Prove Integration Works

A unit test may mock the database and payment gateway. It confirms Order Service calls the expected methods with right arguments. Yet when wired to real dependencies, schemas may mismatch, timeouts may hit, transactions may roll back, or callbacks may arrive out of order.

Hence, unit tests must be paired with contract, integration, or E2E tests matching boundary risks. You need not push all logic up to E2E—simply gather evidence where real interactions happen.

### 4.2. Integration Tests Do Not Prove User Journeys Work

Two services may exchange valid API payloads while the UI sends wrong inputs, blocks user completion, or drops confirmation messages. Integration tests typically skip full user flows and UX.

When requirements concern user outcomes, add system, E2E, acceptance, or usability testing as appropriate.

### 4.3. E2E Tests Do Not Prove All Internal Logic Works

A passing E2E test may traverse only one common happy-path data branch. It does not automatically check boundary values, error branches, permissions, states, or input combinations. An E2E test can PASS while a rare tax-calculation branch remains broken.

Keep unit/component tests for fine-grained logic, data-driven techniques for boundaries, and higher-level tests for key journeys.

### 4.4. Acceptance Tests Do Not Guarantee Universal User Satisfaction

Acceptance testing verifies criteria agreed with stakeholders. If criteria omit users with disabilities, alternate languages, older devices, or messy real-world workflows, PASS does not cover those groups. Define target user segments, contexts, and separate usability/accessibility criteria wherever risks exist.

## 5. Functional Testing Does Not Replace Non-Functional Testing

A feature can compute completely accurate business results while failing severely on other quality attributes.

| Test Type | Primary Question | Typical Evidence | Does Not Automatically Prove |
|---|---|---|---|
| Functional | Does the system obey functions and rules? | Expected/actual, states, data, responses | Performance, security, usability, or recoverability |
| Performance | Does the system meet load and latency targets? | Latency, throughput, error rate, resources | Business rule accuracy across all branches |
| Load | How does the system perform under expected load? | Throughput, p95/p99, error rates | Capacity far beyond tested workloads |
| Stress | How does the system react past limits? | Saturation point, errors, recovery | Every failure mode or every load scale |
| Security | Can controls be bypassed or vulnerabilities exploited? | Findings, exploit evidence, configurations | Absence of all unknown vulnerabilities |
| Usability | Can users accomplish tasks effectively? | Observations, completion rates, times, feedback | Backend accuracy or security |
| Accessibility | Can users needing assistive access use it? | Keyboard, screen reader, contrast, semantics checks | Flawless experience for every user |
| Compatibility | Does it work on supported platforms/devices? | Browser, OS, device, version matrices | Unchecked devices or versions outside matrix |
| Reliability / recovery | How does it sustain or restore service? | MTTR, errors, recovery, consistency | Zero outages ever occurring |

### 5.1. Example: Accurate Yet Slow

A search API returns exact product lists on small datasets. Functional tests PASS. Yet at 5,000 concurrent requests, p95 spikes to 12 seconds and timeouts breach thresholds. Functional success in a tiny scenario cannot prove performance.

### 5.2. Example: Accurate Yet Insecure

Users can view their own orders and E2E checkout passes. Yet swapping the order ID in the request causes the API to return someone else's order—a severe authorization flaw. Security testing is required at API and data boundaries.

### 5.3. Example: Accurate Yet Hard to Use

Users can finish course registration in scripted tests. Yet real users misunderstand error messages, miss the continue button, or fail with keyboard-only navigation. Functional PASS does not prove usability or accessibility.

## 6. Static and Dynamic Testing Have Different Limits

| Activity | Can Detect | Cannot Prove Alone |
|---|---|---|
| Requirements review | Ambiguities, contradictions, missing conditions | Actual runtime execution behavior |
| Design review | Architectural risks, dependencies, missing error handling | All runtime bugs |
| Static analysis | Certain type errors, data-flow flaws, style rules, risky patterns | All runtime failures or business correctness |
| Lint / format / type check | Conventions, syntax, types, static defects | Accuracy of business outcomes |
| Dynamic testing | Execution behavior under run conditions | Untested branches, data, or environments |

For example, static analysis misses endpoint misconfigurations present only in staging if those configs lie outside analysis scope. Conversely, a passing dynamic suite does not prove code lacks dead paths, hardcoded secrets, or structural flaws in unexecuted branches.

Combining reviews, static analysis, and dynamic testing widens evidence. No single activity replaces all others.

## 7. Manual and Automated Testing: Results Do Not Generalize Identically

Automation is an execution method; it does not determine the quality of oracles, data, or scope.

| Execution Method | Strengths | Inference Limits |
|---|---|---|
| Manual scripted | Flexible observation, judges content and interaction | Depends on tester, steps, and repeatability |
| Exploratory manual | Uncovers surprises, learns product, asks new questions | Does not guarantee broad coverage or reproducibility without notes |
| Automated scripted | Fast repeats, consistent assertions, CI integration | Checks only what was programmed; weak assertions yield false PASS |
| Automated exploratory / AI-assisted | Expands exploration or generates suggestions | Outputs require verification, data control, and clear oracles |

### 7.1. Automation PASS Does Not Mean High Product Quality

A script might:

- Assert only HTTP status 200.
- Hit mocks programmed to always succeed.
- Compute expected values with the exact same function as actuals.
- Skip assertions when selectors vanish.
- Run on overly trivial data.

In such cases, automation passes with weak evidence. Value hinges on whether the test can actually catch wrong behavior.

### 7.2. Manual Testing Does Not Mean Superficial Testing

Purposeful exploratory testing with crisp notes and evidence catches risks automated scripts never envisioned. Yet one short exploratory session does not prove every run, user, or environment works. Turn key discoveries into reproducible test cases or automated checks where suitable.

## 8. Code Coverage and Test Coverage Are Not Sole Quality Measures

Coverage is frequently mistaken for proof of thorough testing.

| Metric | Shows | Does Not Prove |
|---|---|---|
| Line coverage | Which code lines executed | Whether assertions checked accurate outputs |
| Statement coverage | Which statements ran | Whether all branches and condition combos ran |
| Branch coverage | Which decision branches were traversed | Whether all data values or complex paths behave right |
| Condition coverage | Which Boolean sub-conditions hit true/false | Whether all condition combinations were tested |
| Requirement coverage | Which requirements link to tests | Test depth, right expected results, or controlled risks |
| Test condition coverage | Which conditions have tests | Whether all states, data, and environments ran |
| Risk coverage | Which risks have tests or mitigations | That risks disappeared completely |
| Platform coverage | Which platforms were checked | Whether devices/versions outside the matrix work |

### 8.1. 100% Line Coverage Can Still Hide Bugs

Suppose a fee function executes every line, yet the test asserts only that it returns a positive number. Returning 10,000 instead of 20,000 still passes. High coverage never substitutes for strong expected results.

### 8.2. 100% Requirement Coverage Does Not Mean Every Condition Was Tested

"Users can log in" may require testing right/wrong passwords, locked accounts, expired tokens, MFA, rate limits, password recovery, permissions, and multiple platforms. Linking a single happy-path test to the requirement leaves most of those risks unverified.

### 8.3. Use Coverage to Find Gaps, Not Claim Absolute Quality

Coverage helps when:

- Spotting untested code or unlinked requirements.
- Tracking coverage trends across changes.
- Catching test suites missing key branches.
- Guiding risk-based test additions.

Never enforce raw coverage percentages as the sole quality target or encourage weak assertions just to inflate numbers.

## 9. One Environment Does Not Represent Every Environment

Every PASS carries explicit environmental bounds:

- Executed build/version.
- Configs, feature flags, and endpoints.
- OS, browser, and device.
- Database, runtime, and dependency versions.
- Data, accounts, permissions, and states.
- Load, network, time zone, and timestamps.

Working on current Chromium does not prove Safari, mobile devices, or older supported browsers work.

### 9.1. Staging PASS Does Not Prove Production PASS

Staging may differ from production in:

- Data scale and traffic load.
- Networking, caches, and quotas.
- Providers or sandbox modes.
- Permissions and feature flags.
- Historical data and user behavior.
- Observability, backup, and recovery setups.

Staging yields vital pre-release evidence yet cannot replace production monitoring, canary rollouts, or safe operational verification.

### 9.2. Sandbox PASS Does Not Prove Live Providers Always Succeed

Sandboxes simulate a finite set of outcomes with capped load and latency. Sandbox tests verify integration within sandbox bounds. Real production differences must be managed through contracts, monitoring, reconciliation, and incident plans.

### 9.3. One PASS Does Not Prove Stability Over Time

A test passing once can miss timing bugs, race conditions, load issues, or rare data states. Where risks warrant, add repeated runs, concurrency tests, soak tests, recovery drills, or long-term telemetry.

## 10. Never Infer Whole-Product Quality from One Happy Path

An E2E test may verify checkout with one account, one product, one payment method, and one browser. It does not check:

- Declined or cancelled purchases.
- Expired or maxed-out coupons.
- Concurrent inventory changes.
- Unauthorized users.
- Duplicate or delayed callbacks.
- Other devices, browsers, and locales.
- High load and failure recovery.

An accurate conclusion reads: "Happy-path checkout passed checked criteria using the stated data, account, browser, build, and sandbox." An invalid conclusion reads: "Checkout is completely bug-free and ready under all conditions."

## 11. Synthesis Example: Assessing Evidence for a Release

### 11.1. Context

A retail app release modifies discount rules and checkout flow. Results collected:

| Activity | Outcome | Scope |
|---|---|---|
| Pricing unit tests | 100% of selected tests PASS | Pricing formulas and discount caps |
| Pricing branch coverage | 92% | Pricing module code |
| Payment Adapter contract tests | PASS | Request/response schemas verified against contract |
| Order–Payment integration tests | PASS | Selected sandbox scenarios |
| Happy-path purchase E2E | PASS | One journey, one browser, test account |
| Order authorization security tests | FAIL | API lets users access another account's orders |
| Performance tests | Not run | Zero load evidence |

### 11.2. Valid Conclusions

- Executed Pricing unit tests passed for their tested datasets and assertions.
- Verified Payment Adapter contract tests passed within contract scope.
- Integration tests passed for executed sandbox scenarios.
- Happy-path checkout passed under documented environment and conditions.
- An authorization security failure exists and must be investigated and fixed.
- Performance remains unproven because tests have not run.

### 11.3. Invalid Conclusions

- "92% branch coverage means Pricing is 92% bug-free."
- "E2E PASS means the entire purchase flow has zero defects."
- "Contract PASS means the live production gateway always works."
- "Functional tests PASS means the app is secure."
- "Performance tests haven't run, yet the system will surely handle load."

### 11.4. Responsible Conclusion Reporting

An appropriate summary reads:

> Pricing, contract, and integration tests passed within documented data, contract, and sandbox bounds. One happy-path E2E purchase flow also passed on staging under the stated setup. However, security testing revealed the API can return order records belonging to other accounts—a risk requiring resolution before release approval per product security policy. Performance testing has not run, so no load capacity evidence exists. The 92% branch coverage reflects only executed code branches, not overall quality.

This statement clearly separates knowns, unknowns, and risk decisions.

## 12. Method for Auditing a Quality Claim

Whenever reading a report or hearing "the product is tested", ask:

### 12.1. Which Attribute Does the Claim Address?

Functional accuracy, performance, security, usability, accessibility, compatibility, reliability, or maintainability? Results only carry meaning for the specific attribute tested.

### 12.2. Which Test Type Produced the Evidence?

Unit, integration, E2E, security, performance, review, static analysis, or exploratory? Manual or automated? Never let a generic "tested" label obscure real scope.

### 12.3. Which Conditions Did the Tests Exercise?

Check inputs, states, roles, boundaries, error paths, environments, platforms, and dependencies. If only one happy path ran, bound conclusions to that path.

### 12.4. Were Expected Results Derived from Trustworthy Sources?

Did expectations come from approved requirements/contracts? Did tests reuse implementation logic to compute expected values? A flawed oracle renders PASS meaningless.

### 12.5. Was Observed Evidence Deep Enough?

Did tests check only UI or status codes? Did they verify persisted state, events, side effects, logs, traces, or metrics? Can assertions actually detect material discrepancies?

### 12.6. What Gaps or Limitations Exist?

List unrun tests, environment mismatches, mocked dependencies, flakiness, unrepresentative data, missing coverage, and open defects.

### 12.7. Does the Conclusion Exceed the Evidence?

Compare every sentence in the conclusion against recorded conditions and outcomes. Replace absolutes with scoped statements like "passed in checked staging scenarios" instead of "works flawlessly".

## 13. Combining Evidence by Risk

No single test type covers every risk. Assemble a portfolio of evidence mapped across quality attributes and test levels.

### 13.1. Illustrative Matrix

| Risk / Attribute | Unit / Component | Contract / Integration | System / E2E | Non-Functional / Operations |
|---|---|---|---|---|
| Wrong price calculation | Formulas, boundaries, rounding | Cross-service price mapping | Checkout total on purchase flow | Transaction anomaly monitoring |
| Duplicate charges | Idempotency logic | Retries, callbacks, contracts | Timeout and reconciliation flow | Duplicate transaction metrics, alerts |
| Unauthorized access | Policy logic | Middleware / API authorization | Cross-owner user flow | Security assessments / monitoring |
| Slow performance | Hot-function benchmarks | Inter-service latency | Journey workloads | Load / stress / soak tests |
| UI incompatibility | Component rendering | Compatible API schemas | E2E across browser matrix | Compatibility / accessibility tests |
| Fault recovery | Retry / state logic | Dependency timeouts / failures | Recovery journeys | Controlled recovery / chaos tests |

This matrix does not mandate tests in every cell. Teams pick activities by risk, architecture, cost, and acceptance criteria. Where a cell lacks evidence, document the rationale and residual risk.

### 13.2. Purposefully Combining Multiple Evidence Sources

Example for payments:

- Unit tests verify state transition rules.
- Contract tests verify request/response and callback schemas.
- Integration tests verify adapters, queues, and databases coordinate.
- E2E tests verify checkout journeys.
- Security tests verify authorization and callback signatures.
- Performance tests verify load and latency.
- Monitoring/reconciliation catches post-release discrepancies.

These activities are not wasteful duplication if each answers a distinct question—they form complementary evidence.

### 13.3. Prioritize by Risk, Not Ease of Measurement

Code coverage is easier to gather than usability or recovery metrics, yet ease of collection does not make coverage more important than all other attributes. Prioritize using:

- Failure likelihood.
- Impact severity.
- Affected users and transactions.
- Detectability before harm occurs.
- Recoverability.
- Legal, contractual, or policy obligations.

A high financial or security risk merits dedicated evidence even if harder to set up.

## 14. Common Inference Fallacies

| Fallacy | Why It Is Wrong | Accurate Framing / Evaluation |
|---|---|---|
| Unit tests PASS so the system works | Unit tests skip many integrations and configs | Unit logic passed; verify relevant boundaries |
| E2E PASS so zero bugs remain | E2E exercises selected flows and data only | Checked journeys passed under stated conditions |
| Functional PASS so the system is secure | Functional accuracy does not prove security controls | Run dedicated security tests and risk reviews |
| 100% code coverage means 100% quality | Coverage ignores assertion strength and oracles | Coverage shows only which code executed |
| Lots of automation means high quality | Scripts can be weak, flaky, or wrong-oracle | Assess bug-finding power, stability, and risk fit |
| Staging PASS means production PASS | Configs, load, data, and dependencies differ | State environment and pair with monitoring/canaries |
| Zero bugs found means zero bugs exist | Tests may miss branches or lack oracles | Report tested scope and unverified risks |
| One PASS proves stability | Does not check repeatability, load, or duration | Repeat runs or run endurance tests by risk |
| BLOCKED tests can count as PASS | No execution evidence exists | Log BLOCKED and track coverage gaps |
| Mock tests prove real providers work | Mocks mimic only programmed assumptions | Add contract/sandbox/live operational checks |
| Acceptance PASS means every user is happy | Criteria may miss user groups/contexts | Add usability/accessibility/user research |

## 15. Template for Scoped Test Conclusions

Use this template in test reports or release readiness reviews:

~~~text
SCOPE:
  Features / journeys / version evaluated

ATTRIBUTES:
  Functional / Security / Performance / Usability / ...

TEST TYPES AND LEVELS:
  E.g., automated integration tests, manual E2E, security assessment

CONDITIONS:
  Environment, data, roles, config, dependencies, timestamp

BASIS:
  Requirements / acceptance criteria / contracts / approved thresholds

EVIDENCE:
  Test IDs, outcomes, logs/traces, metrics, artifacts, linked defects

SUPPORTED CONCLUSIONS:
  What passed or failed within executed scope

LIMITATIONS:
  Untested conditions, platforms, branches, loads, or dependencies

RESIDUAL RISKS:
  Potential impacts and mitigating controls

DECISION / OWNER:
  Accountable decision maker and next actions
~~~

### 15.1. Conclusion Rewrite Example

**Overbroad statement:** "The app has been tested and quality is great."

**Scoped statement:** "Automated functional tests for login and happy-path purchase PASSED on staging build 4.2.1 using Chromium and the documented test dataset. Order-access security testing has one open high-severity defect; performance testing at target load has not run. Current evidence supports functionality for tested happy-path flows, yet does not support concluding security or performance targets are met."

## 16. Applied Exercises

### Exercise 1 — Analyzing Overbroad Claims

**Scenario:** A report states: "All E2E tests PASS, therefore the system has no defects." The E2E suite comprises three happy-path purchase scenarios on one browser using a payment sandbox.

Identify at least five limitations of this claim and rewrite an accurate statement.

**Suggested answers:**

- Covers only three happy-path journeys.
- Covers only one browser.
- Executed only on one specific build/environment.
- Sandbox does not replicate all production provider conditions.
- Zero evidence for rejections, pending states, timeouts, retries, authorization, or load.
- Testing cannot prove zero defects remain.

Accurate statement: "Three happy-path purchase journeys passed on the recorded browser and staging/sandbox environment. Failure paths, other platforms, security, and performance are not covered by these results."

### Exercise 2 — Choosing Complementary Evidence

**Scenario:** Unit tests for the shipping fee function PASS. Users report invoice totals differ from charged amounts.

Propose additional test types and observation points.

**Suggested answers:**

- Unit/boundary tests on fee rules and rounding.
- Component tests for pricing-to-order mapping.
- Contract/integration tests for payloads passed to payment.
- E2E tests covering checkout through invoice generation.
- Reconciling requests/responses, order records, invoice records, and sandbox transactions.
- Checking currency, time zone rules if applicable, taxes, discounts, and surcharges.

Unit PASS verifies only the isolated function; data must be verified as it flows and persists end-to-end.

### Exercise 3 — Coverage vs. Quality

**Scenario:** A module hits 100% line coverage, yet tests only assert the response is non-null. Can we conclude the module is thoroughly tested? Propose improvements.

**Suggested answers:**

No. Weak assertions pass even when values are wrong. Anchor expectations to requirements, assert exact values and states, add meaningful branch/condition checks, boundary data, and failure cases. Evaluate risk rather than chasing coverage percentages.

### Exercise 4 — Writing Scoped Reports

**Scenario:** A performance test ran 30 minutes on staging with 500 virtual users. p95 measured 1.8 seconds against a 2-second threshold. Spike loads, long soak, and production were not tested.

Write a non-exaggerated conclusion.

**Suggested answer:**

"In the 30-minute staging performance test with the documented 500-virtual-user workload, p95 measured 1.8 seconds, meeting the 2-second threshold. These results provide no evidence regarding spike loads, long-duration soak behavior, production sizing, or workloads outside the tested profile."

## 17. Self-Check Questions

**Q1.** Does a passing unit test prove the API integrates properly with the database?  
**A:** No. Unit tests may mock dependencies; boundary verification requires integration/contract tests.

**Q2.** Why doesn't a passing E2E test prove every logic branch is right?  
**A:** E2E runs only selected journeys and datasets; many branches, boundaries, and states remain unexercised.

**Q3.** Does passing functional testing prove a system is secure?  
**A:** No. Security requires dedicated verification of permissions, data protection, configurations, and security risks.

**Q4.** Does 100% line coverage mean every output was accurately asserted?  
**A:** No. Line coverage only tracks executed lines, not expected result accuracy or assertion strength.

**Q5.** What conclusion does a passing sandbox test support?  
**A:** Integration succeeded within tested sandbox behaviors and conditions; it does not prove full production behavior.

**Q6.** When a test is BLOCKED, can it be counted as PASS in reports?  
**A:** No. BLOCKED indicates missing evidence due to execution blockers; report the gap and risk clearly.

**Q7.** What must a strong quality conclusion include?  
**A:** Scope, attributes, test types/levels, conditions, basis, evidence, results, limitations, and residual risks.

## Takeaways

Never extrapolate quality from one test type to attributes or scopes that test type never evaluated. Unit, integration, system, E2E, and acceptance yield evidence at distinct boundaries; functional, security, performance, usability, and other non-functional types answer distinct quality questions. Static/dynamic, manual/automated, and coverage metrics each have their own limits.

Tie every conclusion to concrete requirements, test cases, data, environments, and evidence. Combine complementary verification sources by risk, disclose unexecuted items explicitly, and avoid absolutes like "zero bugs" or "100% quality". A good report does not merely say PASS or FAIL; it explains **what was proven within which scope, and what remains unknown**.
