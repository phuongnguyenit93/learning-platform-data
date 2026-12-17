# Controlling Concurrent Deployments to the Same Environment

## Lesson Objectives

In the **COLLABORATION_BITBUCKET** module, learners have organized work using workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, and Bitbucket Pipelines. When a team automates releases, a change can pass all CI checks yet still cause an outage if **two pipelines deploy to the same environment at the same time**.

For example, pipeline A is upgrading the application on staging when pipeline B starts pushing a different version to that very same staging environment. Operations can overwrite container images, configurations, schemas, or infrastructure state. Bitbucket Cloud's **Deployment concurrency control** helps prevent multiple tracked deployments from running concurrently on the same deployment environment. However, this feature does not automatically choose the right version and does not replace deployment permissions.

After this lesson, you will be able to:

1. Explain race conditions and the risks of concurrent deployments.
2. Bind a step or stage to an environment using the YAML `deployment:` key.
3. Understand when Bitbucket pauses a second deployment and how to handle **Paused/Halted**.
4. Choose between a deployment step or a deployment stage to hold the lock over the proper scope.
5. Distinguish deployment locks, `concurrency-group`, runner capacity, manual approvals, and deployment permissions.
6. Verify commits/artifacts and the currently running version before Resume, Rerun, or Redeploy.
7. Monitor deployment history, handle stuck locks, and understand multi-repository coordination boundaries.
8. Practice using a **completely simulated sandbox** containing no production deployment scripts.

> **Scope:** This lesson applies to **Bitbucket Cloud Pipelines**, not Bitbucket Data Center. Workspace, repository, environment, branch, commit, and artifact names in examples are mocked. Commands like `echo`, `test`, and `sleep` merely simulate work; they do not deploy real software. Do not run contention examples against production environments or repositories with active releases.

## 1. Why Prevent Two Deployments from Running Simultaneously?

### 1.1. Race Conditions During Release

Suppose repository `team-platform/orders-api` has two changes:

- Pipeline A corresponds to commit `a1b2c3`, planning to deploy version `2.4.0` to staging.
- Pipeline B corresponds to commit `d4e5f6`, planning to deploy version `2.4.1` to **the same staging**.
- Pipeline A updates schema or config; B also alters the app and service routing.
- If both write at once, the final result can depend on **completion order** rather than approved order.

Common risks:

| Risk | Real-World Example |
| --- | --- |
| **Version overwrite** | Pipeline B finishes first, A finishes last and restores the older image |
| **Incompatibility** | B's service runs while A's migration has not finished yet |
| **Config conflict** | Two scripts concurrently update a ConfigMap, load balancer, or feature flag |
| **Artifact mix-up** | Deploy step picks up an artifact not tied to the reviewed commit |
| **Hard to audit** | Both pipelines report Successful, yet it is unclear which version is running |
| **Risky rollback** | Pipeline A rolls back while B has already applied newer changes |
| **Shared resource contention** | Two jobs concurrently run `terraform apply` against the same state |

**Concurrency locking** only prevents conflicts from simultaneous execution. It does not automatically guarantee proper release order, safe rollback, or reviewed code.

### 1.2. Not All Parallel Work Is Dangerous

- **Builds and unit tests** of two branches can run in parallel as long as they do not write to shared resources.
- **Deploying to staging and test** can occur in parallel if the two environments are truly independent.
- **Two deployments to staging** generally need to run sequentially.
- **Two pipelines deploying to differently named environments that point to the same cluster/database** can still collide without an extra coordination layer.

Distinguishing a **Bitbucket environment name** from **actual physical resources** is foundational to proper configuration.

## 2. The Deployment Concurrency Control Model

### 2.1. One Deployment In Progress per Tracked Environment

Per Atlassian, Bitbucket Deployments checks the environment before starting a step/stage that declares a deployment:

1. Pipeline A reaches a step/stage with `deployment: staging`.
2. If staging has no deployment in progress, A starts.
3. Pipeline B also reaches `deployment: staging` while A is still deploying.
4. B is **Paused/Halted**; B's deploy step does not overlap A.
5. A completes and the environment no longer has a deployment in progress.
6. An authorized user can **Resume B at the paused step** or **Rerun the whole pipeline** after re-verifying version and policy.

Bitbucket does not promise to pick "the next deployment should be B" by commit number or release order. Do not mistake the lock for a business-aware release queue.

### 2.2. Flow Diagram

