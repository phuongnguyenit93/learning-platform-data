# Avoid Using Test Count, Assertion Count, or Coverage Percentage as the Sole Target

A project team reports that its test suite grew from 300 to 900 test cases and source code coverage reached 95%. The numbers look encouraging. Yet a critical payment flow still allows duplicate transactions when a callback is replayed. Many new tests only verify that a method was called, some assertions repeat the same check, and coverage percentages climbed mainly by executing simple initializers and getters.

This illustrates optimizing metrics instead of optimizing risk detection. Test counts, assertion counts, and coverage percentages are all useful in proper context. However, they do not prove that important requirements were checked, that expected results are accurate, or that tests can detect meaningful defects.

**The goal of testing is producing trustworthy evidence of product quality and risk.** Metrics help illuminate scope, trends, cost, and blind spots; they are not an independent destination. When a single number becomes the sole target, teams can polish the metric without improving fault-detection power.

This lesson belongs to the **Coverage and Metrics** chapter of the **VALIDATION_TESTING_FUNDAMENTALS** module. It examines limitations of test counts, assertion counts, and code coverage; how to read coverage dimensions; how to build balanced risk-driven metrics; how to spot metric gaming; and how to use numbers to decide next testing steps.

## 1. Learning Outcomes

After this lesson, you can:

1. Explain why test count, assertion count, and coverage percentage do not fully represent test quality.
2. Distinguish test count, assertion count, requirement coverage, code coverage, and risk coverage.
3. Recognize how metrics can be gamed or polished without increasing testing value.
4. Read line, statement, branch, condition, and function coverage within each metric's true limits.
5. Build coverage across requirements, risks, business flows, and critical data.
6. Combine coverage with mutation testing, defect trends, flaky rates, and feedback time.
7. Select metrics serving a concrete decision rather than collecting numbers just to report them.
8. Evaluate outcomes by feature criticality, defect impact, and actual evidence.
9. Design dashboards and improvement targets without incentivizing single-metric chasing.
10. Propose follow-up testing actions from blind spots surfaced by metrics.

## 2. Metrics Are Signals, Not the End Goal

A **metric** is a measurement describing an aspect of an activity or product. In testing, metrics can reflect suite size, executed scope, fault-detection power, stability, or execution cost.

Examples:

- How many test cases are in the suite?
- How many requirements have linked tests?
- How many conditional branches were executed?
- How many mutants did the tests detect?
- How many severe defects were caught pre-release?
- How many tests are flaky?
- How long does a pipeline take to return results?

Each question captures one aspect. No single metric answers them all.

### 2.1. Distinguishing Goal, Metric, and Target

| Concept | Meaning | Example |
|---|---|---|
| Goal | Outcome to achieve | Reduce duplicate transaction risk |
| Metric | Way to observe an aspect | Number of tests checking duplicate callbacks; mutation score of idempotency logic |
| Target | Agreed threshold or improvement direction | Zero known severe defects in duplicate-callback flows before release |

A target is useful only when it reflects the goal and is understood in context. A target like “coverage must hit 90%” can push teams to add tests for easy-to-cover code while leaving a high-risk branch uncovered.

### 2.2. Goodhart's Law in Test Measurement

A well-known management principle notes that when a measure becomes a target optimized directly, it can lose its original representativeness. In testing, when teams are evaluated solely by test count or coverage, they have an incentive to grow counts rather than fault-detection capability.

Examples:

- Splitting one test into ten near-identical tests to boost test count.
- Adding assertions on trivial properties to boost assertion count.
- Walking through simple code lines to boost line coverage.
- Removing hard-to-test code from the denominator without clear rationale.
- Skipping slow or flaky tests to keep dashboards green.

The answer is not to stop measuring. Use multiple signals, inspect evidence quality, and tie metrics to specific decisions.

## 3. Why Does Test Case Count Not Measure Quality?

Test count reflects nominal suite size. It does not reveal what each test checks, whether its expected result is trustworthy, or whether it can catch defects.

### 3.1. Many Tests Can Check the Same Behavior

Suppose 40 tests all send similar valid inputs and check for HTTP 200. Test count rises while boundary cases, access control, invalid data, and side effects remain unchecked.

One test can be cloned under different names:

