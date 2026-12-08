# Distinguishing Failed Checks from Tools That Could Not Run

A pull request changes shipping fee calculation logic. CI displays a red mark at the test step. Logs show tests ran and the assertion at the 500,000 VND threshold failed. This is **evidence that the code's behavior fails to meet test expectations**. In another pull request, the same CI step turns red because Gradle failed to download a plugin as the dependency repository server timed out. That is a **tool execution or environment failure**; no evidence yet proves the source code is wrong.

Both situations turn the pipeline red, yet require different responses. Treating every CI failure as a code bug leads teams to edit unrelated code. Treating every failure as infrastructure trouble risks ignoring real bugs. Allowing a step that could not run to display as passed creates a false sense of security.

In the **Quality Gates** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, this lesson helps distinguish **checks that ran and found violations** from **checks unable to complete**, and defines how a quality gate should respond. The goal is keeping source code **reliable, understandable, and changeable** via clear evidence while routing issues to the right owners and causes.

## 1. A Red Mark Does Not Tell the Whole Cause

A CI step can end unsuccessfully for many reasons:

- Tests ran and an assertion failed.
- Checkstyle analyzed code and found a convention violation.
- Static analysis completed and found issues configured to block.
- Compiler found syntax or type errors.
- Tool failed to start due to invalid JDK, configuration, or plugin.
- CI runner lost connectivity to the dependency repository, database, or scanner service.
- Job timed out before producing a report.
- Job was cancelled, skipped, or never scheduled.
- Tool ran yet found zero tests in the expected scope.
- Report is missing, corrupted, or not collected.

These situations **do not carry the same meaning**. You need to know whether the check step performed its work, what it found, and what data backs that conclusion.

### 1.1. Separate Execution Status from Check Outcome

There are two separate questions:

1. **Execution:** did the tool launch, process the right scope, and generate a valid result?
2. **Outcome:** if execution completed, did it detect policy violations?

| Situation | Execution | Outcome | Interpretation |
| --- | --- | --- | --- |
| All tests run and assertions pass | Complete | PASS | Evidence that executed tests passed |
| Tests run, one assertion fails | Complete | FAIL | Tested behavior failed to meet expectation |
| Checkstyle scans required files, finds rule violation | Complete | FAIL | Violation exists within scanned scope |
| Scanner fails to connect to service | Incomplete | ERROR | No conclusion about code from this scan |
| Gradle fails to download plugin | Incomplete | ERROR | Build could not execute the check step |
| Job times out before producing report | Incomplete or unclear | TIMED_OUT / INCONCLUSIVE | Needs investigation; cannot be treated as passing |
| Job skipped conditionally | Did not run | SKIPPED | No evidence produced by this step |
| Job cancelled mid-run | Stopped mid-run | CANCELLED | No complete result |
| Zero tests found in mandatory module | Tool may have run | INCONCLUSIVE or FAIL per policy | Inspect test discovery; never default to PASS |

A CI system might only show `success` or `failure` at the job level. Teams then need to inspect task output, test reports, scan reports, step statuses, and execution logs to classify accurately.

### 1.2. Zero Findings Differs from Missing Report

These two cases are distinct:

- **Zero findings:** the tool ran successfully over the right scope, finished analysis, and reported zero violations.
- **Missing report:** the tool may not have run, failed to scan files, timed out, or failed to upload results.

Only the first is evidence of "zero findings" within the checked scope. The second is **missing evidence**.

For example, a dependency scanner returning an empty list might have scanned cleanly and found zero vulnerabilities against current databases/rules; or it might have failed to reach the advisory source and produced no report. Confirm completion status and scan scope before interpreting an empty list.

## 2. Status Vocabulary for Each Check Step

A clear quality gate requires a consistent status convention. The labels below form a **conceptual model**; exact names vary by CI platform and tool.

| Status | Meaning | Counts as Passing Evidence? |
| --- | --- | --- |
| **NOT_STARTED** | Has not started yet | No |
| **RUNNING** | Currently executing | Not yet |
| **PASSED** | Finished running, results satisfy rules | Yes, within recorded scope and versions |
| **FAILED** | Finished running, found violations or test failures | No |
| **ERROR** | Tool could not execute or produce a valid result | No |
| **TIMED_OUT** | Exceeded allowed duration before completion | No; requires investigation |
| **SKIPPED** | Bypassed per conditions or configuration | No |
| **CANCELLED** | Aborted before producing complete results | No |
| **INCONCLUSIVE** | Ran yet lacked evidence to conclude, e.g., zero mandatory tests discovered | No |
| **WAIVED** | Policy-approved exception exists | Accepted only within valid waiver scope |

