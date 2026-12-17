# Deployment Permissions Control and Manual Approval Gates

## 1. Lesson Objectives

In Bitbucket Cloud, development teams use workspaces, Git repositories, branches, pull requests (PRs), code reviews, and Bitbucket Pipelines to take code from development to testing and release. A successful pipeline run **does not automatically mean** a change is permitted to go to production. An organization must answer two separate questions: **who is authorized to trigger a deployment** and **when deployment is allowed to proceed**.

This lesson belongs to the **Deployment** chapter of the `COLLABORATION_BITBUCKET` module, focusing on **deployment permissions** and **manual approval gates** in Bitbucket Cloud Pipelines. After completing it, you will be able to:

- Distinguish repository Read access, Write/pipeline execution permissions, repository Admin permissions, and **per-environment deployment permissions**.
- Declare `deployment: staging` or `deployment: production` in `bitbucket-pipelines.yml` so Bitbucket tracks the corresponding environment.
- Add `trigger: manual` on a step or stage and understand the exact preconditions to proceed.
- Understand the limits of a manual gate: anyone with **repository Write** can click continue unless restricted by additional deployment permissions; a button click **does not by itself prove independent approval**.
- Configure **custom deployment permissions** for users/groups on **Bitbucket Premium**, and know how to restrict deployments by branch along with supported governance options.
- Safely use **deployment variables** to separate staging and production secrets.
- Ensure build/test and code review complete before release, keeping **the same artifact/revision** across environments where appropriate.
- Explain why a manual step may no longer be runnable once artifacts expire, or why a pipeline pauses due to another deployment.
- Read deployment history, identify who triggered a deployment, handle permission errors or paused workflows, and propose controlled rollbacks.

> **Scope:** Bitbucket **Cloud Pipelines and Deployments**; do not assume these menus/features apply directly to Bitbucket Data Center. Some controls regarding **who/which groups can deploy, branch restrictions, and environment governance policies** are only available on the **Premium plan**. UI layouts may change over time. Real deployment examples are templates only and **must not be run on production** without organization-vetted scripts, credentials, approvals, and recovery plans.

## 2. Three Questions to Separate Before Releasing

A code change passes through distinct control gates:

| Question | Related control | Why they do not replace each other |
| --- | --- | --- |
| **Is the code ready to merge?** | PR approvals, reviewers, build status, merge checks, branch restrictions | Being allowed to merge does not mean the production environment is ready for release. |
| **Has the pipeline met conditions to run the next step?** | Test/build steps, `trigger: manual`, and step/stage order | A manual step creates a pause point, but does not by itself restrict who can click it like a separate approver list. |
| **Who can actually push the artifact into production?** | Repository Write access, **deployment permissions**, branch/environment restrictions, and deployment account permissions | Someone who views PRs or has merge rights does not necessarily have deploy rights; conversely, an authorized deployer must still pass the other gates. |

Examples:

- Lan has **Write** permission on the repository and can open PRs, but is not in the production release group → Lan can run some pipelines, **cannot proceed with deployment** if production is properly restricted via deployment permissions.
- Minh is a code reviewer and can approve PRs, but only has **Read** → Minh cannot click to run a manual pipeline just by being a reviewer.
- Hoa belongs to the group authorized to deploy to production and has repository **Write** → Hoa still needs to verify build evidence, the exact commit/artifact, and the release window before letting the manual step run.
- An **automatic/scheduled** task targeting a restricted environment may pause awaiting an authorized user; do not assume scheduled runs bypass deployment permissions.

**Principle:** Deployment permissions must be treated as an **additional permission layer**, not inferred from merge rights, Jira visibility, or seeing a button in the UI.

## 3. Release Flow Model with an Approval Gate

```text
Feature branch --PR/code review--> main
      |                            |
      |                       Branch restrictions
      |                       + merge checks
      |                            |
      +----------------------------v
                          Pipelines: build/test
                              Unit / integration
                              SCA / quality checks
                                    |
                               BUILD PASS?
                               /        \
                             NO         YES
                             |           |
                         Stop & fix   Build artifact
                                         |
                                         v
                                 Deployment staging
                                 Smoke / QA checks
                                         |
                                MANUAL APPROVAL GATE
                                         |
                            Who can proceed? (Write)
                            In deployment ACL?
                            Correct commit/artifact?
                            Change window open?
                                         |
                                         v
                                Deployment production
                                  Health check
                                  Audit / rollback
```

**Controls belong to different systems:**

1. **PRs and merge checks** reside in the code integration workflow.
2. **Build/test and manual steps** are defined in `bitbucket-pipelines.yml`.
3. **Deployment environments and deploy permissions** are configured in **Repository settings → Pipelines → Deployments**.
4. **Credentials that actually mutate production** are provisioned separately by the cloud provider/cluster/secret manager; Bitbucket does not inherently possess those privileges.
5. **Business approval workflows** may require another person to verify tickets, system changes, and operational schedules; a manual step is merely the execution trigger point.