- `createsOrderSuccessfullyForCustomerA`
- `createsOrderSuccessfullyForCustomerB`
- `createsOrderSuccessfullyForCustomerC`

If all three exercise identical state, logic, and expectations, adding clones adds less value than a single test checking concurrency or duplicate callbacks.

### 3.2. One Test Can Cover Multiple Major Risks

A well-designed end-to-end test can verify multiple boundaries: authentication, pricing, payment, data persistence, and event emission. A small test count does not imply small risk coverage.

Still, avoid packing too many independent behaviors into one giant test whose failures are hard to diagnose. Value lies in design and evidence, not step count.

### 3.3. Test Count Does Not Show Depth

A test asserting only that an object is non-null and a test verifying state transitions, persisted records, side effects, errors, and idempotency have very different depths. Both count as one test.

### 3.4. Skipped Tests May Still Appear in Totals

A report may show discovered, executed, passed, failed, skipped, and aborted counts. Looking only at total repository test cases hides how many actually produced evidence in that run.

Separate:

- **Discovered:** found by the runner.
- **Executed/started:** actually began running.
- **Passed:** completed with passing checks.
- **Failed:** hit assertion failures or execution errors.
- **Skipped/disabled:** not executed.
- **Aborted/blocked:** unable to complete due to impediments.

### 3.5. Useful Ways to Use Test Count

Test count can still help:

- Track suite growth over time.
- Spot sudden drops in test count after refactoring.
- Estimate execution cost.
- Compare test counts across types or modules.
- Spot unusual spikes in suite size.

Group by unit, integration, API, UI, performance, and other objectives. One aggregate total hides which risks the suite actually guards.

## 4. Why Does Assertion Count Not Measure Reliability?

An assertion checks a condition. Assertion count records how many checks were written or executed as counted by the framework; it does not tell whether expected values are right or conditions matter.

### 4.1. Assertions Can Be Redundant

~~~java
assertTrue(order != null);
assertNotNull(order);
assertEquals(true, order != null);
assertTrue(order.getId() != null);
assertNotNull(order.getId());
~~~

Several assertions repeat the exact same check. They inflate counts without expanding evidence materially.

### 4.2. Assertions Can Check Unimportant Details

A payment test checking only the response class name or a debug string can contain many assertions while missing:

- Miscalculated amounts.
- Double-recorded transactions.
- Wrong booking state transitions.
- Leaked tokens or sensitive data.

Counts do not reflect condition importance.

### 4.3. Weak Assertions Allow False Passes

Example:

~~~java
assertNotNull(response);
assertTrue(response.getStatusCode() >= 200);
~~~

If the API returns 500, checking only `>= 200` still lets the test pass. Assertions must encode contract-accurate expected results.

### 4.4. One Assertion Can Verify a Deep Property

A single assertion can verify an exact order total, uniqueness across a collection, or an invariant preserved across multiple operations. Depth cannot be judged by assertion count.

### 4.5. Reviewing Assertions for Quality

Ask:

- Do expected values come from requirements or get copied from actual output?
- Can the condition detect a meaningful defect?
- Do assertions verify the required contract and states?
- Are side effects or forbidden outcomes checked?
- When it fails, do messages help diagnose the cause?
- Are assertions duplicated or contradictory?

## 5. What Does Code Coverage Percentage Tell Us?

**Code coverage** measures which code executed during a run or suite under a specific definition. Coverage helps find unexecuted code and prompt questions about test scope.

For instance, 80% line coverage generally means 80% of lines included in the tool's denominator ran at least once in measured runs.

It does NOT mean:

- 80% of requirements were tested.
- 80% of defects were found.
- 80% of logic was proven right.
- 80% of risks are controlled.
- 80% of input combinations were tried.

### 5.1. Basic Coverage Formula

Coverage = (covered elements / total counted elements) x 100%.

For example, 100 counted lines with 80 executed lines: 80% line coverage.

Know exactly which elements count, how the tool measures, what code is excluded, and which suites produced the data. If the denominator shifts, percentages change even when tests do not.

### 5.2. Coverage Only Records Execution

If a test walks through a line without verifying its output, coverage still goes up. Coverage tools do not judge whether assertions are meaningful.

~~~java
@Test
void calculatesDiscount() {
    calculator.discount(100_000, 10);
}
~~~

