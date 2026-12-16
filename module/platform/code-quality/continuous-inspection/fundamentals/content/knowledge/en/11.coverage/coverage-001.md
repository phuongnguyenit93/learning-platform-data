# What Test Coverage Measures and What It Does Not Prove

Test coverage indicates which parts of the source code were executed during a test run. This metric helps a team find lines, functions, or branches that tests have not traversed, thereby identifying where additional testing evidence is needed.

Coverage does not directly measure whether tests verify the right behavior. A test can execute every line without verifying the result; in that case, the report may still show a high percentage while business defects slip through. Therefore, coverage is a signal about the execution scope of tests and must be read alongside assertions, test data, business requirements, and other types of checks.

In a continuous inspection workflow, coverage is typically collected when running tests on a developer's machine or in CI, attached to a commit and pull request (PR), and used to track new code and support a quality gate. This lesson explains the types of coverage, how to calculate and read reports, the limits of the measurement, and how to use it to improve test quality.

## 1. What is coverage?

Coverage is a measurement of the proportion of executable code elements that were run during a test suite execution. Which elements are measured depends on the type of coverage the tool supports, such as lines, statements, functions, branches, or sub-conditions.

Tools typically collect data by inserting instrumentation into the code, using a coverage-enabled runtime, or analyzing execution data generated when tests run. Then, the tool maps this data back to the source code to determine which parts were executed.

A coverage report can typically show:

- The total number of executable elements within the measurement scope.
- The number of elements executed by tests.
- The number of unexecuted elements.
- The coverage percentage for each coverage type.
- Uncovered files, functions, lines, or branches.
- Overall coverage, coverage by module, or coverage on new code only.

Coverage reflects what happened during the recorded test run. It does not by itself prove that all important inputs were tried, all outputs were verified, or the system has no remaining defects.

## 2. Common types of coverage

Different types of coverage answer different questions. When reviewing a report, it is important to know which type the tool is measuring and how the denominator is determined.

### 2.1. Line coverage

Line coverage measures the proportion of executable lines of code that were run at least once.

\[
\text{Line coverage} =
\frac{\text{Number of executed lines}}
{\text{Total number of executable lines}}
\times 100\%
\]

For example, a module has 100 executable lines; during a test run, 85 lines are executed:

\[
\frac{85}{100}\times100\%=85\%
\]

Line coverage is easy to understand and useful for finding code regions that tests have not reached. However, a single line may contain multiple expressions or conditions. Executing that line does not mean every outcome inside it has been checked.

### 2.2. Statement coverage

Statement coverage measures the proportion of statements executed. A single line may contain multiple statements; conversely, a single statement may span multiple lines.

For example:

~~~javascript
const total = price + tax; log(total);
~~~

The line above may contain two statements. If only the sum calculation part is executed without running the `log` call, line coverage and statement coverage may produce different results depending on the tool.

Statement coverage provides a more accurate view at the statement level in some languages, but it still does not show whether decision branches have been fully traversed.

### 2.3. Function coverage

Function coverage measures the proportion of executable functions that were called during tests.

\[
\text{Function coverage} =
\frac{\text{Number of called functions}}
{\text{Total number of functions in scope}}
\times 100\%
\]

For example, if a module has 20 functions and tests call 15 functions, function coverage is 75%.

This metric helps detect functions that have not been tested at all. However, a function may be called while running only a very small branch. Therefore, function coverage does not replace line or branch coverage.

### 2.4. Branch coverage

Branch coverage measures the proportion of decision point outcomes that were executed. For an `if` statement, there are usually at least two outcomes: the true condition and the false condition.

~~~javascript
function shippingFee(weight) {
  if (weight > 20) {
    return 100;
  }

  return 30;
}
~~~

If a test only calls the function with `weight` equal to 25, the true branch has run, but the false branch has not. Branch coverage shows that one decision outcome is missing, even though the function has been called and several lines have executed.

\[
\text{Branch coverage} =
\frac{\text{Number of executed branches}}
{\text{Total number of executable branches}}
\times 100\%
\]

