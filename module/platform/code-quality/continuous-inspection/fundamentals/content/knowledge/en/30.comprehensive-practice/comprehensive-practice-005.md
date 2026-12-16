# Introducing a Change with a New Defect and Tracking Pull Request Feedback

Continuous inspection delivers value when a team observes the entire lifecycle of a change: a developer creates a commit, opens a pull request (PR), CI builds and runs tests, the scanner analyzes code, the quality gate evaluates results, reviewers read feedback, and the author pushes a fix. This hands-on exercise simulates a Java change containing a boundary defect, sends it through a PR to observe feedback, and then uses tests and CI evidence to fix the defect.

The goal is not merely turning the pipeline from red to green. Learners need to know which check catches the bug, which check provides only metrics, which findings belong to new code, whether results tie to the exact commit, and what reviewers must inspect before approving. A business logic bug might not be detected by a static analyzer; only tests with accurate assertions prove expected behavior. Conversely, a quality gate can detect unmet coverage or maintainability conditions even when existing tests still pass.

In the **Continuous Inspection Fundamentals** module, this exercise uses rules, quality profiles, quality gates, and measures such as coverage, duplication, and complexity within the commit/PR/CI workflow. Perform this on a test repository or personal branch; never introduce intentional defects into release branches or production environments.

## 1. Learning Outcomes

After this exercise, learners will be able to:

- Create a branch and a new change containing a controlled defect.
- Write or read boundary-case tests to understand the defect.
- Commit and open a PR with a reviewable description.
- Track build, test, scanner, and quality gate results by exact commit SHA.
- Distinguish test failures, scanner findings, and gate failures.
- Read automated feedback, identify root causes, and prioritize actions.
- Fix the defect, push a new commit, and verify CI re-runs.
- Verify final evidence before approving/merging.

## 2. Preparing the Practice Environment

Requirements:

- A test Java repository with a Gradle wrapper.
- A JDK compatible with project configuration.
- Git and an SCM account with permission to create branches/PRs.
- A CI pipeline running builds and tests on PRs.
- Integrated scanner/quality gate if observing those results in the exercise.
- A target branch such as `main` protected under repository policy.

If the repository does not yet integrate a scanner, you can still practice the Git, PR, and test feedback portions. The scanner/gate portions can be simulated using learning-environment reports; do not assume every repository shares the same rules or thresholds.

### 2.1. Confirming Initial State

Before making changes, check the workspace:

```bash
git status --short --branch
git branch --show-current
git log --oneline -5
```

The workspace should be clean so the diff contains only the exercise's changes. If you have uncommitted personal work, preserve it and use an appropriate checkout/worktree per team workflow.

Verify the current build:

```bash
./gradlew test
```

Record the baseline results: commit SHA, test count, execution duration, and latest scanner/gate status if available. The baseline helps separate pre-existing defects from defects newly introduced by the PR.

## 3. Creating a Branch for the New Change

Update the target branch and create a dedicated branch:

```bash
git switch main
git pull --ff-only
git switch -c practice/inventory-boundary-bug
```

The branch name is an example only. Follow your real repository's naming convention. Record the base SHA before editing:

```bash
git rev-parse HEAD
```

Do not work directly on `main` or release branches. Isolating changes simplifies review, CI execution, and branch cleanup after finishing the exercise.

## 4. Introducing a Defective Change: Inventory Boundary Condition

Suppose a service is responsible for reserving item quantities. The business rules are:

- Requested quantity must be greater than 0.
- Cannot reserve more than available stock.
- Reserving an amount exactly equal to remaining stock is allowed.

The original version might look like this:

```java
public final class InventoryService {

    public Reservation reserve(int requestedQuantity, int availableQuantity) {
        if (requestedQuantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        if (availableQuantity < 0) {
            throw new IllegalArgumentException("Available quantity cannot be negative");
        }
        if (requestedQuantity > availableQuantity) {
            throw new InsufficientStockException();
        }
        return new Reservation(requestedQuantity);
    }
}
```

