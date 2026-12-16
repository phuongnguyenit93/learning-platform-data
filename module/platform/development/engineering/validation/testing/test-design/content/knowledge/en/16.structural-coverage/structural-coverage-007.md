# Combining Coverage Information with Black-Box Techniques

Black-box testing starts from requirements, input data, and observable behavior. Structural (white-box) testing examines how source code executes—such as whether statements, conditional branches, or sub-conditions have run. These two perspectives complement each other: black-box techniques define what must hold for users and the business; coverage information reveals which parts of the implementation have not yet been executed by the current test suite.

Using black-box techniques alone can leave rare processing branches or hidden code conditions untriggered. Chasing coverage reports alone can lead teams to invent data merely to pass through code without verifying meaningful behavior. An effective combination uses coverage as a diagnostic signal to raise questions about gaps, then returns to requirements and black-box techniques to design tests with clear inputs, expected results, and traceability.

Within **VALIDATION_TESTING_TEST_DESIGN**, the goal is to turn requirements and business rules into meaningful test cases. This article presents common structural coverage types, how to read reports, how to link them with equivalence partitioning, boundary value analysis, decision tables, and state transitions, plus a process for adding tests without turning coverage percentages into the sole objective.

## 1. Two Complementary Testing Perspectives

| Perspective | Starting point | Key question | Example |
|---|---|---|---|
| Black-box | Requirements, business rules, API contracts, user behavior | Given these inputs and conditions, what must the system do? | Orders of 500,000 VND or more receive reduced shipping fees per policy |
| White-box / structural | Source code, control flow, and implementation structure | Which statements, branches, or conditions have been executed? | Have the fee-discount branch and the promotion-denial branch executed? |
| Combined | Requirements paired with execution evidence | Are there business tests verifying behavior while triggering the relevant implementation? | Using tests on both sides of a threshold to verify outcomes and see corresponding branches execute |

Black-box tests do not need source code knowledge to define expected results. Structural information is used afterward or in parallel to evaluate how thoroughly the test suite exercises the current implementation. When coverage highlights an unexecuted branch, the team identifies the input conditions or business state leading to that branch, then checks whether the branch represents a requirement or a failure case needing verification.

## 2. Common Structural Coverage Types

Coverage is a family of metrics. Each type measures a different aspect of code execution and cannot substitute for the others.

| Coverage type | Condition counted as covered | Useful question |
|---|---|---|
| Statement coverage | Executable statements ran at least once | Is there any processing block that has never executed? |
| Line coverage | Source lines mapped by the tool executed | Which lines have not been touched? |
| Branch coverage | Each branch of a decision point was traversed | Does the condition have both true and false outcomes? |
| Condition coverage | Each sub-condition took both true and false | Were component conditions tested at both values? |
| MC/DC | Each sub-condition proved independent influence on the decision outcome per MC/DC definition | Can each condition alone change the decision when other conditions are held appropriately? |
| Function/method coverage | Function or method was called | Are any functions uncalled in the test suite? |
| Path coverage | Paths through control flow were executed | Which branch sequences were tested? |

Statement or line coverage is usually easier to reach than branch coverage. Branch coverage can reach 100% while a sub-condition in a compound expression has never independently changed the outcome. MC/DC is often used in domains with high assurance requirements; application levels and calculation methods must follow project standards or policies. Full path coverage is usually infeasible with loops, recursion, or exploding path counts.

### 2.1. Example of Coverage Levels

Consider the pseudocode:

```text
if (isMember AND orderTotal >= 500000) {
    applyDiscount()
} else {
    chargeRegularPrice()
}
```

A test with `isMember = true`, `orderTotal = 700000` runs the true branch. A test with `isMember = false`, `orderTotal = 300000` runs the false branch. Together they achieve branch coverage and also make each sub-condition take both true and false, achieving condition coverage for this simple expression. However, they do not demonstrate each condition's independent influence on the decision outcome, which is the goal of MC/DC.

To prove independent condition influence, select data so changing one condition changes the decision outcome while holding the other condition at an appropriate value:

| Test | isMember | orderTotal >= 500000 | Decision outcome |
|---|---|---|---|
| COV-01 | true | true | true |
| COV-02 | false | true | false |
| COV-03 | true | false | false |

These three tests illustrate MC/DC for a simple AND expression: comparing COV-01 with COV-02 shows `isMember` can independently alter the outcome; comparing COV-01 with COV-03 shows the threshold condition can independently alter the outcome. Business expected results must still come from the discount policy, not be inferred merely from branch execution.

## 3. Coverage Does Not Prove Correctness

Coverage shows how much code was executed, not that tests have right expected results or verify every requirement. A test may traverse the discount branch without checking the discount amount; coverage rises yet calculation bugs can persist.

Key limitations to remember:

- **High coverage does not guarantee complete requirements:** a rule not yet modeled or implemented will not appear in coverage reports.
- **High coverage does not guarantee good assertions:** tests can execute code without verifying results.
- **Branch coverage does not guarantee all condition combinations:** multi-condition decisions may need condition coverage or MC/DC.
- **Coverage does not judge data quality:** inputs may fail to represent important equivalence partitions or boundaries.
- **Coverage does not prove integration behavior:** application code runs while external systems may remain unverified.
- **Coverage does not prove all paths:** loops and state combinations can create huge or infinite path counts.

Therefore, do not write tests simply to raise percentages. Every additional test must answer which requirement it verifies, which condition it triggers, and what expected result it checks.

## 4. Process for Combining Coverage with Black-Box Techniques

A workflow can follow these steps:

1. **Establish a requirements baseline:** list rules, acceptance criteria, data partitions, boundaries, and states to test.
2. **Design an initial black-box test suite:** apply equivalence partitioning, boundary values, decision tables, state transitions, or risk-based testing.
3. **Run tests and collect coverage:** use the same build, configuration, and code scope so reports are comparable.
4. **Inspect uncovered areas:** locate unexecuted statements, branches, or conditions and trace them back to features, rules, or components.
5. **Find triggering input conditions:** determine which data, actors, permissions, state, and history lead to unexecuted code.
6. **Cross-check against requirements:** determine whether the branch represents an untested rule, error branch, defensive handling, dead code, or unreachable case.
7. **Design supplemental tests:** use suitable black-box techniques and define expected results independent of the implementation.
8. **Re-run and evaluate:** verify new tests, coverage deltas, and related regression checks.
9. **Document remaining gaps:** explain unreached branches, rationale, and handling decisions; do not hide them via arbitrary scope exclusions.

Coverage is a feedback loop after test design. It helps spot unactivated areas and prompts new questions for requirements analysis; it does not replace defining expected behavior.

## 5. Combining with Equivalence Partitioning and Boundary Value Analysis

Equivalence partitioning divides the input domain into groups with similar expected behavior. Boundary value analysis focuses on transition points between groups. Coverage shows which partition or boundary side has not yet triggered its corresponding processing branch.

For example, a system grants free shipping to members when an order reaches at least 500,000 VND. Black-box partitions can be:

| Parameter | Partition / representative value | Expected result |
|---|---|---|
| Customer type | Member | Eligible for promotion evaluation |
| Customer type | Guest | Not eligible for member benefits |
| Order total | Below threshold, e.g., 499,999 VND | Does not meet amount condition |
| Order total | At threshold, 500,000 VND | Meets amount condition if boundary is inclusive |
| Order total | Above threshold, 500,001 VND | Meets amount condition |

If reports show the promotion-application branch has not executed, verify whether tests combine members with qualifying order totals. If the denial branch has not executed, check guest partitions or below-threshold values. You do not need every combination when risk and rules do not require them; choose combinations that prove each condition and key interaction.

When boundaries are untested, use values immediately below, at, and immediately above according to the business unit. For two-decimal currency, the adjacent step may be 0.01; for integers, usually one unit. Expected results must explicitly reflect `>=` versus `>` in requirements.

## 6. Combining with Decision Tables

Decision tables enumerate condition combinations and corresponding actions. Branch coverage can highlight a code branch that has not been triggered; decision tables help identify the business condition combination needed to trigger that branch.

Example of free-shipping rules:

| Condition / rule | R1 | R2 | R3 | R4 |
|---|---|---|---|---|
| Is member? | Yes | Yes | No | No |
| Order meets threshold? | Yes | No | Yes | No |
| Free shipping? | Yes | No | No | No |

If branch coverage shows the free-shipping branch never ran, R1 is the combination to test. If the denial branch ran yet membership or threshold conditions were not tested independently, add columns or tests demonstrating each condition. If the decision table contains more conditions than current code, that may signal missing implementation or incomplete requirements modeling; never drop rules just to match code.

When combinations are numerous, pairwise or t-way testing can reduce test counts for parameter interactions, yet high-consequence rules should still have direct tests for critical decision columns.

## 7. Combining with State Transition Testing

Structural coverage can reveal an unexecuted event-handling branch or transition. State models help identify the event sequence and preconditions needed to trigger it.

Payment lifecycle example:

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Paid: PaymentSucceeded
    Pending --> Failed: PaymentFailed
    Failed --> Pending: Retry [allowed]
    Failed --> Failed: Retry [limit reached] / reject
```

If the `Retry [limit reached]` branch is uncovered, you cannot just fire `Retry` with arbitrary data. The test must prepare history where retry attempts reached the limit, bring the order to `Failed`, and then fire the event. Expected results are rejecting the retry, preserving state, and creating no new payment request.

When coverage indicates an unexecuted branch, check:

- Is the source state reachable through valid flows?
- Which event triggers the branch?
- Which data or history guard applies?
- Is a specific actor or permission required?
- Are timing or integration conditions needed in setup?

If the branch cannot be reached through valid flows, determine whether it is a defensive branch for corrupted data, an impossible state, dead code, or a gap in test setup. Do not arbitrarily mutate the database to hit coverage if doing so violates model invariants.

## 8. Combining with Risk-Based Testing

Not all uncovered branches carry equal priority. A branch handling payment failures, authorization, or inventory updates may matter far more than a minor message-formatting branch.

When deciding to add tests, consider:

- **Impact:** could a bug in that branch cause financial loss, corrupted data, false denial of valid users, or data leaks?
- **Likelihood:** is the condition common in operations?
- **Complexity:** does the branch depend on multiple conditions, states, or external services?
- **Detectability:** do current tests have strong enough assertions to spot defects?
- **Reproduction cost:** can stable data and environments be set up to run tests?
- **Defect history:** has that area suffered past bugs or frequent changes?

Low coverage in high-risk areas signals immediate priority. Low coverage in unreachable defensive code may call for analysis and documentation rather than forced artificial tests. An area with high coverage yet weak assertions also needs attention.

## 9. End-to-End Example: Combining Coverage Reports and Black-Box Tests

Suppose a promotion feature has hypothetical logic:

```text
if (accountActive) {
    if (isMember AND orderTotal >= 500000) {
        discount = 10%
    } else {
        discount = 0%
    }
} else {
    rejectOrder()
}
```

Business rules require the account to be active; members with orders of 500,000 VND or more receive 10% off; all other cases receive no discount. The initial black-box suite has only one test: an active member with a 700,000 VND order.

After running, reports show the inactive-account rejection branch and the ineligible branch never executed. Instead of generating random data to touch those lines, the team returns to rules and chooses representative tests:

| Test ID | accountActive | isMember | orderTotal | Expected result | Coverage target |
|---|---|---|---:|---|---|
| BB-01 | true | true | 700,000 | Accept, 10% discount | Active account and promotion branch |
| BB-02 | false | true | 700,000 | Reject order per account rule | Inactive account branch |
| BB-03 | true | false | 700,000 | Accept, no discount | Ineligible branch due to customer type |
| BB-04 | true | true | 499,999 | Accept, no discount | Ineligible branch due to amount |
| BB-05 | true | true | 500,000 | Accept, 10% discount | Inclusive boundary right at threshold |

After adding them, inspect both business outcomes and coverage. If branches ran yet the discount amount is wrong, the bug lies in calculation or assertions; coverage cannot replace value verification. If a branch still does not run despite requirement-driven tests, investigate setup data, model guards, build config, or unreachable code.

## 10. Analyzing Uncovered Branches

When reviewing coverage reports, classify uncovered gaps before deciding to write tests:

| Gap type | Signs | Action |
|---|---|---|
| Missing input partition | A domain or representative value lacks tests | Add equivalence partition or boundary values |
| Missing condition combination | Individual conditions have tests yet interactions remain untested | Use decision tables, pairwise/t-way, or direct rule tests |
| Missing state/event sequence | Branch reachable only after a specific state or history | Use state transition and sequence testing |
| Missing error branch | No test for timeouts, rejections, or abnormal data | Create negative/fault tests per contract |
| Unreachable branch | Contradictory conditions, dead code, or impossible states | Verify models, design, and code necessity; fix or document per process |
| Code out of scope | Generated code, libraries, or unmeasured code | Verify tool config and coverage scope; report exclusions clearly |
| Missing assertions | Code executed without checking outcomes | Add expected results and business-meaningful assertions |

Do not conclude a branch is unreachable just because tests have not been found yet. Check conditions, state, configuration, and input paths. Conversely, do not force branches by corrupting data or bypassing business rules the system must enforce.

## 11. Organizing Combined Reports

A useful report places coverage metrics alongside requirements and black-box tests:

| Requirement / rule | Black-box technique | Test ID | Structural element | Coverage before/after | Notes |
|---|---|---|---|---|---|
| Account must be active | Equivalence partitioning | BB-01, BB-02 | `accountActive` branches | Uncovered → both branches covered | Checks both accept and reject |
| Member meeting threshold gets discount | Boundary value analysis | BB-04, BB-05 | Conditions `isMember`, `orderTotal >= threshold` | Partial conditions triggered | Verifies exact threshold and expected discount |
| Ineligible customer gets no discount | Decision table | BB-03 | Promotion decision `else` branch | Uncovered → covered | Checks discount value equals 0 |

Percentages must specify coverage type, code scope, build, tool, and configuration. Across multiple environments or versions, do not merge results without explaining differences. For generated tests, link model elements and manifests for reproducibility.

## 12. Common Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Chasing 100% line coverage alone | Important branches and conditions missed | Pick coverage suited to risk and decision structure |
| Writing tests just to hit uncovered lines | Tests lack meaningful expected results | Start from requirements and business rules |
| Treating branch coverage as testing every condition | Independent impact of sub-conditions missed | Use condition coverage or MC/DC when needed |
| Believing high coverage proves quality | Tests may lack assertions or miss requirements | Assess requirement coverage and expected result quality in parallel |
| Ignoring uncovered branches due to setup difficulty | Hides risks in critical branches | Analyze causes and record justified decisions |
| Modifying code or excluding scope just to raise metrics | Reports no longer reflect real risk | Change scope only per policy with reviewed rationale |
| Comparing percentages across builds with differing scopes | Wrong conclusions about progress | Keep consistent scope and config, or state differences explicitly |
| Not re-running tests after additions | Unknown whether new tests actually trigger branches and pass | Re-collect coverage on the same baseline and verify assertions |

## 13. Design and Review Checklist

Before closing a cycle combining coverage with black-box techniques, check:

- Did the initial test suite originate from requirements and business rules?
- Are important equivalence partitions, boundary values, decisions, and states represented?
- Do coverage reports match the exact build, scope, and configuration of the test run?
- Are uncovered branches mapped to triggering conditions and data?
- Does each supplemental test have expected results independent of the implementation?
- Do assertions verify necessary data, state, and side effects?
- Are statement, branch, condition, MC/DC, and path coverage distinguished?
- Are unreachable branches or out-of-scope code explained?
- Is coverage reviewed alongside risk and requirement coverage?
- Have new tests been re-run and traced to requirements?

## 14. Conclusion

Black-box techniques define the behavior to verify; structural coverage provides evidence of which parts of the implementation executed. Combining both perspectives uncovers untested data partitions, condition combinations, states, or error branches. When reports reveal gaps, trace back to requirements, identify triggering conditions, and design tests using appropriate black-box techniques.

Coverage should prompt questions and improve the test suite, not replace requirements or expected results. A valuable test suite both verifies right business behavior and provides clear evidence of exercised structure and remaining limitations.