### 2.1. Why Keep ERROR Separate from FAILED?

Suppose a test suite outputs:

```text
Tests run: 125
Failures: 2
Errors: 0
Skipped: 1
BUILD FAILED
```

This is a run with evidence of **two failing tests**. Developers need the test names, assertions, inputs, and stack traces to identify wrong behavior.

Another log:

```text
Could not resolve plugin dependency.
Repository connection timed out.
Task :test was not started.
BUILD FAILED
```

Here, `:test` **never started**. There is no basis to claim 125 tests failed or code is wrong. The build still failed at the pipeline level, yet the root cause lies in dependency resolution or the environment.

Collapsing both into a single "test failed" label corrupts code-defect metrics and can route the problem to the wrong team.

### 2.2. Step Status vs. Quality Gate Status

A check step has its own status. A quality gate is the **policy deciding whether a change has sufficient evidence to proceed**.

For example:

| Check | Status | Mandatory? |
| --- | --- | --- |
| Formatter check | PASSED | Yes |
| Unit tests | PASSED | Yes |
| Static analysis | FAILED | Yes |
| Database integration | ERROR | Yes |
| Performance smoke test | SKIPPED | Not applicable for this PR per policy |

The gate can report **BLOCKED** because static analysis found violations, while also reporting **INCOMPLETE** because integration tests could not run. Fixing the static violation will not fix the DB environment error. Both issues must be tracked separately.

## 3. Quality Gate Decision: PASS, BLOCKED, or Insufficient Evidence?

A quality gate is not just counting green checkmarks. It is **the policy deciding whether a change has enough evidence to move forward**.

Three summary outcomes can be used:

- **PASS:** all mandatory steps completed and passed; any waivers are valid.
- **BLOCKED:** at least one mandatory step ran and confirmed a policy violation.
- **INCOMPLETE / ERROR:** a mandatory step did not run, was cancelled, timed out, or failed to yield reliable evidence; cannot conclude pass yet.

Exact status names may vary. What matters is never displaying PASS when a mandatory check lacks results.

### 3.1. Aggregated Decision Table

| Mandatory Steps | Appropriate Gate Outcome | Rationale |
| --- | --- | --- |
| All PASSED | PASS | Sufficient evidence per policy |
| At least one FAILED, none unexecuted | BLOCKED | Violation confirmed |
| One FAILED and one ERROR | BLOCKED with INCOMPLETE | Real violation plus missing additional evidence |
| Zero FAILED, yet one ERROR | INCOMPLETE / ERROR | Cannot infer pass from remaining steps |
| Zero FAILED, yet one TIMED_OUT | INCOMPLETE / ERROR | Unknown whether check would have passed |
| One mandatory step SKIPPED | INCOMPLETE / ERROR | Missing evidence for mandatory requirement |
| One optional step SKIPPED per policy | Can PASS | Skipping explicitly allowed |
| One step validly WAIVED | PASS_WITH_WAIVER or annotated PASS | Exception has scope, approver, and expiration |
| Zero mandatory tests discovered | INCOMPLETE or BLOCKED per policy | Possible misconfigured discovery or missing tests |

### 3.2. Why Do Critical Checks Usually Need Fail-Closed?

If a mandatory security scan fails to run, a safe choice is **preventing the gate from reporting PASS** until replacement evidence or a valid waiver exists. This is *fail-closed*: inability to verify must not be interpreted as safe.

However, fail-closed **does not mean blaming the developer's code**. The gate can stay INCOMPLETE, assign recovery to the CI infrastructure or scanner owner, and hold the PR awaiting evidence.

For lower-risk steps, teams may permit temporary skipping within defined scope. That decision should state:

- Which step is exempted and why.
- Which PR/module/branch scope.
- Authorized approver.
- Expiration deadline.
- Replacement evidence or recovery plan.
- Accepted risk.

Never slap a blanket `continue-on-error` across every step and treat a green pipeline as a passed gate.

## 4. Example 1: Distinguishing Failed Tests from Unexecuted Tests in Gradle

