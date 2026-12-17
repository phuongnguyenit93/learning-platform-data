# Publishing and Updating Commit-Bound Reports via API

> **Module:** `COLLABORATION_BITBUCKET` — collaborative development on Bitbucket through workspaces, Git repositories, permissions, branches, pull requests, and code reviews; applying merge checks, Bitbucket Pipelines, webhooks, runners, and security to manage code changes and team releases.  
> **Chapter:** Code Insights  
> **Scope:** **Bitbucket Cloud Code Insights Reports REST API v2**, not Bitbucket Data Center's Code Insights API. Workspaces, repositories, commit SHAs, URLs, reports, and findings below are **hypothetical examples**. Do not execute PUT/DELETE calls against real repositories without authorization.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why Code Insights reports are tied to a **commit**, rather than permanently bound to a branch name or solely a PR ID.
2. Select the right `workspace`, `repo_slug`, **commit SHA**, and `reportId` when creating/updating reports.
3. Submit a report with `PUT`, read it back with `GET`, update **the same resource**, and distinguish a new report on a different commit.
4. Use `title`, `details`, `report_type`, `reporter`, `result`, and `data` with proper value types.
5. Add/update annotations on files/lines, manage `external_id`, and respect bulk upload limits.
6. Retrieve commits from Git, `BITBUCKET_COMMIT` in Pipelines, or a PR's source commit; detect stale analysis results.
7. Authenticate securely from external CI or via the Bitbucket Pipelines proxy without exposing tokens.
8. Verify reports in both the REST API and PR/Pipelines UI, distinguishing Code Insights from build statuses and merge checks.

## 1. What Problem Does Code Insights Solve?

A pull request can contain hundreds of lines of changes. Reviewers need to know:

- How many unit tests ran, and did any fail?
- What is the coverage on new code?
- Which bugs or code smells did static analysis find?
- How many vulnerabilities did dependency/security scans detect?
- Are there check results from an external CI/CD tool?

**Code Insights** provides **reports**, summary metrics, and **annotations** that bring check results into Bitbucket Cloud's code review context. Third-party tools or pipelines can post results via the REST API. <https://support.atlassian.com/bitbucket-cloud/docs/code-insights/>

### Three Data Layers

| Object | Example | Role |
| --- | --- | --- |
| **Commit** | SHA `a1b2c3...` | Snapshot of code contents analyzed |
| **Report** | `commerce-ci-unit-tests` | Conclusion and metrics about that commit |
| **Annotation** | `unit-test-timeout-src-payments-42` | Specific finding, optionally attached to a file and line |

```mermaid
flowchart LR
    SRC["Source branch + commit SHA"] --> CI["Pipelines / CI / scanner"]
    CI --> R["PUT report at commit SHA"]
    CI --> A["PUT/POST annotations under report"]
    R --> INSIGHT["Code Insights in PR"]
    A --> INSIGHT
    INSIGHT --> REVIEW["Reviewer inspects results and diff"]
    REVIEW --> POLICY["Merge checks / merge decision"]
```

**Core principle:** a report applies to **a specific commit**. When new commits are pushed to the source branch, reports submitted for older commits do not automatically remain valid for the new commit. Analysis must re-run and publish reports for the **new SHA**.

## 2. Distinguishing Code Insights, Commit Status, and Merge Checks

These are three related mechanisms that are **not equivalent**.

| Mechanism | Data | Purpose | Automatically Blocks Merge? |
| --- | --- | --- | --- |
| **Code Insights report** | `report_type`, `result`, metrics, annotations | Displays quality, coverage, and security findings | **Not by default** solely from `FAILED` report |
| **Commit/build status** | SUCCESSFUL/FAILED/INPROGRESS on a commit from Pipelines or CI | Tracks build results; can feed build merge checks | Depends on merge check/enforcement settings |
| **Merge checks** | Approvals, tasks, successful builds, and supported checks | Suggests or requires merge conditions | Can be enforced when plan/config allows |
| **Custom merge check** | Custom logic deployed and configured by the organization | Evaluates external tool results against specific rules | Depends on feature, permissions, and enforcement |

For instance, a security tool posts a `FAILED` Code Insights report while the CI job exits 0 and sets build status SUCCESSFUL. **Do not assume Bitbucket blocks merges by default solely from a `FAILED` report.** To enforce security/coverage thresholds, teams must configure CI/build statuses, custom merge checks, or supported policies and verify actual behavior.

Never take advantage of a report being informational to skip review. A failed scan requires an accountable owner to evaluate and act.

## 3. Prerequisites and Permission Model

To test this workflow, you need:

1. A Bitbucket Cloud repository with at least one commit, plus a PR or Pipelines run to view Code Insights in the corresponding UI.
2. Exact **workspace ID/slug** and **repository slug**—do not substitute a project display name.
3. Repository access permissions and a valid REST API authentication method for the Reports endpoints.
4. A commit SHA that genuinely exists in the target repository.
5. An analysis tool generating meaningful results for that commit.
6. A safe test environment before integrating into protected-branch workflows.
7. Token/CI owners who know how to rotate, revoke permissions, and avoid logging tokens.

### Example Identifiers

```text
Workspace: acme-engineering
Repository slug: checkout-api-training
Target PR: #42
Source branch: feature/COM-142-timeout
Source commit: a1b2c3d4e5f60718293a4b5c6d7e8f9012345678
Report ID: commerce-ci-unit-tests
```

All values are **simulated data**; the SHA merely illustrates a 40-character structure. Do not call the API with a non-existent example commit.

### Variables to Verify Before Every Request

