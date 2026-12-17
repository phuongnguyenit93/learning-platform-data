# Linking Check Results to Merge Checks

A pull request (PR) can have enough approvals yet still contain security vulnerabilities, failing tests, or code quality defects. **Code Insights** brings automated check outputs into the Bitbucket UI so reviewers know **what the issue is, where it sits, and on which commit**. **Merge checks** determine which conditions must be met before merging a PR is permitted. The two mechanisms **are related yet not identical**: a red report appearing in the UI **does not guarantee** the system will block merging.

This lesson belongs to the **Code Insights** chapter of the **COLLABORATION_BITBUCKET** module, where learners collaborate across workspaces, Git repositories, permissions, branches, pull requests, and code reviews while using merge checks, Bitbucket Pipelines, webhooks, runners, and security policies to govern code changes and team releases.

> **Most important point (December 2026):** **Bitbucket Cloud** provides **Code Insights reports/annotations** via integrations or the REST API, whereas built-in merge checks evaluate **approvals, tasks, build status**, and similar conditions. To block merges based on code scan outcomes in Cloud, **translate the result into a build status/CI outcome** and enable the matching merge check, or deploy a **Forge custom merge check**; verify plan and enforcement settings. **Bitbucket Data Center** provides **Code Insights merge checks** directly on **report key**, **report result**, and **annotation severity**. Never apply Data Center menu instructions to Cloud.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the relationships among **Code Insights report**, **annotation**, **commit status**, **Pipelines build**, and **merge check**.
2. Distinguish the Code Insights–merge checks mechanisms on **Bitbucket Cloud** vs. **Bitbucket Data Center**.
3. Read Code Insights reports/annotations in a PR and determine which **commit SHA** the results belong to.
4. Describe how CI tools submit reports and annotations to Code Insights via the Cloud API.
5. Connect test/analysis results to **build status** and **built-in merge checks**, including Premium enforcement to block merges.
6. Explain when a **custom Forge merge check** is needed instead of counting successful builds.
7. Configure **Data Center Code Insights merge checks** using report key/status/annotation severity.
8. Test pass/fail, missing reports, stale results, and findings outside the diff, diagnosing insecure configurations.

## 2. Why Surface Automated Check Results in Code Review?

In practice, a review cycle may involve:

- **Static analysis**: catching code smells, potential bugs, coding style rules.
- **Security scanning / SAST**: detecting SQL injection risks, sensitive data handling, dangerous dependencies.
- **Unit/integration tests**: verifying functionality on the proposed commit.
- **Coverage/quality metrics**: displaying coverage percentage, new issue counts, quality thresholds.
- **Build/artifact links**: pointing to CI logs, HTML reports, build outputs, and test evidence.

If developers leave results buried in Jenkins/Bamboo logs or the Pipelines console, reviewers must leave the PR to hunt for them. Code Insights places the **summary** and **finding locations** right where reviewers read the diff.

However, distinguish two questions:

1. **Can we see the problem?** Code Insights reports/annotations answer this.
2. **Will the server reject merging while the problem remains unresolved?** Merge checks and branch permissions decide this.

**Never infer (2) from (1).** A report with `result: FAILED` does not mean a `FAILED` build status was created.

## 3. Data Objects Easily Confused

| Object | Content/Source | Effect | Automatically Blocks Merge? |
| --- | --- | --- | --- |
| **Code Insights report** | Outcome of one scan on a commit, including title, type, result, metrics, and link | Gives reviewers a summary | **Not by default** |
| **Code Insights annotation** | A finding inside a report, optionally attached to file/line/severity | Highlights issue in diff/file | **Not by default** |
| **Commit/build status** | `SUCCESSFUL`, `FAILED`, `INPROGRESS`, etc. of a build on a SHA | Input data for build merge checks | Can **help block** if the check is enforced |
| **Pipeline step result** | Success/failure of a Bitbucket Pipelines job | Reports build status and CI outcome | Depends on merge check and policy |
| **Built-in merge check** | Minimum successful builds, approvals, unresolved tasks, etc. | Evaluates pre-merge checklist | **Cloud Premium** can enforce; Free/Standard warn |
| **Forge custom merge check** | Custom app-defined logic returning pass/fail | Evaluates conditions beyond built-ins | Cloud Premium: `required` can block |
| **Data Center Code Insights merge check** | Configured report key, result, annotation severity | Applies conditions directly to Code Insights reports | **Yes**, when rule applies and is unmet |
| **Branch restriction** | Restricts who can write/push/merge | Prevents unauthorized branch updates/merges | Does not replace quality checks |

### Example PR with Divergent Signals

~~~text
Repository: shop-team/checkout-api
PR        : feature/PAY-247-discount -> main
Commit SHA: abc1234... (example)

Code Insights:
  Report: security-scan
  Result: FAILED
  Annotations: 1 Critical, 2 High

Build/Commit status:
  QUALITY-GATE: SUCCESSFUL   <-- wrong if scanner genuinely failed
  UNIT-TESTS : SUCCESSFUL

Built-in merge check:
  Minimum successful builds >= 1
~~~

If the CI system **falsely reports `SUCCESSFUL`** despite the scanner finding vulnerabilities, the build merge check may consider itself satisfied. What needs fixing is the **quality gate logic and build status emission**, not merely the report color.

## 4. Diagram Connecting Check Results to Merge Conditions

~~~mermaid
flowchart TD
    A["Developer pushes source branch"] --> B["CI/Pipelines runs tests and scanner"]
    B --> C["Publish Code Insights report + annotations to commit SHA"]
    B --> D["Post build/commit status per quality gate"]
    C --> E["Reviewer views Reports and inline annotations"]
    D --> F["Built-in successful builds merge check"]
    E --> G["Code review and finding triage"]
    G --> H["Approvals, tasks, changes requested"]
    F --> I{"Cloud: Premium enforcement enabled?"}
    H --> I
    I -->|"No"| J["Warning only; permitted users can still merge"]
    I -->|"Yes"| K["Block merge while checks remain unresolved"]
    C --> L["Optional: Forge custom check reads report outcome"]
    L --> M["Premium required custom check"]
    M --> K
