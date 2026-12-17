# Report Identifiers for Stable Updates Across Runs

Bitbucket Cloud **Code Insights** brings code analysis results, security scans, tests, and quality metrics into pull request (PR) and pipeline contexts. A CI job can re-run multiple times on **the same commit**. If each run creates a report with a random ID, reviewers see multiple reports serving the same purpose and cannot tell which result remains valid. Conversely, using the same ID while uploading results to the **wrong commit** causes the PR information to no longer reflect the inspected code snapshot.

This lesson belongs to the **Code Insights** chapter of the **`COLLABORATION_BITBUCKET`** module. It focuses on designing **stable report IDs**, avoiding collisions across tools, and ensuring clean updates across reruns, while connecting to workspace, repository, branch, PR, code review, merge checks, Bitbucket Pipelines, webhooks, runners, and security requirements.

> **Scope:** Uses **Bitbucket Cloud** concepts and REST API 2.0. Bitbucket Data Center also provides Code Insights, though its endpoints, report keys, and permissions may differ. Workspace names, repos, SHAs, CI URLs, and identifiers in this lesson are examples; verify Atlassian documentation and organizational policy during real implementations.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **report ID**, **report UUID**, **commit SHA**, **annotation ID**, and **pipeline run ID**.
2. Assign a stable report ID per tool/analysis type without embedding build numbers or timestamps in the ID.
3. Explain why `PUT` with the same repository, commit, and report ID creates or updates the same report.
4. Author a report payload, call the REST API for the right revision, and verify via `GET`.
5. Design the annotation lifecycle when the same scanner re-runs and the set of findings changes.
6. Handle the risk of two jobs sharing a report ID overwriting each other or finishing out of order.
7. Protect credentials, runners, and CI environments when publishing reports.
8. Distinguish Code Insights from build statuses, reviewer approvals, and merge checks.

## 2. How Is a Code Insights Report Identified?

Bitbucket Cloud addresses a report using this structure:

~~~text
{workspace} / {repo_slug} / {commit} / {reportId}
~~~

REST endpoint:

~~~http
PUT https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}
~~~

This is a **composite logical key**, not just the report ID alone. Example:

| Repository | Commit | Report ID | Report |
| --- | --- | --- | --- |
| `payments-api` | Commit A | `payments-sast-v1` | SAST for commit A. |
| `payments-api` | Commit A | `payments-unit-tests-v1` | Unit tests for A. |
| `payments-api` | Commit B | `payments-sast-v1` | SAST for commit B. |
| `payments-web` | Commit C | `payments-sast-v1` | SAST for another repository. |

Two reports sharing an ID across **two different commits** do not conflict, because the commit segment in the URL differs. Two reports belonging to the **same commit** must have distinct IDs if they represent two independent analyses.

### 2.1. Easily Confused Identifiers

| Type | Example | Purpose | On Rerun of Same SHA |
| --- | --- | --- | --- |
| **Commit SHA** | `a1b2c3...` | Selects the exact code snapshot. | Unchanged. |
| **Report ID / external ID** | `payments-sast-v1` | Stable address for the report category. | **Keep unchanged**. |
| **Bitbucket-generated UUID** | `{server-generated-uuid}` | Internal identifier of the report object. | Do not generate a new UUID as external ID each run. |
| **Pipeline run/build ID** | `run-1042` | Identifies a specific execution. | Usually changes. |
| **Annotation ID** | `sast-authz-rule7-fp93` | Identifies a finding inside a report. | Keep unchanged if it is the same finding. |

**Rule:** The report ID represents the **analysis system and report function**. The build/run ID identifies **a specific run**, so put it in the link or metadata rather than inside the report ID.

### 2.2. ID Differs from Display Title

A report can contain:

- `title`: human-readable heading, e.g., `Payments API security scan`.
- `reporter`: reporting tool name, e.g., `Payments SAST`.
- `details`: description and inspection scope.
- `result`: `PASSED`, `FAILED`, or `PENDING`.
- `link`: URL to detailed results of a specific run.
- `data`: metrics, duration, or other indicators.
- **`reportId` in the URL**: identifier used to create/update that exact report.

