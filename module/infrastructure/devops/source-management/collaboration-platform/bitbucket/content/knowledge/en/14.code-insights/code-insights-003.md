# Reading Test, Coverage, and Quality Analysis Results in Bitbucket Code Insights

When opening a pull request (PR) on **Bitbucket Cloud**, you may see a passing build that still has test failures, low coverage, or security warnings from code analysis tools. To decide whether a change is ready for code review and merge, readers need to know **where the results came from, which commit they were calculated for, what the metrics mean, and what else must be checked**.

**Code Insights** is the capability to surface **reports, annotations, and metrics** within Bitbucket Cloud's commit/PR context. Testing, coverage, static analysis, and security scanning tools can send data there through integrated apps or the REST API. Bitbucket Pipelines also has its own test reporting and build status views. **These three display surfaces can complement each other but should not be conflated.**

This lesson belongs to the **Code Insights** chapter of the **COLLABORATION_BITBUCKET** module. Test and quality results support team collaboration across workspaces, Git repositories, branches, PRs, code review, merge checks, Pipelines, runners, webhooks, and release activities. The lesson focuses on **reading, cross-referencing, and making evidence-based decisions**, not on deploying a specific analysis system to production.

> **Scope:** Bitbucket **Cloud**, not equivalent by default to Bitbucket Data Center. Tab layouts, evolving Tests features, service plans, and integrations may vary by workspace. All repository names, results, and metrics are **illustrative data**, not a real CI run.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Code Insights report**, **annotation**, **metric**, **Pipelines build status**, and **Pipelines Tests**.
2. Locate and read reports on a PR or pipeline, identifying the **commit SHA** and the reporting tool.
3. Interpret test results: pass/fail/skip counts, stack traces, execution duration, and the limitations of those numbers.
4. Interpret **line coverage**, **branch coverage**, coverage changes, and measurement scope before applying quality thresholds.
5. Read quality/security analysis findings by **issue type, severity, location, evidence, and resolution state**.
6. Distinguish **report `PASSED`/`FAILED`/`PENDING`** from **build success/failure** and from **merge checks**.
7. Handle missing reports, stale data, hidden annotations, or seemingly contradictory metrics.
8. Reach an evidence-based review conclusion without treating a single percentage or color icon as the sole proof of quality.

## 2. Where Does Code Insights Sit in the Pull Request Workflow?

Code Insights provides a **presentation layer for results** from analysis tools; simply opening a PR does not generate coverage or security scan results on its own. For reports to appear, the repository needs a tool/integration that generates the data and sends it to Bitbucket in a supported way.

```mermaid
flowchart TD
    A["Developer pushes commit to source branch"] --> B["Bitbucket Pipelines / External CI"]
    B --> C["Run tests and export results"]
    B --> D["Measure coverage"]
    B --> E["Static analysis / dependency / security scan"]
    C --> F["Pipelines Tests / build logs"]
    C --> G["Integration sends Code Insights report"]
    D --> G
    E --> G
    G --> H["Reports, metrics, annotations per commit"]
    H --> I["Reviewer reads in pull request"]
    F --> I
    I --> J["Review + check merge policy"]
```

| Source/Concept | What Question Does It Answer? | What It Does **Not** Prove on Its Own |
| --- | --- | --- |
| **Build status / Pipeline result** | Did the CI job/step succeed, fail, or is it still running? | Does not guarantee all tests ran; scripts might ignore errors or run only a subset of tests. |
| **Pipelines Tests** | Which tests ran, which failed, and what are the errors/stack traces when valid XML is provided? | Does not automatically create Code Insights reports on every commit. |
| **Code Insights report** | What summary outcome did the tool report for a commit? | Does not prove the report contents are accurate or that the tool scanned all code. |
| **Code Insights metric** | Measured values such as coverage %, finding count, or test duration. | Meaningless without knowing the denominator definition, scope, and threshold. |
| **Code Insights annotation** | Which file/line has a specific finding, or what general issue was flagged? | Not equivalent to human-confirmed code review comments/tasks. |
| **Merge checks** | Which conditions are suggested or required before merging? | Does not by default use all Code Insights reports as blocking conditions. |