Branch coverage is often more useful than line coverage when looking for untested decisions. However, the definition of a branch can differ across tools and languages, especially with `switch`, exceptions, logical operators, and short-circuit conditional expressions.

### 2.5. Condition coverage

Condition coverage measures whether each sub-condition in a logical expression has evaluated to both `true` and `false`.

For example:

~~~javascript
function canAccess(user, resource) {
  return user.isActive && user.hasPermission && resource.isAvailable;
}
~~~

The expression has three sub-conditions. Tests need to create scenarios where each sub-condition is evaluated with both `true` and `false`, while the other conditions are arranged appropriately so that the condition under test is actually evaluated.

This matters because languages may use short-circuit evaluation. In the expression `A && B`, if `A` is `false`, then `B` is not evaluated. A test with `A=false` does not prove `B` ever took the value `false`.

Condition coverage does not necessarily test every possible combination of conditions. If there are three independent boolean conditions, the theoretical number of combinations is eight; each condition having taken `true` and `false` does not mean all eight combinations were run.

### 2.6. Modified Condition/Decision Coverage (MC/DC)

MC/DC is a stronger testing criterion, commonly used in systems with strict safety requirements. The goal is to prove that each sub-condition can independently affect the decision outcome while other conditions are held appropriately.

For the decision `A && B`, an illustrative test suite could be:

| Test | A | B | Outcome |
|---|---|---|---|
| 1 | true | true | true |
| 2 | false | true | false |
| 3 | true | false | false |

Tests 1 and 2 show that changing `A` changes the outcome when `B` is held `true`. Tests 1 and 3 show that changing `B` changes the outcome when `A` is held `true`.

MC/DC is not the default criterion for every application. It is typically chosen when industry standards or safety assessments require it. The tool must support the corresponding measurement, and the team must understand the exact criterion being applied.

### 2.7. Comparing coverage types

| Type | Measurement unit | Good at detecting | Cannot prove |
|---|---|---|---|
| Line | Executable line of code | Lines that have never run | Every statement or branch on the line was checked |
| Statement | Statement | Unexecuted statements | Outcomes of all conditions |
| Function | Function | Uncalled functions | Branches inside the function were run |
| Branch | Branch outcome | Unvisited decision branches | All condition combinations were checked |
| Condition | Sub-condition | Conditions that have not received both true/false | Each condition independently alters the decision |
| MC/DC | Independent impact of condition | Sub-conditions affecting the decision | All states, data, and system interactions were checked |

No single coverage type fits every goal. Choose the measurement type based on risk, project requirements, tool capabilities, and the level of testing evidence needed.

## 3. Example: high coverage but still missing tests

Consider a function that calculates the discounted price:

~~~javascript
function finalPrice(price, discountPercent) {
  if (price < 0) {
    throw new RangeError("price must not be negative");
  }

  if (discountPercent > 0) {
    return price - price * discountPercent / 100;
  }

  return price;
}
~~~

A test might call the function with normal values:

~~~javascript
import assert from "node:assert/strict";

assert.equal(finalPrice(100, 10), 90);
~~~

This test runs through the branch where `discountPercent` is greater than 0. However, it has not tested:

- `discountPercent` equal to 0.
- Negative `price`.
- Discount greater than 100.
- Non-numeric or non-finite inputs.
- Behavior at business boundaries.

If you only look at line coverage, several lines have been executed and the percentage looks relatively good. Yet important cases still lack evidence.

Tests can be added:

~~~javascript
assert.equal(finalPrice(100, 0), 100);
assert.throws(() => finalPrice(-1, 10), RangeError);
~~~

Next, the policy for `discountPercent` must be determined. If business rules require a range from 0 to 100, the function needs to validate that limit and have tests for boundary values 0, 100, less than 0, and greater than 100.

This example shows that coverage helps point out unexecuted branches, while business requirements help determine which inputs need testing and which assertions are needed.

## 4. Calculating and aggregating coverage

The basic formula for coverage is the ratio of executed elements to total elements within the measurement scope. However, how coverage is aggregated across multiple files or modules must be clearly understood.