Suppose a Java project uses Gradle Wrapper and JUnit 5.

### 4.1. Tests Ran and an Assertion Failed

Hypothetical log:

```text
> Task :test

ShippingFeePolicyTest > memberAtThresholdGetsFreeShipping FAILED
    org.opentest4j.AssertionFailedError:
    expected: <0>
     but was: <15000>

Tests run: 48, Failures: 1, Errors: 0, Skipped: 0

> Task :test FAILED
BUILD FAILED
```

This is **FAILED** because the test executed and produced an unexpected value. Investigation steps:

1. Read the contract: is the exact threshold free?
2. Check which specification the test oracle derives from.
3. Inspect actual input values, units, and calculation after vouchers.
4. Reproduce on the same JDK, dependencies, and data.
5. Fix code or update spec/tests if the expectation source changed.

Never delete tests merely to turn a build green. If the test oracle is wrong, obtain an independent basis before changing expectations.

### 4.2. Gradle Failed to Start Tests

Hypothetical log:

```text
FAILURE: Build failed with an exception.

* What went wrong:
Could not resolve all files for configuration ':classpath'.
Could not GET plugin artifact from configured repository.
Connection timed out.

BUILD FAILED
Task :test was not executed.
```

This is **ERROR/INCOMPLETE**, not evidence of unit test failures. Inspect:

- CI connectivity to the repository and DNS/proxy.
- Credentials, tokens, or access permissions.
- Dependency caches and mirror health.
- Whether the plugin/version exists and is compatible.
- Whether the job runs in the expected environment and JDK.

If the error occurs only on CI runners while local works, do not assume "CI is wrong." Compare configurations and dependency locks/versions. The goal is finding why **the check environment is non-reproducible**.

### 4.3. Useful Diagnostic Commands

The following commands are Gradle examples; use only when configured in your project:

```bash
# Run tests with more detailed logging
./gradlew test --info

# Run a specific test class
./gradlew test --tests "com.example.shipping.ShippingFeePolicyTest"

# Re-run the test task after verifying a transient cause
./gradlew test --rerun-tasks

# Inspect declared build tasks
./gradlew tasks --all
```

On Windows, use `gradlew.bat`. `--rerun-tasks` forces Gradle to re-execute tasks instead of relying on up-to-date checks; it **does not fix bugs on its own** and must not be looped endlessly to mask an unstable test.

`--info` surfaces extra details, though logs may expose internal paths or sensitive data depending on plugins. Scrub tokens, passwords, and confidential data before sharing externally.

## 5. Example 2: Did Checkstyle Find a Violation or Fail to Run?

Both cases can look identical if you only glance at a red style job.

### 5.1. Checkstyle Ran and Reported a Violation

```text
[ant:checkstyle] [WARN] ShippingQuotePolicy.java:24:
    Variable 'fee' must match pattern '^[a-z][a-zA-Z0-9]*$'.
Checkstyle violations found: 1
BUILD FAILED
```

If the active rule is mandatory, this is **FAILED**: the tool scanned and detected a naming violation. Either rename or review whether a policy-approved exception applies.

### 5.2. Checkstyle Failed to Read Configuration

```text
Could not load configuration:
config/checkstyle/checkstyle.xml
Resource not found.
Task :checkstyleMain FAILED
No source files were analyzed.
```

This is **ERROR**, because no valid code analysis occurred. You cannot claim "0 violations." Check:

- Was the config file committed at the right path?
- Is the build running from the expected working directory?
- Is the config referenced via relative or absolute path?
- Is the plugin version compatible with the config?
- Does the file have read permissions and valid encoding?

### 5.3. Can Zero Files Found Be PASS or INCONCLUSIVE?

It depends on expected scope:

- If a module is permitted to have no Java code and policy allows it, a completed scan of **0 valid-scope files** can be PASS with count 0.
- If a module must contain Java code yet a broken glob causes zero scanned files, the result must be INCONCLUSIVE/ERROR or FAIL per policy.
- If a directory is excluded intentionally, record the exact exclusion scope and rationale.

**Scan scope is part of the evidence.** "Zero violations" is meaningful only when the team knows what the tool actually inspected.

## 6. Example 3: Did the Scanner Find Zero Vulnerabilities or Fail to Reach Its Data Source?

A dependency scanner can complete successfully and report:

```text
Dependencies scanned: 86
Confirmed findings above configured severity: 0
Scan status: completed
```

This is evidence of zero findings above the threshold **under the scanner version, rules, advisory database, and dependency scope used**. It does not prove zero vulnerabilities exist anywhere.

Another log:

```text
Failed to update vulnerability database.
Authentication to advisory service failed.
Scan aborted before dependency analysis.
```

This is **ERROR**. An empty findings list, if present, cannot be read as "0 vulnerabilities," because the scan never finished.

Gate reviewers should inspect at least:

- Did the scan finish with completed status?
- How many dependencies were analyzed?
- Were any dependencies skipped or unresolved?
- What are the database/rule versions and last-updated timestamp?
- Which severity level blocks the gate?
- Are there any exceptions/waivers, with scope and expiration?
- Does the report match the exact commit and artifact queued for release?

## 7. Timeouts: Slow Check or Hung Environment?

Timeouts are easy to misclassify. A test taking 15 minutes instead of 2 minutes may stem from:

- A loop or query causing performance regression after the change.
- Test waiting on a deadlock or race condition.
- Overloaded test database.
- CI runner starved of CPU/RAM.
- Unresponsive dependent service.
- Configured timeout lower than valid suite runtime.

Do not automatically label every timeout an infrastructure error, nor automatically blame application code.

### 7.1. Use Evidence to Distinguish

| Symptom | Hypothesis to Test | Next Evidence |
| --- | --- | --- |
| Timeout appears after query change, repeats on stable runners | Possible performance regression | Compare execution plans, row counts, profiling, and baseline |
| Multiple unrelated jobs time out on one runner | Possible runner issue | CPU, RAM, disk, network, and runner history |
| Test waits on a latch never released | Possible concurrency bug or test setup error | Thread dump, latch timeouts, cleanup paths |
| Test waits on unready database | Possible dependency/fixture issue | Health checks, container logs, startup timing |
| Single timeout, subsequent runs pass | Possible transient noise or rare race | Preserve failure logs, controlled repetition, do not erase traces |
| Timeout occurs only on large data | Possible complexity/resource issue | Compare workloads, payload sizes, and profiling |

### 7.2. Do Not Raise Timeouts to Hide Symptoms

If a test previously took 3 seconds and now takes 90 seconds, raising the timeout from 60 to 180 seconds might turn the pipeline green while masking a regression. Establish **expected runtime bounds** and workloads. Raising timeouts can be valid if a new environment is demonstrably slower, yet document the reason and watch related performance guardrails.

### 7.3. Flaky Tests and Retries

A test flipping green and red can stem from races, shared data, wall-clock dependencies, or unstable dependencies. Re-running once helps gather evidence, yet **a green retry never erases the initial failure**.

Good policy requires:

- Preserving reports and logs from the first run.
- Recording retry counts and each attempt's result.
- Triaging flaky tests and assigning remediation owners.
- Setting deadlines on quarantined tests.
- Disallowing unlimited retries to turn every job green.
- For critical tests, keeping unstable results as INCOMPLETE/BLOCKED until reviewed.

## 8. Diagnosing Failures via a Decision Tree

When a gate step turns red, follow a structured path:

```mermaid
flowchart TD
    A["Check reports non-success"] --> B{"Did the tool start?"}
    B -- "No" --> C["ERROR: check config, dependencies, runner, permissions"]
    B -- "Yes" --> D{"Did it process full scope and produce a valid report?"}
    D -- "No" --> E["INCOMPLETE: timeout, cancelled, missing report, missing tests"]
    D -- "Yes" --> F{"Any finding or assertion failure?"}
    F -- "Yes" --> G["FAILED: identify violated rule/test and behavior"]
    F -- "No" --> H["PASSED: verify scope and configuration"]
    C --> I["Restore environment and re-run"]
    E --> I
    G --> J["Fix code or verify test oracle/policy"]
    I --> K["Preserve evidence from new run"]
    J --> K
```

This tree prevents jumping straight from **"red job"** to **"broken code."** However, if the tool failed to start because of a build configuration edit in the PR itself, responsibility can still lie with the PR. Classifying as ERROR describes the **type of check result**, without automatically absolving the change.

## 9. Diagnosing Evidence: Logs, Reports, Exit Codes, and Scope

