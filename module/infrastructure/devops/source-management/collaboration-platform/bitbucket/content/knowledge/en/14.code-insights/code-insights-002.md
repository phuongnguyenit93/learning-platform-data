# Distinguishing Build Status, Reports, and Line Annotations

## 1. Lesson Objectives

In Bitbucket Cloud, a pull request (PR) can display a **successful build**, a **Code Insights report** warning of remaining security vulnerabilities, and multiple **annotations** next to lines of code. These three types of information complement one another, yet they do not share the same meaning and are not governed by the same mechanism.

This lesson belongs to the **Code Insights** chapter in the Bitbucket Cloud collaborative development module. Lesson objectives:

- Distinguish between **commit/build status**, **Code Insights report**, and **file/line annotation**.
- Identify what each piece of information attaches to: the **commit**, a **commit's report**, or a **location in code**.
- Properly read the **Builds**, **Reports**, **Files changed** sections, and Bitbucket Pipelines results in a PR.
- Understand the difference between **analysis results** and **mandatory merge conditions**.
- Recognize scenarios where CI is green while a scan fails, a report has no annotations, or an annotation does not appear on the diff.
- Learn how to integrate data from testing, linting, coverage, and security scanning tools via the Bitbucket Cloud REST API.
- Design a verifiable review workflow that does not leak secrets when publishing reports.

> **Scope:** This lesson targets **Bitbucket Cloud**. Behavior on Bitbucket Data Center or third-party apps may differ. Workspaces, repositories, paths, commit IDs, and JSON in examples are for learning purposes only; do not make API calls that write data to real repositories without authorization.

## 2. The Big Picture in the PR Workflow

Suppose a team develops in a private repository `nhom-san-pham/api-service`. Branch `feature/login` creates commit `a1b2c3d` and opens a PR into `main`. Bitbucket Pipelines runs unit tests; another tool scans for vulnerabilities and measures code coverage.

```text
Commit a1b2c3d on source branch feature/login
           |
           +--> Bitbucket Pipelines / external CI
           |         |
           |         +--> BUILD STATUS
           |               SUCCESSFUL / FAILED / in progress
           |               Status key + link to build
           |
           +--> Code quality analysis tool
                     |
                     +--> CODE INSIGHTS REPORT
                     |     Security scan: FAILED
                     |     3 HIGH findings, coverage 74%
                     |
                     +--> ANNOTATIONS belonging to report
                           src/auth/token.ts, line 42:
                           "Token expiration not checked"
                                  |
                                  v
                             PR Files changed
                             (when in diff context)
```

These are **three ways of publishing information** about the same change:

1. **Build status:** A job/build attaches an **execution state** to a commit.
2. **Report:** A tool sends a **summary conclusion** and check metrics for the commit into Bitbucket.
3. **Annotation:** A **specific finding**, which can be pinned to a file path and line number, and must belong to **a report**.

Code Insights is the name of the experience that brings analysis results into code review; Atlassian documentation mentions reports, annotations, metrics, and build statuses within the same ecosystem. However, the **commit statuses API** and the **reports/annotations API** are **separate groups of endpoints**. Do not collapse them into a single status.

## 3. Comparison Table of the Three Core Concepts

| Criterion | Build Status | Code Insights Report | Code Insights Annotation |
| --- | --- | --- | --- |
| Question answered | How did the commit's job/build run? | What did the analysis tool conclude about the commit? | Where is a specific issue located? |
| Attached to | **Commit** (optionally with `refname`) | **Commit + report ID** | **Commit + report ID + annotation ID** |
| Example | `unit-tests = SUCCESSFUL` | `Dependency scan = FAILED`, 4 vulnerabilities | `src/deps.ts:18` — vulnerable dependency |
| Typical fields | `key`, `state`, `name`, `url`, `description` | `title`, `details`, `report_type`, `result`, `data` | `annotation_type`, `summary`, `path`, `line`, `severity`, `result` |
| Bitbucket API | Commit statuses | Reports | Report annotations |
| Where viewed | Builds in PR, commit, or Pipelines | Reports in PR or Reports link in Pipeline | On the diff/file and the report's annotation list |
| Requires line location? | No | No | **Not required**, though `path` and `line` can be added to pin to a line |
| Blocks merge by default? | **No** without a corresponding required merge check | **No** solely because `result=FAILED` | **No** solely because of high severity |
| Common producers | Bitbucket Pipelines, Jenkins, other CI systems | Security scanners, coverage, linters, test analyzers | Specific findings within a report |

