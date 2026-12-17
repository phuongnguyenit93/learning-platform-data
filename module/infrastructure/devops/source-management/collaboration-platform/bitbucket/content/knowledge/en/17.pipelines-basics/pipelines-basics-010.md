# Reading Pipeline Status and Linking to Commits or Pull Requests

## Objectives and Context

In the **Pipelines Basics** chapter of the **COLLABORATION_BITBUCKET** module, learners already know how to organize code across Git workspaces/repositories, create branches, open pull requests (PRs), manage permissions, and conduct code reviews. **Bitbucket Pipelines** adds an automated feedback loop: running CI/CD scripts on selected code revisions and displaying outcomes so authors and reviewers can decide next steps.

This lesson **does not focus on writing a new pipeline**; instead, it focuses on **reading results accurately**: which pipeline is running, which commit the results belong to, why a PR has multiple build statuses, when a Failed build requires fixes, and when merge checks genuinely block merging.

After this lesson, you will be able to:

1. Locate a repository's pipeline history and filter by branch, pipeline type, status, and trigger type.
2. Explain the statuses **Pending, In progress, Paused, Successful, Failed, Error, System error, and Stopped**.
3. Open a pipeline run, identify the **step**, failing command logs, commit hash, branch, trigger, and run timestamp.
4. Link a pipeline run to a **specific commit** on the Commits page without mistaking stale results for the latest commit.
5. View **Builds** inside a pull request and distinguish outcomes across multiple builds/integrations.
6. Read the **merge checklist/merge checks** to understand why a PR receives warnings or is blocked from merging.
7. Use the Bitbucket Cloud REST API in **read-only** mode to fetch pipeline runs, steps/logs, and commit statuses.
8. Write concise CI incident reports without exposing tokens, sensitive data, or altering protected branches.

> **Scope:** Guide applies to **Bitbucket Cloud** at https://bitbucket.org; Bitbucket Data Center has separate APIs and UI. Workspace `team-platform`, repository `orders-api`, PR `#42`, branch `feature/retry`, and hashes here are illustrative. Perform read operations only on authorized resources; labs causing failures must use a **sandbox repository**. Never rerun production deployment pipelines without authorization.

## 1. Four Easily Confused Status Layers

A pipeline is more than a green/red badge. Distinguish **Git commit**, **pipeline run**, **step**, and **commit-linked build status**:

| Entity | Common Identifier | Question to Answer |
| --- | --- | --- |
| **Git commit** | Full hash, e.g., `a1b2c3...` | Is this the exact code revision under review? |
| **Pipeline run** | Build number and pipeline UUID | When was this run triggered, and by which branch/PR/trigger? |
| **Step** | Step name, step UUID | Which commands executed and did the step succeed or fail? |
| **Commit build status** | Commit hash + status key + state | On this commit, what result did Bitbucket/external CI publish? |
| **PR merge checklist** | Rules on destination branch | Which approvals, builds, or tasks are still missing to merge? |

Team example:

~~~text
Repository: team-platform/orders-api
PR #42: feature/retry -> main

Commit A: a1b2c3...  "feat: add retry"
  Pipeline #125 — Successful

Commit B: d4e5f6...  "fix: correct retry edge case"  <-- new PR HEAD
  Pipeline #126 — Failed (unit tests)
  Pipeline #127 — In progress (security scan)

Conclusion:
  Green #125 belongs to COMMIT A.
  The PR is currently at COMMIT B; CI for commit B cannot yet be considered passed.
~~~

**Golden rule:** Before interpreting a status, always cross-check **repository + commit hash + pipeline run + trigger**. Looking only at a branch name or the status of one recent pipeline without checking hashes leads to wrong conclusions.

### 1.1. Relationship Diagram

~~~mermaid
flowchart TB
    G["Git: push commit B to feature/retry"] --> P["Bitbucket Pipelines<br/>run #126, target commit B"]
    P --> S1["Step: build"]
    P --> S2["Step: unit test"]
    S1 -->|"Successful"| X["Pipeline result: Failed"]
    S2 -->|"Failed"| X
    X --> C["Build status attached to commit B"]
    C --> R["PR #42 / Builds"]
    R --> M{"Merge checks<br/>on main branch"}
    M -->|"Unmet"| N["Warn or block merge<br/>per config/plan"]
    G --> A["Commits page<br/>shows hash B"]
    A --> R
~~~

A **Successful** pipeline only means the steps executed per configuration met their own checks. It **does not automatically prove** the code is secure, sufficiently reviewed, or deployed to production.

## 2. Reading a Repository's Pipelines List

### 2.1. Navigating to the Right History View

Per Atlassian's **View your pipeline** guide:

1. Log in to Bitbucket Cloud and choose the **right workspace**.
2. Open the repository, e.g., `team-platform/orders-api`.
3. Select **Pipelines** in the repository navigation.
4. Inspect **Pipeline history**: each row represents a run with identifying info and status.
5. Use supported filters: **Branch**, **Pipeline type**, **Status**, and **Trigger type**.
6. Click the target run to open the **Pipeline result view**.

Filtering helps when a repository has many branches and pipelines. If a developer says "CI on `feature/retry` is red", do not blindly open the newest run on `main`. Filter by the exact branch and match timestamps and hashes.

### 2.2. Fields to Record During Investigation

