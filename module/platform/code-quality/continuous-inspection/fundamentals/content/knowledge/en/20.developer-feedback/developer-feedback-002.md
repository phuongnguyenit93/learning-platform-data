# Choosing a Quick Check Suite Before Sending Changes

Before sending a change to the repository, a developer should run a short check suite to catch fixable errors immediately while the context is still fresh. This suite typically includes reviewing the diff, checking formatting, fast linting or static analysis, and running tests directly related to the modified code. More time-consuming checks can run in the next step or in CI, depending on the risk level of the change.

A useful quick check suite balances three factors: early enough feedback, detection of meaningful issues, and not imposing excessive waiting costs. Running a large number of commands does not automatically make a change safer if the results are hard to understand, redundant, or frequently false-alarming. Conversely, running only a formatter is insufficient for changes involving business logic, data, or authorization.

In a continuous code quality inspection workflow, checks on the developer's machine complement rules, quality profiles, quality gates, and the CI pipeline. They help address issues early; CI provides a consistent check in a shared environment. A quick check suite should be chosen based on the type of change, impact scope, and risk, then tuned based on evidence from real bugs and response times.

## 1. Purpose of the Quick Check Suite

A quick check suite is a small set of steps that can be run frequently before committing, pushing, or opening a PR. The main goal is to answer these questions early:

- Does the diff contain only the intended changes?
- Does the code follow formatting and basic conventions?
- Are there obvious errors that a formatter, linter, or analyzer can detect?
- Do the tests closest to the modified behavior pass?
- Did the change accidentally introduce secrets, auto-generated files, or data that should not be committed into the diff?
- Is there enough initial evidence to confidently send the change for someone else to review?

The quick check suite does not need to prove the entire system is completely correct. It helps reduce easily detectable errors before the change moves further along the workflow. Checks requiring an integration environment, large datasets, or long runtimes can still be performed in CI or specialized stages.

### Why Is Early Feedback Valuable?

When a test fails right after editing a method, the author usually clearly remembers the conditions and intent just changed. If the error is only discovered after many commits or in a long pipeline, finding the root cause can take extra time. Fast feedback also reduces review cycles spent on formatting errors, unused imports, obviously broken tests, or warnings that could have been handled locally.

However, speed is only meaningful when results are reliable enough. A flaky test running in a quick check can erode developer trust in the entire process. An overly noisy rule can cause important warnings to be ignored. Therefore, choose checks with good signal and clear remediation steps.

## 2. Principles for Selecting Checks

Do not copy the entire CI pipeline to a personal machine. Select check steps according to the following criteria:

1. **Relevance to the change:** can the check step detect defects in the files, modules, or behavior just modified?
2. **Feedback speed:** is the result fast enough to run frequently?
3. **Reliability:** do the same inputs give stable results, or does it frequently fail randomly?
4. **Actionability:** does the message clearly point out the rule, file, line, or test to look at?
5. **Risk level:** does the change affect data, security, API contracts, or critical business flows?
6. **Environment cost:** does the check require a database, external services, credentials, or heavy resources?
7. **Minimal redundancy:** does this step add a different signal compared to steps already run?

A fast and stable formatter is suitable for running frequently. An integration test suite needing to spin up multiple services may be more suitable for CI or a deliberate command when changes are relevant. For authentication or authorization code, higher checking costs may be justified because the consequences of errors are severe.

### Distinguishing Runtime and Detection Value

| Check Type | Typical Signal Provided | Relative Cost | Common Usage |
|---|---|---|---|
| Reviewing diff and Git status | Unexpected files, missing or extra changes | Very low | Before every commit |
| Formatter | Formatting and presentation conventions | Very low | Run automatically or before commit |
| Linter and import checks | Certain syntax errors, conventions, and suspicious code patterns | Low | Run frequently on changed files |
| Fast static analysis | Potential bugs or rule violations | Low to medium | Run by module or appropriate file set |
| Relevant unit tests | Behavior of functions, classes, or small components | Low to medium | Run after editing logic |
| Module or integration tests | Interactions between components | Medium to high | When changes have cross-component scope |
| Full test suite and full analysis | Broad regression and project-wide quality trends | High | CI, before merge, or before release |

Actual times depend on the language, repository size, cache, developer machine, and configuration. Measure in your project rather than treating this table as a fixed time guarantee.

## 3. Organizing Feedback into Tiers

A practical way to organize checks is to gradually expand the check scope as the change approaches sharing and merging.