| Variable | Where Must It Come From? | Risk If Wrong |
| --- | --- | --- |
| `workspace` | Workspace ID in repo URL | Sends to wrong workspace or 404 |
| `repo_slug` | Repo slug in URL/API | Commit/reports not found |
| `commit` | SHA of **code actually tested** | Report lands on wrong commit |
| `reportId` | Stable ID defined by integration | Duplicate reports on retry, or overwrites another tool |
| `annotationId` | Unique ID per finding | Accidentally overwrites an annotation |
| Token | Valid secret manager/secured variable | 401/403 or credential leak |

## 4. REST API: Paths Bound Directly to Commits

Bitbucket Cloud API v2 uses host `https://api.bitbucket.org/2.0`.

### 4.1. Report Endpoints

| Method | Relative Path | Purpose |
| --- | --- | --- |
| `GET` | `/repositories/{workspace}/{repo_slug}/commit/{commit}/reports` | List commit reports (paginated) |
| `GET` | `/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}` | Read a single report |
| **`PUT`** | `/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}` | **Create or update** a report |
| `DELETE` | `/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}` | Delete a report when authorized and truly needed |

**Do not use `POST /reports` to create a single report.** The documented create/update endpoint is **PUT** with `reportId` in the URL. Changing `reportId` on the same commit creates a separate resource rather than updating the existing one.

### 4.2. Annotation Endpoints

| Method | Relative Path | Purpose |
| --- | --- | --- |
| `GET` | `.../reports/{reportId}/annotations` | List annotations (paginated) |
| **`POST`** | `.../reports/{reportId}/annotations` | Create or update **multiple** annotations in a JSON array |
| **`PUT`** | `.../reports/{reportId}/annotations/{annotationId}` | Create or update a single annotation |
| `GET` | `.../reports/{reportId}/annotations/{annotationId}` | Read a single annotation |
| `DELETE` | `.../reports/{reportId}/annotations/{annotationId}` | Delete a managed annotation |

The `...` in this table represents the **full prefix** up to `/repositories/{workspace}/{repo_slug}/commit/{commit}`. Never send literal dots in an actual URL.

Example report URL:

```text
https://api.bitbucket.org/2.0/repositories/acme-engineering/checkout-api-training/commit/a1b2c3d4e5f60718293a4b5c6d7e8f9012345678/reports/commerce-ci-unit-tests
```

This is **Bitbucket Cloud API v2**, not **Bitbucket Data Center's** `/rest/insights/latest/projects/...`. Mixing up the two APIs results in 404 errors or invalid request schemas.

## 5. Creating a Report for the First Time with PUT

### 5.1. JSON Payload Structure

A sample report for unit tests and coverage:

```json
{
  "title": "Commerce unit tests and coverage",
  "details": "Scan results for the verified commit; check CI for full logs.",
  "report_type": "TEST",
  "reporter": "commerce-ci",
  "link": "https://ci.example.org/builds/123",
  "result": "PASSED",
  "data": [
    {"title": "Passed tests", "type": "NUMBER", "value": 124},
    {"title": "Coverage", "type": "PERCENTAGE", "value": 84.5},
    {"title": "Duration", "type": "DURATION", "value": 12500},
    {"title": "Safe to merge?", "type": "BOOLEAN", "value": true}
  ]
}
```

**This is sample JSON, not a real scan result.** The `ci.example.org` link is illustrative; never expose public links to artifacts/logs containing sensitive data.

Per Atlassian documentation, core required fields on a report are `title`, `details`, and `report_type`. For useful and consistent reports, examples also include `result`, `reporter`, and `data`. Documentation specifies a limit of **up to 10 `data` metric items**; do not stuff thousands of findings into `data`—use annotations or appropriate artifact links instead.

### 5.2. Submitting from Outside Pipelines

Suppose in your **lab repository** you obtained a real commit SHA and saved the JSON above to `report.json` (no tokens in the file). An external CI system can use an OAuth bearer token fetched from a **secret manager** with appropriate permissions.

```bash
# The following variables are sample values: replace with real lab data
export BB_WORKSPACE="acme-engineering"
export BB_REPO="checkout-api-training"
export BB_COMMIT="a1b2c3d4e5f60718293a4b5c6d7e8f9012345678"
export BB_REPORT_ID="commerce-ci-unit-tests"

# BB_TOKEN must be supplied by a secret manager, never hardcoded in scripts.
test -n "$BB_TOKEN" || { echo "Missing BB_TOKEN" >&2; exit 1; }

curl --fail --silent --show-error \
  --request PUT \
  --url "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/commit/$BB_COMMIT/reports/$BB_REPORT_ID" \
  --header "Authorization: Bearer $BB_TOKEN" \
  --header "Accept: application/json" \
  --header "Content-Type: application/json" \
  --data-binary @report.json
```

Run the command from the directory containing `report.json`. Never paste real tokens into terminals that record history; `BB_TOKEN` must come from CI secret injection. Never enable `set -x` while passing an Authorization header or print sensitive response bodies to logs.

**Note on token scopes:** REST API documentation categorizes scopes by credential type (OAuth/Connect vs. Forge/API token). Check the **Scopes** section for the exact Reports endpoint and configure minimum repository permissions; having Read access in the UI does not guarantee a credential can upload reports in all contexts. On 401/403, inspect token type, permissions, app scopes, and auth mechanism—**never** grant workspace-wide Admin indiscriminately.

### 5.3. Checking HTTP Responses

- A **2xx** result means the API accepted the request; for report `PUT`, reference docs specify **200 OK**.
- If `curl --fail` exits nonzero, halt the workflow and inspect the redacted HTTP code/error.
- Do not rely solely on a script printing "Upload done"; call **GET on the same URL** to confirm the actual stored content.
- If a report does not show in the PR, first verify the request's **commit SHA and repository**.