A non-zero exit code only means the command ended in a way the tool deems unsuccessful. Exact causes depend on the tool and config.

| Evidence | What It Can Show | What Not to Infer |
| --- | --- | --- |
| Gradle exit code `1` | One or more tasks/builds failed | That a unit test assertion definitely failed |
| Test XML report has `<failure>` | Specific test had an assertion failure | That the rest of the code is buggy outside that test |
| Test XML report has `<error>` | Test had an execution error, fixture error, or unhandled exception | That the expected assertion is definitely wrong |
| Checkstyle report lists violations and file/line | Rules detected violations | That the whole module has poor quality |
| Missing report | May not have run, aborted, or failed to emit report | Zero findings |
| Completed scanner report, clear scope | Scan results under used rules/database | That zero vulnerabilities exist in the system |
| Log `Task was skipped` | Task did not run per condition | Task passed |
| Log `No tests found` | Discovery found zero tests | Test suite passed |

### 9.1. Every Check Should Have an "Execution Contract"

To avoid ambiguity, a check definition should state:

- **Purpose:** risk or rule verified.
- **Command/config:** task, plugin, version, ruleset.
- **Scope:** modules, files, test suites, dependencies, or environment.
- **Completion criteria:** what counts as full execution and a valid report.
- **PASS/FAIL criteria:** which findings block the gate vs. warn.
- **ERROR criteria:** missing credentials, dependencies, runners, or reports.
- **Timeouts and retries:** bounds, attempt limits, and preserving initial outcomes.
- **Owners:** team handling code failures vs. infrastructure failures.
- **Exceptions:** approver, scope, expiration, and replacement evidence.

A check with a clear execution contract tells developers **whether to fix code, fix configuration, or restore the environment**.

## 10. Java Example: Representing Check Outcomes and Gate Decisions

To avoid collapsing all states into a single boolean, represent each step's status with an enum. This is a **learning model**, not an API from Gradle or any specific CI platform.

File `CheckResult.java`:

```java
package com.example.qualitygate;

import java.util.Objects;

public record CheckResult(
        String name,
        boolean required,
        Status status,
        String evidenceReference) {

    public CheckResult {
        Objects.requireNonNull(name, "name");
        Objects.requireNonNull(status, "status");
        if (name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
    }

    public enum Status {
        NOT_STARTED,
        RUNNING,
        PASSED,
        FAILED,
        ERROR,
        TIMED_OUT,
        SKIPPED,
        CANCELLED,
        INCONCLUSIVE,
        WAIVED
    }
}
```

A simple aggregated decision:

```java
package com.example.qualitygate;

import java.util.List;
import java.util.Objects;

public final class QualityGate {
    private QualityGate() {}

    public enum Decision {
        PASS,
        BLOCKED,
        INCOMPLETE
    }

    public static Decision evaluate(List<CheckResult> checks) {
        Objects.requireNonNull(checks, "checks");

        boolean hasRequiredFailure = false;
        boolean hasRequiredIncomplete = false;

        for (CheckResult check : checks) {
            Objects.requireNonNull(check, "check");

            if (!check.required()) {
                continue;
            }

            switch (check.status()) {
                case FAILED -> hasRequiredFailure = true;
                case PASSED, WAIVED -> {
                    // WAIVED may only be created after a valid approval workflow.
                }
                case NOT_STARTED, RUNNING, ERROR, TIMED_OUT,
                     SKIPPED, CANCELLED, INCONCLUSIVE ->
                        hasRequiredIncomplete = true;
            }
        }

        if (hasRequiredFailure) {
            return Decision.BLOCKED;
        }
        if (hasRequiredIncomplete) {
            return Decision.INCOMPLETE;
        }
        return Decision.PASS;
    }
}
```

This model intentionally enforces a few rules:

- Optional checks do not alter the aggregated decision.
- A mandatory check with `FAILED` turns the gate `BLOCKED`.
- With zero failures yet an incomplete mandatory check, the gate becomes `INCOMPLETE`.
- Only `PASSED` or `WAIVED` count as satisfied in this model.

**Important limitation:** this sample code does not validate waivers, approvers, expirations, whether `WAIVED` is permitted for a given check, or whether a check is allowed to be optional. Real systems must enforce those rules in a policy layer before creating a `WAIVED` result. Never allow arbitrary jobs to flip themselves to `WAIVED` merely by adding a tag.

