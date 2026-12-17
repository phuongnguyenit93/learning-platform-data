# Tracking Deployment History, Status, and Linked Items in Bitbucket Cloud

A merged pull request (PR) and a **Successful** pipeline are not enough to answer: **"Which version is running in Staging or Production, when was it deployed, who triggered it, and what changed since the previous version?"** In **Bitbucket Deployments**, teams can inspect per-environment history, deployment summaries, included commits, file diffs, pipeline runs, and linked Jira issues.

This lesson belongs to the **Deployment** chapter of the **COLLABORATION_BITBUCKET** module. It connects collaborative workflows across workspaces, Git repositories, branches, pull requests, code reviews, and merge checks with Bitbucket Pipelines, runners, webhooks, security, and release operations. The focus is on **reading deployment evidence and tracing changes**, rather than deployment instructions for a specific cloud platform.

> **Scope:** Bitbucket **Cloud**; UI, capabilities, and permissions depend on plan tier. Names such as `acme-dev/orders-api`, SHAs, timestamps, and IDs are all hypothetical. YAML samples are for learning only: do not use in production without organization-approved deploy scripts, verifications, secrets, permissions, and runbooks.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **pipeline run**, **deployment step/stage**, **deployment environment**, **release**, and **operational state**.
2. Locate the **Deployments dashboard** and environment configuration page in Bitbucket Cloud.
3. Open **deployment history** for the right environment, distinguishing the latest run from the last successful run.
4. Read a **deployment summary**: status, timestamp, trigger user, commit list, diff, and Jira issues.
5. Follow links from a deployment to **pipeline run/step logs**, commits, PRs, and Jira.
6. Interpret **Pending/In progress/Paused/Successful/Failed** statuses without assuming servers are healthy.
7. Read **deployment status on the PR list** and recognize its limits when redeploying older builds.
8. Distinguish **redeploy**, **rollback**, and **rerun**, checking preconditions and risks.
9. Record an evidence template for incident investigation and communication with reviewers/QA/on-call.
10. Query metadata using the **read-only REST API** with a valid token.

## 2. Understanding Key Concepts Before Tracking

| Concept | Meaning | What It Does NOT Automatically Prove |
| --- | --- | --- |
| **Pipeline run** | A CI/CD execution tied to a commit/ref, with build number, steps, status, and logs. | A green pipeline does not guarantee it had a deployment step. |
| **Deployment step/stage** | A step/stage declaring `deployment: <environment-name>` so Bitbucket records the deployment. | Naming a step `Deploy` alone is insufficient. |
| **Deployment environment** | A target such as Test, Staging, or Production with its own name, type, variables, and permissions. | Environment name does not prove the right target URL/cluster. |
| **Deployment history** | Recorded history of deployments for **one environment**. | Not full Git history or all Pipelines runs. |
| **Deployment summary** | Detailed view of one deployment and its associated changes. | Not a real-time monitoring dashboard. |
| **Release/artifact** | Build/package/image delivered to target; should have a version/digest. | Same commit does not guarantee identical binaries if build is non-reproducible. |
| **Feature flag** | Allows toggling features after code is deployed. | Code reaching an environment does not mean it is live for users. |
| **Operational health** | Health/readiness, error rate, latency, business metrics. | Pipeline Successful does not guarantee the app meets SLAs. |

**Rule:** Before stating "Production is running version X", reconcile the **deployment record** with the **actual running version** in the cluster/host/registry and operational metrics—never look only at branch names or PR statuses.

### Traceability Diagram

```mermaid
flowchart TD
    A["Jira issue / change request"] --> B["Commit + Pull request"]
    B --> C["Code review and merge checks"]
    C --> D["Pipelines: build / test"]
    D --> E["Deployment step: production"]
    E --> F["Deployments dashboard"]
    F --> G["Environment history / summary"]
    G --> H["Commits / diff / Jira"]
    G --> I["Pipeline run and step logs"]
    I --> J["External health / version / monitoring"]
```

