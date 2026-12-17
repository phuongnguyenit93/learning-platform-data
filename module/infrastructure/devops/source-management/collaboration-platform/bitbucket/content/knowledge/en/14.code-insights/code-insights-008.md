# Detecting Stale Reports or Results Not Belonging to the Current Commit

## 1. Objectives and Real-World Scenario

**Bitbucket Cloud Code Insights** surfaces code analysis results inside the pull request (PR) workflow: security scans, tests, coverage, code quality, or findings pinned to files and lines. This helps reviewers read reports directly inside Bitbucket, yet a **`PASSED`** report does not by itself prove that the **latest commit awaiting merge** has been analyzed.

Example: a PR opens at commit `A`, the pipeline scans it and posts a `PASSED` report. Afterward, the author pushes commit `B`. If reviewers rely on results from `A` or an old build link, the team could merge new code without scan evidence for the new code. Even riskier is a job that scans `A` yet, due to a buggy script, posts `A`'s results to the report path meant for `B`.

This lesson belongs to the **Code Insights** chapter of the Bitbucket collaboration module, connecting concepts across commits, branches, PRs, reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security.

After this lesson, you will be able to:

1. Distinguish **Code Insights report**, **annotation**, **commit build status**, and **merge check**.
2. Identify the source SHA, destination SHA, report-path SHA, and the SHA/code tree actually inspected by the scanner.
3. Spot stale reports, missing reports, in-progress runs, or results attributed to the wrong commit.
4. Query reports per commit via the UI and Bitbucket Cloud REST API v2.
5. Understand why PR Pipelines can scan a simulated merge result, legitimately making `git rev-parse HEAD` differ from `BITBUCKET_COMMIT`.
6. Design CI workflows resistant to out-of-order job completion, stale callback overwrites, misaligned line annotations, and merging with insufficient evidence.
7. Practice verifying two source revisions `A` and `B` in a lab repository.

> **Scope:** Intended for **Bitbucket Cloud**; do not apply verbatim to Bitbucket Data Center/Server. Repository names, SHAs, builds, and parameterized endpoints in examples are hypothetical. Read-only API queries do not mutate repositories; never run report-writing APIs or attempt merges on production without authorization.

## 2. Which Commit Does a Code Insights Report Attach To?

Per Atlassian documentation, the **Bitbucket Cloud Reports API attaches reports to a commit** via paths shaped like `/commit/{commit}/reports`. A report has a title, type, reporter, status, data, and sometimes an external link. An **annotation** is a finding belonging to a report, optionally attached to a file/line.

| Concept | What Is It Used For? | Example |
| --- | --- | --- |
| **Commit SHA** | Identifies a specific Git snapshot. | Commit `A` or `B`. |
| **Report ID** | Integration-chosen report identifier, unique within a commit. | `security-deps`. |
| **Report result** | Scanner's verdict on the scanned data. | `PASSED`, `FAILED`, `PENDING`. |
| **Annotation** | Detailed finding within a report. | Defect at `src/auth/token.ts`, line 42. |
| **PR source tip** | Latest commit on the source branch when viewing the PR. | `B`. |
| **PR destination tip** | Latest commit on the target merge branch. | `D1`, then `D2`. |
| **Build/commit status** | Separate status of a CI job attached to a commit. | `SUCCESSFUL`/`FAILED`. |
| **Merge check** | Conditions a PR must satisfy before merging, depending on config and plan. | Latest build passing, approvals, tasks. |

### 2.1. Official Report Result Values

Bitbucket Cloud Reports API currently documents:

| `result` | Proper Meaning | What Reviewers Should Do |
| --- | --- | --- |
| `PASSED` | Scanner reported pass **for the scope actually scanned**. | Verify commit and analysis scope before relying on it. |
| `FAILED` | Scanner reported criteria unmet. | Inspect report, annotations, and authorized logs. |
| `PENDING` | No final verdict yet. | Wait for results or investigate job; never treat as pass. |
| No report | No data found at the queried commit/ID. | Check pipeline, API, permissions, and SHA; never equate with PASSED. |

Valid `report_type` values are `SECURITY`, `COVERAGE`, `TEST`, `BUG`. Annotations have types `VULNERABILITY`, `CODE_SMELL`, `BUG` and severities such as `CRITICAL`, `HIGH`, `MEDIUM`, `LOW`. **Do not confuse** annotation values `SKIPPED` or `IGNORED` with the overall report `result`.

### 2.2. A Stale Report Is Not Necessarily a Wrong Report