Never equate "merged" with "deployed": updating Git ref `main` and running a new version in production are two separate events.

## 4. Declaring and Managing Deployment Environments

### 4.1. Environments as Release Tracking Resources

Bitbucket Cloud Deployments has three basic **logical environment types**: **Test → Staging → Production**. When Pipelines is enabled, a repository typically gets these default environments; teams can add or rename environments within supported limits. Each environment has:

- A name and an **environment type**.
- Deployment history, status, and linked pipeline runs.
- Dedicated **Deployment variables** such as staging or production endpoints/secrets.
- Deployment permission restrictions on supported plans/features.
- Deployment checks and concurrency controls when configured.

In YAML, a step uses:

```yaml
- step:
    name: Deploy to staging
    deployment: staging
    script:
      - ./ci/deploy.sh staging
```

`deployment: staging` tells Bitbucket this step belongs to the environment named `staging`. It **does not automatically copy artifacts or deploy**; the declared script/pipe performs the action and requires appropriate credentials. If it only runs `echo "deployed"`, Bitbucket may track the step as a successful deployment even though actual infrastructure **did not change version**. Therefore, never apply a production deployment label to a mock step in a production repository.

### 4.2. Environment Ordering in YAML

When multiple deployment environments appear in one pipeline, Bitbucket requires adhering to the **type order**:

1. Test.
2. Staging.
3. Production.

A pipeline does not have to include all three types. Within one type, multiple distinct environments can be used per organizational setup.

Valid example:

```yaml
pipelines:
  branches:
    main:
      - step:
          name: Build and test
          script:
            - ./ci/build.sh
      - step:
          name: Deploy test
          deployment: test
          script:
            - ./ci/deploy.sh test
      - step:
          name: Deploy staging
          deployment: staging
          trigger: manual
          script:
            - ./ci/deploy.sh staging
      - step:
          name: Deploy production
          deployment: production
          trigger: manual
          script:
            - ./ci/deploy.sh production
```

**Example preconditions:** `./ci/build.sh` and `./ci/deploy.sh` are **hypothetical internal scripts** and are not created by this lesson. Learners must ensure they exist, are reviewed, and handle artifacts/revisions properly. Do not run this template verbatim on a real repository.

Declaring `deployment: production` does **not automatically enable** admin-only or release-group-only restrictions. Open the environment settings to confirm which policies are active.

### 4.3. Managing Environments in the UI

1. Open the repository in Bitbucket Cloud.
2. Select **More actions (…) → Settings**.
3. Under **Pipelines**, open **Deployments**.
4. Select the environment to manage, e.g., `Production`.
5. Check **name, environment type, deployment variables, and deployment permissions** available for your plan.
6. When adding a new environment, place it under the right Test/Staging/Production type and use the **exact name** in YAML.
7. Open the Deployments dashboard to read history and status for each environment.

The name in `deployment: ...` must match the **configured environment name**. The environment type controls ordering and display grouping, not which groups have access.

## 5. Permission Matrix: Read, Run Pipeline, Admin, and Deploy

| Role / Permission | What can they do? | What must NOT be assumed |
| --- | --- | --- |
| **Repository Read** | View code or permitted results | Cannot run manual pipelines with Read access alone. |
| **Repository Write** | Modify code within allowed scope; run/resume eligible manual pipelines | Does not automatically bypass deployment permissions restricting production. |
| **Repository Admin** | Administer repository and configure Deployments/Pipelines | Should not be the default for every releaser; least privilege still applies. |
| **Listed in deployment permissions** | Eligible to be evaluated for deploying to the selected environment | Without repository Write access, they **still cannot trigger deployments**. |
| **PR reviewer / merge approver** | Review code, approve, or merge within granted permissions | PR review/merge permissions do not become deploy permissions. |
| **Service account / cloud role** | Execute deployment APIs when holding valid credentials/scopes | Bitbucket permissions do not automatically grant permissions in Kubernetes, AWS, or target systems. |

**Combined rule:** When an environment is restricted with custom deployment permissions, the person clicking deploy needs **both repository pipeline execution rights (Write)** and **permission to deploy to that environment**. A Read-only user on the deployment allowlist still cannot click run themselves. Avoid granting Admin just so someone can execute a governed release action.

## 6. Deployment Permissions on Bitbucket Premium

### 6.1. Distinguishing Restriction Forms

In a repository's Deployments settings, teams may encounter:

- Restricting deployments to **admins only** via supported settings.
- Restricting deployments by **branch** so only trusted code sources like `main` reach production.
- **Custom deployment permissions**: only users/groups on the allowlist can trigger deployments to the environment.
- Other controls such as **deployment checks**, cloud role permissions, and external enterprise gates.

Per Atlassian documentation, **custom deployment permissions are exclusive to Bitbucket Premium**. Admin-only or branch-level deployment restrictions must also be verified against your current plan tier; do not assume they exist on Free/Standard.

**Do not mix them up:** Git branch restrictions control pushing/merging to branches; branch restrictions in **Deployments** control which branches are allowed to **deploy to an environment**. The two can reinforce the same policy, but neither replaces the other.

### 6.2. Configuring the Allowlist of Deployers

Prerequisites: Pipelines enabled, repository has a deployment environment, operator holds **repository Admin**, Premium plan, and the company has defined the release group.

1. Open **Repository → More actions (…) → Settings → Pipelines → Deployments**.
2. Select the **Production** environment.
3. Under **Deployment permissions**, choose **Allow selected users or groups to deploy to this environment**.
4. Select **Add users or groups**, find the release group (e.g., `release-managers`) or designated individuals.
5. Click **Confirm** and verify the saved list.
6. Verify granted users also have **repository Write** if they need to manually trigger deployments.
7. Test with an **unauthorized Write account** to confirm it cannot deploy to production.
8. Test with an **authorized Write account** in a lab to confirm triggering works.
9. Record who approved the ACL change, effective period, and plan to revoke access after the release if temporary.

Atlassian documentation states a maximum of **100 users/groups combined per environment**. When no users/groups are configured in custom mode, behavior falls back to the current setting based on **Allow only admins to deploy to this environment**; do not assume it means "nobody can deploy".

### 6.3. Impact on Automatic and Scheduled Pipelines

Crucial point: **deployment permissions take precedence over automatic or scheduled deployments**. If an environment is restricted, the step can be **paused/halted** and require an **authorized user to allow continuation**, even when the pipeline was triggered automatically.

Example:

```text
Push main -> Build PASS -> Staging PASS
                            |
                      Production step
                      deployment permissions:
                      only release-managers
                            |
                     PAUSED / awaiting user
                            |
                User with Write + ACL allow
                            |
                         Continue
```

Therefore, adding custom deployment permissions changes **operational behavior**, not just an ACL list. Before enabling it for production, review scheduled pipelines and procedures when no release manager is on duty.

### 6.4. Deploy Permission vs. Independent Approval Duty

A user allowed to click "Continue" is not necessarily the **person who tested or approved the business change**. If the workflow mandates the **four-eyes principle**, additional evidence is needed:

- Is the code reviewer/PR approver separated from the deployer?
- Has the release/change request ticket been approved by the responsible owner?
- Can the approver, timestamp, and approved version content be traced?
- Is there a system-enforced policy or deployment check, or only a manual process?

**Manual gate + deployer ACL** controls who clicks and when it runs; it **does not automatically enforce mandatory independent two-person approval**. To enforce that fully, integrate appropriate approval controls per your feature set and organization.

## 7. Manual Gate: How `trigger: manual` Works

### 7.1. Configuration

`trigger: manual` placed on a **step**:

```yaml
pipelines:
  branches:
    main:
      - step:
          name: Build and test
          script:
            - ./ci/build-and-test.sh
      - step:
          name: Manual production deployment
          deployment: production
          trigger: manual
          script:
            - ./ci/deploy.sh production
```

Once the preceding step succeeds, the pipeline **waits for continuation in the Pipelines UI**. Bitbucket does not automatically run `./ci/deploy.sh production` simply because a commit was pushed.

Per official documentation, manual steps/stages:

1. **Cannot be the first step/stage** of an automatic pipeline.
2. Can only be continued **in the configured order**; you cannot skip an earlier manual step to run a later step.
3. Can only be triggered when the preceding step/stage **succeeded**.
4. Require the operator to have **repository Write** and comply with applicable deployment permissions.
5. Are continued from the **Pipelines UI**, and having a button does not turn them into independent approvals.

When you want **an entire pipeline to run only on demand**, use **`pipelines.custom`** instead of placing `trigger: manual` on the first step.

### 7.2. Custom Pipeline vs. Manual Step

| Need | Configuration | Result |
| --- | --- | --- |
| Auto-build on push, then pause for production | `branches.main` + final step `trigger: manual` | Build runs automatically; authorized user continues deployment. |
| Run entire job only when authorized user clicks Run pipeline | `pipelines.custom` | Pipeline never auto-runs on push; the first step can be automatic **inside a manually started pipeline**. |
| Place multiple steps behind one manual gate | `stage` with `trigger: manual` | Entire stage runs only when continued; stage limitations apply. |
| Restrict only who deploys production | Custom deployment permissions on environment | Must verify **Premium plan**, Write, and allowed users/groups. |
| Restrict only merges into main | Branch restrictions and merge checks | Does not create a deploy gate; separate deployment policy still required. |

