# Confirming a Fix with a Fresh Check

In the `CODE_QUALITY_FUNDAMENTALS` module, the goal is understanding the attributes that determine whether source code is **reliable, understandable, and changeable**. In the **Quality Gates** chapter, a fix has trustworthy evidence only when the required checks ran on **the exact version of code and configuration we intend to accept**. A green checkmark from an earlier run, a retained stale report, or a skipped test does not prove the current fix works properly.

Consider a scenario where a test reports a failure at a discount threshold. The developer changes the condition, runs the test, and sees it pass. Afterward, they edit one more line in the same method, update the test, and open a PR. Without re-running after the last edit, that earlier green result no longer represents the code under review. Similarly, a green pipeline on a parent commit or an earlier PR revision does not verify the new commit.

A **fresh check** is an execution traceable to the **exact revision, exact scope, exact configuration, and exact relevant inputs**, completed after all changes needing verification. "Fresh" here does not mean merely recent in time: a run that finished moments ago yet checked the wrong commit is still evidence for the wrong target.

After this lesson, learners can:

- Explain why an older green result loses validity once code or configuration changes.
- Verify the exact commit, merge candidate, workflow, toolchain, dependencies, and test scope.
- Reproduce the bug pre-fix and confirm the regression test catches the exact cause.
- Choose a risk-appropriate check set, from targeted tests to the full mandatory quality gate.
- Evaluate caches, incremental builds, test selection, flaky tests, and bounded retries.
- Read CI statuses, retain evidence, and clearly document unverified parts.

## 1. Why Must You Confirm with a Fresh Check?

A check result speaks only to **the inputs that specific run actually used**. If inputs change, the old result may no longer apply.

Changes that can invalidate prior evidence:

- Production code changed after tests ran.
- Tests or assertions changed; an older green test did not verify the new assertion version.
- Build config, rulesets, quality gates, or CI workflows changed.
- Dependencies, lockfiles, plugins, JDK, or environment images changed.
- File scope, modules, or selected test sets changed.
- An artifact built from another commit was reused.
- Results came from an older source branch state while the PR received new commits or merged updates from the target branch.
- Prior run timed out, was cancelled, or ran partially while an aggregated UI shows a misleading status.

### Green Results Must Tie to the Exact Checked Target

When reading CI, do not ask only "is there a green checkmark?" Ask:

1. **Which revision?** The commit SHA or tree the job checked out.
2. **Which configuration?** Workflow version, scripts, rulesets, build config, and parameters.
3. **Which environment?** JDK, OS/container, dependencies, and relevant environment variables.
4. **Which scope?** Modules, source sets, executed tests, skipped tests, and analysis types.
5. **Which outcome?** Steps executed, pass/fail/blocked statuses, and report completeness?
6. **Did anything change after the run?** Any commits, file edits, config updates, or test changes after the job finished?

A green pipeline on commit `A` does not verify commit `B` just because `B` followed right after `A`. Likewise, a green PR head pipeline may not verify the result after merging with the latest target-branch changes.

### Freshness Is Not Just a Timestamp

| Situation | Fresh Evidence for the Current Fix? | Reason |
| --- | --- | --- |
| Job just finished yet checked out an old commit | **No** | Checked the wrong revision |
| Job ran on latest commit, all required steps complete | **Yes**, within job scope | Inputs match the revision under verification |
| Job green on PR head, followed by a new commit | **No** for the new commit | Code changed after the run |
| Job green on PR head, merge queue creates a new merge candidate | **Insufficient** for merge candidate | Combined result may differ from PR head |
| Job uses valid cache keyed on all relevant inputs | **Possibly** | Caching does not automatically make results stale; must prove cache matches exact inputs |
| Job skips tests yet exits successfully | **No** for claiming test coverage | Tests never executed |
| Rerun passes after a failure on the same commit | **Adds evidence**, yet requires investigating the failure | Rerun does not erase prior flakiness or environment faults |

**Most recent run time does not replace revision identity.** Verify the commit and completion status before trusting a badge.

## 2. Define Exactly What Needs Verification

Before re-running everything, state **what the fix claims to solve**. Saying "fixed the bug" is too broad; a clearer verifiable claim is:

> "For orders with pre-discount subtotal equal to 500,000 VND, the 10% discount policy must apply. Orders just below the threshold receive no discount. The regression test must fail on the old code and pass on the fixed code."

A clear claim helps pick the right tests, avoiding running a huge suite that still misses the target bug.

### Build a Risk-Based Evidence Checklist