A `PASSED` report at commit `A` can be **valid historical evidence for `A`**. It simply is insufficient to conclude that source tip `B` passed. Record it honestly:

~~~text
security-deps: PASSED at A
Current PR source: B
Assessment: STALE_FOR_CURRENT_PR — no security scan evidence for B yet
~~~

`STALE_FOR_CURRENT_PR` is an **internal assessment label**, not a `result` value in the Bitbucket API. Do not look for a mandatory `STALE` field in the Cloud Reports API.

Sources: [Atlassian — Code insights](https://support.atlassian.com/bitbucket-cloud/docs/code-insights/) and [Bitbucket Cloud REST API — Reports](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-reports/).

## 3. Four SHAs to Reconcile Before Trusting a Report

| Symbol | Where to Read It | Question Answered |
| --- | --- | --- |
| **S — Source SHA** | PR `source.commit.hash` or current source branch tip. | Which code is currently proposed for merge? |
| **R — Report SHA** | `{commit}` in the Code Insights report endpoint. | Which commit is the report attached to? |
| **A — Analyzed SHA/tree** | CI checkout, scanner logs, artifacts, or tool metadata. | Which code tree did the scanner **actually scan**? |
| **D — Destination SHA** | PR `destination.commit.hash` or latest target ref. | Which target revision is the source merging into? |

Also capture **reporter, report ID, tool version, ruleset/profile, build ID, timestamp, and scan mode**. When scanning a simulated merge result, record **M — merge-result SHA/tree** and the destination SHA used by the job.

~~~mermaid
flowchart TD
    SRC["PR source A"] --> SCANA["Scan code A"]
    SCANA --> RA["Report security-deps at A = PASSED"]
    SRC --> PUSH["Push new commit B"]
    PUSH --> SRCB["Current PR source B"]
    RA --> C{"Does Report SHA R equal source S?"}
    SRCB --> C
    C -- "No" --> OLD["Report A does not prove B"]
    C -- "Yes" --> VERIFY["Verify analyzed tree and ruleset"]
    OLD --> RERUN["Re-run against exact revision B"]
    RERUN --> RB["Report at B; verify contents and CI"]
~~~

### 3.1. Easily Confused Cases

| S | R | Actually Scanned A | D | Sound Conclusion |
| --- | --- | --- | --- | --- |
| `B` | `B` | Source tree `B` | `D1` | **CURRENT for source** if ruleset/build are valid. |
| `B` | `A` | Source tree `A` | `D1` | **STALE** relative to current source B. |
| `B` | `B` | Source tree `A` | `D1` | **MISATTRIBUTED**: report was posted to the wrong commit. |
| `B` | `B` | Merge result of `B + D1` | `D1` | Can be valid for **integration at D1**, if scan mode is explicitly noted. |
| `B` | `B` | Merge result of `B + D1` | `D2` | **DESTINATION OUTDATED**; re-evaluate integration. |
| `B` | `B` | No final outcome yet | `D1` | **PENDING**; cannot confirm pass yet. |
| `B` | `B` | B, but scanner/ruleset outdated | `D1` | Re-assess **compliance with current policy**. |

Labels `CURRENT`, `STALE`, `MISATTRIBUTED`, and `DESTINATION OUTDATED` are **team workflow classifications**, not API-returned `result` enums.

**Key rule:** For **source-only** scans, we normally require `R = S = A`. For **PR merge-result scans**, A can be the post-merge simulated tree and **intentionally differ from S**. In that case, verify A was built from **S and D**, rather than mislabeling it merely because the SHA differs.

## 4. Signs a Report Is No Longer Applicable

### 4.1. New Commit Just Pushed to Source Branch

PR Activity/Commits shows a new push, yet scanner notifications still link to an earlier build. **Never use** a "scan passed" email from commit A to approve commit B. Locate the new report at B and verify the actual build.

### 4.2. Report Has Recent `updated_on`, Yet the Scan Is Old

A retry or delayed callback can update a report today using output computed on last week's snapshot. `updated_on` indicates only when **the record** was modified, not **which code was scanned**. Check the scanner's source SHA, build ID, and ruleset.

### 4.3. No Annotations Visible on the Diff

Annotations may not show because:

- The UI has **annotations hidden**.
- The file/line does not match the viewed diff.
- The scanner generated only a summary report without annotations.
- The viewer is looking at the wrong PR, commit, or repository.
- The job has not finished or annotation upload failed.

Never conclude "zero vulnerabilities remain" just because a line marker vanished; check the **summary report, GET annotations, and scan logs**.

### 4.4. Destination Changed Even Though Source Did Not

Commit B may have been scanned cleanly, yet `main` subsequently received a new commit changing an API or dependency. **A source scan at B still speaks only about B**, not integration with the updated `main`. If policy requires integration testing, check D and re-run the PR pipeline/merge queue per policy.

### 4.5. Skipped Pipelines

A new commit had `[skip ci]`/`[ci skip]`, missed trigger patterns, came from a fork without automatic pipeline execution, hit a runner error, or had the scanner step disabled. **No new report does not mean PASSED.**

## 5. Checking via the Bitbucket Cloud UI

### Step 1 — Confirm the Right PR and SHA

1. Navigate to the workspace/repository holding the PR; verify **source repository/branch** and **destination**.
2. Under **Commits**, record the latest source commit; for programmatic checks, grab the full SHA.
3. Record the current destination and recent push timestamps.
4. Do not confuse a commit from an old email/Slack alert or another fork with the current source tip.

### Step 2 — Inspect Code Insights Reports

Per Atlassian documentation:

1. Open the PR and select **Reports** in the left sidebar or the report panel on the right if shown.
2. Open the relevant scanner report; record `title`, `reporter`, `result`, and detail link.
3. Open the build/scanner link and verify **analyzed revision**, build ID, tool version, and timestamp.
4. If the report came from Bitbucket Pipelines, open **Pipelines**, click the pipeline run, and select the `# reports` link in the run details.

Absence of the Reports section may mean the repo **has not configured a report-producing integration/pipe**. That is not proof the current commit has no issues.

### Step 3 — Inspect Annotations in Files Changed

Bitbucket Cloud supports displaying annotations in the diff with a **show/hide** toggle. Do the following:

1. Check the PR's annotation display setting.
2. Inspect modified files/lines, including renamed files.
3. If the summary report lists findings yet no markers appear, fetch data via the API for the exact commit.
4. Do not cite **"possibly obsolete" from Bitbucket Data Center docs** to assume an identical UI label/flow always exists in Cloud.

### Step 4 — Record Evidence

~~~text
Workspace / repo / PR: engineering-demo/checkout-api/#57
Source branch: feature/APP-317-checkout
Source tip SHA (S): <full SHA>
Destination branch and SHA (D): main / <full SHA>
Report ID: security-deps
Report commit SHA (R): <full SHA>
Analyzed SHA/tree (A): <source or merge result>
Build ID / scanner version / ruleset: ...
Result and update timestamp: ...
Build link / PR link / Evidence: ...
Freshness conclusion: ...
~~~

## 6. Fetching Source/Destination SHAs via Git CLI

Assuming the lab repository is cloned and source and destination live in the same repository:

~~~bash
git remote -v
git status
git fetch origin
git rev-parse origin/feature/APP-317-checkout
git rev-parse origin/main
git log -1 --format="%H %s" origin/feature/APP-317-checkout
git log -1 --format="%H %s" origin/main
~~~

`git fetch` updates remote-tracking refs without pushing code to Bitbucket. Output reflects the **most recent fetch**, and can change if the remote updates afterward. Never run `git rev-parse HEAD` on an outdated local branch to infer a PR's latest source tip.

Compare A and B when objects are available locally:

~~~bash
git show --stat <SHA_A>
git show --stat <SHA_B>
git log --oneline <SHA_A>..<SHA_B>
git diff --stat <SHA_A> <SHA_B>
~~~

Replace placeholders with real Git SHAs. Even if the diff A→B is a single line, A's report **does not carry over to B** when policy requires scanning new commits.

### 6.1. For PRs from Forks

The source repository may differ from the destination:

~~~text
Destination: engineering-demo/checkout-api, main
Source: contributor/checkout-api, feature/APP-317-checkout
~~~

Do not take a same-named branch on the destination repo as the source SHA. Read `source.repository` and `source.commit.hash` via the PR/API, or fetch from the team-managed fork remote. Reviewers do not need push access to the fork to verify reports.

## 7. Cloud REST API: Querying Reports by Commit (Read-Only)

### 7.1. Endpoints

Bitbucket Cloud REST v2:

~~~text
GET /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports
GET /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}
GET /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/reports/{reportId}/annotations
~~~