~~~

**On Data Center**, the connection differs: **report/annotations → Code Insights merge check at repository/project level → block merge if unmet**. Data Center does not use Cloud Premium toggles or Cloud Forge custom merge checks for this rule.

## 5. Viewing Code Insights in Bitbucket Cloud

### 5.1. Prerequisites for Data to Appear

- A Bitbucket Cloud account and an associated PR or pipeline.
- A tool submitting Code Insights **via an integration/pipe or the Reports REST API**.
- User permissions to view the repository and PR per actual access controls.
- Reports sent to the **exact repository and commit SHA** under review.

Atlassian notes that without a configured integration/pipe, the **Reports** page may have no reports. **Bitbucket Pipelines does not automatically turn arbitrary log lines or test files into Code Insights reports.** Pipelines' **Tests** experience is also distinct from reporting through the Code Insights REST API.

### 5.2. Reading Reports in the PR UI

1. Open **workspace → repository → Pull requests → PR** to inspect.
2. Verify **source/destination** and the latest commit on the source branch.
3. Select **Reports** in the PR left navigation, or the Reports card in the right sidebar (depending on UI layout).
4. Inspect the title, report type, pass/fail status, metrics, details, and scanner origin link.
5. Open **Files changed/Diff** to view annotations at matching files/lines when valid location data exists.
6. Verify the scanner/report name and commit SHA; results on older commits do not prove the new commit passed.

If a report exists yet inline annotations do not appear, check:

- Whether the PR displays the right diff and the annotation has a **valid file/line location**.
- Whether **Show → Annotations** under Settings or **Hide annotations** under More options is toggled off.
- Whether the finding pertains to an edited file; annotations without line coordinates can live in Reports instead of on the diff.

### 5.3. Reading Pipeline Reports

1. Open **Pipelines** in the repository.
2. Select the pipeline/build matching the source branch and SHA.
3. If the build uploaded Code Insights reports, click the **reports** link in the pipeline details section.
4. Inspect the source report and scanner logs when cross-checking errors.

**Displayed reports are only evidence that a tool emitted output.** Reviewers must still evaluate vulnerabilities, fixes, and the final commit's run status.

## 6. Code Insights Report and Annotation Structure in Cloud

### 6.1. Reports Attach to Commits, Not Directly to Branches

The Cloud Code Insights REST API places reports at:

~~~text
PUT /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}
~~~

Where:

- `workspace` and `repo_slug` identify the target repository.
- `commit` is the exact SHA (use the full SHA to avoid ambiguity).
- `reportId` is a unique ID for a report **within that commit**.
- `title` is the report heading and `details` is a short summary.
- `report_type` specifies the category, e.g., `SECURITY`.
- `result` can be `PASSED` or `FAILED` per the report.
- `data` holds metrics displayed to reviewers.

**Simulated** payload example produced by a security scanner:

~~~json
{
  "title": "Checkout security gate",
  "details": "Detected 1 Critical vulnerability on scanned commit",
  "report_type": "SECURITY",
  "reporter": "team-security-scanner",
  "result": "FAILED",
  "data": [
    {
      "title": "Critical findings",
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
~~~

**This is a Code Insights report.** `"result": "FAILED"` in JSON **does not automatically create** a failed build status.

### 6.2. Annotations Explain Location and Severity

Each annotation belongs to a report and describes a finding such as a bug, vulnerability, or code smell. Example:

~~~json
{
  "external_id": "scanner-PAY247-001",
  "annotation_type": "VULNERABILITY",
  "summary": "Input is not validated before constructing query",
  "details": "Replace direct string concatenation with parameterized queries",
  "severity": "CRITICAL",
  "result": "FAILED",
  "path": "src/payment/query.ts",
  "line": 42
}
~~~

Values defined in the Cloud REST API include:

| Field | Meaning |
| --- | --- |
| `external_id` | Stable ID for uploading/updating the finding; prefix by scanner |
| `annotation_type` | `VULNERABILITY`, `CODE_SMELL`, or `BUG` |
| `summary` | Brief issue summary |
| `details` | Context and remediation guidance |
| `severity` | `CRITICAL`, `HIGH`, `MEDIUM`, or `LOW` |
| `result` | `PASSED`, `FAILED`, `IGNORED`, or `SKIPPED` |
| `path`, `line` | Scanned file location and line number, if identifiable |

Atlassian limits each report to **1,000 annotations**; the bulk POST endpoint accepts at most **100 annotations per request**. Never trim critical findings just to make a report look "green"; when exceeding thresholds, summarize counts clearly and link to full output in the scanner system.

**Not every finding can be placed directly on the diff.** A scanner may flag an untouched file, a binary file, a shifted line, or an imprecise location. In those cases, read **Reports** and the original scanner output instead of looking only at inline markers.

## 7. Uploading Code Insights via the Cloud REST API

This is the common integration flow when using external scanners or custom CI steps. Examples use a **valid token for an integration account** supplied via a secret manager; do not run against production repositories without authorization.

### 7.1. Uploading a Report

Suppose CI sets the following variables:

~~~text
BB_WORKSPACE  = shop-team
BB_REPO_SLUG  = checkout-api
BB_COMMIT     = full SHA scanned by the scanner
BB_TOKEN      = token from secret manager (never log)
~~~

Bash command example:

~~~bash
curl --fail-with-body --silent --show-error \
  --request PUT \
  --url "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO_SLUG/commit/$BB_COMMIT/reports/security-quality-gate" \
  --header "Authorization: Bearer $BB_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{
    "title": "Checkout security gate",
    "details": "Scan result per commit SHA",
    "report_type": "SECURITY",
    "reporter": "team-security-scanner",
    "result": "FAILED",
    "data": [
      {"title": "Critical findings", "type": "NUMBER", "value": 1}
    ]
  }'
~~~

**Compatibility note:** Depending on the installed `curl` version, `--fail-with-body` may not exist; use `--fail --silent --show-error` and check the corresponding HTTP status. In PowerShell, line continuations and the `curl` alias differ from Bash; use `curl.exe` or an appropriate HTTP client.

If the endpoint returns **401/403/404/400**, do not treat the report as posted. Check the token, repository, SHA, scope, and JSON before retrying. Creating/updating via `PUT` lets you update **the same `reportId` on the same commit**; never arbitrarily overwrite another integration's report.

### 7.2. Uploading Annotations to a Report

After creating the report, use:

~~~text
PUT /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}/annotations/{annotationId}
POST /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}/annotations
~~~