| UI Field | Why Needed? |
| --- | --- |
| Repository / workspace | Avoid opening a fork or similarly named repo by mistake |
| **Build number** | Short reference label for discussion, e.g., `#126` |
| **Pipeline UUID** (via API if needed) | Exact run identifier, useful for automation |
| Branch / tag / PR context | Identifies the ref and purpose of the run |
| Commit hash | Distinguishes current code from modified prior code |
| Pipeline type / trigger | Distinguishes default, branch, PR, custom, or scheduled |
| Start / finish time | Shows which push triggered the run and whether it completed |
| Overall status | Aggregate state of the run |
| Step statuses | Which steps report Failed, Pending, or Paused |
| Run URL | Directs reviewers/DevOps to exact logs instead of screenshots |

**Build number is not commit hash.** One commit can have multiple runs when re-run or matching multiple triggers simultaneously; a build number identifies one execution attempt, not a unique "code revision".

### 2.3. 60-Second Quick Check Routine

~~~text
1. Which repo? → team-platform/orders-api
2. Which branch/PR? → feature/retry, PR #42
3. Current HEAD commit? → d4e5f6...
4. Which runs match that hash? → #126 and #127
5. Have runs finished? → Failed / In progress
6. Which step broke? → unit test
7. What does merge checklist require? → No Failed builds,
   and 1 Successful build on last commit
8. Action? → fix test, push new commit, re-review
~~~

This communicates CI status far more usefully for collaboration than saying "Bitbucket is red".

## 3. Properly Interpreting Pipeline Statuses in the UI

Atlassian lists statuses displayed in **Pipeline result view**:

| UI Status | Meaning | Appropriate Response |
| --- | --- | --- |
| **Pending** | Bitbucket is preparing environment / waiting to start | Check queue, runners, or quotas if prolonged |
| **In progress** | Pipeline is executing | Monitor steps; do not mark passed yet |
| **Paused** | Pipeline paused, e.g., waiting at manual step or deployment concurrency | Check waiting condition; never resume production deployment without authorization |
| **Successful** | Executed tasks reported completion cleanly per UI | Verify hash and scope of steps that actually ran |
| **Failed** | At least one step failed | Open step/logs and find the first failing command |
| **Error** | Configuration/pipeline problem, e.g., invalid YAML | Inspect config, image, or trigger error message |
| **System error** | Bitbucket service/infrastructure error | Check service health, then handle/rerun controllably |
| **Stopped** | Run halted manually or by system event | Do not treat as tests passed; determine who/why stopped |

### 3.1. Do Not Equate Failed and Error

- **Failed:** a step ran, yet a `script` command, test, or execution condition failed; logs typically reveal the cause.
- **Error:** configuration error that can occur **before any step runs**, such as invalid `bitbucket-pipelines.yml`.
- **System error:** root cause may lie in Bitbucket or underlying infrastructure; do not arbitrarily edit source code when code is not at fault.
- **Stopped:** no evidence tests completed; stopped does not equal pass.

For example, `test -s README.md` failing because README is empty is a test/logic failure. Missing `script` or bad YAML indentation rejected by the parser may be a configuration Error. The two problems require different fixes.

### 3.2. Paused and Manual Steps

A pipeline with a deployment or manual step can pause waiting for human action. UI **Paused** does not mean "CI is done and cleared to deploy". Even if prior automatic steps are green, continuing the remainder can trigger deployments or consume resources.

Never click **Continue/Resume** merely to clear a waiting icon on a production repository. Check the step name, deployment environment, authorized operators, and approval workflow.

### 3.3. API Statuses Are Not One-to-One UI Labels

When querying the **Pipelines REST API**, distinguish **UI** labels from **`state`/`result`** data fields. Per Atlassian support documentation (updated 2025-09-26):

| UI | Pipeline API: state / result (Interpretation) |
| --- | --- |
| Pending | pending / null |
| In progress | in_progress / null |
| Paused | in_progress / null in certain scenarios |
| Successful | completed / successful |
| Successful (waiting at manual step) | may be in_progress / null |
| Failed | completed / failed |
| Error | completed / failed |
| System error | completed / failed |
| Stopped | completed / stopped |

Values in the table are **semantic meanings**; actual JSON responses use objects and fields like `state.name`, `state.result.name`, potentially uppercase or with subtypes. Never build a dashboard comparing only `"Successful"` against `state.name`. Inspect both result and available metadata, and recognize when UI labels map to shared API states.

## 4. Opening Runs, Inspecting Steps, and Reading Logs

### 4.1. Navigating from History to the Failing Command

1. In **Pipelines history**, select the run matching the branch/commit.
2. In **Pipeline result view**, inspect overall status.
3. Scan individual **steps** to find which is Failed, Error, Paused, or waiting.
4. Click the step name. **Log view** opens on the right with that step's logs.
5. Expand command groups to inspect stdout/stderr.
6. Find **the first command reporting an error / non-zero exit code**, not just the final lines.
7. If Tests tabs, artifacts, or service logs exist, inspect those areas per configuration.
8. Copy the run/step link, commit hash, and error excerpt **stripped of sensitive data** to share with the author.

Atlassian notes the log view may default to showing the last executed step's logs; **select the exact step** to inspect errors from earlier steps.

### 4.2. Simple Two-Step Example

Suppose a sandbox repository has YAML:

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Check files
        script:
          - echo "Build commit $BITBUCKET_COMMIT"
          - test -s README.md

    - step:
        name: Verify example
        script:
          - echo "Verifying demo file"
          - test -f docs/demo.md
