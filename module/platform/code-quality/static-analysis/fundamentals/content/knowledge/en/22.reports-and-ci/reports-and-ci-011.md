# Proving the Quality Gate Actually Works Using a Controlled Violation

## Learning Objectives

A Java team has configured Checkstyle, PMD, SpotBugs, or a SAST tool; the CI dashboard turns green and the pull request merges. Yet **green CI does not prove the quality gate actually blocks new defects**. The analyzer may not have run, rules may be disabled, files may sit outside scan scope, warnings may not cause the build command to return an error code, or pull request status checks may not be required.

The most direct test is **injecting a controlled violation**: deliberately introduce a tiny, harmless, easily spotted violation inside an isolated test environment and verify whether the system reacts as intended. This is a *negative test* or *canary test* for the quality-control pipeline itself. Afterward, remove the violation and rerun to prove valid code still passes the gate.

This lesson belongs to the **Reports and CI** chapter of **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. It turns understanding of source/bytecode static analysis, control flow, data flow, abstract interpretation, and security warnings into **operational proof** across IDEs, Maven/Gradle, and CI.

After this lesson, you can:

- Explain why **enabling a plugin** differs from **a rule actually running and blocking merges**.
- Design tests with both **clean inputs** and **intentional violations** covering the full chain: detector → report → exit code → CI job → branch protection.
- Build a safe canary using Java and Checkstyle's `AvoidStarImport`, without planting dangerous security bugs in production code.
- Verify Maven/Gradle setup, module scope, severity levels, baselines, suppressions, and quality gate thresholds.
- Distinguish expected rule failures from compilation, network, timeout, or unrun-tool failures.
- Verify the job is **truly a required check** on the target branch rather than merely a job showing red.
- Record reproducible evidence, restore the environment post-test, and include gate self-tests in policy-change workflows.

**Scope note:** this is a pipeline verification exercise, not confirmation that any specific repository has been checked. All illustrative logs, job names, commits, and results must be replaced with evidence from real runs.

## 1. What Is a Quality Gate and Where Does It Live?

A **quality gate** is a policy deciding whether a change qualifies to advance, merge, or release. Gates can consume results from many sources: compiler warnings, unit tests, static analysis, dependency scanning, coverage, reviews, or internal criteria.

In static analysis, distinguish four layers:

1. **Detector:** does the tool analyze the target files/classes with the intended rule?
2. **Diagnostic/report:** does the tool record the violation as an identifiable finding?
3. **Build/CI status:** does that finding fail the command or job per policy?
4. **Repository policy:** does a failed check actually block merging into protected branches?

```mermaid
flowchart LR
    A["Source + bytecode + config"] --> B["Analyzer runs rule"]
    B --> C["Finding detected"]
    C --> D["Build/gate evaluates threshold"]
    D --> E["CI job: success/failure"]
    E --> F["Required status check on PR"]
    F --> G{"Allow merge?"}
```

A chain is verified only when **every link has evidence**. If a rule detects an issue yet the command always exits 0, that is *report-only* mode. If the command fails yet branch protection does not require the job, developers can still merge normally.

### 1.1. What must not be inferred from a “green build”?

A green build proves only that:

- The command ran under current settings.
- No findings breached configured thresholds within the analyzed scope.
- The job ended successfully per runner rules.

It **does not automatically prove**:

- Every module was scanned.
- Critical security rules are enabled.
- Analyzers finished without timing out.
- Critical warnings are not masked by baselines/suppressions.
- A PR carrying a new defect will definitely be blocked.
- The application is free of NPEs, SQL injections, or business bugs.

### 1.2. Canary tests differ from business unit tests

A business unit test asks: “Does the fee calculator with input X return Y?”. A quality-gate canary asks: **“When a specific rule violation appears, does the quality-control system catch and block it properly?”**

Canaries are normally run in a **sandbox repo or isolated test branch**, then removed. Never leave an intentional security flaw in production code just to prove a scanner is alive.

## 2. What Conditions Must a Working Quality Gate Satisfy?

Verification criteria can be stated layer by layer:

| Layer | What must hold | Evidence to store |
| --- | --- | --- |
| **Input** | Violating fixture sits inside scanned source/class scope | Path, module, commit |
| **Activation** | Specific analyzer and rule invoked with expected config | Plugin log, rule ID/config |
| **Detection** | Violation recorded with right location/rule | Report or diagnostic log |
| **Threshold** | Finding meets policy failure criteria | Severity, threshold, baseline |
| **Build command** | Relevant command exits non-zero due to violation | Exit code, error message |
| **CI job** | Runner translates command error into job failure | Job conclusion and step logs |
| **PR policy** | Target branch requires exact check from trusted origin | Ruleset/branch protection and test PR |
| **Recovery** | Removing violation lets the same pipeline finish cleanly | Clean run after revert |

**Never collapse all evidence into a single word “PASS”.** For instance, seeing a finding in SARIF while the job succeeds proves the **scanner works**, not that the **gate blocks**.

### 2.1. Writing a sufficiently narrow verification claim

Appropriate claim:

> “On the test revision, Checkstyle rule `AvoidStarImport` flagged the wildcard import line in `src/main/java`; Maven goal `checkstyle:check` failed job `quality-check`, and the matching required status check blocked merging into the target branch. After removing the wildcard import, the same pipeline succeeded.”