**Custom pipeline example** (no real deployment):

```yaml
pipelines:
  custom:
    inspect-release:
      - step:
          name: Inspect selected commit
          script:
            - echo "Inspecting commit $BITBUCKET_COMMIT"
            - git rev-parse HEAD
```

Authorized users can select `Pipelines → Run pipeline`, choose a branch and custom pipeline to run. This is a **manually triggered pipeline**, not a manual step requiring a prior step.

### 7.3. Manual Stage

When you want a single gate in front of a **group of steps** such as staging/production deployment, put `trigger: manual` on a **stage**:

```yaml
pipelines:
  branches:
    main:
      - step:
          name: Build and verify
          script:
            - ./ci/build-and-test.sh
      - stage:
          name: Production release stage
          deployment: production
          trigger: manual
          steps:
            - step:
                name: Publish release
                script:
                  - ./ci/deploy.sh production
            - step:
                name: Verify production health
                script:
                  - ./ci/check-health.sh production
```

**Difference:** When `trigger: manual` is on a stage, you confirm the **entire stage**. Do not place another manual step **inside** the stage: stages do not support manual child steps; if you need two separate approval gates, place valid steps/stages in separate positions.

In a deployment stage, deployment permissions apply to the entire stage per the corresponding mechanism, and deployment variables are available across steps in the stage. Check step/parallel and artifact limits when combining multiple stages.

## 8. Complete Example: Build Once, Staging First, Production Behind Manual Gate

### 8.1. Example Assumptions

A Java Maven repository has `pom.xml` at the root, uses JDK 21, and produces a JAR under `target/`. The team has prepared two **code-reviewed scripts**:

- `ci/deploy.sh` takes an environment name and path to a **verified artifact**, using credentials from that environment.
- `ci/smoke-test.sh` runs health checks after staging or production switches version.

These scripts are **not created in this lesson**; the YAML below is an **integration template** that only works once the team builds and tests them. Never hardcode production endpoints, tokens, or privileged accounts in YAML.

### 8.2. `bitbucket-pipelines.yml` Configuration

```yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  branches:
    main:
      - step:
          name: Build, test and package
          caches:
            - maven
          script:
            - java -version
            - mvn -B -ntp clean verify
            - test -n "$(find target -maxdepth 1 -name '*.jar' -print -quit)"
          artifacts:
            - "target/*.jar"
            - "target/surefire-reports/**"

      - step:
          name: Deploy same artifact to staging
          deployment: staging
          script:
            - test -x ci/deploy.sh
            - ./ci/deploy.sh staging target/*.jar
            - ./ci/smoke-test.sh staging

      - step:
          name: Approve and deploy to production
          deployment: production
          trigger: manual
          script:
            - test -x ci/deploy.sh
            - ./ci/deploy.sh production target/*.jar
            - ./ci/smoke-test.sh production
```

**This is not a ready-to-run command for a specific provider.** The `ci/deploy.sh` script in the repo must verify exactly one JAR artifact, identity/digest, environment, permissions, and rollback strategy; do not use glob `target/*.jar` without handling multiple-JAR cases. If the image only includes Maven and lacks cloud provider CLIs, provide deployment tools through an approved method.

### 8.3. Meaning of the Gates in the Pipeline

- **Build step** runs on pushes to `main`, testing before saving the JAR.
- **Staging step** attaches to the `staging` environment; staging deployment variables apply here.
- **Production step** pauses at `trigger: manual`; if custom deployment permissions exist, **only users with Write and on the allowlist** can trigger it.
- **No rebuild** of the JAR between staging and production; reuse artifacts passed from the build step (downloaded by default) to avoid dependency/source drift.
- If an earlier step fails, you cannot click past it to run production.
- If production already has a deployment in progress, Bitbucket may pause the next deployment job to the same environment.
- Reviewers must verify source commit, build status, PR approvals, and environment before clicking.

**Major limitation:** Bitbucket Pipelines artifacts are retained for **14 days** after the step that created them. Once expired, a downstream manual step/stage needing the artifact **cannot continue** in that run. For releases waiting longer, use a **managed immutable artifact registry/storage**, retain checksum/version, and run a new authorized release pipeline rather than relying on temporary artifacts.

## 9. Managing Environment-Specific Deployment Variables and Secrets

### 9.1. Variable Scopes

Bitbucket Pipelines allows configuring variables at common levels:

| Variable Level | Scope | Appropriate Examples |
| --- | --- | --- |
| **Workspace variables** | Multiple repositories in workspace | Common low-sensitivity parameters; tokens only when strictly required and governed. |
| **Repository variables** | Single repository | Test endpoints, repo-level feature flags. |
| **Deployment variables** | A specific **deployment environment** | `DEPLOY_ENDPOINT`, staging/production deployment secrets. |
| **Pipeline variables** | Values supplied for a supported run | Non-sensitive release input or controlled version. |

Per Atlassian documentation, variable precedence is normally **Pipeline → Deployment → Repository → Workspace**. Never reuse sensitive variable names across levels without knowing which wins in each step. In particular, never use arbitrary custom pipeline inputs as a way to override the production destination outside policy.

### 9.2. Configuring Production Secrets

Procedure:

1. Open **Repository settings → Pipelines → Deployments → Production**.
2. Create deployment variables such as `DEPLOY_TARGET` or `DEPLOY_CREDENTIAL`, and enable **secured** for secrets.
3. Grant the cloud/cluster role **only the permissions needed to deploy** to that environment; prefer short-lived/OIDC credentials if supported by the provider.
4. For staging, use **separate variables and credentials**; never reuse production tokens.
5. In YAML, read `$DEPLOY_TARGET` or `$DEPLOY_CREDENTIAL` only in permitted deployment steps; never commit values.
6. Inspect logs, artifacts, caches, and tool outputs before concluding a secret is adequately masked; a transformed secret may not be masked completely.
7. When deployers change, update the group ACL and rotate/revoke credentials per policy.

```yaml
pipelines:
  custom:
    review-deployment-config:
      - step:
          name: Check non-secret configuration
          deployment: test
          script:
            - test -n "$DEPLOY_TARGET"
            - echo "Deployment configuration present"
```

This snippet only checks **whether the variable exists**, without deploying. If run with `deployment: test`, Bitbucket can still **record a successful deployment** on the dashboard even though the app did not change. Use only with a **dedicated lab environment** while understanding the history impact; Section 14 shows a lab exercise that creates no deployment record at all.

### 9.3. Why Manual Alone Does Not Protect Secrets

Someone with repository Write can edit `bitbucket-pipelines.yml` on a branch they own. If they are allowed to run a step holding a production secret, commands inside that step can read the secret within the granted scope.

Therefore, combine:

- Controlling who can **edit pipeline configs and merge into protected branches**.
- Restricting who can **trigger deployment environments**.
- Isolating **deployment variables** per environment; never set production tokens globally.
- Restricting **which branches can deploy** to production when supported by the plan.
- Using least-privilege cloud accounts/roles and release identities.
- Reviewing CI code, deploy scripts, pipes, runners, and downloaded dependencies.

**Secured variables reduce value exposure in UI/logs; they do not make untrusted code safe.** Who can run code in a credentialed environment must be controlled separately.

## 10. Production Approval Workflow: Checklist Before Clicking Continue

A manual gate is valuable when the releaser verifies evidence. Minimum checklist:

| Check Group | What must be confirmed |
| --- | --- |
| **Source code** | Correct repository, target branch, commit hash, and merged PRs. |
| **Quality** | Builds/tests and required checks passed; not just looking at an older commit's build. |
| **Approvals** | PR approvals, release/change request, independent approver if required by policy. |
| **Artifact** | Artifact ID/digest, version in staging, no unapproved rebuild. |
| **Environment** | `deployment: production` exact name, not mistaken for staging; accurate scripts and endpoints. |
| **Permissions** | Operator has Write + production deploy permission; properly scoped credential/role. |
| **Change window** | Not overlapping maintenance, incidents, or freezes; notification channels and on-call ready. |
| **Observability** | Metrics, health checks, error budgets, and dashboards ready. |
| **Recovery** | Previous version known, appropriate snapshot/backup, rollback procedure, responsible owner. |

**Do not click Continue when:** it is unclear which commit will deploy, the artifact came from a different build, an incident is active, no rollback exists, required builds failed, or the operator is not authorized.

### 10.1. Actions in the Pipelines UI

1. Go to **Repository → Pipelines**, select the pipeline run for the **intended release commit**.
2. Confirm build/staging succeeded appropriately; open logs if needed.
3. Locate the waiting **manual** step/stage.
4. Review the environment name, commit, previous status, deployment details, and release approval evidence.
5. An authorized user clicks **Run/Continue** (button label may vary with UI updates).
6. Monitor the deployment step, check health, and record release ID/commit and outcome.
7. On failure, investigate the root cause before rerunning; do not repeatedly click retry when the target system may have already received the deploy command.

### 10.2. Do Not Turn Manual Gates into "Skip Testing" Buttons

Manual steps only run **sequentially** after earlier steps succeed. If the build fails, fix the error and create a new build; never create a "release-only" custom pipeline with production credentials to bypass tests without independent policy enforcement.