~~~

Illustrative output:

~~~text
Pipeline #126 — Failed — commit d4e5f6...
  Step 1: Check files — Successful
    + test -s README.md
  Step 2: Verify example — Failed
    + test -f docs/demo.md
    Command exited with status 1
~~~

Reasonable conclusion: Step 1 passed; Step 2 failed because `docs/demo.md` is missing in the checked-out commit (or wrong path). Never conclude "pipeline failed due to Docker" when logs show `test -f` exited with status 1.

### 4.3. Easily Overlooked Details in Logs

- **Working paths:** was the file committed to the right branch/commit? Existing on a laptop does not mean pushed.
- **Docker image/runtime:** are `node`, `python`, or system utilities installed in the image?
- **Dependencies:** package download, cache, registry, proxy, or lockfile errors differ from unit test failures.
- **Timing:** timeouts/queuing differ from command execution errors.
- **Artifacts/services:** if a later step needs artifacts from an earlier step, were they declared properly?
- **Runners:** when using self-hosted runners, verify labels, online status, and infrastructure before blaming source code.
- **Secrets:** auth errors may stem from secured variable permissions/scopes; **never print variable values to logs to test them**.

A multi-step pipeline may finish several steps before failing. **Overall evaluation must reflect the full run**, not a single green step.

## 5. Linking a Pipeline to a Specific Commit

### 5.1. Reading Commit Hashes from the Right Source

A commit hash identifies Git content/history, not a build sequence number. In a local clone:

~~~bash
git status
git branch --show-current
git rev-parse HEAD
git log --oneline -5
~~~

`git rev-parse HEAD` shows **local HEAD**; it does not prove the branch was pushed to Bitbucket. Verify the commit was pushed and cross-check in Bitbucket:

1. Open **Repository → Commits**.
2. Select the commit under inspection.
3. Read the full hash and commit link.
4. From the commit/build status or Pipelines page, open the matching run.
5. Compare the run's hash against the actual commit hash; if they differ, never cite that run as evidence for this commit.

You can run `git fetch origin` to update remote-tracking branches before comparing locally, though that is a local clone step; **not needed solely to inspect the UI**.

### 5.2. Why Can One Commit Have Multiple Pipelines?

The same commit can be executed by:

- `pipelines.default` on branch push.
- `pipelines.branches` when matching a branch rule.
- `pipelines.pull-requests` when a PR is created/updated.
- `custom` triggered manually or on schedule.
- Newer conditional triggers if configured in the repository.
- **Rerun entire pipeline**, creating a new run for the same commit.
- External CI systems like Jenkins/Bamboo/GitHub Actions posting commit statuses.

Thus, a green icon on one run does not represent every run/status for that commit. Check **all relevant results** and which builds policy requires.

### 5.3. One Branch with Multiple Commits and Historical Runs

Example:

~~~text
feature/retry:

A -- B -- C -- D  (HEAD)
     |    |    |
   #120  #121  #122
   pass  pass   fail

Current branch state is evaluated at commit D.
Green pipeline #121 on C cannot substitute for D's result.
~~~

If a developer fixes the bug and pushes commit E, wait for E's run and re-evaluate. **Never treat a successful rerun of D's pipeline as evidence for E** when source code changed between the two commits.

### 5.4. PR Pipelines Include Destination Branch Context

Per Atlassian, `pipelines.pull-requests` attempts to **merge the destination branch into the working branch** before running checks; if merging fails, the pipeline may halt. Consequently:

- PR builds test how source changes interact with destination code.
- Outcomes can differ from branch/default pipelines even for the identical source commit.
- Always check **pipeline type/trigger** and PR source/destination; never inspect a hash while ignoring execution context.
- PRs from **forked repositories** do not trigger PR pipelines under the traditional PR trigger mechanism described in Atlassian docs; never assume fork PRs always produce builds.

When writing reports, record source commit hash, branch/ref, destination branch (for PRs), pipeline UUID, and run timestamp.

## 6. Reading Build Status Directly Inside a Pull Request

### 6.1. Opening a PR and Checking Builds

Per **Check build status in a pull request** documentation:

1. Open repository → **Pull requests** → select the PR (e.g., `#42`).
2. Confirm **source branch** and **destination branch**.
3. Open the **Commits** tab; the **Builds** column shows build statuses for **each commit** in the PR.
4. Check the **Builds panel** in the right sidebar to view results and links to live builds.
5. Click a build/link of interest to open Pipelines or external CI.
6. Verify **the latest commit's hash** and all related build statuses before evaluating mergeability.

On older PR layouts, the latest commit's build status may appear under **Overview**; newer UIs feature the Builds panel and Commits Builds column. Regardless of UI placement, the hash-verification method stays identical.

### 6.2. How Bitbucket Aggregates Multiple Build Statuses

Atlassian describes PR display scenarios:

| Build Data on a Commit | Interpretation |
| --- | --- |
| All relevant builds succeeded | Aggregate status indicates passing |
| No builds failed, at least one in progress | Incomplete; do not consider fully passed |
| At least one build failed | Displays failure/warning per aggregation |
| No build status | **No CI evidence**; distinct from Successful |

Note that one commit can receive results from both **Bitbucket Pipelines** and **external integrated CI tools**. Each build status can carry its own name/link and represent a different check scope.

### 6.3. Example PR with Multiple Commits and Three Statuses