Never infinitely retry 400 errors; fix the payload. For transient network errors or 429/5xx responses, retry with bounded backoff using the exact same report ID and commit to avoid creating new records.

## 6. Verifying via GET and Listing Reports

### 6.1. GET Specific Report

```bash
curl --fail --silent --show-error \
  --request GET \
  --url "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/commit/$BB_COMMIT/reports/$BB_REPORT_ID" \
  --header "Authorization: Bearer $BB_TOKEN" \
  --header "Accept: application/json"
```

Inspect `title`, `report_type`, `result`, `data`, `updated_on`, and returned `external_id`/ID. A successful GET on the **exact commit** is stronger evidence than merely receiving HTTP 200 from PUT.

### 6.2. GET All Reports for a Commit

```bash
curl --fail --silent --show-error \
  --request GET \
  --url "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/commit/$BB_COMMIT/reports" \
  --header "Authorization: Bearer $BB_TOKEN" \
  --header "Accept: application/json"
```

This is a **paginated** API; responses usually contain `values` and may include `next`. Do not count `values.length` on the first page and conclude the commit has only that many reports. When automating, follow the **`next` URL returned by the server**; never guess page numbers or hardcode page counts.

### 6.3. Interpreting Responses Correctly

| Indicator | Meaning |
| --- | --- |
| GET on exact URL returns 200 and result PASSED | Stored `PASSED` result for the **queried commit** |
| GET on exact URL returns 404 | Report does not exist for that repo/commit/reportId, or caller lacks access under security controls |
| GET on exact URL shows recent `updated_on` | Report was updated on that resource |
| PR hides report while GET returns 200 | Suspect wrong commit/PR context or UI/permission integration issue |
| GET list shows multiple reports with different IDs | Multiple tools/checks exist, or ID collision bug created logical duplicates |

**Never infer from `updated_on` that the source commit is the latest.** A report can be updated today for a commit from last week.

## 7. Updating an Existing Report: Keeping Commit and reportId Fixed

This is the core skill of this lesson.

### 7.1. Example Scan Transitioning from PENDING to PASSED

When CI starts:

```json
{
  "title": "Commerce dependency scan",
  "details": "Checking dependencies for the selected commit.",
  "report_type": "SECURITY",
  "reporter": "commerce-security-ci",
  "result": "PENDING",
  "data": [
    {"title": "Scanner stage", "type": "TEXT", "value": "running"}
  ]
}
```

Once the scan finishes and evaluates findings:

```json
{
  "title": "Commerce dependency scan",
  "details": "Dependencies checked; no findings exceed the configured threshold.",
  "report_type": "SECURITY",
  "reporter": "commerce-security-ci",
  "result": "PASSED",
  "data": [
    {"title": "Critical findings", "type": "NUMBER", "value": 0},
    {"title": "High findings", "type": "NUMBER", "value": 0}
  ]
}
```

Both payloads must target the **same URL**:

```text
PUT /repositories/acme-engineering/checkout-api-training/commit/<SHA-A>/reports/commerce-security-deps
PUT /repositories/acme-engineering/checkout-api-training/commit/<SHA-A>/reports/commerce-security-deps
```

The result is **one logical report for the same commit** updated in place, rather than creating `commerce-security-deps-001`, `...-002`, `...-003` causing duplicate cards.

### 7.2. What Makes a Stable ID?

Use a stable `reportId` based on **tool + check type**, for example:

- `commerce-unit-tests`
- `commerce-security-deps`
- `commerce-quality-lint`
- `acme.sonar-project-analysis`

Atlassian recommends prefixing with the tool/system name to reduce collisions. Do not generate a new random ID on every retry for the same scan type on a commit. Avoid characters requiring URL encoding in the URL ID if scripts do not handle escaping.

### 7.3. What About the Same reportId on a New Commit?

Suppose a PR's source branch has:

```text
Commit A = 111111...  (scanned)
Commit B = 222222...  (author pushed new commit)
```

These are **two distinct resources**:

```text
/commit/<SHA-A>/reports/commerce-security-deps
/commit/<SHA-B>/reports/commerce-security-deps
```

When the source branch advances from A to B, create a report **for B** after scanning code B. Report A does not migrate automatically. **Do not copy A's `PASSED` status onto B** if code B has not been checked. If CI runs concurrently, B might hold a `PENDING` report while A's scan completes—each result must be written to **the SHA of its own run**.

### 7.4. Updating a Report That Has Old Annotations

Reports and annotations are related yet separate API resources. Do not assume re-PUTting the report JSON **wipes all old annotations**. If a scanner re-runs on the same commit and a finding disappears:

1. Read the report's current list of annotations.
2. Use stable IDs to update still-present findings.
3. Delete **stale annotations managed by this integration** that are no longer valid via explicit DELETE calls per permissions/policy.
4. GET annotations again to verify count and content.
5. Only after the new results are validated should `result` and metrics be updated.

Never delete an entire report just to "clean up" when multiple tools/owners share it or audit evidence must be retained.

## 8. Choosing the Right Commit SHA — The Most Error-Prone Step

**The API path requires a commit SHA**, not a PR number or branch name in the `{commit}` position.

### 8.1. From the Git CLI

On a synced local branch:

```bash
git status
git branch --show-current

# Commit at working copy HEAD
git rev-parse HEAD

# Inspect active remotes
git remote -v

# Fetch latest remote refs and check source branch SHA on origin
git fetch origin
git rev-parse origin/feature/COM-142-timeout
```

**Distinctions:**