Changing `title`, `details`, `result`, or `link` **does not require changing `reportId`**. For instance, after a rerun, the link moves from `.../build/1042` to `.../build/1043`, while the report ID stays `payments-sast-v1`.

## 3. PUT Creates and Updates the Same Report

Bitbucket Cloud's REST API provides **`PUT Create or update a report`**. When calling the same endpoint:

1. If no matching report exists, a new report is created.
2. If a report already exists on the same commit with the same ID, that report is updated.
3. When the commit SHA changes, the same ID refers to a **separate** report for the new commit.

~~~mermaid
flowchart TD
    A["Pipeline analyzes commit A"] --> B["Fixed Report ID: payments-sast-v1"]
    B --> C["PUT reports/payments-sast-v1 at commit A"]
    C --> D{"Report A + ID exists?"}
    D -->|"No"| E["Create report A"]
    D -->|"Yes"| F["Update report A"]
    E --> G["Code Insights on commit A"]
    F --> G
    H["Pipeline analyzes commit B"] --> I["PUT same ID at commit B"]
    I --> J["Separate report for commit B"]
~~~

This is the benefit of **idempotent addressing**: sending again to the same logical address does not create a new report ID. However, do not assume concurrent execution ordering or all annotations sync automatically; those must be handled explicitly as covered below.

### 3.1. Good IDs vs. Duplicate-Prone IDs

| Report ID | Rerun on Same Commit | Assessment |
| --- | --- | --- |
| `payments-sast-v1` | Kept constant. | Good. |
| `payments-coverage-v1` | Kept constant. | Good. |
| `scan-run-1042` then `scan-run-1043` | Changes per build. | Unsuitable for one logical report. |
| `scan-20261215-091500` | Changes per timestamp. | Unsuitable. |
| `scan-random-uuid` | Changes randomly. | Causes duplicate reports. |
| `security` for two different scanners | Two tools write to one address. | Risk of collision/overwrite. |
| `security-linter-v1` and `security-deps-v1` | Two separate IDs. | Reasonable if ownership is clear. |

Atlassian recommends using a **prefix tied to the producing system** to avoid collisions, e.g., `mySystem-001`. Not every ID has to follow the exact length or pattern shown in the table, but it must be stable and manageable.

## 4. ID Conventions for Multi-Tool Teams

An easy-to-adopt convention:

~~~text
<team-or-system>-<analysis-kind>-<schema-version>
~~~

Examples in repository `acme-engineering/payments-api`:

| ID | Owner | Report Type |
| --- | --- | --- |
| `payments-sast-v1` | AppSec | Source code security analysis. |
| `payments-deps-v1` | Dependency Security | Dependency and vulnerability scanning. |
| `payments-unit-tests-v1` | Backend Team | Unit testing. |
| `payments-coverage-v1` | Quality Engineering | Test coverage. |
| `payments-iac-v1` | Platform Security | Infrastructure configuration checks. |

**The version in the ID is not a build version.** The `v1` suffix should change only when there is a major shift in the **meaning/scope/contract** of the report and the organization wants to track the new report separately.

### 4.1. When to Keep the Same ID

- The scanner re-runs on the same commit with a newer vulnerability database.
- The job moves to a different runner.
- The pipeline retries after a network failure.
- The tool releases a patch version while the check objective stays unchanged.
- Result transitions from `PENDING` to `PASSED` or `FAILED`.
- Build link, timestamp, initiator, or PR ID changes.

### 4.2. When Separate IDs May Be Needed

- Two independent scanners run concurrently on the same commit.
- The same scanner evaluates **two distinct scopes** that must be displayed separately.
- The team changes the data contract and needs old and new reports to coexist during migration.
- Unit test and integration test reports operate as two separate quality gates.

To avoid accidental overwrites, each report ID needs **one primary owner/publisher**. One bot should never update a report managed by another bot.

## 5. Building the Report Payload

### 5.1. Core Fields

Sample JSON for a failed scan:

~~~json
{
  "title": "Payments API security scan",
  "details": "Automated SAST result for the analysed Git revision.",
  "report_type": "SECURITY",
  "reporter": "Payments SAST",
  "result": "FAILED",
  "link": "https://ci.example.org/builds/1042/security",
  "data": [
    {
      "title": "Critical findings",
      "type": "NUMBER",
      "value": 2
    },
    {
      "title": "Policy passed?",
      "type": "BOOLEAN",
      "value": false
    }
  ]
}
~~~

Per Atlassian documentation, `title`, `details`, and `report_type` are documented as required fields for creating a report payload. `report_type` values listed in the REST API include `SECURITY`, `COVERAGE`, `TEST`, `BUG`; `result` supports `PASSED`, `FAILED`, `PENDING`. `data` displays metrics, with a limit documented in Code Insights as **at most 10 items**. For production coding, check the current API schema for exact data types, optional fields, and limits.

**Key point:** This JSON has no build ID inside the report ID. Having run ID `1042` inside `link` is proper because the link points to that specific run.

### 5.2. Metric Formats

| `data.type` | Value | Example |
| --- | --- | --- |
| `BOOLEAN` | `true` or `false` | Whether policy passed. |
| `NUMBER` | Number | 2 critical errors. |
| `PERCENTAGE` | Number between 0–100 | 87.5% coverage. |
| `DURATION` | Milliseconds | 12000 ms scan duration. |
| `TEXT` | String | Scan profile name. |
| `DATE` | Unix timestamp in milliseconds | Check date. |
| `LINK` | Object with `text` and `href` | Link to detailed results. |

Avoid confusing **seconds** with **milliseconds** in `DURATION`. Never dump thousands of log lines into `details`; link to an artifact store with appropriate access controls.

## 6. Submitting and Reading Back Reports via REST API

### 6.1. Endpoints

~~~http
PUT https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports
~~~

Where:
- `workspace` is the workspace holding the repository.
- `repo_slug` is the repository slug, not necessarily the display name.
- `commit` is the SHA of the revision actually analyzed.
- `reportId` is the pre-chosen fixed string for the report type.

### 6.2. Uploading from an External Integration

Shell example when an external system holds a valid **OAuth Bearer token** issued through an Atlassian-supported method:

~~~bash
WORKSPACE="acme-engineering"
REPO="payments-api"
COMMIT="<full-commit-sha>"
REPORT_ID="payments-sast-v1"

API="https://api.bitbucket.org/2.0/repositories/$WORKSPACE/$REPO/commit/$COMMIT/reports/$REPORT_ID"

# report.json is generated by CI from scan output.
# BITBUCKET_OAUTH_TOKEN comes from a secret manager, never stored in Git.
curl --fail --show-error --silent \
  --request PUT \
  --url "$API" \
  --header "Authorization: Bearer $BITBUCKET_OAUTH_TOKEN" \
  --header "Content-Type: application/json" \
  --data-binary @report.json
~~~

Note that this example **will not run on its own** without a real report JSON, SHA, credential, and URL. For **API tokens or repository access tokens** (rather than OAuth Bearer), the authentication mechanism may differ; verify the exact credential type and scopes in Bitbucket Cloud docs. Never use an SSH access key to call the REST API, and never share an admin token just for a job to post Code Insights.

### 6.3. Rerunning on the Same SHA

After CI re-runs and builds a new `report.json`, keep unchanged:
- `WORKSPACE` and `REPO`.
- `COMMIT` if the analyzed code did not change.
- `REPORT_ID` because it is still the same check type.

Only the **report contents** and build link update. Re-run the exact same `PUT` command. When a new commit `COMMIT_B` is created, change only **the commit in the URL** while keeping the existing report ID. That way, each commit gets its own report.

### 6.4. Verifying via GET

~~~bash
curl --fail --show-error --silent \
  --request GET \
  --url "$API" \
  --header "Authorization: Bearer $BITBUCKET_OAUTH_TOKEN" \
  --header "Accept: application/json"
~~~

