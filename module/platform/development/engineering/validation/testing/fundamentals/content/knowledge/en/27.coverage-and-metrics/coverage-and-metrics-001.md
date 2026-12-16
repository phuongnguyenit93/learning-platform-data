# Coverage Must Be Tied to a Specific Object or Criterion

## Learning Objectives

A report stating “test coverage reached 90%” sounds clear, yet that number is meaningless without knowing 90% of what object: requirements, acceptance criteria, source code statements, conditional branches, data, APIs, configurations, or business risks. Two teams can both report 90%, while one is measuring the number of test cases executed and the other is measuring source code statement coverage. The two numbers cannot substitute for each other.

Coverage indicates the extent to which an object or criterion has been reviewed, had tests designed for it, executed, or verified. To use metrics for decision-making, you must clearly define the measurement object, applicable scope, counting unit, denominator, condition for being considered covered, and evidence status.

In software testing fundamentals, coverage supports evaluating how thoroughly requirements, rules, source code, data, integration interfaces, and risks have been checked. It must be read alongside PASS/FAIL results, defects, severity, and what remains untested.

After this lesson, learners can:

- Distinguish coverage of requirements, test cases, source code, data, interfaces, configurations, and risks.
- Select the measurement object and coverage criteria appropriate for the testing goal.
- Define the denominator, numerator, applicable scope, and exclusion rules.
- Distinguish designed coverage, executed coverage, and verified-passing coverage.
- Calculate and interpret coverage metrics without equating them with pass rate.
- Use traceability to link requirements, acceptance criteria, test cases, and evidence.
- Evaluate coverage by risk and identify critical gaps.
- Report metric limitations and propose next testing actions.

## 1. What Is Coverage and Why Must the Object Be Specified?

**Test coverage** describes the portion of a set of objects or criteria within scope that has been checked according to a defined rule. A coverage number can only be interpreted when the reader knows:

1. **Object:** which requirements, criteria, statements, branches, APIs, data, or risks are being measured?
2. **Scope:** which product version, component, platform, environment, and time window?
3. **Counting unit:** one requirement, one acceptance criterion, one branch, one endpoint, or one risk scenario?
4. **Denominator:** what total number of objects is considered applicable within scope?
5. **Coverage condition:** is a linked test enough, must the test have run, or must passing evidence exist?
6. **Exclusions:** which objects are not applicable and what is the justification for excluding them?

A general formula is:

\[
\text{Coverage} =
\frac{\text{number of objects meeting the coverage criterion}}
{\text{total number of applicable objects in scope}}
\times 100\%
\]

The formula is simple, but “meeting the coverage criterion” must be defined per coverage type. For requirement coverage, a requirement with a linked test may be considered to have test design. For verified requirement coverage, a linked test alone is insufficient; mandatory criteria must have been executed and passed.

### 1.1. One Number Does Not Represent Every Type of Coverage

For example:

- 95% of test cases executed does not prove 95% of requirements have been verified.
- 90% statement coverage does not prove all conditional branches have been checked.
- 100% of requirements having linked tests does not prove all tests have run or PASSED.
- 100% of endpoints called does not prove access control and every response contract are correct.
- 100% of scenarios run does not prove the tests are sensitive enough to detect defects.

Therefore, reports should name metrics specifically, such as “requirement design coverage,” “branch coverage,” or “risk scenario execution coverage,” rather than merely writing “coverage.”

### 1.2. Coverage Is Evidence of Scope, Not Proof of Defect Absence

High coverage may show that the team checked many objects against the chosen criteria. However, tests may use wrong expected results, unrepresentative data, or weak assertions. A line of code may have executed without its result being verified. A requirement may be linked to a test that only checks the happy path.

Coverage should be read together with:

- Quality of test design and oracle.
- PASS/FAIL/BLOCKED/NOT RUN results.
- Severity and likelihood of risks.
- Detected defects and open defects.
- Representativeness of data and environment.
- Limitations of test scope.

## 2. Define Scope Before Calculating

Before calculating any percentage, lock down the scope and object. If the denominator changes between reports, the percentage can rise even without additional testing.