This diagram is a reference flow; organizations may not use Jira or may structure Test/Staging/Production differently.

## 3. Conditions for Deployments to Record History

Bitbucket Deployments tracks **deployment steps/stages** declared in `bitbucket-pipelines.yml` that actually execute. A step's display name never substitutes for the `deployment` property.

### 3.1. Viewing and Configuring Environments

1. Open the right **workspace → repository**.
2. Go to **Repository settings → Pipelines → Deployments**.
3. Inspect environment names, **types** (Test/Staging/Production), order, environment variables, and permissions (if available).
4. Administrators with appropriate rights can rename, add environments, or set deployment permissions.

When Pipelines is enabled, Bitbucket usually creates three default environments: **Test**, **Staging**, and **Production**. Teams can rename them—for instance `test`, `preprod-eu`, `production`. YAML must use the **actual environment name**, rather than guessing from the type.

Per Atlassian, deployment environments within a single pipeline must follow type groups in the order **Test → Staging → Production**. Using all three types is not mandatory, and multiple environments can belong to one type.

### 3.2. The `deployment` Property

```yaml
pipelines:
  branches:
    main:
      - step:
          name: Unit tests
          script:
            - echo "Configure real checks before release"
      - step:
          name: Example deployment marker
          deployment: test
          script:
            - echo "SIMULATION ONLY: no actual deployment"
```

`deployment: test` lets Bitbucket link the step to the **Test environment** and show it on the dashboard. **Warning:** An `echo` command can exit cleanly and generate a deployment record **even though no code was deployed**. This sample is for reading syntax only—do not run it to fake releases in real environments.

### 3.3. Illustrative YAML for a Verifiable Workflow

Suppose a Node.js repository has `package-lock.json`, `test`/`build` scripts, and **team-reviewed** scripts `ci/deploy.sh` and `ci/verify.sh`, with environments, secrets, and permissions configured properly.

```yaml
image: node:22

pipelines:
  branches:
    main:
      - step:
          name: Build and test
          script:
            - npm ci
            - npm test
            - npm run build
          artifacts:
            - dist/**

      - step:
          name: Deploy to Test
          deployment: test
          script:
            - test -x ./ci/deploy.sh
            - test -x ./ci/verify.sh
            - ./ci/deploy.sh test
            - ./ci/verify.sh test

      - step:
          name: Deploy to Staging
          deployment: staging
          trigger: manual
          script:
            - test -x ./ci/deploy.sh
            - test -x ./ci/verify.sh
            - ./ci/deploy.sh staging
            - ./ci/verify.sh staging

      - step:
          name: Deploy to Production
          deployment: production
          trigger: manual
          script:
            - test -x ./ci/deploy.sh
            - test -x ./ci/verify.sh
            - ./ci/deploy.sh production
            - ./ci/verify.sh production
```

**Explanation:**

- The build/test step produces artifacts; downstream deployment steps must verify the **right artifact** is delivered to the target.
- Test is automatic; Staging and Production are **manual steps**, governed by permissions and execution order.
- `verify.sh` must return a **non-zero exit code if critical smoke tests/health fail**. A script that merely prints "OK" creates false evidence.
- `test -x` stops early if the scripts do not exist or lack execute permissions.
- `deployment` must match an environment configured in Bitbucket; `main` is just an example branch name.
- Never paste credentials into YAML; use secured variables/secret managers and least privilege.
- **Do not run this template verbatim** without real scripts, data/migration checks, artifact signing, rollback plans, and Production permissions.

## 4. Opening the Deployments Dashboard

The **Deployments dashboard** is the tracking view for environments and runs in a repository, distinct from **Repository settings → Pipelines → Deployments**, where environments are defined and configured.

### UI Steps

1. Open the repository in the right workspace.
2. Select **Deployments** in the repository menu if available.
3. Read each environment card, status, and deployment timestamp.
4. Click an **environment name** to open its dedicated **deployment history**.
5. Click a deployment in the list or card to open its **deployment summary**.
6. Click the **pipeline number** to inspect the pipeline result, steps, and logs.