If the organization needs hotfixes, rollbacks, or emergency deploys, establish a **pre-published procedure** with explicit permissions, approval/audit, and limits; do not hand out blanket Admin rights during an emergency.

## 11. Deployment History, Concurrency, and Artifact Retention

### 11.1. Tracking Who Deployed and Which Version

In the **Deployments dashboard**, you can view:

- Environments and deployment history.
- Pipeline runs and deployment status.
- **Who triggered it** if it was a manual step.
- Deployment timestamp.
- Commits and diff compared to the previous deployment.
- Linked Jira work items via issue keys when integration is configured.

These records support auditing and release reconciliation, though they do not conclusively prove **what is actually running in infrastructure** if a deployment script was buggy or only echoed success. Health checks, provider deployment IDs, and monitoring remain necessary.

### 11.2. Only One Deployment Running per Environment

Bitbucket Cloud Deployments enforces **one deployment in progress per environment**. Another pipeline attempting to deploy to the same environment meanwhile can be **paused**, and resumed once the active run completes.

Scenario:

```text
Pipeline A -> production deployment running
Pipeline B -> production deployment wants to start
                         |
                         v
                    PAUSED / queued
                         |
                         v
       Wait for A to finish, verify B still needs deploy
                         |
                         v
               Authorized user resumes B
```

Do not automatically resume B just because A finished: B may contain an **older** commit or have been superseded by another release. Compare commits/artifacts and the release plan to prevent a stale deployment from overwriting a newer version.

### 11.3. Artifacts Expire After 14 Days

Per Step options and Pipeline artifacts docs, Pipelines artifacts are stored for **14 days** from creation. When a downstream manual step requires an expired artifact, it **cannot execute** in that pipeline run.

Operational solutions:

- Set reasonable approval turnaround times.
- Use an artifact registry with checksums, immutable release versions, and appropriate retention when longer waits are needed.
- Never rebuild a moving branch and call it "the same tested build".
- Record commit hash, digest, build ID, and test status for cross-checking; when a new run is needed, use an approved workflow.
- For manual deployments that do not consume artifacts in the run, still verify the exact source revision and current production state.

## 12. Gate-Bypass Risks and Defense-in-Depth Safeguards

| Risk | How it happens | Mitigation |
| --- | --- | --- |
| Any Write user clicks deploy | Manual step exists **without** environment ACL | Enable deployment permissions on supported plan, verify with a negative-test account. |
| Only Git branch restricted, deployment still runs from other branch | Branch merge restrictions do not replace deployment branch restrictions | Configure branch restrictions directly in Deployments when supported. |
| Production token in workspace variables | Multiple jobs/branches can access the secret more broadly than needed | Move to **deployment secured variables**, isolate per environment. |
| PR YAML edited to run destructive commands | Branch author edits deploy script before execution | Review YAML and scripts, protect main, restrict runner/cloud role permissions. |
| Deployer self-approves business change | Manual gate does not enforce "two-person" rule | Use independent approval process/tooling and archive evidence. |
| Manual step held past 14 days | Artifacts expired | Use an immutable artifact registry and appropriate release pipeline. |
| Rerunning deploy duplicates side effects | Non-idempotent script, timeout after provider created release | Release ID, idempotency key, check target state before retry. |
| Newer pipeline deploys older commit | Out-of-order queue/pause or resuming stale run | Compare target revision, environment history, and current version before deploy. |
| Deployment dashboard green but provider not updated | Script only logged or did not verify status | Require health/provider status and non-zero exit code on error. |
| Deployment permission pauses automated jobs | ACL applies to scheduled/automatic deploys | Update on-call schedule and resume runbook; test before enabling policy. |
| Privileged self-hosted runner on untrusted PRs | Script/runner has production network and credentials | Isolate runners, restrict trigger sources, deployment permissions, and sandbox. |
| Disabling all permissions for emergency hotfix | No break-glass procedure defined | Pre-design emergency accounts/workflows with audit, timeouts, and revocation. |

**Effective protection is layered**, not a single YAML line. Human permissions, reviewed code, environment-scoped secrets, cloud/cluster permissions, health checks, and recovery capability must align.