### 2.1. Select the Product and Version

Specify clearly:

- Product, service, or module.
- Build, commit, or release.
- Components included in scope.
- Relevant environments and configurations.
- Time window or execution/run.

For example, statement coverage of build A should not be directly compared with build B if source scope, generated code, or exclusion rules changed without explanation.

### 2.2. Identify the Set of Applicable Objects

Not every object applies to every product or run. For instance, a feature supporting only desktop browsers does not mean mobile tests are missing if mobile is outside the approved scope. However, exclusions must be justified and recorded.

Separate clearly:

- **In scope:** must be considered in this evaluation.
- **Out of scope:** outside the agreed scope.
- **Not applicable (N/A):** not meaningful to apply to a specific product or configuration.
- **Unknown:** not yet determined whether applicable.

Do not use N/A to hide hard-to-test objects. N/A requires a reason, an approver, and the applicable scope.

### 2.3. Lock the Denominator Using a Consistent Rule

For example, if this month’s requirement coverage report removes 5 requirements because they are “not ready,” then puts them back into the denominator next month, the percentage may drop even though the number of tests is unchanged. Reports must record denominator changes and their reasons.

When requirements are added, removed, merged, or split, update traceability and retain history. Do not compare percentages while ignoring scope changes.

## 3. Common Types of Coverage

Each type answers a different question. Choose metrics based on the decision-making goal.

| Coverage type | Object measured | Core question |
| --- | --- | --- |
| Requirement coverage | Functional/non-functional requirements | Which requirements have tests or have been verified? |
| Acceptance-criteria coverage | Acceptance criteria | Which specific conditions have been checked? |
| Test-case execution coverage | Planned test cases | How many tests were actually executed? |
| Code coverage | Statements, branches, conditions, functions | Which parts of the code were executed? |
| Data coverage | Partitions, boundaries, data combinations | Which data classes have been checked? |
| Interface coverage | Endpoints, operations, contracts, responses | Which interfaces and contract variants have been checked? |
| Configuration/platform coverage | Browsers, OSes, devices, configurations | Which environment combinations have been verified? |
| Risk coverage | Risks and impact scenarios | Which risks have test measures with sufficient evidence? |

There is no need to report every metric for every project. Choose those that help answer specific quality and risk questions.

## 4. Requirement Coverage and Acceptance-Criteria Coverage

Requirement coverage indicates whether requirements are linked to testing activities. Acceptance-criteria coverage goes deeper into the verifiable conditions of each requirement.

### 4.1. Requirement Design Coverage

A requirement counts as having test design when at least one test case is explicitly linked to it. Formula:

\[
\text{Requirement design coverage} =
\frac{\text{number of requirements with linked tests}}
{\text{total applicable requirements}}
\times 100\%
\]

This metric answers: “Do in-scope requirements have a test plan yet?” It does not prove tests have run or passed.

### 4.2. Acceptance-Criteria Coverage

One requirement can have multiple acceptance criteria. For example, a discount code requirement might include:

- Valid code is accepted.
- Expired code is rejected.
- Code ineligible for the order is rejected.
- Single-use code cannot be reused.
- Order total is calculated correctly after the discount.

If there is only a test for the valid code case, the requirement has a linked test, yet acceptance-criteria coverage remains low.

Use each criterion as the counting unit when the conditions are independently meaningful and verifiable.

### 4.3. Execution Coverage and Verified Coverage

To avoid equating design with evidence, three metrics can be reported:

- **Designed:** the criterion has linked tests.
- **Executed:** mandatory tests for the criterion have run and produced actual results.
- **Verified/pass:** mandatory tests and related assertions have passed according to verification rules.

A FAIL test still proves the criterion was executed, though not that the criterion passed. An ABORTED test may produce partial evidence but should not automatically count as fully executed.

### 4.4. Traceability Matrix

A traceability matrix links requirements, criteria, test cases, and evidence:

| Requirement | Acceptance criterion | Test ID | Execution | Result |
| --- | --- | --- | --- | --- |
| REQ-SHIP | Fee below threshold is calculated correctly | SHIP-01 | RUN-101 | PASS |
| REQ-SHIP | At threshold receives free shipping | SHIP-02 | RUN-101 | PASS |
| REQ-SHIP | Above threshold receives free shipping | SHIP-03 | Not run yet | NOT RUN |
| REQ-PAY | Retry with same key does not create duplicate transaction | PAY-04 | RUN-101 | FAIL |

The matrix exposes gaps: a requirement may have tests, yet one criterion has not run or one test has uncovered a defect.

## 5. Test-Case Execution Coverage and Execution Statuses

This metric is commonly used in run or release reports:

\[
\text{Test execution coverage} =
\frac{\text{number of test cases completed execution}}
{\text{total applicable planned test cases}}
\times 100\%
\]

The team must define “completed execution.” Tests with a PASS or FAIL verdict may count; SKIPPED, NOT RUN, and tests ABORTED before completion do not count as completed. If a test is BLOCKED after partial execution, record its status and counting rule separately.

For example, given 50 test cases in scope:

- 35 PASS.
- 5 FAIL.
- 4 SKIPPED.
- 2 ABORTED before the final assertion.
- 2 BLOCKED.
- 2 NOT RUN.

If the convention counts only PASS and FAIL as completed, execution coverage is 40/50 = 80%. The pass rate among tests with a verdict is 35/(35+5) = 87.5%. The two percentages answer different questions:

- 80%: how many tests reached a completed verdict?
- 87.5%: among tests with a verdict, how many passed?

Do not count SKIPPED or ABORTED as PASS. Do not use pass rate as a substitute for execution coverage.

## 6. Code Coverage: Statement, Branch, and Condition

Code coverage is typically collected by instrumentation tools when running unit or component tests. It shows which parts of the code were executed in a run or test suite.

### 6.1. Statement Coverage

Statement coverage measures the ratio of executed executable statements to total executable statements in scope:

\[
\text{Statement coverage} =
\frac{\text{number of executed statements}}
{\text{total executable statements}}
\times 100\%
\]

Example:

~~~python
def shipping_fee(total):
    if total >= 500_000:
        return 0
    return 30_000
~~~

If only a test with `total = 600,000` is run, the `return 0` statement executes, while the `return 30,000` branch has not run. Statement coverage will not reach 100%.

### 6.2. Branch Coverage

Branch coverage measures the outcome branches of conditional decisions, such as True and False branches:

\[
\text{Branch coverage} =
\frac{\text{number of executed branches}}
{\text{total branches in scope}}
\times 100\%
\]

In the example above, at least one test with `total >= 500,000` and one test with `total < 500,000` are needed to execute both branches.

### 6.3. Condition Coverage

A decision may contain multiple sub-conditions. Condition coverage measures whether each sub-condition has taken both True and False values.

Example:

~~~python
if is_member and cart_total >= 500_000:
    apply_discount()
~~~

There are two conditions: `is_member` and `cart_total >= 500_000`. The test suite needs to make each condition evaluate to True and False. Testing only the overall True and False branches may not make every sub-condition take both values.

### 6.4. MC/DC and Path Coverage

Modified Condition/Decision Coverage (MC/DC) requires demonstrating that each sub-condition can independently alter the decision outcome while other conditions are held appropriately. MC/DC is useful in systems with high assurance requirements, though it requires careful test design.

Path coverage examines execution paths through the program. The number of paths can grow rapidly due to loops, branches, and state; for many systems, covering all paths is infeasible. Representative paths should be chosen based on risk.

### 6.5. 100% Statement Coverage Does Not Equal Good Tests

A test can execute every statement without checking results. For example, calling a function and verifying only “no exception thrown” can achieve high statement coverage without checking amounts, state, or side effects.

Code coverage should be used to find unexecuted code and support test design review. It does not replace requirement coverage, branch/condition analysis, or oracle evaluation.

## 7. Data Coverage: Partitions, Boundaries, and Combinations

Data coverage measures which input classes or values are checked according to the test design strategy.

### 7.1. Equivalence Partition Coverage

