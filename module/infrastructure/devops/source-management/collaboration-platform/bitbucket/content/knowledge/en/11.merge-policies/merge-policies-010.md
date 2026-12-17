# Using Merge Queues and Handling Ejected Pull Requests Where Supported

In repositories where multiple teams land changes onto `main`, a pull request (PR) can pass review and its own tests yet still break `main` immediately after merging. This happens because PRs were tested individually against different code states; when two changes integrate back-to-back, they can interact logically and break the build. **Merge queues** solve this by ordering PRs sequentially, generating projected integration commits, and running tests on the exact state the destination branch will actually receive.

This lesson belongs to the **COLLABORATION_BITBUCKET** module, where teams manage workspaces, Git repositories, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and release workflows. Content focuses on **Bitbucket Cloud**, with a dedicated comparison section for **Bitbucket Data Center** where merge queues are supported. Menu names and capabilities vary by product, version, and plan; always check documentation matching your running environment.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain why a PR that passed isolated testing can still break the destination branch post-merge.
2. Describe how a merge queue orders PRs, creates merge result commits, and tests the projected integration state.
3. Distinguish PR testing, merge queue testing, and standard direct merging.
4. Configure a merge queue in Bitbucket Cloud with the right target branch, queue name, build concurrency, and `merge-queues` pipeline.
5. Monitor PR order, statuses, and queue results; handle PRs ejected from the queue due to build failures or conflicts.
6. Distinguish removing one PR from a queue from draining, clearing, deactivating, and deleting the entire queue.
7. Recognize constraints involving forks, runners, branch restrictions, and deployment permissions.
8. Compare key differences between Bitbucket Cloud and Data Center merge queues.

## 2. Why Use a Merge Queue?

Suppose two PRs are branched from the same state of `main`:

- **PR A** changes shipping fee calculation.
- **PR B** changes order total calculation and reads the shipping fee value.

Tested separately, both PRs can pass because neither contains the other's changes. Merging A first and then B without re-testing B on the updated state can cause their combined behavior to break builds or miscalculate totals.

A merge queue places ready-to-merge PRs into an ordered queue. Bitbucket generates a **merge result commit** for each PR representing the destination branch if that PR merges after all preceding queued changes. Pipelines run on that resulting commit. Only when checks pass and no conflicts exist does Bitbucket advance the destination branch and mark the PR Merged.

| Merge Approach | What Gets Tested | Remaining Risk |
| --- | --- | --- |
| Merge PR immediately after isolated PR pass | PR commits relative to destination at the time of isolated testing | Destination may have changed or another PR just merged; combined changes remain untested. |
| Merge via queue | Merge result commit reflecting the projected state entering destination, including ahead-in-queue PRs | Still needs strong tests, proper pipeline config, and queue/exception management. |

### 2.1. Conceptual Workflow

```mermaid
flowchart TD
    A["PR created<br/>target = main"]
    B["Review and merge checks pass"]
    C["Add to Merge Queue"]
    D["Ordered in queue"]
    E["Create merge result commit"]
    F["Run merge-queue pipeline"]
    G{"Build passes and no conflicts?"}
    H["Update main<br/>PR = Merged"]
    I["Eject PR from queue<br/>PR remains Open"]
    J["Fix bug / update PR<br/>re-queue when eligible"]
    A --> B --> C --> D --> E --> F --> G
    G -->|"Yes"| H
    G -->|"No"| I --> J --> B
```

Key point: **the queue tests the projected integration**, not merely re-running the same tests on the source branch. That is why merge queues benefit busy branches with frequent or interacting PRs.

## 3. Terms to Distinguish

| Term | Meaning |
| --- | --- |
| **Target branch** | Branch receiving changes upon merge, e.g., `main`. |
| **Merge queue** | PR queue configured for a specific target branch. |
| **Queue position/rank** | PR's order awaiting processing in the queue. |
| **Merge result commit** | Temporary commit simulating merging the PR into current target plus queued changes ahead of it. |
| **Merge queue pipeline** | Pipeline triggered when a PR enters the queue to validate its merge result commit. |
| **Build concurrency** | Maximum concurrent queue validations allowed; does not alter final merge order. |
| **Queued PR** | A PR currently queued; its lifecycle remains Open until merged or otherwise resolved. |
| **Drain** | Stops accepting new PRs while continuing to process already queued items. |
| **Clear** | Removes queued items and halts running queue builds, under supported state conditions. |
| **Deactivate** | Turns off the queue; existing PRs are removed and the queue becomes Inactive. |

