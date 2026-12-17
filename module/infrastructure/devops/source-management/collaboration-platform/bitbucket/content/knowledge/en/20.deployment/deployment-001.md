# Test, Staging, and Production Environment Model in Bitbucket Deployments

> **Chapter:** Deployment  
> **Module:** `COLLABORATION_BITBUCKET` — collaborative development on Bitbucket through workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, runners, and security.  
> **Scope:** Bitbucket Cloud Deployments; designing three environments Test → Staging → Production, `bitbucket-pipelines.yml`, deployment variables, permissions, history, concurrency, rollback, and safe release workflows. Repository names, servers, accounts, and values in examples are all hypothetical. Exercises do not deploy to real production.

A team is developing a payment service. Developers say the change has been "deployed", QA checks Staging and does not see it yet, and the release manager is unsure which version Production is running. The team has green CI, but no map showing **which commit was verified where, who deployed it, and which version to roll back to if an error occurs**. The problem lies not only in the deployment command, but also in how environments are defined and governed.

**Bitbucket Deployments** helps track deployment environments at the repository level. When a Bitbucket Pipelines `step` or `stage` declares `deployment: <environment-name>`, Bitbucket associates that activity with an environment to display its status, history, commit changes, and corresponding variables. With the appropriate plan and permissions, teams can also restrict which users and branches are allowed to deploy.

**Key takeaway right from the start:** the three environment types Test, Staging, and Production are a **logical grouping** in Bitbucket, **not three servers automatically provisioned for you**. The actual commands that install an application into Kubernetes, a VM, or a cloud service are still executed by scripts, pipes, or deployment tools.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain how Deployments environments in Bitbucket Cloud differ from Git branches, pipeline runs, runners, and real infrastructure.
2. Distinguish the roles of Test, Staging, and Production by testing goals, data, permissions, stability, and risk level.
3. Describe the CI → Test → Staging → Production flow following the build-once, promote-same-artifact principle.
4. Create or inspect environments under Repository settings → Pipelines → Deployments.
5. Attach `deployment` to a `step` or `stage` in `bitbucket-pipelines.yml`.
6. Design automatic Test deployment and manual Staging/Production deployments in the proper order.
7. Understand the precedence order of workspace, repository, deployment, and pipeline variables.
8. Distinguish manual triggers, custom deployment permissions, deployment checks, PR merge checks, and cloud IAM.
9. View the deployment dashboard, history, status, commits, pipeline logs, and linked Jira issues.
10. Explain concurrency control when multiple pipelines deploy to the same environment.
11. Build a redeploy/rollback runbook, without confusing a redeploy action with actual recovery.
12. Complete a simulation-only YAML lab without needing access to or using production credentials.

**Prerequisites:** Permission to view a Bitbucket Cloud repository and pipeline logs. Editing environments or permissions requires appropriate administrative permissions; some protection features are only available in Premium. Use a sandbox repository; do not run hands-on exercises against real systems.

## 2. What Deployments Are and Are Not

Four objects must be separated:

| Object | Answers the question | Example |
| --- | --- | --- |
| Git commit | Which source version? | Commit `abc123` |
| Artifact/image | Which package was actually built? | `payment-api@sha256:XYZ` |
| Deployment environment | Deployed to which logical target? | `staging` |
| Infrastructure | Which system actually runs the code? | K8s staging cluster |

A pipeline step can look like this:

```yaml
- step:
    name: Simulate production deployment
    deployment: production
    script:
      - echo "This is a training step only"
```

This step is marked in the production environment context, but **does not deploy any application**. The script itself only prints a log line. Therefore, in this lesson it is necessary to clearly distinguish a **deployment record** from **runtime state**.

### 2.1. What Does Bitbucket Deployments Support?

- Grouping environments by Test, Staging, and Production types.
- Naming, ordering, and attaching separate variables per environment.
- Tracking pipeline steps/stages declared as deployments.
- Viewing the environment, status, timestamp, manual trigger user, commit history, and file diff.
- Enforcing deployment permissions or checks when features/plans allow.
- Limiting concurrent deployments to the same tracked environment.
- Supporting certain Redeploy actions under conditions described in the documentation.

### 2.2. What Does Deployments Not Do Automatically?

- Does not automatically create servers, databases, Kubernetes namespaces, or cloud accounts.
- Does not automatically deploy an app when the script only runs `echo`.
- Does not automatically enforce that the application has unit tests or security scans.
- Does not automatically force every production release to have approval just because the environment type is Production.
- Does not protect external production resources from someone holding credentials outside the pipeline.
- Does not guarantee that every database migration can be rolled back.
- Does not automatically verify that runtime is still running the exact artifact recorded by the dashboard if changes occurred outside Bitbucket.

In other words, Deployments is a **tracking and governance layer** in the release pipeline, not the entire production operations system.

## 3. Test: Early Integration Verification

The **Test environment** is typically where a build is sent to verify actual runtime behavior under test conditions. It can serve the development team, QA, and integration tests.

Common tasks include:

- Deploying a new version after CI on the integration branch passes.
- Verifying app startup, container readiness, and health endpoints.
- Running smoke tests with test data.
- Verifying connectivity to databases, message queues, service discovery, or mocked internal APIs.
- Catching configuration/infrastructure issues that unit tests in a CI container do not catch.
- Giving developers/QA fast feedback.

The Test environment should be easy to recreate, use synthetic data, contain no production secrets, and have a high level of automation. If a deployment temporarily renders Test unusable, the team needs a way to reset or redeploy quickly.

### 3.1. Test Does Not Mean "Running Unit Tests"

An `npm test` step in CI only runs tests on the runner; it does not necessarily **deploy** the app to a Test environment. If you mark every test step with `deployment: test`, the dashboard may record "deployment" events even though no workload was updated.

Example distinction:

```text
Step A: npm ci && npm test             → CI verification
Step B: build and publish image       → Package
Step C: deploy image to test cluster   → Deployment: test
Step D: smoke against test endpoint    → Post-deploy verification
```

Only attach `deployment` to the part that genuinely represents a deployment activity, or to a deployment stage encompassing genuine apply and verify steps.

## 4. Staging: Release Rehearsal

**Staging** is the environment for verifying a release candidate before serving real customers. Parity with production must be sufficient to catch critical deployment issues.

Commonly needed work includes:

- Promoting the exact same artifact that was tested.
- Practicing deployment scripts and database migrations.
- Running end-to-end, regression, or UAT tests.
- Confirming TLS, ingress, routing, service dependencies, and feature flag configurations.
- Verifying logging, metrics, alerts, and the rollback procedure.
- Confirming acceptance criteria before Production.

Staging should use synthetic or anonymized data. There is no need to copy the entire customer database into Staging just to "match production".

### 4.1. Staging Is Release Rehearsal, Not a Second Production

If a team provisions identical CPU/RAM across every environment, costs increase without necessarily improving quality. It is better to ensure parity in the factors that **affect release risk**: runtime version, dependencies, network/routing infrastructure, schema, policies, and deployment tools.

For example, staging can use fewer replicas than production while still using the same rolling update mechanism, ingress rules, and migration framework.

## 5. Production: Operating in Front of Real Users

**Production** serves real data or real transactions, so the impact of a bad deployment is usually highest.

Typically, teams need:

- A release candidate that has passed appropriate verification levels.
- Authorized deployment operators, separated from people who are only allowed to push source code.
- Production credentials separate from Test/Staging.
- Health checks, observability, SLOs, and incident response.
- Change window controls or policy gates.
- Rollback/canary/blue-green procedures if supported by infrastructure.
- A mechanism to track the exact artifact digest currently serving traffic.

A production deployment can be heavily automated, but automation must have **enforced conditions and permissions**, not rely solely on step or branch names.

### 5.1. Comparison Table of the Three Environment Types

| Characteristic | Test | Staging | Production |
| --- | --- | --- | --- |
| Purpose | Fast technical feedback | Release verification | Serving customers |
| Deployment frequency | High | Per release candidate | Per release policy |
| Data | Test fixtures | Synthetic or anonymized | Real data |
| Testing | Smoke, integration | UAT, migration rehearsal | Health and business monitoring |
| Users | Dev/QA | QA/Release | End users |
| Stability | Easy to reset | Needs stability for verification | Strict requirements |
| Trigger | Usually automatic | Usually has a manual gate | Strict permissions and approvals |
| Secrets | Test only | Staging only | Production only |
| Recovery | Recreate/redeploy | Redeploy known-good | Formal rollback/incident |
| Risk level | Lower | Medium | High |

This is a **recommended practical design**, not something that selecting a type in Bitbucket enforces automatically.

## 6. Do Not Confuse Git Branches with Deployment Environments

A repository can have Git branches:

```text
main
develop
feature/payment-timeout
release/2.1
```

While Deployments has:

```text
test
staging
production
```

The two sets of names **do not need a one-to-one mapping**.

| Concept | Role |
| --- | --- |
| `branches: main` | Selects when a pipeline runs by Git ref |
| `deployment: staging` | Attaches a step to the Staging environment |
| `BITBUCKET_COMMIT` | Source commit of the pipeline |
| `IMAGE_DIGEST` | Artifact identity to be promoted |
| Runner | Machine/container executing the script |
| `DEPLOY_TARGET` | Actual cluster/service invoked by the script |

A single PR merge into `main` can produce a single artifact and then sequentially deploy it to Test, Staging, and Production. You do not need to create three Git branches just to have three environments.

### 6.1. Risk of Rebuilding per Branch

If a team merges from branch `develop` to `staging` and then `production` and rebuilds on each branch, the builds can differ due to runtime images, dependency registries, or build timing. To prove that the version tested in Staging is the exact version deployed to Production, you must bind to an **immutable artifact version/digest** rather than just a branch name.

## 7. Bitbucket's Default Environment Structure

According to Atlassian documentation, when Pipelines is enabled, a repository gets three basic environments:

```text
Test
Staging
Production
```

Each environment has:

- **Name**: the name used in YAML.
- **Type**: Test, Staging, or Production.
- Display position/group on the dashboard.
- Deployment-specific variables.
- Deployment permissions if the plan and permissions allow.
- History of tracked deployments.