Inappropriate claim:

> “We ran a canary so every SAST rule blocks every vulnerability.”

A canary **tests the exact rule path and policy chosen**; other rules/analyzers need matching evidence, especially if run in separate tasks or under different thresholds.

## 3. Choosing a Controlled Violation: Easy to Spot, Safe, Reversible

A quality canary has these traits:

- **Deterministic:** you know the exact rule expected to fire.
- **Harmless:** no SQL injection, leaked secrets, or business-logic edits needed.
- **Minimal:** changes one file or one line inside scan scope.
- **Isolatable:** does not cause syntax/compile errors before the analyzer runs.
- **Reversible:** lives in its own commit/patch with an obvious revert.
- **Test-scoped:** never mixed with feature work or production data.
- **Clean control:** removing the canary restores the expected passing state.

### 3.1. Good example: wildcard import for Checkstyle

```java
package com.example.gateprobe;

import java.util.*; // Canary: AvoidStarImport rule must flag this.

public final class GateCanary {
    private GateCanary() {
    }

    public static List<String> values() {
        return List.of("ok");
    }
}
```

This file **compiles cleanly under compatible Java** while containing a `*` import. Checkstyle's `AvoidStarImport` rule is designed to flag this pattern when no exemption allows it.

Pros: alters no critical behavior; tests an easily verified style rule; requires no endpoints, databases, or security payloads.

### 3.2. Why not use a syntax error?

If you insert:

```java
public class Broken {
    syntax error
}
```

the build fails at `javac` **before the analyzer runs**. You proved the compiler rejects invalid Java syntax, **not that the Checkstyle/SAST gate works**.

Likewise, deliberately failing a JUnit test without observing static analysis execution does not prove the analyzer ran.

### 3.3. Why not use an exploitable security bug?

Never add dangerous SQL queries, unauthenticated endpoints, or shell commands taking external inputs into shared repos. Security canaries belong in **isolated, non-deployable fixtures** using safe rule-specific patterns. For an initial operational gate probe, a simple style violation is usually best.

**Keep conclusions proportional:** a Checkstyle canary verifies only the chosen Checkstyle/quality-gate path. To verify a security taint rule runs, add a separate controlled probe matching its source/sink model—never extrapolate from a style canary.

## 4. Minimal Setup: Checkstyle XML and Maven

This example uses **Maven Checkstyle Plugin 3.6.0** and rule `AvoidStarImport`. Check JDK requirements, project dependencies, and org-approved versions before copying into production systems.

### 4.1. `config/checkstyle/checkstyle.xml`

```xml
<?xml version="1.0"?>
<!DOCTYPE module PUBLIC
    "-//Checkstyle//DTD Checkstyle Configuration 1.3//EN"
    "https://checkstyle.org/dtds/configuration_1_3.dtd">
<module name="Checker">
    <module name="TreeWalker">
        <module name="AvoidStarImport">
            <property name="severity" value="error"/>
        </module>
    </module>
</module>
```

Test conditions:

- `AvoidStarImport` is genuinely enabled.
- `allowClassImports=true` or `excludes` do not exempt `java.util` in the fixture.
- Severity `error` matches `violationSeverity` threshold cleanly.
- Config is version-controlled so local and CI read identical rules.

### 4.2. Plugin section in `pom.xml`

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-checkstyle-plugin</artifactId>
            <version>3.6.0</version>
            <configuration>
                <configLocation>config/checkstyle/checkstyle.xml</configLocation>
                <failOnViolation>true</failOnViolation>
                <violationSeverity>error</violationSeverity>
                <consoleOutput>true</consoleOutput>
            </configuration>
            <executions>
                <execution>
                    <id>enforce-checkstyle</id>
                    <phase>verify</phase>
                    <goals>
                        <goal>check</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

Meaning:

- `configLocation` points to the rule config file.
- `failOnViolation=true` instructs the Maven goal to fail when qualifying violations occur.
- `violationSeverity=error` sets the minimum severity failing the goal in this config.
- `consoleOutput=true` prints issues into logs for inspection.
- Goal `check` binds to `verify` so `mvn verify` runs it in projects using this setup.

**Note:** the `checkstyle:check` goal and plugin parameters depend on your **exact version**; do not treat this XML as a generic template for PMD, SpotBugs, or SonarQube. Consult official documentation listed at the end.

### 4.3. Why bind the goal to the lifecycle?

Adding the plugin in `pom.xml` **without binding the goal** to the lifecycle can let:

```bash
mvn -B clean verify
```

skip the expected check entirely. Running standalone:

```bash
mvn -B checkstyle:check
```

runs the goal yet **does not prove** pipelines invoking `verify` also trigger it. Always test the **exact command CI executes**.

### 4.4. Why pick phase `verify` for the example?

Maven runs phases prior to `verify` in the lifecycle, typically compile/test per project setup, making this example easy to attach to existing pipelines.

Changing phases alters when the scanner runs and which sources/classes exist; for bytecode tools like SpotBugs, ensure code is compiled before analysis. Never blindly copy Checkstyle's phase to every analyzer.

## 5. Designing Controlled Tests: Clean and Violating

Do not just plant one bad file and watch CI turn red. Run a **clean control** to separate rule failures from environment errors.

### 5.1. Clean case