UI layout may change; **environment name**, **deployment summary**, and **pipeline number** are the primary navigation anchors officially described by Atlassian.

### Questions to Answer

| Question | Where to Look | Caveats |
| --- | --- | --- |
| Which environment just deployed? | Environment card, timestamp, and status. | Do not confuse Staging and Production just because they share a version. |
| Did the latest run succeed? | Environment history. | Latest record may be **Failed/Paused**. |
| What was the last successful deployment? | Successful records in history. | Not guaranteed to be running if partial out-of-band deploys occurred. |
| Who triggered the deploy? | Summary/step, especially for manual triggers. | Check user permissions and infrastructure changes. |
| Which commits changed? | Summary commit list and file diff. | Baseline is the **previous deployment in the same environment**. |
| Why did the deployment fail? | Pipeline number link → step logs. | Status alone does not tell how far the target changed. |

A solid record captures **environment, build/deployment ID, timestamp, SHA, actor, and status** together.

## 5. Reading Deployment History and Summaries

Per Atlassian documentation, a deployment summary can display:

- Deployed environment.
- Previous deployment for that environment.
- Status.
- Initiator if it was a manual step.
- Timestamp.
- List of commits included in the deployment.
- **File diff** compared to the prior deployment in the same environment.
- Linked Jira issues extracted validly from commit messages.

### Hypothetical History Example

| Time | Environment | Build | Commit | Status | Notes |
| --- | --- | --- | --- | --- | --- |
| 12/10, 09:10 | Staging | #410 | `a12b34c` | Successful | Verified by QA. |
| 12/11, 14:20 | Staging | #421 | `d45e67f` | Successful | Discount logic update. |
| 12/11, 16:00 | Staging | #426 | `a78c90d` | Failed | Verify step failed. |
| 12/11, 16:35 | Staging | #429 | `b11c22d` | Successful | Fixed error and redeployed. |

Here **latest** is #429. Yet to answer "How does Production currently differ from the previous release?", you must open **Production history**, not compare Staging #421–#429.

### Why Can File Diff Be Empty?

- The **first deployment** has no prior deployment to diff against; Atlassian notes the summary may only list commits tied to the build.
- **Rerunning the same build/commit** may have no code changes to display.
- The same Git commit can still produce **different artifacts** if build scripts are non-reproducible.
- File diffs omit changes outside the repository, such as **feature flags, secret configs, and database state**.

Therefore always inspect diffs **alongside artifact version/digest and real state at the target environment**.

## 6. Distinguishing Pipeline Status from Operational Outcome

In Pipelines history, common statuses include **Pending, In progress, Paused, Successful, Failed, Stopped, Error, System error**. These are CI/CD states, not comprehensive product health checks.

| Observed Status | Interpretation | Next Action |
| --- | --- | --- |
| **Pending** | Pipeline/step awaiting setup or resources. | Check runners, queues, config. |
| **In progress** | Work is running. | Do not declare deployment complete; watch logs. |
| **Paused** | Manual step waiting or another deployment holds the environment. | Check reason and resume permissions. |
| **Successful** | Step/pipeline met script exit criteria. | Verify version, health, smoke tests, error rate. |
| **Failed** | Step failed. | Open logs, check for partial deployment and recovery options. |
| **Stopped** | User/system halted the pipeline. | Do not treat as a rollback. |
| **Error / System error** | Config or infrastructure error. | Review evidence to see whether scripts touched the target. |

**Never assume Successful = healthy app.** A script can exit 0 after pushing to the wrong cluster, before traffic shifts, while migrations are lagging, or minutes before crashes start. Conversely, a Failed deployment may **have already altered part of the environment** before verification failed.

### Two Groups of Evidence Must Both Exist