**Environment type primarily helps organize things logically on the dashboard.** It does not automatically attach infrastructure, run tools, or add security policies.

### 7.1. Adding Multiple Environments Within the Same Type

Example:

```text
Test type
├── test
└── qa-integration

Staging type
├── staging
└── preprod

Production type
├── production
├── production-east
└── production-west
```

A multi-region application may need separate history per region. Each environment also has separate secrets/permissions/concurrency, so only add them when there is an operational reason.

### 7.2. Scope Is per Repository

Deployment environments are configured for each repository, not as a global setting that automatically creates the same environments across every project. In a workspace with multiple repos, keep names and policies consistent if they deploy the same system together.

### 7.3. UI Configuration Workflow

1. Open the Bitbucket Cloud sandbox repository.
2. Select More actions (…) → Settings.
3. Under Pipelines, select Deployments.
4. Inspect the configured Test, Staging, and Production environments.
5. Select an environment to view/edit its name, variables, or permissions.
6. To add an environment, select Add environment under the appropriate type group.
7. Give it a meaningful name, such as `qa-integration` (Test) or `production-east` (Production).
8. Record the exact environment name to reference in YAML.
9. Assign an owner and purpose; document the mapping to the real target.
10. Test using a pipeline that does not affect production.

If an admin has renamed the default environments, **do not assume** `deployment: staging` still matches. Check the actual name in repository settings and current YAML documentation.

## 8. Order: Test → Staging → Production

Atlassian requires grouping deployment steps/stages by type in the order **Test before Staging before Production**. A workflow can have multiple environments per type, but must maintain the proper type order.

```text
Build and verify (no deployment)
      │
      ▼
Deploy test              [Test type]
      │
      ▼
Deploy qa-integration    [Test type]
      │
      ▼
Deploy staging           [Staging type]
      │
      ▼
Deploy preprod           [Staging type]
      │
      ▼
Deploy production        [Production type]
```

If Production is defined before Test in the same pipeline, the validator may report an invalid deployment environment order.

### 8.1. Order Is Not Automatically a Quality Gate

Even when ordered properly as Test → Staging → Production, Bitbucket does not automatically run smoke/UAT/security scans; the team must still add **actual verification commands** and approval steps.

### 8.2. Sample Promotion Model

| Stage | Input | Condition to advance |
| --- | --- | --- |
| CI | Commit SHA | Unit tests, lint, scanners pass per policy |
| Test | Built artifact/digest | Deployment and smoke tests pass |
| Staging | That exact same artifact | UAT/migration rehearsal passes |
| Production | Approved digest | Valid user/role, gates completed |
| Post-deploy | Production runtime | Health/metrics pass; on failure, trigger rollback |

The conditions in the table are **recommended policies**, not rules automatically enforced by the environment type.

## 9. First Safe YAML: Simulating Three Environments

Create `bitbucket-pipelines.yml` at the root of the sandbox repository:

```yaml
image: alpine:3.20

pipelines:
  branches:
    main:
      - step:
          name: Verify code
          script:
            - echo "CI checks happen here"
            - echo "Commit $BITBUCKET_COMMIT"

      - step:
          name: Simulate Test deployment
          deployment: test
          script:
            - echo "No real deployment: Test"

      - step:
          name: Simulate Staging deployment
          deployment: staging
          trigger: manual
          script:
            - echo "No real deployment: Staging"

      - step:
          name: Simulate Production deployment
          deployment: production
          trigger: manual
          script:
            - echo "No real deployment: Production"
```

**Explanation:**

- `branches.main` runs on matching pushes to `main`.
- The Verify step only performs CI and is not marked as a deployment.
- The Test step runs automatically when the preceding step succeeds.
- Staging and Production require a manual trigger.
- `deployment` links each step to its corresponding environment.
- Every script **only echoes**, accessing no target or secret.

**Assumption:** the sandbox repo actually has environments named `test`, `staging`, and `production`. If the names were changed, update the YAML to match the names in Deployments settings.

### 9.1. You Cannot Arbitrarily Put Manual First in a Pipeline

Per Step options, a manual `step` or `stage` **cannot be the first step of an automatic pipeline**. If you want the entire pipeline to start only when a user explicitly requests it, use `pipelines.custom`.

Manual steps must run in order; you cannot by default skip a manual Staging step to trigger a Production step after it immediately.

### 9.2. Does Not Mean Actually Deployed

If you run the example above, the dashboard can still contain a deployment record even though the script did not touch any infrastructure. That is why this example should only be used in a **learning sandbox**, and in production you should only mark `deployment` on steps that perform real deployment work.

## 10. Declaring Deployment on a Step or Stage

### 10.1. Deployment Step

```yaml
- step:
    name: Deploy to staging
    deployment: staging
    script:
      - echo "Staging placeholder, not a real deployment"
```

This step receives the corresponding environment context and variables.

### 10.2. Deployment Stage

When a deployment process has multiple consecutive steps:

```yaml
image: alpine:3.20

pipelines:
  custom:
    staging-rehearsal:
      - step:
          name: Prepare
          script:
            - echo "Prepare a release candidate"

      - stage:
          name: Stage and verify
          deployment: staging
          steps:
            - step:
                name: Apply
                script:
                  - echo "Apply staging placeholder"
            - step:
                name: Verify
                script:
                  - echo "Smoke check placeholder"
```

Declaring `deployment` on a `stage` groups steps within the same phase. If real code needs to pass files between steps, you still must use artifacts or a registry; **a stage does not automatically share a filesystem**.

### 10.3. Manual Deployment Stage

```yaml
- stage:
    name: Promote to staging
    deployment: staging
    trigger: manual
    steps:
      - step:
          name: Check preconditions
          script:
            - echo "Verify approved artifact"
      - step:
          name: Apply release
          script:
            - echo "Simulation only"
```

It must be placed after a valid automatic step when used in an automatic pipeline. `trigger: manual` only controls execution initiation; it **does not prove** that QA approval has been granted.

## 11. Build Once, Promote the Same Artifact

A reliable release principle:

```text
Source commit abc123
          │
          ▼
CI builds payment-api@sha256:XYZ
          │
          ▼
TEST:       deploy sha256:XYZ
          │
          ▼
STAGING:    deploy sha256:XYZ
          │
          ▼
PRODUCTION: deploy sha256:XYZ
```

**Building once** reduces the chance of differences caused by dependency download timing or differing images/runtimes.

### 11.1. A Source Commit Differs from an Artifact

A commit SHA identifies Git source code; an image digest identifies image contents. The same source commit **can produce different outputs** if the toolchain, base image, or dependencies change. Therefore, promotion should bind to a verified artifact digest/version.

### 11.2. Do Not Bake Production Secrets into Images

Container images should be shared across environments if the architecture allows. Secrets, API URLs, and target clusters are injected at deploy/runtime via appropriate credentials/variables. If a secret is baked into the image, it can be exposed when the image runs in Test or is pulled by anyone with registry access.

### 11.3. Artifacts and Registries

Pipelines artifacts expire after about **14 days**. To roll back weeks or months later, publish images/packages to a registry with clear retention and versioning/digests. Do not rely on an expiring temporary artifact as your only release copy.

## 12. Deployment Variables: Same Script, Different Targets

Example hypothetical deploy script:

```bash
./scripts/deploy.sh "$DEPLOY_TARGET" "$IMAGE_DIGEST"
```

To use that script across multiple environments, you need variables:

| Variable | Test | Staging | Production |
| --- | --- | --- | --- |
| `DEPLOY_TARGET` | `test-cluster` | `staging-cluster` | `prod-cluster` |
| `API_URL` | `https://test.example.test` | `https://staging.example.test` | `https://api.example.test` |
| Deployment token | Test Token | Staging Token | Production Token |
| `IMAGE_DIGEST` | `sha256:XYZ` | `sha256:XYZ` | `sha256:XYZ` |

URLs and digests are examples only. The actual deploy command must exist in the repo/toolchain, have appropriate permissions, and be reviewed.

### 12.1. Variable Precedence Order

According to Atlassian:

```text
Pipeline > Deployment > Repository > Workspace
```

| Variable type | Primary scope |
| --- | --- |
| Workspace | Shared across multiple repositories |
| Repository | Configuration specific to a repository |
| Deployment | Available only in the corresponding deployment environment |
| Pipeline/custom | Value supplied at run time; can override other levels |
| Default variables | Information provided by Bitbucket about the run/commit |

**Shadowing risk note:** a pipeline variable can share the name `DEPLOY_TARGET` and has higher precedence than a deployment variable. Do not design a production environment based solely on a variable name that could be overridden by someone without sufficient permissions.

### 12.2. Creating Variables per Environment

1. Open Repository settings → Pipelines → Deployments.
2. Select an environment, e.g., `staging`.
3. Create a non-sensitive variable `DEPLOY_TARGET=staging-sandbox`.
4. For credentials, select Secured and store according to secret policy.
5. Create separate values for Production using least-privilege credentials.
6. In YAML, set `deployment: staging` on the step that needs those variables.
7. Verify non-sensitive variables via sandbox logs.
8. Do not print tokens or all environment variables to build logs.

### 12.3. Secured Is Not Absolute Security

Secured variables help mask values in the UI/logs via Bitbucket's mechanism, but a running script can still use secrets. Untrusted pull request code must not receive production credentials.

### 12.4. OIDC for Short-Lived Credentials

Bitbucket Pipelines supports OpenID Connect if the resource server is configured with appropriate trust.

```yaml
pipelines:
  custom:
    staging-oidc-check:
      - step:
          name: Inspect OIDC configuration
          deployment: staging
          oidc: true
          script:
            - echo "OIDC is enabled for this step"
            - echo "No token is printed"
```

`oidc: true` does not automatically grant access to a cloud account. You must configure strict identity/trust policies scoped by workspace, repository, environment, and role. Do not log `$BITBUCKET_STEP_OIDC_TOKEN`.

## 13. Deployment Permissions: Who Is Allowed to Deploy?

