# The Role of Code Insights in Code Review Decisions on Bitbucket Cloud

> **Chapter:** Code Insights  
> **Module:** `COLLABORATION_BITBUCKET` — learn collaborative development on Bitbucket through workspaces, Git repositories, permissions, branches, pull requests (PRs), code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security.  
> **Scope:** **Bitbucket Cloud**. This lesson focuses on how reviewers use **Code Insights** to evaluate code changes and decide to **approve, request changes, or investigate further**, rather than treating automated reports as a replacement for human review decisions. Repository names, metrics, and analysis results in the examples are all hypothetical.

A pull request modifies payment calculation logic, passes unit tests, and the author claims they "only changed three lines." Upon opening the PR, the reviewer sees a security scan report showing a **HIGH**-severity finding in the modified file and a coverage report indicating that the new error-handling branches have not been tested. Looking only at the commit diff or a green build status can cause a reviewer to miss risks. Conversely, immediately treating every automated warning as a confirmed bug can cause the team to block valid changes due to false positives.

**Code Insights** is designed to bring **structured technical analysis results** close to the diff and pull request discussion: quality reports, test results, coverage, security findings, artifact information, and file/line-level annotations. Its greatest value is providing **verifiable, actionable evidence** that helps reviewers make better-informed decisions.

## 1. Learning Objectives

After studying this lesson, you will be able to:

1. Explain how Code Insights supports a team's **code review** process, and why it is not a replacement for human reviewers.
2. Distinguish between **report**, **annotation**, **metric**, **build status**, and **merge check** in Bitbucket Cloud.
3. Identify the source, commit SHA, `PASSED`/`FAILED`/`PENDING` result, and reliability of a report.
4. View reports and annotations in the **pull request**, **diff view**, and **Pipelines** page.
5. Evaluate security scanning, static analysis, test, and coverage results by risk level, scope of change, and potential impact.
6. Distinguish **advisory** analysis data from **merge-blocking enforcement** policies implemented through separate mechanisms.
7. Provide evidence-based review feedback; handle false positives, stale findings, missing results, or reports attached to the wrong commit.
8. Describe how Code Insights integrates with Bitbucket Pipelines, external tools, and the Reports REST API.
9. Complete a decision checklist (**Approve / Request changes / Wait for more evidence**) for a sample PR.

**Prerequisites:** A Bitbucket Cloud account with permission to view a repository and at least one PR or pipeline. For Code Insights reports to appear, a **pipe/integration** or service must generate reports via the API. A newly created repository without a configured integration may have no reports to view; the absence of reports must be verified rather than assumed to mean all checks passed.

## 2. Where Does Code Insights Fit in the PR Lifecycle?

A standard code review workflow consists of multiple layers of evidence:

```text
Developer creates commit on feature branch
                   │
                   ▼
       Push commit to Bitbucket
                   │
                   ├────────► Bitbucket Pipelines / External CI
                   │                    │
                   │             Run tests, lint, scanner
                   │                    │
                   │            ┌───────┴────────────┐
                   │            ▼                    ▼
                   │       Build status         Code Insights
                   │       Success/Fail       Reports/Annotations
                   │            │                    │
                   └────────────┴────────────────────┘
                                     │
                                     ▼
                         PR: diff + review + checks
                                     │
                                     ▼
                         Reviewer reads evidence
                                     │
                 ┌───────────────────┼───────────────────┐
                 ▼                   ▼                   ▼
              Approve          Request changes     Investigate further
                                     │
                                     ▼
                          Code/CI fixed and re-run
                                     │
                                     ▼
                         Merge per permissions and policy
```

**Code Insights sits in the "reading evidence" stage, not the "automatically deciding to merge" stage.** Analysis tools provide signals for humans to evaluate; branch permissions and merge checks determine who is allowed to merge and which technical conditions are enforced.

### 2.1. Value for Each Role

| Role | Question to Answer | How Code Insights Helps |
| --- | --- | --- |
| **PR author** | What needs to be fixed before requesting review? | Sees findings, file paths, severity levels, and metrics that need improvement |
| **Reviewer** | Is the change safe, adequately tested, and maintaining quality? | Reads the summary report and cross-references annotations against the diff |
| **Maintainer** | Should the remaining risk be accepted? | Compares impact, existing vs. new findings, risk, and remediation evidence |
| **Security reviewer** | Are there new vulnerabilities or exposed secrets? | Uses scanner alerts as leads for deeper investigation |
| **QA** | Is there sufficient test evidence for error paths and regressions? | Compares test results, coverage, and links to test runs |
| **Release manager** | Is there enough evidence to proceed with the release process? | Checks consistency across reports, build statuses, and current policies |

Depending on the scanner, a report may only contain a summary and a link to the provider's detail page. Reviewers need to know **who generated the result, with which tool version, and based on which commit**.

## 3. Three Core Objects: Report, Annotation, and Metric

### 3.1. Report — Summary Report for a Commit

A **Code Insights report** is an analysis result attached to **a specific Git commit**. It can contain a title, details, report type, reporter, result status, source link, and metrics.

Hypothetical example:

```text
Repository: commerce-team/payment-api
Commit SHA: abcdef1234...
Reporter: SecurityScanner-CI
Report: Dependency vulnerability scan
Type: SECURITY
Result: FAILED
Details: Found one HIGH-severity finding in the changed dependency
Link: https://security.example.test/runs/271
```