| Change Type | Targeted Evidence | Extended Evidence Potentially Needed |
| --- | --- | --- |
| Condition or calculation | Unit tests reproducing bug, boundary values, valid inputs | Related module tests, regression suite |
| Business state | Valid/invalid state transition tests, repeated operations | Integration tests with real transactions and data |
| SQL/schema/migration | Repository tests, migrations on matching schemas | Historical data tests, app version compatibility |
| HTTP/API/serialization | Status, payload, validation, and contract tests | Consumer/provider or end-to-end tests |
| Concurrency/idempotency | Contention, retry, duplicate request ID tests | Integration tests and post-commit invariant checks |
| Config/build/ruleset | Verify exact config, scope, and analyzer status | Re-run affected quality gates |
| Performance/resources | Benchmarks or load tests with documented data and load | Observe p95/p99, throughput, CPU, memory, and errors |
| Dependencies/security | Compatibility tests, relevant advisory/rule checks | Full dependency scan or security gate per policy |

Not every change needs every tier of checks. The goal is **never skipping mandatory evidence for changed risks**, while avoiding irrelevant checks that create false confidence.

### Distinguish Targeted Tests from Full Quality Gates

- **Targeted tests:** directly check the bug or changed behavior; usually fast and easy to diagnose.
- **Regression suite:** checks related behaviors that could be affected.
- **Quality gate:** project's mandatory conditions, potentially including builds, tests, static analysis, security, coverage, or other checks.
- **Post-merge checks:** verify the revision created by merge/merge queues or states close to release builds.

Passing targeted tests is a crucial signal, yet does not replace quality gates. Conversely, a green quality gate does not guarantee targeted tests have right assertions if the gate omitted or failed to run those tests.

## 3. Process for Verifying a Fix

A workflow applicable to PRs:

**Step 1 — Record the original bug.** Save inputs, state, error messages, failing commit, and reproduction conditions. Do not save just a screenshot of a red mark; record which exact test or behavior failed.

**Step 2 — Confirm the test reproduces the bug.** Run the test against pre-fix code or create an independent trial proving the failure. If running old code is impractical, explain how you confirmed the test separates wrong vs. right behavior.

**Step 3 — Write a regression test.** Expected values come from the confirmed contract; the test must fail for the target cause pre-fix, not due to setup, environment, or unrelated errors.

**Step 4 — Implement the fix.** Keep change scope clear, avoiding simultaneous edits to tests, rules, and configs without reason.

**Step 5 — Run targeted tests on fixed code.** Confirm tests pass and reports show they executed on the right revision.

**Step 6 — Run regression suite and relevant quality gates.** Verify control flows, integration, and mandatory checks are not skipped.

**Step 7 — Re-run after the final edit.** If code, tests, workflows, dependencies, or configs change after a green run, re-run affected steps on the final revision.

**Step 8 — Read results and save evidence.** Record commit, per-step statuses, test counts, skips, errors, and limits; never conclude from summary colors alone.

**Step 9 — Verify the revision to be merged.** If the target branch moved or the system uses a merge queue, ensure the merge candidate is checked per policy.

### Diagram from Bug to Evidence

```mermaid
flowchart TD
    A["Record bug and failing revision"] --> B["Create regression test"]
    B --> C{"Does test catch bug pre-fix?"}
    C -->|No| D["Recheck expectations, setup, and cause"]
    D --> B
    C -->|Yes| E["Fix code"]
    E --> F["Run targeted tests on new revision"]
    F --> G{"Tests pass and actually executed?"}
    G -->|No| E
    G -->|Yes| H["Run regression suite + quality gates"]
    H --> I{"All mandatory steps completed?"}
    I -->|No| J["Record blocked/failed and fix root cause"]
    J --> H
    I -->|Yes| K["Read reports, record limitations"]
    K --> L["Check merge candidate if applicable"]
```

This cycle stresses two points: regression tests must **actually catch the bug**, and post-fix verification must **run on the exact revision**.

## 4. Java Example: Proving a Test Catches the Bug Before and After Fix

Suppose the confirmed contract states: orders with pre-discount subtotal **500,000 VND or more** get a 10% discount; below the threshold, no discount applies. Results round to whole VND using `HALF_UP`.

### 4.1. Old Code with Threshold Bug

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

final class DiscountCalculator {
    private static final BigDecimal THRESHOLD =
            new BigDecimal("500000");
    private static final BigDecimal RATE =
            new BigDecimal("0.10");