After GET, confirm the report is on the right repository/commit, with the current `result`, appropriate `reporter`, accurate `data`, and `link` pointing to the approved run. To verify whether duplicates were created, also call **list reports for the same commit**; a single GET by ID cannot prove other IDs were not spawned by a misbehaving job.

## 7. Using Bitbucket Pipelines to Publish Reports

Atlassian documentation notes that inside Bitbucket Pipelines, an **API proxy running alongside the job** at `localhost:29418` enables sending reports without putting a separate token in HTTP commands; for pipes running in Docker, the documented address can use `host.docker.internal:29418`. Availability depends on runtime/runner and pipeline features.

Shell example in a Pipelines environment supporting the proxy:

~~~bash
REPORT_ID="payments-sast-v1"
API="http://api.bitbucket.org/2.0/repositories/$BITBUCKET_WORKSPACE/$BITBUCKET_REPO_SLUG/commit/$BITBUCKET_COMMIT/reports/$REPORT_ID"

curl --fail --show-error --silent \
  --proxy "http://localhost:29418" \
  --request PUT \
  --url "$API" \
  --header "Content-Type: application/json" \
  --data-binary @report.json
~~~

Pipeline environment variables:
- `BITBUCKET_WORKSPACE`: executing workspace.
- `BITBUCKET_REPO_SLUG`: repository slug.
- `BITBUCKET_COMMIT`: commit SHA being built.
- `REPORT_ID`: report identifier per convention.
- `report.json`: output file generated by the step.

If the pipeline provides no proxy or the runner has a different configuration, use a supported REST authentication method—never expose that proxy to the Internet or disable TLS verification.

### 7.1. Structural-Only Pipeline Example

~~~yaml
image: node:20

pipelines:
  pull-requests:
    '**':
      - step:
          name: Security scan and report
          script:
            - npm ci
            - npm run scan:security
            - npm run reports:emit
~~~

`scan:security` and `reports:emit` are **illustrative project-defined scripts**, not built-in Bitbucket commands. `reports:emit` must generate valid JSON, use the real commit, handle API errors, verify results, and sync annotations.

A failed scan job must never "go green" just because the report upload succeeded. The scanner exit code and CI policy must match the team's quality requirements.

## 8. Annotation IDs Must Be Stable and Synced Separately

An annotation represents an individual code finding, such as a vulnerability at `src/refunds/authorize.ts` line 42. It attaches to a report on a commit yet has its **own identifier**.

~~~text
PUT /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}/annotations/{annotationId}
~~~

### 8.1. Single Annotation Payload

~~~json
{
  "title": "Authorization risk",
  "annotation_type": "VULNERABILITY",
  "summary": "Do not trust userId from the request body.",
  "severity": "HIGH",
  "result": "FAILED",
  "path": "src/refunds/authorize.ts",
  "line": 42
}
~~~

Annotations can attach to a file/line or be unlocated findings, depending on the scanner. The Cloud REST API documents `annotation_type` values such as `VULNERABILITY`, `CODE_SMELL`, `BUG`. Atlassian documents a limit of **1,000 annotations per report**, while bulk `POST` accepts **at most 100 annotations per request**, using stable `external_id` values during batch uploads.

### 8.2. Annotation ID Convention

Identify annotations by **scanner + rule + stable fingerprint**, for example:

~~~text
sast-authz-rule7-fp93
deps-CVE-fingerprint-21
lint-no-eval-fp9
~~~

IDs based solely on line numbers are unstable: inserting one line in a file shifts the same bug's location. A scanner fingerprint can incorporate rule, path, and code snippet signature, though collisions must still be checked. Avoid timestamps or run IDs if you want to update the same finding on a rerun of the **same commit**.

### 8.3. Updating a Report Does Not Automatically Clean Old Annotations

Suppose the first scan on commit A finds:

~~~text
Report payments-sast-v1 / commit A
  annotation-01
  annotation-02
~~~

The next scan finds only `annotation-02`. If the script only updates the report via `PUT` and uploads `annotation-02`, **do not assume `annotation-01` disappears automatically**.

A proper management workflow:

1. Read existing annotations via GET, scoped strictly to the scanner's namespace.
2. Build the new set of annotation IDs from scanner output.
3. PUT or bulk POST to update still-present findings using fixed IDs.
4. Use DELETE for old annotations that no longer appear and are owned by this scanner.
5. GET the list again, handling pagination and checking counts/statuses.
6. Log IDs and API errors without logging secrets or sensitive vulnerability details.

Deleting all findings and recreating them is an option if **one scanner exclusively owns the report** and the API supports it, provided retries are designed to avoid leaving an empty report if the re-upload fails after deletion. Never delete findings from another tool that accidentally shared the report ID.

## 9. Concurrent Reruns: Stable IDs Are Not Enough

Suppose commit A is scanned twice:

~~~text
Run #201 starts at 10:00, scanner runs slowly.
Run #202 starts at 10:05, scanner runs fast.

10:08 Run #202 PUTs result=PASSED.
10:11 Run #201 PUTs result=FAILED.

The last stored data may come from run #201, even though run #202 is newer.
~~~

This is a **publishing order** issue, not a report-naming issue. The REST API defines create/update by ID, yet it cannot automatically decide which run is "authoritative" under your business rules.

Countermeasures:
- **One publisher per report ID/commit**; multiple workers may run scans, while one coordinator job publishes.
- Limit concurrency or serialize ordering in CI where supported by the platform.
- Record **run ID, scanner version, policy version, and timestamp** in logs/`details`/`link`, never in the report ID.
- Allow only the policy-accepted run to publish results; prevent older jobs from overriding newer reports.
- Control retries using the same report ID, especially on HTTP failures or mid-run cancellations.
- If using `PENDING` reports, enforce timeout/cleanup rules when a scanner never finishes.

**Do not rely on "the last PUT always wins"** if parallel jobs exist; define and test the execution ordering explicitly.

## 10. New Commit Reports Do Not Overwrite Old Commits

A PR can hold multiple commits or gain new commits after review:

~~~text
Commit A: SAST FAILED, reportId payments-sast-v1
Commit B: SAST PASSED, reportId payments-sast-v1
~~~

Both reports share the same ID yet belong to **different commit SHAs**. This is the intended behavior. Reviewers must know which commit the displayed report belongs to, especially when code was fixed after a failed scan.

Do not fetch `origin/main` at upload time and substitute it for the analyzed `BITBUCKET_COMMIT`; the branch may have moved since the pipeline started. If an artifact is built from a different SHA, release metadata and reports must stay consistent.

## 11. Code Insights Does Not Block Merges by Default

| Mechanism | Responsibility | What to Check |
| --- | --- | --- |
| **Code Insights report** | Displays results, metrics, and annotations. | Does the report match the right commit and latest `result`? |
| **Pipelines/build status** | Status of test/build jobs on the revision. | Did the job properly fail when the scanner failed? |
| **Branch restrictions** | Who can push and merge to the target branch. | User/bot permissions and branch patterns. |
| **Merge checks** | Configured approvals, tasks, and build rules. | Supported/enforced on the current Bitbucket plan? |
| **Reviewer approval** | Human decision on code and risk. | Did reviewers read the report and confirm? |

If a report is `FAILED` yet the pipeline still finishes successfully, the report alone **does not guarantee** the PR is blocked from merging. Teams must check how reports interact with job results and merge checks; combine CI policy and review rather than assuming Code Insights creates a quality gate by itself.

## 12. Permissions and Security When Publishing Reports

### 12.1. Least-Privilege Credentials

- Use a token/auth flow compatible with the Bitbucket Cloud REST API and **only the required permissions**; check the official scopes for the token type in use.
- Do not use a workspace admin token for all scans when a repository-scoped credential or Pipelines proxy suffices.
- Never store tokens in `bitbucket-pipelines.yml`, source code, URLs, or artifacts.
- Separate report-scanning credentials from staging/production deployment credentials.
- Assign an owner, review/rotation schedule, audit trail, and revocation procedure.
- Never disable HTTPS/TLS verification or log Authorization headers for troubleshooting.

### 12.2. Controlling Report Provenance