```java
package com.example.gateprobe;

import java.util.List;

public final class GateCanary {
    private GateCanary() {
    }

    public static List<String> values() {
        return List.of("ok");
    }
}
```

With only `AvoidStarImport` enabled as shown, this file has no wildcard imports. If the build still fails, find the real cause; **do not claim the canary proved the gate blocks defects**.

### 5.2. Violating case

Change only the import line:

```diff
-import java.util.List;
+import java.util.*;
```

Both versions are valid Java. Rule `AvoidStarImport` must distinguish them, provided the file is scanned and neither suppressed nor excluded.

### 5.3. Minimum expectations

| Variant | Java compile | `AvoidStarImport` finding | Maven gate | Meaning |
| --- | --- | --- | --- | --- |
| Clean | Succeeds if env valid | None from this canary | Does not fail on canary | Positive control for valid code |
| Wildcard import | Succeeds if env valid | Present | Fails due to rule | Verifies detector + threshold + exit |
| Wildcard import yet file excluded | Can succeed | None | May pass | Exposes coverage gap |
| Wildcard import yet goal unrun | Can succeed | None | May pass | Exposes missing analyzer in pipeline |
| Wildcard import, tool crashes early | May fail before scan | Undetermined | Depends on policy | Never counts as passing canary test |

Good tests prove not only “red when bad” but **why it turned red**.

## 6. Safe Step-by-Step Canary Procedure

### Step 1 — Choose environment and revision

- Use a sandbox repo, test fork, or **temporary non-release branch**.
- Never run experiments that could impact production or customers.
- Record base commit, Maven module, JDK, plugin version, and rule config path.
- Ensure the test branch contains no unrelated uncommitted changes.
- Place the canary in a source set actually covered by policy.

### Step 2 — Run the clean baseline

Example command:

```bash
mvn -B -ntp clean verify
```

Mark **clean control PASS** only after the command completes as expected. Save logs and runner status. If pre-existing failures exist, fix or document them before testing the canary.

### Step 3 — Inject the small violation

On the test branch/copy, change `java.util.List` to `java.util.*` in one checked file. Do not change rules, versions, source sets, or gate policies simultaneously—changing multiple variables obscures what caused the result.

### Step 4 — Rerun the **exact same command**

```bash
mvn -B -ntp clean verify
```

Expect an `AvoidStarImport` diagnostic on the canary file and Maven failing **due to Checkstyle**.

If the build fails on another test or dependency download, that **is not evidence** the rule blocked the wildcard import.

### Step 5 — Verify outcome in the exact CI job

If verifying CI, run the test branch through the **exact CI workflow, runner, and settings**, not just locally. Inspect job conclusion, step logs, and artifacts. For required checks, confirm the PR cannot merge normally while that job fails.

### Step 6 — Revert the canary

Restore `java.util.List`, keep configs unchanged, and rerun. When the gate returns to green, you have before–after control evidence.

### Step 7 — Record bounded conclusions

Reports must state: which rule, file, command, exit status, CI job/check, branch policy, and what was not tested.

**Never let the canary merge into a production branch.** If testing on a sandbox PR, delete the commit or revert after capturing evidence.

## 7. Look Beyond Exit Codes: Confirm Failure Happened for the Right Reason

Suppose logs show:

```text
[ERROR] ... AvoidStarImport ...
[ERROR] Failed to execute goal ... maven-checkstyle-plugin:...:check ...
[INFO] BUILD FAILURE
```

This is a **log format illustration**, not actual output from this repository. In real runs, verify:

1. Does the `AvoidStarImport` rule name or message appear?
2. Do the reported path and line match the canary file?
3. Are the `checkstyle:check` goal and running version shown?
4. Did Maven return a **non-zero exit status** because of the violation rather than another error?
5. Did the runner capture Maven's exit status accurately?
6. Upon removing the canary, does the identical command return to expected passing status?

### 7.1. Distinguishing failure types

| Status | Symptoms | Proves gate catches violations? |
| --- | --- | --- |
| **Rule failure** | Finding matches rule/file; Maven goal fails on violation | Yes, for detector → build |
| **Infrastructure failure** | Dependency download fails, wrong JDK, runner network error | No; proves only pipeline failed |
| **Compilation/test failure** | Code fails to compile or unrelated unit test fails early | No; analyzer never proven to run |
| **Analyzer incomplete** | Timeout, crash, missing classpath/module | No; fix analysis or incomplete handling |
| **Gate bypass** | Finding logged yet exit code 0 or CI stays green | No; detector ran yet gate did not enforce |

### 7.2. Only failing for the right reason counts

Never write a self-test like:

```text
run build
assert exit_code != 0
```

without checking **failure cause**. If Maven fails because the artifact repository is unreachable, such a test passes falsely. Require both the **matching diagnostic** and the **fail status**.

Similarly, seeing `AvoidStarImport` in logs while process exits 0 proves only reporting—the blocking gate failed verification.

## 8. Traps That Keep CI Green Despite Findings

Several settings let analyzers print warnings without blocking builds.

### 8.1. `failOnViolation=false`

For example in the Maven Checkstyle Plugin:

```xml
<failOnViolation>false</failOnViolation>
```

This may be intentional observe mode, yet it is **not a blocking gate**. If policy requires blocking, change the setting or add a downstream gate that evaluates reports and fails.

### 8.2. Severity threshold set higher than the finding