The test calls the method and runs the discount calculation. Without assertions, it proves nothing about correctness, yet the coverage tool marks those lines executed.

### 5.3. 100% Coverage Does Not Mean Zero Defects

A test can run every line while:

- Using only normal inputs.
- Skipping error branches.
- Not verifying persisted data.
- Ignoring event ordering.
- Ignoring concurrency.
- Ignoring security boundaries.
- Using wrong expected values or weak assertions.

High coverage evidences execution scope under one definition, not a quality certificate.

## 6. Distinguishing Types of Code Coverage

Different coverage types observe different aspects. Never call all of them “coverage” without stating the type.

| Type | What does it measure? | Common blind spot |
|---|---|---|
| Statement coverage | Whether statements executed | Can run statements without checking outputs |
| Line coverage | Whether code lines executed | One line may hold multiple expressions or branches |
| Function/method coverage | Whether functions/methods were called | Hides internal paths |
| Branch coverage | Whether decision branches (true/false) ran | Does not cover all condition combinations |
| Condition coverage | Whether each sub-condition took true and false | Does not guarantee all branch combinations |
| Path coverage | Whether execution paths ran | Path counts explode or become infinite via loops |
| MC/DC | Whether each sub-condition independently alters the decision | Effort-intensive; requires explicit conditions and decisions |

### 6.1. Statement and Line Coverage

~~~java
int fee(int amount) {
    if (amount > 100_000) {
        return 0;
    }
    return 10_000;
}
~~~

A test with `amount = 150,000` runs `return 0`, leaving `return 10,000` unexecuted. Line/statement coverage is incomplete.

### 6.2. Branch Coverage

To cover both branches of the condition, include at least one test entering true and one entering false:

~~~java
assertEquals(0, fee(150_000));
assertEquals(10_000, fee(80_000));
~~~

This is a simple illustration. Branch coverage alone does not prove the 100,000 threshold is right at the boundary. Add tests at `amount = 100,000` and adjacent values per requirements.

### 6.3. Condition Coverage

With a compound condition:

~~~java
if (isMember && hasValidCoupon) {
    applyDiscount();
}
~~~

Condition coverage checks whether `isMember` and `hasValidCoupon` each took both `true` and `false`. Achieving condition coverage alone does not ensure all combinations ran or that each condition independently flipped the decision.

### 6.4. Path Coverage

When a method contains multiple branches and loops, execution paths can grow exponentially. Some programs have a huge finite path count; others have loops producing practically unbounded paths.

Hence 100% path coverage is rarely feasible. Choose paths by risk, boundary conditions, states, and key combinations.

### 6.5. MC/DC and High-Assurance Systems

Modified Condition/Decision Coverage (MC/DC) checks whether each sub-condition can independently alter the decision result. This technique appears in domains with strict assurance standards. It requires careful test design and cannot replace understanding requirements, data coupling, or broader system risks.

## 7. Coverage Is Not Only Code Coverage

To understand how well a test suite protects the product, inspect multiple coverage dimensions.

### 7.1. Requirement Coverage

Tracks which requirements or acceptance criteria have linked tests and their execution status.

Example:

| Requirement | Linked test | Status |
|---|---|---|
| R-01: valid customer creates booking | TC-01, TC-02 | Pass |
| R-02: declined payment does not confirm booking | TC-03 | Pass |
| R-03: duplicate callback creates no second transaction | TC-04 | Not run |
| R-04: cross-tenant user cannot read booking | TC-05 | Fail |

Requirement coverage highlights gaps in demanded behavior. A requirement having a linked test does not prove full verification; check whether expected results are right and tests actually ran.

### 7.2. Risk Coverage

Risk coverage tracks whether identified risks have corresponding test controls and how strong the evidence is.

Examples:

- Duplicate transaction risk: idempotency and duplicate-callback tests.
- Data leak risk: authorization, tenant isolation, and masking tests.
- Lost booking risk: persistence, retry, and recovery tests.
- Miscalculation risk: boundary, rounding, and currency tests.

Small code with large financial impact may deserve higher priority than large modules with minor impact.

### 7.3. Feature and Workflow Coverage

Tracks key features and end-to-end flows checked:

- Registration and authentication.
- Search and reservation.
- Payment and refunds.
- Booking cancellation and modification.
- Role/tenant authorization.