A merge queue **does not replace** pull requests, reviews, branch restrictions, or merge checks. It adds ordered integration testing before advancing the target branch.

## 4. Prerequisites on Bitbucket Cloud

Per current Bitbucket Cloud documentation, creating a merge queue requires:

1. Workspace on a paid **Standard or Premium** plan.
2. **Bitbucket Pipelines** enabled on the repository.
3. A merge queue configured on the repository.
4. `bitbucket-pipelines.yml` on the target branch containing a `merge-queues` selector whose key matches the configured queue name verbatim.
5. **Repository Admin** permission for whoever creates/manages the queue.

If the matching `merge-queues` configuration is missing, PRs targeting that branch may be unmergeable and remain Open with a notice that merge queue requirements are unmet. Therefore, prepare and verify the pipeline before activating a queue on critical branches.

**Fork scope:** Bitbucket Cloud merge queues currently do not support forked repositories. If a repository is a fork, a merge queue cannot integrate PRs from the fork back to the parent repository. Verify repository topology before designing workflows around queues.

## 5. Configuring a Merge Queue on Bitbucket Cloud

### 5.1. Preparing Repository and Pipeline

Example: workspace `acme-eng`, repository `checkout-api`, destination branch `main`. The team names the queue `mergequeue-main`.

Before configuring:

- Confirm `main` is the exact target branch; PRs will have **destination branch = main**.
- Verify Pipelines is enabled and existing PR pipelines run cleanly.
- Define which validations must run before merge: unit tests, integration tests, lint, security checks, or other gates.
- Choose concurrency suited to runner capacity, test duration, and change volume.
- Verify branch restrictions do not block temporary branches created by Bitbucket for the queue.

### 5.2. Creating the Queue in the UI

1. Open the repository in Bitbucket Cloud.
2. Next to the repository name in navigation, select **More actions (…) → Settings**.
3. Under **Workflow**, open **Merge queues**.
4. Select **Create a merge queue**.
5. Fill out the fields:
   - **Name:** `mergequeue-main`. Must match the key under `merge-queues` in `bitbucket-pipelines.yml`.
   - **Target branch:** `main`. Must be the PR destination branch, not source.
   - **Build concurrency:** max merge-queue builds allowed concurrently.
   - **Merge strategy:** select a supported strategy: **Merge commit**, **Squash**, or **Rebase + merge**.
6. Click **Save**.

Newly created queues start in **INACTIVE** state. They do not accept PRs until the pipeline is configured and the queue is activated.

### 5.3. Adding the `merge-queues` Selector to Pipelines

In `bitbucket-pipelines.yml` on the **target branch**, add a `merge-queues` selector matching the queue name. Example for a Node.js app with `package-lock.json` and `npm test`:

```yaml
image: node:22

pipelines:
  pull-requests:
    "**":
      - step:
          name: Pull request checks
          script:
            - npm ci
            - npm test

  merge-queues:
    mergequeue-main:
      - step:
          name: Validate merge result for main
          script:
            - npm ci
            - npm test
```

Commands are examples—use them only if the repo genuinely uses Node.js with a matching lockfile and script. Java, .NET, Python, or monorepos need matching images and commands. Queue pipelines should run genuine validations for the **integration result**, not placeholder steps.

Notes:

- Key `mergequeue-main` must match the UI **Name** verbatim.
- The `merge-queues` selector triggers when a PR enters the queue.
- Configuration must reside on the target branch. If the key is missing or misspelled, PRs fail queue requirements.
- Dynamic pipelines can also be used where supported.

### 5.4. Activating the Queue