**Key point:** A report is not a generic comment across all commits or a permanent status label on a PR. Results are tied to a **commit**; after a developer pushes a new commit, you must check whether the analysis has run and been published for the **latest SHA**.

### 3.2. Annotation — Detailed Finding at a File or Line

An **annotation** is a finding belonging to **a report**. It can point to a file path and line number, or exist as a finding not pinned to an exact line.

Example:

```text
Report: Dependency vulnerability scan
Annotation type: VULNERABILITY
Severity: HIGH
File: src/payment/validate.ts
Line: 42
Summary: Untrusted value used without validating expected format
```

When an annotation relates to code under review, the reviewer can see it directly on the diff. This anchors the discussion to **the specific change**, instead of forcing reviewers to hunt through long logs for the failing line.

**Not every annotation appears next to a line.** The path or line number might no longer match the displayed diff, the file might not be part of the diff, or the UI might have annotations hidden. In those cases, open **Reports** to view the consolidated list and the external source.

### 3.3. Metric — Quantitative Data Supporting Assessment

Values in a report's `data` field allow tools to present quantitative or summary information:

| Data Type | Example | Proper Interpretation |
| --- | --- | --- |
| `NUMBER` | 3 vulnerabilities | Count of findings; does not by itself state severity |
| `PERCENTAGE` | 82.5 coverage | Ratio measured by the tool; scope and methodology must be known |
| `BOOLEAN` | `Safe to merge? = false` | The tool's own conclusion, **not** Bitbucket's merge permission state |
| `DURATION` | 14800 ms | Measurement/execution time; does not evaluate quality on its own |
| `TEXT` | `Policy: warning` | Supplementary information, defined by the integration |
| `LINK` | Link to detailed report | Where reviewers go to verify the finding |
| `DATE` | Scan timestamp | Used to verify data freshness |

Fields and display formats are defined by the Reports API. A metric is only trustworthy when the **measurement definition, baseline/denominator, and analyzed commit** are clear. 90% repository-wide coverage does not automatically prove that newly added code has error-branch tests.

### 3.4. How Do Reports and Annotations Relate?

```text
Commit abcdef1234
  ├── Report: security/dependency-scan  [FAILED]
  │     ├── Annotation A: HIGH, package lock
  │     └── Annotation B: MEDIUM, input validation
  ├── Report: qa/unit-tests           [PASSED]
  │     └── Metrics: 452 tests, duration 48s
  └── Report: coverage/changed-code   [PASSED]
        └── Metrics: changed-line coverage 87%
```

A commit can have **multiple reports** from different providers. Each report has its own ID, and annotations must live under their respective report. Do not sum findings across sources that may double-count without verifying their scope.

## 4. Report Types and Result Values in the Bitbucket Cloud API

In the current Reports REST API, `report_type` supports:

| `report_type` | Typical Meaning | What Reviewers Examine |
| --- | --- | --- |
| `SECURITY` | Vulnerabilities, dependency scans, security static analysis | Exploitability, severity, sensitive data, incident potential |
| `COVERAGE` | Test coverage as measured by a tool | Does the new code have untested branches? |
| `TEST` | Unit/integration/regression tests | Did tests run, results, skipped cases, stability |
| `BUG` | Bug finders, static analysis, code-quality findings | Are there logic errors, null handling, resource, or concurrency issues? |

Common `result` values defined by the API are:

| `result` | Meaning | Recommended Review Response |
| --- | --- | --- |
| `PASSED` | The tool evaluated that **its** criteria were met | Check whether those criteria fit the PR and current SHA |
| `FAILED` | The tool evaluated that criteria were not met | Read details and request fixes or verify false positives |
| `PENDING` | No final conclusion yet | Wait for execution/reconciliation before approving |

**`PASSED` does not guarantee the code is bug-free or free of vulnerabilities.** It only means the tool, under its configuration, concluded a pass. **`FAILED` is not necessarily a real bug:** it may be an exceeded policy threshold, a false positive, or a broken scan. **`PENDING` is not `PASSED`.**

### 4.1. How to Evaluate Severity

An annotation can have a `severity` of `CRITICAL`, `HIGH`, `MEDIUM`, or `LOW`. Severity is an assessment from the reporting source; it **cannot replace** an evaluation of exploitability and real-world impact in the actual application.

Examples:

| Finding | Tool Severity | Appropriate Handling Level |
| --- | --- | --- |
| Sensitive data logged in a public API | `CRITICAL`/`HIGH` | Hold approval; investigate and fix before merging |
| Dependency has a CVE, but the vulnerable part is not used on this code path | `HIGH` | Verify package/reachability; do not dismiss just because it is "unused" |
| Loop can throw a null error on a rare branch | `MEDIUM` | Request tests and a fix based on impact |
| Variable naming convention violates style rules | `LOW` | Discuss team standards; consider a quick fix |
| Finding no longer exists in the new commit | `HIGH` on an old commit | Require an updated report on the new SHA before concluding |

**Do not decide based solely on color or severity count.** Reviewers must understand the execution context, access scope, and business consequences.

## 5. Viewing Code Insights in a Pull Request

### 5.1. Opening the Summary Reports

According to Bitbucket Cloud documentation:

1. Open the repository, select **Pull requests**, and enter the PR to review.
2. Select **Reports** in the left navigation bar.
3. You can also view the reports summary in the right sidebar of the PR page.
4. Open each report to view **title, reporter, result, details, metrics, and link** to the source.
5. Note the commit on which the report was generated and compare it against the latest commit of the source branch.
6. Return to the diff/commits tab to see whether the findings relate to the code under review.