Workflow coverage spots cases where individual steps were tested yet interactions among them were never verified.

### 7.4. Data and State Coverage

Evaluates data classes, states, and state transitions:

- `ACTIVE`, `LOCKED`, `DISABLED`.
- `PENDING`, `CONFIRMED`, `CANCELLED`, `EXPIRED`.
- Payment `APPROVED`, `DECLINED`, `TIMEOUT`, `UNKNOWN`.
- Empty, missing, boundary, huge, and malformed data.
- Duplicates, concurrency, and event ordering.

State coverage is especially helpful for workflows and event-driven systems.

### 7.5. Platform and Configuration Coverage

Evaluates platforms, browsers, devices, OSes, database versions, feature flags, and risk-relevant configurations.

You do not need every configuration combination when cost is prohibitive. Select representative, high-risk, and historically bug-prone combinations.

## 8. Evaluating Coverage by Risk

Coverage should answer: **which major risks have strong evidence, which risks have gaps, and what should we test next?**

### 8.1. Identifying Risks

For each feature or failure mode, assess:

- **Likelihood:** probability of occurring.
- **Impact:** severity of consequences if it happens.
- **Exposure:** affected user base or asset scope.
- **Detectability:** likelihood of noticing before harm occurs.

Use a matrix or qualitative scale. Precise numerical formulas are unnecessary when data is sparse. What matters is shared team understanding and consistent application.

### 8.2. Priority Ranking Example

| Risk | Likelihood | Impact | Testing priority |
|---|---|---|---|
| Duplicate payment callback creates duplicate transaction | Medium | Very high | Very high |
| Wrong color on rarely used icon | Low | Low | Low |
| Cross-tenant user reads booking | Low to medium | Very high | Very high |
| Alignment glitch on secondary screen | Medium | Low | Medium/low |
| Fee rounding off by one minor currency unit | Medium | High | High |

This matrix is a qualitative example. Teams should weigh usage scale, detectability, mitigations, and organizational risk tolerance.

### 8.3. Assessing Depth of Evidence

Never write just “risk has tests.” Classify:

- **No test:** not yet designed or linked.
- **Test exists, unrun:** test exists without run evidence.
- **Executed, insufficient:** test checks only partial conditions.
- **Executed and passing:** expected behavior verified within stated scope.
- **Failing:** deviation requiring investigation.
- **Blocked/inconclusive:** cannot conclude yet.

This stops dashboards from equating written tests with executed tests delivering evidence.

### 8.4. Do Not Allocate Effort Purely by Lines of Code

A short snippet may enforce access control or transfer money; a long file may merely format reports. Line counts do not reflect business impact.

Prioritize coverage and effort by assets, flows, failure modes, and consequences.

## 9. Using Mutation Testing to Evaluate Test Strength

Code coverage tells you code ran. **Mutation testing** introduces small intentional code changes (mutants) to see whether the suite catches them.

Original code example:

~~~java
boolean canRefund(Payment payment) {
    return payment.status() == APPROVED;
}
~~~

A mutant may flip the comparison:

~~~java
boolean canRefund(Payment payment) {
    return payment.status() != APPROVED;
}
~~~

If tests still pass on the mutant, the suite may not adequately check properties tied to that condition.

### 9.1. Mutation Score

A common calculation:

Mutation score = (mutants killed by tests / evaluable mutants) x 100%.

Behaviorally equivalent mutants cannot be distinguished by tests; unrunnable or uncompilable mutants also require separate tool classification. Understand the denominator before comparing scores.

### 9.2. Mutation Testing Complements Coverage

Examples:

- 95% line coverage, 30% mutation score: lots of code executes, yet many wrong changes go undetected.
- 70% line coverage, high mutation score on core logic: tested core parts are checked deeply, yet some code remains unexecuted.

The two numbers do not replace each other; they prompt different questions.

### 9.3. Limitations of Mutation Testing

- Can be slow to run.
- Mutant counts and operator sets shape scores.
- Equivalent mutants are hard to classify.
- High scores do not prove requirement completeness.
- Mutations in trivial code add noise.

Focus mutation testing on high-risk business logic, authorization, pricing, and state transitions. It is unnecessary to run across the entire repository on every pipeline.

## 10. Additional Metrics for Viewing Test Quality