1. Commit and push the `bitbucket-pipelines.yml` update to the target branch.
2. Re-open **Settings → Workflow → Merge queues**.
3. Select queue `mergequeue-main`, open **More options (…)**.
4. Select **Activate**.
5. Confirm queue status is **ACTIVE**.
6. Open a test PR targeting `main` and inspect the action button.

Once active and the PR passes merge checks, the PR UI displays **Add to Merge Queue** instead of normal Merge. This visually signals that PRs flow through the queue.

## 6. What Happens When PRs Enter the Queue?

Suppose three reviewed PRs target `main`:

| Order | PR | Change |
| --- | --- | --- |
| 1 | PR #41 | Updates shipping fee logic |
| 2 | PR #42 | Fixes order total calculation |
| 3 | PR #43 | Updates promo code validation |

Bitbucket processes them in queue order:

1. PR #41 enters the queue. Bitbucket generates a merge result commit combining #41 with current target.
2. The merge queue pipeline runs on #41's merge result commit.
3. If passing, Bitbucket advances `main` and marks #41 Merged.
4. PR #42 is evaluated against the updated target after #41 (and any items ahead of it per queue logic).
5. Processing continues to PR #43.

### 6.1. Build Concurrency Does Not Alter Merge Order

If concurrency exceeds 1 and build capacity allows, Bitbucket can run queue validations for multiple PRs concurrently. Nevertheless, **final merges still occur strictly in queue order**. Build evaluations include changes ahead in the queue; if an earlier PR fails, downstream builds that included that failed PR are canceled and re-evaluated without it.

| Concurrency | Impact | Trade-Off |
| --- | --- | --- |
| `1` | Validates sequentially, one queue build at a time. | Predictable, lower CI load, lower throughput. |
| `2` or higher | Evaluates multiple PRs concurrently. | Higher throughput when builds are independent enough, yet consumes more runners/build minutes. |

Pick concurrency based on build duration, runner capacity, and test stability. Higher concurrency does not mean Bitbucket merges PRs in whichever order builds finish first; queue order is preserved.

### 6.2. Merge Result Commit Differs from Source Branch Commit

A PR's latest source commit might be `S1`. Once queued, Bitbucket creates merge result commit `M1` combining `S1` with target and preceding queued changes. The merge queue pipeline tests `M1`.

Therefore:

- A green build on source commit `S1` does not guarantee merge result `M1` will pass.
- A passing merge queue build provides evidence for the combined code slated to enter target at that point.
- If target or earlier PRs change, merge results may need recalculation and re-testing.
- When diagnosing failures, record **PR ID, source commit, merge result/build reference, and target commit** where available.

## 7. When a Merge-Queue Build Succeeds or Fails

### 7.1. Build Passes with Zero Conflicts

When the merge-queue pipeline passes and Bitbucket can integrate cleanly:

1. The queue updates the target branch with the verified merge result.
2. The PR transitions to **Merged**.
3. The queue advances to the next PR.
4. Subsequent PRs are evaluated against the newly updated target.

This is the key difference from source-branch-only testing: the queue verifies the projected integration commit before landing it on the critical branch.

### 7.2. Build Fails or Cannot Integrate Cleanly

If the merge-queue build fails or Bitbucket detects conflicts/cannot produce a clean integration commit:

- The failing PR is **ejected from the queue**.
- That PR stays **Open**—it is not automatically Merged or Declined.
- Downstream merge-queue builds that included the failed PR's changes are canceled.
- Downstream PRs are rebuilt/re-evaluated without the ejected PR's changes.

This keeps valid work flowing through the queue instead of letting one broken PR permanently stall everything behind it.

### 7.3. Distinguishing Ejection Causes

| Cause | Symptom | Resolution |
| --- | --- | --- |
| Unit/integration test failure | Merge queue pipeline red; logs show assertion or test errors. | Fix on source branch, push commit, pass PR checks, and re-queue when eligible. |
| Conflict with target or ahead-in-queue changes | Cannot produce/verify a clean merge result commit. | Sync source branch with target per team policy, resolve conflicts, push, and re-queue. |
| Missing queue pipeline or mismatched key | PR reports missing queue config or unmet queue requirement. | Check `merge-queues` selector on target branch and exact queue name. |
| Runner resource exhaustion or timeout | Build timed out, stuck waiting for runner, or infra error. | Check runners, concurrency, timeouts, and logs; separate infra vs. code issues before re-queuing. |
| Branch restriction blocking temp branches | Build cannot create/update merge-queue temp branches. | Inspect branch restrictions matching `bitbucket-merge-queue-*`. |