If the **Reports** page is empty, determine whether an integration is actually configured to **publish Code Insights reports**. Do not interpret "no reports" as "no errors."

### 5.2. Viewing Annotations in the Diff

When a report includes annotations, Bitbucket Cloud can display markers next to the **file/line** being viewed in the diff.

Workflow:

1. Open **Diff** or the changed-files view of the PR.
2. Look for Code Insights icons/annotations on the relevant line or file.
3. Open the annotation and read `summary`, `details`, `severity`, path, and the link to the source tool (if available).
4. Check whether the annotation refers to a **new line** or a pre-existing finding from before the change.
5. Cross-reference the source code, tests, and full report before commenting.
6. If needed, leave a PR comment on the corresponding code snippet stating specific remediation guidance.

The UI may let you toggle annotations via **Settings** in the top-right corner of the PR → **Annotations** under the Show group. Turning off display only **hides them in the UI**; it does not delete the report or resolve the finding.

### 5.3. Do Not Confuse "Hiding Annotations" with "Waiving Risk"

| Action | Effect | No Effect On |
| --- | --- | --- |
| Uncheck **Annotations** in PR Settings | Reduces visual clutter on the diff | Does not fix or retract the finding |
| Hide annotations on a PR | Changes display in that PR | Does not turn a `FAILED` report into `PASSED` |
| Fix code and push a new commit | Creates a new code revision to re-scan | Does not publish a new report if the integration has not run |
| Mark a false positive in the external tool per workflow | May change the finding evaluation on the next scan | Does not automatically change review approval or merge permissions |
| Comment that a finding is resolved | Communicates context to reviewers | Does not prove the scanner re-ran if the report is still stale |

### 5.4. Viewing Reports in Pipelines

If a pipeline/pipe has created Code Insights reports:

1. Open **Pipelines** in the repository.
2. Select the pipeline run corresponding to the commit.
3. Select the **`# reports`** link at the bottom of the pipeline details area to open the associated reports.
4. Cross-check commit SHA, job, scan status, timestamp, and report link.

A pipeline run can display **test results** via its own mechanism without **automatically publishing the test summary as a commit-attached Code Insights report**. An appropriate integration or step calling the Reports API is required for those results to appear as a Code Insights report on the PR.

## 6. Evidence Freshness: Reports Must Match the Right Commit

### 6.1. Why Does the Commit SHA Matter?

Code Insights reports are stored under endpoints keyed by **commit hash**. Suppose:

```text
PR #42: feature/payment-timeout → main

Commit S1: abc111    (vulnerability scan PASSED)
Commit S2: def222    (developer just pushed new changes)
Source HEAD: def222
```

The `PASSED` report for `abc111` **does not prove** that the code at `def222` has been scanned. When the source changes, the reviewer must verify that a new scan actually ran and published a report on `def222`.

**Operational rule:** treat a report as evidence for the **PR revision currently proposed for merge** only if the commit, scan configuration, and inspected data scope correspond to it. Never rely on a screenshot of a green report taken before code edits.

### 6.2. How to Verify Using Git and the UI

In a local repository you have permission to read:

```bash
# Identify the HEAD commit of the local source branch.
git status
git branch --show-current
git log -1 --format='%H %s'

# Update remote-tracking refs before comparing.
git fetch origin

# Get the source SHA currently on origin.
git rev-parse origin/feature/payment-timeout
```

Compare this SHA against **Commits** on the PR and the commit used to generate the report. For PRs from a **fork**, `origin` may point to the fork or the parent depending on how it was cloned: confirm remotes with `git remote -v` and use the **source repository's** remote.

### 6.3. Stale, Missing, and Current Reports

| Situation | What the Evidence Establishes | What Is Still Missing |
| --- | --- | --- |
| `PASSED` on current source HEAD, appropriate scan scope | The tool evaluated the current revision as meeting its criteria | Logic review and risks outside the scanner's scope |
| `FAILED` on current HEAD | Tool found an issue or policy failure | Triage, finding verification, remediation plan |
| `PENDING` on HEAD | Not finished | Wait for final results or handle timeout |
| Only reports for an older commit exist | A previous revision was scanned | A new scan for the current HEAD |
| No report despite policy requiring one | Missing integration, job error, credential issue, or did not run | Investigate pipeline/integration and data source |
| Report on HEAD, but detail link cannot be opened | Summary exists, but details are hard to verify | Check link permissions, artifact retention, or tool configuration |

A report is **not immutable evidence independent of context**. Tools can change policies or CVE databases; the same commit can also be re-scanned and yield different results over time.

### 6.4. When a PR Changes Its Target Branch

If a PR changes destination from `develop` → `release/2.1`, the source SHA may stay the same, yet **the integration context has changed**. Code Insights on the source commit does not prove compatibility with dependencies or configuration on the release branch.

After retargeting, you need to:

- Re-read the diff against the new destination branch.
- Run/read tests appropriate for the release environment.
- Check merge checks applicable to the new destination.
- If the scanner depends on the base branch or diff, require a new report for the updated context.

## 7. How Does Code Insights Differ from Build Status and Merge Checks?

### 7.1. Three Different Questions