~~~mermaid
flowchart TD
    A["Pipeline A reaches deployment staging"] --> B{"Staging already has an active deployment?"}
    B -->|"No"| C["A starts and holds environment lock"]
    C --> D["Deploy + verify"]
    D --> E["A finishes / lock released"]
    F["Pipeline B also reaches staging"] --> G{"Is A still deploying?"}
    G -->|"Yes"| H["B Paused/Halted"]
    H --> I["Operator checks commit,<br/>artifact, permissions, and history"]
    E --> I
    I --> J{"Is B still a valid release?"}
    J -->|"Yes"| K["Resume B or approved rerun"]
    J -->|"No"| L["Do not deploy older version;<br/>handle per release plan"]
~~~

~~~text
Time ────────────────────────────────────────────────────────▶

Pipeline A  Build ✓   Deploy staging [==========]  Successful
Pipeline B  Build ✓   Paused ----------- waits for operator -> Resume?

Environment staging
             Only one tracked deployment in progress.
~~~

### 2.3. The `deployment` Property Is the Key Signal

For Bitbucket to track deployments per environment, the step or stage must declare:

~~~yaml
- step:
    name: Simulate deployment
    deployment: staging
    script:
      - echo "Only a sandbox demonstration"
~~~

Running `sh deploy.sh` **without `deployment:` metadata** does not make that script a tracked Bitbucket Deployment. Without the declaration, do not expect Deployments locking or history to automatically recognize which environment the script modifies.

Documentation also describes the `environment:` key for environment context/variables under newer capabilities. **Do not assume `environment:` and `deployment:` are interchangeable for deployment tracking and concurrency control**; in this lesson we explicitly use `deployment:`.

### 2.4. Paused Does Not Mean the Build Failed

A pipeline can be Paused because:

- Another deployment is running in the environment.
- It is waiting on a manual step/stage.
- Deployment permissions require an authorized user's approval.
- The system is waiting on an operational condition.

**Paused is not Successful**, nor does it prove deployment started. Open step details, read the exact message, and check environment history.

## 3. Preparing an Environment in the Repository

### 3.1. Prerequisites

Practice in a repository `team-platform/deployment-lab`:

- Pipelines enabled.
- Non-empty `README.md` file present.
- Write access to commit and run custom pipelines.
- Administrator available to add a test environment.
- Workspace has sufficient build minutes for two simulated runs.
- Exercise steps contain **no** tokens, cluster endpoints, deployment credentials, or real data.
- Never use production environments or runners.

If you lack admin access, simply walk through the process and complete the simulation on paper. Do not request expanded privileges just to finish an exercise.

### 3.2. Creating a Dedicated Sandbox Environment

1. Open the repository in Bitbucket Cloud.
2. Select **More actions (…) → Settings**, then locate **Pipelines → Deployments**.
3. Check existing environments. Bitbucket typically creates three default environments of types **Test**, **Staging**, and **Production** when Pipelines is enabled.
4. Create a new environment named **`sandbox-lock`** under type **Test**.
5. Do not attach real environment credentials, secrets, or endpoints to `sandbox-lock`.
6. Record the exact **environment name**; YAML must use this exact value.
7. Confirm permissions and environment type ordering if the pipeline uses multiple types.

**Environment type** organizes and displays groups. When one pipeline deploys across multiple types, Atlassian requires ordering **Test → Staging → Production**. Never assume a Production-type environment is protected merely because it sits under the Production group.

### 3.3. Recording Metadata Safely

| Field | Example |
| --- | --- |
| Workspace/repo | `team-platform/deployment-lab` |
| Environment | `sandbox-lock` |
| Environment type | Test |
| YAML branch | `feature/concurrent-deploy-lab` |
| Pipeline type | Custom |
| Pipeline run | Build number and Pipelines URL |
| Commit | Full Git SHA |
| Operator | Person triggering Run/Resume |
| Outcome | Successful, Failed, Paused, Stopped |

Never enter API tokens, passwords, or Secured deployment variable values into tracking tables.

## 4. First YAML Exercise: Simulating Two Competing Pipelines

### 4.1. Safe Configuration

Create `bitbucket-pipelines.yml` at the **sandbox repository root**:

~~~yaml
image: alpine:3.22

pipelines:
  custom:
    simulate-lock:
      - step:
          name: Preflight
          script:
            - test -s README.md
            - echo "Sandbox input is valid"

      - step:
          name: Simulated deployment
          deployment: sandbox-lock
          script:
            - echo "Deployment simulation for $BITBUCKET_COMMIT"
            - echo "No real cloud or database action"
            - sleep 75
            - echo "Simulation complete"
~~~

Explanation:

- `custom.simulate-lock` creates a run only when invoked manually/scheduled/via configured advanced triggers; it does not auto-run on normal pushes.
- `Preflight` validates the sandbox file before deployment.
- `deployment: sandbox-lock` connects the step to Bitbucket Deployments.
- `sleep 75` simulates ongoing work long enough for the learner to start a second run.
- No real deploy commands exist; however, Bitbucket still **records simulated deployment history** due to deployment metadata.
- `sleep` consumes build minutes, so run only as many trials as needed in the sandbox.