- `git rev-parse HEAD` is the current commit in your local working tree; it might not be pushed yet.
- `git rev-parse origin/feature/...` is the remote-tracking ref **after fetching**.
- The **PR source commit** SHA stored by Bitbucket in PR metadata is the authoritative reference when external CI processes a specific PR.
- `main`/destination branch has a different SHA; never upload source scan results to the destination commit just because it is the merge target.

If CI checks out a PR and performs a test merge with destination, `HEAD` inside the build environment may represent different content than the source commit you want to attach the report to. Define a clear policy: **which SHA's scan result is being reported?** If scanning a merge result, do not mislabel that outcome as purely a source-commit scan if the two snapshots differ.

### 8.2. Inside Bitbucket Pipelines

Variables provided by Pipelines:

| Variable | Meaning |
| --- | --- |
| `BITBUCKET_COMMIT` | Commit hash that triggered the pipeline |
| `BITBUCKET_WORKSPACE` | Workspace of the repository |
| `BITBUCKET_REPO_SLUG` | Repository slug |
| `BITBUCKET_REPO_OWNER` | Legacy variable, marked deprecated by Atlassian |
| `BITBUCKET_PR_ID` | Pull request ID, available only in PR pipelines |
| `BITBUCKET_PR_DESTINATION_BRANCH` | PR destination branch name, available only in PR pipelines |
| `BITBUCKET_PR_DESTINATION_COMMIT` | PR destination commit hash at the relevant point |

**Prefer `BITBUCKET_WORKSPACE` over deprecated `BITBUCKET_REPO_OWNER`.** When using `BITBUCKET_COMMIT` to upload reports, verify it matches the commit analyzed by the job. Never use `BITBUCKET_PR_DESTINATION_COMMIT` when reporting source branch analysis.

### 8.3. With External CI: Fetching the SHA Directly from the PR API

If a job has `PR_ID` without knowing the source SHA, read PR details via:

```http
GET https://api.bitbucket.org/2.0/repositories/{workspace}/{repo_slug}/pullrequests/{pull_request_id}
```

In the PR payload, check `source.commit.hash`, `source.branch.name`, source repository, and `destination.commit.hash`. If the source comes from a **different fork**, do not assume destination and source repositories share the same branches/commits; verify that the report commit actually exists in the target repository where the API writes and that credentials have permission there.

Comparison table:

| Field | Role |
| --- | --- |
| PR `id` | Review workflow identifier |
| `source.branch.name` | Branch name, which moves on push |
| `source.commit.hash` | Current source SHA of the PR |
| `destination.branch.name` | Target merge branch |
| `destination.commit.hash` | Destination SHA, not the source |
| `reportId` | Stable name for the analysis type |

### 8.4. Preventing Stale Results When Multiple Pipelines Run

Suppose an author pushes A, then pushes B before A's scan finishes:

```text
10:00 Pipeline A runs on SHA-A
10:03 Author pushes SHA-B; PR source is now B
10:05 Pipeline B runs on SHA-B
10:07 Pipeline A finishes, writes report SHA-A
10:10 Pipeline B finishes, writes report SHA-B
```

Both results can retain historical value. Yet during review/merge, decision-makers must read **the results for current SHA-B**, not use A's `PASSED` to approve B. Automation should:

1. Write reports strictly to the SHA from the triggering event/build (never fetch "latest" at upload time).
2. Before sending a "PR passed" notification, re-check the current source SHA.
3. If they differ, mark the signal **stale** and wait for the new commit's job.
4. Ensure CI/build merge checks also evaluate against the appropriate commit.

## 9. Using `report_type`, `result`, and `data` Properly

### 9.1. `report_type` and `result` Values

| Field | Value | When to Use? |
| --- | --- | --- |
| `report_type` | `SECURITY` | Vulnerabilities, dependencies, secrets scans |
| `report_type` | `COVERAGE` | Test coverage |
| `report_type` | `TEST` | Unit/integration/e2e tests |
| `report_type` | `BUG` | Static analysis, logic findings |
| `result` | `PASSED` | Outcome satisfies the tool's defined criteria |
| `result` | `FAILED` | Criteria unmet / findings exceed threshold |
| `result` | `PENDING` | No final outcome yet |

A `PASSED` report confirms only that **the reported tool's criteria** were met. It does not guarantee bug-free code. A `FAILED` report alone does not indicate severity or whether it is a blocker: examine `details`, metrics, annotations, and team policy.

### 9.2. Metric Data Types

| `data.type` | `value` Type | Example |
| --- | --- | --- |
| `BOOLEAN` | JSON boolean | `true` / `false` |
| `NUMBER` | JSON number | `124` |
| `PERCENTAGE` | Number from 0 to 100 | `84.5` |
| `DURATION` | Number in **milliseconds** | `12500` = 12.5 seconds |
| `DATE` | Unix timestamp in **milliseconds** | `1765756800000` |
| `TEXT` | String | `"scan complete"` |
| `LINK` | Object with `text` and `href` | `{"text":"Build log","href":"https://ci.example.org/123"}` |

**Unit errors are a common bug:** `DURATION` is not in seconds by default; sending `12` instead of `12000` displays the wrong duration. `DATE` likewise must not use Unix seconds when the API expects milliseconds.

Do not pass arbitrary objects/arrays into `NUMBER`/`TEXT` values. For `LINK`, use the structured object with an authorized URL. Keep `data` concise (at most 10 items) and meaningful for reviewers.

## 10. Adding Findings with Annotations

Reports provide the overview. **Annotations** explain individual findings, optionally pinned to a file and line.

### 10.1. Example Annotation