A successfully written report does not prove the scanner is trustworthy. Verify:
- The job or scanner actually executed against the tagged commit.
- Rule set, tool, and vulnerability database versions are recorded.
- Publishers are controlled; unauthorized accounts cannot alter another team's reports.
- CI running PR code from forks does not receive production secrets.
- Self-hosted runners are restricted in filesystem, network, Docker daemon, and cloud IAM permissions.
- External system outputs are linked with proper access controls.

### 12.3. Sensitive Content

`details`, `summary`, and `link` must never include access tokens, passwords, private keys, customer data, or unnecessary sensitive code. Avoid result URLs carrying tokens in query strings. When linking to detailed external scanner reports, use authenticated HTTPS links.

## 13. Test Scenarios

### 13.1. Test Matrix

| Case | Action | Expectation |
| --- | --- | --- |
| **T1** | First PUT of report ID `payments-sast-v1` on commit A. | One report created. |
| **T2** | Rerun on same A and same ID, changed payload. | Existing report updated, no new ID created. |
| **T3** | PUT same ID on commit B. | Separate report for commit B. |
| **T4** | Add `payments-coverage-v1` on A. | Two independent reports on same commit. |
| **T5** | Build ID changes while report ID stays constant. | `link` updates; report address unchanged. |
| **T6** | PUT same annotation ID again. | Logical finding updated. |
| **T7** | Finding disappears after rerun. | Publisher deletes stale annotation. |
| **T8** | API lacks permission. | Fails with error; job does not report false success. |
| **T9** | Uploaded to wrong SHA. | Verification workflow catches revision mismatch. |
| **T10** | Two runs PUTting same ID finish out of order. | Orchestration policy determines authoritative outcome. |
| **T11** | Scan FAILED while uploader succeeded. | Pipeline/checks still reflect risk per policy. |
| **T12** | Report for a different repository. | Does not overwrite target repository's report. |

### 13.2. Hands-On Exercise: Payments SAST and Unit Tests

Suppose the Payments team has private repository `acme-engineering/payments-api` with PR `PAY-142`. Two check jobs run on the same commit: SAST and Unit Tests.

**Practice requirements:**

1. Design two IDs `payments-sast-v1` and `payments-unit-tests-v1`, documenting clear owners.
2. Use the commit SHA supplied by the pipeline instead of a moving branch name.
3. Build `SECURITY` and `TEST` payloads with corresponding `title`, `details`, `report_type`, `result`, and `data`.
4. Upload each report via PUT to the exact repository/commit/ID URL.
5. GET both reports and confirm contents do not overwrite each other.
6. Re-run SAST on the same SHA, changing `result` and `link` while keeping the report ID unchanged.
7. GET and list reports to confirm only one SAST ID exists for the commit.
8. Create an annotation with a fixed ID, update it with the same ID, then handle the case where the finding is resolved.
9. Create commit B in the test branch, submit the same report IDs to SHA B, and verify commit A's report remains unchanged.
10. Simulate two concurrent publishing jobs; propose a single-publisher mechanism.
11. Confirm no tokens reside in Git/logs and runners hold no production secrets.
12. Inspect Code Insights in the PR and build statuses; verify merge checks by policy rather than guessing from `result`.

**Pass Criteria:** IDs are stable and non-colliding; reruns update the exact report; new commits receive distinct reports; annotations stay synchronized; least privilege and security are maintained.

## 14. Common Errors and Resolutions