### 4.2. Executing Two Runs

1. Commit the YAML on your practice branch.
2. Open repository → **Pipelines → Run pipeline**.
3. Select the practice branch and custom pipeline `simulate-lock`.
4. Click Run to start **Pipeline A**.
5. Open run A and confirm `Simulated deployment` has started.
6. While A is still sleeping, run **simulate-lock** again to start **Pipeline B**.
7. Open run B and watch `Preflight` and the deployment step.
8. Confirm B's deployment step becomes **Paused/Halted** because `sandbox-lock` already has a deployment in progress.
9. Once A finishes, inspect history and environment status.
10. After confirming B is still a valid test run, use **Resume** on B's step or an appropriate **Rerun** option.
11. Record URLs, commit hashes, build numbers, and statuses of both runs.

**Important:** If B paused due to permissions or a manual step rather than concurrency, do not record it as a lock test result. Read the UI message.

### 4.3. Expected Results

| Time | Pipeline A | Pipeline B |
| --- | --- | --- |
| A enters deployment | In progress | Not created yet |
| B reaches deployment | In progress | Paused/Halted |
| A completes | Successful | Awaiting review/Resume |
| B validly resumed | Successful | In progress |
| B completes | Successful | Successful |

Throughout the exercise, **no two tracked deployments ran concurrently on `sandbox-lock` at the same time**.

### 4.4. Conditions for Reliable Reproduction

Keep in mind:

- A must actually be inside the deployment step when B arrives.
- If the workspace is out of quota or capacity, B might wait on **runner/queue** before hitting the lock.
- If A finishes before B arrives, no contention occurs to observe.
- If YAML names the wrong environment, B will not share the same lock.
- If sandbox env permissions are restricted, B may pause for **permissions**.

Never modify a production repository just to "keep A running longer". Adjust `sleep` reasonably in the sandbox or walk through a timeline exercise.

## 5. Hold the Lock in One Step or Across a Deployment Stage?

### 5.1. Single Deploy Step

When a pipeline performs one short update, `deployment:` on a step can suffice:

~~~yaml
pipelines:
  custom:
    one-step-rollout:
      - step:
          name: One short sandbox deploy
          deployment: sandbox-lock
          script:
            - echo "Simulate one deployment action"
            - sleep 20
~~~

The deployment lock spans the tracked activity. If critical verification runs **after** this step outside the deployment, do not assume the lock continues protecting the entire verification window.

### 5.2. Problem When Separating Deploy and Smoke Tests

Example:

~~~yaml
pipelines:
  custom:
    separated-check:
      - step:
          name: Update sandbox
          deployment: sandbox-lock
          script:
            - echo "Update"

      - step:
          name: Long smoke test outside deployment
          script:
            - sleep 60
            - test -s README.md
~~~

While the second smoke-test step runs, another pipeline can enter the environment as soon as the earlier deployment step finished. If smoke tests require an unchanging environment version, this split design is unsuitable.

### 5.3. Deployment Stage Holds the Lock Across Multiple Steps

Use `stage` with `deployment:` to group parts that must execute exclusively:

~~~yaml
image: alpine:3.22

pipelines:
  custom:
    rollout-and-check:
      - step:
          name: Prepare input
          script:
            - test -s README.md

      - stage:
          name: Protected sandbox rollout
          deployment: sandbox-lock
          steps:
            - step:
                name: Simulate rollout
                script:
                  - echo "Applying sandbox change"

            - step:
                name: Simulate verification
                script:
                  - sleep 30
                  - test -s README.md
                  - echo "Sandbox verification passed"
~~~

Per **Stage options**, a deployment stage **holds the environment lock across all steps in the stage** and shares deployment variables. This structure is ideal when deployment and smoke tests must observe a consistent environment state.

### 5.4. Stage Limitations

- Cannot contain `parallel` steps inside the stage.
- Cannot contain individual **manual child steps** inside; if the whole group needs approval, put `trigger: manual` on the **stage**.
- Cannot set individual conditions per step; place conditions on the stage.
- Child steps must not override properties defined on the stage.
- Rerunning part of a deployment stage still requires **unexpired artifacts** and may be blocked if a newer deployment occurred on the same environment.

Therefore, do not split a deployment into separate standalone steps just for log readability if they need a continuous lock through verification.

## 6. `concurrency-group` Is a Different Mechanism

### 6.1. Limiting Concurrent Execution of Steps in the Same Group