## 13. Common Issues and Diagnostics

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| No Continue/Run manual button | Missing repository Write, step not reached yet, or blocked by deployment permission | Check Write access, previous step state, environment ACL, and UI. |
| `trigger: manual` on first step rejected | Manual step/stage cannot start an automatic pipeline | Add an initial build step or convert pipeline to `custom`. |
| Manual step won't run though prior build passed | Expired artifact, another deployment in progress, insufficient permissions | Check artifact age, deployment dashboard, and permissions. |
| Read user on allowlist still cannot deploy | Lacks repository Write | Grant scoped Write if actually required; never grant Admin unnecessarily. |
| Environment missing from dashboard | Missing/misspelled `deployment` property or step never ran | Inspect YAML and environment configuration. |
| YAML deployment order error | Production placed before staging/test | Order Test → Staging → Production. |
| Non-release user can still deploy | Deployment ACL not enabled/wrong environment, different admin-only option | Confirm active policy and test with an unauthorized account. |
| Scheduled deploy paused after adding ACL | Custom deployment permissions override automated/scheduled runs | Arrange authorized user to resume and design suitable approval flow. |
| Pipeline uses staging secret for production deploy | Wrong `deployment` value or duplicate variable name/wrong scope | Check environment name, variable precedence; never print secrets. |
| Green build but merge/release blocked | Missing approval, merge check, or other gate | Open PR checklist and deployment pipeline, distinguish control layers. |
| Deploy step succeeds but app version unchanged | Script did not really deploy or lacked health verification | Check provider job ID, running revision, script exit code. |
| Cannot rerun after 14 days | Pipeline artifacts expired | Use release artifact registry or approved new run with pinned digest. |
| Two pipelines deploying production at once | Concurrency control pauses the later run | Reconcile release chronology; never let an old pipeline overwrite a newer version. |
| 403 error from cloud provider API | Token lacks scope/role on target system | Check IAM/role/cloud policy; Bitbucket permissions do not grant provider rights. |
| Cannot open custom permissions section | Plan is not Premium or user lacks repo Admin | Check plan and permissions; do not assume feature exists on Free/Standard. |

Useful investigation flow: **(1) right pipeline/commit? → (2) right environment? → (3) previous step passed? → (4) Write and deployment ACL present? → (5) artifact still valid? → (6) deployment concurrency? → (7) target system permissions/health?**.

## 14. Safe Lab: Testing a Manual Gate Without Deploying Real Systems

### 14.1. Objective and Scope

Create a **custom pipeline using only echo and text artifacts** to observe the manual gate **without attaching `deployment: production`** and **without calling any production service**. This lets learners observe pause/continue behavior without creating fake deployment history or accidentally altering real application state.

**Prerequisites:** Lab repository, authorized user with Write, and Pipelines enabled. Practice with dummy data only.

### 14.2. Lab Configuration

```yaml
image: alpine:3.20

pipelines:
  custom:
    approval-gate-lab:
      - step:
          name: Prepare a mock release
          script:
            - mkdir -p out
            - printf "mock-release=%s\n" "$BITBUCKET_COMMIT" > out/release.txt
            - cat out/release.txt
          artifacts:
            - "out/release.txt"

      - step:
          name: Manually review and continue
          trigger: manual
          script:
            - test -s out/release.txt
            - echo "Manual gate passed in lab"
            - cat out/release.txt
```

**Meaning:** Custom pipelines run only when an authorized user chooses to run them. The first step writes `out/release.txt`. The second step **waits for manual action**; once continued, it verifies the artifact transferred successfully. There is no `deployment`, so this is a **gate simulation** and **creates no deployment record**.

Image `alpine:3.20` is an illustrative tag; verify supported images/tags and usage policy before running.

### 14.3. Lab Steps

1. Create a lab branch, add the YAML to `bitbucket-pipelines.yml`, and request review within the test scope.
2. Open **Pipelines → Run pipeline**, choose the branch and `approval-gate-lab`.
3. Verify `Prepare a mock release` succeeds while the manual step waits.
4. Record the commit hash and mock artifact path.
5. With an authorized Write account, continue the manual step in the UI.
6. Confirm logs show the right commit in `out/release.txt` and the step completes.
7. Test with a Read-only account to confirm it **cannot** trigger the manual pipeline.
8. If your organization has Premium, use a **dedicated lab environment** to test custom deployment permissions with two accounts: one on the allowlist and one off it. Never use real Production.
9. Observe that because this example pipeline has **no deployment**, custom deployment ACLs **are not evaluated**: that demonstrates the difference between testing manual triggers and testing environment permissions.
10. Clean up/revert temporary lab configs and permissions per procedure.

### 14.4. Scenario Exercises

| Scenario | Correct Decision |
| --- | --- |
| Developer has Write but is not in the production group | Can run normal pipelines; cannot proceed with production deployment if ACL is configured properly. |
| Release manager is on the allowlist but only has Read | Still cannot run/continue manual deployment; requires appropriate Write access. |
| Build step fails while manual production step follows | Cannot skip the failed step; fix and rerun per workflow. |
| Release awaits approval for 16 days and needs the build artifact | Pipelines artifact may have expired (14 days); need a managed artifact store or new run workflow. |
| PR merged but no authorized deployer is on duty | Do not blindly open ACL to all developers; trigger on-call/escalation procedure. |
| Team wants "clicking deploy = two approvers satisfied" | Insufficient; need independent approval workflow/tooling and archived evidence. |
| Scheduled production deploy stops running after adding deployment ACL | Expected documented behavior; authorized user must resume. |
| Same release sent to production twice | Check idempotency, target revision, concurrency, and provider state before retrying. |