| Mechanism | Question | Data | Directly Decides? |
| --- | --- | --- | --- |
| **Code Insights** | What did the scanner observe in the code? | Reports, metrics, annotations per commit | Provides evidence for review; **not a merge permission itself** |
| **Build status** | How did a commit's CI/build job finish? | Build/test status on the commit | Can be evaluated by merge checks |
| **Merge checks** | Does the PR satisfy the destination's merge rules? | Approvals, tasks, build count, behind status, and other checks | Can warn or **block** depending on configuration/plan |
| **Branch permissions** | Who is allowed to push or merge into the branch? | User/group/branch permissions | Controls actions |
| **Human code review** | Does the code meet requirements, stay secure, and remain maintainable? | Diff, tests, system context, and reports | Reviewer approves/requests changes |

**Critical boundary:** Setting `result: "FAILED"` in a Code Insights report **does not mean** Bitbucket Cloud automatically enables a "required security scan" that blocks merging. If an organization wants automated policy enforcement, it must design signals and a **separate merge check** capable of blocking.

### 7.2. How to Make a Scanner Failure Block Merging?

One possible design:

1. The scanner runs on the new commit and publishes a **Code Insights report** so reviewers clearly see the findings.
2. The CI job simultaneously sets a **FAILED build status** if a blocking threshold is exceeded.
3. The repository/project configures a **merge check requiring successful builds** on the latest commit.
4. On **Bitbucket Cloud Premium**, enable **Prevent a merge with unresolved merge checks** to enforce blocking rather than merely warning.
5. Use **branch restrictions** to limit direct pushes to the target branch so the PR path cannot be bypassed.

This is just one example implementation chain. Alternatively, **Forge custom merge checks** can be used for other business policies, though they must be deployed, marked Required, and tested independently.

**Do not copy Bitbucket Data Center's "Code Insights merge check" instructions and assume the corresponding settings page exists in Cloud.** The two products use different APIs and plugin mechanisms; this lesson applies only to Cloud.

### 7.3. Warnings vs. Mandatory Blocking

In Bitbucket Cloud, some merge checks only display **warnings** on plans without Premium. Bitbucket Premium provides the option to block merges when merge checks are unresolved; check your actual plan policies and UI.

Even when PR merge checks are enforced, if a valid **direct push** path to `main` remains open, a commit can reach the target branch **without going through PR review**. That is why sound design combines reviews, CI, merge checks, user permissions, and branch restrictions.

## 8. A Workflow for Reading Code Insights to Make Review Decisions

Instead of reading results as "green = approve, red = reject," reviewers should follow a structured sequence.

### Step 1 — Identify the Exact Change

- Does the PR have the right source/destination?
- How many commits and files changed?
- Does the scope match the description and linked issue?
- Is this a production change, hotfix, migration, or documentation update?

A very small PR touching authentication mechanisms still requires a high level of review.

### Step 2 — Verify Relevant Evidence Exists

- Are there Code Insights reports?
- Which **source HEAD** does the report belong to, and which tool generated it?
- Are there only reports from older commits?
- Is an **expected** integration or scanner missing?
- Is the detailed report link accessible?

**No report ≠ PASS.** If the project requires a security scan and no report appears, that is an issue to resolve.

### Step 3 — Read Summary Results and Metrics

Pay attention to meaningful changes:

- `SECURITY FAILED` due to a new HIGH vulnerability.
- `TEST PASSED` even though tests were skipped or flaky.
- `COVERAGE PASSED` even though new changes lack tests for error branches.
- `BUG FAILED` due to a potential null dereference.

Do not apply a single coverage threshold across every project without context.

### Step 4 — Inspect Annotations and Source Code

1. Open the annotation at the corresponding file/line.
2. Read surrounding code and relevant change history.
3. Check taint/data flow, input conditions, exceptions, or edge cases.
4. Determine whether the finding was **newly introduced by the PR** or already existed beforehand.
5. If the scanner reported a false positive, require evidence explaining why.
6. Leave a specific PR comment tied to the required action.

A finding in a file outside the diff may still be security-critical, but you must distinguish it from issues introduced by this PR.

### Step 5 — Assess Remaining Risk

Use **impact × likelihood**, data sensitivity, and existing compensating controls.

Examples:

| Finding | Suggested Handling |
| --- | --- |
| SQL injection in a new public API call path | Request changes; requires a fix and re-scan/re-test |
| Real secret present in a commit | Stop normal processing; notify security team, revoke secret, and investigate |
| HIGH CVE only in a build tool not shipped with the app | Verify dependency path, exposure, and policy; do not ignore automatically |
| 1 code-formatting warning with no risk | Fix per team standard or document an exception |
| Slight coverage drop from deleting code that didn't need tests | Read the actual delta and decide on solid grounds |
| Scanner timed out, report stuck in PENDING | No pass evidence yet; check CI and retry |

### Step 6 — Give Transparent Review Feedback

Review comments should include **evidence, impact, and requested fix**, for example:

> `src/payment/validate.ts:42` — Code Insights flagged `HIGH` for unvalidated input. On this API, data comes from external requests, which could cause format-handling errors. Please add validation and tests with invalid payloads, then update the report on a new commit.

When confirming a false positive, an appropriate comment might be:

> The scanner flagged `HIGH` because the `reference` field is unescaped. On this execution path, the value is already sanitized by the upstream safe helper. Please link the supporting test or documentation, then update the finding status per the security workflow.

Do not leave unexplained "PASS" or "FALSE POSITIVE" comments on a PR; subsequent reviewers need to understand the rationale.

## 9. Decision Matrix for Reviewers