| Symptom | Cause | Fix |
| --- | --- | --- |
| Every rerun adds another report. | ID embeds build number, timestamp, or new UUID. | Use a fixed ID per scan type. |
| SAST report overwritten by Coverage. | Two tools share the same report ID. | Namespace by tool and owner. |
| Report missing on new PR. | Wrong SHA, repository, or pipeline did not upload. | Check `BITBUCKET_COMMIT`, slug, URL, and GET. |
| Rerun still shows old outcome. | PUT failed, wrong ID, or slow publisher. | Inspect HTTP response, GET exact URL, and CI logs. |
| Old annotations persist. | Findings not deleted when scan output changed. | Reconcile annotation IDs and DELETE stale entries. |
| Single finding appears multiple times. | Annotation ID changes randomly. | Use rule ID + stable fingerprint. |
| Newer report overwritten by older run. | Two jobs on same SHA + ID finished out of order. | Coordinate a single publisher and version runs. |
| API returns `401/403`. | Invalid auth/scope/permissions. | Check token type and API permissions; never escalate to admin indiscriminately. |
| API returns `400`. | JSON or enum violates schema. | Compare payload against current REST docs. |
| API returns `404`. | Wrong repository/commit/report path or missing read access. | Verify workspace, slug, SHA, and permissions. |
| Scanner FAILED, yet PR still merges. | Missing quality gate / build check configuration. | Update CI policy and merge checks; verify in a test repo. |
| Proxy `localhost:29418` does not work. | Pipeline runtime/runner does not support it per example. | Check docs/runtime and use valid REST authentication. |

**Diagnostic order:** repo → commit SHA → report ID → HTTP response → JSON payload → annotations → Code Insights UI → merge policy. Avoid changing multiple layers simultaneously, as it obscures the root cause.

## 15. Implementation Checklist

**Identification**
- [ ] Report ID is named by tool/function, with namespace and owner.
- [ ] Contains no build numbers, timestamps, or random rerun UUIDs.
- [ ] Kept constant when rerunning on the same commit; uses new SHA for new snapshots.
- [ ] Independent reports on the same commit have non-colliding IDs.
- [ ] ID version bump policy applies only when report semantics truly change.

**Publishing and Verification**
- [ ] Uses exact Cloud REST endpoint with `workspace/repo_slug/commit/reportId`.
- [ ] JSON has schema-valid `title`, `details`, and `report_type`.
- [ ] `result` and `data` reflect current scanner output.
- [ ] PUT checks for HTTP errors; GET verifies after upload.
- [ ] Annotation IDs are stable with a cleanup workflow for resolved findings.
- [ ] Retry and race-condition mitigation plans are in place.

**Security and Review**
- [ ] Credentials are protected, least-privilege, and assigned an owner.
- [ ] No secrets appear in reports, links, or logs.
- [ ] PR jobs are not granted unnecessary production secrets.
- [ ] Runners/CI publishers are locked down.
- [ ] Reviewers inspect reports on the right commit and cross-check build status.
- [ ] Merge checks, branch restrictions, and approvals are evaluated independently.

## 16. References

1. [Atlassian Bitbucket Cloud — Code insights](https://support.atlassian.com/bitbucket-cloud/docs/code-insights/): Reports API, creating/updating via PUT, prefixed IDs to prevent collisions, annotations, PR/Pipelines views, API proxy.
2. [Atlassian Developer — Bitbucket Cloud REST API: Reports](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-reports/): GET/PUT/DELETE reports, GET/POST/PUT/DELETE annotations, schemas, and limits.
3. [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): managing variables and credentials in Pipelines.
4. [Atlassian — Configure bitbucket-pipelines.yml](https://support.atlassian.com/bitbucket-cloud/docs/configure-bitbucket-pipelinesyml/): structural CI examples for scan/upload steps.
5. [Atlassian Developer — Bitbucket Data Center REST API](https://developer.atlassian.com/server/bitbucket/rest/v1005/api-group-builds-and-deployments/): for **distinction** only—never use Data Center APIs/`report key` on Cloud endpoints.

## 17. Takeaway

To keep Code Insights **updating reliably across runs**, treat a report as an object keyed by **repository + commit SHA + report ID**. Keep report IDs stable per scanner/policy rather than regenerating them per run or timestamp; on the same SHA + ID, `PUT` creates or updates the same report, whereas a new SHA creates a distinct report. Annotations have their own IDs and sync lifecycle; when findings disappear, clean up stale entries. When CI runs concurrently, use a single publisher or orchestration so older runs cannot overwrite newer results. Ultimately, **Code Insights only assists code review**: build outcomes, merge checks, branch permissions, reviewer approvals, and CI/CD security must all be enforced independently.