### Distinguishing "Having Data" from "Having Sufficient Data"

A PR may have a **Coverage: 85%** report while missing a security scan report, or have a green build without publishing JUnit XML. Therefore, before considering checks "passed," identify **which checks are required for this type of change** and **which data was actually published**.

## 3. Three Components of Code Insights

### 3.1. Report — Summary of Results Attached to a Commit

A **report** can include:

- **Title and reporter:** e.g., `Unit tests`, `Coverage`, `Static analysis`, tool/vendor name.
- **Report type:** per the REST API, `TEST`, `COVERAGE`, `BUG`, or `SECURITY`.
- **Result:** `PASSED`, `FAILED`, or `PENDING` if supplied by the source.
- **Details and link:** short summary and link to the external tool's detailed report.
- **Data/metrics:** named values with specific types, such as percentage, number, or duration.
- **Update timestamp and associated commit:** determines whether the results still reflect the latest code.

A report is linked to **a single commit**; a PR can receive additional commits over time, so it is critical to check whether the result reflects **the source branch's HEAD commit** or an older commit.

### 3.2. Metric — Numbers That Must Be Interpreted

Examples of values that may be sent with a report:

| Example Metric | Type in Reports API | Proper Reading |
| --- | --- | --- |
| `Line coverage` = 82.5 | `PERCENTAGE` | 82.5% of lines counted as covered within the scope measured by the tool. |
| `Tests passed` = 218 | `NUMBER` | 218 test cases recorded as passing in this report. |
| `Tests failed` = 2 | `NUMBER` | Two tests reported failures; check names and error details. |
| `Duration` = 43000 | `DURATION` | 43,000 milliseconds, i.e., about 43 seconds; not 43,000 seconds. |
| `Quality gate` = false | `BOOLEAN` | Result of a tool-defined condition is "No"; does not explain the cause by itself. |
| `Open findings` = 5 | `NUMBER` | Finding count per tool scope/filters; check whether baselines and exclusions apply. |

In the Reports API, a `PERCENTAGE` metric accepts values from **0 to 100**, such as `82.5`, **not `0.825`**. A value without units is easily misunderstood; favor reports that clearly state type, unit, and scope.

### 3.3. Annotation — Specific Finding to Investigate

An **annotation** is a finding attached to a report; it can point to a **file path and line of code**, though this is optional. Example:

```text
Report: Static analysis
Annotation type: BUG
Severity: HIGH
Path: src/orders/total.ts
Line: 42
Summary: Possible null dereference
Result: FAILED
```

Annotation types in the API include `VULNERABILITY`, `CODE_SMELL`, and `BUG`; severity levels include `CRITICAL`, `HIGH`, `MEDIUM`, and `LOW`. Annotation statuses can be `PASSED`, `FAILED`, `IGNORED`, or `SKIPPED`. Depending on the provider, some fields may be omitted, or their interpretation is determined by the source tool.

**Important:** A "HIGH" annotation reflects the classification sent by the tool; it is a **signal to review**, not proof of a definitely exploitable bug. Annotations can have false positives or appear on old code; reviewers must check the context.

## 4. Finding and Opening Reports on Bitbucket Cloud

### 4.1. From a Pull Request

1. Open workspace → repository → **Pull requests**, and select the right PR.
2. Verify **source branch**, **destination branch**, and the latest commit on the source.
3. Find **Reports** in the PR's left navigation bar, or check the report card/summary in the right sidebar depending on layout.
4. Open each report to read **reporter, result, metrics, details, links**, and the associated timestamp/commit.
5. Switch to **Files changed / diff** to inspect annotations placed on files/lines, if any.
6. If a report links to an external tool, open the link only if it is a trusted internal provider and you have permission; cross-check the run scope as well.

When a report exists, supported annotations can appear **on individual lines or files in the diff**. To see the consolidated list, click the report card in the sidebar. If annotations do not appear in the diff, check display filters/settings (e.g., **Settings → Show → Annotations**), hidden state, and whether the path/line still exists in the current diff.

### 4.2. From Bitbucket Pipelines