Bitbucket Pipelines supports `concurrency-group` on a **step**. Steps sharing the same group name run sequentially; documentation describes waiting steps running in **FIFO** arrival order.

Example of steps using shared test fixtures:

~~~yaml
image: alpine:3.22

pipelines:
  default:
    - step:
        name: Serialize shared fixture access
        concurrency-group: shared-sandbox-fixture
        script:
          - echo "Use a shared sandbox resource"
          - sleep 20
          - test -s README.md
~~~

If multiple pipelines reach this step together, they queue under `shared-sandbox-fixture` instead of hitting the resource concurrently.

### 6.2. Differences Between the Two Mechanisms

| Criterion | Deployment concurrency | `concurrency-group` |
| --- | --- | --- |
| Coordination unit | Deployment environment | Group of steps sharing a group name |
| Declaration | `deployment: sandbox-lock` | `concurrency-group: shared-sandbox-fixture` |
| YAML level | Step or stage | Step |
| When busy | Next deployment is Paused/Halted | Same-group steps wait in FIFO order |
| Deployments history | Records tracked deployments | Does not appear unless `deployment:` is also set |
| Purpose | Prevent 2 concurrent deploys to the same environment | Prevent steps from concurrently accessing a shared resource |
| Picks release version? | No | No |
| Replaces deploy permissions? | No | No |

**Do not confuse them:** Deployment concurrency is not documented as a FIFO queue that automatically runs every older queued deployment. For Paused deployments, operators inspect and decide Resume/Rerun via the UI.

### 6.3. Should Both Be Used?

Yes, if a non-deployment step also needs exclusive resource access. However:

1. Define the deployment stage lock scope first.
2. Do not add extra locks if no distinct shared resource exists.
3. Name groups consistently and assign clear owners.
4. Avoid acquiring multiple locks in inconsistent orders that complicate waiting.
5. Never assume `concurrency-group` is a **distributed lock** protecting systems outside Bitbucket.

In most workflows where one repository deploys to one environment, `deployment:` on a stage is the primary mechanism, with `concurrency-group` added only when genuinely needed.

## 7. Manual Stages and Deployment Permissions

### 7.1. A Manual Step Is a Human Decision, Not a Lock

A pipeline can require an authorized person to confirm before pushing an artifact to staging:

~~~yaml
image: alpine:3.22

pipelines:
  branches:
    main:
      - step:
          name: Validate release input
          script:
            - test -s README.md

      - stage:
          name: Approve sandbox rollout
          trigger: manual
          deployment: staging
          steps:
            - step:
                name: Simulation
                script:
                  - echo "Authorized staging simulation"
            - step:
                name: Verify
                script:
                  - test -s README.md
~~~

Here, the **manual stage** waits for user action; once started, the deployment stage still obeys concurrency control on `staging`. Clicking Run **cannot make two overlapping deployments valid**.

A manual step/stage cannot be the first element of a pipeline. If the entire pipeline should run only on demand, use `pipelines.custom`.

### 7.2. Deployment Permissions Control Who May Deploy

On **Bitbucket Cloud Premium**, repository admins can restrict deploy permissions by user/group, branch, and related policies:

1. Open repository → **Settings → Pipelines → Deployments**.
2. Select an environment.
3. Check **Deployment permissions** and related branch restrictions.
4. Grant access only to the appropriate release group.
5. Verify operators still need **Write access** to run pipelines; Read-only users listed in deployment permissions cannot click Run on their own.
6. Confirm that even scheduled and automated pipelines can be Paused/Halted by deployment permissions per Atlassian docs.

**Deployment permissions answer "who may deploy", whereas concurrency answers "when deployment can run without colliding in the environment".** Never substitute one for the other.

### 7.3. When Does Paused Appear?

| Cause | Indicator | Proper Procedure |
| --- | --- | --- |
| Another deployment running | Message says environment is busy | Check history, evaluate release, then Resume/Rerun |
| Manual stage awaiting Run | Stage has `trigger: manual` | Authorized user confirms and starts it |
| Deployment permissions unmet | User/branch unauthorized or approver needed | Check deployment permissions |
| Runner/step cannot execute yet | Queue/capacity or other resource wait | Read logs/runner status; do not assume it is a lock |
| Possible stuck lock | UI shows busy with no visible active run | Collect evidence and contact Atlassian Support |

Read the message on the **exact step** in the Pipeline result view. Never lump every Paused state together as a concurrency lock.

## 8. Why Verify the Version Before Clicking Resume?

### 8.1. Locks Prevent Time Overlap, Not Downward Overwrites