Divide the input domain into partitions where values in the same partition are expected to be handled similarly. For example, valid age from 18 to 65:

- Below 18: invalid.
- From 18 to 65: valid.
- Above 65: invalid.

Given three applicable partitions, testing one representative value in each shows the classes were checked. However, it does not cover boundary values.

### 7.2. Boundary-Value Coverage

Defects frequently appear at boundaries. For the range 18 to 65, notable values are 17, 18, 19, 64, 65, and 66. Specify lower/upper boundaries and values just below, at, and just above each boundary.

### 7.3. Combination Coverage

Multiple input factors can combine: role, account status, payment method, delivery region. Testing all combinations may be too large. Pairwise or combinatorial testing can cover selected combinations, but you must identify which interaction risks might be missed.

### 7.4. Data Matrix Example

| Variable | Partition/value | Criterion |
| --- | --- | --- |
| Order total | Below threshold | Charge standard fee |
| Order total | At threshold | Apply free shipping |
| Order total | Above threshold | Apply free shipping |
| Member | Yes | May qualify for promotion |
| Member | No | Member promotion does not apply |

Data coverage must specify the number of partitions, boundaries, or combinations in the denominator. Do not merely write “tested lots of data.”

## 8. Interface and API Coverage

For integrated systems, the object may be endpoints, operations, message types, or contract variants.

### 8.1. Endpoint Coverage

You can measure how many endpoints in scope have tests calling them:

\[
\text{Endpoint coverage} =
\frac{\text{number of endpoints with tests}}
{\text{total applicable endpoints}}
\times 100\%
\]

However, one endpoint has multiple methods, roles, response codes, and data conditions. An endpoint called once does not mean its contract has been thoroughly checked.

### 8.2. Contract Coverage

For APIs, define specific criteria:

- Method and path.
- Request schema and required fields.
- Response schema.
- Success and error status codes.
- Authentication and authorization.
- Validation, idempotency, and versioning.
- Error responses and retry semantics.

You can build an operation × role × response class matrix. The coverage metric should state the counting unit, such as “response classes with tests,” rather than just saying “API coverage.”

### 8.3. Message and Event Coverage

For event-driven systems, consider event types, schema versions, consumers, processing states, duplicate messages, out-of-order messages, and dead-letter behavior. A published event does not prove the consumer handled it properly.

## 9. Configuration and Platform Coverage

A product may run across many browsers, operating systems, devices, locales, or feature flag configurations.

### 9.1. Define the Support Matrix

Example:

| Platform | Version | Support status | Test priority |
| --- | --- | --- | --- |
| Browser A | Latest supported version | In scope | High |
| Browser B | Previous supported version | In scope | Medium |
| Mobile OS A | Minimum supported version | In scope | High |
| Browser C | Unsupported | Out of scope | Not applicable, justification required |

The denominator should be based on the confirmed support matrix. Do not arbitrarily add or drop platforms to make percentages look better.

### 9.2. Pairwise and Configuration Combinations

If there are 4 browsers, 3 operating systems, and 3 locales, testing every combination can be costly. Pairwise testing selects combinations so every pair of values appears at least once. This reduces combinations but does not prove every higher-order interaction has been tested.

For high risks, add specific combinations such as browser × locale or OS × authentication method.

### 9.3. Record Actual Configuration

Each execution should record build, browser/version, OS, viewport, locale, timezone, feature flags, and relevant dependency versions. Writing only “tested on staging” is insufficient to reproduce.

## 10. Risk Coverage: Measuring by Risk Instead of Counting Tests

Risk coverage helps focus on high-impact failures. One risk may require multiple scenarios: normal conditions, boundaries, dependency errors, retries, and concurrency.

### 10.1. Define Risk Scenarios

Each risk should describe:

- Asset or objective affected.
- Event or condition that can trigger failure.
- Consequence if failure occurs.
- Likelihood and impact level.
- Control measures.
- Test scenarios and required evidence.

For example: a payment submitted repeatedly after timeout can cause double charging. Tests must verify idempotency keys, retries, duplicate callbacks, and transaction state.

### 10.2. Risk-Weighted Coverage