Bulk example with one annotation:

~~~bash
curl --fail --silent --show-error \
  --request POST \
  --url "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO_SLUG/commit/$BB_COMMIT/reports/security-quality-gate/annotations" \
  --header "Authorization: Bearer $BB_TOKEN" \
  --header "Content-Type: application/json" \
  --data '[
    {
      "external_id": "scanner-PAY247-001",
      "annotation_type": "VULNERABILITY",
      "summary": "Parameterize database query",
      "severity": "CRITICAL",
      "result": "FAILED",
      "path": "src/payment/query.ts",
      "line": 42
    }
  ]'
~~~

Verify actual limits and update models against [Bitbucket Cloud REST API — Reports](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-reports/). The reports API is distinct from the commit/build status API; the two data types **use separate endpoints**.

### 7.3. Notes When Running Inside Pipelines

Atlassian documents a Pipelines proxy for calling the Reports API without declaring extra tokens in certain supported pipeline environments. **Do not assume this works identically across every runner/container**; proxy URLs and authentication vary between pipeline step environments and Docker pipes. For external apps/CI, use Bitbucket Cloud REST API-supported authentication with minimal repository scope.

**Never embed Bearer tokens in repositories, PR comments, commit messages, or logged commands.** Never call APIs to spoof results and bypass quality gates.

## 8. Why Doesn't a FAILED Code Insights Report Block Merging Automatically in Cloud?

In Bitbucket Cloud, Code Insights docs cover **reports, annotations, and metrics**; built-in merge checks docs list approvals, tasks, successful builds on the **last commit**, behind status, and similar conditions. **There is no default built-in rule "Code Insights security report must be PASSED"** in the documented Cloud built-in checks.

Consequences:

- A `FAILED` report still displays to reviewers, yet **no built-in rule reads that `result` directly to block merging**.
- A `CRITICAL` annotation can appear beside a code line, yet **does not automatically become an "unresolved PR task"** or count toward build checks by default.
- If a scanner finds bugs while the pipeline still exits 0 and records commit status `SUCCESSFUL`, the built-in build check can **pass falsely**.
- On **Cloud Free/Standard**, built-in merge checks only **warn**; **Premium + enabling "Prevent a merge with unresolved merge checks"** is required to enforce.
- Even on **Premium**, configuring a threshold without turning enforcement on may still act only as a **warning**.

**Two valid connection approaches on Cloud:**

| Approach | How It Works | When to Choose? |
| --- | --- | --- |
| **A. Build/commit status + built-in successful-build merge check** | Scanner decides quality gate; build is `FAILED` if unmet; merge check requires successful builds on last commit | Fits teams already running Pipelines/Jenkins/Bamboo with straightforward check thresholds |
| **B. Forge custom merge check** | App evaluates Code Insights reports or source data directly and returns a dedicated PR check result | When checking **exact report IDs**, severity thresholds, multi-scanner policies, or complex rules |

Both approaches require verifying **branch scope, permissions, and plan-based enforcement**. Never choose between them based solely on whether a report UI turns red or green.

## 9. Approach A (Cloud): Connecting Scanners to Build/Commit Status

### 9.1. The Quality Gate Must Make Real Decisions

Suppose the team agrees on:

~~~text
SECURITY-GATE criteria:
  0 new CRITICAL vulnerabilities
  0 new HIGH vulnerabilities without approved exception
  Scanner must finish on the PR's exact commit
  Scanner infrastructure errors must never be treated as PASSED
~~~

CI executes:

1. Run the scanner on the source commit.
2. Read findings and evaluate **pass/fail** against policy.
3. Publish **Code Insights reports/annotations** so reviewers understand why.
4. Report a **commit/build status** matching the gate decision.
5. Ensure the pipeline step **exits nonzero when the gate fails** (if using Bitbucket Pipelines and wanting the job to reflect failure).
6. If the scanner **cannot run**, emit an error/failure status under a fail-closed policy; never mark `SUCCESSFUL` merely because uploading the report succeeded.

**Specifically:** HTTP PUT report upload succeeding proves only that data was uploaded; it **does not** mean the scanner passed.

### 9.2. Using Bitbucket Pipelines Results

Minimal example for a Node.js project with `package-lock.json`, `npm test`, and `npm run lint` scripts:

~~~yaml
image: node:22

pipelines:
  pull-requests:
    '**':
      - step:
          name: PR quality gate
          script:
            - npm ci
            - npm run lint
            - npm test
~~~

In this config, when a command **fails**, the pipeline step transitions to failed per Pipelines behavior. The **successful builds for last commit** merge check can consume this build status. **However, the YAML above does not upload any Code Insights report**; to get reports/inline annotations, install a pipe/integration or call the Reports API per Section 7.

When using custom scripts to scan and upload reports, ensure **the scan step's failure is not masked** by a trailing exit-0 command. Avoid patterns like:

~~~bash
# WRONG if you want a fail-closed quality gate:
security-scanner || true
upload-report-command
echo "CI complete"
~~~