~~~text
09:00  Pipeline A, commit A, version 3.0.0 starts deploying
09:01  Pipeline B, commit B, version 3.0.1 is Paused
09:05  A completes
09:08  Pipeline C deploys version 3.0.2 successfully
09:10  B is still Paused; operator sees the Resume button
~~~

Clicking Resume on B without checking could unintentionally downgrade the environment **from 3.0.2 back to 3.0.1**. The end of time contention **does not mean** B is still the version that should go live.

### 8.2. Pre-Resume Checklist for Stale Runs

- Are you viewing the right workspace, repo, and environment?
- Which commit hash does the Paused run belong to?
- Which commit built the artifact, and is the digest/tag immutable?
- Which version is the environment currently running?
- Did a newer deployment occur after this run was Paused?
- Has this release been approved by reviewers and operators?
- Were there schema migrations or data changes making a downgrade unsafe?
- Are artifacts, deployment variables, and operator permissions still valid?
- Is any external system outside Bitbucket deploying to the same resource?
- If the older version is obsolete, can you **decline to Resume** and document the decision?

### 8.3. Distinguishing Resume, Rerun, Redeploy, and Rollback

| Action | Meaning | Risks to Evaluate |
| --- | --- | --- |
| **Resume** | Continue a Paused/Halted pipeline step | Waiting build may be stale |
| **Rerun whole pipeline** | Restart the pipeline from the beginning | May rebuild a different artifact or repeat migrations/deploys |
| **Redeploy** | Re-run a completed deployment using Bitbucket's feature | Expired artifacts, changed permissions, older version |
| **Rollback** | Restore a chosen healthy state/release | Data, schema compatibility, and recovery plan |

Never treat **Redeploy** as a complete rollback button for every service. Database migrations, feature flags, and external state need dedicated handling.

### 8.4. How Artifacts Affect Resumption

Atlassian notes that Redeploy / rerunning a deployment stage involves conditions such as:

- Relevant artifacts **have not expired**.
- Deployment permissions permit the action.
- Continuing an incomplete stage can be **blocked if a newer deployment has already occurred** in the environment.
- Operators must confirm the right release and that no active deployment is running.

For application pipelines, prefer **build once and promote the same tested artifact** across environments. If Rerun whole pipeline re-fetches dependencies from mutable tags, the new build may differ from the original approved artifact.

## 9. Environments Shared Across Multiple Repositories or CD Tools

### 9.1. One Cluster Can Have Multiple Deployment Paths

~~~text
Repository A / deployment production ──────┐
Repository B / deployment production ──────┼──▶ Shared Kubernetes / database
Jenkins / Argo CD / manual operations ─────┘
~~~

Multiple repositories can define environments with the same name, yet **you must not assume** a global lock spans the entire cluster. External CD tools also do not participate in Bitbucket-managed deployment locks.

If an organization updates one environment through multiple paths, establish a **single coordinating source of truth** or enforce locks/queues in the deployment orchestrator layer.

### 9.2. Additional Measures When Lock Scope Is Insufficient

- GitOps with a single controller reconciling desired state.
- Shared release queue per cluster or service.
- Distributed lock with leases, timeouts, and stale-lock handling.
- IAM blocking unapproved deployment paths.
- Version checks/fencing tokens preventing stale actors from overwriting newer ones.
- Artifact promotion and signed/reproducible releases.
- Clear branch/PR rules and change approvals.

Never remove `deployment:` from YAML to "dodge" a busy lock so another script can push to production. That destroys audit trails and invites dangerous race conditions.

### 9.3. Runner Capacity Is Not an Environment Lock

Self-hosted runners have `runs-on` labels and bounded job concurrency, yet:

- Two different runners can still deploy to the same database concurrently.
- An idle runner does not mean an environment is idle.
- A step without `deployment:` can still invoke deploy scripts.
- A `production` runner label is not a permission or approval boundary.

Keep capacity, deployment locking, and access control separate.

## 10. Monitoring via the Deployments Dashboard

### 10.1. Inspecting History

1. Open **Repository → Deployments**.
2. Select an environment, e.g., `staging`.
3. Inspect the active deployment, previous deployment, and history.
4. Click a deployment to view the **deployment summary**, pipeline number, logs, and commits.
5. Check who triggered a manual step if applicable.
6. Compare commit list/diff where provided by the UI.
7. Verify the target system: health/version endpoints, error rate, and telemetry.

Per docs, a deployment summary can provide:

| Information | Purpose |
| --- | --- |
| Environment | Identifies what is being changed |
| Previous deployment | Shows prior release state |
| Status | In progress / Successful / Failed ... |
| Initiator | Who triggered a manual deployment |
| Timestamp | Correlates with other events |
| Commits & diff | Inspects changes shipped to the environment |
| Pipeline number/link | Opens the exact run and logs |
| Jira issue links | Cross-references work items |