### 4.1. Overall percentage is not a simple average of sub-percentages

Suppose there are two modules:

| Module | Executable elements | Executed elements | Coverage |
|---|---:|---:|---:|
| Module A | 900 | 810 | 90% |
| Module B | 100 | 50 | 50% |

Overall coverage calculated from element counts:

\[
\frac{810+50}{900+100}\times100\%=86\%
\]

If you take the arithmetic mean of the two percentages:

\[
\frac{90\%+50\%}{2}=70\%
\]

The 70% result does not accurately reflect the overall ratio because the two modules differ greatly in size. When aggregating, you must use the number of executed elements and the total number of elements within the measurement scope, according to the tool's definition.

### 4.2. Distinguishing overall coverage from new-code coverage

Repository-wide coverage reflects both old and new code. A large codebase with high legacy coverage can mask a new PR that adds an untested module.

Therefore, you should track at least:

- Overall coverage of the repository.
- Coverage by module or critical component.
- Coverage of new code in the PR.
- Branch coverage of new logic with many decisions.
- The list of uncovered lines and branches.

New-code coverage helps teams improve incrementally without forcing every PR to address all legacy testing debt. However, when modifying a high-risk area of legacy code, the team should add tests for the related behavior even if that area is not entirely new code.

### 4.3. Denominator and measurement scope

A percentage is meaningful only when you know how the denominator is calculated. Tools may exclude:

- Auto-generated code.
- Configuration files or declaration-only files.
- Test code.
- Vendored libraries.
- Migrations or scripts that only run under a specific condition.
- Branches that are unexecutable under the build configuration.

Every exclusion changes the denominator. If low-coverage files are excluded arbitrarily, the percentage will rise while untested code areas still exist.

An exclusion list needs a reason, a narrow scope, and an owner. When the repository structure or code generation changes, exclusions must be reviewed again.

## 5. Reading a coverage report

Coverage reports may be exported as tables, HTML, XML, LCOV, or a tool-specific format. Regardless of the interface, focus on data that helps decide which tests to add.

### 5.1. Common fields

| Field | Meaning |
|---|---|
| Files | Number of files in the measurement scope |
| Lines found | Total executable lines |
| Lines hit | Number of executed lines |
| Line coverage | Percentage of executed lines |
| Branches found | Total executable branch outcomes |
| Branches hit | Number of executed branch outcomes |
| Branch coverage | Percentage of executed branches |
| Functions found/hit | Total functions and number of called functions |
| Uncovered lines | Lines that have not been run |
| Uncovered branches | Branches that have not been traversed |

Some tools display symbols or colors on each line to distinguish covered lines, uncovered lines, or partially covered branches. Consult the tool's documentation to understand the exact meaning of colors and symbols.

### 5.2. Starting from uncovered areas

When coverage is low, do not add random tests. Instead:

1. Identify the module or file with low coverage.
2. Open the list of unexecuted lines and branches.
3. Find the corresponding business condition or error path.
4. Determine inputs that can traverse that branch.
5. Write tests with assertions for the expected outcome.
6. Re-run tests and confirm the report changes in the right area.

If a branch cannot be executed under current conditions, verify whether it is dead code, a build condition, an environment configuration, or a path that only occurs in production. Do not exclude a branch before understanding the cause.

### 5.3. Reading coverage alongside change history and defect history

Low coverage in a stable, low-risk function may be less urgent than a recently modified authorization-handling function with many untested branches.

When prioritizing, you can combine:

- Coverage and branch coverage.
- Complexity of the function or module.
- Frequency of change.
- Bug and incident history.
- Sensitivity of the data.
- Business impact if behavior is wrong.
- Reproducibility and testability.

An area that is complex, frequently changed, and has a history of defects deserves higher priority than relying on a single coverage percentage alone.

## 6. What does coverage not prove?

Coverage is a useful measurement, but it has clear limits.

### 6.1. Does not prove tests have good assertions