**Remember:** A `SUCCESSFUL` build status does not equate to a `PASSED` report, and an annotation with `severity=CRITICAL` does not automatically mean CI failed.

## 4. Build Status — Job Execution Results per Commit

### 4.1. Status Values and How to Read Them

A commit can have **multiple statuses**: unit tests, integration tests, lint, Docker image checks, or release builds. Each status typically has a distinct **`key`** to differentiate the job.

| Field | Meaning |
| --- | --- |
| `key` | Identifier for the status/job, e.g., `ci-unit-tests`. Reusing a key updates/overwrites the commit's status. |
| `state` | Job state, such as `INPROGRESS`, `SUCCESSFUL`, `FAILED`, or `STOPPED` (depending on the reporting mechanism). |
| `name` | Human-readable job name, e.g., "Unit tests". |
| `description` | Summary of the result, e.g., "145/145 tests passed". |
| `url` | Link to open the build/logs in the integrated CI system. |
| `refname` | Associated branch name, important when associating statuses with a PR in custom integrations. |

For PRs containing multiple commits, look at the **build status of the latest commit** alongside the build history of older commits. A green prior commit does not prove the new commit has been thoroughly tested.

### 4.2. Viewing Build Status in the UI

1. Open the PR in a repository you are permitted to read.
2. Under **Commits**, view the **Builds** column for each commit.
3. Check the **Builds panel** in the right sidebar for the job results associated with the PR; follow links to reach the source build/run.
4. Go to the repository's **Pipelines** to view run history, individual steps, logs, and failure causes when Bitbucket Pipelines is used.
5. Cross-check the **commit hash** between the PR's current source branch and the build that executed.

Bitbucket can show an aggregate state: all builds passed; no failed builds with a build in progress; or at least one failed build. When different jobs have different statuses, open each job rather than relying on a single aggregate icon to draw conclusions.

### 4.3. Build Status Data Example

```json
{
  "key": "ci-unit-tests",
  "state": "SUCCESSFUL",
  "name": "Unit tests",
  "description": "145 tests passed",
  "url": "https://ci.example.invalid/builds/123",
  "refname": "feature/login"
}
```

This is an **illustrative payload** for the Commit Status API, not a Code Insights report. When using external CI, the tool must post the status to the **exact commit** and matching source branch `refname` when associating with a PR. If the status is attached to a different commit or branch, the PR may fail to show the expected result.

### 4.4. Commit Status REST API

Endpoint to read statuses for a commit:

```text
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/statuses
```

Endpoints to post a build status:

```text
POST https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/statuses/build
PUT  https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/statuses/build/{key}
```

These endpoints **do not** create Code Insights reports or annotations. When integrating, use the authentication method and scopes required by the REST API with appropriate repository access permissions. Never embed tokens directly in URLs, commits, or CI logs.

## 5. Code Insights Report — Summary Conclusions and Metrics

### 5.1. What Does a Report Contain?

A **Report** is an object linked to a **commit**: identifier, title, description, report type, result, and extended data. For instance, a dependency scanner might post:

- `title`: "Dependency security scan".
- `report_type`: `SECURITY`.
- `result`: `FAILED`.
- `details`: "3 packages require updates".
- `data`: metrics such as finding counts, scan duration, or a link to the full report.

API-supported `report_type` values include `SECURITY`, `COVERAGE`, `TEST`, and `BUG`; `result` can be `PASSED`, `FAILED`, or `PENDING`. These values describe the **analysis tool's outcome**, not CI execution state.

### 5.2. Data Inside a Report

Elements in `data` allow displaying metrics:

| `data.type` | Value Type | Example |
| --- | --- | --- |
| `BOOLEAN` | Boolean true/false | `Safe to merge? = false` |
| `NUMBER` | Number | `High findings = 3` |
| `PERCENTAGE` | Number from 0 to 100 | `Coverage = 74.2` |
| `TEXT` | String | `Scanner version = 4.2` |
| `LINK` | Object containing `text` and `href` | Open the scanner's dashboard |
| `DURATION` | Duration in **milliseconds** | `14000` = 14 seconds |
| `DATE` | Unix timestamp in **milliseconds** | Scan timestamp |