A `Successful` pipeline **does not prove** the cluster is running the right version if scripts ignored errors or health checks were incomplete.

### 10.2. Sample Release Log Entry

~~~text
Repository: team-platform/orders-api
Environment: staging
Run: #402 (internal URL)
Commit SHA: d4e5f6... (record real hash)
Artifact digest: sha256:... (record permitted value)
Status: Paused, another deployment was in progress
Blocking run: #401
Current deployed version: 3.0.0
Decision: Do not resume until version/approval verified
Operator: release team member
Smoke test evidence: dashboard/run link
~~~

Never record API tokens, cloud credentials, or Secured variable values in release records.

## 11. Handling Stuck Environment Locks

### 11.1. Symptoms

Atlassian documents support errors such as:

~~~text
Another pipeline is currently deploying to the '<environment>'
environment.
~~~

Sometimes the UI reports an environment is deploying even though **no active deployment is visible**. Technically, a deployment acquires an environment lock before running and releases it on completion. In rare system failures, the lock may fail to release as expected.

### 11.2. Safe Runbook

1. Record the exact message, environment, repository, run ID, and timestamp.
2. Open the **Deployments dashboard** and look for any In progress deployment.
3. Check **Pipelines history** and any Pending/Paused/Halted/Stopped runs.
4. Check for permission or manual-stage causes rather than assuming a stuck lock.
5. Check the target system to see whether a real deployment is still running.
6. If a valid deployment exists, coordinate with its owner; do not force-stop/delete without a plan.
7. If no run exists and a stale lock is suspected, gather links/logs and contact **Atlassian Support** per docs.
8. Once cleared, re-confirm artifact, commit, permissions, and current running version before Resuming.
9. Write a postmortem if the incident impacted releases.

Atlassian documentation notes stale locks may be cleared automatically after roughly **4 hours**, yet do not treat that as a fixed SLA or an excuse to skip incident investigation. For critical deployments, follow official support channels.

### 11.3. Actions to Avoid

- Do not delete the production environment just to reset a lock.
- Do not rename the environment in YAML to bypass the lock.
- Do not strip `deployment:` so scripts run concurrently.
- Do not disable deployment permissions, branch restrictions, or merge checks.
- Do not deploy from a personal laptop to "rescue" a pipeline without approval.
- Do not re-run migrations or non-idempotent writes without assessing side effects.

## 12. Security and Release Governance

### 12.1. Each Mechanism Answers One Question

| Question | Safeguard |
| --- | --- |
| Who can modify source/YAML? | Repository permissions, branch restrictions, PR review |
| Did build/scan pass? | Pipelines CI, status, merge checks |
| Who is authorized to release? | Deployment permissions, approvals, Write access |
| Is another deployment running in the environment? | Deployment concurrency control |
| Do multiple test steps share a resource? | `concurrency-group` when appropriate |
| Can external tools deploy outside Bitbucket? | IAM/orchestrator/external locks |
| Did the deploy succeed operationally? | Health checks, version endpoints, telemetry |
| Can failures be rolled back? | Runbooks, artifacts, compatibility, backups |

Good design never relies on a single button to guard every layer.

### 12.2. Credentials and Environment Variables

- Use environment-scoped **deployment variables** instead of exposing production tokens to all jobs.
- Mark Secured, restrict admin access, and control which branches can deploy.
- Prefer OIDC/short-lived credentials where supported by target systems.
- Never print secrets via `env`, `printenv`, or `set -x`.
- Never let unreviewed PR code access production environments.
- Ensure self-hosted runners hold only required network/host privileges.
- Never expose unauthenticated webhooks that create policy-bypassing deploy paths.

### 12.3. Release Ordering

Concurrency locks do not enforce release order. Teams should enforce:

1. Build artifacts with immutable versions/hashes.
2. Review and merge under branch policy.
3. Promote tested artifacts without arbitrary rebuilds.
4. Check which version the environment currently runs.
5. Release only approved versions in valid order.
6. Verify health and audit history post-deploy.
7. Triage paused older runs rather than letting anyone click Resume blindly.