```json
{
  "annotation_type": "VULNERABILITY",
  "summary": "Input is not validated before constructing query.",
  "details": "Validate input and use parameterized queries; verify with tests.",
  "severity": "HIGH",
  "result": "FAILED",
  "path": "src/orders/query.ts",
  "line": 42,
  "link": "https://scanner.example.org/findings/COM-142-01"
}
```

`path` must be **relative to the repository root**, using `/` separators; never use runner paths like `/opt/agent/workspace/src/orders/query.ts`. `line` must match the **reported commit snapshot**, not line numbers after subsequent PR edits.

Atlassian defines `annotation_type` and `summary` as required fields. `path` and `line` are optional; general findings not tied to a fixed file/line can be reported without them. Only attach a location when it is accurate to avoid misleading reviewers.

### 10.2. Annotation Field Values

| Field | Values |
| --- | --- |
| `annotation_type` | `VULNERABILITY`, `CODE_SMELL`, `BUG` |
| `result` | `PASSED`, `FAILED`, `IGNORED`, `SKIPPED` |
| `severity` | `CRITICAL`, `HIGH`, `MEDIUM`, `LOW` |
| `path` | File path relative to repo root |
| `line` | Code line at the analyzed commit |
| `external_id` / annotation ID | Stable identifier for the finding |

Severe defects should include reproduction/remediation guidance and a link to detailed reports if sharing is permitted. Never publish raw logs containing tokens or customer payloads in `details`.

### 10.3. PUT a Single Annotation

After the report is created, upload a finding with a stable ID:

```bash
curl --fail --silent --show-error \
  --request PUT \
  --url "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/commit/$BB_COMMIT/reports/commerce-security-deps/annotations/deps-001" \
  --header "Authorization: Bearer $BB_TOKEN" \
  --header "Accept: application/json" \
  --header "Content-Type: application/json" \
  --data '{
    "annotation_type": "VULNERABILITY",
    "summary": "Dependency must be updated to a safe version.",
    "severity": "HIGH",
    "result": "FAILED",
    "path": "package-lock.json"
  }'
```

This record uses `annotationId=deps-001` in the URL. Calling PUT again on the **exact same URL** with updated content updates that record; a different ID creates a different finding. Payload is illustrative for a lab repository.

### 10.4. Bulk POST Multiple Annotations

Endpoint:

```http
POST /repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}/annotations
Content-Type: application/json
```

Payload is a **JSON array**:

```json
[
  {
    "external_id": "commerce-sec-dependency-001",
    "annotation_type": "VULNERABILITY",
    "summary": "Dependency A has a verified issue.",
    "severity": "HIGH",
    "path": "package-lock.json"
  },
  {
    "external_id": "commerce-sec-code-002",
    "annotation_type": "CODE_SMELL",
    "summary": "Function should be split into smaller units for testability.",
    "severity": "LOW",
    "path": "src/payments/retry.ts",
    "line": 42
  }
]
```

Documented API limits:

- **Maximum 1,000 annotations per report.**
- **Maximum 100 annotations per bulk POST request.**
- Each annotation in a bulk POST needs a **unique `external_id`** for stable create/update.
- GET annotations responses are also **paginated**.

If a scanner returns 250 findings, split into at most three batches (100 + 100 + 50). If counts exceed 1,000, prioritize high-severity findings, summarize counts, and link to an access-controlled external report rather than attempting to upload tens of thousands of records or causing repeated API failures.

## 11. Submitting Reports in Bitbucket Pipelines Without Embedding Tokens

Atlassian documents a proxy bundled with **Bitbucket Pipelines** steps for calling the Reports API. In compatible pipelines, the proxy listens at:

- `http://localhost:29418` from a pipeline step.
- `http://host.docker.internal:29418` for certain custom pipes running inside separate Docker containers.

The proxy injects a valid Authorization header for the Reports API via the built-in integration, removing the need to embed tokens in scripts. **Use this proxy only when running inside a supported Bitbucket Pipelines environment**; do not expect `localhost:29418` to work on a laptop or external CI.

### 11.1. Example Calling PUT Report via Proxy

Suppose the CI step generated `report.json` from actual scan output:

```bash
test -n "$BITBUCKET_WORKSPACE" || exit 1
test -n "$BITBUCKET_REPO_SLUG" || exit 1
test -n "$BITBUCKET_COMMIT" || exit 1

curl --fail --silent --show-error \
  --proxy "http://localhost:29418" \
  --request PUT \
  --url "http://api.bitbucket.org/2.0/repositories/$BITBUCKET_WORKSPACE/$BITBUCKET_REPO_SLUG/commit/$BITBUCKET_COMMIT/reports/commerce-ci-unit-tests" \
  --header "Accept: application/json" \
  --header "Content-Type: application/json" \
  --data-binary @report.json
```

**Explanation:**

- `BITBUCKET_WORKSPACE`, `BITBUCKET_REPO_SLUG`, and `BITBUCKET_COMMIT` are default Pipelines variables.
- The `http://api.bitbucket.org/...` URL routes through **Atlassian's dedicated local proxy**, per the official example; **never send credentials outside this proxy environment over plain HTTP**.
- Do not add a manual Authorization header in the proxy example when the proxy handles it.
- Outside Bitbucket Pipelines, use **HTTPS and external authentication** as shown in Section 5.
- If a pipeline uses a different container/runner topology where the proxy is unavailable, consult the relevant docs instead of falling back insecurely.

### 11.2. Integrating with `bitbucket-pipelines.yml`

Structural integration skeleton (requires a real report-building script):