```text
From Bitbucket:
  Environment = production
  Deployment = Successful
  Build = #429
  Commit = b11c22d

From target system:
  Release/image digest = [actual value]
  /health = HTTP 200; /ready = OK
  Smoke tests = PASS
  Error rate/latency = within threshold

Conclusion:
  Verified that this version is deployed and operating
  according to agreed criteria.
```

Never paste tokens into URLs or logs when extracting environment status.

## 7. Linking Deployments to Commits, Pipelines, PRs, and Jira

For release reporting or incident investigation, trace **from deployment to evidence** via real links.

| Source | Click Link | What You Retrieve |
| --- | --- | --- |
| Deployments dashboard | **Environment name** | History of that environment. |
| Environment history | Specific deployment | Summary of that deployment run. |
| Deployment card/summary | **Pipeline number** | Pipeline result, steps, and logs. |
| Pipeline result | Deployment step | Script, stdout/stderr, status, artifacts. |
| Deployment summary | Commit list / diff | Git changes included in the deployment. |
| Commit/PR | Linked PR and issue keys | Code review, approvals, tasks, merge checks. |
| Jira issue | Development/Deployments (if integrated) | Change details and affected environments. |
| Monitoring / runtime | Authorized URL/version endpoint | Actual running version and health signals. |

### Incident Ticket Link Template

```text
Service: Orders API
Environment: production
Deployment time: 2026-12-11 16:35 +07:00 (example)
Repository: acme-dev/orders-api (hypothetical)
Deployment summary URL: [copy actual record URL]
Pipeline URL / build: [actual URL] / #429
Commit SHA: b11c22d (hypothetical)
Artifact version/digest: [actual value from registry]
Jira issue: [real issue key]
Post-deploy checks: [health, latency, error rate]
Owner and next action: [responsible person]
```

Do not guess permalinks by manually concatenating URLs. Open the object and **copy the current URL from the UI**, or use links/URIs returned by the REST API when supported. Links to private repositories **do not grant access** to recipients.

## 8. Tracking Deployments Directly on Pull Requests

Bitbucket Cloud supports **deployment visibility on the Pull requests page**, helping answer: "Which environments has this PR reached?"

### Prerequisites

- Bitbucket Pipelines enabled for the repository.
- At least one deployment environment exists.
- `bitbucket-pipelines.yml` contains deployment steps using the **`deployment`** property.

### Reading Steps

1. Open **Pull requests**.
2. Inspect the **Deployments** column in the PR list.
3. Click the status icon to see environments and statuses.
4. Click an environment name to open the **deployment summary**.
5. Compare the **PR's latest commit** against the commit recorded in the deployment.

Per Atlassian, deployment visibility is tracked **by commit and environment**. If the same PR commit is deployed multiple times to an environment, the UI shows the **latest outcome** for that pair. Summary icons do not replace inspecting individual environments.

### When Redeploying an Older Version

When an operator uses **Bitbucket's Redeploy button** to restore an environment to an older version, newer PRs **no longer running in that environment** can be cleared from the Deployments column.

**Official limitation:** If you **re-run an old commit's deployment** without using the Redeploy button, it **may not clear** newer PR statuses identically. Thus, the PR column is a helpful signal, not sole proof of actual runtime state after rollback.

## 9. Linking Jira Issues to Deployments

When Bitbucket and Jira are integrated, commits containing a **Jira issue key** can surface the issue in the deployment summary/preview, and deployment info can appear in Jira.

Example commit message:

```bash
git commit -m "ORD-214 Validate order quantity before checkout"
```

`ORD-214` is a hypothetical key; use real, authorized issues. Putting a key in a commit **does not create an issue**, nor does it mean business work is done.

### How to Verify

1. Open the commit list in the deployment summary.
2. Read the issue keys in commit messages.
3. Verify the Jira–Bitbucket integration links the right workspace/project/repo.
4. Open the Jira issue and its Development/Deployments panel if available.
5. Reconcile SHA, PR, and environment; never equate Jira status = deployment status.
6. Check view permissions; a 403 does not necessarily mean a broken integration.