1. **While editing — instant feedback:** the IDE or editor displays syntax errors, formatting, imports, data types, and certain rules that can run on file save.
2. **Before commit — fast local checks:** inspect staged diff, run lint, fast static analysis, and relevant tests. The goal is to submit a commit with clear scope and no easily detectable errors.
3. **Before push or opening a PR — scoped verification:** run additional module tests, dependency checks, or necessary builds if the change touches multiple components.
4. **In CI — standardized checks:** run the required check suite, collect coverage and analysis reports, and evaluate the quality gate on the exact commit and shared configuration.

These tiers can be adjusted based on project size. For a small library, a single `check` command may run fast and suffice. For a large monorepo, there should be per-module check commands and a full pipeline for the entire repository.

## 4. Start by Reviewing the Diff

Before running tests, confirm Git is tracking the exact expected files. This helps catch personal configuration files, logs, artifacts, secrets, or out-of-scope changes early.

Basic Git commands:

```bash
# View file status
git status --short

# View unstaged changes
git diff

# View staged changes
git diff --cached

# View list of changed files
git diff --name-only

# Check for whitespace errors in staged changes
git diff --cached --check
```

If no files are staged yet, `git diff --cached` may show no changes; in that case, view `git diff` and explicitly decide which files to include in the commit. If there are both staged and unstaged changes, inspect the two groups separately to avoid accidentally committing incomplete parts.

### Things to Look for in the Diff

- Are there auto-generated files, build files, or logs that should not be committed?
- Are there unexpected configuration, dependency, or migration changes?
- Are there credentials, tokens, private keys, or sensitive data?
- Did deleting or renaming files affect imports, packages, or build configurations?
- Were tests updated along with the new behavior?
- Do comments, variable names, and documentation still accurately reflect behavior after edits?

Check for secrets with a dedicated tool if the project has one configured. Manual string searching does not guarantee detecting every type of credential. If a secret is suspected to have entered Git history, handle it according to the organization's incident response process rather than merely deleting the line from the working tree.

## 5. Selecting Checks by Change Type

The type of change is a practical basis for deciding quick checks. A change that only edits comments may only need a formatter and diff review. A change editing shipping threshold conditions needs branch and boundary case tests. A change updating dependencies needs additional build and compatibility checks.

| Change Type | Quick Checks to Consider | When to Expand |
|---|---|---|
| Formatting, comments, variable renames without behavior change | Formatter, lint, diff review | When renaming affects APIs or reflection |
| Editing logic inside a function | Relevant unit tests, lint, static analysis | When the function is widely used or has many branches |
| Changing business rules | Standard, boundary, and error case tests | When the rule affects multiple modules or legacy data |
| Editing API or DTO | Compile, unit tests, contract tests if available | When there are other consumers or backward-compatibility changes |
| Database or migration changes | Migration checks, repository and schema tests | When data upgrades or rollbacks are needed |
| Authorization or authentication changes | Allow/deny permission tests, security analysis | When affecting multiple roles or sensitive data |
| Changing dependencies or build config | Dependency resolution, compile, and relevant tests | When changing major versions or runtime/JDK |
| Multi-module refactoring | Unit tests of edited areas, compile dependent modules | When changing boundaries or cross-system flows |

It is not necessary to run every check in the table for every PR. Pick steps capable of detecting the specific risks of the change, then let CI perform the broad checks prescribed by the project.

## 6. Recommended Quick Check Suite for a Java Project

For a Java project using Gradle, a basic check suite might include:

```bash
# Check formatting if the project has a formatter task
./gradlew formatCheck

# Run quality checks and tests attached to the check lifecycle
./gradlew check
```

The formatter task name is just an example; the project may use Spotless, ktlint, another formatter plugin, or have no such task. `check` usually aggregates verification tasks applied by plugins, though exact contents depend on the build configuration. Inspect the task graph and project documentation to know what the command actually runs.

With Maven, common commands are:

```bash
mvn --batch-mode test
mvn --batch-mode verify
```

`test` runs up to the test phase in the Maven lifecycle; `verify` runs additional steps bound to subsequent phases. If an analysis plugin is bound to `verify`, this command may run analysis as well. Do not assume the shorter command always includes all rules of the quality profile.

### Run Targeted Tests First

When editing only one module or one test class, use the test selection supported by the build tool. For example, with Gradle:

```bash
./gradlew test --tests "com.example.order.OrderServiceTest"
```

With Maven Surefire, you can select a test class with the appropriate property:

```bash
mvn -Dtest=OrderServiceTest test
```

Class and package names must be replaced with the actual tests. Targeted tests provide fast feedback, but do not replace checking dependent components or the test suite in CI.

### Do Not Ignore Failing Results