If a rule emits `warning` while `violationSeverity=error`, `warning` findings do not trigger failure under plugin thresholds.

When a canary fails to block, inspect both the **emitted rule severity** and the **goal threshold**, not merely whether logs printed a warning.

### 8.3. Analyzer skipped or unbound

Check for:

- Plugin configured under `pluginManagement` without being applied/executed as expected.
- Goal exists in POM yet is unbound to the lifecycle CI runs.
- Profile holding the plugin is inactive.
- CI command passes skip flags.
- Job runs only `test` while the check goal binds to `verify`.
- A submodule does not inherit or enable equivalent config.
- Gradle task has an `onlyIf` condition or exclusion.

Never guess. Inspect the effective POM or resolved config, task graph, and actual logs.

### 8.4. Shell masking exit codes

Dangerous patterns when aiming to block builds:

```bash
mvn -B -ntp clean verify || true
```

or scripts ending with:

```bash
mvn -B -ntp clean verify
echo "done"
```

If the shell/script fails to propagate Maven's exit code, the job succeeds despite analyzer failure. Handling depends on shell and runner: ensure errors **terminate the script/job with failure**, never assuming every environment propagates automatically.

### 8.5. CI step allowed to fail

Some CI systems offer **continue on error**, **allow failure**, or equivalents. Fine for report-only, yet on mandatory gates the job can finish green despite a red scanner.

**Never assume a step status determines overall pipeline status** if the runner allows ignoring failures.

## 9. Checking Exact Scope: File, Module, Bytecode, Branch

A misplaced canary might never be scanned.

### 9.1. Which source set holds the file?

With Maven, the Checkstyle canary normally goes in:

```text
src/main/java/com/example/gateprobe/GateCanary.java
```

If placed in `src/test/java` when only production sources are scanned, no report appears. Check `includeTestSourceDirectory`, excludes, or equivalent settings for your plugin version.

### 9.2. Multi-module Maven

```text
root
├── api
├── core
└── billing
```

A plugin running in `api` does not prove `billing` is checked. In reactor builds, verify which modules execute the goal and which skip. A fixture inside every protected module **must** emit the finding.

### 9.3. Source analyzers vs. bytecode analyzers differ

Checkstyle inspects source structure. SpotBugs normally requires compiled class files. A SpotBugs probe must:

- Live in a module that actually compiles.
- Ensure the analyzer reads the exact artifact.
- Use a bug pattern supported by that tool/rule version.
- Avoid compile errors preventing bytecode emission.
- Never infer from a Checkstyle canary that SpotBugs is active too.

### 9.4. “New code” scope and baselines

If a gate blocks only **new** findings and the canary already sits in the baseline, the pipeline passes by design. To test the policy properly, the canary must be genuinely new, unmasked by baselines, suppressions, or allowlists.

A baseline does not prove old findings safe; it is strictly a **reference anchor**. Proving a gate catches **a new finding** differs from verifying how it handles **legacy debt** under separate policy.

## 10. Checking Severity, Thresholds, and Gate Decisions

An issue visible in a report may still fall below the gate threshold.

| Setup | Observation | Conclusion |
| --- | --- | --- |
| Rule enabled, error, gate fails on error | Finding emitted and command fails | Failure path likely works |
| Rule enabled, warning, gate fails only on error | Finding emitted, command passes | Policy lets warnings pass |
| Rule disabled | No finding, command passes | Violation type unverified |
| File excluded | No finding, command passes | Fixture outside coverage |
| Finding suppressed | Hidden or excluded from gate | Check whether suppression is valid |
| Finding in baseline | Not counted as new | Clarify whether gate guards new code or all |
| Analyzer timeout | Incomplete data | Must follow incomplete policy; never treat as safe |

### 10.1. Is “gate did not block warning” a bug?

Not necessarily. If approved policy says style warnings only display, that result **follows policy**, not a plugin bug.

However, if the team claims “all new warnings block merge”, a passing `warning` canary **proves the gate fails its stated claim**.

Write down **explicit expectations** before testing. Never rewrite expectations after seeing results to declare success.

### 10.2. Do not test merely by finding count

A gate checking `numberOfIssues > 0` gets tripped by minor style noise; a gate checking only `severity=critical` can miss severe bugs labeled lower. When testing, align **rule, severity, source scope, and blocking criteria** with actual policies.

If your project gate requires **0 new high security issues**, run a dedicated probe matching that security rule group in a safe environment; wildcard imports do not prove security gates.

## 11. From Failed CI Job to Blocked PR: A Separate Link

Many teams verify Maven exits 1 yet **never verify the main branch requires that check**. Red CI stops merges only if repository policy enforces it, or equivalent mandatory controls exist.

### 11.1. GitHub Actions workflow example

This is an example workflow running Maven; action names/versions must be vetted and pinned per your organization's security policy in real deployments:

```yaml
name: Static quality gate

on:
  pull_request:
  push:
    branches: [main]

jobs:
  quality-check:
    name: quality-check
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
          cache: maven
      - name: Maven verify
        run: mvn -B -ntp clean verify
```

This **defines and runs a CI job**. To block merges, you must also configure **branch protection/rulesets** requiring status check `quality-check` on the target branch. Workflow YAML alone **does not enable required status checks**.

### 11.2. How to test a required check

In an authorized test repo or org:

1. Protect the target branch with a rule requiring the exact check.
2. Open a sandbox PR containing the canary without sensitive data or dangerous code.
3. Confirm job `quality-check` **fails** due to the selected rule.
4. Check whether UI/API policy **blocks normal merging**.
5. Inspect whether bypass privileges or alternate merge paths weaken enforcement.
6. Revert the canary, wait for the rerun on the new commit, and confirm valid passing state.
7. Save evidence of protection rules and both runs.

There is no need to actually merge the violation. Simply verify the merge is blocked in the test environment, then clean up the canary.

### 11.3. Pay special attention to skipped/neutral statuses

On GitHub, **required status checks** accept more than just “success”; GitHub docs state `successful`, `skipped`, or `neutral` can satisfy requirements in respective scenarios.

Therefore, if a **mandatory check job** can skip itself and still satisfy the check, audit `if` expressions, path filters, triggers, and rulesets to eliminate bypass paths. Conversely, a **workflow that never runs at all** due to filters can leave the required check pending; never lump all skip behaviors into one outcome.

### 11.4. Check names and check origins

Check names must be stable and distinct. If two workflows share a job name, required checks become ambiguous. Some platforms allow pinning required checks to specific trusted apps/origins; consider that if your threat model includes status spoofing.

Having an admin role permitted to bypass branch protection does not mean the gate is broken; however, **assurance claims must document which roles or paths can bypass**.

## 12. Designing “Fail-Closed” Tests for Incomplete Analyzers

Another hidden flaw: an analyzer times out, misses classpaths, or crashes, yet CI passes because zero findings were output.

### 12.1. Three independent states

```text
ANALYSIS_EXECUTION:
  COMPLETE / INCOMPLETE / ERROR

FINDING_EVALUATION:
  NO_VIOLATION / VIOLATION / NOT_EVALUABLE

GATE_DECISION:
  PASS / FAIL / NEEDS_APPROVAL
```

Example:

```text
Analyzer: INCOMPLETE
Finding evaluation: NOT_EVALUABLE
Gate: FAIL (if this analysis is mandatory)
```

Never turn:

```text
Analyzer: ERROR
Findings: 0
Gate: PASS
```

just because no report was emitted. An **errored analysis** differs from a **completed analysis with zero violations**.

### 12.2. Controlled tool-failure testing

In a sandbox, introduce an **intentional invalid config** or mock/simulate scanner error status, and verify the pipeline handles it per policy.

Avoid destructive environment tests (deleting credentials, taking down shared services) or faking production network outages. Save config diffs and restore cleanly.

### 12.3. Why checking exit code alone is insufficient

A tool may exit 0 while finishing partially or logging incomplete warnings in artifacts. Read the exit-code and status contract of the **exact tool/version** rather than applying one rule across all analyzers.

When tools emit coverage metadata, the gate should verify all promised modules, rulesets, and completion statuses.

## 13. Minimum Test Matrix for a Gate

A **verification matrix** avoids relying on a single isolated check:

| Test ID | Scenario | Expectation | What is proven if true |
| --- | --- | --- | --- |
| G0 | Clean code, working scanner | PASS | Clean control |
| G1 | Canary matches rule | Finding + build FAIL | Rule and build threshold |
| G2 | G1 on protected PR | CI failure + merge blocked | Required check enforced |
| G3 | Revert canary, unchanged config | PASS | Canary caused the difference |
| G4 | Scanner unrun/incomplete in sandbox | FAIL or NEEDS_APPROVAL per policy | No false pass on incomplete |
| G5 | Finding below blocking severity | Per documented policy | Threshold behaves as designed |
| G6 | New finding in another protected module | Per documented policy | Multi-module coverage |
| G7 | Finding already in baseline | Per baseline policy | Distinguishes new/existing |
| G8 | Rule validly suppressed in narrow scope | Per suppression policy | Exemption does not over-broaden |
| G9 | Critical security rule has own probe | Per security policy | Not extrapolating from style canary |

You need not run G0–G9 on every PR. Typically run **G0/G1/G3 when configs change**, and G2, G4–G9 during major policy or workflow validations. Cadence depends on team cost and risk.

### 13.1. Value of periodic canary tests

Plugins, runners, branch policies, and CI templates drift without source code changing. Scheduled or triggered self-tests catch **configuration drift**. Never inject violations into production branches automatically; run inside sandboxes or dedicated fixture/test repositories.

## 14. Writing Evidence: Beyond Pasting Red/Green Screenshots

A good record lets others **rerun or independently audit results**.

```text
QUALITY_GATE_PROBE_ID:
DATE_AND_OWNER:
REPOSITORY_OR_SANDBOX:
BASELINE_REVISION:
CANARY_REVISION:
CLEAN_REVISION:
MODULE_AND_SOURCE_PATH:
RULE_AND_ANALYZER_VERSION:
RULE_CONFIGURATION:
EXPECTED_SEVERITY_AND_THRESHOLD:
BUILD_COMMAND:
ANALYSIS_COMPLETION:
DETECTED_FINDING:
BUILD_EXIT_STATUS:
CI_JOB_NAME_AND_CONCLUSION:
REQUIRED_CHECK_RULE:
PR_MERGE_OUTCOME:
REVERT_AND_CLEAN_RERUN:
EVIDENCE_ARTIFACTS:
LIMITATIONS:
```