Per Atlassian, **rerunning an already Successful deployment** may still cause Jira to display data from the **first successful run**, rather than every rerun. For auditing, check Bitbucket history and the exact pipeline run.

## 10. Evidence Before, During, and After Deployment

| Stage | Minimum Evidence | Risk When Missing |
| --- | --- | --- |
| **Before deploy** | Commit SHA, PR approvals, merge checks, test/build status, artifact digest, change approval. | Unclear whether source passed required checks. |
| **During deploy** | Environment, deployment/run ID, actor, step logs, ordering, and deploy permissions. | Unclear what actions ran and how far they progressed. |
| **After deploy** | Actual running version, readiness/health, smoke tests, errors/latency, business metrics, alerts. | Easy to say "deployed" while users still see errors. |

**Eight verification questions:** (1) Right environment? (2) Right SHA/artifact? (3) What changed since last time? (4) Who ran it with what permissions? (5) Did the commit pass code review/builds? (6) Were real post-deploy checks run? (7) Were feature flags/migrations changed outside the diff? (8) Are there a rollback runbook and trigger conditions?

Never use `|| true` or scripts that always return 0 to hide health check failures. Even when post-step checks reflect real outcomes, **continuous monitoring** after the pipeline finishes remains mandatory.

## 11. Distinguishing Redeploy, Rerun, and Rollback

**Redeploy** re-runs an existing deployment step to push a previously selected version to the environment. **Rollback** aims to restore the system to a desired operational state, which may use Redeploy but is not limited to it.

### Conditions for the Redeploy Button

Per Atlassian, for the **Redeploy** button to be enabled:

- The original deployment step **completed successfully**.
- **Deployment permissions** allow the user to re-run it (advanced permission rules may require Premium).
- **Artifacts have not expired** (Pipelines artifacts are generally retained **14 days**).

If the button is unavailable, verify those preconditions rather than bypassing permissions or creating builds of unclear origin.

### Rollback Evaluation Flow

1. Go to **Deployments → exact environment → history**.
2. Identify a verified **last known good** release, not merely the most recent Successful record.
3. Reconcile **commit SHA, artifact digest, configs, migrations, feature flags**.
4. Open the diff between the current version and the candidate target.
5. Check permissions, approvals, artifacts, and whether another deployment is running.
6. Once approved, trigger Redeploy per runbook or a dedicated rollback mechanism.
7. Watch step logs and **version/health on the target system**.
8. Record the new deployment, linked tickets, owner, and result.

**Warning:** Redeploying an old application build does not reverse database migrations, transformed data, consumed queue messages, or customer transactions. Separate recovery plans may be required.

| Action | Purpose | What Must NOT Be Concluded |
| --- | --- | --- |
| **Rerun failed step** | Retry a failed step in a workflow. | Does not roll back the environment. |
| **Rerun entire pipeline** | Re-run the full pipeline from start. | May not produce the same artifact if builds use dynamic dependencies. |
| **Redeploy** | Re-deploy a chosen version using Bitbucket's feature. | Does not restore data/feature flags automatically. |
| **Runbook rollback** | Return the system to a verified state. | Does not necessarily consist solely of clicking Redeploy. |

## 12. Paused Status and Concurrent Deployment Control

Bitbucket Deployments permits **one deployment In progress per environment at a time**. If another pipeline attempts to deploy to that same environment, the newer step can be **Paused** to wait; an authorized user can resume once the earlier run finishes.

```text
10:00  Pipeline #510: Deploy Staging → In progress
10:02  Pipeline #511: Deploy Staging → Paused
10:12  Pipeline #510: Completed   → Successful
10:15  Release manager checks SHA/conditions and resumes #511
10:20  Pipeline #511: Completed   → Successful/Failed
```

When seeing Paused:

- Distinguish an **untriggered manual step** from **waiting on another active deployment**.
- Confirm the waiting step's commit is still the desired version.
- Verify user permissions, branch restrictions, and change requirements.
- Never blindly resume an older run after a newer version has already reached the environment.
- Report **deployed** only after the step finishes and runtime is verified.

## 13. Access Control and Deployment Information Security

Deployment history can reveal service/environment names, commits, initiators, Jira keys, logs, and internal URLs. Safeguard:

- **Deployment permissions** and branch restrictions per policy; enforced custom rules may require **Premium**.
- **Secured deployment variables** or secret managers; never write tokens, private keys, or connection strings in YAML, PRs, or logs.
- Deployment variables can override repository/workspace variables of the same name; check environment configuration **without printing secret values**.
- Self-hosted runners may access internal networks, so never let untrusted PRs/code run with Production credentials.
- Dashboards, Jira, registries, and monitoring each enforce **separate ACLs**; links do not replace authentication.
- When sharing incident logs, redact secrets and user data; revoke/rotate credentials immediately if exposure is detected.
- With integrated dashboards/APIs, store metadata under appropriate retention/ACL policies—never expose internal release history publicly.

Merely naming an environment `production` **does not** create an automatic approval gate; verify actual permissions and configs.

## 14. Reading History via the Bitbucket Cloud REST API

API 2.0 provides **read-only GET** endpoints:

```http
GET /2.0/repositories/{workspace}/{repo_slug}/deployments
GET /2.0/repositories/{workspace}/{repo_slug}/deployments/{deployment_uuid}
GET /2.0/repositories/{workspace}/{repo_slug}/environments
GET /2.0/repositories/{workspace}/{repo_slug}/environments/{environment_uuid}
```

A deployment object can include `uuid`, `state`, `environment`, `release`, and other schema fields. List endpoints typically **paginate** via `values` and `next`. Never read only the first page and assume you have complete history.

### `curl` + `jq` Example

```bash
# Use only with a valid OAuth 2.0 access token and appropriate scopes.
# Never paste real tokens into source code, PRs, or logs.
curl --fail --silent --show-error \
  --header "Authorization: Bearer $BB_OAUTH_ACCESS_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/acme-dev/orders-api/deployments" \
  | jq '.values[] | {uuid, state, environment, release}'
```

`acme-dev/orders-api` is an example repository only. This command fetches **one page**; real integrations must follow `next` (with valid auth) and handle rate limits and permissions. Per API reference, OAuth 2.0 may require `pipeline` scope; API tokens/Forge may require `read:pipeline:bitbucket`. **Do not assume every API token uses Bearer auth identically to OAuth tokens.**

An HTTP `401`/`403` may reflect auth/scope errors, while `404` may indicate path/ID/permission gaps. UUIDs are identifiers, **not credentials**. API records are useful for cross-checking, yet a `state` field does not prove running images or application health.

## 15. Scenario: Which Version Is Really in Production?

**Scenario:** Team `acme-dev/orders-api` observes rising HTTP 5xx errors in Production; a new PR was merged and Staging deployed a new build.

| Object | Illustrative Info |
| --- | --- |
| Latest Staging deployment | Build **#521**, commit `9f0e1d2`, Successful at 10:30. |
| Latest Production deployment | Build **#518**, commit `7a8b9c0`, Successful at 09:50. |
| Previous Production deployment | Build **#502**, commit `4d5e6f7`, Successful previous day. |
| Latest PR | PR **#86**, HEAD `9f0e1d2`, Jira `ORD-214`. |
| Production monitoring | 5xx error rate rose from 0.1% to 6% after 09:55. |

**1. Has PR #86 reached Production?** Insufficient evidence. Commit `9f0e1d2` is in Staging, while latest Production is `7a8b9c0`. Inspect Production history/commit list and runtime; a merge commit with a different SHA might still include the PR's changes.

**2. Does Production #518 being Successful rule it out as the cause?** No. Green reflects only script/CI criteria. Inspect the diff #502→#518, logs, version/digest, and monitoring. Timing of the 5xx spike is a clue, not automatic proof of root cause.