These are **read** endpoints; never use Data Center's `/rest/insights/latest/...` path on Cloud.

Docs: [Bitbucket Cloud REST API — Reports](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-reports/).

### 7.2. Listing Reports at the Current Source SHA

Bash example using a **valid OAuth Bearer token**:

~~~bash
# Provide these variables securely; never echo token values.
# BB_WORKSPACE, BB_REPO, SOURCE_SHA, BB_OAUTH_TOKEN
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/commit/$SOURCE_SHA/reports"
~~~

**Authentication note:** An Atlassian API token using HTTP Basic does not become a Bearer token if placed in the header above. Match the auth scheme to the credential issued. Cloud API documents scope `read:repository:bitbucket` for API tokens/Forge and `repository` for OAuth/Connect when reading reports; repository read permission is also required. Never place secrets in query strings, commits, logs, or PR comments.

### 7.3. Comparing the Same Report ID on A and B

~~~bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/commit/$SHA_A/reports/security-deps"

curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/commit/$SHA_B/reports/security-deps"
~~~

| GET at A | GET at B | Interpretation |
| --- | --- | --- |
| `PASSED` | Report missing | A was scanned; B **lacks evidence of that report**. |
| `PASSED` | `PENDING` | Job B has not finished; do not substitute A. |
| `FAILED` | `PASSED` | B has a report; still verify analyzed SHA and ruleset. |
| Report missing | `PASSED` | B has a report; A may never have been scanned or was cleaned up. |
| `PASSED` | `PASSED` | Both commits have separate reports; inspect what each actually scanned. |