Do not assume every ejected PR is a code bug. Read statuses and logs to separate **test failures, conflicts, misconfigurations, permissions, and infrastructure issues**.

## 8. Monitoring and Managing Queues in Bitbucket Cloud

### 8.1. Viewing Queued PRs

To inspect a queue:

1. Open the repository.
2. Select **More actions (…) → Settings**.
3. Open **Workflow → Merge queues**.
4. Select the queue to inspect.
5. View queued PRs, queue order, queue status, and build details.

Bitbucket Cloud's REST API also provides endpoints to:

- List repository queues and filter by target branch.
- Get a specific queue by UUID.
- List PRs currently in a queue.
- Get a specific queued PR entry.
- Request removing a PR from a queue.

Read endpoints require appropriate read scopes; removing a PR requires PR write scope. Always use proper API tokens/OAuth, store credentials in secret managers, and never print tokens in logs.

### 8.2. Removing a Specific PR via REST API When Needed

Current Cloud REST API documentation provides **Remove a pullrequest from a merge queue**. Endpoint:

```http
DELETE /2.0/repositories/{workspace}/{repo_slug}/merge-queues/{merge_queue_uuid}/queue/{pullrequest_id}
```

Requirements:

- Identify exact `workspace`, `repo_slug`, `merge_queue_uuid`, and `pullrequest_id`.
- API token needs scope `write:pullrequest:bitbucket` (OAuth uses `pullrequest:write`).
- The API returns **202 Accepted** because removal executes asynchronously; `202` only confirms acceptance, not that removal has already finished.
- Afterward, re-read the queue and PR state to confirm completion.

Illustrative `curl` call with a Bearer token from a secret store:

```bash
curl --request DELETE \
  --url "https://api.bitbucket.org/2.0/repositories/acme-eng/checkout-api/merge-queues/{merge_queue_uuid}/queue/42" \
  --header "Authorization: Bearer $BITBUCKET_API_TOKEN" \
  --header "Accept: application/json"
```

Replace `{merge_queue_uuid}` with the queue's real UUID and `42` with the real PR ID. Supply the environment variable from your runner's secret store; never commit tokens or echo Authorization headers to logs. This API removes **the PR entry from the queue**; it does not decline the PR or delete its branch.

**Cloud UI note:** Cloud queue management docs describe queue-level actions like Drain, Clear, Activate, Deactivate, and Delete; removing an individual PR is documented via REST API. Do not confuse repository-wide queue management buttons with removing a single PR.

### 8.3. Queue-Wide Administrative Actions

Queue managers require **Repository Admin** permission. Under **Settings → Workflow → Merge queues**, the More options menu offers:

| Action | Meaning | Effect on Queued PRs |
| --- | --- | --- |
| **Drain** | Stops accepting new PRs; finishes processing existing ones. | Queued PRs continue validating/merging through the queue. |
| **Clear** | Removes all PRs from the queue and stops running merge-queue builds. Available only when **Draining** or **Inactive**. | PRs return to **Open** and must be re-added later if using the queue. |
| **Deactivate** | Turns off the queue and moves it to **Inactive**. | All queued PRs are removed; PRs can merge via standard flow while inactive. |
| **Activate** | Enables a configured queue. | Queue resumes accepting eligible PRs for the target branch. |
| **Delete** | Deletes the queue configuration. Available only when **Inactive or Drained and empty**. | Queue no longer exists to accept PRs. |

**Distinction:** Drain halts new entries while letting current items finish. Deactivate removes queued PRs and disables the queue. Clear wipes queued entries and stops active queue builds under supported states. Never use Clear or Deactivate just to handle one broken PR when you can remove that single PR instead.

## 9. When Should a PR Leave the Queue?

A PR may need to leave a queue for several reasons:

- Merge-queue build failed and the author needs to fix the source branch.
- A business logic or security flaw was discovered, requiring pausing before merge.
- The PR is obsolete or superseded by another PR.
- Conflict occurred with the target branch or an earlier queued change.
- Pipeline/runner misconfiguration requires pausing to repair CI infrastructure.
- Team needs to reorder priorities or pause merges for a release/incident.

### 9.1. Handling a PR Automatically Ejected Due to Build Failure

1. Open the **Open** PR and check Activity/build status.
2. Identify which merge-queue build failed and which merge result commit it tested.
3. Inspect logs to distinguish code bugs, flaky tests, missing secrets, runner errors, or config issues.
4. If a code bug, fix on the source branch and push a new commit.
5. If infra/config error, fix the pipeline or runner before retrying.
6. Re-run standard PR checks if needed.
7. Once merge checks pass and the PR is ready, click **Add to Merge Queue** again.
8. Monitor the new build and verify the PR becomes Merged or remains Open.

Being ejected from a queue **does not mean Declined**. The source branch and PR remain editable unless the team explicitly declines or closes the PR.

### 9.2. Proactively Removing a Single PR

1. Confirm the exact PR ID and queue UUID for the repository/target branch.
2. Ensure the PR did not just merge or change state mid-operation.
3. If using the Cloud API, send DELETE to the remove-queue-entry endpoint with write scope.
4. Wait for asynchronous processing; poll/read the queue list and PR status.
5. Log the removal reason, operator, and next step: fix, hold, supersede, or decline.

Never use queue removal as a substitute for **Declining** a PR. Removing from the queue only drops the queue entry; declining closes the PR. If the goal is abandoning the change, update PR status per review workflow.

### 9.3. When to Drain or Deactivate

| Scenario | Appropriate Action |
| --- | --- |
| Need to stop accepting new PRs while letting current queued PRs finish. | **Drain**. |
| Queue pipeline is severely broken; need all waiting PRs back to Open and queue paused. | Consider **Deactivate** after notifying the team. |
| Queue is Draining/Inactive and you want to drop remaining items and stop builds. | **Clear** if state preconditions permit. |
| Queue is stopped, empty, and no longer needed. | **Delete** when Inactive or Drained and empty. |
| Only one PR has failing tests. | Fix/remove that single PR; do not Clear the whole queue. |

Before queue-wide actions, notify authors and maintainers because queued PRs will return to Open or stop building, changing expected integration timelines.

## 10. Configuration Details and Limitations to Watch

### 10.1. Temporary Merge Queue Branches

Bitbucket Cloud creates temporary branches matching the pattern:

```text
bitbucket-merge-queue-*
```

These branches exist to execute merge-queue builds. If branch restrictions block creating commits or updating branches matching that pattern, the queue may fail to build merge results. When troubleshooting, inspect branch restrictions, broad patterns like `*`, and pipeline permissions.

Never delete restrictions or widen permissions across all branches just to work around this. Add a narrow exception specifically for the queue pattern per documentation and verify its scope.

### 10.2. OIDC/JWT and Target Branch Policies

For merge-queue builds, Bitbucket Cloud issues OIDC/JWT tokens inheriting compliance and security settings from the **target branch** configured for the queue—not from the temporary `bitbucket-merge-queue-*` branch where the build actually runs. When pipelines access resource servers or cloud providers, verify trust policies and branch claims against the target branch.

### 10.3. Deployment Permissions Can Affect Post-Merge Pipelines

Atlassian notes a limitation: if a deployment environment enforces a rule such as **Only allow admins to deploy to this environment**, post-merge pipelines can fail because queued merges trigger jobs under the `bitbucket-pipelines` system identity rather than a human user holding admin rights. When adopting merge queues, test your post-merge/deploy flow and design environment permissions accordingly.

Do not open deployment permissions to everyone just to bypass this error. Identify which pipeline deploys, which system identity executes it, which environments are protected, and configure permissions per supported product capabilities.

### 10.4. Forked Repositories Are Not Supported

Cloud merge queues do not support forked repositories. If a PR originates from a fork, Add to Merge Queue or queue automation will not operate like same-repo PRs. Confirm source and target repositories follow supported topology before building workflows on queues.