**3. Should we click Redeploy #502 immediately?** Not before verifying last known good, artifact validity, permissions, data migrations, feature flags, and live target state. Once the runbook approves, execute recovery and re-verify.

**4. Evidence-based status update template:**

> Production is experiencing an elevated 5xx error rate after 09:55. The latest Production deployment recorded in Bitbucket is build #518, commit `7a8b9c0`, status Successful at 09:50; Staging #521 is on commit `9f0e1d2`. There is no evidence PR #86's commit has reached Production. The team is inspecting diffs, step logs, version/digest, and monitoring, and will not redeploy until data compatibility and permissions are verified. Links to deployments/pipelines/tickets are attached per internal access permissions.

The update cleanly separates **observations**, **hypotheses**, and **next actions**.

## 16. Common Pitfalls When Reading Deployments

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Step named "Deploy" missing from dashboard. | YAML lacks `deployment`, wrong environment, or step never ran. | Check YAML for that commit, environment name, and logs. |
| Deployments menu missing. | Pipelines disabled, no environments configured, or permissions/UI. | Check repository settings and access rights. |
| Staging is newer than Production. | Environments have independent histories. | Open each environment's history separately. |
| Record Successful yet runtime still old. | Script skipped verification, wrong cluster, rollout incomplete. | Check version endpoint, digest, target, and step logs. |
| Summary has no file diff. | First deploy or rerun of identical commit/build. | Check commit list and compare artifacts. |
| PR lacks Deployments icon. | Missing environment, `deployment` property, or commit not deployed. | Check visibility prerequisites. |
| PR still shows deployed after rollback. | Redeploy without Bitbucket's Redeploy button may not update tracking. | Reconcile history and runtime. |
| Manual Production step Paused. | Waiting for trigger or another deployment running. | Check trigger, permissions, and concurrency. |
| Cannot click Redeploy. | Original step failed, lacking permissions, or artifact expired. | Check the three official preconditions. |
| Jira issue not linked. | Missing issue key, broken integration, or permissions. | Inspect commit messages and Jira connection. |
| API returns incomplete history. | Read only first page or token lacks scope. | Follow `next`, check scopes. |
| Others cannot open shared links. | Repository, Jira, registry, or monitoring ACLs differ. | Request proper access; never share tokens. |

### 10-Step Investigation Sequence

```text
1. Right workspace/repository and environment?
2. What is the latest record and its status?
3. Which deployment was the last successful one?
4. Are build/commit/actor/timestamp accurate?
5. Which digest/version is runtime actually running?
6. What is in the diff vs. previous version and linked Jira/PRs?
7. What do pipeline logs and post-deploy checks say?
8. Is any deployment In progress or Paused?
9. If recovering: artifact, migration, permissions, and last-known-good?
10. Post-change, record results and fresh monitoring signals.
```

## 17. Hands-On Exercise

**Sandbox context:** You are granted Read access to hypothetical repository `acme-dev/orders-api-sandbox`. If you do not have a Bitbucket instance, complete using the simulated data below **without calling APIs or triggering real deploys**.

### Part A — Reading History

```text
Test:
  #120  commit a111111  Successful
  #124  commit b222222  Successful

Staging:
  #121  commit a111111  Successful
  #125  commit b222222  Failed

Production:
  #118  commit z999999  Successful
  #123  commit a111111  Paused (manual step not run yet)
```

Answer: (1) Which commit is Test's latest Successful? (2) Has Staging confirmed `b222222` runs successfully? (3) Has Production updated to `a111111`? (4) Which link should you inspect to investigate Staging #125? (5) Does a Jira issue appearing in Test #124 prove it was released to customers?

### Part B — Evidence Table Template

| Environment | Latest record | Last Successful | Commit | Pipeline URL | Health | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| Test | ... | ... | ... | ... | ... | ... |
| Staging | ... | ... | ... | ... | ... | ... |
| Production | ... | ... | ... | ... | ... | ... |