A balanced metric set can combine:

| Group | Metrics | Questions answered |
|---|---|---|
| Scope | Requirement/risk coverage | Which risks lack tests? |
| Execution | Executed, passed, failed, skipped | Which tests actually ran? |
| Depth | Branch coverage, mutation score | Do tests distinguish wrong behavior? |
| Outcomes | Defects by severity, escaped defects | Which bugs were caught where? |
| Stability | Flaky rate, rerun rate | Are results reliable and repeatable? |
| Speed | Pipeline duration, feedback time | How fast does the team get feedback? |
| Maintenance | Test repair time, obsolete tests | What does maintaining the suite cost? |
| Effectiveness | Defect detection yield by risk | Which defect types is effort catching? |

Do not collect every metric from day one. Pick those serving an active decision.

### 10.1. Defect Detection and Escaped Defects

Track defects discovered across stages:

- Development/unit.
- Integration/system.
- Acceptance/UAT.
- Production.

Production escapes can reveal gaps in test basis, coverage, environments, or reviews. Never judge a team solely from raw counts; consider severity, exposure, change complexity, and detection opportunities.

### 10.2. Flaky Rate

A flaky test yields inconsistent outcomes when product code and test basis have not changed. Track:

- Percentage of tests requiring reruns.
- Percentage of tests flipping pass/fail across runs.
- Open flaky test count.
- Time from detection to fix.

A high-coverage suite with many flaky tests delivers noisy signals. Automatic reruns keep pipelines moving, but must never erase initial failure traces.

### 10.3. Test Execution Time

Run time governs feedback cadence. Break down by suite and test type:

- Unit tests should give fast feedback for frequent runs.
- Integration tests take more time and environment resources.
- UI/E2E tests can run slower and should be targeted.

Never cut duration by dropping high-risk tests just to hit a pipeline target. Layer suites, parallelize safely, optimize fixtures, and remove duplicate tests.

### 10.4. Defect Detection Yield

Defects found per testing hour can inform exploratory activity efficiency. Yet it can incentivize logging trivial bugs while neglecting a severe, hard-to-reproduce risk.

Also inspect severity, impact, novelty, and risk coverage; never rank testers by defect count alone.

## 11. Designing Dashboards That Discourage Metric Chasing

Dashboards should support decisions, not just showcase big numbers.

### 11.1. Tie Every Metric to a Question

Examples:

| Management question | Appropriate metric | Potential action |
|---|---|---|
| Which payment flows lack protection? | Risk coverage for payment workflows | Add duplicate-callback/timeout tests |
| Which tests yield no evidence? | Executed/skipped/blocked counts | Restore environments or fix wrong filters |
| Where does code run with weak tests? | Branch coverage paired with mutation | Add expected checks for key branches |
| Is the pipeline signal unstable? | Flaky rate and rerun rate | Investigate races, clocks, shared data |
| Where is feedback too slow? | Duration by suite | Optimize fixtures and tier suites |
| Where are severe defects escaping? | Escaped defects by severity and phase | Analyze test-basis gaps |

### 11.2. Display Denominators and Definitions

Never display “92% coverage” without:

- Coverage type.
- Tool and version.
- Measured build/commit.
- Module scope.
- Excluded files or code.
- Denominator.
- Suites executed.

Two reports both showing 92% can measure completely different scopes.

### 11.3. Track Trends, Not Just Snapshots

A single-point metric can shift due to denominator, suite, or configuration changes. Track build-over-build trends and annotate major changes:

- Adding new modules.
- Switching coverage tools.
- Excluding generated code.
- Moving tests between suites.
- Changing test selection.

### 11.4. Stratify by Risk and Test Type

Aggregate dashboards should allow drilling down by:

- Module/service.
- Business workflow.
- Risk level.
- Unit/integration/API/UI/performance/security.
- Requirement or acceptance criterion.
- Defect severity.

An aggregate percentage can obscure an untested critical module.

### 11.5. Avoid Individual Leaderboards on Raw Metrics

Individual test counts or defect counts do not reflect difficulty, risk, ownership scope, or evidence quality. Use metrics to improve systems and workflows, not drive volume gaming.

## 12. Example: Two Suites with Identical Coverage but Different Value

Suppose two suites for a pricing service both achieve 90% line coverage.