## 11. Differences with Bitbucket Data Center

Bitbucket Data Center maintains separate merge queue documentation (e.g., version 10.4). Never mix Cloud and Data Center administrative instructions:

| Aspect | Bitbucket Cloud | Bitbucket Data Center 10.4 |
| --- | --- | --- |
| Platform prerequisites | Standard or Premium plan; Pipelines enabled. | Depends on Data Center version and instance configuration. |
| Queue configuration | Repository **Settings → Workflow → Merge queues**. | **Project settings → Pull requests → Merge queue**, project or repository scope. |
| Pipeline/check | `merge-queues` selector in `bitbucket-pipelines.yml`. | Required builds and merge queue checks per Data Center config. |
| Target scope | Target branch picked in repository queue settings. | Can choose Any branch, Default branch, branch name, or pattern. |
| Concurrency | Queue build concurrency. | Concurrent builds and merge timeout. |
| Adding PR | Once merge checks pass, click **Add to Merge Queue**. | Click **Add to merge queue** on the PR. |
| Removing one PR | REST API offers async remove queue entry endpoint; verify UI per release. | PR UI includes **Remove from merge queue** per 10.4 docs. |
| Bypass | Follows Cloud permissions/settings; do not assume Data Center behavior. | Repo admins may see bypass options; system admins can disable globally via `mergequeue.bypass=false` in `bitbucket.properties`. |

In Data Center, **Required builds** can be configured to run on:

- **Pull request and merge queue:** requires passing builds on both the PR's latest commit and the merge result commit.
- **Pull request:** requires builds only on the PR's latest commit.
- **Merge queue:** requires builds only on the queue's merge result commit.

Data Center also supports **merge timeouts**: PRs waiting beyond the configured duration are removed from the queue. Data Center documentation notes new commits can be pushed to a PR while queued; such updates must be re-validated per build/required-check rules. Always verify your exact instance version before applying, as features and menus evolve.

## 12. Hands-On Scenario: Processing Three PRs in `main`'s Queue

### 12.1. Context

Hypothetical repository `acme-eng/checkout-api` has queue `mergequeue-main` for `main`:

- PR #41 changes shipping fee calculation.
- PR #42 changes order totals.
- PR #43 updates promo code handling.

The queue pipeline runs unit and integration tests on the merge result commit. Build concurrency is set to `2`.

### 12.2. Sequence of Events

1. All three PRs pass review and merge checks, then enter the queue in order: #41, #42, #43.
2. Bitbucket prepares merge results for #41 and #42; builds can run concurrently due to concurrency `2`.
3. Build #41 passes; #41 merges into `main`.
4. Build #42 fails because the new shipping fee logic breaks an order-total test. PR #42 is ejected from the queue and remains Open.
5. Build #43 already included #42's changes, so it is canceled and restarted without #42.
6. If #43's new build passes, #43 merges in queue order; #42 awaits author fixes.
7. An fixes #42, pushes a new commit, passes tests, and re-adds the PR to the queue when eligible.

### 12.3. Decision Table

| PR | Status After Initial Run | Action |
| --- | --- | --- |
| #41 | Build passed, Merged | Verify destination commit and continue queue. |
| #42 | Build failed, ejected, Open | Read logs, fix order-total logic, push, and re-queue. |
| #43 | Earlier build aborted due to #42; rebuilt without #42 | Monitor new run; do not treat the aborted build as a code failure. |

### 12.4. Records to Capture

- Queue name and target branch.
- PR order at processing time.
- PR ID, source commit, and queue status.
- Merge-queue pipeline build number/logs.
- Which PR was ejected and why (failure/conflict/config).
- Which downstream PRs had to rebuild.
- Destination branch SHA after each successful merge.
- Owner fixing the issue and timestamp re-queued.

Practice succeeds when the learner can explain why PR #43 had to re-run, why #42 stays Open, and why passing tests on the source branch do not substitute for a merge result build.