To introduce an intentional defect in the practice branch, change the comparison operator from `>` to `>=`:

```java
if (requestedQuantity >= availableQuantity) { // BUG: rejects the exact-stock case as well
    throw new InsufficientStockException();
}
```

This is an off-by-one error: when `requestedQuantity` equals `availableQuantity`, the system rejects a valid request. For instance, requesting 5 items when exactly 5 remain should succeed, yet the defective code throws `InsufficientStockException`.

### 4.1. Existing Tests That Miss the Boundary

Suppose the current test suite has two cases:

```java
class InventoryServiceTest {

    private final InventoryService service = new InventoryService();

    @Test
    void reservesWhenRequestedQuantityIsBelowAvailableStock() {
        Reservation reservation = service.reserve(3, 5);

        assertEquals(3, reservation.quantity());
    }

    @Test
    void rejectsWhenRequestedQuantityExceedsAvailableStock() {
        assertThrows(
            InsufficientStockException.class,
            () -> service.reserve(6, 5)
        );
    }
}
```

Both tests pass even though the `>=` defect exists, because the equality case is never tested. This illustrates a test suite missing an important boundary condition.

### 4.2. Running Tests After Introducing the Defect

```bash
./gradlew test
```

Running only existing tests may keep the pipeline green. That does not prove logic correctness; it only indicates the currently tested cases passed. Record this result to compare once a regression test is added.

## 5. Committing and Opening the First PR

Inspect the diff:

```bash
git diff --check
git diff
git status --short
```

Commit the intentionally defective change:

```bash
git add src/main/java src/test/java
git commit -m "practice: add inventory reservation boundary change"
git push -u origin practice/inventory-boundary-bug
```

Adjust `git add` paths to your repository structure. Avoid `git add .` if the workspace contains unrelated files outside the exercise.

Open a PR from `practice/inventory-boundary-bug` into `main`. Clearly explain that this is a practice exercise on a test repository and state the business rule that must hold. For example:

```markdown
## Objective
Practice tracking continuous inspection feedback for a Java change.

## Changes
- Adjusted inventory reservation logic.
- Intentionally introduced a boundary-condition defect to observe feedback.

## Expected Behavior
A request equal to exact available stock must succeed.

## Testing
Gradle unit tests and repository PR checks.

## Notes
This is a practice change on a test branch/repository; not intended for release.
```

The PR description must help reviewers understand scope and intent. Never conceal intentionally planted defects in a practice environment.

## 6. Tracking Initial PR Feedback

After opening the PR, inspect each check individually. Do not look only at an overall green/red status.

| Check | Question to Answer |
|---|---|
| Checkout/build | Did the runner fetch the exact source SHA and build cleanly? |
| Unit tests | Which tests passed/failed? Which assertion reveals the defect? |
| Coverage | Was the report generated and imported properly? Is the new code tested? |
| Static analysis | Are there new findings from enabled rules/profiles? |
| Quality gate | Which specific conditions passed/failed? |
| PR review | Did reviewers spot untested business cases? |
| Required checks | Did all mandatory checks complete on the exact commit? |

### 6.1. Distinguishing Three Feedback Types

**Test failure** indicates an assertion failed or the test process errored. In this example, without an equality test, the test suite may not yet detect the defect.

**Static analysis finding** is an alert from a rule/analyzer, such as a code smell, security issue, or structure worth reviewing. A static analyzer does not necessarily know the application's inventory rules, so you cannot assume it will catch the `>=` bug.

**Quality gate failure** means one or more gate conditions failed. A gate can fail due to coverage, issue severity, duplication, or another metric. A gate failure is neither synonymous with a test failure nor necessarily tied to a single finding.

### 6.2. Verifying Results Are Tied to the Exact Commit

Record:

- PR number/ID.
- Current head commit SHA displayed on the PR.
- Commit SHA checked out by CI.
- Pipeline/run ID and attempt.
- Scanner analysis task ID if available.
- Quality gate result for that exact task.

If the PR receives a new commit while an earlier pipeline is still running, the old result still belongs to the old SHA. Wait for checks on the new head SHA; never use a previous commit's status to approve the current revision.

### 6.3. Reading Coverage Properly

If the gate checks coverage on new code, verify that JaCoCo XML or an equivalent report was generated and imported by the scanner. Low coverage can signal missing tests, or it can stem from a wrong report path, bytecode/source mismatch, or wrong baseline. Verify report validity before writing more tests or changing thresholds.

## 7. Adding a Regression Test to Expose the Defect

After observing the initial PR, add a test for when requested quantity equals available stock:

```java
@Test
void reservesWhenRequestedQuantityEqualsAvailableStock() {
    Reservation reservation = service.reserve(5, 5);

    assertEquals(5, reservation.quantity());
}
```

Run just this test or the full suite:

```bash
./gradlew test --tests '*InventoryServiceTest'
```

With the defective `>=` code, this test fails because `InsufficientStockException` is thrown instead of returning a reservation. This is concrete proof of the logic bug.

### 7.1. Reading Failure Output

When a test fails, record:

- Failing test name.
- Expected behavior vs. actual behavior.
- Exception or assertion message.
- Stack trace pointing to the relevant line of code.
- Commit SHA under test.

Never modify tests to accept faulty behavior. Tests must reflect agreed business rules.

### 7.2. Why Might Static Analysis Miss This Defect?

The `>=` condition is valid Java syntax and appropriate in many contexts. The analyzer does not know all business rules of `InventoryService`. Therefore, the bug is caught only when tests or reviews verify the boundary condition. This illustrates why static analysis must be paired with test design and human review.

## 8. Reading Quality Gate and Scanner Feedback

If the pipeline includes a scanner, open the analysis details rather than looking only at the badge.

Hypothetical results table example:

| Condition | Illustrative Threshold | Actual | Outcome |
|---|---:|---:|---|
| New-code coverage | ≥ 80% | 72% | Fail |
| New-code duplication | ≤ 3% | 1.5% | Pass |
| New blocker issues | 0 | 0 | Pass |
| New critical issues | 0 | 0 | Pass |

These thresholds are illustrative only. If coverage fails, inspect the report, new-code scope, and tests. If duplication fails, inspect clone locations and business meaning. If issues fail, open the rule, severity, and code context.

In this exercise, the off-by-one bug might not generate a static finding. If the quality gate passes while tests still omit the equality case, that shows the gate reflects only configured conditions and submitted data. Reviewers must still evaluate acceptance criteria and test gaps.

### 8.1. If the Scanner Does Not Run Because Tests Failed

Some pipelines place the scanner after tests and halt the job on test failure. In that case, the PR shows the test failure first; the scanner has no new result yet. Do not interpret this state as a passing or failing quality gate. Fix the test/code per workflow and let the pipeline re-run.

### 8.2. If the Scanner Runs Independently

Some pipelines split tests and static analysis into separate jobs. The scanner might complete even when tests fail, yet the coverage report may be missing or invalid. Distinguish scanner execution status from quality gate results and verify report provenance.

## 9. Fixing the Defect with a Minimal Change

Once the regression test proves the defect, fix the condition:

```java
if (requestedQuantity > availableQuantity) {
    throw new InsufficientStockException();
}
```

Change only the operator from `>=` to `>`. There is no need to rewrite the entire service to address this defect.

Re-run tests:

```bash
./gradlew test
```

Expected results:

- Request below stock: passes.
- Request equal to stock: passes.
- Request above stock: throws `InsufficientStockException` as expected.
- Zero or negative quantity: rejected per contract.
- Negative stock: rejected per contract.

### 9.1. Inspecting the Diff After the Fix

```bash
git diff --check
git diff
git status --short
```