A test can call a function without checking the result. The lines of code count as executed, but the test will not catch an incorrect return value.

~~~javascript
test("runs calculation", () => {
  finalPrice(100, 10);
});
~~~

A better test needs to verify behavior:

~~~javascript
test("applies discount", () => {
  assert.equal(finalPrice(100, 10), 90);
});
~~~

### 6.2. Does not prove all inputs were tried

A branch may run with a typical value without being tried with boundary values, empty values, malformed data, or large sizes.

For example, the `price > 0` branch was executed with `price = 100`, yet it is still unknown how the function handles very large `price` values or floating-point numbers with special precision.

### 6.3. Does not prove business behavior is correct

A test might check a result that was written wrong from the start. If the expected value is computed by invoking the same buggy logic, the test can still pass.

Expected values must be determined independently from business requirements, for example, confirmed data examples or an appropriate test oracle.

### 6.4. Does not prove integration and production environments work properly

Unit tests may cover every line in a module without verifying:

- Database connections and transactions.
- Permissions between services.
- Environment configuration.
- Timeouts and retries.
- Concurrent behavior.
- Real load and resource limits.
- Interactions with external systems.

These issues require integration tests, contract tests, end-to-end tests, performance testing, or runtime observability depending on risk.

### 6.5. Does not prove there are no remaining bugs

High coverage is not the probability that code is correct. 100% coverage does not mean no bugs remain; it only says every element counted by the tool in the measurement scope was executed at least according to that coverage criterion.

Defects can exist in wrong assertions, missing test data, unmodeled requirements, race conditions, deployment configurations, or a logic branch that ran without its outcome being properly checked.

### 6.6. Does not prove security quality

A test may execute a SQL handling or authentication line without testing for injection, cross-tenant access, or data leakage. Coverage does not replace SAST, SCA, DAST, secret scanning, threat modeling, and security review.

## 7. Combining coverage with other testing techniques

Coverage is most valuable when used alongside techniques that help evaluate whether tests can detect defects.

### 7.1. Assertions and example-based testing

Each test should clearly specify:

- Inputs.
- Initial state.
- Action performed.
- Expected result.
- Side effects or post-operation state.

Tests should check both success paths and failure paths. For APIs, verify status codes, response bodies, persisted data, and access permissions where appropriate.

### 7.2. Boundary-value analysis

Many defects appear at condition boundaries. If a rule handles the range from 0 to 100, tests should check values just below, at, and just above the thresholds.

For example:

| Condition | Values to consider |
|---|---|
| Quantity must be greater than 0 | -1, 0, 1 |
| Percentage from 0 to 100 | -1, 0, 1, 99, 100, 101 |
| Maximum limit 20 | 19, 20, 21 |
| String up to 255 characters | 254, 255, 256 |

Boundary-value analysis helps select test data purposefully. Coverage then confirms the relevant branches were executed, while assertions verify the results.

### 7.3. Equivalence partitioning

Divide the input domain into classes with expected similar behavior, then select representatives from each class. For instance, an age field can be partitioned into negative, below threshold, within valid range, and above threshold.

This technique reduces the number of tests needed while still covering important behavioral groups. It does not guarantee all values in a class behave identically, so boundary cases still need consideration.

### 7.4. Mutation testing

Mutation testing introduces small deliberate changes in code, such as:

- Changing `>` to `>=`.
- Changing `true` to `false`.
- Removing a function call.
- Replacing a return value.
- Removing a condition.

If tests still pass after a mutation, the tests may not detect that behavioral change. Mutation score is typically calculated as the proportion of mutations detected by tests out of the mutations considered evaluable.

Mutation testing is time-consuming and also has limits: there are behaviorally equivalent mutations, untriggerable mutations, or results requiring manual evaluation. It is well suited for deeply assessing a test suite in critical modules, not necessarily required on every commit.

### 7.5. Property-based and fuzz testing

Property-based testing generates many inputs according to a model, then verifies properties that must always hold. Fuzz testing generates or mutates inputs to find crashes, abnormal behavior, and data-handling defects.