## 13. Common Issues and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| **Add to Merge Queue** button missing | Queue Inactive, PR merge checks unmet, wrong target branch, or forked repo. | Verify target branch, queue state, PR checks, and repo type. |
| PR reports missing merge-queue pipeline | Key under `merge-queues` doesn't match queue name or config missing on target branch. | Inspect `bitbucket-pipelines.yml`, queue name, and target commits. |
| Queue created yet remains INACTIVE | Pipeline selector not added yet or Activate not clicked. | Finish selector, push to target branch, then Activate queue. |
| Merge queue build fails creating temp branch | Branch restriction blocks `bitbucket-merge-queue-*`. | Audit rules and add a narrow exception. |
| PR ejected despite passing source tests | Merge result commit differs from source commit and combined tests failed. | Inspect merge-queue build; fix logic or tests on integrated state. |
| Downstream PR build aborted | Ahead PR failed and downstream build included its changes. | Wait for Bitbucket to re-evaluate/rebuild; inspect new result. |
| Queue stops accepting new PRs | Queue is Draining/Inactive or misconfigured. | Check queue state and admin permissions; Activate when ready. |
| PRs disappeared from queue after Deactivate | Deactivate removes all PRs from the queue. | Re-queue each PR after Activate and check conditions. |
| Clear unavailable | Queue is not Draining or Inactive. | Drain or Deactivate per goal before Clearing. |
| Cannot Delete queue | Queue not Inactive/Drained or still holds PRs. | Transition queue state and empty items before Deleting. |
| Remove API returns 202 yet PR still listed | Async removal still in progress or wrong UUID/PR ID. | Re-read queue entry and PR state; do not retry endlessly. |
| Post-merge deployment rejected | Environment allows admins only while job runs as system user. | Inspect deployment permissions and pipeline identity; redesign permissions per policy. |
| Queue slow despite high concurrency | Runner bottleneck, long tests, or serial build dependencies. | Profile step durations, check runner capacity, set realistic concurrency. |

## 14. Safe Operations and Security

- **Do not treat queues as absolute quality proof.** Tests only verify what they assert; maintain strong business, data, and cross-PR integration tests.
- **Protect `bitbucket-pipelines.yml`.** Modifying pipelines alters merge gates; review pipeline configs like critical source code.
- **Restrict Repository Admin.** Only authorized owners should create, edit, drain, deactivate, or delete queues.
- **Protect secrets and runners.** Never print tokens, keys, or secrets in logs; keep self-hosted runners patched and network/permission-restricted.
- **Scope branch restrictions on temp branches.** Never open write permissions across all branches merely to let queue builds run.
- **Monitor post-merge deployments.** Merge queues validate integration; they do not prove deployment succeeded.
- **Announce queue-wide operations.** Drain, Clear, and Deactivate affect multiple PRs and running builds; coordinate with authors and release owners.
- **Keep audit trails.** Log PR ID, queue, build, ejection reason, owner, and commit SHAs rather than writing "queue failed."

## 15. Merge Queue Deployment Checklist

**Before Enabling:**

- [ ] Repository is on Cloud Standard/Premium or a supported Data Center version.
- [ ] Target branch identified accurately.
- [ ] Pipelines/required builds configured and stable.
- [ ] Merge queue name matches `merge-queues` selector in config file.
- [ ] Build concurrency fits runner capacity and test duration.
- [ ] Merge strategy agreed upon.
- [ ] Branch restrictions do not block `bitbucket-merge-queue-*`.
- [ ] Deployment permissions and OIDC/JWT trust policies checked.
- [ ] Queue Activated after pipeline is in place.

**During Operations:**

- [ ] PRs pass reviews/merge checks before entering queue.
- [ ] Builds validate exact merge result commits.
- [ ] Queue order and build statuses monitored.
- [ ] Ejected PRs remain Open and have assigned owners.
- [ ] Aborted downstream builds allowed to re-evaluate/rebuild.
- [ ] API removals verified after `202` responses.
- [ ] Drain/Clear/Deactivate used only with full awareness of queue-wide impact.
- [ ] Merged PRs cross-checked against target commits and separate deployments.

## 16. Self-Check Questions

**Q1.** Why can a PR that passed its own pipeline still fail in the merge queue?  
**Answer:** The queue tests the merge result commit combining target state and ahead-in-queue changes. That combined code can differ from the source branch tested in isolation.