Per the REST API documentation, a report payload requires `title`, `details`, and `report_type`; the `data` field allows up to **10 items**. Do not confuse the `DURATION` type (milliseconds) with older examples labeled "Duration (seconds)" that cause unit misunderstandings.

### 5.3. Report JSON Example

```json
{
  "title": "Dependency security scan",
  "details": "Found 3 libraries requiring updates in this revision.",
  "report_type": "SECURITY",
  "reporter": "example-security-scanner",
  "result": "FAILED",
  "link": "https://scanner.example.invalid/reports/123",
  "data": [
    {
      "title": "High findings",
      "type": "NUMBER",
      "value": 3
    },
    {
      "title": "Safe to merge?",
      "type": "BOOLEAN",
      "value": false
    },
    {
      "title": "Scan duration",
      "type": "DURATION",
      "value": 14000
    }
  ]
}
```

The example above is **a single report** and specifies no file lines containing errors. Reviewers wanting line-level details must open the report or receive annotations linked to that report.

### 5.4. Where to View and REST API

In a PR, go to **Reports** from the left navigation bar or inspect the **Reports** card in the right sidebar. For a Pipeline with integrated reports, you can open the pipeline run and click the **# reports** link in the result details section.

Illustrative endpoints:

```text
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}
PUT https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}
```

`PUT` creates or updates a report under a `reportId` that is **unique per commit**. Use a dedicated prefix for the reporting system, such as `securityscan-main`, to avoid overwriting data from another tool. Reports are attached to **a specific commit** and do not automatically move to new commits pushed to the source branch.

If no **pipe or integration** is configured to post reports, the Reports page may have no data even after Pipelines has run. **Automatic test result detection in the Pipelines UI** does not mean Bitbucket automatically turns all test XML files into commit-attached Code Insights reports.

## 6. Annotation — Findings at a File or Line of Code

### 6.1. Mandatory Relationship with a Report

An **annotation** is a finding belonging to a specific report. For example, report `securityscan-main` discovers at `src/auth/token.ts` line 42 that token expiration is not checked.

An annotation contains:

- `external_id`: unique identifier for the finding, useful for updating instead of creating duplicates.
- `annotation_type`: `VULNERABILITY`, `CODE_SMELL`, or `BUG`.
- `summary`: concise, actionable description.
- `details`: additional context or remediation guidance.
- `path`: file path relative to the repository root.
- `line`: line number labeled on the code version of **the corresponding commit**.
- `severity`: `CRITICAL`, `HIGH`, `MEDIUM`, or `LOW`.
- `result`: finding state, which can be `PASSED`, `FAILED`, `IGNORED`, or `SKIPPED`.
- `link`: link to detailed analysis in the source tool.

The two required fields per Code Insights documentation are **`annotation_type`** and **`summary`**. `path` and `line` are **optional**: tools can therefore record findings at the report or file level without pinning to a specific line.

### 6.2. Annotation JSON Example

```json
{
  "external_id": "securityscan-a1b2c3d-001",
  "annotation_type": "VULNERABILITY",
  "summary": "Missing expiration check for access token",
  "details": "Validate exp before accepting the token and add expiration tests.",
  "severity": "HIGH",
  "result": "FAILED",
  "path": "src/auth/token.ts",
  "line": 42,
  "link": "https://scanner.example.invalid/findings/001"
}
```

This JSON is **not a human-written code review comment**. It is finding data from a tool, rendered by Bitbucket when the corresponding report, commit, and path match. Reviewers can still create an **inline comment/task** to ask the author to address it: an annotation does not automatically create a task or set **Changes requested** status.

### 6.3. Display Locations and Limits

- In the PR, open **Files changed** and view annotation labels on the diff, either at the **line** or **file** level.
- In the sidebar/report view, open the Report card to view a summary of annotations posted by the tool.
- Under **PR Settings → Show → Annotations**, you can toggle annotation display on/off; or use **More options → Hide annotations** if supported by the UI.
- When a tool supplies a `path`/`line` from an older commit, a renamed file, or a line outside the current diff, the annotation may not render at the line the viewer expects. Verify the commit ID and path first.

Limits per the REST API documentation: maximum **1,000 annotations per report**; the bulk POST endpoint permits up to **100 annotations per request**. Each finding needs a unique `external_id` within its appropriate scope to prevent overlapping data.

### 6.4. Annotations Do Not Always Point to New Code