Fill only factual observations. If links, health, or actors are missing, enter **"unverified"**—never fabricate values.

### Part C — Writing a Status Report

A PR was merged and tests passed, yet Production is still running an older version. Write 5–8 sentences explaining how you would inspect **Deployments dashboard, history/summary, pipeline logs, PR Deployments, Jira, and the version endpoint**, pointing out the limits of each source.

### Part D — Self-Check Questions

1. Is the `deployment` property required to record a deployment, or is the step name enough?
2. How does Settings → Deployments differ from the Deployments dashboard?
3. What does selecting an environment name let you inspect?
4. What does clicking the pipeline number let you inspect?
5. Is a file diff always present on the first deployment?
6. Does Successful guarantee runtime has no errors?
7. Is PR deployment status tracked **by commit and environment** or by branch?
8. When redeploying an old version via Bitbucket's button, how can newer PR statuses change?
9. When should you **NOT** click Redeploy even if the button is enabled?
10. Does Paused mean deployment finished?
11. What are the prerequisites for a Jira issue to link to a deployment?
12. Why is an artifact digest needed alongside the commit SHA?

**Hints:** (1) `deployment` is required; (2) configuration vs. tracking; (3) environment-specific history; (4) run/steps/logs; (5) no; (6) no; (7) commit and environment; (8) clears status for PRs no longer deployed; (9) unverified last-known-good, data, permissions, and artifacts; (10) no; (11) integration + valid issue key; (12) one SHA does not necessarily yield identical binaries across builds.

## 18. Checklist Before Declaring "Released"

- [ ] Right repository, environment, and deployment step/stage.
- [ ] Know whether **latest deployment** and **last successful deployment** differ.
- [ ] Have summary URL, build number, commit SHA, timestamp, and initiator.
- [ ] Inspected commit list/diff and understood cases where diff is empty.
- [ ] Opened step logs and verified the script actually deployed rather than just `echo`.
- [ ] Reconciled running version/digest with the tested artifact.
- [ ] Post-deploy health, readiness, smoke tests, and monitoring within thresholds.
- [ ] Linked PR, code review, approvals, merge checks, and Jira when used.
- [ ] Did not treat Paused/In progress as completed deployments.
- [ ] Evaluated Redeploy/rollback for permissions, retention, and data compatibility.
- [ ] Tickets/logs/links leak no secrets or sensitive details.
- [ ] Report separates **observations**, **conclusions**, **risks**, and **next steps**.

## 19. Official Atlassian Documentation

- [Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/): environments, dashboard, history, summary, diff, Jira, Redeploy, and concurrency.
- [Track deployment status on pull requests](https://support.atlassian.com/bitbucket-cloud/docs/track-deployment-status-on-pull-requests/): prerequisites, Deployments column, commit/environment tracking, and redeploy limits.
- [View your pipeline](https://support.atlassian.com/bitbucket-cloud/docs/view-your-pipeline/): statuses, pipeline results, and step logs.
- [Bitbucket deployment guidelines](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-deployment-guidelines/): Test/Staging/Production, verification flows, and feature flags.
- [Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/): `deployment`, `trigger: manual`, stage/step settings.
- [Bitbucket Cloud Deployments REST API](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-deployments/): listing deployments, deployment details, and environments.
- [Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): secured deployment variables and secret handling.

## Summary

To track deployments reliably in Bitbucket Cloud, start from the **right environment**, open **Deployments dashboard → history → deployment summary** to verify **status, timestamp, initiator, commits, and changes since the prior release**. From there follow links to **Pipeline logs, PRs, and Jira**, reconciling against **actual runtime artifacts/versions and health monitoring**. Always distinguish **latest from last successful**, **Paused from completed**, and **Redeploy from verified rollback**. A good report does not merely say the pipeline is green—it proves **which change reached which environment, when, via which workflow, and how the target system is actually performing**.