In that broken example, the pipeline can finish **successfully** even when the scanner fails. Capture the true exit code, upload the report where possible, and exit with failure when the quality gate fails.

### 9.3. External CI Integration via the Commit Status API

Outside Pipelines, Jenkins/Bamboo or other CI tools can post build results to Bitbucket Cloud:

~~~text
POST /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/statuses/build
~~~

Simulated payload when the scanner fails:

~~~json
{
  "key": "SECURITY-GATE",
  "state": "FAILED",
  "name": "Security quality gate",
  "description": "1 Critical finding; see Code Insights report",
  "url": "https://ci.example.org/builds/247",
  "refname": "feature/PAY-247-discount"
}
~~~

Per the Cloud REST API, set `refname` to the **PR's source branch** when associating commit status with that PR. Use the job's real SHA; never send status to `main` and expect it to apply to the feature PR. Keep a stable `key` (such as `SECURITY-GATE`) to update the same check on a commit instead of creating conflicting statuses.

Illustrative POST using an authorized token:

~~~bash
curl --fail --silent --show-error \
  --request POST \
  --url "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO_SLUG/commit/$BB_COMMIT/statuses/build" \
  --header "Authorization: Bearer $BB_TOKEN" \
  --header "Content-Type: application/json" \
  --data '{
    "key": "SECURITY-GATE",
    "state": "FAILED",
    "name": "Security quality gate",
    "description": "1 Critical finding",
    "url": "https://ci.example.org/builds/247",
    "refname": "feature/PAY-247-discount"
  }'
~~~

**Never run this command with fake results on a live production PR**; posting false statuses corrupts quality control signals. To flip to success, only an integration verifying clean results may emit `SUCCESSFUL` on the **right commit**. See [REST API — Commit statuses](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commit-statuses/).

### 9.4. Avoiding Build-Count Loopholes

**Minimum number of successful builds = 1** evaluates **build count and status**, not a specific check named **SECURITY-GATE**. If a PR has:

~~~text
UNIT-TESTS   : SUCCESSFUL
SECURITY-GATE: FAILED
~~~

with **no failed builds** on the last commit enabled, the merge check detects the failed build. However, if **SECURITY-GATE is never sent** and only `UNIT-TESTS` succeeds, the "1 successful build" check can **pass** even though the security scan never ran. That is a **quality-gate design loophole**.

To enforce that **a specific scanner is mandatory**, consider:

- Combining essential checks into one **required CI quality-gate pipeline** that fails if any component fails.
- Using a **Forge custom merge check** to verify that a specific report/build key exists and passed.
- Applying **branch restrictions** to narrow paths that bypass PRs and limit bot/service account rights.
- Handling cases where CI is skipped, times out, loses its token, never runs, or fails to report (**missing must never be treated as pass**).

## 10. Configuring Built-In Merge Checks on Bitbucket Cloud

Suppose a team wants to enforce the following conditions on `main`:

~~~text
Repository: shop-team/checkout-api
Target branch: main
Approvals: minimum 2
Unresolved tasks: 0
Changes requested: 0
Successful builds on last commit: >= 1
Failed/in-progress builds: none allowed
~~~

### Configuration Steps

1. Sign in as a **repository admin** on the target repository.
2. Open **More actions (…) → Settings** in the repository.
3. Under **Workflow**, open **Branch restrictions**.
4. Create or edit the rule applying to **branch `main`** (or policy pattern).
5. Configure **Merge checks**: Minimum approvals, No unresolved PR tasks, No changes are requested.
6. Enable **Minimum number of successful builds for the last commit** with the desired threshold, plus requiring no failed/in-progress builds per the UI.
7. **If the workspace is on Premium and you want to block merges:** enable **Prevent a merge with unresolved merge checks**.
8. Save and reopen the rule to verify the **exact branch/pattern** and saved settings.
9. Under **Branch permissions**, restrict **direct push/Write access** to `main` and define the **Merge via pull requests** group.
10. Test a PR in a training repository to confirm checks behave as expected.

### Plan Differences

| Environment | FAILED Code Insights Report | FAILED Build Status / Unmet Check | Merge Behavior for Permitted Users |
| --- | --- | --- | --- |
| **Cloud Free** | Report displayed | Built-in merge check warns | Can **merge despite warning** |
| **Cloud Standard** | Report displayed | Built-in merge check warns | Can **merge despite warning** |
| **Cloud Premium, enforcement off** | Report displayed | Unmet check displays warning | Not strictly blocked by built-in check |
| **Cloud Premium, enforcement on** | Report displayed | Unmet check per config | **Blocks PR merge** until resolved |
| **Premium + Forge required custom check** | App can inspect report per custom logic | Required check unmet | **Blocks PR merge** per custom check result |

**Critically:** Premium **does not automatically convert a `FAILED` Code Insights report into a built-in check failure**. The table assumes **properly wired build/merge checks**. An isolated `FAILED` report remains informational unless wired through CI/custom checks.

## 11. Approach B (Cloud): Custom Forge Merge Check Reading Reports

When the business rule is **"block merging if the `security-quality-gate` report on the last commit is missing or has CRITICAL findings,"** counting successful builds is insufficient. You can build or install an **Atlassian Forge custom merge check**.

### 11.1. Processing Concept

~~~text
1. App receives PR context and current source commit SHA.
2. App fetches the Code Insights report for the exact repo, commit, reportId.
3. If report is missing/pending -> NOT PASSED per policy.
4. If report.result == FAILED -> FAIL.
5. If any CRITICAL annotation exists in policy scope -> FAIL.
6. If all conditions pass -> PASS.
7. App returns status to the custom merge check.
8. Premium + check marked "required" => system blocks merge until passing.
~~~

This is an **architectural model**, not source code for a Forge app. Any app must comply with Atlassian developer docs for APIs, manifest triggers, auth, scopes, and execution limits.