**Repository permissions** and **deployment permissions** are different. A developer may be allowed to push branches or run unit tests, yet not be authorized to deploy to production.

Bitbucket Cloud **Premium** supports custom deployment permissions by user/group and environment restrictions. Repository Admins manage these settings according to current permissions.

### 13.1. Key Points to Remember

- Pipelines must be enabled and a deployment environment must exist.
- Repository admin permission is required to configure deployment permissions.
- The person performing the deployment needs **Write access** to the repository to run pipelines.
- Adding a user with only Read access to the allowlist does not automatically grant the ability to trigger deployments.
- When custom permissions apply, only eligible users/groups may execute deployments.
- Scheduled/automated deployments may be paused or blocked, requiring an authorized person to handle them.
- According to Atlassian documentation, the limit is at most 100 users/groups combined per environment in a custom permission list.

### 13.2. Suggested Permission Matrix

| Role | Test | Staging | Production |
| --- | --- | --- | --- |
| Developer | Trigger per policy | Propose or view | No |
| QA | Trigger and test | Trigger if allowed | Usually view-only |
| Release manager | View | Promote after QA | Trigger approved versions |
| SRE/Operations | Support | Support | Trigger/rollback per policy |
| Repository Admin | Manage configs | Manage permissions | Manage permissions, still bound by change policy |

This is not a Bitbucket default permission matrix. Each organization must define its own groups, owners, and approvers.

### 13.3. Configuring Permissions via UI

1. Select the repository and Settings.
2. Open Pipelines → Deployments.
3. Select the environment to restrict, e.g., Production.
4. Choose admin-only mode or custom users/groups according to available features.
5. Add valid release managers/operations groups.
6. If needed, restrict which branches are allowed to deploy.
7. Test with an authorized Write account and a Write account not in the group.
8. Check whether automated runs are paused per policy.
9. Record permission changes and approvers.

**Manual trigger does not replace cloud IAM permissions.** If a production token leaks, anyone holding the token can bypass the Bitbucket UI; you must protect the deployment target as well.

## 14. How Manual Triggers, Merge Checks, and Deployment Checks Differ

| Mechanism | Protects which action? | Example |
| --- | --- | --- |
| Branch permissions | Who pushes/merges into a branch? | Block direct push to `main` |
| PR merge checks | Is the PR eligible to merge? | Green build and approvals |
| CI test/scanner | Does the code/artifact pass checks? | Unit tests, security scan |
| Manual deployment step | Needs a person to click continue? | Staging promotion |
| Deployment permissions | Which user/branch can deploy to an environment? | Production restricted to release group |
| Deployment checks | Rules before deployment proceeds | Forge app verifying conditions |
| Cloud IAM | Can the credential modify the target workload? | Production deploy role |

**Merging a PR does not mean deploying to Production.** A valid PR may wait for days in Staging; a deployment pipeline can still be blocked by permissions even though CI is green.

### 14.1. Manual Is Not Automatically a Quality Approval

A person clicking **Run** might have repository Write access without having read UAT results. To ensure quality, combine:

- test reports/acceptance criteria;
- staging evidence;
- approver permissions;
- artifact digest and change record;
- deployment checks if used;
- post-deploy verification.

### 14.2. Plan Tiers and Enforcement Mechanisms

Some merge/deployment blocking capabilities depend on plan tier or permissions. Do not assume every account has Premium. Check the available buttons/settings directly, the operator's permissions, and the corresponding Atlassian documentation.

## 15. Deployment Dashboard and History

After a `step`/`stage` with `deployment` runs, Bitbucket can record the activity under the corresponding environment.

### 15.1. Viewing History

1. Open the repository.
2. Locate the Deployments dashboard page.
3. Select the Test, Staging, or Production environment.
4. Open deployment history.
5. Select a record to view the deployment summary.
6. Select the pipeline number to access run logs.
7. Cross-check the artifact digest/source SHA against actual runtime.

### 15.2. Information Provided per Documentation

A deployment summary can provide:

- Environment.
- Previous deployment.
- Status and timestamp.
- Trigger user if the deployment was manual.
- List of commits between deployments.
- File diff compared to the previous deployment.
- Linked Jira issues when integration is configured and issue keys appear in commits.

On the first deployment or when rerunning the same build, the diff may be absent or unchanged. That is not by itself an error.

### 15.3. Dashboard Is Not a Runtime Inventory

Suppose the dashboard shows:

```text
Test        digest B   PASSED
Staging     digest B   PASSED
Production  digest A   PASSED
```

This shows that the pipeline recorded B in Test/Staging and A as the latest production version according to Deployments. However, if someone with cloud permissions directly modified the workload outside the pipeline, the actual state may differ. **Runtime observability and drift reconciliation** are required.

## 16. Deployment Concurrency: Avoiding Overlapping Changes

Two pipelines deploying simultaneously to `staging` can overwrite results, run overlapping migrations, or cause race conditions.

Atlassian documents that **each environment has only one deployment in progress** under Deployments concurrency control. While one run is deploying, other runs targeting the same environment are paused/halted instead of running in parallel.