Below is a **recommended training matrix**, not a Bitbucket default policy:

| Code Insights | CI/Build Status | Manual Inspection | Preliminary Decision |
| --- | --- | --- | --- |
| Current report PASSED, no major findings | Green build on HEAD | Diff accurate, requirements and tests valid | May **Approve** |
| Report FAILED due to HIGH in new code | Even if build is green | No mitigation evidence | **Request changes** |
| Report FAILED with false-positive evidence | Green build | Reviewer/security accepts rationale per policy | Consider **Approve with documented exception** |
| Report PENDING | Build running | Insufficient data | **Wait for results** |
| Report only for an older commit | Green build on HEAD | Scan for new HEAD missing | **Request updated evidence** |
| No Code Insights report | Green build | Policy requires scanner | **Insufficient evidence**, investigate integration |
| Report PASSED | Build failed | Cannot confirm proper execution | Do not approve just because the report is green |
| Report FAILED due to tool/rate-limit error | Build unknown | No valid analysis result yet | **Investigate and re-run**; do not blame the code prematurely |

**Summary:** Review decisions must combine **signal quality**, code context, CI, merge permissions, and team policy. The final decision-maker must preserve the rationale for accepting any risk.

## 10. Three Critical Scenarios When Reading Reports

### 10.1. Security Report: One HIGH Finding in New Code

A PR edits `src/payment/validate.ts` to add validation. The scanner detects that input size is unbounded, severity HIGH.

Reviewer workflow:

1. Open the `SECURITY` report and confirm the current SHA.
2. View the annotation on the newly changed file/line.
3. Check the API endpoint, input source, and consequences if unvalidated.
4. Recommend size/format enforcement at the appropriate layer.
5. Request tests for oversized and malformed inputs.
6. After a new commit is pushed, re-check scanner and test results on the new SHA.
7. Approve only when the risk is resolved or a justified exception exists.

**Do not** treat a passing dependency scanner as proof that application-level input validation logic is safe.

### 10.2. Coverage Drops from 91% to 88%

This figure warrants attention, but you still need to ask:

- Are 91% and 88% **line**, **branch**, **statement**, or another scope?
- Did both measurements include the exact same set of files and generated-code exclusions?
- Are the newly added lines tested?
- Did a test configuration change alter coverage?
- Are critical error branches missing tests, or is it only rare, low-risk code?

A good reviewer may request **tests for a new timeout branch** even if repo-wide coverage remains above threshold. Conversely, a percentage drop caused by deleting code or changing the denominator does not automatically constitute a blocking defect.

### 10.3. Scanner Reports Failure While Build Is Green

This happens easily when:

- The build only checks compilation/unit tests and does not treat the security scan as mandatory.
- The scanner publishes a `FAILED` report, yet the CI job still exits with code `0`.
- The scanner job is configured separately and does not update build status.
- The report was generated on a different commit than the passing build.

How to handle: inspect the pipeline definition, status of the **relevant job**, commit SHA, and merge policy. If policy requires the scan to pass before merging, configure CI/checks so that condition is enforced; a red report alone does not prove Bitbucket blocked the merge.

## 11. Generating Reports from Pipelines or External Tools

Code Insights does not necessarily run scanners itself. Typically, a **producer** handles analysis and submits the results.

### 11.1. Report Producers

| Source | Typical Flow | Integration Risks |
| --- | --- | --- |
| **Bitbucket Pipelines pipe** | Runs analyzer, sends report/annotations to Bitbucket | Missing permissions or job does not run on PR/fork |
| **Script in Pipelines** | Runs tests/scans, transforms results to Reports API format | Pipeline shows green even though report-publishing script failed |
| **External CI** | Jenkins/GitLab CI/other uses REST API and approved credentials | Wrong commit hash attached, token lacks scopes |
| **Marketplace integration** | Tool vendor publishes Code Insights directly | Version/execution timing/data scope depend on vendor |
| **Internal custom tool** | Service consumes webhook/queue and publishes after analysis | Retries create duplicate reports, rate limits, broken links |

Do not place an individual developer's credentials into shared CI. For external CI, use an organization-approved service account/token or connection mechanism with limited repository scope and managed credential lifecycle.

### 11.2. A Pipeline Running Tests Does Not Automatically Publish Code Insights

Minimal pipeline example:

```yaml
image: node:22

pipelines:
  pull-requests:
    '**':
      - step:
          name: Run tests and lint
          script:
            - npm ci
            - npm test
            - npm run lint
```

The pipeline above can generate a **build status** and test output, but **does not by default create** a Code Insights `TEST` report or annotations. To get a report, add an appropriate pipe/integration or a step that transforms results and calls the Reports API.

Bitbucket Cloud also has a mechanism to detect JUnit/Maven Surefire results from Pipelines. Test results displayed in that UI **do not automatically synchronize into a commit-attached Code Insights report** without a corresponding integration.

### 11.3. Risks with PRs from Forks

Bitbucket Cloud enforces trigger restrictions on `pull-requests` pipelines from forks; do not assume every fork PR runs identically to a PR between two branches in the same repo. For code from untrusted sources, do not grant secrets or overly broad repository write permissions just to "make the scanner run."

In security design, evaluate:

- Can CI run for this PR/fork?
- Could CI secrets be exposed via code modified by the contributor?
- Which source commit is the scanner analyzing?
- Can results be published back to the right repository/commit for reviewers to see?
- When it does not run, does team policy treat it as **PENDING/unknown** or an exception?