## 13. Troubleshooting Common Issues

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Two deploy shell scripts run simultaneously | `deployment:` not declared | Attach to step/stage with the right environment |
| Pipeline B Paused | Pipeline A currently deploying that environment | Check history; wait for A, then evaluate B |
| B remains Paused after A finishes | Requires UI/policy Resume | Verify version/permissions before acting |
| Paused with no active deployment visible | Manual stage or deployment permissions | Read the exact message on the run |
| Deploy and smoke test interrupted by another release | Smoke test outside deployment step scope | Use a deployment stage holding lock across steps |
| Two repos overwrite the same cluster concurrently | Bitbucket lock does not coordinate across repos/external tools | Use an orchestrator or global coordination |
| Step waits due to `concurrency-group` | Another step in the same group is running | Check group name and FIFO queue |
| Job waits though env is idle | Runner/queue/quota lacks capacity | Check runners and usage |
| Green PR yet deploy blocked | Build pass does not replace approvals/locks | Check deployment permissions and environment |
| Missing deployment history | YAML lacks tracked `deployment:` | Fix metadata and verify revision |
| Cannot resume an old stage | Expired artifact or newer deploy occurred | Triage run; consider deploying the proper release |
| Redeployed old version over newer one | Skipped version check | Stop, evaluate compatibility and approval |
| Lock reports busy with no run | Possible stale lock | Gather evidence, contact Support |
| YAML wrong environment name | Name mismatches configuration | Compare Deployment settings and YAML |
| YAML wrong deployment type order | Staging/Production before Test | Order Test → Staging → Production |
| Secret exposed in logs | Unsafe logging or shell tracing | Revoke/rotate and run incident review |
| Deployment Successful yet app fails | Script lacks exit/health checks | Add smoke tests, telemetry, and rollback |

## 14. Lab A — Verifying Two Deployments Do Not Overlap

### Setup

Use **sandbox only**: repository with README, Test environment named `sandbox-lock`, Pipelines enabled, Write access, and sufficient build minutes for two runs.

### Steps

1. Create branch `feature/deploy-lock-lab`.
2. Commit the `simulate-lock` YAML from Section 4.
3. Trigger run A; record build number and commit hash.
4. Wait for A's deployment step to begin.
5. Trigger run B from the same YAML and branch.
6. Confirm B is Paused/Halted because the environment has an active deployment.
7. After A finishes, inspect environment history.
8. Confirm B is still valid, then Resume in sandbox if permitted.
9. Record B's completion status and timestamp.
10. Do not run cloud deploy commands or alter real environments.

### Results Table

| Field | Run A | Run B |
| --- | --- | --- |
| Build number | Fill observed | Fill observed |
| Commit hash | Fill observed | Fill observed |
| Environment | `sandbox-lock` | `sandbox-lock` |
| While A deploys | In progress | Paused |
| When A finishes | Successful | Not automatically assumed safe to deploy |
| After valid Resume of B | Not running | In progress → Successful |

**Passing criteria:** Understand the single-deployment-in-progress mechanism, accurately identify the cause of Paused, and prove artifacts/commits are verified before Resume.

## 15. Lab B — Step vs. Stage

1. Run `one-step-rollout` YAML and observe the step ending before non-deployment steps.
2. Run `rollout-and-check` YAML and observe both rollout and smoke tests inside the stage.
3. Trigger another run for the same environment while the first stage is running.
4. Explain why holding the lock across multiple steps in a stage matters.
5. Compare with a step using `concurrency-group`: later steps wait FIFO, yet create no deployment history without `deployment:`.
6. Finish all sandbox runs cleanly.

**Question:** Should a health check requiring an unchanging environment state be inside or outside a deployment stage? If a read-only check takes hours, what are the benefits and risks of holding the lock that long?

## 16. Lab C — Stale Release Paused (Tabletop Exercise)

~~~text
Repo: team-platform/orders-api
Environment: staging

10:00  Pipeline #401 / commit A / version 3.0.0 deploying
10:02  Pipeline #402 / commit B / version 3.0.1 Paused
10:05  Pipeline #401 finishes
10:08  Pipeline #403 / commit C / version 3.0.2 deployed successfully
10:15  Pipeline #402 is still Paused
~~~

Answer in order:

1. Which version is the environment actually running?
2. Is version 3.0.1 still in the release plan?
3. If someone clicks Resume on #402, what could happen?
4. Has commit B passed review, merge checks, and rollback approval?
5. Are there migrations/compatibility issues making a rollback to B unsafe?
6. If deciding not to deploy B, how should the old run be recorded and handled?
7. If a rollback is truly needed, who approves, which artifacts are used, and what monitoring is mandatory?

**Conclusion:** A Paused run does not gain permission to deploy simply because the lock became free.

## 17. Self-Check Questions

