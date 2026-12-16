# Distinguishing Line Coverage, Branch Coverage, and Instruction Coverage

A test report might show 90% coverage, yet that number does not clarify what the team actually checked. It is possible that 90% of source lines were executed during tests while many conditional branches never ran. It is also possible that most bytecode-level instructions executed while a critical error-handling path remained untested. To interpret coverage accurately, you must know which unit the tool is measuring.

Three common types of coverage are **line coverage**, **branch coverage**, and **instruction coverage**. They look at code at different levels: source code lines, branching outcomes, and lower-level executable instructions. This lesson falls under **CODE_QUALITY_CONTINUOUS_INSPECTION_FUNDAMENTALS**, helping you read these three metrics, understand the limits of each type, and use them in continuous inspection, pull requests (PRs), and CI.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain line coverage, branch coverage, and instruction coverage.
- Compute coverage from the number of executed units and the total number of executable units.
- Understand why a line can be marked as executed while branches inside it may remain untested.
- Distinguish branch coverage from condition coverage and testing every path.
- Read instruction coverage according to how the tool generates and measures bytecode or executable instructions.
- Select the appropriate metric based on testing goals and module risk.
- Verify the report, measurement scope, and baseline before putting coverage into a quality gate.

## 2. What does coverage measure?

Code coverage is a measurement of the portion of code executed when running a set of tests. Tools typically instrument the program or use runtime data to record which code units were executed. The tool then compares the number of executed units against the total number of units within the measurement scope.

Coverage answers the question: **Which parts of the code did the tests execute?** It does not by itself answer:

- Whether the tests check the right results.
- Whether the tests would catch a bug if the logic changed.
- Whether boundary cases, invalid data, and dependency failures were tested.
- Whether production behavior matches the test environment.
- Whether business and security requirements are fully covered.

A test can call a function and pass through every line of code without any assertion. In that case, coverage may be high while the test verifies no behavior. Therefore, coverage is evidence of execution extent and must be combined with assertions, test quality, reviews, and business risk.

### General formula

For each type of coverage:

\[
\text{Coverage} = \frac{\text{Number of executed units}}{\text{Total number of executable units}} \times 100\%
\]

The difference lies in the "unit" being counted. Line coverage counts executable lines; branch coverage counts branching outcomes; instruction coverage counts instructions defined by the tool at the execution level, typically bytecode or machine instructions depending on the tool.

## 3. Line coverage

Line coverage measures the proportion of executable source code lines that were run at least once in the test suite.

\[
\text{Line coverage} = \frac{\text{Number of executable lines run}}{\text{Total number of executable lines}} \times 100\%
\]

Example:

```java
int shippingFee(boolean member, int subtotal) {
    if (member && subtotal >= 5000) {
        return 0;
    }
    return 300;
}
```

Suppose the test suite only calls the function with `member = true` and `subtotal = 6000`. The execution path runs the condition line and the `return 0` line; the `return 300` line has not run. If the tool counts three executable lines in the function body as the denominator, the illustrative line coverage is 2/3, or roughly 66.7%.

### Advantages

- Easy for developers to understand because reports can directly highlight lines that ran or did not run.
- Helps locate code areas that have no tests at all.
- Usually easy to track by file, module, and new code.
- Useful when starting to build coverage measurement habits.

### Limitations

- A single line may contain multiple expressions or conditions; simply executing the line can cause line coverage to mark it as covered.
- A conditional line may run while only one outcome (true or false) is tested.
- A single line may contain multiple statements; line coverage does not necessarily tell whether each statement ran.
- Reports depend on source mapping, debug information, and how the tool determines executable lines.

For example, the line `if (member && subtotal >= 5000)` can be executed when `member` is `false`. In that case, the expression `subtotal >= 5000` may be skipped due to short-circuiting. Line coverage still records the conditional line as executed, but it has not proved both operands were evaluated.

## 4. Branch coverage

Branch coverage measures the proportion of possible branching outcomes that were executed. With a simple `if` statement, there are usually at least two outcomes: condition true and condition false. With `switch`, branches correspond to the choices recognized by the tool. With short-circuit logical expressions, how the tool counts branches may depend on bytecode and metric definitions.

\[
\text{Branch coverage} = \frac{\text{Number of executed branch outcomes}}{\text{Total number of executable branch outcomes}} \times 100\%
\]

In the fee calculation example above, the `if` statement has two outcomes at the overall condition level:

- True: customer is a member and `subtotal` reaches the threshold; fee is 0.
- False: overall condition is not true; fee is 300.

If tests only run the true branch, branch coverage for the overall condition is 1/2, or 50%. Even though the conditional line was executed, the false branch remains untested.

### Why does branch coverage complement line coverage?

Line coverage shows that the conditional line ran. Branch coverage shows which branching outcomes were traversed. For code with many conditions, branch coverage often reveals gaps that line coverage does not show.