1. Open the repository's **Pipelines** and select the run corresponding to the PR/commit.
2. Inspect each step, logs, execution duration, and success/failed/stopped state.
3. If the run has Code Insights reports, click the **`# reports`** link in the pipeline details UI when displayed.
4. If the repository has the **Tests** feature enabled and outputs test results in a supported format, check the test results/Tests section to read test failures and run history within supported feature boundaries.

**Do not confuse:** The failed-test list in Pipelines and Code Insights reports are **two separate display paths**. Atlassian explicitly notes that Pipelines auto-detecting JUnit/Surefire test results **does not automatically convert every test summary into a commit-attached Code Insights report**. Publishing such a report requires an integration or the Reports API.

### 4.3. When the Reports Section Is Missing

Seeing no Reports **does not mean "no errors."** The repository might not have configured a pipe/integration, the pipeline might not publish reports, the job might not have run, data might not be tied to the viewed commit, your account might lack permission to view external reports, or updates might be delayed. First inspect the reporting configuration and the Pipeline for that exact commit.

## 5. Reading Test Results: What to Check Beyond Green/Red?

Suppose the PR report states:

```text
Test summary — commit f2a90bc (illustrative)
Total:    223
Passed:   218
Failed:     2
Skipped:    3
Duration:  43 s
Report:  FAILED
```

### Steps to Read the Results

1. **Confirm the commit:** Is `f2a90bc` the latest PR source HEAD?
2. **Read totals and result breakdown:** 218 passed, 2 failed, 3 skipped. Never call this "223 tests passed" when only 218 passed.
3. **Open the failed tests list:** suite/test name, assertion, stack trace, inputs, and environment.
4. **Inspect skipped tests:** were they skipped intentionally, due to missing environment, or quarantined? Skipped critical tests can erode confidence.
5. **Check the test job:** did the test step actually run, and does it count toward the build status?
6. **Check reruns:** a failure occurring once might be **flaky**, yet must not be dismissed without evidence.

Do not take `218 / 223 = 97.76%` and conclude "97.76% tests passed, so it is safe to merge." **Test pass rate** depends on total test count and how skipped cases are counted; it does not measure business-case coverage. Even a single failing test related to payments or authorization is clear reason to halt merging.

### Common Causes of Test Failures

| Symptom | Possibility | How to Check |
| --- | --- | --- |
| Wrong assertion on deterministic data | Code logic, test expectation, or API contract changed. | Read diff and assertion, re-run the isolated case, compare against requirements. |
| Intermittent test timeout | Race condition, slow dependency, under-resourced environment. | Inspect duration and multi-run history; do not ignore automatically. |
| "Connection refused" test error | Backing DB/service not running or CI configuration error. | Check service containers, endpoints, and secret-redacted logs. |
| Tests missing from report | JUnit XML not generated, wrong path, or not collected. | Check result file format and location in Pipeline configuration. |
| Pipeline green despite test failures in console | Script swallowed exit code, ran tests ignoring errors, or non-blocking step. | Read pipeline YAML and actual commands; fix exit status reporting. |
| Flaky test quarantined | Test framework excluded it per quarantine rules. | Record the untested risk and open a task to fix the flaky test. |

### JUnit XML and the Tests View in Pipelines

Bitbucket Pipelines can detect **JUnit/Maven Surefire XML** reports from supported locations. An example using **pytest**:

```bash
# Only applies when the project has pytest installed and CI can write result files
pytest --junitxml=test-results/junit.xml
```

This command generates an XML file in test-report format; whether Bitbucket detects it depends on **path, Pipeline configuration, and the Tests feature** in the workspace. According to current Atlassian documentation, **Tests** is a beta feature on eligible Pipelines plans and can offer test history, flaky test detection, and quarantine views. Do not assume every repository has all of these controls.

To display a test summary **in a PR's Code Insights report**, an integration step publishing the corresponding report is required, not just generating a JUnit XML file. <https://support.atlassian.com/bitbucket-cloud/kb/convert-bitbucket-pipeline-test-reports-into-pull-requests-code-insight-reports/>

## 6. Reading Code Coverage Correctly

**Coverage** measures how much code the tool recorded as executed while running the test suite; it **does not directly measure** behavioral correctness. An executed branch can still lack assertions or fail to verify outputs.