~~~text
PR #42 — feature/retry -> main

Latest commit: d4e5f6...

Builds for d4e5f6:
  unit-tests           SUCCESSFUL
  integration-tests    FAILED
  security-scan        INPROGRESS

Merge checklist:
  At least 2 successful builds: unmet
  No failed builds on last commit: unmet
  No in-progress builds on last commit: unmet if required by policy
~~~

Even though `unit-tests` is green, **red integration-tests** and unfinished `security-scan` mean this commit cannot be called "all CI passed".

### 6.4. After the Author Pushes a New Commit

Suppose the author fixes tests and pushes `e7f8a9...`:

1. It is still PR `#42`, yet the **source branch HEAD has changed**.
2. Older build statuses remain visible in historical commits.
3. New runs must execute for `e7f8a9...` if triggers match.
4. Reviewers inspect the new diff/commits and build results for the **current HEAD**.
5. If merge checks require statuses on the **last commit**, passing on `d4e5f6...` does not compensate for `e7f8a9...` lacking a build.

**Risky scenario:** The author says "The PR already had a green pipeline yesterday." Reviewers must ask **green for which commit, which pipeline, and are any other builds red on the latest commit?**

## 7. Build Status Does Not Equal Pipeline Run

### 7.1. Two Related Yet Distinct Entities

- **Pipeline run:** an execution orchestrated by Bitbucket Pipelines, having a UUID/build number, steps, logs, and overall state.
- **Commit status:** metadata attached to a commit, carrying `key`, `name`, `state`, `url`, and sometimes `refname`; published either by Pipelines or **external CI**.

Use commit status to show CI outcomes right on Commits/PRs; use pipeline runs to investigate **execution details**. If external CI merely posts a status, clicking the status link opens **that CI system**, not Bitbucket Pipelines.

### 7.2. Commit Status States

In the **Commit statuses** REST API, `state` takes values such as:

- `SUCCESSFUL`: that build succeeded.
- `FAILED`: that build failed.
- `INPROGRESS`: build not yet finished.
- `STOPPED`: build was stopped.

Do not confuse this `state` field with **Pipeline run's** `state.name` and `state.result.name`; the two resources have different schemas.

### 7.3. Status Keys and Merge Checks

External CI updates status via a stable **status key**. If CI emits **multiple distinct keys** on the same commit, an older FAILED status and a newer SUCCESSFUL status can coexist. Merge checks evaluate relevant statuses on the **last commit**, not simply "look only at the newest timestamp".

Per Atlassian, when an external job needs to update results for the same job/commit, it must reuse the **exact same status key** to update/overwrite the existing status via authorized APIs. That workflow belongs to CI integration admins, **not** something learners should do to "turn a PR green". Never forge SUCCESSFUL statuses to bypass merge checks.

## 8. Pipeline Triggers and Differences in Check Scope

### 8.1. Basic Triggers

| Definition Type | Typical Trigger Event | Questions When Inspecting Status |
| --- | --- | --- |
| `default` | Push to branch not matching dedicated `branches` rule | Build of which branch/commit? |
| `branches` | Push to branch matching name/glob | Is it `main`, `develop`, or a feature branch? |
| `pull-requests` | PR created/updated matching source branch | What are source/destination; does PR build differ from branch build? |
| `tags` | Matching tag push | Which commit does that tag point to? |
| `custom` | Manual or scheduled run | Who ran it, with which parameters, and any deployment impact? |
| Conditional `triggers` | Event/condition triggers, can launch multiple pipelines in parallel | Did multiple distinct runs spawn from the same event? |

### 8.2. YAML Example Explaining Two Runs

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Branch checks
        script:
          - echo "Branch build for $BITBUCKET_COMMIT"
          - test -s README.md

  pull-requests:
    '**':
      - step:
          name: PR checks
          script:
            - echo "PR check for $BITBUCKET_COMMIT"
            - test -s README.md
~~~

A push to `feature/retry` on an open PR can produce both a **branch/default run** and a **PR run**. Both may pass, one may pass while the other fails, or one may still be running. Do not assume this is a duplicate bug by default; they can test **different contexts**.

**Note:** Traditional PR triggers match the **source branch**; they do not match destination names by default. Bitbucket also supports advanced conditional `triggers`, so when seeing unexpected multiple runs, read the actual config rather than just `default`/`pull-requests`.

### 8.3. What Does Missing Build Mean?

When no run or status appears, investigate:

- Is Pipelines enabled on the repository?
- Does `bitbucket-pipelines.yml` exist at the root **of the relevant revision**?
- Does a trigger match the branch/tag/PR?
- Does the commit message contain `[skip ci]` or `[ci skip]`?
- Are fork PR rules, workspace quotas, runner labels, or limits affecting it?
- Does the current account have permission to view private runs?
- Does the build belong to an **external CI system** rather than Bitbucket Pipelines?

**No build is different from a Successful build.** If a merge check requires at least one successful build on the last commit, missing builds leave the checklist unsatisfied.

## 9. Rerunning Pipelines Without Corrupting Evidence

### 9.1. Rerun Failed Steps vs. Rerun Entire Pipeline

In **Pipeline result view**, the **Rerun** button may offer:

| Action | Behavior per Atlassian Docs | Reporting Note |
| --- | --- | --- |
| **Rerun failed steps** | Re-runs failed steps and appends logs **inside the existing pipeline** | Use the **Runs dropdown** to inspect each step retry attempt |
| **Rerun entire pipeline** | Starts a **new pipeline run** with separate logs | Distinguish the new run's UUID/build number from the old run |
| **Push fix commit and run CI** | Creates a new commit hash and triggers new runs | Proper evidence when source code actually changed |

Step artifacts may only be retained for roughly **14 days** per Atlassian; rerunning steps requiring artifacts from older runs can be constrained by retention.

### 9.2. When Is Rerunning Reasonable?

**Consider rerunning** when:

- Temporary network/registry glitch, not source code.
- Runner interrupted while repo remained unchanged.
- Platform reported System error and the service recovered.
- A flaky job has already been triaged under the team's test policy.

**Do not treat reruns as bug fixes** when:

- Unit tests consistently fail due to broken code.
- `test` references missing files.
- YAML config is invalid.
- Tokens lost permissions or secrets were revoked.
- Source code changes are needed to satisfy review feedback.

If code changes, create a new commit and evaluate **the new commit's run**, not merely rerunning the old commit.

### 9.3. Never Rerun Production Deployments Carelessly

Pipelines can include deployment steps, database migrations, release creation, or webhooks. Rerunning an entire pipeline can **re-execute external side effects**. Before clicking Rerun, check config, deployment environments, manual approvals, idempotency, and your permissions. This lesson only practices rerunning **non-deploying CI** on a sandbox.

## 10. Pipeline Status and Merge Checks on Pull Requests

### 10.1. Merge Checks Are a Separate Policy

Bitbucket Cloud can display a **Merge checklist** for the destination branch. Common CI-related conditions:

- **Minimum number of successful builds for the last commit**.
- **No failed builds on the last commit**.
- **No in-progress builds on the last commit**, if required by the check set in use.
- Number of reviewer approvals.
- Zero unresolved tasks.
- Restrictions on who can merge, branch permissions, or custom merge checks.

Pipelines supplies data to the checklist, yet **merge check configuration is a separate control**. A green pipeline never replaces approvals, tasks, or merge permissions.

### 10.2. Warnings vs. Blocking Merges

Per Atlassian:

- Recommended merge checks may display warnings when unmet.
- **Bitbucket Cloud Premium** provides the ability to **enforce** merge checks, including **Prevent a merge with unresolved merge checks**.
- Without enforcement enabled, the UI may warn while authorized users can still merge.

Therefore, ask: **does the repository enforce checks or only warn?** Never assert "the PR cannot be merged" from a red build icon alone without knowing current policy and plan.

### 10.3. Pre-Merge Verification Steps

1. Open PR; confirm source/destination.
2. Identify the **last commit** on the source branch.
3. Open **Builds** to inspect all statuses on the last commit.
4. Confirm no pipeline/CI is still Pending/In progress/Paused.
5. Read the destination branch's **Merge checklist**.
6. Confirm sufficient approvals, zero unresolved tasks, and matching branch permissions.
7. Escalate to an authorized reviewer/maintainer if needed; learners must never alter merge settings to "slip through the gate".

### 10.4. Example Decision Table

| PR Data | Assessment |
| --- | --- |
| Commit C has Successful run; PR HEAD moved to D with no build | **Insufficient evidence** for D |
| Commit D has unit-tests Successful, security-scan Failed | **Fails** no-failed-builds requirement |
| Commit D has build In progress | **Wait for completion** if policy forbids in-progress builds |
| Commit D has Successful builds yet insufficient approvals | **Fails review** |
| Commit D passes CI, approvals/tasks complete, enforced merge checks met | Authorized user **may proceed with merge** per policy |
| No builds visible yet config requires 1 Successful | **Do not treat as pass**; check triggers/permissions/visibility |

## 11. Reading Status via the Bitbucket Cloud REST API

This section is for readers building CI inventory dashboards; the initial hands-on lab can use the UI alone. Examples send **GET requests only**, never triggering, stopping, or modifying any pipeline or commit status.

### 11.1. Common Read Endpoints

All URLs are prefixed with `https://api.bitbucket.org/2.0`.

| Data to Read | Endpoint |
| --- | --- |
| List runs in repository | `GET /repositories/{workspace}/{repo_slug}/pipelines` |
| Details of one run | `GET /repositories/{workspace}/{repo_slug}/pipelines/{pipeline_uuid}` |
| List steps of a run | `GET /repositories/{workspace}/{repo_slug}/pipelines/{pipeline_uuid}/steps` |
| Details of one step | `GET /repositories/{workspace}/{repo_slug}/pipelines/{pipeline_uuid}/steps/{step_uuid}` |
| Logs of one step | `GET /repositories/{workspace}/{repo_slug}/pipelines/{pipeline_uuid}/steps/{step_uuid}/log` |
| Build statuses for a commit | `GET /repositories/{workspace}/{repo_slug}/commit/{commit}/statuses` |
| One build status by key | `GET /repositories/{workspace}/{repo_slug}/commit/{commit}/statuses/build/{key}` |

**Note:** The `pipelines` and `commit statuses` APIs return **two distinct object types**. `/pipelines` lists runs orchestrated by Bitbucket Pipelines; `/commit/{commit}/statuses` can contain results from external CI.

### 11.2. Read-Only Scopes

| Access Method | Pipeline Runs/Steps/Logs | Commit Statuses |
| --- | --- | --- |
| **Atlassian API token with scopes** | `read:pipeline:bitbucket` | `read:repository:bitbucket` |
| **OAuth 2.0 / Connect app** | `pipeline` | `repository` |