### 11.2. Configuring Once the App Is Available

1. **Workspace admin** installs the Forge app supporting custom merge checks from an organization-approved source.
2. Open **Workspace settings → Workflow → Custom merge checks** and **Enable**.
3. In the repository, open **Settings → Custom merge checks → Add check**.
4. Select the app/check and appropriate **target branch**.
5. If on **Cloud Premium** and wanting enforcement, mark it **required**.
6. Save and test PRs with **PASSED**, **FAILED**, **missing**, and **stale-SHA** reports.

On Premium, custom merge checks can be configured at the **project/workspace** level for broader policy enforcement; inherited required checks from higher levels cannot be arbitrarily disabled by child repositories. A check set to **not required** still runs and displays, **without blocking merges** on failure.

### 11.3. Pre-Merge and On-Merge

- **Pre-merge:** runs when a PR updates (e.g., new commit pushed or review status changes) and refreshes results before the user clicks Merge.
- **On-merge:** invoked during the Merge action; if required and failing, the merge does not complete.

**Do not assume every custom check runs immediately after a Code Insights report is uploaded**, because trigger timing depends on the Forge app's manifest/events. Design **re-evaluation when the scanner completes**, when the SHA changes, and before merging to avoid stale statuses.

## 12. Bitbucket Data Center: Direct Code Insights Merge Checks

Bitbucket Data Center includes **Code Insights** and a **Code Insights merge checks** section explicitly documented in Atlassian's **Checks for merging pull requests** guide.

Never use Cloud URL `api.bitbucket.org/2.0/.../reports` against Data Center: the self-managed platform uses different REST APIs, authentication, and base URLs depending on version. Use APIs/integrations built specifically for your **Data Center instance**.

### 12.1. Supported Rules

On Data Center, you can require before merging:

1. **A specific report must exist**.
2. That report must have an **appropriate status**, e.g., passing rather than failing.
3. The report must not add **annotations above a forbidden severity on the PR diff**.

Atlassian emphasizes: **annotations block merging only if they lie on the diff**. A finding on a line **not shown in the diff**, or in an untouched file, **does not automatically block under an annotation-on-diff rule** even though it appears in the report.

Therefore, if security policy requires **zero Critical findings across the entire repository**, do not rely solely on "no Critical annotations on diff." Add a condition requiring the **report itself to be `PASSED`** from a scanner that aggregates repository-wide findings, or adopt a stronger check mechanism.

### 12.2. Project-Level Configuration

Requires **project admin**:

1. Open the target **project** in Bitbucket Data Center.
2. Go to **Project settings → Code Insights**.
3. Enter the exact **report key** sent by the scanner; the key is usually shown in the **bottom-right corner of the report**.
4. Select **required report status** and **annotation severity** rules per policy.
5. Click **Add** to save the check.
6. Test with a sample PR in a project repository to verify the check applies.

### 12.3. Repository-Level Configuration

Requires **repository admin**:

1. Open the target repository.
2. Go to **Repository settings → Code Insights**.
3. Enter the corresponding report key (e.g., `security-scan` from the integration, **not an arbitrary title from documentation**).
4. Choose required status and annotation requirements.
5. Click **Add**.
6. Create a test PR and observe **Merge checks** when the report is missing, failed, and passed.

**Inheritance:** project policies can cascade to child repositories; depending on Data Center version, project admins can restrict repositories from overriding certain merge checks. Check which rules are actually in effect rather than assuming a repository-level "Disabled" setting always overrides project policy.

### 12.4. Report ID, Branches, and Diff

Verification example:

~~~text
Report key         : security-scan
Report state       : FAILED
Annotation severity: CRITICAL on new line in PR diff
Source             : feature/PAY-247-discount
Destination        : main

=> Code Insights merge check configured to require PASSED report
   or forbid CRITICAL annotations will block the merge.
~~~

However, if the report is missing, check whether a **rule requires the report to be present**. If a rule checks only annotations and the source happens to have none on the diff, "no annotations" **does not prove the scanner ran**. Verify both report presence and report status.

**Key difference:** Data Center Code Insights includes the concept of **effective/preview-merge diff**; annotation positions can shift when the destination branch also modifies the same file. If you see "possibly obsolete" or shifted line annotations, read the full report and compare commits/branches instead of assuming the defect vanished.

## 13. Cloud vs. Data Center: Comparing Merge Blocking

| Question | Bitbucket Cloud | Bitbucket Data Center |
| --- | --- | --- |
| Does Code Insights have reports and annotations? | **Yes** via integrations/REST API | **Yes** via its own integrations/API |
| Does a `FAILED` report automatically block merging? | **No** | **Not without a rule**; can block via Code Insights merge check |
| Built-in rules by report key and annotation severity? | **Not in the documented Cloud built-in checks** | **Yes**, Project/Repository settings → Code Insights |
| Common way to block on CI failure | Build/commit status + built-in merge check | Minimum successful/required builds, per policy |
| Mandatory enforcement of built-in checks by plan | **Cloud Premium** with Prevent a merge... enabled | Based on Data Center merge checks/license/version config |
| Inspecting a specific Code Insights report with custom logic | **Forge custom merge check**, required on Premium | Code Insights merge checks config or plugin |
| Do off-diff annotations fail an annotation-on-diff check? | No built-in check of this type | **No** per Atlassian's documented Data Center rules |
| Admin path | Settings → Branch restrictions / Custom merge checks | Project/Repository settings → Code Insights |
| Reports API | Bitbucket Cloud REST `/2.0/repositories/.../commit/.../reports` | Data Center instance's REST API |

Never apply **Cloud's Premium toggle** to Data Center; and never direct Cloud users to **Project settings → Code Insights merge checks** simply because you read Data Center docs.

## 14. End-to-End Workflow: From Scanner to Merged PR

**Context:** Team `shop-team` owns private repo `checkout-api` with protected target branch `main`. PR `feature/PAY-247-discount → main` requires:

- Two valid approvals.
- Zero Changes requested or unresolved blocking tasks.
- CI unit tests and security quality gate passing on the **last commit**.
- Zero new `CRITICAL` or `HIGH` vulnerabilities without an approved security exception.

### Stage 1 — Detection on Commit A

~~~text
Commit A: abc1234
CI unit tests: SUCCESSFUL
Scanner: 1 CRITICAL at src/payment/query.ts:42
Code Insights report security-quality-gate: FAILED
CRITICAL annotation: displayed in diff
Commit status SECURITY-GATE: FAILED
~~~

On **Cloud Premium enforced**, a properly configured build check blocks merging while `SECURITY-GATE` is `FAILED`. On **Free/Standard**, the merge checklist may only warn; authorized users must still follow policy and withhold merging.

If running **Data Center** with a Code Insights merge check targeting report key `security-quality-gate` or CRITICAL annotations on the diff, the configured check can also block merging.

### Stage 2 — Reviewer and Author Action

1. Reviewer inspects Reports and inline findings, reading the faulty code.
2. Reviewer leaves a comment/task specifying location, risk, and clear fix criteria.
3. If human blocking is needed, select **Request changes** where supported.
4. Author fixes using parameterized queries and adds tests.
5. Author commits and pushes to the source branch; the PR updates to **commit B**.

### Stage 3 — Re-Scanning on Commit B

~~~text
Commit B: def5678
CI unit tests: SUCCESSFUL
Scanner: 0 new CRITICAL/HIGH findings
Code Insights report on B: PASSED
Commit status SECURITY-GATE on B: SUCCESSFUL
Review: approvals satisfied per policy; tasks resolved
~~~

**Never reuse commit A's `PASSED` report** to claim commit B was scanned. If CI fails to emit reports/statuses for B, policy **must treat that as missing results**, never assuming green.

### Stage 4 — Final Verification Immediately Before Merge

1. Open the PR and verify the **latest commit SHA**.
2. Inspect the Code Insights report for that SHA and the scanner link.
3. Inspect **build statuses** for that SHA and check for running/failed jobs.
4. Verify approvals, tasks, Changes requested, conflicts, and branch permissions.
5. Merge only when checks genuinely pass and the actor is authorized.
6. Monitor webhooks/automation or Jira if workflow requires post-merge ticket updates.

## 15. Test Matrix for Connecting Code Insights and Merge Checks

Do not test on production `main`. Use a training repository and dedicated PR branch with clear account permissions; inspect the Merge checklist before confirming Merge.

| Scenario | Report | CI/Build | Cloud Premium Built-In Enforced | Data Center Code Insights Check (Exact Key) |
| --- | --- | --- | --- | --- |
| Scanner passes, CI passes | PASSED on new SHA | SUCCESSFUL | Can pass build check | Can pass report check |
| Scanner fails, CI fails properly | FAILED | FAILED | **Blocks** via build check | **Blocks** on report result/annotation violation |
| Scanner fails, yet CI falsely reports success | FAILED | SUCCESSFUL | **Risk of slipping past built-in build check** | Can block via report check |
| Report missing, CI quality-gate has no status | Missing | Missing or only another build green | May miss absent scanner if rule only counts 1 other build | Blocks if configured to require report present |
| Report PASSED on old SHA | Old SHA PASSED | No status for new SHA yet | Must not treat old build as passing | Must check current PR commit's report |
| CRITICAL outside diff | FAILED or finding present | Depends on scanner gate | Depends on CI/custom check | **Annotation-only diff rule may not block**; report-result check should fail |
| Scanner times out | Cannot produce report | CI must fail/not pass per policy | Blocks if gate reflects timeout | Blocks if rule requires report present/result |
| PR has two approvals, yet blocking task remains | PASSED | SUCCESSFUL | Blocks when task check enforced | Depends on configured review/task merge checks |

**The matrix does not mean checks turn themselves on.** Each row holds only when source SHA, report key, rules, permissions, and plan/version are configured accurately.

## 16. Troubleshooting Common Issues

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| PR shows no Reports | Integration missing, report sent to wrong SHA/repo, or lacking permissions | Check report API GET and PR source SHA |
| Report exists, no inline annotations | Annotations not uploaded, wrong path/line, or Show annotations disabled | Open Reports; check API and diff settings |
| Report shows FAILED, yet Cloud allows merge | Report not linked to build check | Use CI status/custom Forge check and configure enforcement |
| Cloud Standard has failed build, yet Merge stays clickable | Built-in merge checks only warn on Free/Standard | Note plan limitation; never claim server-enforced blocking |
| Cloud Premium still allows merge when check fails | Prevent a merge... not enabled, rule misses target, or status mismatch | Check plan, rule, branch, and toggle |
| Security scanner fails, yet Pipelines is green | Script masked error (`|| true`), successful upload exited 0 | Exit nonzero when gate fails; check logs and commit statuses |
| Build check passes even when SECURITY-GATE never ran | Check only counts one successful build from another job | Bundle gate in CI or use key-aware custom check |
| Report/CI green on old commit, missing on new commit | Scanner ran on prior SHA, pipeline trigger missing | Re-scan exact SHA; check latest commit statuses |
| PR shows build on branch only, unlinked to PR | Status sent to wrong SHA, repo, or missing `refname` | Send right source SHA and `refname` in commit status API |
| Report API returns 401/403 | Invalid token, missing scope, or lacking repo permission | Check auth, app scopes, secret rotation |
| Report API returns 400 | Invalid JSON/type/field or exceeded annotation limit | Compare against Reports API item counts/field values |
| Report API returns 404 | Wrong workspace/repo/SHA/reportId or lacking read access | Verify Git SHA and endpoint URL |
| Data Center lacks Code Insights merge check | Wrong version/permission or unconfigured | Verify license/version, Project/Repository settings |
| Data Center check fails to block CRITICAL | Finding outside diff or rule checks a different status | Check report result and annotation-on-diff; require PASSED report |
| Data Center report key mismatch | Used title instead of report key, or typo | Copy actual key from report and update setting |
| Report still fails after code fix | Stale scanner/report, didn't rerun, or updated wrong SHA | Scan current commit and update report with right ID |
| Custom Forge check missing on PR | App not installed/enabled, target branch mismatch, check didn't run | Workspace settings, Custom merge checks, manifest/triggers |
| Custom check fails, yet PR still merges | Check configured as `not required` | Premium: mark required if policy demands blocking |
| Account still pushes directly to main | Branch Write permissions allow non-PR updates | Restrict direct pushes and audit tokens/bots |