Fields `REVISION`, `BUILD_EXIT_STATUS`, and `JOB_NAME` must come from **real runs**; never fill in synthetic placeholders and claim verified.

### 14.1. A complete illustrative report

```text
Probe: GATE-CANARY-001                  [illustrative example]
Scope: module example-service, src/main/java
Rule: Checkstyle AvoidStarImport
Tool: maven-checkstyle-plugin 3.6.0
Policy: failOnViolation=true, violationSeverity=error
Canary: GateCanary.java uses import java.util.*
Expected: violation -> Maven failure -> required check failure

Clean run:
  Finding: none from this canary
  Exit: expected success

Canary run:
  Finding: AvoidStarImport at import statement
  Exit: expected non-zero due to checkstyle:check

PR:
  Job: quality-check
  Policy: required status check
  Merge: expected blocked when failed

After revert:
  Finding disappears
  Same workflow returns expected clean outcome

Limitations:
  Does not test PMD, SpotBugs, taint analysis or every module.
  All statuses above require actual run evidence before claiming PASS.
```

This example **is not measurement from any real repository**. Only after filling in actual run IDs, logs/artifacts, and merge-block verification can the probe count as completed.

### 14.2. Never cite non-existent URLs or artifact names

Links to reports, CI runs, and revisions must be real. If reports were not retained, write **no artifact**; if logs expired under retention, never synthesize paths from job names.

### 14.3. Essential metadata to preserve per run

| Detail | Why needed? |
| --- | --- |
| Commit hash and working tree | Exact source and config snapshot |
| Tool/plugin/JDK versions | Rules and behavior shift across versions |
| Rule XML, thresholds, excludes | Explains why findings counted |
| Fixture module/path | Proves file sat inside scope |
| Command/goal/task | Proves analyzer was actually invoked |
| Full exit status | Separates warnings from hard failures |
| CI workflow/job/check name | Connects build to repository policy |
| Ruleset/branch protection snapshot | Proves check was required |
| Revert run | Confirms no background error caused false red |

## 15. SARIF Reports and Quality Gates: Two Different Roles

**SARIF** represents analysis outputs in unified JSON. It can hold rule names, messages, files/regions, code flows, and fingerprints depending on the tool.

Very short illustrative example:

```json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "EXAMPLE_ANALYZER",
          "rules": [
            {
              "id": "EXAMPLE_RULE"
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "EXAMPLE_RULE",
          "message": {
            "text": "Controlled violation found"
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/com/example/gateprobe/GateCanary.java"
                },
                "region": {
                  "startLine": 3
                }
              }
            }
          ]
        }
      ]
    }
  ]
}
```

This is a **data sample**, not output from Checkstyle `check` in our example or any real scan.

Distinguish:

- **Analyzer report:** “Finding `EXAMPLE_RULE` exists at location X”.
- **Gate:** “Under policy P, does this finding fail the pipeline/merge?”.
- **Branch protection:** “Must that job/check pass before merging?”.

A SARIF file containing a finding **does not guarantee** the CI job failed or the branch is protected. Conversely, infra-driven job failures can happen even with empty SARIF.

### 15.1. Severity and status semantics

Report `level` or severity does not dictate Maven/CI failure automatically; verify the **rule → threshold → job status** mapping. A platform can render a high finding while still allowing merge if required gates are off.

### 15.2. Baselines and fingerprints

Fingerprints match findings across scans, though they can shift on renames/refactors. A canary testing a **new-code policy** must ensure the finding truly counts as new; if a baseline already contains that fingerprint, the run can pass policy even though the rule detected it.

## 16. Branch Protection and Workflow Pitfalls

Some bugs live outside the analyzer:

### 16.1. Check fails yet is not required

The workflow turns red, yet the repository ruleset does not require that job. Authorized users merge normally. Fix: configure the required check with the exact name and verify with a sandbox PR.

### 16.2. Required check name mismatch

The workflow renames `quality-check` to `quality-verify`, while the ruleset still requires the old name. Checks hang pending or fail to enforce. Verify the exact status context recorded by the platform.

### 16.3. Trigger misses target PRs

Workflow runs only on `push` to `main`, not on PR events. The gate catches issues **after merge**, too late to block PRs. Align triggers with policy.

### 16.4. Conditional job skip

An `if` expression or path filter skips the job when edits touch only certain file types. If those files affect analyzed code or scanner configs, that is a bypass path to audit.

### 16.5. CI runner reports false success

Scan command backgrounds itself and the job finishes before retrieving results, or scripts always exit 0. Wait for tool completion and propagate status cleanly. Never report `PASS` merely because no exception appeared in job logs.

### 16.6. Legitimate bypass privileges

Admins, bots, or merge queues may have separate paths depending on repository policy. Verification claims must record **which actor and merge method** were tested. A test by a normal user does not prove no role can bypass.

## 17. Quality Gates for New Code, Legacy Code, and Security Risk

Not every finding blocks merges identically, yet every policy must be **verifiable**.

### 17.1. New-code gate

Example policy:

```text
Do not accept new correctness/security findings
in mandatory rule groups.
```

Test using a **new canary** on a sandbox PR. Using a finding already in the baseline fails to verify this policy.

### 17.2. Existing-code debt

Legacy debt can be tracked separately, never using baselines as proof the risk vanished. If new code touches old code and triggers a finding, know how the system defines `new`.