### Distinguishing Coverage Types

| Metric | General Meaning | What to Watch Out For |
| --- | --- | --- |
| **Line coverage** | Proportion of executable lines executed within the measured scope. | Does not tell you whether all input values or conditions were verified. |
| **Branch coverage** | Extent to which conditional decision branches were executed. | Often lower than line coverage; branch definitions vary by tool/language. |
| **Function / method coverage** | Proportion of functions/methods invoked at least once. | Calling a function does not ensure every case in that function was tested. |
| **Overall coverage** | Ratio measured across all code included in the report by the tool. | Affected by excluded files, generated code, and module scope. |
| **Changed-code / diff coverage** | Extent to which modified lines are tested, if supported by the tool. | Verify the report actually measures changed lines; do not infer it from overall coverage. |

### Line Coverage Calculation Example

Suppose the tool records **820 executable lines**, of which **664 lines** were executed:

\[
\text{Line coverage}=\frac{664}{820}\times100\%\approx80{,}98\%.
\]

For a PR adding 20 executable lines where tests execute only 8 lines:

\[
\text{Changed-line coverage}=\frac{8}{20}\times100\%=40\%.
\]

Both **80.98% overall** and **40% on changed lines** can be true simultaneously without contradiction. They have **different denominators**. A Code Insights report may display one or more of these metrics depending on the publisher; Bitbucket does not derive changed-line coverage from an overall metric.

### Six Questions to Ask Before Relying on a Coverage Number

1. **Which tool produced the number?** JaCoCo, Istanbul/nyc, coverage.py, gcov, SonarCloud, or another tool?
2. **Which commit was measured?** The PR's latest commit or an earlier build before bug fixes?
3. **What is the scope?** Entire monorepo, one package, one module, or changed code?
4. **What is the denominator?** Line, branch, or function; which files are included/excluded?
5. **Which test suite ran?** Unit, integration, E2E; were any tests skipped/quarantined?
6. **What is the team's threshold?** Overall threshold, changed-code threshold, or mandatory tests for critical paths?

### Comparing Against a Baseline

Suppose a report shows `Overall coverage = 81%`, while the base branch previously had `84%`. The difference is **-3 percentage points**, not "3% fewer tests." The actual impact depends on lines added, code removed, exclusion rules, and which test suite ran. A PR deleting a large block of untested code can increase coverage without adding any new tests.

**Recommended reading approach:** treat coverage as **an indicator for asking questions**. For changes to authentication, authorization, payment processing, or data handling, requesting tests that verify high-risk edge cases can be far more valuable than hitting a neat percentage target.

## 7. Reading Quality and Security Analysis Results

Code Insights sources can include **static analysis**, linters, dependency scanners, secret scanners, SAST, license checks, or internal rules. A report in `FAILED` state may be due to the tool applying its own quality gate—always read **`details`** and the **link to the origin** before drawing conclusions.

### Elements to Inspect in a Finding

| Attribute | What to Verify |
| --- | --- |
| **Rule / finding type** | Is this a bug, code smell, vulnerability, dependency advisory, or internal policy violation? |
| **Severity** | Critical/High/Medium/Low per vendor; does it fit the environment and exploitability? |
| **Path and line** | Which file/line is flagged, and is it in newly modified code? |
| **Summary / details** | Does the tool describe concrete behavior and evidence, or only a generic label? |
| **Result / status** | Failed, ignored, skipped, or accepted? Is there a documented rationale and approver? |
| **Baseline / new issues** | New finding from this PR or pre-existing technical debt? |
| **Scan provenance** | Rule set, scanner version, vulnerability database, and run timestamp. |
| **Expected action** | Fix code, add tests, verify false positive, or open a tracked issue per policy? |

### Example: BUG Annotation on a Line

```text
Static analysis — FAILED
Type:     BUG
Severity: HIGH
File:     src/orders/total.ts
Line:     42
Summary:  Possible null dereference
```

Reviewer workflow:

1. Open the relevant code block and determine which input could be `null`.
2. Check validation/contracts from callers to see whether the error branch is reachable.
3. If the risk is real, comment on the PR requesting a fix and a reproduction test.
4. If it is a false positive, document the **evidence, rule, and rationale** per policy; never delete the report or disable the scanner just to "turn green."
5. After the fix commit, verify the scanner re-ran on the **new HEAD** and the finding is cleared.

For severe security vulnerabilities, never expose secrets, sensitive payloads, or exploit-amplifying details on broadly visible PRs. Move discussion to an organization-approved security channel when needed.

### "Code Smell" Does Not Mean Production Bug

A suggestion to reduce complexity or rename a variable can improve maintainability, yet its priority differs from **an authorization bug permitting unauthorized access**. Teams should separate **blocking** from **non-blocking** findings via clear policy instead of weighting every annotation equally.

## 8. End-to-End Scenario: PR Has 81% Coverage Yet Is Not Ready to Merge

**Hypothetical context:** PR `#86` updates order validation in `acme-dev/orders-api`, source `feature/validate-order`, destination `main`. Source HEAD is `f2a90bc`. Latest observed results:

| Source | Illustrative Result | Interpretation |
| --- | --- | --- |
| Pipelines Build & Test | **FAILED** | Unit test step has two failing tests. |
| Pipelines Tests | 218 passed, 2 failed, 3 skipped | Must inspect the two failed tests; the 3 skipped tests also require explanation. |
| Code Insights — Coverage | Overall line coverage **81%**, changed-line coverage **40%** | Aggregate metric looks acceptable, but new lines are insufficiently tested. |
| Code Insights — Static analysis | **FAILED**, 1 BUG/HIGH annotation | Tool warns of null dereference risk at `src/orders/total.ts:42`. |
| Code review | 1 approval, 1 unresolved task | Review workflow is incomplete per team process. |

### Reviewer Decision Path

1. **Is the data current?** Match hash `f2a90bc` on the PR against the pipeline and report commits. If hashes differ, do not draw conclusions from stale reports.
2. **Which tests failed?** If related to `quantity <= 0` or `null`, focus on the change's core risk; if an infrastructure error, resolve/re-run and gather evidence.
3. **What does 40% changed-line coverage mean?** Inspect which new lines did not execute and which test cases are missing; do not use 81% overall to excuse it.
4. **Is BUG/HIGH real?** Check the code, inputs, and tests; request a fix or evidenced false-positive determination.
5. **Is the PR ready?** While build, quality gate, tasks, and approvals remain unmet, the reviewer should request changes; merge-authorized users must also follow policy.
6. **After fixes:** the author pushes new commit `a7c42ee`; the reviewer re-checks **Pipelines and Reports for `a7c42ee`**, rather than reusing reports from `f2a90bc`.

A clear PR comment:

> On commit `f2a90bc`, two order unit tests are failing, changed-line coverage per the Coverage tool is 40%, and static analysis flags a BUG/HIGH at `total.ts:42`. Please fix the two tests, check the `null` case, add tests for error branches, and push updated results on a new commit. I will re-review once the corresponding reports are available.

This is a **conclusion anchored to specific evidence and commit**, without blaming the author or relying on a single isolated metric to decide.

## 9. Reading a Report via the REST API to Understand Displayed Data

Bitbucket Cloud stores Code Insights reports at REST API paths scoped by **repository and commit**:

```text
GET /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports
GET /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}
GET /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}/annotations
```

These endpoints illustrate how authorized accounts query reporting data. Calling the API is not required to complete UI report-reading exercises. If using an API token, use only a token with the **minimum scopes needed for the operation and repository permissions**, stored in a credential/secret manager; never paste tokens into URLs, READMEs, PRs, or logs.

### Illustrative Report Example

```json
{
  "title": "Coverage report",
  "report_type": "COVERAGE",
  "reporter": "Example CI integration",
  "result": "FAILED",
  "details": "Changed-line coverage is below the team's threshold.",
  "data": [
    {
      "title": "Overall line coverage",
      "type": "PERCENTAGE",
      "value": 81.0
    },
    {
      "title": "Changed-line coverage",
      "type": "PERCENTAGE",
      "value": 40.0
    },
    {
      "title": "Quality gate passed?",
      "type": "BOOLEAN",
      "value": false
    }
  ]
}
```