### Ordered Debugging Steps

1. Confirm **Cloud vs. Data Center** platform.
2. Confirm source/destination branches and **commit SHA** of the PR.
3. Verify the report **was created on that SHA**, along with report result and annotations.
4. For Cloud, check **commit/build status**; for Data Center, check **report key + Code Insights merge check**.
5. Check **branch restrictions**, Cloud plan, and **enforcement/required** settings.
6. Inspect actual CI/scanner output, especially cases where **report upload succeeded even though the scanner failed**.
7. Test with a training PR carrying an intentional test finding in a safe environment with zero real data.
8. Record evidence (without tokens/secrets) and fix the root cause instead of hiding warnings.

## 17. Security and Operational Risks

### 17.1. Do Not Trust Signals That PR Authors Can Spoof

If a pipeline executes arbitrary code from an untrusted fork/PR while holding a token authorized to **write commit statuses or reports**, malicious code could attempt to forge passing statuses. Therefore:

- Grant minimal permissions to scanner/CI integrations; never use workspace admin tokens for routine reporting.
- Protect secrets from PRs originating from forks/untrusted contributors.
- Never let PR-modifiable scripts emit `SUCCESSFUL` in place of a trusted scanner without isolation.
- For critical security gates, consider protected CI configurations, trusted scanner sources, and strict verification of source SHA/`refname`.
- Log/audit rule changes, token events, result publishers, and build statuses where possible.

### 17.2. Do Not Confuse "No Annotations Visible" with "No Vulnerabilities"

Missing annotations have many causes: scanner didn't run, report wasn't uploaded, finding is in an unchanged file, location cannot map onto diff, or annotations are hidden by user settings. Conclude **pass** only when the scanner returns a valid result and the quality gate evaluates the full approved scope.

### 17.3. Merge Checks Do Not Replace Branch Permissions

Even with enforced PR checks, anyone holding **direct Write/push** permission on the target branch can update Git refs without clicking Merge. Restrict direct pushes to `main`, audit bot/service accounts, and review admin permissions.

### 17.4. Fail Closed with an Incident Workflow

Scanner timeouts or offline runners must never turn into fake `PASSED` results. Yet if a mandatory check stalls all PRs due to an infrastructure outage, the team needs:

- An owner responsible for restoring scanner/runner/CI health.
- An approved, audited exception process scaled to risk level.
- Clear communication distinguishing "scanner could not run" from "code has a vulnerability."
- Discipline not to permanently disable rules or hand out broad Admin rights just to work around a short-term CI outage.

## 18. Controlled Practice Exercise

**Context:** You help administer training repository `training-security/order-api`. Two sample PRs target `main`. The goal is to explain and test connecting Code Insights to merge checks, without writing exploit scanner code.

### Part A — Observe Before Configuring

1. Open the training PR and inspect **Reports** and **Files changed**.
2. Record report key/ID, result, scan type, and commit SHA.
3. Cross-check **Pipelines/Builds**; check whether the scanner creates a build status on the exact SHA.
4. Determine how `main` is protected for Write/Merge access.
5. Identify Cloud Free/Standard/Premium **or** Data Center and its version.

### Part B — Cloud Quality Gate

1. Simulate a `FAILED` quality gate outcome in the training environment, emitting a Code Insights report via an allowed integration/test tool.
2. Ensure CI also posts **`FAILED`** for the security gate on the matching SHA.
3. Configure **successful builds on last commit** and branch restrictions for `main`.
4. If on Cloud Premium, enable **Prevent a merge with unresolved merge checks**.
5. Open the PR and verify the checklist flags the failure; on enforced Premium, merging must be blocked.
6. After fixing the test code and passing the scan, push a new commit; verify **report and status on the new SHA**.
7. Check approvals/tasks; do not Merge until permitted by the team.

### Part C — Data Center (If Your Organization Runs an Instance)

1. Retrieve the **report key** shown in the PR.
2. Under **Repository settings → Code Insights**, configure requirements for report presence, passing status, and severity rules per policy.
3. On a training PR, test missing report, FAILED report, and PASSED report.
4. Test one finding inside the diff and one outside the diff; note how the annotation-on-diff rule behaves differently.
5. Inspect project-level settings and inheritance rules.

### Verification Report Template

~~~text
Platform: Cloud / Data Center (version):
Cloud plan and enforcement (if applicable):
Repository / target branch:
PR ID and source SHA:
Report key / report result:
Critical/High annotation counts:
Commit/build statuses and SHA:
Active Merge checks rules:
Branch Write/Merge permissions:
Merge checklist result:
Warning or blocked?
Conclusion: quality gate blocking assured or not; rationale:
~~~

## 19. Self-Check Questions