For example, adding a test with `member = false` executes the false branch of the overall condition. However, because the `&&` operator evaluates with short-circuiting, the `subtotal >= 5000` side is not evaluated in that run. To test the case of a member whose subtotal is below the threshold, you must add a test with `member = true` and `subtotal = 3000`. Depending on how the analyzer counts bytecode branches, this case may reveal an additional uncovered branch.

### Limitations of branch coverage

- Branch coverage does not equate to testing every input combination.
- It does not necessarily require every sub-condition in a logical expression to have both true and false outcomes.
- It does not cover every possible path through multiple conditional statements and loops.
- With many branches, the number of paths can grow very rapidly; some paths are even infeasible.
- Which branches are counted can differ between tools due to how source or bytecode is analyzed.

Branch coverage is generally stronger than line coverage at detecting unexecuted branches, yet it still does not prove tests verify the right outcome on each branch.

## 5. Instruction coverage

Instruction coverage measures the proportion of tracked executable instructions that were run. The measurement unit depends on the platform and tool. For some Java tools, instruction coverage is calculated on bytecode instructions generated after compilation. For other tools, the unit may be an instruction or operation at another representation level.

\[
\text{Instruction coverage} = \frac{\text{Number of executable instructions run}}{\text{Total number of executable instructions}} \times 100\%
\]

Instruction coverage is often more granular than line coverage because a single source line can compile into multiple instructions. An executed line does not mean all corresponding instructions ran. For example, short-circuit logical expressions can generate branching instructions; a test following one path will not execute instructions belonging exclusively to the other path.

### Advantages

- Can expose execution gaps inside a single source line.
- Useful when the tool measures at the bytecode or execution level capable of distinguishing small operations.
- Can provide a more detailed view when analyzing complex code snippets.

### Limitations

- Harder to interpret directly than line coverage because developers must relate executable instructions back to source code.
- Results depend on compiler, optimizations, bytecode, runtime, and tool version.
- A compiler change can alter the number of instructions even when source code does not change.
- Instruction coverage does not replace branch coverage; tools may report both because they answer different questions.
- Percentages from two analyzers cannot be compared directly if their definitions of instruction differ.

When reading a report, consult the tool's documentation to see at what level "instruction" is defined, how unexecutable instructions are counted, and how compiler-generated code is handled.

## 6. Comparing the three coverage types

| Criterion | Line coverage | Branch coverage | Instruction coverage |
|---|---|---|---|
| Measurement unit | Executable source code line. | Executable branching outcome. | Executable instruction as defined by the tool, typically bytecode-level or lower. |
| Question | Which lines ran? | Which branching outcomes ran? | Which executable instructions ran? |
| Strength | Easy to understand, easy to locate uncovered areas. | Shows missing true/false or switch branches. | More granular than source lines when one line produces many instructions. |
| Blind spot | Does not fully reflect branches or statements on the same line. | Does not cover every condition combination or every path. | Harder to relate to business meaning; depends on compiler and tool. |
| When to use | Want an easy-to-read indicator of executed code areas. | Want to check critical control outcomes. | Need instruction-level detail supported by the tool. |

There is no rule that instruction coverage must always be higher than branch coverage or line coverage. Their denominators differ, so percentages can be higher or lower depending on the program and tool. Compare using the same metric type, tool version, and measurement scope.

## 7. Example: a line executed yet branches still missing

Consider the function:

```java
boolean canAccess(boolean authenticated, boolean owner, boolean admin) {
    if (authenticated && (owner || admin)) {
        return true;
    }
    return false;
}
```

Suppose there is only one test:

```java
assertTrue(canAccess(true, true, false));
```

The test passes through the `if` line, the `return true` line, and verifies one permitted access case. The `return false` line has not run. Line coverage may show most lines in the function executed, yet one cannot conclude the authorization logic is thoroughly tested.

Cases to consider adding:

| Case | authenticated | owner | admin | Expected result |
|---|---:|---:|---:|---|
| Authenticated owner | true | true | false | Allow |
| Authenticated admin | true | false | true | Allow |
| Unauthenticated | false | true | true | Deny |
| Authenticated with no role | true | false | false | Deny |

These tests check key control outcomes and business rules. However, branch coverage alone still may not prove every sub-condition's independent effect was tested. A team may need condition coverage or Modified Condition/Decision Coverage (MC/DC) in systems with high safety or reliability requirements.

## 8. Branch coverage is not condition coverage or path coverage

These metrics are frequently confused:

| Metric | Passing condition | Example question |
|---|---|---|
| **Line coverage** | Each executable line ran at least once. | Was the conditional line executed? |
| **Branch coverage** | Each branch outcome recognized by the tool ran. | Were both true and false branches traversed? |
| **Condition coverage** | Each sub-condition had both true and false results per tool definition. | Has `owner` been both true and false? |
| **Path coverage** | Execution paths through the program are tested within defined scope. | Were path combinations across multiple branches executed? |
| **MC/DC** | Each sub-condition is shown to independently change the decision outcome, per MC/DC criteria. | Does changing `owner` alone change the result when other conditions are held appropriately? |

Exhaustive path coverage is typically infeasible for programs with loops or many branches because the number of paths can be huge or infinite. MC/DC is commonly used in certain domains with strict safety requirements; it should not be equated with ordinary branch coverage.

## 9. Choosing coverage types by testing goal

| Goal | Useful metric | Reason |
|---|---|---|
| Find code areas that have never run | Line coverage | Easy to see files and lines missing tests. |
| Check conditions and decision flows | Branch coverage | Reveals which control branches have not executed. |
| Analyze detailed instructions at bytecode/runtime level | Instruction coverage | Detects unexecuted instructions even when the source line is marked covered. |
| Check logic with multiple independent conditions | Condition coverage or MC/DC if appropriate | Helps inspect the impact of each sub-condition. |
| Check critical business flows | Combine coverage with scenario-based tests | Coverage alone cannot verify business rules. |

For typical applications, line coverage and branch coverage are usually the two most actionable metrics. Instruction coverage is helpful when the analyzer supports it and the team needs deeper investigation. For high-safety systems, apply domain-appropriate standards and testing methods rather than relying on a single generic metric.

## 10. Factors affecting coverage results

Coverage does not depend on tests alone. Build configuration and measurement scope also determine the results.

### Source and test scope

Clearly define which production code counts toward the denominator. Normally, test code should not be counted as production code when reporting product code coverage. Auto-generated code, vendor code, configuration files, and third-party libraries need separate policies. Overly broad exclusions can make coverage look higher than reality.

### Build and instrumentation

The tool must instrument the right artifacts or collect the right runtime data. If tests run on one build while the report analyzes class files from another build, coverage may be incomplete or mismatched against source. For bytecode-based instruction coverage, compiler versions and optimizations can affect instruction counts.

### Source mapping and debug information

Line coverage requires associating executable instructions with source lines. Missing debug information, source maps, or corresponding class files can prevent the report from displaying locations accurately. Check the build configuration and artifacts used to generate the report.

### Test suites executed

Reports only reflect tests that actually ran during the measurement session. If CI runs only unit tests without integration tests, branches executed only through integration may not be counted. When merging multiple reports, ensure they belong to the same commit and are not missing or overwritten.

### Unexecutable code and exceptions

Compilers may generate code that is practically unexecutable, or tools may exclude certain constructs from the denominator. Understand how the tool handles generated code, defensive code, exception handlers, and unreachable code. Every exclusion needs justification and narrow scope.

## 11. Reading a coverage report

When reviewing a report, do not look only at the overall percentage. Read in order:

1. **Confirm commit and build.** Does the report belong to the commit under review? Do artifacts match the build that ran tests?
2. **Confirm metric type.** Is this line, branch, or instruction coverage? How does the tool define the unit?
3. **Confirm denominator.** What is the total number of executable lines, branches, or instructions? Were any files excluded?
4. **Check scope.** Does the report cover the whole codebase, a module, a test suite, or new code?
5. **Find uncovered areas.** Prioritize critical modules, error branches, authorization conditions, and data processing.
6. **Open corresponding tests.** Check whether assertions and test data verify expected behavior.
7. **Compare against changes.** Inspect the diff to see whether missing coverage was introduced by the PR or already existed.

An example report might show:

| File | Line coverage | Branch coverage | Notes |
|---|---:|---:|---|
| `OrderPolicy.java` | 92% | 68% | Most lines ran, but several condition outcomes are missing. |
| `PaymentAdapter.java` | 84% | 82% | Need to check timeout errors and payment gateway responses. |
| `LegacyFormatter.java` | 45% | 30% | Legacy code area with low coverage; needs risk assessment and planning. |

Numbers in the table are illustrative examples. Do not infer test quality from percentage ordering alone; open the details and verify important cases.

## 12. Using coverage in PRs and quality gates

Coverage can support a quality gate, but conditions should be placed on new code to avoid forcing a small PR to resolve all legacy test debt.

A workflow might consist of:

1. CI checks out the exact commit and determines the baseline.
2. Build production code with agreed configuration.
3. Run required test groups and collect coverage reports.
4. Merge reports if there are multiple test tasks, ensuring they share the same commit and metric definitions.
5. Analyze line/branch/instruction coverage within the selected scope.
6. Quality gate evaluates new-code metrics alongside other conditions.
7. PR displays current value, threshold, covered unit counts, and links to missing lines/branches.

### Setting meaningful thresholds