### 10.1. Testing Gate Rules

File `QualityGateTest.java` using JUnit 5:

```java
package com.example.qualitygate;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class QualityGateTest {
    private static CheckResult check(
            String name,
            boolean required,
            CheckResult.Status status) {
        return new CheckResult(name, required, status, "report/" + name);
    }

    @Test
    void passesWhenAllRequiredChecksPassed() {
        var checks = List.of(
                check("format", true, CheckResult.Status.PASSED),
                check("unit", true, CheckResult.Status.PASSED),
                check("security", true, CheckResult.Status.PASSED));

        assertEquals(QualityGate.Decision.PASS,
                QualityGate.evaluate(checks));
    }

    @Test
    void blocksWhenRequiredCheckFoundViolation() {
        var checks = List.of(
                check("unit", true, CheckResult.Status.PASSED),
                check("style", true, CheckResult.Status.FAILED));

        assertEquals(QualityGate.Decision.BLOCKED,
                QualityGate.evaluate(checks));
    }

    @Test
    void incompleteWhenRequiredToolCouldNotRun() {
        var checks = List.of(
                check("unit", true, CheckResult.Status.PASSED),
                check("dependency-scan", true, CheckResult.Status.ERROR));

        assertEquals(QualityGate.Decision.INCOMPLETE,
                QualityGate.evaluate(checks));
    }

    @Test
    void optionalSkippedCheckDoesNotBlockGate() {
        var checks = List.of(
                check("unit", true, CheckResult.Status.PASSED),
                check("load-test", false, CheckResult.Status.SKIPPED));

        assertEquals(QualityGate.Decision.PASS,
                QualityGate.evaluate(checks));
    }

    @Test
    void failureAndInfrastructureErrorRemainDistinctInDecision() {
        var checks = List.of(
                check("unit", true, CheckResult.Status.FAILED),
                check("database-integration", true,
                        CheckResult.Status.ERROR));

        assertEquals(QualityGate.Decision.BLOCKED,
                QualityGate.evaluate(checks));
    }
}
```

The last test only confirms the aggregate decision is `BLOCKED`; a good detailed report must still retain both **confirmed findings** and **execution errors** so the second cause is not lost. You can extend the return structure to surface multiple concurrent states instead of returning only a single enum.

## 11. Waivers and Controlled Check Exemptions

Sometimes a check cannot run immediately: a scanner service is under maintenance, runners lose connectivity, or a test environment is not ready. For low risks, teams may need a temporary exception mechanism. For high risks, missing evidence may force the PR to wait.

**A waiver is not a way to turn an error into PASS.** It is an accountable decision accepting residual risk within a defined scope.

A waiver record should contain:

| Field | Illustrative Example |
| --- | --- |
| Exempted check | `dependency-scan` |
| Rationale | Advisory service under maintenance; scan cannot complete |
| Scope | A specific PR/commit or branch |
| Approver | Person authorized under security policy |
| Expiration | Explicit date/time milestone |
| Replacement evidence | Most recent scan report, lockfile, and manual dependency diff review |
| Follow-up action | Re-run scan once service recovers |
| Revocation trigger | New dependency detected or waiver expires |

Waivers must be **narrow and time-bound**. Never grant an indefinite repository-wide exception just because a runner failed for one afternoon.

### 11.1. Not Every SKIPPED Step Is a Waiver

Three distinct cases exist:

- **Not applicable per policy:** e.g., deep load tests run only pre-release, not mandatory on ordinary PRs.
- **Unexpectedly skipped:** broken job conditions, mismatched tags, or misconfigured pipeline.
- **Approved waiver:** backed by a waiver with an accountable owner and expiration.

Only the first is a normal skip. The second is a pipeline bug or INCOMPLETE. The third is an auditable risk-acceptance decision.

## 12. Routing Remediation by Failure Category

When the gate classifies properly, assigning work becomes accurate too.