If a command returns a non-zero exit code, read the test report or logs before committing. Do not use `|| true`, disable `failOnError`, or skip tasks just to continue. If the project has a valid baseline or suppression, exceptions must be explicitly managed according to policy.

## 7. Selecting Appropriate Lint and Static Analysis

Lint and static analysis can detect many issues before running the application: unused imports, naming conventions, suspicious null handling, missing exception handling, dangerous APIs, or complex structures.

When selecting rules to run fast, prioritize:

- Rules with high accuracy and actionable messages.
- Rules relevant to the type of code just changed.
- Rules with low runtime or supporting per-file/per-module analysis.
- Rules detecting high-impact issues such as potential bugs or vulnerabilities.
- Rules configured identically to CI to avoid unexplained differences between local and CI results.

For example, Checkstyle typically focuses on conventions and layout structure; PMD can detect certain suspicious code patterns and maintainability issues; SpotBugs analyzes bytecode for potential bugs; Error Prone adds checks during compilation. Specific tools and rules should be selected based on language, JDK version, and project configuration.

### Avoid Noisy Warnings

If a rule frequently reports false positives or does not fit the codebase, the team should investigate the configuration and context. You can adjust the profile or create a justified, narrowly scoped suppression. Do not mass-disable rules just to make quick checks run faster; instead, classify rules by runtime and detection value, keeping critical checks in CI.

## 8. Including Relevant Tests in the Check Suite

Tests should be selected based on behaviors the change may affect. A good quick check suite usually runs targeted tests first, then expands to module tests when needed.

### Commonly Useful Test Categories

- **Happy path:** do common valid flows continue to work?
- **Boundary cases:** are values just below, equal to, and just above thresholds handled properly?
- **Invalid input:** how is missing, malformed, or invalid data handled?
- **Error path:** do timeouts, exceptions, or unavailable dependencies behave appropriately?
- **Authorization:** are authorized users permitted and unauthorized users denied?
- **Regression:** did the test for an old bug reproduce before the fix and pass after the fix?

Do not pick a test just because it runs fast if it is unrelated to the change. For logic changes, a unit test directly verifying the new rule is usually more valuable than a broad test suite with no relevant assertions.

### How Does Coverage Support Test Selection?

Coverage can show which parts of code were executed when tests ran. Line coverage and branch coverage help identify lines or branches that have not been executed. However, coverage does not prove tests verify the right outcome. When viewing a quick report, read the test cases and assertions to confirm behavior.

If editing a method with multiple conditions, inspect which branches were not executed and add tests for important business cases. Do not pursue a high percentage target at all costs; prioritize high-risk and high-consequence behaviors.

## 9. Using Hooks and IDEs to Reduce Repetitive Work

The IDE can run formatters, inspections, and tests on save or on developer request. Git hooks can automatically run certain checks at points such as `pre-commit` or `pre-push`.

### Pre-Commit Hook

Pre-commit is typically suited for fast, deterministic, low-cost checks such as:

- Checking whitespace and formatting of staged files.
- Running the formatter on relevant files.
- Detecting secrets or disallowed files before committing.
- Running per-file lint or a very small set of tests.

Conceptual hook example:

```bash
#!/bin/sh
set -eu

git diff --cached --check
./gradlew formatCheck
```

This is only an example; `formatCheck` must exist in the project's build. If the formatter modifies files rather than just checking, the hook needs to notify the user to re-stage the modified files before committing so staged contents match the working tree.

### Pre-Push Hook

Pre-push can run module tests or broader checks before sending commits to the remote. Because hooks can slow down push operations, keep the scope reasonable and clearly publish which commands are executed. If developers need to push an experimental branch or are debugging an issue, the policy for bypassing hooks must be defined and traceable.

### Hooks Do Not Replace CI

Git hooks can be bypassed, not installed, or differ across personal machines. CI still needs to run required checks in a shared environment. Hooks are a way to bring feedback closer to the time code is written; quality gates and branch protection are the mechanisms that standardize acceptance results per repository policy.

## 10. Feedback Must Be Clear and Actionable

A quick check suite is only useful when developers understand what to do next. Messages should indicate:

- Which tool and rule detected the issue.
- Relevant file, line, or test.
- Why the issue matters or what consequences it could cause.
- Command or documentation to investigate further.
- Blocking level: mandatory fix before commit vs. needs discussion/review.

Example of a good message: "`OrderService.java:84` — free shipping branch lacks a test for an order total equal to the threshold; add a boundary test before submitting the PR." This message provides the location, the behavior to verify, and the next step.