Suppose a reviewer sees a warning marker on the line `return verify(token)`. That warning states that **the tool identified a potential issue** at this location in the scanned revision, but it does not prove the bug was introduced by **the current PR**. It may have existed before the branch was created. Check:

1. Which source commit revision does that line belong to?
2. Is it inside the PR's new changes, or is it a pre-existing issue?
3. Is the result a false positive?
4. Is there a test or evidence proving real impact?

Do not approve or decline based solely on severity numbers while ignoring scope, verification results, and business requirements.

## 7. When Do Reports and Build Statuses Seem to Conflict?

A PR can simultaneously have:

- `unit-tests = SUCCESSFUL`.
- `integration-tests = SUCCESSFUL`.
- Report `Dependency security scan = FAILED`.
- Two `HIGH` annotations in a dependency configuration file.

This is **not a data contradiction**: unit/integration tests ran successfully, while the scanner detected issues those tests do not inspect.

| Situation | Proper Interpretation | Recommended Action |
| --- | --- | --- |
| CI green, security report `FAILED` | Published builds/jobs succeeded; scanner has findings | Read report and annotations; confirm risk level and plan fixes. |
| CI `FAILED`, coverage report `PASSED` | Coverage met threshold, but another job failed | Open CI logs and fix the failing job; do not use passing coverage to override a failed build. |
| Report `FAILED` with no annotations | Summary report exists without line-level findings, or scanner did not send them | Read `details`, `data`, and scanner link; inspect integration. |
| `CRITICAL` annotation present, yet build status is green | Findings do not automatically alter build status | Check security policy; implement proper enforcement controls if blocking merge is required. |
| No report, Builds populated | CI ran, but no Code Insights report was posted | Inspect pipe/integration or Reports REST API calls. |
| Report on old commit, PR pushed a new commit | Report is tied to the older commit | Re-run scanner and post data to the **latest source commit**. |
| Annotated path/line not showing | Wrong `path/line`, different commit, or annotations hidden | Cross-check commit and file path, enable Annotations, and open the report. |

**Key rule:** A `FAILED` report alone does not imply merging is blocked. **Merge checks** are a separate mechanism; standard build conditions evaluate **build statuses** on the commit per configuration. If an organization wants to enforce security/coverage report outcomes, it must pick an official approach—such as having the pipeline **fail when a threshold is exceeded** and publish the corresponding build status, or using **custom merge checks** supported by its plan/integration. Never promise that turning on Code Insights alone suffices to block merges.

## 8. How to Review a PR Using All Three Layers of Signals

### 8.1. Reviewer Workflow

1. Open the right PR; verify **source/destination repository**, source branch, and **latest commit hash**.
2. Inspect **Builds** (or **Commits → Builds**) and open any `FAILED`/`INPROGRESS` jobs. Never rely only on a single summary icon.
3. Open **Reports**; read `report_type`, `result`, `details`, metrics, and dashboard links.
4. Under **Files changed**, enable **Annotations** and inspect findings associated with modified code areas.
5. For serious findings, open **View entire file**, check context, tests, data sources, and authorization.
6. If a real defect exists, leave an **inline comment** or create a **PR task** with reproduction/testing steps.
7. Cross-check the **merge checklist**, approvals, and branch restrictions on the target branch.
8. When the author pushes a new commit, verify **new build statuses/reports for the new commit**; old results do not replace a re-scan.

### 8.2. Priority Assessment Matrix

| Signal Type | Attention Level | Verification Questions |
| --- | --- | --- |
| Build failure | High | Which step failed, and is it related to PR code or infrastructure? |
| Security report `FAILED` | Very high | Is the code area reachable by untrusted users, or is it a false positive? |
| `CRITICAL` annotation | Very high | Does the finding directly involve new code or pre-existing code? |
| Sharp coverage drop | Medium–high | Are critical flows and error cases covered by tests? |
| `LOW` code smell | Context-dependent | Does it harm maintainability or mask a bug? |
| Report `PENDING` | Needs tracking | Has the tool finished running on the latest commit? |

Do not use annotation counts to compare code quality between two repositories with different scanner configurations. Differing thresholds, rules, scanned line counts, and scopes can make finding counts non-comparable.

## 9. Bitbucket Pipelines and External Tool Integration

### 9.1. Different Data Flows