Beyond scopes, the calling identity must hold read access to private resources. Never grant `write:pipeline:bitbucket` or Admin privileges for read-only CI observation. Never put tokens in YAML files, source code, commit messages, or request URLs.

### 11.3. cURL Example Listing Runs

In Bash or Git Bash, prompt securely for the token into a session variable:

~~~bash
read -r -s -p "Scoped API token: " BB_TOKEN
printf '\n'
export BB_TOKEN

curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/pipelines"
~~~

The response below **illustrates structure only**; exact `state` formats depend on version and specific status:

~~~json
{
  "values": [
    {
      "uuid": "{12345678-1234-1234-1234-123456789abc}",
      "build_number": 126,
      "target": {
        "type": "pipeline_ref_target",
        "ref_type": "branch",
        "ref_name": "feature/retry",
        "commit": {"hash": "d4e5f6aabbcc"}
      },
      "state": {
        "name": "COMPLETED",
        "result": {"name": "FAILED"}
      },
      "created_on": "2026-12-10T07:00:00+00:00"
    }
  ],
  "next": "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/pipelines?page=2"
}
~~~

Fields to understand:

- `uuid`: pipeline run ID, used to query steps/logs.
- `build_number`: sequential build number in repository.
- `target.ref_name`: branch/tag when the target type includes this field.
- `target.commit.hash`: commit associated with the run.
- `state.name` and `state.result.name`: execution state and result.
- `created_on`, `completed_on`: timestamps when available.
- `next`: next page URL for the list.

`target` fields vary by pipeline type (branch, tag, PR, or custom), so code must handle optional fields. `next` is absent on the final page.

### 11.4. Filtering Runs by Commit Hash

The Pipelines API supports the dedicated filter parameter `target.commit.hash`, distinct from the `q` query syntax of many other endpoints. Example:

~~~bash
curl --fail --silent --show-error --get \
  --header "Authorization: Bearer $BB_TOKEN" \
  --data-urlencode "target.commit.hash=d4e5f6aabbcc" \
  "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/pipelines"
~~~

Filters can combine with `target.ref_name`, `status`, or `trigger_type` per endpoint docs. When filtering, inspect **the full returned list and pagination** rather than assuming a commit has only one run.

### 11.5. Reading Steps and Logs of a Run

Suppose the returned run UUID is `{12345678-1234-1234-1234-123456789abc}`; use the exact value returned by the API:

~~~http
GET /2.0/repositories/team-platform/orders-api/pipelines/{12345678-1234-1234-1234-123456789abc}/steps
Authorization: Bearer <SCOPED_API_TOKEN>
Accept: application/json
~~~

Each step has its own `uuid`. After picking `step_uuid`, read:

~~~http
GET /2.0/repositories/team-platform/orders-api/pipelines/{pipeline_uuid}/steps/{step_uuid}/log
Authorization: Bearer <SCOPED_API_TOKEN>
~~~

The log endpoint returns plain text/log file content, **not necessarily JSON**. Documentation also includes container/service log endpoints via `logs/{log_uuid}` supporting HTTP Range requests for large log files. Never paste raw logs containing sensitive data into public issues.

### 11.6. Reading Build Statuses of a Commit

~~~bash
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/team-platform/orders-api/commit/d4e5f6aabbcc/statuses"
~~~

Illustrative JSON:

~~~json
{
  "values": [
    {
      "key": "unit-tests",
      "name": "Unit tests",
      "state": "SUCCESSFUL",
      "refname": "feature/retry",
      "url": "https://ci.example.invalid/build/301"
    },
    {
      "key": "security-scan",
      "name": "Security scan",
      "state": "FAILED",
      "refname": "feature/retry",
      "url": "https://ci.example.invalid/build/302"
    }
  ]
}
~~~

For accurate analysis, inspect **`key`, `state`, `refname`, `url`** and record the commit identity. This endpoint is paginated. `url` may point to external CI; never automatically forward Bitbucket tokens to third-party domains.

### 11.7. Paginating Safely

Collection endpoints return `values` and optionally `next`. For automated reporting:

1. Request the first page.
2. Process `values`.
3. While `next` exists, request the next page using the exact server-provided URL.
4. Stop when `next` is absent.
5. Validate the URL host so Authorization headers are never sent to unexpected domains.
6. Enforce timeouts, page limits, and HTTP 429/5xx retry backoff.

In repositories with many runs, **reading only page one** easily misses historical runs when investigating.

## 12. Handling Common Scenarios