### 17.3. Accepted risk

A real finding may be temporarily accepted by authority. That differs from a false positive. Record owner, rationale, compensating controls, expiry, and review triggers.

### 17.4. Suppressions and excludes

When suppressing a rule to curb false positives, test an equivalent fixture **outside the permitted suppression scope**. This catches overly broad suppressions silently disabling the rule across whole modules.

### 17.5. Security rules need separate tests

A Checkstyle canary tests style rules and the general build/PR path; it **does not validate** SAST source/sink models, taint propagation, or path feasibility. If the organization enforces SAST gates, run additional probes in non-deployable fixtures with approved rules/sources/sinks and settings.

Never craft production attack payloads or use sensitive data just to test a gate.

## 18. When Must the Gate Be Retested?

Retest after changes affecting the check path, such as:

- Upgrading plugins/analyzers or detection rules.
- Changing JDK, Maven/Gradle, or dependency setups.
- Editing rule profiles, severity thresholds, baselines/suppressions.
- Changing source sets, packages, modules, or generated code.
- Editing workflow paths, triggers, job names, or runner images.
- Updating branch protection, repository rulesets, or merge queues.
- Editing wrapper scripts affecting exit-code propagation.
- Observing skipped jobs, scanner timeouts, or missing CI report artifacts.

### 18.1. Do not plant canaries in every production commit

Leaving canaries inside production code long-term adds noise and keeps builds failing. Instead:

- Run config tests in a **test repo/branch** when policy changes.
- Use dedicated fixtures invoked via **self-test** tasks excluded from release artifacts.
- Periodically verify jobs/branch protection with a sandbox PR if allowed.
- Keep logs of test runs and corresponding config revisions.

### 18.2. With limited system access

Do not force test merges, alter rulesets, or commit canaries to real repos if you lack permission. Prepare fixture suites and test plans for CI owners to run in authorized environments.

## 19. Troubleshooting Workflow When a Canary Is Not Blocked

Suppose `import java.util.*;` sits in `src/main/java` yet the job stays green. Investigate in order:

1. **Is the file in the build checkout?** Compare job commit against canary commit.
2. **Is the module included?** Inspect reactor/module list and source scope.
3. **Did the plugin run?** Look for `checkstyle:check` in logs.
4. **Which config loaded?** Check `configLocation`, effective POM/profiles, and `AvoidStarImport`.
5. **Does the rule ignore star imports?** Inspect `allowClassImports`/`excludes`/suppressions.
6. **Was the finding recorded?** Check path/rule/severity.
7. **Does threshold treat it as a violation?** Check `violationSeverity` and `failOnViolation`.
8. **Did the build command fail?** Check real exit code and wrapper scripts.
9. **Did the CI job record failure?** Check `continue-on-error` or equivalents.
10. **Is the check required on PRs?** Check branch protection/rulesets, check name, and triggers.
11. **Were bypasses active?** Identify merge path and test actor role.
12. **After fixing, rerun both controls** to prove root cause.

This traces the chain from **input to decision**. Stop at the broken link, fix the exact point, and re-verify.

## 20. Practice Exercises with Solutions

### Exercise 1 — Why is a compile error not a good Checkstyle canary?

A developer intentionally leaves an unclosed Java brace, runs `mvn verify`, sees `BUILD FAILURE`, and says “the Checkstyle gate works”.

**Answer:** Insufficient evidence. Maven likely failed at `javac` before Checkstyle ran. Use a **validly compilable** violation such as a wildcard import and verify rule logs + goal failure + CI job failure.

### Exercise 2 — Finding exists yet build stays green

Logs show `AvoidStarImport`, while Maven exits 0. Config has `failOnViolation=false`.

**Answer:** The detector ran, yet the Maven goal is configured not to fail on violations. If policy requires blocking, enable failing and retest; if report-only is intended, that follows policy yet is not a blocking gate.

### Exercise 3 — Severity below threshold

The rule tags findings `warning`; the plugin counts only `error` for the quality gate.

**Answer:** Findings still appear in reports without failing the job. To test a gate catching warnings, align thresholds and expectations; do not confuse detector output with gate decisions.

### Exercise 4 — Canary in the wrong module

The workspace has `api` and `billing`. CI runs Checkstyle only on `api`; the canary sits in `billing`.

**Answer:** Missing the canary does not mean the rule is broken; **scan scope** omitted the fixture. If policy requires checking both modules, fix the coverage gap and test both.

### Exercise 5 — Failure for the wrong reason

The canary run turns red because Maven cannot download a dependency. No `AvoidStarImport` diagnostic appears.

**Answer:** This is an infrastructure failure, not proof the gate catches the canary. Restore environment or valid cache/repository and rerun.

### Exercise 6 — Red job yet merge still allowed

CI `quality-check` concludes failure, yet branch protection does not require this check.

**Answer:** Only detector/build/CI were verified. **Branch protection** remains unconfirmed; configure the required status check per policy and verify with a sandbox PR without merging the canary.

### Exercise 7 — Skipped job can be a weak spot

The workflow uses `if` to skip `quality-check` when only `pom.xml` changes, yet `pom.xml` can modify plugins or rule configs.

**Answer:** Analyzer config changes can disable gates; skipping creates a bypass vector. Fix triggers/`if` conditions and test a config-only PR.