    BigDecimal totalAfterDiscount(BigDecimal subtotal) {
        if (subtotal.signum() < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        // Bug: skips orders equal to the threshold.
        if (subtotal.compareTo(THRESHOLD) > 0) {
            return subtotal.multiply(BigDecimal.ONE.subtract(RATE))
                    .setScale(0, RoundingMode.HALF_UP);
        }
        return subtotal.setScale(0, RoundingMode.HALF_UP);
    }
}
```

With input `500000`, the old code returns `500000` while the contract requires `450000`. Tests running only `400000` or `600000` fail to catch this bug.

### 4.2. Regression Tests Need Independent Expectations

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class DiscountCalculatorTest {
    private final DiscountCalculator calculator =
            new DiscountCalculator();

    @Test
    void appliesDiscountAtExactThreshold() {
        BigDecimal actual = calculator.totalAfterDiscount(
                new BigDecimal("500000"));

        assertEquals(new BigDecimal("450000"), actual);
    }

    @Test
    void doesNotDiscountBelowThreshold() {
        BigDecimal actual = calculator.totalAfterDiscount(
                new BigDecimal("499999"));

        assertEquals(new BigDecimal("499999"), actual);
    }

    @Test
    void appliesDiscountAboveThreshold() {
        BigDecimal actual = calculator.totalAfterDiscount(
                new BigDecimal("500001"));

        assertEquals(new BigDecimal("450001"), actual);
    }
}
```

Expectations derive from the confirmed business rule, not from calling production code. On the old code, the exact-threshold test must fail; the two control tests protect below and above.

### 4.3. The Fix and Fresh Run

Change the condition to:

```java
if (subtotal.compareTo(THRESHOLD) >= 0) {
    return subtotal.multiply(BigDecimal.ONE.subtract(RATE))
            .setScale(0, RoundingMode.HALF_UP);
}
return subtotal.setScale(0, RoundingMode.HALF_UP);
```

After changing, re-run tests on the **revision containing the new condition**. Proper evidence includes:

| Check | Expected Result |
| --- | --- |
| Exact-threshold test on old code | Fails with expected 450,000, actual 500,000 |
| Exact-threshold test on new code | Passes with expected 450,000 |
| Below-threshold test | Passes with no discount applied |
| Above-threshold test | Passes with discount applied |
| Test task in CI | Executed status, not skipped |
| Report commit | Matches the revision containing fix and regression test |

CI will not always run two parallel jobs on old and new code. You can confirm pre-fix failure via a baseline run saving commit and report, or by temporarily applying the test to old code in a controlled worktree/branch. What matters is **evidence that the test distinguishes the bug**, not creating elaborate machinery for every fix.

### 4.4. What the Example Does Not Prove

Three unit tests do not verify that the DB stores the right price, the API returns the right JSON, promotion eligibility permissions hold, promotion stacking rules work, or two concurrent requests stay consistent. If the PR touches those boundaries, add matching checks. Bound conclusions accurately: "verified the threshold condition in calculator" is more truthful than "verified the whole checkout."


## 5. Verifying the Right Revision in PRs and Merge Queues

A PR typically involves multiple revisions:

- **Base commit:** version of the target branch the PR builds upon.
- **Head commit:** latest commit on the PR branch.
- **Merge result/candidate:** simulated result or temporary commit combining head with base.
- **Final merge commit:** actual commit recorded on the target branch, depending on merge strategy.

These revisions can hold different contents. Passing tests on head does not prove the merge result will pass if the target branch moved, conflicts were resolved, or the pipeline uses a merge queue.

### When a PR Receives a New Commit

Suppose:

1. Commit `A` is pushed; CI passes.
2. Author adds commit `B` editing tests or code.
3. The UI still shows a green job belonging to `A`.

That job **does not verify `B`**. You need a run on the new head or a platform-verified CI mechanism that safely reuses results only when all inputs remain equivalent. Never assume a green badge applies to a new commit just because it sits on the PR page.

If an edit touches only comments with no build impact, some systems optimize away re-running every job. Even then, required-check policies must clearly specify which changes permit result reuse and prove it reliably.

### When the Target Branch Changes

A PR may pass on base `A`, yet during review the target branch receives commit `B`. When merged, combined behavior may differ: both branches touched the same file, a shared API shifted, or a new test interacts with new code.

If the project requires merge-result verification, verify the **latest merge candidate** or let a merge queue re-run quality gates on the candidate. This is critical when concurrent edits touch dependencies, schemas, contracts, or shared configuration.

### Merge Queues and Required Check Statuses

With a merge queue, the platform creates a temporary revision combining the PR with queued predecessors. Results on PR head vs. merge candidate answer different questions:

| Checked Revision | Question Answered |
| --- | --- |
| PR head | Do the PR branch's own changes pass executed checks? |
| Merge candidate | Does the PR work when combined with base and changes ahead of it in queue? |
| Final branch commit | Does the final version on target branch match what policy verified? |

Exact names and revision creation vary by platform. Reviewers should inspect the **SHA bound to required checks** and branch protection rules rather than relying on generic labels like "CI."

### Post-Merge Checks When Needed

Even when a merge candidate passes, some projects run post-merge smoke tests or deployment verification. These check target-branch state or live deployment environments. They do not replace PR gates: they form an additional layer of evidence.

If a follow-up commit is added post-merge to fix an error, prior commit checks do not verify the new fix commit. The re-verification cycle applies to the new revision.

## 6. Caches and Incremental Builds: Using the Right Inputs

**Caching does not automatically make results stale.** Valid caches avoid recomputing reusable outputs when every input affecting the output remains identical. Trouble starts when cache keys or incremental logic omit an important input, or pipelines pull artifacts from the wrong revision.

### Which Inputs Should Caches Reflect?

Depending on the tool, cache keys or metadata may need to include:

- Commit or relevant source file contents.
- Build scripts, plugins, and toolchain versions.
- Dependency lock/version files and input artifacts.
- Compiler, analyzer, ruleset, and test runner configurations.
- Environment variables affecting outputs.
- Schemas, generated sources, or relevant fixture data.
- OS/architecture when outputs are platform-dependent.

Not every cache needs a full commit SHA. A downloaded-dependency cache can be shared across commits if artifact coordinates and checksums match; a test-result cache must tie to the code, config, and inputs the tests depend on. **Cache keys must fit the artifact type**, never applying one blanket rule everywhere.

### Signs Caching May Be Corrupting Evidence

- Editing a test file yet the runner reports zero tests run while pipeline claims checked.
- Changing rulesets yet the analysis report still carries old config timestamps/metadata.
- Generated sources fail to regenerate after schema edits.
- Incremental build skips dependent files or annotation processors.
- Restored cache artifact mismatches expected checksum or revision.
- CI serves a report uploaded from an older job without verifying commit.

When suspicious, inspect cache metadata, dependency graphs, and tool logs; re-run affected tasks with caching disabled or invalidated **in a controlled diagnostic run**. Do not wipe all caches on every build: that slows pipelines without fixing broken cache keys.

### Fresh Checks Do Not Mean Everything Must Be a Clean Build

A clean build helps when:

- Proving builds do not rely on leftover workspace artifacts.
- Changes touch generated code, compiler plugins, or dependency resolution.
- Evidence indicates incremental build bugs or cache inconsistency.

Incremental builds can be trustworthy if tooling tracks all inputs accurately and pipelines are verified. Reviewers should see **which outputs were reused and why**. Running "clean" does not replace verifying the exact commit, scope, and tests.

### Report Artifacts Must Also Bind to Revisions

Reports saved as artifacts for later review should include:

| Metadata | Why Needed |
| --- | --- |
| Commit/tree SHA | Know which exact code the report describes |
| Pipeline/job ID | Trace back to the run and raw logs |
| Timestamp and completion status | Distinguish finished jobs from partial artifacts |
| Toolchain/ruleset versions | Understand how results were generated |
| Source/test scope | Know what was and was not checked |
| Cache/incremental metadata where relevant | Identify whether outputs were reused |

An artifact stating just "0 errors" without revision and scope has very low investigative value.

## 7. Test Selection: Running the Right Tests and Disclosing What Was Skipped

To shorten feedback times, pipelines may run only tests for modified modules or impacted areas. Selective execution is helpful, provided **correctness of test selection is itself part of the evidence**.

### When Are Targeted Tests Enough?

Targeted tests usually suffice for the first feedback loop:

- Confirming a bug fix in a pure calculation function.
- Checking a mapper or validator class.
- Reproducing a bug with a dedicated test.
- Diagnosing a failing branch without waiting for the entire suite.

However, if changes touch shared contracts, dependencies, transactions, schemas, security, or cross-module flows, running tests for a single class can miss downstream impacts.

### Selective Suites Must Understand Dependencies

A file-diff-based selector must account for relationships like:

- Module A calls Module B; editing B can break A's tests.
- Shared interfaces or schemas consumed by multiple components.
- Plugins/compiler options altering compilation across modules.
- DB migrations affecting every repository using that schema.
- Authentication configs affecting multiple endpoints even when endpoint code didn't change.

If the system cannot prove accurate dependency graphs or test selection, widen the run scope or state limitations explicitly. **Faulty test selection produces fast yet untrustworthy pipelines.**

### Distinguish Unneeded Tests from Unexecuted Tests

| Status | Interpretation |
| --- | --- |
| Test outside change scope per verified selection rules | May be omitted in that job; state selection criteria |
| Test skipped by environment condition | Zero evidence from that test |
| Test disabled in config | Unverified; requires rationale and risk management |
| Test not discovered | Possible config or naming bug; never count as pass |
| Test timed out/cancelled | Incomplete result |
| Test executed and passed | Evidence within test scope, inputs, and environment |

A report showing `0 failed` alongside `120 skipped` does not equal "120 tests passed." Read executed, passed, failed, skipped, aborted, and setup-error counts together.

### Tiered Execution for Fast Feedback

A common strategy:

1. **Fast developer-machine checks:** targeted compile/tests to catch errors early.
2. **PR checks:** relevant unit tests, static analysis, and mandatory quality gates.
3. **Regression/integration:** affected modules, DBs, or contracts.
4. **Merge candidate:** verify merged results if policy requires.
5. **Post-merge/smoke:** verify builds or target deployment environments per policy.

Independent tiers can run in parallel, yet aggregate status passes only when **every mandatory step for that revision** completes per policy. Never mark an aggregate job passed if an important sub-job was unexpectedly skipped.

## 8. Flaky Tests, Reruns, and Retries: Preserve First-Run Evidence

A flaky test can pass on one run and fail on another without intentional changes. When this occurs, rerunning gathers data, yet **never erases the initial failure**.

### Process When a Test Fails Intermittently

1. Save reports and logs from the **first failure**, including commit SHA and environment.
2. Rerun the exact same revision and configuration to see if it repeats.
3. Compare test order, seeds, timing, load, resources, and dependent service health.
4. Find root cause: shared data, fixed sleeps, races, tight timeouts, unstable dependencies, or missing test cleanup.
5. Fix the root cause or apply controlled quarantine if needed to unblock the pipeline.
6. Re-run after fixing on a new revision and store stability evidence.

### What Does a Passing Rerun Mean?

| First Run | Rerun | Cautious Conclusion |
| --- | --- | --- |
| Fail | Fail the same way | Likely reproducible bug; investigate cause |
| Fail | Pass | Instability present; does not prove fix or stable environment |
| Pass | Fail | Unstable test or altered run conditions; never accept solely because first run was green |
| Pass | Pass | Evidence for two runs; confidence still depends on reproducibility and scope |
| Timeout | Cancelled | Incomplete result; inspect infra or runtime |

Never use unlimited retries to mask failures. When pipelines auto-retry, reports must separate **first attempt**, **retry attempts**, and **final status**. For tests with side effects, test retries themselves must be safe and idempotent.

### Quarantining Tests Requires Deadlines and Owners

Occasionally, a severely flaky test is temporarily removed from required gates to stop blocking unrelated work. When doing so:

- Retain initial failure evidence and quarantine rationale.
- Identify which test/behavior is no longer gated.
- Assign an owner and expiration date or review trigger.
- Maintain alternative or compensating checks if risk is high.
- Display quarantine status prominently in CI/reports.
- Track test restoration once root cause is fixed.

Quarantine does not erase test debt. For payments, authorization, or data-write flows, keep another stable check gating until the original test is fixed.

## 9. CI and Quality Gate Statuses Must Reflect Real Outcomes

Quality gates aggregate many steps. To interpret accurately, distinguish:

| Status | Meaning |
| --- | --- |
| **PASSED** | Step ran and met criteria within defined scope |
| **FAILED** | Step ran yet violated assertions, rules, or gate conditions |
| **SKIPPED** | Step did not execute per config/condition |
| **CANCELLED** | Step aborted before producing complete results |
| **BLOCKED/ERROR** | Could not execute due to infra, dependencies, permissions, or tool errors |
| **INCONCLUSIVE** | Partial data exists yet lacks required evidence to conclude |

Exact status names vary across CI platforms. Regardless of labels, the rule remains: **never equate "no errors found" with "check failed to run."**

### Fail Closed on Mandatory Checks

If a mandatory analyzer errors out, test tasks fail discovery, or report artifacts fail generation, the gate must not pass simply because zero findings were reported. Surface clear statuses like blocked/error so reviewers see evidence is missing.

An operational exception may be granted in special infrastructure outages, provided there is:

- An authorized acceptor.
- Rationale and exception scope.
- Expiration date or termination trigger.
- Replacement evidence if available.
- Follow-up or recovery plan for mandatory checks.

Never use exceptions to turn tool failures into technical passes.

### Gates Should Also Verify That Checks Actually Executed

Required conditions might include:

- Mandatory test tasks were invoked and emitted reports.
- Executed test counts did not drop anomalously below expectations.
- Static analysis finished over required paths.
- No mandatory tests were skipped without an approved exception.
- Reports bind to the exact revision.
- Sub-job results aggregate faithfully without swallowing errors.

A "zero critical errors" gate must verify the **analyzer ran completely**. If scanned file counts suddenly plunge from 2,000 to 10 while the gate stays green, that points to a config bug, not miraculous quality gains.

## 10. Illustrative CI: Binding Results to Revision and Scope

The steps below form a **conceptual model**, not syntax for any specific CI platform:

```text
1. Checkout the exact commit/revision requested for verification
2. Confirm JDK, build tool, and dependencies per project versions
3. Compile source and tests
4. Run targeted tests and mandatory regression suites
5. Run static analysis / security / coverage per policy
6. Verify complete reports and record test/source scope
7. Aggregate required checks, preserving explicit skip/error statuses
8. Bind artifacts to commit SHA and pipeline run ID
```

An illustrative metadata structure:

```yaml
verification:
  revision: "abc123"
  pipelineRun: "run-2027-0042"
  toolchain:
    java: "21"
    buildTool: "pinned-version"
  checks:
    unitTests:
      required: true
      status: PASSED
      executed: 182
      skipped: 0
    integrationTests:
      required: true
      status: BLOCKED
      reason: "database service unavailable"
    staticAnalysis:
      required: true
      status: PASSED
      analyzedPaths:
        - "src/main/java"
  conclusion: INCONCLUSIVE
```

This example shows unit tests and static analysis passed while mandatory integration tests were blocked; overall conclusion is therefore **INCONCLUSIVE**, not PASSED. This is not a standard schema for a specific tool. In production implementations, use platform-supported structures and ensure reports omit secrets.

### Writing Honest CI Conclusions

Instead of:

> "CI is green, the fix is safe."

Write:

> "On revision `abc123`, unit tests (182 tests) and static analysis on `src/main/java` passed. Mandatory integration tests were blocked because the DB service was unavailable; transactions and DB mappings remain unverified. Re-run the integration gate before accepting for release."

The second conclusion states precisely what was verified and what is missing. Reviewers can make risk-based decisions rather than trusting a summary badge.

## 11. When Must Checks Re-Run After a Change?

Not every PR edit forces re-running **every** job, yet you must assess which job inputs changed. Prior runs remain valid only if all inputs affecting outcomes stayed equivalent and CI proves it.

| Change After a Green Run | Required Action |
| --- | --- |
| Edit production code within test scope | Re-run related tests and affected gates |
| Edit or add tests | Re-run test task; old results do not verify new assertions |
| Edit build scripts, plugins, or compiler config | Re-run compile/build and affected tests |
| Edit CI workflow or test selection conditions | Re-verify the workflow itself and executed test scope |
| Edit rulesets, thresholds, or suppressions | Re-run analyzer and corresponding quality gates |
| Change dependencies/lockfile/JDK | Re-run builds and tests under the new toolchain |
| Edit unbuilt/unchecked docs | Code tests may not need re-running; run doc/format checks if required |
| Comment-only edit not affecting tools | Full gates may be skipped if policy defines and inputs truly stayed unchanged |
| New merge base or merge candidate | Run checks on combined revision per policy |

**Do not judge solely by filename.** A root config file can affect every module; a test file might not change production code yet invalidates test evidence. Understand dependencies and how tools derive results.

### The "Last Edit, Last Verification" Rule

A practical discipline:

1. Finish code, test, and configuration edits.
2. Run required checks.
3. If any follow-up edit touches check inputs, assess affected jobs and re-run them.
4. Before merging, confirm required checks match the exact revision.

Fixing a typo in a comment does not require re-running an hour-long integration suite; editing assertions or code after a green run requires re-running relevant checks. **Input equivalence**, not elapsed minutes, determines whether results still apply.

## 12. Storing and Presenting Verification Evidence

A concise, informative report lets reviewers, releasers, and future investigators see exactly what was verified.

### Report Template

| Field | Content |
| --- | --- |
| Revision | Commit SHA/tree of checked code |
| Pipeline run | Job ID/link and completion timestamp |
| Target change | Behavior or bug fixed |
| Regression test | Test name, pre-fix result (if available), post-fix result |
| Test/regression scope | Executed modules/suites; pass/fail/skipped counts |
| Quality gates | Build, analyzer, security, coverage, and per-gate status |
| Toolchain/config | JDK, build tool, dependency/ruleset/workflow versions |
| Cache/artifacts | Any cache reuse; metadata proving validity |
| Merge revision | PR head vs. merge candidate; post-merge checks needed |
| Limitations | Blocked tests, unready environments, assumptions, residual risks |
| Conclusion | What is verified and what conditions remain to complete |

Do not paste full logs into PRs. Attach accessible reports or artifacts, summarize decision-relevant facts, and avoid putting secrets, personal data, or unneeded production data in descriptions.

### Example Report for a Threshold Bug

> **Change:** fixed discount condition to include orders at exactly 500,000 VND.
>
> **Revision:** `abc123` — commit containing both fix and regression tests.
>
> **Bug evidence:** test `appliesDiscountAtExactThreshold` failed on pre-fix code (expected 450,000, actual 500,000).
>
> **Post-fix evidence:** exact-threshold, below-threshold, and above-threshold tests all pass on `abc123`. Unit test task executed with zero skipped tests.
>
> **Quality gate:** compile, unit tests, and static analysis passed. Integration tests were outside this change's scope under defined policy.
>
> **Limitations:** integrated checkout flow with payment provider unverified; change is isolated to pure calculator.

This is an illustrative template. If integration tests are a required project check, never skip them just by writing "outside scope"; require a valid selection policy or approved exception.

### Evidence Must Be Sufficient to Reproduce

For a CI failure, retain:

- Commit SHA and exact command/task run.
- Toolchain versions, configuration, and test selection.
- Failure log excerpts, stack traces, or relevant reports.
- Random seeds, timezones, or fixture data where relevant.
- Cache/artifact metadata if stale results are suspected.
- Timestamps and status of every attempt.

If logs are large, store artifacts with proper access controls and link to relevant sections. Never copy full production data or credentials into tickets.

## 13. Handling Failures on a Fresh Check

A fresh run may uncover real bugs, test bugs, infrastructure faults, or environment changes. Do not rush to edit product code before classifying.

| Observation | Investigation Question | Next Step |
| --- | --- | --- |
| Regression test fails consistently on new revision | Are expectations and contracts right? Did the fix miss a case? | Read assertions, reproduce, fix root cause |
| Old pre-fix code failed, new code still fails | Does the test actually reproduce the target bug? | Re-examine hypothesis and fix scope |
| Test passes locally yet fails on CI | Different JDK, timezone, data, order, concurrency, or config? | Compare environments and logs, recreate trigger |
| Analyzer reports more findings | Did code change or did rule/scope/tool version change? | Compare rulesets, scope, and specific findings |
| Test task fails to discover new tests | Source sets, class names, annotations, profiles, or CI command? | Fix config/discovery and re-run |
| Job timed out or cancelled | Task too slow or runner/infra outage? | Check step durations, resources, and partial reports |
| Passes only on rerun | Flaky test, race, external dependency, or resource variance? | Preserve first failure, investigate, keep history |
| Empty report or missing artifact | Did analyzer/tests run and finish? | Mark blocked/inconclusive, restore check step |

### Do Not Use "Rerun Until Green"

Auto-retrying until one run passes raises the odds of hiding unstable tests. That is especially dangerous when bugs surface intermittently under alternating schedules or load. A test failing 1 in 10 times can still point to a high-consequence race condition.

If policy permits bounded retries for transient runner errors, preserve first-run results and clearly report final status. Retries should address **classified execution faults**, never legitimize a failing verification check.

### Distinguish Product Bugs from Environment Errors

For example, CI fails to reach the test DB:

- This is evidence that integration tests **did not complete**.
- It neither proves nor disproves repository logic.
- Fake-backed unit tests may still pass, yet do not replace SQL/transaction evidence.
- Mandatory quality gates need blocked/error status or managed exceptions, never counting missing reports as passing.

Once infrastructure recovers, re-run the integration gate on the exact revision awaiting acceptance. If new commits arrived while waiting, verify the new revision and record its SHA.

## 14. Checklist for Reviewing a Fresh Check

Before accepting a fix, reviewers can use this short checklist:

- [ ] Regression test accurately describes the bug or changed behavior.
- [ ] Expectations come from an independent contract, not calculated using the implementation.
- [ ] Evidence shows the test fails on old code or otherwise proves bug detection.
- [ ] Tests pass post-fix on the revision holding the final edit.
- [ ] Important control cases and boundary values ran.
- [ ] Test task actually discovered and executed new tests without unexpected skips.
- [ ] Regression suite and mandatory quality gates completed.
- [ ] Reports belong to the exact commit/merge candidate, workflow, and toolchain.
- [ ] Cache/incremental builds did not reuse outputs from mismatched inputs.
- [ ] First failures and all reruns are preserved if tests are unstable.
- [ ] Blocked/skipped/inconclusive parts are disclosed and handled per policy.
- [ ] Conclusions claim only what has supporting evidence.

Not every item applies to every PR. Reviewers should flag items matching change risk and explain exceptions when a check is unneeded under project policy.

## 15. Common Mistakes

| Mistake | Why Untrustworthy | Better Practice |
| --- | --- | --- |
| Relying on an old green badge after a new commit | Badge belongs to another revision | Check SHA and re-run on current revision |
| Running only targeted tests and claiming full gate pass | Lacks evidence from other mandatory steps | Run regression/gates per risk scope and policy |
| New test exists yet was never discovered | Zero assertions actually ran | Check reports and executed test counts |
| Rerunning until green | Masks flaky tests or intermittent bugs | Keep first failure, classify, fix root cause |
| Wiping all caches every run to call it fresh | Wastes time without proving right revision | Verify cache keys/metadata, invalidate only with cause |
| Attaching an old report to a new PR | Does not prove current code | Bind reports to commit SHA and pipeline run |
| Merge base changed without checking merge result | Combined result may differ from head | Use merge queue/candidate checks per policy |
| Skipped tests yet gate passes | Missing evidence from mandatory tests | Fail closed or manage exceptions transparently |
| Looking only at passed count, ignoring skipped | Pass count hides omitted scope | Report pass/fail/skipped/aborted and tasks |
| Tests pass post-fix with no proof they caught the bug | Tests may be too weak or expectations wrong | Prove pre-fix failure or check mutants/controls |
| Concluding "whole system verified" from unit tests | Claim exceeds test scope | State exact tiers and verified limits |

## 16. Practice Exercises

### Exercise 1 — Spotting Stale Results

A PR has commit `A` with green CI. The author pushes commit `B` modifying conditions and tests. The PR page still shows some green jobs from `A`. Explain why those jobs cannot serve as evidence for `B`, and list what details verify the new jobs.

### Exercise 2 — Regression Tests Must Catch the Bug

Using `DiscountCalculator`, run or simulate the exact-threshold test on code using `>` vs. `>=`. Build an expected/actual table before and after fixing. Explain why testing only 400,000 and 600,000 fails to distinguish the two conditions.

### Exercise 3 — Editing After a Green Run

CI passes on commit `C1`. The author edits an assertion in a test without making a new commit or re-running. Identify which evidence lost validity and which steps must re-run. Is a clean build needed? Explain based on changed inputs.

### Exercise 4 — Caches and Artifacts

An analyzer reports 0 findings after ruleset changes, yet report metadata still shows the old version. State hypotheses, how to inspect cache keys/artifacts, how to run controlled diagnostics, and an appropriate interim conclusion before obtaining a new report.

### Exercise 5 — Test Selection

A PR modifies an interface used by 5 modules. The pipeline runs tests only for the module containing the interface and passes. Analyze which dependencies need inspection, how to identify affected consumer tests, and when broader regression must run.

### Exercise 6 — Flaky Test

A test times out on the first run, then passes on rerun on the same commit. Write a report preserving both outcomes, list data to collect, and outline an investigation plan. Explain why this cannot be called "fix verified."

### Exercise 7 — Merge Candidate

PR head passes. During review, the target branch merges a change to the exact API the PR edits. Explain why the merge candidate may fail despite PR head passing, and which required checks must re-run.

### Exercise 8 — Blocked Quality Gate

Unit tests and static analysis pass, while mandatory integration tests are blocked because the test DB is unavailable. Write an honest CI conclusion stating what is verified, what is unverified, and prerequisites before release.

### Exercise 9 — Evaluating an Exception

A team wants to temporarily remove a flaky test from the required gate for one week. Propose how to store evidence, owner, deadline, compensating checks, and restoration criteria. Pick a high-risk example where dropping the test without replacement evidence is unacceptable.

### Exercise 10 — Complete Verification Report

Pick a bug fix from a project or lesson example. Write a report covering revision, pre-fix failing test, post-fix passing test, control tests, quality gates, cache/toolchain, skipped/blocked status, and limitations. Can a reviewer who did not write the fix determine **exactly what was checked and on which version**?

**Self-assessment criteria:** learners distinguish the most recent run from a run on the exact revision, prove tests catch bugs, verify execution scope, and interpret CI status honestly without overclaiming beyond available evidence.

## Key Takeaways

**A fix is confirmed with a fresh check when results bind to the exact revision, exact configuration, exact scope, and mandatory steps actually completed.** Reproduce the bug, write regression tests with independent expectations, re-run after the last edit, check caching and test selection, preserve failure evidence, and distinguish pass from skip/blocked. When merge candidates differ from PR head, verify the right revision per policy. Conclusions must explicitly state what was verified and remaining limitations. A green badge is meaningful only when we know **which version it confirms and which checks ran**.