| Symptom | What to Check | Action |
| --- | --- | --- |
| PR shows green badge yet reviewer says CI incomplete | Which commit the badge belongs to, other statuses | Open Commits/Builds, inspect last commit and merge checklist |
| Branch pushed yet Pipelines shows no run | Pipelines enabled, YAML on commit, matching trigger | Check `bitbucket-pipelines.yml`, branch, and `[skip ci]` |
| One commit has two pipeline runs | Default/branch + PR, custom, rerun, or conditional triggers | Inspect type/trigger of each run; do not merge carelessly |
| Pipeline Failed yet bottom log shows no error | Failure in an earlier step, service, or test report | Select exact failed step and open command logs |
| Pipeline Error immediately on start | Invalid YAML/schema/image/config | Fix configuration error instead of editing app code |
| Pipeline System error | Service or runner outage | Check service status; retry controllably |
| Pipeline Paused | Manual step/deployment or concurrency | Contact owner; never resume production unapproved |
| Old run green yet new HEAD lacks build | Source branch got a new commit | Wait for or investigate the new HEAD's run |
| Rerun failed steps keeps same run UUID | Step rerun appends logs inside existing run | Use Runs dropdown to inspect individual attempts |
| Rerun entire pipeline creates new build number | Starts a new pipeline run | Match UUID and commit hash |
| External CI green yet missing in Bitbucket | CI did not post commit status or used wrong commit/refname | Check notifier config and status API |
| Commit has both FAILED and SUCCESSFUL statuses | Multiple distinct keys; cannot blindly take newest | Read all statuses and merge check policy |
| Merge unblocked even when CI is red | Merge checks warn-only, unenforced, or plan unsupported | Ask admin and verify Premium/check settings |
| API 401/403 | Missing/invalid token, insufficient resource permissions | Verify read scopes + repository access |
| API 404 | Wrong workspace/repo/UUID or private resource | Verify path and viewing permissions |
| API 429 | Rate limit | Back off per Retry-After and lower polling rate |

### 12.1. Debug Decision Tree

~~~text
Does a pipeline run exist for the target commit?
├── No
│   ├── Pipelines enabled + YAML on exact revision?
│   ├── Matching trigger + no skip CI?
│   └── External CI or lacking view permissions?
└── Yes
    ├── Incomplete (Pending / In progress / Paused)
    │   └── Check queue, runner, manual step, deployment
    └── Completed
        ├── Successful
        │   └── Check commit hash, other builds, and PR checklist
        ├── Failed
        │   └── Open failed step + command log
        ├── Error / System error
        │   └── Distinguish config vs. system failure
        └── Stopped
            └── Find stop reason; do not count as pass
~~~

## 13. Practice Lab A — Comparing Two Commits and Two Runs

**Use a sandbox repository only**; never modify production or protected branches.

### 13.1. Preparation

- Sandbox repository `ci-sandbox` with Pipelines enabled.
- Test branch `feature/status-lab` with Write permission.
- Non-empty `README.md`.
- Learner account able to view Pipelines, Commits, and pull requests; reviewer sandbox account if practicing Part B.

Simple sample config (usable if sandbox lacks an active pipeline):

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Validate README
        script:
          - echo "Commit: $BITBUCKET_COMMIT"
          - test -s README.md
~~~

### 13.2. Run 1 — Successful

1. Create/switch to the test branch.
2. Commit YAML at root and non-empty README.
3. Push the branch to trigger `default`.
4. Open **Pipelines** and filter by branch `feature/status-lab`.
5. Record build number, commit hash, status, and run URL.
6. Open logs and confirm `test -s README.md` passed.

### 13.3. Run 2 — Failed on a New Commit

1. On the **sandbox branch**, change the command to `test -s MISSING_FILE.md`.
2. Commit with message `ci: demonstrate failed step` and push.
3. Open the new run; note the commit hash **differs** from Run 1.
4. Verify **Failed** status and logs pinpointing the failing command.
5. Open **Commits** and match hashes across both runs.
6. Explain why Run 1's Successful result **does not prove** Run 2's commit passes.

### 13.4. Run 3 — Restore and Verify

1. Revert YAML back to `test -s README.md`.
2. Commit `ci: restore validation` and push.
3. Wait for the new commit's run.
4. Confirm the new run is **Successful**.
5. Record three `commit hash → run/build number → status` entries in the table.

| Milestone | Commit (Illustrative) | Build | Status |
| --- | --- | --- | --- |
| Before failure | `a1b2c3...` | `#210` | Successful |
| Intentional failure | `d4e5f6...` | `#211` | Failed |
| Restored | `e7f8a9...` | `#212` | Successful |

**Pass criteria:** You explain why these three runs **target different commits**, locate the failing command in logs, and never conflate red/green statuses across different hashes.

## 14. Practice Lab B — Inspecting Builds in a Pull Request

Practice on a sandbox where you can create PRs:

1. Create a PR from `feature/status-lab` into the chosen sandbox branch.
2. Open **Commits** and record the current HEAD commit.
3. Open the **Builds panel** in the right sidebar; inspect HEAD's status.
4. Click a build link to jump back to the exact pipeline run.
5. If the repository defines `pull-requests`, observe whether an extra PR run appeared.
6. Explain the difference between a branch build and a PR build when both appear.
7. Open **Merge checklist**, read requirements without **changing settings**.
8. If reviewer access exists, let a reviewer inspect the diff; never merge solely because a pipeline ran.
9. Record the PR link, hash, build statuses, and missing approvals/tasks per policy.
10. When finished, close/decline the sandbox PR per team guidelines if merging is unnecessary.

### Short Review Report Template

~~~text
Repository: team-platform/ci-sandbox
PR: #18 feature/status-lab -> main
Current source HEAD: e7f8a9...
Pipelines:
  #212 | branch/default | e7f8a9... | Successful
  #213 | pull-request  | e7f8a9... | Successful (if present)
Other commit statuses: none observed
Merge checklist: approvals / tasks to verify per settings
Result: CI on HEAD passed declared steps,
        does not itself imply merge permission or readiness.
~~~

## 15. Practice Lab C — Read-Only API Inspection (Optional)