Coverage can help observe whether generated tests have expanded execution paths. However, increasing coverage does not by itself prove the checked properties are sufficient. Clear invariants, oracles, and input constraints must be defined.

## 8. Collecting coverage in commits, PRs, and CI

Coverage must be tied to the exact source code and test run so results are traceable.

### 8.1. While coding

Developers can run relevant tests and view local coverage to spot newly added untested branches. You do not need to run the entire test suite after every small change if you can start with targeted tests, then expand before committing or pushing.

Local configuration should use the same scope and exclusions as CI to avoid hard-to-explain discrepancies.

### 8.2. Before committing

You can run:

- Unit tests for the recently modified module.
- Coverage for relevant files or packages.
- Branch coverage for functions with many conditions.
- Lint and static analysis where appropriate.

Local results help developers add tests while the context of the change is still fresh.

### 8.3. In a pull request

A PR should display coverage of new or changed code, along with the overall report when needed. A useful comment can indicate:

- How many percentage points coverage changed.
- Which new lines or branches are uncovered.
- Which functions or modules have low branch coverage.
- Which tests generated the coverage data.
- Which commit SHA the report belongs to.

If the PR is updated, an old report must not be used to evaluate the new head commit.

### 8.4. In CI on the main branch

CI runs a broader test suite, collects system-wide coverage, and stores artifacts per build. The report should retain commit information, test runner version, coverage tool version, and scope configuration.

If coverage drops after a merge, the team needs to determine whether the cause is untested new code, a scope change, unexecuted tests, or a missing artifact. Do not immediately attribute it to declining code quality without verifying the data.

### 8.5. Coverage collection and usage flow

~~~mermaid
flowchart TD
    A[Commit or PR] --> B[Run test suite]
    B --> C[Coverage collector records execution]
    C --> D[Generate coverage report]
    D --> E[Verify commit and measurement scope]
    E --> F[Compute overall and new-code coverage]
    F --> G[Review uncovered branches]
    G --> H[Quality gate evaluates conditions]
    H --> I[Display results on PR/CI]
    I --> J[Add tests or record exception]
    J --> B
~~~

## 9. Incorporating coverage into a quality gate

A quality gate can use coverage as a condition, but targets must match risk and measurement methodology.

### 9.1. Gating on new code

For repositories with significant legacy test debt, gating on new code helps control changes without forcing every PR to fix the entire test suite.

An illustrative policy might require:

- New-code coverage meets the minimum agreed by the team.
- Required tests all pass.
- No critical new branches are skipped without explanation.
- Exclusions are approved and within permitted scope.

Do not copy a single threshold across every module. Code handling payments, authorization, or sensitive data may need deeper test evidence than a low-risk formatting module.

### 9.2. Gating on line and branch coverage

Line coverage can serve as a baseline signal, while branch coverage applies to critical modules or logic. If you gate only on line coverage, some failure branches may remain untested.

Consider execution cost and tool capabilities. If branch coverage is not stably supported for a language, the team can use targeted tests or another method to verify branches.

### 9.3. Do not use coverage as the sole condition

A gate that only requires coverage to reach a threshold can encourage adding superficial tests. Coverage should be combined with:

- Test results and assertions.
- Bug and security findings.
- Duplication and complexity of new code.
- Manual review in high-risk areas.
- Necessary integration tests.

The gate must also distinguish test failures, missing coverage reports, and genuinely insufficient coverage. If the test runner fails, block because tests did not pass; if the coverage artifact is missing, the status is a data error or pipeline failure, not a default coverage rate of 0.

### 9.4. Baselines and exceptions

If a legacy module has low coverage, the team can record a baseline and require new changes not to make the situation worse. When time permits, prioritize increasing coverage in high-risk or frequently changed areas.

Exceptions need:

- Exempted module or file.
- Technical justification.
- Scope and expiration.
- Owner.
- Conditions for re-evaluation.

Do not exclude entire large directories just to pass the gate. Exceptions must be narrow and traceable.

## 10. Factors that distort coverage reports