```text
10:00 Pipeline #271 deploys staging: image A
10:02 Pipeline #272 wants staging: image B → PAUSED
10:07 #271 finishes
10:08 Operator reviews whether #272 is still desired
```

Once the current run finishes, users can resume the paused deployment or rerun the pipeline from the beginning via the UI.

### 16.1. Do Not Resume an Outdated Version

If while waiting, the team decided to promote image C instead of B, resuming B could revert staging to an older version. Before resuming, check:

- The version/digest in the waiting run.
- The current release target.
- Approvals and test evidence.
- The actual version at the target.
- Configuration/schema changes made while waiting.

### 16.2. Concurrency Boundaries

Bitbucket concurrency coordinates the deployment steps/stages it tracks. It **does not automatically lock out** someone SSHing directly into a server or another CD tool not integrated with the same mechanism. If the organization has multiple deployment paths, locking/coordination is needed at the target system.

## 17. Redeploy Differs from Rollback

### 17.1. Redeploy

Redeploy means re-executing a supported deployment step from the Pipelines/Deployments UI. It can be useful when you want to re-apply a previously successful version.

According to Atlassian, for the Redeploy button to be available, it typically requires:

- The original deployment step **succeeded**.
- The operator satisfies deployment permissions if configured.
- Required artifacts **have not expired**.

Because artifacts usually expire after **14 days**, you cannot rely on the UI Redeploy button as your sole rollback plan over several months.

### 17.2. Rollback

Rollback means restoring a **healthy serving state**, typically requiring verification of binary, database, traffic, config, and health.

Example:

```text
Before release: image A, schema v5
After release:  image B, schema v6, error rate high
Desired rollback: image A + compatible data/schema state
```

If migration v6 dropped data or columns needed by image A, simply re-running image A can fail. You need backward-compatible migration strategies, backup/restore, and rollback testing in Staging.

### 17.3. Recommended Rollback Runbook

1. Identify the incident and impact scope.
2. Assign an authorized release/incident owner.
3. Verify the running image digest, configuration, and schema.
4. Select the last-known-good digest/version.
5. Assess migration and data compatibility.
6. Redeploy the approved version or perform rollback via tool/registry per runbook.
7. Verify health, error rate, latency, and business KPIs.
8. Record recovery status, timeline, and artifact evidence.
9. Conduct a postmortem; update tests and release policy.

**Do not treat "Redeploy succeeded" as sufficient proof that customers are being served normally.**

## 18. Feature Flags, Canary, and Blue/Green

Having three environments does not require every deployment to immediately enable all features for customers.

| Strategy | Purpose | Notes |
| --- | --- | --- |
| Feature flag | Deploy code but enable features by policy | Flag state/owner must be governed |
| Canary | Test with a fraction of production traffic | Needs metrics and auto/manual rollout stop |
| Blue/green | Switch traffic between two workload sets | Needs routing infrastructure and rollback |
| Rolling update | Gradually update replicas | Needs readiness/liveness, version compatibility |
| Manual promotion | Authorized person chooses when to deploy | Not by itself a quality check |

These are **deployment tool/infrastructure** strategies, not features that appear automatically just because the environment type is Production.

## 19. End-to-End Scenario: Payment API

Team `commerce-team/payment-api` uses an internal registry, three clusters, and a pipeline on `main`.

```text
PR #42 → merge into main at abc123
         │
         ▼
CI tests + security scan
         │
         ▼
Build payment-api@sha256:XYZ
         │
         ▼
Test       (auto)   → smoke PASS
         │
         ▼
Staging    (manual) → UAT + migration rehearsal PASS
         │
         ▼
Production (manual + permissions)
         │
         ▼
Health/metrics checks → accept or rollback
```

### 19.1. Release Matrix

| Condition | Test | Staging | Production |
| --- | --- | --- | --- |
| CI passed | Required | Required | Required |
| Use same digest | XYZ | XYZ | XYZ |
| Data | Synthetic | Synthetic/anonymized | Real |
| Target | Test cluster | Staging cluster | Prod cluster |
| Manual gate | Not strictly needed | Usually present | Per policy |
| Permissions | CI/Dev | QA/Release | Release/SRE |
| Evidence | Smoke | UAT/migration rehearsal | Post-deploy metrics |
| Recovery | Recreate | Redeploy | Incident/rollback |

### 19.2. Cases Where CI Is Green but You Should Not Promote

- PR was merged, but the security scanner found an unresolved HIGH finding.
- Test deploy reported success, but smoke tests failed.
- Staging is using an artifact with a different digest than planned for production.
- Staging migration has not been rehearsed.
- Approval/release permission has not been confirmed.
- An older pipeline is paused and holds an undesired version.

Do not let the green status of a secondary job substitute for the health of the entire release.

### 19.3. Release Record

Before a production deploy, at minimum you need:

```text
Source commit: abc123
Artifact digest: sha256:XYZ
Pipelines run: #271
Test deployment: PASSED
Staging deployment: PASSED
Approver: authorized release owner
Production target: prod-cluster
Rollback digest: sha256:PREVIOUS
```

This template is only a record description; do not put secrets or sensitive private endpoints into logs.