```text
bitbucket-pipelines.yml
        |
        +--> unit tests job
        |       +--> pipeline status / commit build status
        |
        +--> dependency scan job
                +--> tool outputs scan results
                +--> upload report to Code Insights Reports API
                +--> upload findings to Annotations API
                +--> per policy: job exits nonzero if threshold exceeded

External CI (Jenkins/GitHub Actions/other environments)
        +--> post commit build status via Commit Status API
        +--> per integration: post separate reports/annotations
```

Bitbucket Pipelines can detect certain XML test results (such as JUnit/Surefire) and display them in the Pipelines UI, yet **does not by default turn every test result into a commit's Code Insights report**. If you want reports on PRs, use an appropriate pipe/integration or explicitly call the Reports API per vendor guidance. Avoid assuming that having `bitbucket-pipelines.yml` automatically produces reports.

### 9.2. Designing Report IDs and Annotation IDs

Choose a fixed `reportId` per tool on a commit, for example:

```text
reportId:     example-security-scan
annotationId: example-security-scan-001
commit:       a1b2c3d
```

The Reports API allows **PUT** to the same endpoint to update a commit's report. Therefore:

- Prefix with the system name to prevent collisions with reports from other applications.
- Do not substitute **branch name** for **commit hash** in the report endpoint.
- Do not mix annotations from multiple commits in a single upload.
- If a scan re-runs on a commit that already has a report, review rules for updating/deleting old annotations to avoid "ghost" findings.
- If the PR receives a new commit, re-scan and publish a report for that new commit.

### 9.3. API Endpoint Patterns for Reports and Annotations

Note that the `PUT/POST` requests below **modify data on Bitbucket**. Place them only in authorized CI with appropriate tokens/identities; do not test on production repositories solely for learning.

```text
# 1. Create or update a report for a commit
PUT /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}

# 2. Create or update a single annotation for a report
PUT /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}/annotations/{annotationId}

# 3. Upload multiple annotations (max 100 per request)
POST /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}/annotations

# 4. Read-only queries, safe when holding proper permissions and scopes
GET /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports
GET /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}/annotations
```

These endpoints use the host `https://api.bitbucket.org`. Read operations can be tested through an authenticated API explorer or company client. Creating/updating requires **repository access permissions and authentication/scopes matching the current API**; do not assume a read-only token permits writes in all cases.

### 9.4. Authentication and Security

Atlassian documents an **internal proxy** inside Pipelines at `localhost:29418` that injects authentication headers for the Reports API; pipes running in containers have a corresponding proxy address per the documentation. This is a Bitbucket-supported solution for the **Pipeline context**, not a public endpoint reachable from a personal machine.

For CI systems outside Bitbucket:

- Use least-privilege authentication and scopes, storing tokens in a secret store/secured variables.
- Never hardcode tokens into `bitbucket-pipelines.yml`, commits, URLs, or logs.
- Only publish links/reports if reviewers can legitimately access the data; avoid exposing customer data or vulnerability exploitation details.
- Use HTTPS when communicating with the API externally.
- Do not grant runners or webhooks broad permissions just to fetch reports; inspect the boundary between untrusted PR code and secrets.

## 10. Merge Checks and Code Insights: What Actually Enforces Merging?

Bitbucket lets you configure **merge checks** such as approval counts, successful builds on the latest commit, no failed/in-progress builds, and zero unresolved PR tasks. **Branch permissions** control who can merge. These rules are distinct from a Code Insights report's `PASSED/FAILED` outcome.

| Mechanism | Can Block Merge When Properly Configured? | Condition |
| --- | --- | --- |
| Branch permissions — Merge access via pull requests | Yes | Actor is not in a permitted merge group. |
| Merge check requiring successful builds | Yes, when enforcement is supported and enabled | Build status on the **latest commit** does not satisfy the check. |
| Code Insights report `result=FAILED` | **Not automatically** | To block based on analysis results, integrate logic into CI or an appropriate custom check. |
| Annotation `severity=CRITICAL` | **Not automatically** | Reviewers must evaluate; additional policy is needed to enforce. |
| Unresolved PR tasks | Yes, if the corresponding merge check is required | Task remains open. |
| CI job fails because scanner returns nonzero exit code | Yes, via build check | Must post status on the right commit and enable appropriate enforcement. |

In Bitbucket Cloud, an **advisory-only** merge check configuration can show a warning while permitting authorized users to proceed. On supported plans such as **Premium**, enabling **Prevent a merge with unresolved merge checks** enforces unmet checks. Before claiming a policy is "enforced," verify the **current plan, enforcement setting, destination branch, latest commit status**, and test results.