There is no single coverage threshold suitable for every project. An 80% threshold might be a team's starting target, but consider:

- Application type and module risk level.
- Whether line or branch coverage is being used.
- Assertion quality and boundary cases.
- Testability of integration code, adapters, or generated code.
- Denominator and size of new code.
- Report stability and handling of missing data.

Do not allow a gate to pass when a report is not generated or belongs to the wrong commit. A "no data" status must be distinguished from 0% coverage or 100% coverage.

### Combining line and branch coverage

A gate can use line coverage as an easy-to-read metric while setting branch coverage for modules with significant decision logic. Do not combine two percentages into a single score because they have different denominators and meanings. Display each metric separately and explain which condition caused the gate to fail.

## 13. High coverage yet weak tests

Coverage proves only that code was executed, not that tests can detect defects. Signs of weak tests include:

- No assertions or overly broad assertions.
- Tests only check that the result is "not null" instead of verifying specific values and states.
- Not testing error branches, timeouts, invalid data, or denied permissions.
- Over-mocking so tests fail to verify important integrations.
- Tests dependent on execution order or environment data, making results unstable.
- Changing logic while tests still pass because the altered behavior is not checked.

A complementary technique is mutation testing: the tool makes small deliberate changes in the code, then sees whether tests fail when behavior is altered. If many mutations survive, tests may not be checking enough. Mutation testing is time-consuming and has limits; it provides supplemental evidence rather than replacing reviews and test design.

## 14. Example: adding tests for a fee-calculation branch

A PR adds a free-shipping rule for members whose orders meet a threshold. The initial test checks only the case of a member with a subtotal above the threshold.

The report shows the conditional line ran and the free-shipping branch executed. However, the default fee branch has not been tested. The reviewer requests adding cases for:

- Non-member with a high subtotal.
- Member with a subtotal below the threshold.
- Member with a subtotal exactly equal to the threshold.
- Subtotal equal to 0 or invalid values according to input rules.

After adding tests, line coverage may reach 100% for the function and branch coverage increases because both outcomes of the overall condition were executed. If the condition uses short-circuit operators, the team also checks cases to confirm each part of the expression is evaluated as expected. Tests must assert the exact fee amount, not merely confirm the function runs without throwing an exception.

This example shows that branch coverage helps find gaps in control flow, while assertions confirm business behavior.

## 15. Common pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Treating line coverage as proof all branches were tested. | False branches, errors, or sub-conditions may not have run. | Also inspect branch coverage and test boundary cases. |
| Equating branch coverage with condition coverage. | Some sub-conditions may lack both outcomes. | Read metric definitions; use condition coverage or MC/DC when needed. |
| Thinking instruction coverage is the same as lines executed. | Misses multiple instructions on the same line or bytecode differences. | Check how the tool defines instructions and map against source. |
| Comparing percentages from two different tools. | Denominators and counting rules may differ. | Compare using the same tool, version, configuration, and coverage type. |
| Counting test code in production coverage. | Percentages fail to reflect the product code needing testing. | Separate source/test scope and publish exclusions. |
| Excluding files to raise coverage. | Artificially shrinks denominator and hides risk areas from the report. | Exclude only with justification, narrow scope, and review. |
| Setting gates based solely on overall coverage. | Legacy debt blocks new PRs or weak new code is masked by covered legacy code. | Track new-code coverage and full-code coverage separately. |
| Running tests without checking the report belongs to the right commit. | Gate may evaluate stale data or the wrong build. | Bind the report to the commit SHA and corresponding artifact. |

## 16. Checklist for reading and using coverage

### Understanding metrics

- [ ] Know whether the tool is measuring line, branch, or instruction coverage.
- [ ] Understand the counting unit and how unexecutable code is handled.
- [ ] Do not confuse branch coverage with condition coverage or path coverage.
- [ ] Know the limits of the metric and do not interpret coverage as proof tests are correct.

### Verifying reports

- [ ] Report belongs to the exact commit and build.
- [ ] Required test suites ran and reports were merged properly.
- [ ] Source, tests, generated code, and excluded files are clearly configured.
- [ ] Denominator and measurement scope are visible.
- [ ] Important branches, error paths, and boundary cases have been reviewed.

### Applying in CI

- [ ] Baseline and new-code scope are accurate.
- [ ] Line and branch coverage are displayed separately if used together.
- [ ] Gate thresholds fit the risk and metric type.
- [ ] Missing or errored reports are not treated as passing.
- [ ] PR links to uncovered lines/branches and relevant tests.

Line coverage shows which lines of code ran; branch coverage shows which branching outcomes executed; instruction coverage shows which execution-level instructions ran as defined by the tool. When teams read the measurement unit properly, verify scope, and combine coverage with assertions and business context, they can use coverage to find testing gaps and improve code quality across commits and PRs.