**How to read it:** The report is generated by **Example CI integration**, type `COVERAGE`, marked `FAILED` by the tool because the **team-configured** changed-line coverage threshold was not met. The two percentage metrics have different scopes. Bitbucket merely **displays the data supplied by the tool**; it does not decide whether `40%` passes.

### Illustrative Annotation Attached to a Static Analysis Report

```json
{
  "annotation_type": "BUG",
  "result": "FAILED",
  "severity": "HIGH",
  "path": "src/orders/total.ts",
  "line": 42,
  "summary": "Possible null dereference",
  "details": "The input may be null on this path."
}
```

An annotation can target a file/line or be a general finding. It does not automatically create a PR comment, reviewer task, or Jira issue. To track remediation, reviewers open a task/issue through the team's workflow.

Per Reports API documentation, `report_type` supports `SECURITY`, `COVERAGE`, `TEST`, `BUG`; report `result` can be `PASSED`, `FAILED`, or `PENDING`. Metrics in `data` have an element limit; annotations have separate limits. The JSON examples above illustrate **report content**, not files on your machine or instructions to call the API.

## 10. How Are Reports Generated and Why Might They Be Absent?

Typical integration model:

```text
1. Git push commit X to Bitbucket
2. Pipeline / CI receives commit X
3. Test runner produces JUnit XML and returns appropriate exit code
4. Coverage tool calculates % and exports a separate report
5. Static analyzer generates findings/rule violations
6. Integration/pipe submits reports + annotations for commit X
7. Reviewer sees Code Insights for commit X in the PR
```

Example command for **generating local output** in a Python project using pytest and pytest-cov:

```bash
# Illustrative example: do not run if project does not use pytest / pytest-cov
pytest --junitxml=test-results/junit.xml \
  --cov=src --cov-report=xml:coverage.xml --cov-report=term
```

This command **does not automatically send** `coverage.xml` to Bitbucket Code Insights. CI requires a collection mechanism and a separate **report/annotation publishing integration**, such as a supported pipe or an app using the Reports API. If a report does not appear, distinguish **data generation failures** from **data submission failures**.

### Integration Troubleshooting Checklist (No Admin Rights Required to Read)

1. Did the pipeline run on the right **commit** and right PR branch?
2. Did the test runner produce valid output files and exit with the right code?
3. Did the coverage tool generate its report after tests completed?
4. Did the integration publish reports and annotations to the **right workspace/repo/commit**?
5. Are there `401`, `403`, `404`, `400` API errors or timeouts in the logs?
6. Does the viewer have repository Read permission and, if needed, access to external report pages?
7. Is the report the latest result or left over from a previous build?

Code Insights integrations can use the REST API externally or Atlassian-supported mechanisms inside Pipelines. **Never** extract personal credentials into shared scripts; use organization-approved authentication/secret mechanisms.

## 11. Relationship with Approvals and Merge Checks

**A `PASSED` Code Insights report does not mean a PR is Approved or permitted to merge.** Conversely, a `FAILED` report does not automatically prove Bitbucket will lock the Merge button if the repository lacks appropriate enforcement controls.

Control layers to distinguish:

| Control Layer | Question | Example |
| --- | --- | --- |
| **Branch permissions** | Who can push directly or merge PRs into the target branch? | Only `release-managers` can merge into `main`. |
| **Review / approvals** | Have reviewers read and approved the change? | Two valid approvals. |
| **PR tasks / changes requested** | Are there unresolved mandatory fix requests? | One open task regarding the `null` check. |
| **Build-status merge checks** | Are there enough successful builds and no blocking builds per policy? | Unit test pipeline must pass. |
| **Code Insights reports** | What results did analysis tools send? | Coverage 81%, 1 BUG/HIGH. |
| **Custom quality gate / merge check** | Has the organization wired tool outcomes into a merge-blocking condition? | Internal policy requires zero new High vulnerabilities. |

Do not infer that **every `FAILED` Code Insights report is a mandatory merge check**. Standard merge checks in Bitbucket Cloud can evaluate build statuses, approvals, tasks, etc. An organization wishing to block merges on coverage thresholds or finding types must verify the **integration, custom merge check capability, and appropriate service plan**.