Unhelpful messages often just say "quality check failed" or output hundreds of uncategorized warnings. If a tool produces many results, prioritize severe errors, new findings, and areas within the diff; provide links to detailed reports for the rest.

### Quick Triage of Results

| Result | Recommended Action |
|---|---|
| Formatter or lint fails due to obvious error | Fix locally and re-run that step |
| Relevant unit test fails | Determine if bug is in code or test; do not commit until cause is understood |
| Rule reports potential severe error | Read finding and verify before sending changes |
| Finding may be a false positive | Gather context, discuss with reviewer, and record exception if approved |
| Targeted tests pass but module tests have not run | Note the tested scope and run expanded steps when risk requires |
| Quick checks pass but CI fails | Use CI logs to identify differences in environment, config, or check scope |

## 11. Tuning the Check Suite by Risk and Response Time

There is no single optimal quick check suite for every repository. Teams should start with high-signal steps, measure duration, and tune based on actual data.

### Separating Commands by Purpose

Memorable commands can be provided, such as:

```text
check:fast       Check formatting, lint, and targeted tests
check:module     Check affected module and close dependencies
check:full       Run full test suite and full analysis
```

The command names above are illustrative conventions, not mandatory standards. What matters is that developers know what each command runs, roughly how long it takes under normal conditions, and what remains unchecked.

### Tracking Operational Metrics

Teams can track:

- Median and high-percentile duration of quick checks.
- Ratio of real failures vs. environment errors or flaky tests.
- Number of findings caught before PR vs. first seen in CI.
- Number of times CI catches bugs that quick checks could have caught earlier.
- False-positive or suppression rate per rule.
- Time from detection to when the developer understands and resolves the issue.

These metrics help spot overly slow steps, noisy rules, or check gaps. Do not use run counts or pass rates as individual targets; doing so can encourage skipping checks or optimizing numbers instead of improving quality.

### Updating When the Project Changes

When adding modules, changing JDKs, switching build tools, or introducing a new type of code into the repository, review the quick check suite. Verify whether each rule is still suitable, whether targeted tests cover new flows, and whether CI uses the same configuration. Each change to the check suite should be reviewed as part of the development process because it directly impacts developer experience and feedback reliability.

## 12. Example: Changing the Free Shipping Threshold

Suppose a PR changes the free shipping condition from orders reaching an old threshold to a new threshold. This is a business logic change directly affecting the amount customers pay.

An appropriate quick check suite might be:

1. View the staged diff to confirm only the policy, tests, and relevant config changed.
2. Run the formatter and lint on the order module.
3. Run unit tests for the fee calculation policy.
4. Add tests for orders below, equal to, and above the threshold.
5. Check regular customers and privileged customers if the policy distinguishes both groups.
6. Run module tests to verify APIs using the policy are unaffected.
7. Run fast static analysis and inspect new warnings on the modified code.

Illustrative test example:

```java
@Test
void appliesFreeShippingAtThreshold() {
    Order order = orderWithSubtotal(Money.of("100.00"));

    ShippingFee fee = policy.calculate(order);

    assertEquals(Money.zero("VND"), fee.amount());
}
```

This test only illustrates the assertion at the threshold; the `Order`, `Money`, `ShippingFee`, and policy types must be defined per the application. The actual test suite also needs cases below the threshold, above the threshold, and exception conditions.

If quick checks pass, the developer can submit the PR. CI continues running the full suite, coverage, duplication, complexity, scanner, and quality gate on the exact commit. If CI detects integration errors or configurations differing from the personal machine, those results must be investigated and used to improve quick checks where appropriate.

## 13. Pre-Submission Checklist

- [ ] Checked `git status` and confirmed only intended files belong to the change.
- [ ] Read both staged diff and unstaged diff if both exist.
- [ ] No secrets, logs, artifacts, or personal files included in the commit.
- [ ] Appropriate formatter and lint ran.
- [ ] Targeted tests for the modified behavior passed.
- [ ] Important boundary cases and error paths were considered.
- [ ] Fast static analysis ran if configured in the project.
- [ ] Coverage was read alongside test assertions when changing critical logic.
- [ ] New findings were triaged; exceptions have reasons and an accountable owner.
- [ ] Aware of which broader checks will still be performed by CI.
- [ ] Failing check commands were investigated, not bypassed just to commit.

Choosing a quick check suite before sending changes helps developers get feedback close to the time code is written, reduce easily avoidable bugs, and submit PRs with clear scope. When selecting checks by risk, keeping results stable, and letting CI verify comprehensively under the same rules, profiles, and quality gates, teams can improve code quality while maintaining an effective development pace.