A `404` when GETting a report ID can indicate wrong repo, commit, ID, or a non-existent report; `401`/`403` points to authentication/authorization. Do not label a report `STALE` solely from an HTTP error without investigating.

### 7.4. Do Not Overlook Pagination

The list-reports endpoint returns paginated output with `values` and possibly `next`. Illustrative JSON:

~~~json
{
  "values": [
    {
      "external_id": "security-deps",
      "title": "Dependency scan",
      "reporter": "approved-security-scanner",
      "report_type": "SECURITY",
      "result": "PASSED",
      "updated_on": "2026-12-01T08:01:00+00:00"
    }
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/example/repo/commit/example-sha/reports?page=2"
}
~~~

This is **not a live server response**. Before concluding an ID is absent from the list, follow `next` pages if present. `updated_on` records when the record was modified; it does not prove **which code was actually scanned**.

### 7.5. Checking Annotations on the Right Report and SHA

~~~bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_OAUTH_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/$BB_WORKSPACE/$BB_REPO/commit/$SOURCE_SHA/reports/security-deps/annotations"
~~~

Annotations can include `path`, `line`, `annotation_type`, `severity`, and `summary`. If present in the API yet absent in the diff, check display settings and matching files/lines. Never assume a report is empty solely because no markers show on screen.

## 8. Distinguishing Official Fields from Team-Stored Scan Metadata

Cloud reports include `title`, `details`, `report_type`, `reporter`, `result`, `link`, `data`, `created_on`, and `updated_on`; IDs also appear via URL/`external_id`/`uuid` depending on the API. **There is no mandatory `analyzed_sha` field on every report.**

To tell reviewers what was scanned, integrations can record **team-standardized metadata** inside `details`, `data`, or the CI page referenced by `link`:

~~~json
{
  "title": "Dependency scan",
  "details": "Analyzed source SHA: B_FULL_SHA; mode: source; ruleset: policy-2026-12",
  "report_type": "SECURITY",
  "reporter": "approved-security-scanner",
  "result": "PASSED",
  "link": "https://ci.example.invalid/builds/219",
  "data": [
    { "title": "Scan revision", "type": "TEXT", "value": "B_FULL_SHA" },
    { "title": "Critical findings", "type": "NUMBER", "value": 0 }
  ]
}
~~~

This is an **illustrative payload**, not a record PUT into Bitbucket. `B_FULL_SHA` is merely a placeholder; `Scan revision` is a **custom `data` field**, not a standard API field. `https://ci.example.invalid` is not for live builds.

A decision-grade report must prove:

1. Exact workspace/repository/fork.
2. Report attached to the right commit in the API.
3. Scan actually ran on the **source SHA** or a **fully documented merge-result tree**.
4. Required ruleset, tool version, and timestamp.
5. Final outcome and link to the current build.
6. Not accidentally overwritten by stale callbacks/jobs.
7. Viewers hold proper access to evidence without leaking secrets.

## 9. Bitbucket Pipelines: `BITBUCKET_COMMIT` Differing from the Working Tree Can Be Valid

### 9.1. Variables to Know

Per Atlassian documentation:

| Variable | Meaning | When Available |
| --- | --- | --- |
| `BITBUCKET_COMMIT` | Commit that triggered the build. | All applicable Pipelines. |
| `BITBUCKET_WORKSPACE` | Workspace in build context. | All applicable Pipelines. |
| `BITBUCKET_REPO_SLUG` | Repository slug. | All applicable Pipelines. |
| `BITBUCKET_BUILD_NUMBER` | Build number. | All applicable Pipelines. |
| `BITBUCKET_PIPELINE_UUID` | Pipeline run ID. | All applicable Pipelines. |
| `BITBUCKET_PR_ID` | PR ID. | PR pipelines. |
| `BITBUCKET_PR_DESTINATION_BRANCH` | Destination branch name. | PR pipelines. |
| `BITBUCKET_PR_DESTINATION_COMMIT` | Destination commit in PR pipeline context. | PR pipelines. |
| `BITBUCKET_BRANCH` | Source branch in branch pipelines. | Not always present in every pipeline type. |

Atlassian has marked `BITBUCKET_REPO_OWNER` as deprecated; prefer `BITBUCKET_WORKSPACE` in new scripts.

Source: [Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets).

### 9.2. Simulated Merge Code Tree

For `pipelines: pull-requests:`, Bitbucket Pipelines **merges destination into the working branch before running scripts** to test integration. Consequently:

- `BITBUCKET_COMMIT` is the SHA that triggered the build.
- `git rev-parse HEAD` reflects the **current Git commit/tree inside the job environment**.
- `HEAD` can differ from the trigger commit if the simulated merge created a merge commit.
- `BITBUCKET_PR_DESTINATION_COMMIT` records the associated destination revision.

Therefore, **never enforce a blanket rule** that `test "$(git rev-parse HEAD)" = "$BITBUCKET_COMMIT"` must succeed in every PR pipeline. If the job scans the merge result, the mismatch is **intentional**. Record exact **source SHA, destination SHA, and analyzed worktree/merge result**.

### 9.3. Lab YAML Printing Metadata Only

~~~yaml
pipelines:
  pull-requests:
    "**":
      - step:
          name: Inspect scan revision
          script:
            - echo "Trigger SHA = $BITBUCKET_COMMIT"
            - echo "PR ID = $BITBUCKET_PR_ID"
            - echo "Destination branch = $BITBUCKET_PR_DESTINATION_BRANCH"
            - echo "Destination SHA = $BITBUCKET_PR_DESTINATION_COMMIT"
            - echo "Working HEAD = $(git rev-parse HEAD)"
            - git status --short
~~~

Requires Pipelines enabled and a runner/image with Git. This example **does not create a Code Insights report**, does not deploy, and does not declare a scan passed. Use its output to verify which snapshot the job actually inspects.

### 9.4. Conclusions for Both Scan Modes

| Mode | Evidence to Record | When Must It Re-Run? |
| --- | --- | --- |
| **Source-only** | S, R, A, ruleset, job ID. | Source tip changes or tool/ruleset policy changes. |
| **PR merge-result** | S, D, M/merge tree, report/build, ruleset. | Either source or destination changes, invalidating prior integration proof. |

Attaching a Code Insights report to S while scanning the merge result is not inherently wrong **if the report accurately states it tested the integration of S and D**. If metadata claims "scanned source S" when it actually scanned M, fix the wording and store accurate metadata.

Source: [Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/).

## 10. Preventing Race Conditions and Misattributed CI Reports

### 10.1. Common Race Condition

~~~text
09:00: PR source A -> job 100 scans A.
09:02: Author pushes B -> job 101 scans B.
09:04: Job 101 finishes, report B = PASSED.
09:07: Job 100 finishes late, report A = PASSED.
~~~

**Two separate reports at A and B** can both be historically valid. Bugs happen when:

- Job 100 reads "latest tip B" at publish time and **writes A's result onto commit B**.
- A dashboard picks "most recently finished job" and mistakes job 100 for B's outcome.
- A delayed callback updates **B's build status** using A's scan logs.
- A pipeline rerun on the same SHA shares a report ID, letting a late callback overwrite newer outcomes against policy.

### 10.2. Proper Publishing Workflow

1. **Snapshot inputs** at job creation: source SHA, repo, PR ID, destination SHA if applicable.
2. **Record analyzed tree identity** after checkout/simulated merge before scanning.
3. **Scan and capture artifacts** on that exact data, recording tool version/ruleset and build ID.
4. **Write reports to the exact commit path** under a clearly namespaced tool report ID.
5. **Check the current PR tip before labeling "current"** on dashboards: once A→B happens, report A is historical only.
6. For PR merge-result scans, if destination moved D1→D2, transition the result to needing re-verification.
7. On retries or duplicate webhooks, enforce **idempotency** and block stale callbacks from corrupting reports.
8. `PENDING` must transition to a final verdict from an actual scan; never auto-promote to `PASSED` to clear merge checks.

### 10.3. Freshness-Check Pseudocode

~~~text
input:
  source_sha_at_checkout
  destination_sha_at_checkout
  analyzed_tree_identity
  scan_mode, reporter, report_id, build_id

scan_snapshot()
current_pr = read_pr_from_bitbucket()

if analyzed_tree_identity does not match verified checkout:
    record("INVALID_INPUT")
    do_not_claim_current()
else:
    publish_report_to_appropriate_commit_with_metadata()

if current_pr.source.commit.hash != source_sha_at_checkout:
    record("STALE_FOR_CURRENT_PR")
    schedule_new_scan()
else if scan_mode == "MERGE_RESULT" and
        current_pr.destination.commit.hash != destination_sha_at_checkout:
    record("DESTINATION_OUTDATED")
    schedule_new_integration_test()
else:
    record("CANDIDATE_CURRENT")
    evaluate_review_and_merge_policy()
~~~

This is **custom operational pseudocode and status labels**, not native API schema. Job A may still retain its report on A for auditability, yet **must not be presented as B's current result**.

### 10.4. Webhooks Are Not the Sole Source of Truth

PR update/push webhooks help trigger scans and flag stale results, yet events can arrive late, duplicated, or out of order. Integrations must:

- Authenticate webhook origins; reject forged payloads.
- Deduplicate using `workspace/repo/PR ID/source SHA/build ID`.
- Query the live PR API when making decisions instead of trusting stale webhook payloads.
- Keep tokens, private source code, and sensitive vulnerability details out of public logs.
- Separate CI reporter permissions from production deploy permissions, especially on self-hosted runners.

## 11. When Reports/Annotations Are Missing: Accurate Diagnosis

| Symptom | Possibility | Next Step |
| --- | --- | --- |
| No Reports on PR | Pipe/integration not installed, no report on viewed commit, or missing permissions. | Check Pipelines, GET reports on current SHA, verify account access. |
| Report A exists externally, PR at B shows none | Old report attached to A, PR moved to B. | GET on A and B; trigger scan for B if needed. |
| Report timestamp is brand new, yet analyzed SHA is A | Stale callback or publisher read HEAD at publish time. | Inspect job metadata, distrust report, fix integration. |
| Stuck on `PENDING` indefinitely | Scanner/CI hung, callback failed, or never updated. | Check build ID, logs, timeout, and retry per workflow. |
| Only annotations are missing | Hidden toggle, file/line outside diff, or upload omitted. | View Reports and GET annotations on exact SHA. |
| GET report returns 404 | Wrong repo/commit/report ID, missing report, or unauthorized. | List reports at commit; verify path/permissions. |
| API returns 401/403 | Invalid token/auth method or scope. | Use read-only credential per approved procedure. |
| Fork PR did not run pipeline | Fork PR trigger limits or security policy. | Verify source repo and config; never expose secrets unconditionally to forks. |
| Source CI green, yet integration fails | Destination changed or semantic conflict. | Re-test integration against updated destination. |
| `git rev-parse HEAD` differs from trigger SHA in PR pipeline | Working tree holds simulated merge. | Check scan mode and source/destination SHAs. |
| Build green, yet merge check red | Remaining approvals, tasks, other states, behind branch, or wrong build commit. | Open PR and inspect every individual check. |
| Report `FAILED`, yet Merge button clickable | Reports do not self-enforce; merge checks/plan may be warning-only. | Verify policy, branch restrictions, and CI quality gate. |

**Warning:** Bitbucket Data Center documentation describes display modes and annotation labels that can differ from Cloud; never extrapolate all Cloud UI/API behavior from Data Center docs.

## 12. Relationship Between Code Insights, Build Status, and Merge Checks

| Protection Layer | Question Answered | What It Cannot Replace |
| --- | --- | --- |
| **Code Insights** | What did the scanner observe on the documented commit/tree? | Merge authority, domain review, deployment status. |
| **Commit/build status** | What state did CI post for a specific commit? | Scanner accuracy and security review. |
| **PR/merge checks** | Are approvals, tasks, builds, and other rules met? | Reading code and understanding business logic. |
| **Branch restrictions** | Who can push/merge to protected branches? | Testing and evaluating PR content. |
| **PR pipeline/merge queue** | Did integration against destination pass? | System owner review. |

**Do not treat `Code Insights result=PASSED` as a default merge gate.** To block merges when scans are missing/failing, design an appropriate **quality gate** backed by commit/build statuses and/or Bitbucket-supported custom merge checks, verifying enforcement by plan and repo/project settings.

Immediately before merging:

1. Cross-check current source SHA against report and analyzed SHA.
2. If destination changed, ensure integration tests still apply.
3. Confirm build statuses on the right commit finished successfully.
4. Re-check approvals after new commits and resolve open tasks.
5. Verify merger permissions and target branch; never bypass checks via direct push.
6. If results are missing, record **BLOCKED/NOT RUN**—never mark pass by assumption.

Sources: [Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) and [Commit statuses REST API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commit-statuses/).

## 13. Remediation Workflow for a Report Not Matching the Current Commit

### Step 1 — Do Not Use Stale Results to Justify Merging

If `R ≠ S` or analyzed SHA is unclear, record `BLOCKED: REPORT NOT VERIFIED` on the team checklist. Never delete historical reports or manipulate the source branch merely to make the UI show green.

### Step 2 — Gather Evidence

~~~text
Repository/PR: ...
Source repository/branch/SHA (S): ...
Destination branch/SHA (D): ...
Report ID/result/commit path (R): ...
Analyzed SHA/tree (A): ...
If merge-result scan, M and D at run time: ...
Build ID/link and scanner/ruleset: ...
Report created_on / updated_on: ...
Latest action on source/destination: ...
~~~

### Step 3 — Identify Root Cause

- `R ≠ S`: locate the new report for S; never substitute report R.
- `R = S`, yet A is old code: report is **misattributed**; fix the publisher.
- `R = S`, A is a merge result with an old D: re-run integration if required by policy.
- Report `PENDING`: inspect job state; never manually override the result.
- No report at S: check integration, permissions, triggers, pagination, and HTTP responses.
- Annotations missing in UI: inspect Reports and GET annotations on the exact commit.

### Step 4 — Re-Run the Right Job

Only authorized users or approved jobs may write Code Insights reports. Re-run the scanner on the current source or current merge result; verify job inputs before publishing the report, then return to the PR and inspect build/merge checks. Retain historical reports for auditability and never rewrite branches/tags to hide incidents.

### Step 5 — Prevent Recurrence

Standardize metadata inside the reporter: commit SHA, analyzed tree, destination SHA (when relevant), ruleset, build ID; use a stable report ID namespace and handle asynchronous callbacks by exact revision rather than completion order.

## 14. Practice Exercise: Report A Is Green, Yet PR Has Commit B

**Environment:** Private **lab** repository `training-team/code-insights-lab`, hypothetical PR `#57` from `feature/APP-317-scan` into `main`. Scanner/Code Insights integration must be pre-configured by an instructor or supplied as simulated JSON data.

### Part A — Snapshot A

1. Create a small commit on the lab branch, record full SHA **A**, and open a PR.
2. Run an authorized scanner on A (if integrated) and observe the report.
3. Record report ID, `result`, analyzed SHA, build ID, and destination SHA.
4. GET `/commit/A/reports` to confirm the report matches that commit.

If scanner permissions are unavailable, mark **SIMULATED** when using sample reports; never claim live API calls were made.

### Part B — New Source B

1. Create a new commit **B** on the same branch and push to the lab repo.
2. Refresh the PR and verify the source tip is now B.
3. Reopen report A's link and compare against B's results.
4. If B has no report yet, record **MISSING** or **PENDING** per evidence—never assign `PASSED`.

### Part C — API Verification

Using your issued read-only credential:

~~~text
GET /2.0/repositories/training-team/code-insights-lab/commit/<SHA_A>/reports
GET /2.0/repositories/training-team/code-insights-lab/commit/<SHA_B>/reports
GET /2.0/repositories/training-team/code-insights-lab/commit/<SHA_B>/reports/security-deps
~~~

Query the right repository/commit and check pagination. If UI and API diverge, document permissions, filters, and build links for investigation.

### Part D — Report B and Destination Drift

1. If the lab scanner is permitted, re-scan B, record metadata, and verify the report matches the SHA.
2. Confirm `PASSED` genuinely corresponds to B or the documented merge result.
3. Simulate destination moving from D1 to D2: explain the difference between a **source-current** report and an **integration-outdated** check.
4. Inspect merge checks, reviewers, and tasks; **no merge or deploy is required** to finish the exercise.
5. Propose at least one improvement to the CI publisher for when build B finishes before build A.

### Report Template

~~~text
Workspace/repository/PR: ...
Source and destination: ...
Source SHA A: ...
Current Source SHA B: ...
Destination SHA D1/D2: ...
Report ID/result on A: ...
Report ID/result on B: ...
Analyzed SHA/tree and scan mode: ...
Tool version/ruleset/build ID: ...
Verified via UI/API: PASS / FAIL / NOT RUN
Classification: CURRENT / STALE / MISATTRIBUTED /
                DESTINATION OUTDATED / PENDING / MISSING
Merge checks/review status: ...
Decision and next assignee: ...
Evidence stored at: ...
~~~

### Completion Criteria

| Criterion | Passed When |
| --- | --- |
| **SHA identification** | Distinguishes S/R/A/D rather than relying only on branch names and green icons. |
| **Stale report detection** | Proves report A cannot serve as current evidence for B. |
| **Misattribution** | Recognizes a report on B holding A's scan output is mislabeled data. |
| **PR merge result** | Understands why analyzed tree can differ from source SHA and requires destination SHA. |
| **REST API** | Can GET reports/annotations for the exact commit while handling auth and pagination. |
| **CI and review** | Checks final statuses, approvals, and merge checks; never merges on stale reports. |
| **Security** | Exposes no tokens, security scan logs, or unauthorized write access. |
| **Evidence** | Includes SHAs, job IDs, reporters, and observed outputs; never marks PASS when NOT RUN. |

## 15. Quick Checklist and Takeaways

| Question | PASS When |
| --- | --- |
| Right PR/repo/fork? | Workspace/repo/PR/source/destination are confirmed. |
| What is the current source commit? | Full SHA S is captured at decision time. |
| Which commit does the report attach to? | SHA R appears in endpoint/report evidence. |
| Which code did the scanner actually scan? | SHA/tree A and ruleset/build ID are verified. |
| What was the destination at scan time? | D is recorded if the report ran on a PR merge result. |
| Is the result final? | Valid `PASSED`/`FAILED`, not `PENDING` or missing. |
| Were new commits pushed after the scan? | If yes, re-checked and re-run per policy. |
| Are annotations complete? | Checked Reports/API and display settings, not just diff markers. |
| Do merge checks/reviews pass? | Builds, approvals, tasks, and target permissions verified. |

**Core takeaways:**

- **Code Insights reports bind to commits.** Never assume report `A` applies to a PR now at `B`.
- Even `R = S` is **insufficient** if the scanner inspected different code or used an outdated ruleset.
- A recent `updated_on` and green icon do not replace evidence of the **analyzed SHA/tree**.
- PR Pipelines may scan **merge results**; record **source + destination + working tree** rather than blindly asserting `git HEAD = BITBUCKET_COMMIT`.
- Missing reports/annotations have many causes (permissions, triggers, missing integrations, hidden UI, old reports); **no report ≠ safe**.
- **Merge checks, build statuses, branch restrictions, and reviewers** are distinct layers; a `PASSED` report does not replace all of them.
- In asynchronous CI, write results to the **exact revision**, preventing delayed callbacks or duplicate webhooks from publishing old results as current.

## Official References

- [Atlassian — Code insights (Bitbucket Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/code-insights/)
- [Atlassian Developer — Bitbucket Cloud REST API: Reports and annotations](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-reports/)
- [Atlassian Developer — Bitbucket Cloud REST API: Commit statuses](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commit-statuses/)
- [Atlassian — Variables and secrets in Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets)
- [Atlassian — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Atlassian — Check build status in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/check-build-status-in-a-pull-request/)
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Atlassian Developer — Pullrequests REST API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pullrequests/)
- [Atlassian — Event payloads for Bitbucket Cloud webhooks](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/)
- [Atlassian — Manage pull requests with merge queues](https://support.atlassian.com/bitbucket-cloud/docs/manage-pull-requests-with-merge-queues/)
- [Git — git-rev-parse](https://git-scm.com/docs/git-rev-parse)
- [Git — git-log](https://git-scm.com/docs/git-log)