| Aspect | Suite A | Suite B |
|---|---|---|
| Test count | 120 | 65 |
| Line coverage | 90% | 90% |
| Branch coverage in discount logic | 50% | 100% |
| Threshold boundary tests | Missing | Present |
| Currency/rounding | VND integers only | Multiple currencies and scales |
| Payment timeout | Absent | Present |
| Mutation score on pricing logic | 25% | 78% |
| Flaky rate | 8% | 1% |

Suite A has more tests, yet Suite B delivers deeper evidence for selected risks. That does not automatically prove Suite B is flawless; still check requirement coverage, data, environments, and actual defects.

### 12.1. Decisions from Data

If top risks are rounding errors and duplicate payment callbacks, the team should:

1. Check requirement coverage for rounding rules.
2. Add boundary tests for thresholds and currency units.
3. Verify idempotency and duplicate callbacks at the right layer.
4. Investigate flaky tests to restore trust.
5. Run mutation testing on pricing and payment state logic.

There is no need to target increasing test count from 120 to 150 before closing these gaps.

## 13. Anti-Patterns in Managing Coverage and Metrics

### 13.1. Chasing Coverage Percentages

Teams add tests for getters, setters, or easy lines to hit thresholds while critical branches stay untested.

**Fix:** use coverage to find unexecuted code, then assess by risk and requirements. Never force identical targets on all modules regardless of role.

### 13.2. Chasing Test Count

Splitting tests, cloning tests, or adding tests lacking clear expectations to raise counts.

**Fix:** evaluate tests by goal, independence, expected results, and protected risk. Track tests actually executed, not just files or methods.

### 13.3. Chasing Assertion Count

Adding redundant checks or irrelevant assertions.

**Fix:** review assertion quality, expected-result sources, and failure messages. Assertion counts have limited statistical value.

### 13.4. Dropping Code from the Denominator to Polish Reports

Excluding hard-to-test files or modules without an agreed technical rationale.

**Fix:** publish exclusion rules, review denominator changes, and report excluded code separately.

### 13.5. Reporting Only Pass Rate

High pass rates can result from skipping failing tests, not running tests, wrong expected results, or weak checks.

**Fix:** display discovered, executed, passed, failed, skipped, blocked, and flaky counts; investigate unrun tests.

### 13.6. Auto-Rerunning to Hide Flaky Tests

Pipelines rerun until green and report only the final attempt.

**Fix:** retain initial outcomes, log reruns, track flaky rates, and schedule root-cause fixes.

### 13.7. Applying Rigid Targets to Every Team

One uniform coverage threshold rarely fits modules with varying risks and architectures.

**Fix:** set risk-based guardrails, explain exceptions, and review evidence quality.

## 14. Process for Using Metrics to Decide Next Testing Steps

1. **Define the decision:** do we need to know which risks lack testing, why pipelines are slow, or why defects escaped?
2. **Choose relevant metrics:** requirement coverage, branch coverage, mutation score, flaky rate, or defect trends.
3. **Verify definitions:** denominators, data sources, builds, and scopes.
4. **Stratify by risk:** prioritize high-impact features, assets, and failure modes.
5. **Cross-check evidence:** confirm tests really ran, expected results are right, and assertions are meaningful.
6. **Find blind spots:** unverified branches, states, data, roles, platforms, or integrations.
7. **Select actions:** add tests, fix tests, fix environments, investigate defects, or revise requirements.
8. **Remeasure after changes:** check whether risk fell, not just whether percentages rose.
9. **State limitations:** note what remains untested and persisting assumptions.

### 14.1. Decision Example

A dashboard shows branch coverage dropped from 82% to 75% after adding a new module. Before demanding higher coverage:

- Check whether the denominator grew due to the new module.
- Inspect which code owns the unexecuted branches.
- Assess risks of the new module.
- Check requirement and risk coverage.
- Pick tests to add based on critical branches and failure modes.

A percentage drop may reflect newly added scope rather than declining quality in existing tests.

## 15. Practice Exercises

### Exercise 1 – Rising Test Count

A suite grows from 200 to 500 tests, yet all new tests check the exact same response status. Can we conclude quality improved?

**Answer:** No. Test count increased without evidence that new risks or behaviors are checked. Inspect objectives, expected results, and test independence.