```yaml
image: node:22

pipelines:
  pull-requests:
    "**":
      - step:
          name: Tests and Code Insights
          script:
            - npm ci
            - npm test
            - echo "Generate report.json from real test results"
            - echo "Then upload report with the documented proxy curl command"
```

The last two `echo` lines are **placeholders illustrating the required implementation**, **not** a working Code Insights integration. In practice, replace them with a tool/CI parser producing schema-valid `report.json` followed by the verified `curl` command. Hardcoding a static `PASSED` payload without running tests produces a **false report**.

### 11.3. Publishing Reports Even When the Scanner Fails

Common pitfall: the scanner command exits nonzero, halting the step before uploading the `FAILED` report. Proper design:

1. Run the scanner and **capture its exit code** (do not swallow errors).
2. Generate the `PASSED`/`FAILED` or `PENDING` report from real data.
3. Upload the report and verify the HTTP status.
4. Preserve artifacts safely when debugging is required.
5. **Return the failure exit code** so build status reflects the check failure per policy.

Never "change to success" just to upload a report. Use `after-script` or controlled exit-code handling if the pipeline framework requires it; explicitly define both upload-failure and scan-failure behavior in policy.

## 12. Viewing Reports and Annotations in the Bitbucket UI

### 12.1. On a Pull Request

1. Open the repository, go to **Pull requests**, and choose the PR under review.
2. In the left menu, open **Reports**, or view report cards in the right sidebar.
3. Inspect the title, reporter, status, and metrics of published reports.
4. Open a report to read `details` and external result links.
5. For annotations, switch to the **Diff/Files changed** tab and inspect file/line findings if present.
6. Match the report's commit against the PR's **current source commit**; if new commits were just pushed, wait for updated results.

Per Atlassian documentation, if no integration or reports have been sent, the Reports section may have no data. Configuring Code Insights does not generate test/security reports unless a scanner runs.

### 12.2. On Pipelines

1. Select **Pipelines** in the repository.
2. Open the relevant pipeline run.
3. Click the **`# reports`** link in pipeline details once results are uploaded successfully.
4. Open the report and confirm commit/metrics.
5. If missing, inspect redacted upload logs and query the GET API for the exact SHA.

### 12.3. Hiding Annotations Does Not Delete Reports

Bitbucket includes an annotation display toggle in PR diffs. Users can hide them under Settings/Show options; this **does not mean the API deleted the report or annotations**. If GET still returns the report while the diff shows nothing, verify display settings before bulk-reuploading.

## 13. Idempotency, Retries, Concurrency, and Stale Data

A production integration needs reliable update behavior, not just a one-off successful PUT.

### 13.1. Canonical Resource Key

Think of a report as a tuple:

```text
(repository, commit SHA, reportId)
```

And an annotation as:

```text
(repository, commit SHA, reportId, annotationId)
```

**Identifier-level idempotency:** calling PUT on the same URL multiple times creates/updates **the same resource**. This does not guarantee the final content stays unchanged across differing payloads: **a later update overwrites an earlier one**, so execution ordering must be managed.

### 13.2. Preventing Races Between Concurrent Retries on the Same SHA

Example:

```text
Run A scans SHA-X: FAILED, but upload is delayed
Run B retries SHA-X: PASSED, uploads first
Run A uploads later: report flips back to FAILED
```

To avoid "last writer wins" letting stale runs overwrite newer runs:

- Allow only one run to be **authoritative** per tool/commit when possible.
- Record run ID, commit SHA, and scanner version in `details` or a secure link field.
- On pipeline retries, compare the publishing run against the latest run per policy.
- If two independent runs must coexist, intentionally use distinct report IDs; **do not call that updating a single report**.
- Never let an older job unconditionally replace a newer `PASSED` status with an old `PENDING` status.

### 13.3. Handling New Commits

When a PR's source advances from `SHA-A` to `SHA-B`, preserve A's history while using only B's results for current decisions. Notification and gating systems must verify the source SHA at evaluation time.

### 13.4. Safe Retries

| Response | Recommended Handling |
| --- | --- |
| HTTP 200/2xx | GET the resource back and verify contents |
| 400 | Fix JSON/schema/enum/limits; do not retry indefinitely |
| 401 | Check auth token, proxy, or credential lifecycle |
| 403 | Check repo permissions, token scope, or org policy |
| 404 | Check workspace, repo, commit, report ID, and access |
| 429 | Respect rate limits/`Retry-After` if present; back off |
| 5xx/network timeout | Retry with bounded backoff using the **same URL and payload** |

HTTP 409/412 or environment-specific errors can occur during conflicts/races; read the actual response instead of blindly switching to `DELETE` before understanding the cause. Never print raw API tokens into logs while debugging 401s.

## 14. Securing Report Data and Credentials

### 14.1. Tokens and Permissions

- Use an OAuth/API token or credential type supported by the Bitbucket Cloud REST API, scoped to the **minimum repository permissions** listed under the endpoint's **Scopes** section.
- Store secrets in **secured repository/workspace variables** or a secret manager; never commit them to the repo.
- Assign an owner/automation owner to each credential, with expiration and rotation/revocation procedures.
- Do not use broad personal Admin credentials for CI when an appropriate service integration exists.
- Never pass tokens on command lines printed to logs, shared screenshots, or GET links containing credentials.
- Inside Pipelines, prefer Atlassian's documented proxy where supported.

### 14.2. Report Content Can Also Be Sensitive

`title`, `details`, `link`, `path`, and annotations are visible to anyone with repository/PR read permissions. Avoid exposing:

- Passwords, tokens, private SSH keys, secret environment variables.
- Configuration file contents containing sensitive values.
- Customer payloads or PII from logs.
- Internal system paths unnecessarily revealing security architecture.
- Artifact URLs containing token/secret query strings.