Weights can be assigned to each risk per agreed priority. An illustrative formula:

\[
\text{Risk-weighted coverage} =
\frac{\sum \text{weights of risks verified to meet criteria}}
{\sum \text{weights of risks in scope}}
\times 100\%
\]

You must define “verified to meet criteria” before calculating. One risk may need multiple mandatory tests; one passing test is insufficient if retry or concurrent scenarios have not run.

If a risk has only been executed and FAILED, it has been checked but not verified as passing. You can additionally report risk execution coverage and verified risk coverage so this distinction is not lost.

### 10.3. Do Not Let Weights Mask Critical Risks

An aggregate metric can be high even when a critical risk has not been checked. Always list open critical risk gaps rather than reporting only an overall percentage.

## 11. End-to-End Example: Coverage for an Ordering Service

A team tests an ordering service with four requirements and nine acceptance criteria:

| Requirement | Mandatory criteria | Criteria count |
| --- | --- | ---: |
| REQ-SHIP: Shipping fee | Below threshold; at threshold; above threshold | 3 |
| REQ-PAY: Payment idempotency | Retry same key; concurrent duplicate requests | 2 |
| REQ-TENANT: Tenant isolation | Same tenant allowed; different tenant rejected | 2 |
| REQ-REFUND: Refund limit | Within limit; exceeding limit rejected | 2 |
| **Total** | | **9** |

Design and execution status:

| Requirement | Criteria with linked tests | Executed criteria | Passing criteria |
| --- | ---: | ---: | ---: |
| REQ-SHIP | 3 | 2 | 2 |
| REQ-PAY | 2 | 2 | 1 |
| REQ-TENANT | 2 | 2 | 2 |
| REQ-REFUND | 0 | 0 | 0 |
| **Total** | **7** | **6** | **5** |

From this data:

- Criterion design coverage = 7/9 = 77.8%.
- Criterion execution coverage = 6/9 = 66.7%.
- Criterion passed verification coverage = 5/9 = 55.6%.
- Requirement design coverage = 3/4 = 75%.
- Requirement fully verified coverage = 1/4 = 25%, since only REQ-TENANT has all mandatory criteria PASS.

REQ-SHIP has one criterion not run yet. REQ-PAY executed both criteria, but one criterion FAILED. REQ-REFUND has no linked tests yet. The 75% requirement design coverage does not mean 75% of requirements have passed.

### 11.1. Prioritizing Actions

1. Investigate the idempotency failure in REQ-PAY due to duplicate transaction risk.
2. Run the missing criterion of REQ-SHIP.
3. Design tests for REQ-REFUND.
4. Keep REQ-TENANT verified within the scope of its two criteria.
5. Update the matrix and recalculate coverage once new evidence is available.

### 11.2. Honest Reporting

An appropriate conclusion would be: “75% of in-scope requirements have linked tests; 25% of requirements are fully verified. One payment criterion FAILED, one shipping fee criterion has not run, and two refund criteria lack tests.”

This conclusion shows what is designed, what has run, what passed, and what is missing. It is more useful than a generic coverage number.

## 12. Traceability Design and Change Management

Coverage is only trustworthy if links between objects and tests are maintained.

### 12.1. Bidirectional Traceability

Trace:

- Requirement → acceptance criteria → test case.
- Test case → requirement/risk verified.
- Test execution → build, dataset, environment, and evidence.
- Defect → related test, requirement, and failure scenario.

Bidirectional traceability helps locate requirements without tests and tests no longer tied to any goal.

### 12.2. When Requirements Change

When a requirement is added, modified, removed, or split:

1. Identify changed criteria.
2. Check which tests are affected.
3. Update data and expected results.
4. Re-evaluate tests that ran on older versions.
5. Update the coverage denominator and scope.
6. Record the reason for percentage changes.

Do not keep old tests as evidence for a new criterion if its meaning has changed.

### 12.3. Unlinked Tests

Tests without a requirement link may be exploratory tests, technical checks, or risk tests. They do not need to be deleted automatically, but they must be tagged with an appropriate objective so their evidence contribution is clear.