1. What is a race condition when two pipelines deploy to one environment simultaneously?
2. Which YAML key declares a tracked deployment on a step/stage?
3. What does Bitbucket do when B arrives at staging while A is still deploying?
4. Is B guaranteed to auto-run right after A? Why or why not?
5. What other causes can produce a Paused status?
6. How does a deployment stage differ from a step in lock duration?
7. Why should smoke tests depending on stable environment state not be placed outside the deployment stage?
8. At what YAML level is `concurrency-group` declared, and under what rule do steps wait?
9. Why does `concurrency-group` not automatically create deployment history?
10. What do deployment permissions control?
11. Does runner capacity guarantee exclusive environment access?
12. Do two repos with identically named environments automatically share a cluster lock?
13. When B is Paused and C deployed a newer version, why stop before Resuming B?
14. How does Resume differ from rerunning the whole pipeline?
15. Is Redeploy automatically a complete database rollback?
16. Why is recording an artifact digest more important than recording only a branch name?
17. Can Bitbucket report Successful while the app still runs defectively?
18. When an environment reports the lock busy with no visible run, what should you do?
19. Why should you never delete an environment or strip `deployment:` to bypass a lock?
20. When is a distributed lock or orchestrator outside Bitbucket needed?

### Core Answer Hints

- **Q2:** `deployment: ENVIRONMENT_NAME`.
- **Q3:** B is Paused/Halted while the environment has a deployment in progress.
- **Q4:** Not by default; inspect and Resume/Rerun per procedure.
- **Q6:** A deployment stage holds the lock across multiple steps inside the stage.
- **Q8:** Step level; steps in the same group wait in FIFO order.
- **Q10:** Who/which branches may deploy—distinct from concurrency control.
- **Q12:** No; never assume a global lock across repositories/tools.
- **Q13:** B could overwrite C with an older version.
- **Q15:** No; data, migrations, and recovery plans must be assessed.
- **Q18:** Inspect history and permissions; if a stale lock is suspected, contact Atlassian Support.

## 18. Pre-Deployment Checklist

- [ ] Confirmed exact workspace/repository and environment.
- [ ] YAML declares `deployment:` for portions needing Bitbucket tracking.
- [ ] Steps needing exclusive access are grouped inside a deployment stage where appropriate.
- [ ] Did not confuse `concurrency-group`, runner capacity, or manual steps with a deployment lock.
- [ ] Verified no deployment is currently running in the target environment.
- [ ] Reviewed any remaining Paused pipelines and their versions.
- [ ] Verified PR reviews, approvals, merge checks, and branch restrictions.
- [ ] Only authorized users/branches have deployment permissions.
- [ ] Artifacts have clear commit SHAs/digests and have not expired.
- [ ] No external CD tool writes to the same resource unaware of Bitbucket's lock.
- [ ] Post-deploy smoke tests, health/version checks, and telemetry in place.
- [ ] Runbook exists for Paused pipelines, failed stages, or stuck environment locks.
- [ ] No bypassing via deleting environments or omitting `deployment:`.
- [ ] Rerun/Redeploy/Rollback evaluated for impact and idempotency.
- [ ] No secrets placed in YAML, logs, PRs, or tickets.
- [ ] Practiced in sandbox; simulation examples never run on production.

## Official References

- [Atlassian — Deployment concurrency control](https://support.atlassian.com/bitbucket-cloud/docs/deployment-concurrency-control/): one deployment in progress per environment; subsequent pipelines Paused and eligible for Resume/Rerun.
- [Atlassian — Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/): creating environments, YAML `deployment:`, dashboard, history, and redeploy.
- [Atlassian — Stage options](https://support.atlassian.com/bitbucket-cloud/docs/stage-options/): deployment stages hold environment locks across multiple steps and limitations.
- [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/): `deployment`, `concurrency-group`, and step configuration.
- [Atlassian — Set custom deployment permissions](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/): user/group/branch permissions and impact on automatic pipelines.
- [Atlassian — View your pipeline](https://support.atlassian.com/bitbucket-cloud/docs/view-your-pipeline/): interpreting Paused status, logs, and rerun actions.
- [Atlassian — Bitbucket deployment guidelines](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-deployment-guidelines/): artifact promotion and controlled deployment practices.
- [Atlassian — Pipeline reports environment is busy with no running deployment](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-pipeline-error-pipeline-is-currently-deploying-to-the-environment-name-environment-but-there-is-no-running-pipeline/): diagnosing unreleased locks and support steps.
- [Atlassian — Limitations of Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/limitations-of-bitbucket-pipelines/): build minute/concurrency capacity limits.
- [Atlassian — Parallel step options](https://support.atlassian.com/bitbucket-cloud/docs/parallel-step-options/): running independent steps concurrently with deployment locking.

> **Key takeaway:** **One tracked deployment in progress per environment** reduces release conflicts; however, **Paused is not Approval**, **Resume does not pick the right release**, and **Bitbucket locks do not replace external coordination**. Before every deployment, verify exact commit, artifact, environment state, permissions, and release plan.