If a scanner detects a secret, the report should state the **issue type and redacted location**, without copying the secret value into the annotation. Execute **secret rotation/revocation** via a separate incident workflow even after fixing the commit.

### 14.3. Publication Metadata Standards

Each report should preserve enough metadata to explain itself:

| Attribute | Recommended to Store |
| --- | --- |
| Source commit | Analyzed SHA |
| Tool + version | Appropriate tool name/version |
| Rule set | Quality/security policy applied |
| Run ID | Execution ID without credentials |
| Report ID | Stable name within tool namespace |
| Result | Actual PASSED/FAILED/PENDING outcome |
| Artifact link | Appropriately access-controlled HTTPS link |
| Time | Measured duration if needed; avoid guessing |

Never treat a clean scanner run as a guarantee of "absolute security."

## 15. Troubleshooting Real-World Errors

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| PUT returns 404 | Wrong repo slug/workspace/commit or lacking permissions | Verify URL, SHA existence, repo permissions |
| PUT returns 401/403 | Missing/expired credential, wrong token scope, or wrong proxy | Check auth per token type and least-privilege access |
| PUT returns 400 | Payload missing `title`/`details`/`report_type`, invalid enum, or `data` exceeds limit | Compare JSON against docs; validate before upload |
| Report appears on older commit | Job grabbed SHA before branch moved | Capture exact run SHA and compare to PR source |
| PR still hides report | Report on different commit/repo; UI stale | GET exact SHA; verify source commit and PR |
| GET report returns 200, diff hides annotations | Annotations not sent, wrong `path`/`line`, or hidden | GET annotations, check diff settings and paths |
| Scan shows PASSED while build is red | Code Insights result differs from commit/build status | Inspect pipeline exit codes, build, and merge checks |
| Scan FAILED, yet PR still merges | Code Insights does not automatically create a merge gate | Configure CI/custom merge check and branch restrictions |
| Retries create duplicate reports | `reportId` includes build number/timestamp each run | Keep a fixed ID when updating the same report |
| Retry overwrites newer result with older one | Multiple jobs write to same reportId/commit concurrently | Coordinate one authoritative publisher and check concurrency |
| Duplicate annotations | Each scan generates a new `external_id` | Derive deterministic IDs from findings and clean up old annotations |
| Stale annotations remain after fix | Only PUT the report without reconciling annotations | List and delete stale annotations owned by the tool |
| POST annotations fails | Array > 100 items or missing `external_id` | Batch ≤ 100, unique IDs |
| Report has too many findings | Exceeded 1,000 annotations/report | Filter/prioritize by severity; host full list externally with access control |
| Coverage displays wrong | Sent `0.84` instead of `84` for `PERCENTAGE` | Send number from 0 to 100 |
| Duration displays wrong | Used seconds instead of milliseconds | Multiply seconds by 1,000 for ms |
| Report missing in Pipelines | Integration did not publish or upload step failed | Check logs and GET API; verify proxy |
| `localhost:29418` proxy fails | Called from local machine/external CI or unsupported runner topology | Use HTTPS + external auth; check Pipelines environment |
| Security scan needed, yet report leaks secret | Scanner copied raw finding or log | Redact, restrict links, trigger incident response if leaked |

## 16. Real-World Scenario: PR Updated Across Two Commits

**Context:** The Commerce team has PR #42 from `feature/COM-142-timeout` into `main`.

### Before the Author's Fix

```text
PR #42 source commit = SHA-A
Test scanner = PASSED
Security scanner = FAILED (1 HIGH finding)
Reports:
  SHA-A / commerce-ci-unit-tests = PASSED
  SHA-A / commerce-security-deps = FAILED
Annotations:
  SHA-A / commerce-security-deps / deps-001
```

The reviewer reads the finding and requests that the author fix the dependency. A green unit test result does not waive the security finding.

### After the Author Fixes and Pushes

```text
PR #42 source commit = SHA-B
Security scanner must re-run on SHA-B
Unit tests must re-run on SHA-B

Never:
  - Carry over SHA-A's PASSED to SHA-B without testing.
  - Treat SHA-A's FAILED as SHA-B's result if B has not been scanned.
  - Assume SHA-A's report disappears from history.
```

The new scan runs and executes:

```text
PUT /commit/<SHA-B>/reports/commerce-ci-unit-tests
PUT /commit/<SHA-B>/reports/commerce-security-deps
POST /commit/<SHA-B>/reports/commerce-security-deps/annotations
GET /commit/<SHA-B>/reports
```

If zero findings remain, B's security report is `PASSED`, with `data` reflecting 0 findings; there is no need to create fake annotations to represent "0 findings." If the PR source later updates to SHA-C, checks must repeat on C.

### Reviewer Checklist

1. What is the PR's current source SHA?
2. Does Code Insights have reports for that exact SHA?
3. Did build status/Pipelines pass on the corresponding commit?
4. Are metrics, annotations, and artifact links clear and properly permissioned?
5. Have code reviews, approvals, and PR tasks been addressed?
6. Which conditions do merge checks and branch restrictions enforce?
7. If any report is `FAILED`/`PENDING`, who is accountable for resolution?
8. After merge, are there separate staging/production pipelines to monitor?

**Never rely on a single report to conclude the entire process is complete.**

## 17. Lab Exercise and Self-Check

### 17.1. Environment

Use a **Bitbucket Cloud lab repository** where you hold valid permissions. You do not need to run live commands if lacking tokens/repositories; you can analyze payloads, endpoints, and simulated outcomes. Never run API `DELETE` on someone else's report.

### 17.2. Tasks