A coverage report may fail to accurately reflect a test run if configuration or artifacts are incorrect.

### 10.1. Source code and report from different revisions

If a report is generated from commit A but uploaded with build commit B, the metrics may not match. CI must bind the report to the commit SHA and build ID, and reject results from the wrong revision.

### 10.2. Unexecuted or partially executed tests

A pipeline may finish the build step yet skip tests due to configuration conditions, tests marked as skipped, or a package omitted from the run command. In that case, coverage may be low or the report may be missing.

Check the number of tests run, tests skipped, suites discovered, and the test runner's exit code.

### 10.3. Source maps and compiled code

With TypeScript, bundled JavaScript, or languages with a compilation step, coverage may be recorded against compiled code. Source maps help map back to original code, but misconfiguration can offset reported lines or omit them from counting.

Verify source map configuration, source paths, and artifact versions.

### 10.4. Generated code and external libraries

Generated or vendored code can inflate the denominator in ways the team does not directly control. These can be excluded by policy, but ensure generated code has a corresponding verification process and exclusions do not hide application code.

### 10.5. Parallel test runs overwriting artifacts

If multiple workers write to the same coverage file without merging properly, partial data may be lost or the final file may contain only the last worker's results.

Use per-worker artifacts and merge them with a supported tool, or configure the collector to safely record parallel data.

### 10.6. Flaky tests and unstable environments

Unstable tests can cause coverage to fluctuate between runs. Track randomly failing tests and data dependent on time, network, or execution order. Do not use a report from an unreliable run as the basis for a gate decision.

## 11. Example of reading coverage results on a pull request

Suppose a PR adds an access-control module. CI returns:

| Metric | Before PR | After PR | Target |
|---|---:|---:|---:|
| Repository-wide line coverage | 84% | 84% | Track trend |
| New-code line coverage | — | 92% | From 85% |
| New-code branch coverage | — | 70% | Monitor, review critical branches |
| Test pass rate | — | 100% | 100% |

New-code line coverage meets the target, but branch coverage is 70%. The team needs to inspect the unexecuted branches in the access-control module.

Suppose the report shows the denial branch when a user does not belong to the organization was not executed. This is an important case because missing tests could hide a cross-tenant access bug.

The team adds a test with a user from another organization, verifying the API returns a denial status and returns no data. After re-running, branch coverage increases. What matters is that the new test verifies the permission policy, not merely turning a branch color to covered.

This example shows that new-code coverage and branch coverage help expose gaps; business context identifies high-risk branches; and assertions confirm actual security behavior.

## 12. Checklist for using coverage meaningfully

- [ ] Identified the coverage type being measured: line, statement, function, branch, condition, or another criterion.
- [ ] Understood how the tool determines executable elements and the denominator.
- [ ] Report is tied to the exact commit, build, and test run.
- [ ] Both overall coverage and new-code coverage are tracked.
- [ ] Critical branches and boundary cases are reviewed separately.
- [ ] Tests have assertions checking results, errors, and side effects.
- [ ] Expected data is determined independently of the logic under test.
- [ ] Coverage is read alongside complexity, defect history, and risk level.
- [ ] Exclusions have justification, narrow scope, and an owner.
- [ ] Skipped tests, flaky tests, or missing suites are identified.
- [ ] Reports from parallel workers are merged properly.
- [ ] Quality gate distinguishes insufficient coverage from pipeline errors or missing artifacts.
- [ ] Thresholds are chosen by module type and risk, not applied mechanically.
- [ ] Mutation testing or complementary techniques are considered for critical modules.
- [ ] Coverage is not used as sole proof that code is bug-free.

Test coverage indicates which parts of the code were executed during a test run. Line, statement, function, branch, and condition coverage provide different perspectives on execution scope; reading the denominator and uncovered areas accurately helps the team choose which tests to add. However, coverage does not prove assertions are right, business requirements are met, integrations work properly, or the system has no bugs. When combined with tests that have assertions, boundary data, mutation testing, reviews, and integration checks, teams can use this metric as useful evidence to improve commit by commit and PR by PR.