### Exercise 2 – 100% Coverage

A module hits 100% line coverage while some tests lack assertions. What is proven and what is not?

**Answer:** Code executed under the line coverage definition. It does not prove outputs or states are right, requirements are covered, or defects will be caught.

### Exercise 3 – Assertion Count

A test has 25 assertions, 20 of which verify the same non-null condition. How should it be reviewed?

**Answer:** Identify which assertions add independent evidence, strip duplicates, and add meaningful checks on expected values, state, and side effects.

### Exercise 4 – Picking Metrics for a Risk

The risk is duplicate payment callbacks creating two transactions. Which evidence would you inspect?

**Hint:** Requirement/risk coverage, idempotency tests, state transitions, database records, event counts, mutation tests on deduplication logic, and defect history.

### Exercise 5 – Interpreting Coverage Changes

Line coverage drops after adding substantial new code. Should the team be told to add tests until the old percentage returns?

**Answer:** Not yet. First inspect the denominator, new code, risks, and requirements. Pick tests targeting critical gaps rather than optimizing percentages blindly.

### Exercise 6 – High Pass Rate with Rising Production Defects

A suite has a 99% pass rate, yet severe defects still escape to production. List possibilities to investigate.

**Hint:** Missing test basis, wrong expected results, coverage targeting the wrong risk dimensions, weak assertions, untested integrations, test data/environments differing from production, or incomplete test execution.

### Exercise 7 – Flaky Tests

A test passes 7 times and fails 3 times on the same build. The dashboard records only the final passing run. What must change?

**Answer:** Retain all attempt outcomes, classify flakiness, track rerun rates, and investigate shared state, timing, races, dependencies, or unseeded randomness.

### Exercise 8 – Designing a Dashboard

Pick at most five metrics to answer: “Do critical risks have trustworthy evidence yet?”

**Hint:** Risk coverage by severity, requirement coverage of critical flows, executed/pass/blocked counts, mutation score for core logic, and escaped defects by severity/phase. Specify scope and denominators.

### Exercise 9 – Turning Metrics into Action

Authorization branch coverage is low, yet overall line coverage is 96%. What is the next action?

**Answer:** Identify unexecuted role/tenant/ownership branches, assess security impact, design allow/deny and cross-tenant access tests, then verify state and confirm no data leaks.

## 16. Checklist for Using Coverage and Metrics

- [ ] Quality goal or supported decision is explicitly stated.
- [ ] Test count is distinguished from tests actually executed.
- [ ] Assertion count is not used as a proxy for testing depth.
- [ ] Every coverage report states coverage type and denominator.
- [ ] Exclusions and scope changes are disclosed.
- [ ] Code coverage is read alongside requirement, workflow, state, and risk coverage.
- [ ] Tests have reliable expected results and meaningful assertions.
- [ ] High risks have appropriate tests and evidence.
- [ ] Mutation testing is considered for core logic.
- [ ] Defect trends and escaped defects are analyzed by severity and phase.
- [ ] Flaky rate and reruns are fully recorded.
- [ ] Execution duration is weighed alongside suite value and risk level.
- [ ] Dashboards track trends and break down by module/risk.
- [ ] Individuals are not ranked by raw test counts or defect counts.
- [ ] Targets have rationale, exceptions are explained, and metric polishing is discouraged.
- [ ] Every metric prompts a specific question or action.
- [ ] Conclusions disclose blind spots and unverified areas.

## 17. Key Takeaways

**Test counts, assertion counts, and coverage percentages are useful signals, not the sole objective of testing.** Test count describes size, assertion count describes framework-counted checks, and code coverage describes executed code. None by itself proves expected results are right, requirements are protected, or defects will be caught.

Read coverage by exact type and denominator; pair it with requirement, workflow, state, and risk coverage. Assess depth via assertion quality, critical branches, mutation testing, and defect-detection capability. Also track flaky rates, escaped defects, feedback time, and maintenance cost to understand both reliability and operational efficiency.

Every metric should serve a question and drive an action. Prioritize high-impact risks, preserve evidence of tests that actually ran, disclose limitations, and never tweak expectations or shrink scope solely to polish a dashboard. Testing quality is shown by how much uncertainty is reduced and how reliably meaningful deviations are caught—not by a single standalone number.