**Q2.** What are the main prerequisites for a Cloud merge queue?  
**Answer:** Standard or Premium plan, Pipelines enabled, queue configured, and a `merge-queues` pipeline key matching the queue name on the target branch.

**Q3.** When creating queue `mergequeue-main`, what key is needed in `bitbucket-pipelines.yml`?  
**Answer:** `mergequeue-main`, matching the queue name verbatim.

**Q4.** Does build concurrency = 3 mean three PRs necessarily merge in whichever order their builds finish?  
**Answer:** No. Builds can run concurrently, yet merges still happen in queue order.

**Q5.** When a merge-queue build fails, does the PR become Declined or Merged?  
**Answer:** Neither. The PR is ejected from the queue and remains Open for the author to fix or decide next steps.

**Q6.** Why might a downstream PR get aborted and re-run?  
**Answer:** Its build included changes from an earlier queued PR that failed. Once the failing PR is ejected, Bitbucket rebuilds the downstream PR without those changes.

**Q7.** Can a Cloud queue merge PRs from a fork back to the parent repository?  
**Answer:** No. Cloud merge queues currently do not support forked repositories.

**Q8.** How do Drain and Deactivate differ?  
**Answer:** Drain stops accepting new PRs while continuing to process waiting PRs. Deactivate disables the queue and removes all current PRs from it.

**Q9.** Can Clear be used while a queue is Active?  
**Answer:** No. On Cloud, Clear is only available when the queue is Draining or Inactive; it drops all queued PRs and halts active queue builds.

**Q10.** The API to remove a PR from a queue returned 202. Is the PR guaranteed to have left the queue already?  
**Answer:** Not yet. 202 only confirms the request was accepted; re-read the queue and PR status because removal is asynchronous.

**Q11.** In Bitbucket Data Center 10.4, can a PR be removed from the queue via the PR UI?  
**Answer:** Yes. Data Center documentation describes **Remove from merge queue** on the PR; verify your exact instance version.

**Q12.** The merge queue merged a PR successfully. Can you conclude the app is already running in production?  
**Answer:** No. Merging only updates the target branch; verify post-merge pipelines, artifacts, and deployment records.

## 17. Key Takeaways

Merge queues keep critical branches stable by **ordering PRs sequentially, testing merge result commits, and updating the target branch only when validations pass**. On Bitbucket Cloud, you need Standard/Premium, Pipelines, and a `merge-queues` selector matching the queue name; the queue must be activated after setup. On build failure or conflicts, the PR is ejected and stays Open while downstream PRs rebuild. Distinguish **removing one PR** from **Drain/Clear/Deactivate/Delete for the whole queue**, verify async REST API calls, and never confuse a successful merge with production deployment.

### Official References

- [Atlassian — Manage pull requests with merge queues (Bitbucket Cloud)](https://support.atlassian.com/bitbucket-cloud/docs/manage-pull-requests-with-merge-queues/): prerequisites, queue flow, merge-queues pipeline, creating and managing queues, fork limits, and temporary branches.
- [Atlassian — Bitbucket Cloud REST API: Merge queues](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-merge-queues/): listing queues, inspecting queued PRs, and API for removing a PR from a queue.
- [Atlassian — Merge queue APIs now available in Bitbucket Cloud](https://www.atlassian.com/blog/bitbucket/merge-queue-apis-now-available-in-bitbucket-cloud): tracking API progress and asynchronous execution status.
- [Atlassian — Manage pull requests with merge queues (Bitbucket Data Center 10.4)](https://confluence.atlassian.com/bitbucketserver104/manage-pull-requests-with-merge-queues-1822591199.html): project/repo configuration, required builds, timeouts, concurrency, and removing PRs.
- [Atlassian — Merge queue checks guide (Bitbucket Data Center)](https://developer.atlassian.com/server/bitbucket/how-tos/merge-queue-check-guide/): merge result commits and check mechanics in Data Center.
- [Atlassian — Configure your first pipeline](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-first-pipeline/): fundamentals of configuring Bitbucket Pipelines.