**Example:** A scanner generates a `SECURITY / FAILED` report, yet Pipelines still returns `SUCCESSFUL` because the script only logged errors and exited with code 0. The "1 successful build" merge check can still pass despite the security report failure. To make the pipeline fail on thresholds, the script must check scanner results and return a proper failure exit code—not merely change the `result` string in the Code Insights report.

## 11. Troubleshooting Common Issues

| Symptom | Likely Cause | How to Check |
| --- | --- | --- |
| PR shows Builds, but **Reports is empty** | Pipe/integration not installed or Reports API not called | Check report publishing step, `reportId`, commit hash, and API response. |
| Report appears, but has no annotations | Tool only created the report, findings were not uploaded, or zero findings | Check annotation endpoint, JSON, and source data. |
| Annotations exist in report, but missing on diff | Annotations hidden, wrong path/line, stale commit, or line outside diff | Enable Annotations, check full file, latest commit, and path. |
| Build green, but report `FAILED` | CI and scanner evaluate **two different things** | Read CI logs and report; verify scanner thresholds/exit code. |
| PR missing build status despite external CI running | Status posted to wrong commit or wrong source branch `refname` | Verify commit ID, key, branch, API response, and token permissions. |
| `GET` returns 401/403 | Invalid token, missing scope, or lacking repo permission | Verify auth/scopes per API docs; never print tokens into logs. |
| `GET` returns 404 for report | Wrong commit/repo/report ID or unauthorized | Check exact repository slug, hash, ID; verify private repo permissions. |
| `PUT` report errors with 400 | JSON missing required fields or invalid type/result enum | Verify `title/details/report_type` and data types for each metric. |
| `POST` annotations fails due to count | Exceeded 100 findings/batch, duplicate IDs, or invalid JSON | Batch up to 100, ensure unique `external_id` and `annotation_type/summary`. |
| Annotation warning appears on wrong line | `path` does not match revision or file was renamed | Tie report to right commit; update path and line per revision. |
| Re-scanned report still displays old numbers | Scan re-ran on different commit or wrote to wrong `reportId` | Compare hash in API URL, report timestamp, and source branch. |
| Merge still proceeds despite `FAILED` report | Report does not create a merge check, or build check is not enforced | Inspect scanner/CI policy, merge checks, and workspace enforcement. |

**Recommended troubleshooting order:** (1) Right repo and commit? → (2) Did the tool actually send status/report/annotations? → (3) Did the API respond successfully? → (4) Do reports/annotations exist via GET? → (5) Is the UI hiding annotations? → (6) Are merge checks configured and enforced?

## 12. Practice Exercise: Reading Three Signal Layers

### Scenario

PR `#36` in repository `nhom-san-pham/api-service` proposes merging `feature/login` into `main`. The latest commit is `a1b2c3d`. The system reports:

```text
COMMIT BUILD STATUSES
  ci-unit-tests         SUCCESSFUL
  ci-integration        SUCCESSFUL

CODE INSIGHTS REPORTS
  Security scan         FAILED
  Code coverage         PASSED (74%)

Security scan ANNOTATIONS
  HIGH   src/auth/token.ts:42  Missing exp check before accepting token
  LOW    src/auth/log.ts:18    Log may print excessive data
```

You are assigned to review before the PR enters the protected `main` branch.

### Exercise A — Identify Data Types

Fill in the table:

| Item | Which Type? | Attached to Which Object? |
| --- | --- | --- |
| `ci-unit-tests SUCCESSFUL` | ... | ... |
| `Security scan FAILED` | ... | ... |
| `src/auth/token.ts:42 HIGH` | ... | ... |
| `Coverage 74%` | ... | ... |

**Answer:** The first row is a **build status attached to the commit**. The second row is a **report with result FAILED**, attached to commit/report ID. The third row is an **annotation belonging to the Security report**, with path/line and severity. The fourth row is a **metric inside the Coverage report**, not a build status unless separately posted as a commit status.

### Exercise B — Read the PR as a Reviewer