According to Atlassian documentation, some merge checks on plans without enforcement capabilities may only **display warnings**; strictly blocking merges with unmet merge checks depends on plan/configuration such as **Premium**. Reviewers and release managers must verify the actual policy rather than saying "we set a threshold so it definitely cannot be merged."

### Safe Decision Guidelines

- **Red build or critical test failures:** require investigation and verification on a new commit.
- **Low coverage:** understand scope, changed-code coverage, and missing tests before concluding.
- **High/Critical vulnerabilities:** verify validity, impact, and escalate through the appropriate channel.
- **Missing or stale report:** missing evidence; never assume pass.
- **All reports passing:** still review the diff, business requirements, permissions, tasks, approvals, and merge checks.

## 12. Troubleshooting Common Report-Reading Errors

| Symptom | Common Cause | How to Diagnose |
| --- | --- | --- |
| PR has no **Reports** | Code Insights integration/pipe not configured; no report for viewed commit. | Check CI config, publish step, and integration logs. |
| Build green, but Code Insights lacks a test report | JUnit XML is only shown in Pipelines Tests; not converted to Code Insights. | Distinguish the two features and check the report upload step. |
| Coverage report exists, but percentage is missing | Tool sent report missing metric/wrong format. | Check source details and `PERCENTAGE` data in report/API. |
| High overall coverage, low changed-code coverage | Different denominators, or tests only cover old code. | Compare overall vs. changed-line scope, excluded files, and baseline. |
| Annotation not visible directly in diff | Viewer hid annotations, path/line mismatch with diff, comments filtered. | Open Reports, check Show/Annotations setting, and source paths. |
| Report still reflects old commit after new push | Publisher attached report to old commit; CI has not run or published for HEAD. | Match PR source SHA against commit in CI/API report. |
| Scanner flags High, yet code handles exceptions | Possible false positive, rule lacks context, or another call path exists. | Read source, data flow, tests; record evidence if accepting an exception. |
| Test summary missing some tests | JUnit XML generated in wrong path/incomplete, step skipped, tests skipped/quarantined. | Inspect test runner, logs, XML files, and Paths config. |
| External tool shows pass, Bitbucket shows FAILED | Report on different commit, different quality gate, or sync incomplete. | Compare SHA, timestamp, rule profile, and publisher logs. |
| User cannot open external report link | External tool has separate permissions or stale link. | Request role-appropriate access; never copy code/secrets elsewhere just to "view it." |

### Quick Triage Sequence

1. **Right repository and PR?** Check workspace/repository, source/destination.
2. **Right commit?** Record HEAD SHA, pipeline SHA, and report SHA.
3. **Right tool?** Pipelines Tests differ from Code Insights reports.
4. **Output generated?** Test XML/coverage/static findings.
5. **Publish step executed?** Inspect report/annotation creation logs.
6. **Right permissions and format?** Check scopes, paths, and metric formats.
7. **Does it need a rerun?** After code edits, inspect results for the new HEAD.

## 13. Reviewer Acceptance Checklist

- [ ] I am viewing the **right repository, PR, source branch, and destination branch**.
- [ ] I have recorded the source HEAD SHA and verified reports/Pipelines match that SHA.
- [ ] Mandatory checks for this type of change actually ran, not just an arbitrary build.
- [ ] All test failures are understood; important skipped/quarantined tests are explained.
- [ ] Coverage is interpreted with the right metric type and denominator; where available, compared against changed-code coverage and baseline.
- [ ] Every serious BUG/VULNERABILITY has been inspected in code, not decided solely by High/Low labels.
- [ ] False positives/exemptions have documented rationale, scope, and an appropriate approver.
- [ ] Missing or stale reports are not mistaken for passes.
- [ ] PR comments/tasks and review requests are resolved independently of tool findings.
- [ ] Pipelines status, approvers, branch permissions, and **actually enforced merge checks** have been verified.
- [ ] No tokens, credentials, customer data, or sensitive logs appear in reports or shared screenshots.
- [ ] The review decision clearly states **evidence, commit, remaining risk, and next actions**.

## 14. Practice Exercise