1. Record the exact workspace, repo slug, and commit SHA of a pushed lab branch.
2. Choose `reportId=lab-unit-tests`, and explain why timestamps must not be added to the ID on retries.
3. Build a `TEST/PENDING` payload with a `NUMBER` metric `"Tests run"`.
4. PUT it to a **real commit SHA**; GET the report back and verify ID, result, and `updated_on`.
5. After running lab tests, PUT to the exact same URL with `PASSED` or `FAILED` matching actual outcomes.
6. Verify via GET that no duplicate report cards with extra IDs were created.
7. Create another report `lab-security`, adding a hypothetical `VULNERABILITY` annotation on an existing lab file using `PUT .../annotations/{annotationId}`.
8. Build a bulk array with two findings having distinct `external_id`s; explain the 100-per-batch and 1,000-per-report limits.
9. Walk through the branch advancing to a new commit; state the new URL and why the old report cannot be reused.
10. If the lab has Pipelines, test the proxy mechanism to avoid placing separate tokens inside compatible steps.
11. Compare a `FAILED` report result against actual build statuses and merge checks.
12. Produce a decision table: which report is latest, who owns stale/failed outcomes, and whether merge criteria are satisfied.

### 17.3. Verification Matrix

| Case | Input | Expected Observation |
| --- | --- | --- |
| Create report | PUT SHA-A/new reportId | GET on same URL returns report |
| Update report | PUT SHA-A/**existing** reportId with new result | Same resource updated |
| Change reportId | PUT SHA-A/different reportId | Different resource, not an update to old ID |
| Change SHA | PUT SHA-B/reportId | Separate report for B |
| Missing required field | PUT missing `title`/`details`/`report_type` | API may return 400 |
| Annotation PUT | Stable ID and valid file/path | GET returns corresponding annotation |
| Annotation bulk POST | Array of 2 findings with distinct `external_id`s | Both findings created/updated |
| Bulk >100 | Array of 101 findings | Must split into batches, never upload in one shot |
| GET multiple reports | Response includes `next` | Follow pagination |
| PR source changed | Old report still on SHA-A | Do not use as evidence for SHA-B |
| Invalid credentials | Expired token/wrong scope | 401/403, never print secret |

### 17.4. Self-Check Questions

1. Why does the report URL include `/commit/{commit}/` rather than just a PR ID?
2. Which HTTP method creates **or updates** a report in Bitbucket Cloud?
3. To update the same report on the same commit, which parts of the URL stay unchanged?
4. Is a `PASSED` report on commit A automatically valid for a new commit B?
5. Why must `BITBUCKET_COMMIT` be distinguished from `BITBUCKET_PR_DESTINATION_COMMIT`?
6. Why might `git rev-parse HEAD` not equal the PR source SHA an external CI needs?
7. Does `PERCENTAGE=0.85` represent 0.85% or 85%? Which value should be sent for 85%?
8. Does `DURATION` use seconds or milliseconds?
9. Does a `FAILED` report automatically trigger mandatory merge checks?
10. When should annotations be used instead of stuffing extra `data` items?
11. What is the maximum number of findings per bulk annotations POST request?
12. What is the maximum number of annotations per report?
13. Why must a finding's `external_id` be stable?
14. When a rerun finds zero issues, why is re-PUTting the report insufficient to clear old annotations?
15. Does the `localhost:29418` proxy work from every local laptop?
16. When a scanner fails, why must the pipeline still reflect failure after submitting the report?
17. When two CI runs on the same SHA finish out of order, how do you prevent a race condition?
18. Which types of data must never appear in `details`, annotations, or artifact links?

## 18. Official References

The following sources apply to **Bitbucket Cloud**, distinct from **Bitbucket Data Center** REST API docs:

- [Atlassian Support — Code insights](https://support.atlassian.com/bitbucket-cloud/docs/code-insights/): viewing reports in PR/Pipelines, report payloads, annotations, limits, and the Pipelines authentication proxy.
- [Atlassian Developer — Bitbucket Cloud REST API: Reports](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-reports/): GET/PUT/DELETE reports, GET/POST/PUT/DELETE annotations, `report_type`, `result`, `data.type`, and per-endpoint scopes.
- [Atlassian Support — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): `BITBUCKET_COMMIT`, `BITBUCKET_WORKSPACE`, `BITBUCKET_REPO_SLUG`, `BITBUCKET_PR_ID`, and secured variables.
- [Atlassian Developer — Bitbucket Cloud REST API: Pullrequests](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/): reading `source.commit.hash`, `destination.commit.hash`, and PR state.
- [Atlassian Support — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): build statuses, approvals, tasks, and merge check enforcement.
- [Atlassian Support — Set up and use custom merge checks](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-use-custom-merge-checks/): custom controls when policies require checking reports or unavailable checks.
- [Atlassian Support — Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/): YAML and organizing scanner execution steps.
- [Atlassian Developer — Authentication methods](https://developer.atlassian.com/cloud/bitbucket/rest/intro/#authentication): REST API authentication schemes and scope usage.
- [Git — git-rev-parse](https://git-scm.com/docs/git-rev-parse): verifying local commit hashes.
- [Git — git-fetch](https://git-scm.com/docs/git-fetch): updating remote-tracking refs before comparing SHAs.

> **Takeaway:** Bitbucket Cloud Code Insights reports are identified by **repository + commit SHA + reportId**. Use **PUT** on the same URL to update a report instead of generating random IDs on retries; when code advances to a new commit, analyze and publish results for the **new SHA**. Annotations have their own API and lifecycle. Verify via GET, protect credentials, and never confuse a report's `result=FAILED` with a build status or mandatory merge check.