### Exercise 8 — Canary in baseline

The gate blocks only **new** findings. The baseline already holds `AvoidStarImport` at the same location.

**Answer:** The canary will not trigger the new-code gate. Use a genuinely new fixture/fingerprint and verify current baselines rather than calling policy-compliant behavior a gate bug.

### Exercise 9 — Does one canary test every rule?

The team passes an `AvoidStarImport` test and declares “our SQL injection analyzer definitely blocks every dangerous query”.

**Answer:** No. A style canary proves only that specific style rule/gate path. Taint analyzers may be disabled, lack source/sink models, or run in another job. Run dedicated tests for those tools/rules and scopes.

### Exercise 10 — Incomplete scanner with empty report

SAST times out on the third module, outputs 0 findings, and the job exits success.

**Answer:** This is a **false green** hazard. Separate complete/incomplete, check tool exit/status semantics, and enforce fail/approval policies on mandatory unfinished analyses.

### Exercise 11 — Shell command hiding exit code

Workflow runs:

```bash
mvn -B -ntp clean verify || true
```

**Answer:** `|| true` makes the script succeed even when Maven fails. Remove error swallowing or propagate failure per policy; then retest the canary and check CI job conclusion.

### Exercise 12 — Canary not reverted

Someone proved PR blocking, then left the wildcard import in the feature branch mixed with other edits.

**Answer:** Verification was not concluded safely. Remove the canary, inspect diffs, and rerun the exact pipeline on clean code. Final evidence should capture both failure on canary and success after revert.

### Exercise 13 — Finding vanishes after plugin upgrade

The team upgrades the analyzer version; the canary stops reporting. Builds stay green.

**Answer:** Audit rule/config/scope shifts, whether the plugin actually ran, and how findings are classified in the new version. Never call “stopped reporting” a code improvement while the canary remains. If verification fails, block the config rollout per policy.

### Exercise 14 — Which test is strongest evidence?

Four observations exist: (A) IDE warns; (B) Maven emits finding; (C) CI job fails; (D) PR merge blocked by required check.

**Answer:** Each proves one link. To claim a **complete blocking quality gate**, you need the chain **detection → build failure → CI failure → merge block**, plus a clean control after revert. No single step suffices alone.

## 21. Handover Checklist for a Gate Verification Test

- [ ] Identify exact property/rule policy aims to catch.
- [ ] Pick a **safe, small, validly compilable** fixture.
- [ ] Record source revision, module, file, and analyzer config.
- [ ] Confirm canary sits within checked source/class scope.
- [ ] Run clean control and save real status.
- [ ] Inject one controlled violation without changing multiple variables at once.
- [ ] Run the **exact command and workflow** used in CI.
- [ ] Confirm diagnostic matches rule and location.
- [ ] Confirm build fails **because of the finding**, not network/compile/other test errors.
- [ ] Confirm CI job propagates failure rather than `continue-on-error`.
- [ ] Check severity thresholds, exclusions, suppressions, baselines.
- [ ] If merge-blocking policy applies, verify check is **required** for target branch and actors.
- [ ] Audit `skipped`, triggers, path filters, and bypasses.
- [ ] Check incomplete/errored scanners do not yield false greens.
- [ ] Revert canary and rerun clean control.
- [ ] Archive auditable logs, artifacts, jobs, commits, and policy snapshots.
- [ ] State limitations: canary does not prove other rules.
- [ ] Never allow canaries or test-policy edits into release artifacts.

## 22. Summary

1. **A quality gate is not proven merely by installed plugins or green dashboards.** It must catch a controlled violation and **block progression per policy**.
2. A full gate test traces **input → detector → finding → threshold → build exit → CI job → required status/merge**.
3. Use **small, harmless, syntactically valid violations** like `AvoidStarImport` to avoid compiler-error confusion or production risk.
4. Always run **clean controls before and after**, not only failure runs; also verify failures happened **for the intended rule**.
5. Enabled rules outside scope, below severity thresholds, masked by suppressions/baselines, or unbound to lifecycles all create **false greens**.
6. A failing CI job **does not stop merges** unless the check is required; triggers, job names, skipped/neutral states, and bypass roles are part of policy.
7. **Incomplete analysis differs from zero findings.** Pipelines must handle timeouts, missing dependencies, and scanner errors under explicit policies.
8. **One canary does not prove all analyzers or vulnerabilities are covered.** Critical security rules/gates need separate safe-environment probes.
9. Reports need **revisions, rules/configs/versions, paths, commands, exit statuses, CI jobs, branch policies, and post-revert results** for independent verification.
10. Whenever plugins, JDKs, rules, thresholds, baselines, workflows, or branch protections change, **retest the gate** rather than assuming prior protections remain active.

Official references:

- [Maven Checkstyle Plugin — check goal](https://maven.apache.org/plugins/maven-checkstyle-plugin/check-mojo.html).
- [Checkstyle — AvoidStarImport](https://checkstyle.org/checks/imports/avoidstarimport.html).
- [GitHub Docs — About protected branches and required status checks](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).

**Practical takeaway:** the question is not “is CI green?”, but **“When I introduce a violation matching the right rule, scope, and blocking threshold, does the system detect it, fail, and genuinely block merging—and then return to normal once the violation is removed?”**. Answering with concrete logs and test-PR evidence proves the quality gate truly protects Java development.