### 14.5. Verification Record

```text
Repository / branch / commit: [lab repo / branch / full hash]
Pipeline: approval-gate-lab
Step 1 result: [SUCCESSFUL/FAILED, artifact path]
Manual gate: [waiting / continued / denied]
Operator (authorized record): [user or role]
Repository permission: [Read/Write/Admin]
Environment: [no real deployment used in lab]
Premium deployment ACL test (if applicable):
  Lab environment / allowlisted user / denied user / result
Artifact: [mock release file, valid or expired]
Audit: [pipeline run URL, timestamp, redacted step logs]
Conclusion: [manual gate works / permission fix needed / further checks needed]
```

## 15. Self-Check Questions

1. Is someone allowed to merge a PR automatically allowed to deploy to production? Why or why not?
2. How does a `trigger: manual` step differ from a custom pipeline?
3. Can `trigger: manual` be placed on the first step of an automatic pipeline?
4. Who can continue a manual step in Bitbucket Cloud?
5. What condition do deployment permissions add beyond repository Write?
6. Why can a user listed in the deployment allowlist with only repository Read still not deploy?
7. Which environment restriction options depend on the Premium plan?
8. When a deployment environment has a custom ACL, how can automatic/scheduled steps be affected?
9. Why does `deployment: production` not prove an application has been released?
10. If `trigger: manual` is set on a stage, can you also put a manual step inside the stage?
11. Why should a JAR tested on staging be reused for production instead of rebuilding from the branch?
12. How long do Pipelines artifacts persist, and what happens if a manual gate waits past expiration?
13. What can happen if pipeline B deploys to production while pipeline A is still deploying?
14. What is the override precedence among deployment, repository, and pipeline variables?
15. Why does a manual gate not automatically enforce the two-person approval principle?
16. If a user is blocked in Bitbucket vs. a deploy script failing with cloud 403, how do the two permission issues differ?

## 16. Completion Checklist

- [ ] I can distinguish PR review/merge checks, manual steps, and deployment permissions.
- [ ] I know Bitbucket Pipelines uses `deployment: environment-name` to track deployments.
- [ ] I know the environment type order Test → Staging → Production.
- [ ] I know continuing a manual step requires Write permission; manual steps cannot lead an automatic pipeline.
- [ ] I can distinguish `pipelines.custom` and `trigger: manual`.
- [ ] I know manual triggers can be placed on a stage, but not on child steps inside a stage.
- [ ] I know custom deployment permissions by user/group are a Premium feature.
- [ ] I know a Read-only user on the allowlist cannot run deployments on their own.
- [ ] I understand deployment permissions can also pause scheduled/automated pipelines.
- [ ] I know how to configure deployment environments, users/groups, and deployment variables in the UI.
- [ ] I protect main/CI scripts and use separate secured variables for staging and production.
- [ ] I understand a manual gate does not replace independent approvals or cloud provider permissions.
- [ ] I know artifacts require the exact revision/digest and have a 14-day retention limit.
- [ ] I know how to track Deployments history, triggering users, statuses, and concurrency.
- [ ] I can distinguish Bitbucket permission errors, cloud provider permission errors, and deploy script errors.
- [ ] I can practice manual gates in a lab environment **without real deployments**.
- [ ] I have rollback, audit, and version verification plans before any critical release.

**Conclusion:** A controlled deployment workflow must separate **permissions** and **release timing** into two distinct layers: **`trigger: manual`** creates a pause point for human continuation decisions, while **deployment permissions** determine **who is allowed to deploy to each environment**. Combined with branch protection, PR reviews, build/merge checks, environment-scoped secrets, immutable artifacts, and post-release monitoring, teams can operate Bitbucket Cloud deployments safely, traceably, and without over-privileging.

## Official References

- [Set up and monitor deployments — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/)
- [Set custom deployment permissions for your environments — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/)
- [Scheduled and manually triggered pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-triggers/)
- [Step options: trigger and deployment — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/step-options/)
- [Stage options: manual deployment stages — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/stage-options/)
- [Bitbucket deployment guidelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-deployment-guidelines/)
- [Pipeline artifacts — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/)
- [Variables and secrets — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Deployment concurrency control — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/concurrency-control/)
- [Enable and add deployment checks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/enable-and-add-deployment-checks/)
- [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [View your pipeline — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/view-your-pipeline/)