## 20. Advanced YAML Lab: Passing Identity Between Steps

To practice artifacts without installing an application, use a file containing the commit SHA:

```yaml
image: alpine:3.20

pipelines:
  branches:
    main:
      - step:
          name: Prepare release identity
          script:
            - mkdir -p release
            - echo "$BITBUCKET_COMMIT" > release/commit.txt
          artifacts:
            - release/commit.txt

      - step:
          name: Test deployment simulation
          deployment: test
          script:
            - test -f release/commit.txt
            - echo "Simulate Test deploy"

      - step:
          name: Staging simulation
          deployment: staging
          trigger: manual
          script:
            - test -f release/commit.txt
            - echo "Simulate Staging deploy"

      - step:
          name: Production simulation
          deployment: production
          trigger: manual
          script:
            - test -f release/commit.txt
            - echo "Simulate Production deploy"
```

The file `release/commit.txt` is a **shared artifact** from the first step. It is not a dependency cache and does not replace an image digest. Subsequent steps must download the artifact when needed; by default, Pipelines can download valid shared artifacts from preceding steps.

**Note:** environment names must match repository settings, and manual steps depending on artifacts may become unusable if artifacts expire. Do not replace a release identity file with a mutable tag like `latest` without verifying the real digest.

## 21. Sandbox Hands-On Exercises

### Exercise A — Environment Inventory

1. Open the sandbox repository → Settings → Pipelines → Deployments.
2. Record the three default environments and types.
3. Locate where to edit names, variables, and permissions.
4. Create an additional `qa-integration` under Test if you have permission and purpose.
5. Note which environments are shared, who owns them, and how infrastructure is mapped.
6. Explain why Bitbucket does not automatically create a server when you choose Add environment.

### Exercise B — Run Simulation Pipeline

1. Create the YAML from Section 9 on an appropriate sandbox branch.
2. Verify indentation and environment names.
3. Commit through an allowed branch/PR workflow.
4. Run the pipeline and observe the Test step.
5. With valid permissions, trigger manual Staging in the sandbox.
6. Try manual Production only after verifying the script only runs `echo`.
7. Inspect deployment history, commit SHA, and pipeline logs.
8. State evidence proving **no real deployment occurred** even though the dashboard shows records.

### Exercise C — Deployment Variables

Configure `DEPLOY_TARGET`:

```text
test        → test-cluster
staging     → staging-cluster
production  → production-cluster
```

Do not use real credentials. Verify each step has the correct `deployment` and receives its corresponding value. Try adding a repository variable with the same name and explain why the deployment variable overrides it; if a pipeline variable with the same name is set, review precedence.

### Exercise D — Permissions

Suppose a user has repository Read access and is added to the Production allowlist. Can they trigger a deployment? Explain why **repository Write access** remains a prerequisite per documentation and custom deployment permissions are an additional restriction layer on Premium.

### Exercise E — Concurrency

Pipeline A is deploying to Staging. Pipeline B wants to deploy a newer version to the same Staging, so it gets paused. While waiting, the team approves version C instead of B. Describe how to handle this safely: verify C's digest, do not blindly resume B, cancel/evaluate the waiting run per permissions, and maintain audit records.

### Exercise F — Rollback

Production upgraded to image B, and customer error rate rises. Image A ran stably a month ago. Determine:
- Have Pipelines artifacts from a month ago likely expired?
- Is image A in the registry with a digest?
- Is migration B compatible with image A?
- Who is authorized to roll back?
- What health verification is needed after recovery?

## 22. Common Issues

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Has `deployment: staging` but app did not change | Script only echoes or does not call a real tool | Check script and target |
| Dashboard shows no deployment | Step lacks deployment or has not run | Check YAML and run |
| Validator reports environment order error | Incorrect type order | Order Test → Staging → Production |
| Environment `prod` not found | Name does not match setting | Use the actual name |
| Deployment variable is empty | Wrong scope or step not in right environment | Check settings |
| Variable unexpectedly overridden | Pipeline variable has same name | Check precedence and overrides |
| Manual staging does not run | Not triggered yet | Check pipeline and permissions |
| Read user cannot trigger | Missing Write access | Grant permission per policy |
| Automated production paused | Deployment permissions | Authorized user resumes |
| Two pipelines want to deploy staging | Concurrency control | Evaluate waiting run |
| Green deploy but service failing | Missing health check | Inspect runtime, roll back |
| Redeploy button unavailable | Original step failed, permissions, or artifact expiry | Verify conditions |
| Dashboard disagrees with runtime | Out-of-band change outside Bitbucket | Check drift/reconcile |
| Staging image differs from prod image | Rebuilt or used mutable tag | Promote same digest |
| Migration cannot be rolled back | Incompatible schema/data | Use migration/restore runbook |
| Production secret leaked in logs | Script printed token or bad output | Revoke/rotate and handle incident |
| Pipelines runner cannot reach cluster | Network/IAM/DNS | Check connectivity/credentials |
| Staging passes but Production fails | Different config/data/network | Compare environment-specific differences |

### 22.1. Debugging Sequence