## 13. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Writing only “90% coverage” | Unclear what object is measured | State metric name, unit, and scope |
| Using code coverage instead of requirement coverage | Unchecked requirements are missed | Report each type separately |
| Counting a requirement with one linked test as passing | Inflates verified coverage | Separate designed, executed, and passed |
| Counting a FAIL test as a PASS criterion | Confuses execution with passing verification | Report execution and verified coverage separately |
| Omitting SKIPPED/ABORTED in reports | Hides execution gaps | Record status and coverage impact |
| Changing the denominator without explanation | Cannot compare over time | Version scope and explain changes |
| Using N/A to exclude hard cases | Artificially inflates coverage | Require justification and approver |
| Reaching statement coverage and concluding tests are sufficient | May miss branches/conditions or weak oracles | Choose proper code criteria and review assertions |
| Treating every config combination as mandatory | Excessive testing cost | Use pairwise and supplement by risk |
| Using only weighted averages | Critical risks may be masked | List critical risk gaps explicitly |
| Failing to update traceability | Stale metrics | Review links when requirements change |

## 14. Checklist for Building a Coverage Report

1. **Object:** Are you measuring requirements, criteria, tests, code, data, interfaces, configurations, or risks?
2. **Goal:** Which decision does this metric support?
3. **Scope:** Which build, release, module, environment, and time window?
4. **Counting unit:** What constitutes one item in the denominator?
5. **Denominator:** Where is the total number of applicable items derived from?
6. **Exclusions:** Are out-of-scope and N/A items justified?
7. **Criteria:** Are designed, executed, or passed counted as covered?
8. **Statuses:** How are FAIL, BLOCKED, SKIPPED, ABORTED, and NOT RUN handled?
9. **Traceability:** Are there links to tests and evidence?
10. **Risks:** Which gaps have the highest impact?
11. **History:** Did the denominator or criteria change compared to the previous report?
12. **Limitations:** What does the metric not prove?
13. **Actions:** Which tests need to be added, re-run, or investigated?

## 15. Self-Check Exercise

A team evaluates a release with 12 acceptance criteria:

- 9 criteria have linked tests.
- Out of those 9 criteria, 7 have been executed.
- 5 criteria have all mandatory tests PASS.
- 1 criterion has a FAIL test.
- 1 criterion is BLOCKED because the sandbox is down.
- 3 criteria have no tests yet.

Additionally, the code coverage tool reports 92% statement coverage and 76% branch coverage.

Tasks:

1. Calculate criterion-level design coverage, execution coverage, and passed verification coverage.
2. Explain why 92% statement coverage does not replace requirement coverage.
3. List the gaps that must be included in the release report.
4. Propose the order of next actions.

<details>
<summary>Suggested Answer</summary>

- Design coverage = 9/12 = 75%.
- Execution coverage = 7/12 = 58.3%.
- Passed verification coverage = 5/12 = 41.7%.
- 3 criteria have no tests, 1 criterion FAILED, and 1 criterion is BLOCKED. Seven executed criteria do not mean all passed.
- 92% statement coverage only indicates the percentage of in-scope statements executed. It does not indicate which requirements were verified, whether expected results are correct, or which branches/conditions are missing. The 76% branch coverage is a separate code metric.
- The report must state the denominator of 12, status of each criterion, build/environment, and limitations. Do not group the BLOCKED criterion into PASS.
- Prioritize investigating the FAIL criterion by risk; restore the sandbox and run the BLOCKED criterion; design tests for the three unlinked criteria; then update traceability and recalculate metrics.

</details>

## Key Takeaways

Coverage is meaningful only when tied to a specific object, scope, counting unit, and criterion. Requirement coverage, acceptance-criteria coverage, test execution coverage, code coverage, data coverage, interface coverage, configuration coverage, and risk coverage answer different questions. Define the denominator before calculating, separate design from execution and passing verification, keep FAIL/BLOCKED/SKIPPED/ABORTED/NOT RUN statuses distinct, and maintain traceability to evidence. High coverage does not prove a product is defect-free; it highlights what has been checked and which gaps require risk-based attention.