| Outcome Type | Typically Appropriate Owner | Action |
| --- | --- | --- |
| Test assertion failure on code behavior | Feature development team | Check contract, fix code/test, add regression |
| Checkstyle/formatter violation | PR author or convention maintainers | Fix style or request policy-compliant exception |
| Confirmed static analyzer finding | Code owner and specialist reviewer | Assess severity, fix, or waive |
| Compiler error in source | Development team | Fix types, APIs, or syntax |
| Plugin/dependency repository unreachable | Build/CI or infrastructure team | Restore repository, cache, credentials, and runners |
| Scanner cannot reach advisory service | Security/tool infrastructure team | Restore data source, re-run scan |
| Database integration fails to start | CI/test-infra team plus test DB owners | Check containers, migrations, credentials, and health |
| Timeout showing regression signs | Development team + performance owner | Profile, compare baseline, verify load and environment |
| Flaky test | Test owner and related team | Find race/timing, isolate data, fix synchronization |
| Missing report or empty test discovery | Build/test configuration owners | Check globs, task wiring, and mandatory conditions |

This table indicates **typically appropriate owners**, not a rule restricting who may investigate. A DB integration failure might stem from a PR migration; CI and feature teams must coordinate based on logs and actual changes.

## 13. Workflow When a Quality Gate Turns Red

### Step 1 — Preserve First-Run Evidence

Save logs, test reports, scan reports, commit SHA, JDK version, Gradle/plugin versions, and configuration. Never erase traces by re-running immediately and keeping only the green run.

### Step 2 — Determine How Far Execution Got

Ask: did the tool start? Did it scan the right scope? Did any tests actually run? Is there a valid report? Did the job time out or get cancelled?

### Step 3 — Classify FAILED, ERROR, INCOMPLETE

If findings/test failures exist, read their evidence. If the tool failed to run, inspect configuration, runners, dependencies, permissions, and external services. If status remains unclear, keep it INCOMPLETE until enough information exists.

### Step 4 — Assign to the Right Owner

Do not ask an author to change business logic to cure a repository timeout. Nor assign infrastructure engineers to fix a business assertion bug. If both coexist, open two linked issues.

### Step 5 — Recover and Re-Run Under Control

After fixing the environment, re-run the **exact same commit and configuration** for comparability. If code changed, record the new SHA. For flaky tests, keep the initial result and retry count.

### Step 6 — Verify Complete Reporting

Ensure mandatory checks completed and reports match the exact commit, scope, and versions. Never treat a non-red job as sufficient if tests were skipped or disabled.

### Step 7 — Close Based on Evidence

Record whether code was fixed, config updated, environment restored, or a waiver approved. If likely to recur, add health checks, alerts, or pipeline tests.

## 14. Metrics to Evaluate Quality Gate Reliability

The **checking system itself** needs monitoring. A gate frequently red from broken runners erodes trust and invites bypasses. A gate always green because critical checks get skipped is equally dangerous.

| Gate Operational Metric | Question to Answer | Caution When Interpreting |
| --- | --- | --- |
| Check completion rate | How many runs yield valid results? | Segment by check and environment |
| ERROR/TIMED_OUT rate | How often do tools or infra fail to run? | Do not count these as code defects |
| Confirmed FAILED rate | How often are violations/test failures caught? | Segment by severity, rule type, and PR count |
| Flaky test rate | How unstable are test outcomes? | Preserve first run and retry runs |
| Gate feedback time | How long do developers wait? | Separate queue time from execution time |
| Waiver rate | How many exceptions are used? | High waivers may signal bad rules or infra |
| Zero-tests-found rate | Do tasks run without executing expected tests? | Inspect test discovery and scope |
| Missing/corrupt report rate | Are results traceable? | Never infer zero findings |

Never optimize a gate merely by **lowering the red rate**. Lowering reds by disabling scanners, raising retries indefinitely, or dropping tests reduces real reliability.

### 14.1. Improving Pipeline Reliability

- Pin JDK, build tool, and plugin versions per project policy.
- Cache dependencies carefully; avoid corrupt caches making results ambiguous.
- Health-check DB, broker, and scanner services before running dependent checks.
- Generate reports even when tests fail and retain artifacts per commit.
- Set sensible timeouts from baselines; document rationale when changing them.
- Distinguish non-applicable jobs from jobs skipped by broken config.
- Assign owners and recovery SLAs for critical CI services.
- Test pipeline configurations when changing tasks, globs, or run conditions.

## 15. Common Misconceptions