1. Confirm commit SHA, artifact version, and pipeline run ID.
2. Check trigger and YAML from the right branch.
3. Verify `deployment` name and type order.
4. Check variables and precedence levels.
5. Check manual/deployment permissions.
6. Check runner/network and cloud IAM.
7. Inspect logs of the actual deploy command.
8. Cross-check runtime workload status and artifact digest.
9. Read deployment history and previous deployment.
10. Decide whether to proceed, remediate, or roll back.

Do not use a `SUCCESSFUL` status when the script only runs `echo` to declare a production release safe.

## 23. Self-Assessment Questions

1. What governance problem does Deployments solve?
2. What are the three default environment type groups?
3. Does an environment type automatically create a server or cluster?
4. Why is the `main` branch not equivalent to Production?
5. Can one commit be deployed to all three environments?
6. Can `deployment` be placed on a step or a stage?
7. Why does a unit test step not necessarily need `deployment: test`?
8. What is the required order of environment types in a pipeline?
9. Why cannot a manual step be the first step of an automatic pipeline?
10. When should `pipelines.custom` be used?
11. Does a manual gate prove QA has approved?
12. How are deployment variables scoped?
13. What is the variable override precedence order?
14. Why must Production credentials be separated from Test/Staging?
15. Do secured variables completely protect against untrusted code?
16. On which plan are custom deployment permissions available?
17. Can a Read user added to the allowlist run a deployment on their own?
18. Can deployment permissions affect scheduled deployments?
19. Which actions do merge checks and deployment permissions protect?
20. Does the dashboard show who triggered a deployment and the commit diff?
21. Why is the dashboard insufficient to confirm production runtime state?
22. What happens when two pipelines deploy to the same environment?
23. Why check the digest before resuming a paused job?
24. How do redeploy and rollback differ?
25. How does artifact expiration affect Redeploy?
26. Why does rolling back a binary not necessarily roll back the database schema?
27. What does "build once, promote same artifact" mean?
28. Can feature flags/canary be run after a production deploy?
29. What release evidence must be recorded?
30. When should environments like `production-east` and `production-west` be added?

**Passing criteria:** The learner can create/interpret the Test, Staging, Production model; explain the boundary between logical environments and infrastructure; write YAML with `deployment` and manual gates in proper order; use deployment variables/permissions safely; and describe history, concurrency, and rollback.

## 24. Real-World Deployment Checklist

### Environment Design

- [ ] Test, Staging, and Production have clear owners and targets.
- [ ] Data/secrets are separated per environment.
- [ ] Smoke, UAT, and production health criteria are defined.
- [ ] Artifact digest/version and release policy are defined.
- [ ] Source branch mapping and corresponding permissions exist.

### Bitbucket Configuration

- [ ] Environments are assigned the correct types.
- [ ] YAML uses the exact environment names.
- [ ] Test precedes Staging precedes Production.
- [ ] CI-only steps are not mistakenly marked as deployments.
- [ ] Staging/Production have appropriate manual/permission gates.
- [ ] Premium entitlements are verified if custom permissions are needed.
- [ ] Deployment variables and overrides have been reviewed.
- [ ] Production secrets are not exposed to untrusted PRs.
- [ ] Build/deploy steps are reviewed via branch permissions.

### Promotion and Operations

- [ ] CI tests/scanners pass before Test.
- [ ] Test deploy/smoke pass before Staging.
- [ ] Staging receives the exact same artifact digest and UAT passes.
- [ ] Production has authorized operators per policy.
- [ ] Cloud IAM restricts deployment credentials.
- [ ] Concurrency does not result in an outdated version being mistakenly resumed.
- [ ] Post-deploy health/metrics are verified.
- [ ] Dashboard is reconciled with runtime inventory.
- [ ] Known-good image and database rollback strategy are in place.
- [ ] Audit records commit, digest, pipeline run, environment, and owner.

## 25. Official References

The following documentation applies to **Bitbucket Cloud**, not to be confused with Bitbucket Data Center:

- [Set up and monitor deployments — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/)
- [Set up and monitor Bitbucket Deployments — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-bitbucket-deployments/)
- [Bitbucket deployment guidelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-deployment-guidelines/)
- [Deployments — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/deployments/)
- [Deployment concurrency control — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/deployment-concurrency-control/)
- [Set custom deployment permissions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/)
- [Variables and secrets — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Step options — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/step-options/)
- [Stage options — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/stage-options/)
- [Deployment stages — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/deployment-stages/)
- [Deploy with pull requests — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/deploy-with-pull-requests/)
- [Enable and add deployment checks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/enable-and-add-deployment-checks/)
- [Use OIDC in Pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/)
- [Pipeline artifacts — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/)
- [Suggest or require checks before merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Use branch permissions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/)
- [Pipeline start conditions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)

**Key takeaway:** Bitbucket Deployments organizes **Test, Staging, and Production into logical environments** to configure variables, control permissions, and track history. They do not automatically provision infrastructure or guarantee release quality. **Build once, promote the exact artifact, separate secrets/permissions, maintain Test → Staging → Production, control deployment concurrency, verify runtime, and prepare rollback** to connect PR/code review workflows with real releases.