Ensure the diff contains only the bug fix and related regression test. If out-of-scope changes appear, determine their origin before committing.

### 9.2. Committing the Fix

```bash
git add src/main/java src/test/java
git commit -m "fix: allow reservation when stock exactly matches request"
git push
```

Push the new commit to the same PR branch. The PR head SHA changes, so required checks must re-run or be confirmed valid for the new revision per repository policy.

## 10. Tracking the Second Feedback Loop

After pushing the fix:

1. Confirm the PR displays the new head SHA.
2. Wait for the new pipeline triggered for that revision.
3. Inspect build and all unit tests.
4. Confirm the new regression test executed.
5. Confirm the coverage report was generated from the current build.
6. Read scanner findings and quality gate for the exact analysis task.
7. Confirm review comments have been addressed.
8. Review the diff from the previous commit to the fix commit.
9. Confirm all required checks have completed.

If the old pipeline finishes after the new pipeline, its result still belongs to the old SHA. Never let an older status overwrite or represent the new head.

### 10.1. Before-and-After Comparison

| Evidence | Before Fix | After Fix |
|---|---|---|
| Source condition | `requestedQuantity >= availableQuantity` | `requestedQuantity > availableQuantity` |
| Equality boundary test | Missing | Regression test present |
| Test result | Existing tests may pass | Boundary test and full suite pass |
| Coverage | May miss branch/boundary condition | New report reflects added test |
| PR head SHA | Bug-introducing commit | Fix commit |
| Quality gate | From pre-fix analysis result | From new commit's analysis task |

Do not assume coverage or the gate automatically passed after fixing; read actual values and statuses from the pipeline.

## 11. How Should Reviewers Respond?

A constructive review comment describes behavior, risk, and verification steps. For example:

> When `requestedQuantity` equals `availableQuantity`, the `>=` condition still throws `InsufficientStockException`. Per the reservation rule, a request matching exact available stock must succeed. Please change the condition to reject only when requested quantity exceeds available stock and add a test for the equality case.

Reviewers should distinguish:

- **Blocker/required change:** defect breaking business logic or violating mandatory policy.
- **Suggestion:** readability improvement not necessarily blocking merge.
- **Question:** asking the author to clarify a contract or assumption.
- **Accepted exception:** used only with justification and proper approval.

Do not ask authors to fix verified false positives. Conversely, do not downgrade a clear business defect into a suggestion merely to merge a PR faster.

## 12. Reference CI Configuration

A simple GitHub Actions workflow can run tests and the scanner on PRs:

```yaml
name: continuous-inspection

on:
  pull_request:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout PR revision
        uses: actions/checkout@v4
        with:
          fetch-depth: 0
          persist-credentials: false

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Run tests and coverage
        run: ./gradlew clean test jacocoTestReport

      - name: Run static analysis
        run: ./gradlew sonar
```

This is an illustrative configuration. Pin actions by commit SHA if repository policy requires it; use the right JDK/Gradle versions; configure the task graph so the scanner runs only after bytecode and reports are ready; and supply scanner tokens per the organization's trust policy. Never expose high-privilege secrets to untrusted PR code. Some scanner plugins use different task names or require a separate step to wait for the quality gate; follow your actual setup.

### 12.1. Required Checks and Branch Protection

Repositories can require checks such as `verify` and the quality gate status before merging. Ensure checks tie to the exact commit SHA, pending/unknown states are never treated as passing, and PRs receive human review per policy.

### 12.2. Waiting for Server-Side Analysis Processing

A successful scanner upload does not necessarily mean the quality gate has been computed. If the server processes asynchronously, CI must wait for the exact analysis task ID to reach a terminal state before publishing the gate result. Never query an ambiguous "latest" project result.

## 13. Recording Exercise Results

Upon completion, record:

| Item | Value to Record |
|---|---|
| Repository/PR | Repository name and PR ID |
| Base SHA | Baseline commit before creating branch |
| Bug commit SHA | Commit containing the `>=` condition |
| Fix commit SHA | Commit changing the condition to `>` |
| Regression test | Test name for exact-stock case |
| CI run IDs | Pipeline runs before/after fix |
| Test feedback | Which test failed and failure message |
| Scanner task IDs | Corresponding analysis tasks if any |
| Quality gate | Gate conditions pass/fail before and after |
| Review feedback | Key comments and resolution |
| Conclusion | Evidence confirming the defect was fixed |

Do not record tokens, secrets, or customer data in the exercise report. Include only required SHAs, run IDs, and technical outcomes.

## 14. Extension Exercises

After the main exercise, try these variations on a test branch/repository:

### Exercise A: Missing Tests Without an Obvious Bug

Add a valid business branch without adding tests. Observe coverage/new-code gates if configured in the project. Then write tests with behavioral assertions and compare reports.

### Exercise B: Controlled Duplication

Add two similar mapping snippets across two methods. Observe whether the scanner detects the clone under current rules/profiles. Review whether an abstraction should be extracted or whether the two snippets have independent business lifecycles.

### Exercise C: Increasing Complexity

Add several conditional branches to a method in a sandbox. Inspect the complexity metric and rule threshold. Refactor by responsibility while preserving test behavior, then compare before/after metrics.

### Exercise D: Observing Stale Checks

Push a new commit while an earlier pipeline is still running. Record each run's SHA and verify the older result is not used as the status of the new PR head.

### Exercise E: Inspecting a False Positive

Pick a finding in the sandbox, read the rule and code context. If verified inapplicable, document rationale and follow narrow adjudication/exclusion procedures per policy; never disable a rule project-wide.

## 15. Exercise Completion Checklist

- [ ] Baseline branch and commit SHA recorded.
- [ ] Dedicated branch created for the exercise.
- [ ] Intentional off-by-one change created in test code.
- [ ] Confirmed existing tests missed the exact-stock case.
- [ ] Committed and opened a PR with a clear description.
- [ ] Inspected build/test/scanner/gate statuses instead of just overall color.
- [ ] Recorded PR head SHA and run/task IDs.
- [ ] Added a regression test for the boundary case.
- [ ] Observed test failure on the defective code.
- [ ] Fixed the condition while preserving business contract.
- [ ] Re-ran the full test suite.
- [ ] Pushed the fix commit and verified pipeline ran on the new SHA.
- [ ] Inspected scanner report and quality gate for the exact analysis task if applicable.
- [ ] Reviewer feedback addressed and categorized.
- [ ] Required checks passed and final evidence recorded.
- [ ] Practice branch closed/deleted per workflow upon completion.

## 16. Key Terms to Remember

| Term | Meaning |
|---|---|
| Pull request (PR) | Request to integrate changes from a source branch into a target branch |
| Regression test | Test preventing a previously detected defect from returning |
| Off-by-one error | Defect caused by a boundary condition or being off by a single unit |
| CI check | An automated verification step executed on a commit/PR |
| Static analysis | Rule-based inspection of source/bytecode without running the full application |
| Quality profile | Set of rules and parameters applied to a project/language |
| Quality gate | Set of conditions evaluating quality results |
| New-code coverage | Coverage within the new-code scope per tool baseline |
| Analysis task | Server-side job processing scanner reports |
| Head SHA | Current commit on the PR's source branch |
| Required status check | Check that must pass before merging |
| Human review | Reviewer evaluation of behavior, design, and risk |

The exercise concludes once the learner has created a defective change on a test branch, opened a PR, tracked feedback on the exact commit, added a regression test, fixed the root cause, and re-verified all checks. Tests prove business behavior; scanners provide findings and measures within rule/profile scope; quality gates enforce configured conditions; and reviewers assess what tools cannot conclude alone. By clearly distinguishing feedback sources and preserving before/after evidence, teams can use PRs as a genuine continuous inspection loop rather than treating CI as a simple green or red light.