## 12. Reports REST API: Understanding the Data Reviewers Read

Bitbucket Cloud provides an API to manage Code Insights reports/annotations per **repository and commit**.

### 12.1. Key Endpoints

```text
GET /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports

GET /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}

PUT /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}

GET /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}/annotations

POST /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}/annotations
```

`PUT` creates or updates a report by ID. Other endpoints support fetching or deleting reports and creating/updating/deleting annotations. When an integration re-publishes results for the same commit/report ID, it can update the existing report instead of creating an unnecessary duplicate entry.

### 12.2. Illustrative Report JSON Example

```json
{
  "title": "Payment security scan",
  "details": "One new high-severity vulnerability requires review.",
  "report_type": "SECURITY",
  "reporter": "platform-security-ci",
  "link": "https://security.example.test/runs/271",
  "result": "FAILED",
  "data": [
    {
      "title": "High severity findings",
      "type": "NUMBER",
      "value": 1
    },
    {
      "title": "Safe to merge?",
      "type": "BOOLEAN",
      "value": false
    }
  ]
}
```

This example can be sent to:

```text
PUT https://api.bitbucket.org/2.0/repositories/commerce-team/payment-api/commit/{commit_sha}/reports/platform-security-271
Content-Type: application/json
Authorization: <approved credential supplied securely>
```

Addresses and data are illustrative only. Never put real tokens into Markdown, code, URLs, or logs. **The `Safe to merge?` field above is a tool-declared metric; Bitbucket does not automatically treat that boolean value as a merge-permission decision.**

### 12.3. Annotation JSON Example

```json
{
  "annotation_type": "VULNERABILITY",
  "summary": "Input size is not validated before processing.",
  "severity": "HIGH",
  "path": "src/payment/validate.ts",
  "line": 42,
  "result": "FAILED"
}
```

Example endpoint:

```text
PUT /2.0/repositories/commerce-team/payment-api/commit/{commit_sha}/reports/platform-security-271/annotations/high-input-size-001
```

The report must exist before an annotation can be attached beneath it. Choose paths and line numbers from the commit's scan output; if the file/line does not match the PR diff, the annotation may not appear where the reviewer expects.

### 12.4. Limits to Know

According to Bitbucket Cloud REST API documentation:

- A report has a **unique ID per commit**; prefix it with the integration name to avoid ID collisions between tools.
- The `data` section holds typed metrics; the Code Insights documentation specifies a maximum of **10 elements**.
- A single report can contain up to **1,000 annotations**.
- The bulk annotations API allows up to **100 annotations per POST**; batch requests when counts are higher.
- `report_type` supports `SECURITY`, `COVERAGE`, `TEST`, `BUG`.
- Report `result` supports `PASSED`, `FAILED`, `PENDING`.
- Annotations can have `annotation_type` values such as `VULNERABILITY`, `CODE_SMELL`, `BUG` and a corresponding severity.

These limits represent the current API contract; before implementing a real integration, verify schemas, HTTP statuses, and permissions against the latest documentation.

### 12.5. Authentication and API Permissions

Use an authentication method supported by the Bitbucket Cloud REST API with sufficient repository permissions. Per the REST reference, Code Insights operations involve the `repository` scope for certain OAuth/Connect apps and `read:repository:bitbucket` for API tokens/Forge on the documented endpoints.

In Bitbucket Pipelines, support documentation describes an **authentication proxy** for the Reports API. When using this mechanism, follow the current URL and runner/pipe environment rules; do not copy tokens between containers or expose environment variables. For external CI, check separate token-granting and lifecycle rules.

**This lesson does not perform live report writes.** These API examples explain how evidence is produced so reviewers can judge reliability; implementing a publisher requires separate testing and authorization.

## 13. Evaluating Tool Reliability and False Positives

### 13.1. A Report Can Be Wrong or Incomplete

Automated analysis can suffer from:

- **False positive:** the tool reports a vulnerability that does not exist in actual usage context.
- **False negative:** the tool misses a vulnerability even though it reports PASSED.
- **Stale result:** the report belongs to an older commit or outdated configuration.
- **Incomplete scan:** scanned only one module, skipped error branches, or timed out.
- **Misconfigured threshold:** thresholds set too strictly or too loosely.
- **Duplicate findings:** multiple scanners flag the same issue.
- **Dependency drift:** CVE data or dependencies changed after the scan ran.
- **Permission gap:** the integration could not read the whole repository or failed to publish the report.

When reviewers encounter an unexpected report, open the source, inspect scope and tool logs where authorized. Never dismiss it simply because "the scanner is noisy."

### 13.2. Exception Acceptance Process

A finding verified as a false positive or mitigated by other controls can be handled via internal process:

1. Record the finding identifier and commit SHA.
2. Explain why it does not apply, backed by test/code review evidence.
3. Obtain approval from an authorized person, especially for HIGH/CRITICAL findings.
4. Set a review expiration date if the exception is temporary.
5. Update the status in the source tool if the integration supports it, then re-publish the report.
6. Retain discussion history in the PR/ticket so future reviewers understand the decision.

**Do not** edit the report JSON to `PASSED` just to pass a policy if the real scanner still fails and no approved exception exists.

### 13.3. Prioritizing Freshness and Reproducibility

A trustworthy report should capture:

| Component | Value to Preserve |
| --- | --- |
| Commit | Exact SHA |
| Tool | Scanner name and version |
| Configuration | Policy/threshold or rules version |
| Timestamp | Run/scan time |
| Scope | Files/modules/branch and data type |
| Outcome | Passed/Failed/Pending and key findings |
| Traceability | Job link, source report, and related ticket |

This is a **governance recommendation list**, not every field required in the Reports API payload.

## 14. When Are Reports Missing, Hidden, or Contradictory?

| Symptom | Possible Cause | Check | Action |
| --- | --- | --- | --- |
| PR has no Reports tab or list is empty | Integration not enabled or report not published | Pipeline configuration, marketplace tool, report API | Configure producer or verify this is expected not-applicable state |
| Pipeline succeeded, but no Code Insights report | Job only ran tests and did not call Reports API | Publish step logs, `# reports` | Add appropriate integration/publisher |
| Report PASSED, but a new commit was just pushed | Report belongs to an old SHA | Latest HEAD and commit in report | Re-run scanner for the new SHA |
| Annotation does not appear next to the line | UI has annotations hidden or location does not match diff | Show Annotations, Reports | Open report, check path/line |
| Report FAILED with no specific finding | Policy threshold, tool error, or aggregate result | Details, source link, logs | Investigate before requesting changes |
| Multiple reports give conflicting results | Scanners have different scopes or rules | Version, config, type | Separate by source; do not merge results arbitrarily |
| SECURITY report PASSED, but dependency report FAILED | Tools run different checks | Reporter and scan scope | Inspect each finding; do not let one pass negate another fail |
| PR was merged despite Code Insights FAILED | No enforced gate linked to the result | Build statuses, merge checks, push permissions | Design a separate blocking mechanism if needed |
| Reviewer overwhelmed by too many annotations | Duplicate findings or unprioritized severities | Report aggregation, diff | Prioritize by severity and delta |
| Report source link cannot be opened | SSO permissions, expired URL, or external system outage | Integration owner, audit | Grant proper viewing permissions or preserve evidence |
| Report stuck in PENDING | CI did not run, dead job, API not updated | Pipeline run, job logs, webhook | Fix/rerun; do not treat pending as pass |
| Report points to a renamed file | Scanned an old ref or wrong path | Compare SHA/path | Re-publish against the right commit and path |
| CI from fork has no report | Fork trigger/security policy | Source repository, pipeline trigger | Build a safe scanning flow for forks |
| Merge checks green despite HIGH finding | Security policy not wired to gate or CI false negative | Reporter, build policies, rule source | Re-evaluate policy and finding; do not rubber-stamp approval |

## 15. End-to-End Scenario: Payment API PR with Mixed Signals

### 15.1. Context

The `commerce-team` is reviewing PR #42:

```text
Repository: commerce-team/payment-api
Source: feature/payment-timeout
Destination: main
HEAD: def222 (hypothetical ID)

Changes:
- src/payment/validate.ts
- tests/payment/validate.spec.ts
- package-lock.json

Code Insights:
- Security scan: FAILED, 1 HIGH finding
- Unit tests: PASSED, 452 tests
- Coverage: PASSED, 87% changed-line coverage

Build status:
- CI main test: SUCCESSFUL
```

A reviewer who only looks at the green build might approve. However, `FAILED` on the security scan is an independent signal that must be read.

### 15.2. Review Process

1. **Confirm the commit:** do all three reports and the build status genuinely belong to `def222`?
2. **Inspect the finding:** does the HIGH annotation point to a newly edited line in `src/payment/validate.ts` or an updated dependency?
3. **Analyze impact:** is the input user-controlled, and does it create an exploit path or leak payment data?
4. **Evaluate tests:** do the 452 unit tests and 87% coverage cover the flagged scenario?
5. **Request action:** the developer adds validation/tests or provides false-positive evidence per policy.
6. **Update source:** the developer pushes a new commit `ghi333`; CI and the scanner re-run and publish reports on `ghi333`.
7. **Re-review:** confirm the finding is resolved, no new errors were introduced, PR tasks are closed, and merge checks pass.
8. **Decision:** approve only when sufficient evidence exists regarding remaining risk, not based on a single green button.

### 15.3. Example Reviewer Comment

> Code Insights reported a HIGH finding in the new input-handling path. Because payment operations accept data from a public API, please verify the data flow and add validation/boundary tests. Please re-run the security scan on the new source HEAD and link the updated report before requesting approval.

### 15.4. Expected Outcome

- No reliance on reports from older commits.
- Real findings fixed or covered by a valid, evidenced exception.
- Code/CI tested on the current commit.
- Reviewers read the diff and risks rather than delegating the entire decision to the scanner.
- If policy mandates a security gate, the merge-check system is configured to enforce it rather than merely displaying a red report.

## 16. Checklist for Reviewers and Operators

### 16.1. Before Reading Reports

- [ ] PR has the right source/destination and change scope.
- [ ] Latest source HEAD commit is identified.
- [ ] Analyses **required** by team policy are known.
- [ ] Reports appear and include all expected types.
- [ ] Links to source tools work and reviewers are authorized to view them.

### 16.2. While Analyzing Results

- [ ] Each report is verified against the **commit SHA**.
- [ ] `FAILED`/`PENDING` results are explained, never treated as passes.
- [ ] Critical annotations are read alongside the diff and code context.
- [ ] Severity is evaluated alongside exploitability and real impact.
- [ ] Coverage is interpreted by metric type, scope, and new error branches.
- [ ] Pre-existing findings are distinguished from findings introduced by the PR.
- [ ] False positives/exceptions have evidence and an approver.
- [ ] Reviewers do not rely solely on colors or total alert counts.