**Hypothetical context:** You are reviewing PR `#86` in Bitbucket Cloud. The PR modifies validation for the order service. The only available data is as follows (all simulated figures):

```text
PR source HEAD: a7c42ee
Pipeline for commit f2a90bc: PASSED, 220 tests passed, 0 failed
Coverage report for commit f2a90bc: 87% overall

Pipeline for commit a7c42ee: FAILED
Tests for a7c42ee: 218 passed, 2 failed, 3 skipped
Code Insights coverage for a7c42ee:
  overall line coverage = 81%
  changed-line coverage = 40%
Static analysis for a7c42ee:
  1 BUG/HIGH at src/orders/total.ts:42
PR review: 1 approval, 1 unresolved task
```

### Part A — Read and Classify Results

1. Which commit is the **current** source of evidence for the PR? Why not use the passing result from the older commit?
2. In the test results, what are the **passed**, **failed**, and **skipped** counts? Can you conclude "all tests passed"?
3. Do 81% and 40% coverage contradict each other? Clearly state the two potentially different denominators.
4. How should BUG/HIGH be handled before agreeing to merge?
5. How do 1 approval and 1 unresolved task relate to Code Insights reports?

### Part B — Write Review Feedback

Write a 5–8 sentence comment covering: the SHA under review; the two failing tests; overall and changed-line coverage; annotation location; request for the author to push a fix/test commit; and conditions for re-review. Do not blame the author simply because a tool reported `FAILED`.

### Part C — Diagnose Disappearing Data

After the author pushes a new commit `c9e01bd`, the PR no longer displays a coverage report. Propose at least **three testable hypotheses**: CI has not run yet, integration has not published for the new SHA, report attached to old commit, coverage generation failed, credential/reporting error, or display permissions. Never write "coverage = 0%" when in reality there is simply **no report yet**.

### Self-Check Questions

1. What category do `TEST`, `COVERAGE`, `BUG`, and `SECURITY` represent in the Reports API?
2. Is `result: PASSED` on a report equivalent to a reviewer approval?
3. Why should test results still be read even when the build is green?
4. Does high coverage prove there are no business logic or security bugs?
5. What information must be compared if an old report still shows up after a push?
6. How does a tool annotation differ from a PR task created by a reviewer?
7. Roughly how many seconds is `DURATION: 43000` in the Reports API?
8. Does the absence of Code Insights reports mean "quality analysis passed"?

**Hints:** (1) Report types; (2) no; (3) a build might run only a subset of tests or mask failures; (4) no; (5) HEAD SHA, build/report SHA, and update timestamp; (6) an annotation is an automated finding, whereas a task is a tracked review action item; (7) 43 seconds; (8) no—first confirm integration setup and published output.

## 15. Official References

- [Atlassian — Code insights](https://support.atlassian.com/bitbucket-cloud/docs/code-insights/): reports, annotations, display in PR/diff/Pipelines, and how to submit results.
- [Atlassian Developer — Bitbucket Cloud Reports REST API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-reports/): report types, results, metrics, annotations, and per-commit APIs.
- [Atlassian — Get started with tests in Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/test-reporting-in-pipelines/): JUnit XML, failed test lists, and support requirements for Tests in Pipelines.
- [Atlassian — Convert pipeline test reports into Code Insights reports](https://support.atlassian.com/bitbucket-cloud/kb/convert-bitbucket-pipeline-test-reports-into-pull-requests-code-insight-reports/): distinguishing automatic test results from publishing commit/PR reports.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): build checks, approvals, tasks, and enforcement conditions.
- [Atlassian — Set up and use custom merge checks](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-custom-merge-checks/): integrating custom checks into the merge workflow where supported.

## Summary

To read **Code Insights** effectively, start from the **right commit** and inspect each tool's report: **which tests ran and where they failed, which lines coverage measured, what risks annotations point out, and whether quality meets defined thresholds**. Cross-check with Bitbucket Pipelines Tests, CI logs, and the diff to avoid mistaking unpublished data for a passing result. Finally, combine analytical evidence with **code review, approvals, tasks, branch permissions, and merge checks**; a good number or green icon never replaces understanding the change and verifying risks prior to release.