1. On Cloud, does a Code Insights report with `result: FAILED` automatically block a PR merge?
2. Why must reports and build statuses be tied to the **current source commit SHA**?
3. Cloud Standard has minimum successful builds configured and a build fails: is this a warning or a mandatory block?
4. Does Cloud Premium enforce build checks immediately upon upgrading the plan?
5. A scanner fails, yet the CI script uses `|| true` to continue and the job ends green; where is the flaw?
6. Why might a "minimum 1 successful build" check fail to prove the security scanner ran?
7. When is a Forge custom merge check more suitable than the built-in successful builds check?
8. On which platform can you directly configure report key/severity in Code Insights merge checks?
9. On Data Center, does a CRITICAL annotation outside the diff automatically block under a rule checking only annotation-on-diff?
10. If a report fails to appear because the scanner timed out, should it be treated as `PASSED`?
11. A PR's required checks are green, yet a user can still push directly to `main`; is the system fully secure?
12. Are the report/annotation API and commit status API identical on Cloud?

### Reference Answers

1. **No.** Reports supply review data; you must connect CI/build status or custom checks to merge policies.
2. Because new code can differ from scanned code; an older SHA's status does not validate a new SHA's safety.
3. **Warning**, because Free/Standard do not enforce built-in merge checks.
4. **No.** You must configure the rule and enable **Prevent a merge with unresolved merge checks**.
5. The script **masked the scanner's failure exit code**; it must report FAILED/exit nonzero when the quality gate fails.
6. Because another job could pass while the security scanner never ran; a required gate/policy tied to the specific scanner is needed.
7. When needing exact report IDs, severity thresholds, multi-scanner logic, or complex rules; Premium supports required custom checks.
8. **Bitbucket Data Center**, under **Project/Repository settings → Code Insights**.
9. **No.** Atlassian notes annotations block under that rule only when present on the diff.
10. **No.** Missing/timeout states must be handled as unmet under a fail-closed policy.
11. **Not yet.** Restrict direct Write/push on the target branch and audit service accounts.
12. **No.** Reports API is `/reports`; Commit statuses API is `/statuses/build`.

## 20. Checklist Before Considering a PR Eligible to Merge

**Code Insights**

- [ ] Scanner/integration ran on the **exact repository and latest source SHA**.
- [ ] Report key/ID, result, metrics, and result link are verifiable.
- [ ] Annotations have accurate path/line/severity, without misinterpreting off-diff findings.
- [ ] Missing results or scanner failures are never replaced with fake PASSED statuses.
- [ ] Security findings and exceptions were reviewed by the proper owner.

**Cloud**

- [ ] Scanner quality is reflected by **build/commit status** or an appropriate custom Forge check.
- [ ] Build status specifies accurate `refname` and SHA for the PR when using external CI.
- [ ] Successful-build merge check targets the right destination branch.
- [ ] Confirmed Free/Standard only warn; Premium enforcement is enabled where blocking is needed.
- [ ] If Forge: app installed/enabled, target branch matches, `required` set per plan and policy.
- [ ] Last build has no failed/in-progress states and critical scanners were not skipped.

**Data Center**

- [ ] Report key is exact; check exists at the right project/repository level.
- [ ] Rules require report presence, result, and annotation severity per approved scope.
- [ ] Tested missing reports and off-diff annotations.
- [ ] Checked inherited rules, admin rights, and version capabilities.

**Process and Security**

- [ ] Reviewers read the diff, reports, and critical tasks.
- [ ] Merge checks for approvals, tasks, Changes requested, builds, and conflicts pass.
- [ ] Branch `main` restricts direct pushes; bots/runners lack excessive permissions.
- [ ] Secrets/tokens do not reside in source code or insecure pipeline logs.
- [ ] Test PR confirmed **warning vs. blocking** without attempting bypasses in production.
- [ ] Merge/release still obeys permissions, Jira/work items, and team deployment procedures.

## 21. Summary and References

**Code Insights answers "what did the scanner see?"; merge checks answer "is the PR eligible to merge?"** To combine them into a true quality gate:

1. Ensure scanners run and report against the **exact source commit SHA**.
2. On **Cloud**, emit **honest** CI/build statuses and enforce built-in checks on **Premium** when needed; or create a required **Forge custom merge check** for custom report-reading rules.
3. On **Data Center**, configure **direct Code Insights merge checks** by report key/presence/result/annotation severity.
4. Test **missing reports**, **wrong build/status**, **new commits**, **off-diff annotations**, and **direct push permissions** before declaring a policy enforced.

**Official sources for further reference:**

1. [Atlassian — Code insights, Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/code-insights/) — Reports, inline annotations, Pipeline report views, Reports REST API.
2. [Bitbucket Cloud REST API — Reports](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-reports/) — creating/updating reports and annotations per commit, limits, and schemas.
3. [Bitbucket Cloud REST API — Commit statuses](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commit-statuses/) — creating/querying build statuses by commit SHA and `refname`.
4. [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — built-in build checks and Premium enforcement.
5. [Atlassian — Set up and use custom merge checks](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-custom-merge-checks/) — Forge apps, required/not required, scope, and pre/on-merge.
6. [Atlassian — Merge a pull request](https://support.atlassian.com/bitbucket-cloud/docs/merge-a-pull-request/) — merge checklist and merge permissions.
7. [Atlassian — Checks for merging pull requests, Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/checks-for-merging-pull-requests-776640039.html) — Code Insights merge checks by report key/result/annotations and project/repository scope.
8. [Atlassian — Code Insights, Bitbucket Data Center 10.1](https://confluence.atlassian.com/bitbucketserver101/code-insights-1721011015.html) — reports, annotations, and Data Center UI.
9. [Atlassian — Add code insights to PRs, Data Center developer guide](https://developer.atlassian.com/server/bitbucket/how-tos/code-insights/) — pushing scanner data to PRs, effective diff, failing reports not blocking automatically.
10. [Atlassian — Get started with tests in Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/test-reporting-in-pipelines/) — distinguishing Pipelines-detected test reports from Code Insights reports.

*Version note:* Content is aligned with Atlassian documentation checked **December 2026**. Button names, feature scopes, Cloud plans, and Data Center versions may evolve. Before rolling out to production, verify using **actual rules and a safe test PR**, rather than relying solely on the displayed color of a report or build.