Run only when issued an API token with **read scope** and sandbox read access. Never generate live tokens if you lack credential management permissions.

1. Call `GET /pipelines` on the sandbox repository.
2. Locate a run by `build_number` or `target.commit.hash`.
3. Record `uuid` and read `GET /pipelines/{uuid}/steps`.
4. Pick a step and read `GET /steps/{step_uuid}/log`.
5. Call `GET /commit/{hash}/statuses` with the exact recorded commit.
6. Compare pipeline run status against commit status and UI data.
7. Follow `next` if paginated.
8. Revoke or clear the token from your environment per procedure upon finishing.

**Never send POST/PUT** to fake a green commit status or trigger production pipelines. When verifying via API, read only needed metadata and logs.

## 16. Self-Check Questions

1. Why cannot a build number substitute for a commit hash?
2. In a three-step pipeline with two Successful steps and one Failed step, what is the overall status?
3. What is the difference between **Failed**, **Error**, and **System error**?
4. Does a Paused pipeline always mean all steps finished?
5. On a PR, where do you inspect build statuses for **individual commits**?
6. When a PR gets a new commit, does an older commit's Successful pipeline still satisfy the last commit?
7. Why can a branch/default pipeline and a PR pipeline both run for one push?
8. How does a PR pipeline's context differ from a branch build?
9. How do rerunning failed steps and rerunning the entire pipeline differ in runs/logs?
10. Are commit build statuses and pipeline runs the same API resource?
11. If one commit has both FAILED and SUCCESSFUL statuses under two different keys, why must FAILED not be ignored?
12. When do merge checks warn without blocking merges?
13. If CI never ran, can that count as "pass" since there is no Failed status?
14. In the REST API, which endpoint lists pipeline runs and which lists statuses for a commit?
15. Why include repository, commit hash, run UUID, and timestamp when filing incident reports?

### Key Answer Hints

- Q1: Build number identifies a run; hash identifies a commit. One commit can have multiple runs.
- Q2: Failed if any required step failed.
- Q3: Failed usually stems from step/script; Error from config/pipeline; System error from infrastructure/service.
- Q5: PR → Commits → Builds, or Builds panel.
- Q6: No; must check builds on the last commit.
- Q9: Rerunning failed steps updates the existing run/logs; rerunning entire pipeline creates a new run/logs.
- Q10: No; they have distinct endpoints and schemas.
- Q12: When enforcement is disabled/unavailable; check Premium and settings.
- Q13: No; absence of build data differs from a successful build.

## 17. Checklist Before Reporting "CI Passed"

- [ ] Selected the right workspace, repository, and PR.
- [ ] Recorded the **full commit hash** of the target branch/PR HEAD.
- [ ] Confirmed run(s) actually belong to that hash.
- [ ] Distinguished branch, PR, tag, custom, and conditional triggers.
- [ ] Confirmed **completed** state, never mistaking Pending/In progress/Paused for pass.
- [ ] Checked each necessary step; know how to open the failing step's logs.
- [ ] Inspected other build statuses on the same commit if the PR integrates multiple CI tools.
- [ ] Checked the **Builds panel/Commits → Builds** on the PR.
- [ ] Checked the destination branch's merge checklist, approvals, and unresolved tasks.
- [ ] Understood warnings vs. **enforced merge checks** are distinct.
- [ ] When rerunning, noted step rerun vs. full pipeline rerun, run UUID, and matching commit.
- [ ] When source changed commits, required fresh CI evidence on the last commit.
- [ ] When reporting errors, kept tokens, secrets, customer data, and sensitive logs out of public channels.
- [ ] Never clicked Resume/Rerun on deployments or altered branch restrictions solely to turn status green.

## Official References

- [Atlassian Support — View your pipeline](https://support.atlassian.com/bitbucket-cloud/docs/view-your-pipeline/): Pipeline history filters, UI statuses, viewing steps/logs, and reruns.
- [Atlassian Support — Check build status in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/check-build-status-in-a-pull-request/): Builds in PRs, per-commit statuses, and Premium conditions.
- [Atlassian Support — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/): default, branches, pull-requests, custom, tags, conditional triggers, and PR builds.
- [Atlassian Support — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): minimum successful builds on last commit, approvals, tasks, and enforcement.
- [Atlassian Support — Differences between Bitbucket pipelines status from UI and API results](https://support.atlassian.com/bitbucket-cloud/kb/differences-between-bitbucket-pipelines-status-from-ui-and-api-results/): mapping table between UI statuses and API state/result.
- [Atlassian Support — Merge check fails when commit build statuses are created via API](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-pull-request-merge-check-functionality-doesnt-work-for-commit-build-status-updated-through-api/): commit status keys and why another Failed status can still block merge.
- [Atlassian Developer — Bitbucket Cloud REST API: Pipelines](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pipelines/): GET pipeline runs, steps, and logs; `read:pipeline:bitbucket` scope.
- [Atlassian Developer — Bitbucket Cloud REST API: Commit statuses](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commit-statuses/): reading commit build statuses, status key, state, and refname.
- [Atlassian Support — Scheduled and manually triggered pipelines](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-triggers/): running manually by branch/commit, custom pipelines.

> **Remember:** Reading CI accurately means answering **"which pipeline run, on which commit, in which branch/PR context, what are all build statuses on the last commit, and what does the merge checklist require?"**. Only once those questions are clear should you state "CI passed"; a green result never replaces code review, permissions, or release policies.