1. Verify that the source branch and commit `a1b2c3d` match the revision under review.
2. Open Builds to verify whether unit/integration tests ran on the latest commit.
3. Open Reports, read the Security report and Coverage report, and check the scanner's evaluation criteria.
4. Enable Annotations in **Files changed**, open `token.ts` line 42 and `log.ts` line 18 (or view the report if lines are outside the diff).
5. Read the full token-verification function and its tests; look for evidence of accepting expired tokens.
6. For confirmed issues, create a comment/task specifying path, risk, reproduction steps, and a request for tests or logic fixes.
7. Check merge policy: is the build check required, does the scanner fail CI, and is enforcement enabled?
8. After the author pushes a new commit, require re-scanning/re-testing **on the latest commit** before approving.

### Exercise C — Propose a Policy

The team wants "PRs cannot merge if the scanner reports HIGH or higher vulnerabilities." Propose a mechanism:

- Define scanner thresholds and acceptable false-positive criteria.
- CI job checks finding counts against thresholds and returns a **failure exit code** when unmet.
- Publish the **build status to the right commit** so the build merge check sees it.
- Send **Code Insights reports/annotations** so reviewers see line-level details.
- Configure a **required merge check** on the target branch in a supported plan; verify permissions and enforcement with a test PR.

Key takeaway: **Never just set `result=FAILED` on a report and assume Bitbucket automatically blocks merges.** Reports are review evidence; policies need dedicated enforcement mechanisms.

### Proposed Review Record

```text
Workspace / repository: [exact repository]
PR / destination branch: [PR ID] / [branch]
Latest source commit: [hash]
Build statuses: [key, state, commit, URL if permitted]
Code Insights reports: [ID, report_type, result, timestamp]
Key annotations: [path, line, severity, summary]
Cross-checked: [tests, diff, scanner dashboard]
Merge checks: [conditions currently enforced]
Conclusion: [Pass / Needs changes / Insufficient evidence]
Action items: [tasks/reviewer/conditions to re-check]
```

Do not include tokens, logs containing secrets, or customer data in the review record.

## 13. Self-Check Questions

1. Does a `SUCCESSFUL` commit status mean the same as a `PASSED` Code Insights report?
2. Why can a report exist without any annotations?
3. Are `path` and `line` mandatory for an annotation?
4. How many annotations can be created per report, and what is the maximum per bulk POST?
5. Why must reports be attached to a **commit hash** rather than just a branch name?
6. If Bitbucket Pipelines has test XML files, do Code Insights reports appear automatically?
7. When annotations do not appear in Files changed, what should you inspect?
8. Why does a `FAILED` report not block a PR merge by default?
9. If the security scan job fails internally but the script returns exit code 0, will a build-status-only merge check catch the risk?
10. What should you do when a PR receives a new commit after the previous security scan?

## 14. Completion Checklist

- [ ] I can distinguish **build status**, **Code Insights report**, and **annotation**.
- [ ] I know the three endpoint groups: Commit statuses, Reports, and Report annotations.
- [ ] I can read `key/state` on builds and `report_type/result/data` on reports.
- [ ] I understand annotations can include path/line, though they are optional.
- [ ] I know how to open Builds, Reports, Files changed, and toggle Annotations in a PR.
- [ ] I know reports can display metrics and annotations; build statuses do not hold line-level findings.
- [ ] I recognize scenarios where CI is green but a report fails and how to investigate each signal separately.
- [ ] I remember the limits of 1,000 annotations/report and 100 annotations/bulk POST.
- [ ] I know new commits require new builds/scans and must be verified against the latest source commit.
- [ ] I understand Code Insights results do not automatically create mandatory merge checks.
- [ ] I know how to integrate scanners into CI and enforce policies without granting excessive permissions.
- [ ] I do not publish secrets, sensitive internal paths, or customer data in reports.

Code Insights delivers value when teams **clearly separate CI execution state, analysis conclusions, and finding locations**. This enables reviewers to read signals in proper context, file evidence-backed remediation tasks, and coordinate branch permissions, merge checks, Bitbucket Pipelines, and webhooks/runners safely before release.

## Official References

- [Code Insights — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/code-insights/)
- [Bitbucket Cloud REST API: Commit statuses — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commit-statuses/)
- [Bitbucket Cloud REST API: Reports and annotations — Atlassian Developer](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-reports/)
- [Check build status in a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/check-build-status-in-a-pull-request/)
- [Review code in a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/)
- [Convert Pipelines test reports into PR Code Insights reports — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/convert-bitbucket-pipeline-test-reports-into-pull-requests-code-insight-reports/)
- [Integrate your build system with Bitbucket Cloud — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/integrate-your-build-system-with-bitbucket-cloud/)
- [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