### 16.3. Before Approving or Merging

- [ ] Logic diff, tests, and related docs have been read.
- [ ] Required scans/builds have results for the latest commit.
- [ ] PR tasks and review requests are resolved.
- [ ] Merge checks and branch permissions match the destination branch.
- [ ] If the organization requires blocking merges on security scan failures, an actual enforced gate is in place.
- [ ] Direct push paths to protected branches are restricted per policy.
- [ ] Decisions accepting remaining risk are clearly documented.

## 17. Practice Exercises and Self-Assessment Questions

### Exercise A — Read Reports on an Existing PR

In a **test** repository you have permission to view:

1. Open a PR that has Code Insights reports.
2. Identify the source HEAD, reporter name, `report_type`, `result`, and source link.
3. Record up to three key metrics along with their interpretation.
4. Inspect one file/line annotation and compare it against the diff.
5. Determine whether the finding is new or likely pre-existing.
6. Draft a review comment with clear evidence and actionable next steps.

If no reports exist, record `NOT AVAILABLE` and explain which integration is missing; **do not fabricate live results**.

### Exercise B — Handling a Stale Report

A PR shows:

```text
Source HEAD: ccc333
Security report: PASSED on aaa111
Coverage report: PASSED on ccc333
Build status: SUCCESSFUL on ccc333
```

**Question:** Is there sufficient basis to conclude that the new changes passed security scanning?

**Suggested Answer:** No. The security report belongs to `aaa111`, which does not prove `ccc333` was scanned. Re-run/re-publish the security report for HEAD, and have the reviewer inspect findings before approving.

### Exercise C — Advisory or Enforced?

The team wants "no PR merged when the security report has a HIGH finding."

Design the workflow:

- Scanner generates reports and annotations for the commit.
- CI maps policy-violating results to a failed build status or a reliable check mechanism.
- Merge checks are configured properly for the destination branch.
- Enforcement mode is verified, including Premium plan requirements if applicable.
- Branch restrictions prevent bypassing via direct push.
- Reviewers remain responsible for triaging false positives and valid exceptions.

Explain why **merely sending a `FAILED` Code Insights report** is insufficient to call it "automatic merge blocking."

### Exercise D — Distinguish Signal Sources

| Signal | How Should It Be Understood? |
| --- | --- |
| Code Insights `TEST PASSED` | Test tool reported passing under its criteria |
| Build status `SUCCESSFUL` | CI job for the commit reported successful completion |
| PR has 2 approvals | Reviewers accepted the content at that point in time |
| Merge check unresolved | Rule-based merge condition is not yet satisfied |
| Code Insights `SECURITY FAILED` | Evidence exists requiring security triage |
| No Code Insights report | No report in UI yet; does not mean the scan definitely passed |
| HIGH annotation on edited file | Finding to inspect with the diff and context |
| New source commit just pushed | Scan results must be re-verified on the new SHA |

### Self-Assessment Questions

1. Which reviewer **decisions** does Code Insights support?
2. How do a report and an annotation differ?
3. Is a report attached to a PR in general or to a specific commit?
4. What do `PASSED`, `FAILED`, and `PENDING` represent?
5. Why does the absence of a report not mean the absence of bugs?
6. Why might an annotation not appear at the exact line in the diff?
7. Does 90% coverage guarantee that new error-handling branches were tested?
8. Does a green build prove the security scan passed?
9. Does a `FAILED` report automatically block merging in Bitbucket Cloud?
10. What additional mechanisms are needed to block merges based on scanner results?
11. How should reviewers handle false positives?
12. When a new commit is pushed, what must be verified about report freshness?
13. What limitations might a PR from a fork encounter when running Pipelines?
14. Why is it dangerous to replace human code review entirely with automated analysis results?
15. What data should be included in exception-acceptance evidence?

**Pass Criteria:** Learners accurately read reports/annotations per commit, analyze severity and coverage, make evidence-based review decisions, distinguish Code Insights from CI/merge checks, and catch missing or stale reports.

## 18. References

Official **Bitbucket Cloud** sources (do not confuse with the Bitbucket Data Center Code Insights plugin):

- [Code insights — Bitbucket Cloud, Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/code-insights/)
- [Reports REST API — Bitbucket Cloud, Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-reports/)
- [Review code in a pull request — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/)
- [Check build status in a pull request — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/check-build-status-in-a-pull-request/)
- [Suggest or require checks before a merge — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Pipeline start conditions — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Convert Bitbucket Pipeline test reports into Code Insights — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/convert-bitbucket-pipeline-test-reports-into-pull-requests-code-insight-reports/)
- [Set up and use custom merge checks — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-custom-merge-checks/)
- [Variables and secrets in Pipelines — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Branch restrictions and permissions — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
- [Git show — Git documentation](https://git-scm.com/docs/git-show)
- [Git rev-parse — Git documentation](https://git-scm.com/docs/git-rev-parse)

**Takeaway:** Code Insights provides **structured evidence** so reviewers can see risks and quality directly in the PR. Always verify the **report source, commit SHA, severity, analysis scope, and data freshness**. A green report does not replace code review; a red report does not automatically mean Bitbucket blocked the merge. Sound decisions combine **automated analysis, human review, CI, and explicitly enforced merge policies**.