| Misconception | Why Incorrect | Appropriate Handling |
| --- | --- | --- |
| "Red CI means the code is buggy." | Job may have failed to run | Inspect execution state and reports |
| "No report means zero findings." | Tool may not have finished or emitted reports | Classify as ERROR/INCOMPLETE |
| "Exit code 1 is always a test failure." | Build tool can fail during resolve/configure/compile | Read specific task and test reports |
| "Empty scanner list means safe." | Scan may have aborted or had empty scope | Verify completed status, scope, and database |
| "Green retry cancels prior red." | May mask flakes/races or transient bugs | Keep both results, investigate root cause |
| "Raising timeouts always fixes it." | May mask regressions or deadlocks | Compare baselines, thread dumps, resources, workloads |
| "SKIPPED is basically PASSED." | Zero evidence produced | Accept only if policy explicitly deems inapplicable |
| "Using continue-on-error still gives a quality gate." | Errors can be swallowed unclassified | Aggregate statuses and clear blocking rules |
| "Waivers turn the pipeline green." | Waivers accept residual risk, not prove compliance | Record approver, scope, and expiration |
| "All environment errors are unrelated to PRs." | PR may have broken build config or dependencies | Inspect changes and root cause |
| "Zero tests found means zero failed tests." | Test discovery may be misconfigured | Verify executed test count matches expected scope |
| "A green gate proves the product is safe." | Gates only cover defined rules, data, and environments | State scope and evidence limits |

## 16. Practice Exercise

A pull request modifies a Java payment module. Hypothetical CI results:

| Job | Displayed Result | Details |
| --- | --- | --- |
| Formatter | PASSED | 42 files checked |
| Unit test | FAILED | 86 tests run, 1 assertion failed on timely refund case |
| Checkstyle | ERROR | Could not read `checkstyle.xml`, 0 files analyzed |
| Database integration | TIMED_OUT | Database container not healthy within timeout |
| Dependency scan | PASSED | 74 dependencies scanned, zero findings above blocking threshold |
| E2E | SKIPPED | Job condition runs only on release branches |

Complete the following:

1. **Classify each job:** which represent code/test failure evidence, which are tools failing to run, which are non-applicable per policy, and which need further investigation?
2. **Evaluate the gate:** can the PR PASS? List the summary statuses to display even when multiple status types coexist.
3. **Handle unit test:** which details must you read to tell whether the assertion failure is a bug or an outdated test oracle?
4. **Handle Checkstyle:** list configuration causes that could make the file unreadable and how to verify scan scope after fixing.
5. **Handle database timeout:** how do you inspect health checks, container logs, migrations, credentials, and runners to distinguish infrastructure errors from a PR-caused regression?
6. **Evaluate dependency scan:** why is `PASSED` only meaningful within the scope of those 74 dependencies and current rules?
7. **Decide on E2E:** is `SKIPPED` valid for this branch type? If this were a branch requiring E2E, how should the gate respond?
8. **Write a short report:** assign who handles each issue and state what evidence is needed before the gate counts as complete.

**Self-check guide:** unit tests ran and failed an assertion, so FAILED; Checkstyle analyzed zero files, so ERROR; database timed out, so TIMED_OUT; E2E is validly SKIPPED only if policy explicitly excludes this branch. Dependency scan completed yet covers only those 74 dependencies and configured thresholds. The gate cannot PASS while any mandatory check lacks evidence. Fixing the assertion does not resolve Checkstyle or the DB; issues must be tracked separately.

## 17. Key Takeaways

- **FAILED** means the check ran and detected violations; **ERROR** means the tool could not complete verification.
- **TIMED_OUT, SKIPPED, CANCELLED, and INCONCLUSIVE** are not PASS; understand the reason and scope.
- **Zero findings** is meaningful only when the tool completed over the right scope and emitted a valid report.
- **Quality gates aggregate mandatory checks**; missing critical evidence precludes declaring pass.
- **Fail-closed does not mean blaming code:** a gate can be INCOMPLETE while infrastructure owns recovery.
- **Waivers require an approver, scope, rationale, and expiration**; never turn exceptions into permanent bypasses.
- **Preserve first-run logs and reports**, especially for timeouts and flaky tests; retries are only diagnostic steps.
- **Monitor pipeline reliability** so the checking system itself remains trustworthy.

A useful quality gate answers more than "green or red." It tells you **what was verified, which results are confirmed, which steps could not run, and who needs to act next**. Separating failed checks from tools that could not run prevents fixing the wrong code while preventing unverified risks from slipping through.
