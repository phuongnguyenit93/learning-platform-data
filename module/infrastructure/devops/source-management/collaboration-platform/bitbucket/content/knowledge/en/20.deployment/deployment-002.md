# Declaring Deployment Steps and Managing Environment-Specific Variables

Bitbucket Cloud Deployments allows you to associate an execution step in Pipelines with a Test, Staging, or Production environment, supply environment-specific variables, and track release history. However, the `deployment` key only sets context and tracking; the `script` itself is what must deploy and verify the application outside Bitbucket.

This lesson belongs to the **Deployment** chapter of the **COLLABORATION_BITBUCKET** module. Its scope covers workspaces, Git repositories, permissions, branches, PRs, code reviews, merge checks, Pipelines, webhooks, runners, and release workflow security. Examples apply to Bitbucket Cloud and are not production-ready configurations.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **build step**, **deployment step**, **deployment stage**, **deployment environment**, and actual deployment commands.
2. Create and manage Test, Staging, and Production environments in Bitbucket Cloud.
3. Place `deployment` on a step/stage with the proper environment name, understanding environment type ordering requirements.
4. Design a workflow that builds once and promotes a tested artifact across multiple environments.
5. Configure `DEPLOY_TARGET`/`DEPLOY_TOKEN` per environment with least privilege.
6. Apply the precedence rule **Pipeline > Deployment > Repository > Workspace**, and recognize the shared output variables exception.
7. Distinguish the `deployment` and `environment` properties in Cloud.
8. Combine manual triggers, deployment permissions, and branch restrictions.
9. Monitor the Deployments dashboard and detect wrong deployments, missing variables, and concurrency conflicts.
10. Verify all of the above through a sandbox lab without performing real deployments.

## 2. Deployment Model and Commonly Confused Concepts

| Component | Role | Does it automatically release the app? |
| --- | --- | --- |
| **Build/test step** | Runs tests, packages code for a commit, creates artifacts. | No, unless the script has side effects. |
| **Deployment environment** | Object in repository settings: name, type, variables, permissions, and history. | No. |
| **Deployment step/stage** | A step/stage with `deployment: <environment-name>` to receive context, variables, and tracking. | No if it only runs `echo`; needs a real script. |
| **Deployment script/pipe** | Calls Kubernetes/cloud API/SSH or a deployment service. | Yes, if it targets properly, waits for rollout, and verifies. |
| **Deployments dashboard** | Tracks commits, releases, statuses, and who ran them. | Does not prove that services outside Bitbucket are healthy. |

```mermaid
flowchart TD
    A["PR review + CI pass"]
    B["Merge to protected branch"]
    C["Build immutable artifact"]
    D["deployment: test"]
    E["Smoke tests"]
    F["deployment: staging"]
    G["QA and approval"]
    H["deployment: production"]
    I["Health, metrics, and audit"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
```

A step named `Deploy Production` that only runs `echo "Done"` can still exit with code 0. If `deployment: production` is attached, Bitbucket may record "success" in the dashboard even though **no application was changed**. Do not rely solely on step names or green checkmarks; scripts must call the target system and check actual health/rollout.

## 3. Creating Environments in the Bitbucket Cloud UI

When Pipelines is enabled, Bitbucket creates three basic environments of types **Test**, **Staging**, and **Production**. To configure them:

1. Open the repository and select **More actions (…) → Settings**.
2. Under **Pipelines**, select **Deployments**.
3. Inspect the environments, their names, and types. Select an environment to manage **Deployment variables** and permissions.
4. To create more, select **Add environment** under the appropriate type group, such as `qa-lab` under Test or `uat` under Staging.
5. Record the **exact name** to use after `deployment:` in YAML. Custom environment names are not automatically created by YAML.

| Type | Example Names (Name) | Usage in YAML | Order when all three types exist |
| --- | --- | --- | --- |
| Test | `test`, `qa-lab` | `deployment: qa-lab` | Before Staging and Production. |
| Staging | `staging`, `uat` | `deployment: uat` | After Test, before Production. |
| Production | `production`, `production-east` | `deployment: production-east` | After Test and Staging. |

**Name differs from Type.** An environment named `uat` of type Staging must be referenced as `deployment: uat`; do not change it to `staging`. According to Bitbucket Cloud documentation, when multiple deployment environment types appear in the same pipeline, the required order is **Test → Staging → Production**. You do not have to use all three types, and environments within the same type do not require a specific internal order.

## 4. Declaring `deployment` at the Step Level

```yaml
image: alpine:3.20

pipelines:
  branches:
    main:
      - step:
          name: Check repository
          script:
            - test -f bitbucket-pipelines.yml
      - step:
          name: Deploy to Test
          deployment: test
          script:
            - sh ./ci/deploy.sh test
```

This is a **configuration skeleton**, which only works if the repository already has a valid `ci/deploy.sh` script, network/credential access, and verified deployment logic. Bitbucket **does not generate that script**. `branches.main` triggers on commits to the `main` branch and **does not grant push/merge permissions to main**.

**Reading the structure properly:** `deployment` is a property at the same level as `name` and `script`, not a shell command. An ordinary preceding step does not automatically receive deployment variables simply because its name includes the word "Test".

```yaml
# Wrong: deployment is placed as a script item, not a step property.
script:
  - deployment: production
```

```yaml
# Structurally correct: deployment is inside step.
- step:
    name: Publish release
    deployment: production
    script:
      - sh ./ci/deploy.sh production
```

**Note:** A step named "Deploy Production" **without `deployment: production`** may still run external commands; it will not automatically get tracking, deployment variables, or permissions under Bitbucket's Production environment.

### 4.1. A Manual Step Cannot Be First

When you want manual confirmation before deploying, put `trigger: manual` on the deployment step **after at least one automatic step**; a manual step/stage cannot be the first element of a commit-triggered pipeline. If you want **an entire pipeline** to run only manually, define a `pipelines.custom` pipeline and use **Pipelines → Run pipeline**.

## 5. Test → Staging → Production Example with Artifacts

To keep the example application-language agnostic, the build step creates `release/revision.txt` containing the commit SHA. **This is metadata only**, not a real JAR or container image. For a real repository, replace it with your built/tested artifact and real deployment script.

```yaml
image: alpine:3.20

pipelines:
  branches:
    main:
      - step:
          name: Build release input
          script:
            - mkdir -p release
            - 'printf "commit=%s\n" "$BITBUCKET_COMMIT" > release/revision.txt'
            - test -s release/revision.txt
          artifacts:
            - release/**

      - step:
          name: Deploy to Test
          deployment: test
          script:
            - test -s release/revision.txt
            - test -n "$DEPLOY_TARGET"
            - test -n "$DEPLOY_TOKEN"
            - sh ./ci/deploy.sh release/revision.txt

      - step:
          name: Deploy to Staging
          deployment: staging
          trigger: manual
          script:
            - test -s release/revision.txt
            - test -n "$DEPLOY_TARGET"
            - test -n "$DEPLOY_TOKEN"
            - sh ./ci/deploy.sh release/revision.txt

      - step:
          name: Deploy to Production
          deployment: production
          trigger: manual
          script:
            - test -s release/revision.txt
            - test -n "$DEPLOY_TARGET"
            - test -n "$DEPLOY_TOKEN"
            - sh ./ci/deploy.sh release/revision.txt
```

### 5.1. Required Contract of `ci/deploy.sh`

This is a **team-authored script**, not built into Bitbucket. It must:

1. Release only the **artifact with a specific commit/digest**, rather than pulling branch HEAD and rebuilding.
2. Read `DEPLOY_TARGET` and `DEPLOY_TOKEN` for the **current step**, and verify the target belongs to an approved allowlist.
3. Use properly managed HTTPS/TLS/SSH/OIDC; do not disable certificate verification.
4. Wait for the rollout to actually complete; run a health check and **return a non-zero exit code on failure**.
5. Be safe when re-run for the same release (**idempotency**) so it does not cause duplicate side effects.
6. Log commit, artifact digest, release ID, and correlation ID, **never credentials**.

The snippet above lacks an application binary, artifact registry, or real deployment script, so it is **not a ready-to-use production pipeline**.

### 5.2. Why Build Once?

```text
Reviewed/tested Commit C
    |
Build artifact A + SHA256 digest
    |
    +----> Test:       deploy A
    +----> Staging:    deploy A
    +----> Production: deploy A
```

Rebuilding separately from source in each environment can produce different outputs due to dependencies, timestamps, base images, or toolchains. For containers, pin the **image digest**; for binaries, use file checksums and an artifact registry. **Pipelines artifacts** have a retention limit and are not a long-term release store.

## 6. Environment-Specific Variables: One Name, Multiple Values

| Variable | Staging | Production | Mark Secured? |
| --- | --- | --- | --- |
| `DEPLOY_TARGET` | `https://staging-deployer.example.net` | `https://prod-deployer.example.net` | Depends on URL sensitivity. |
| `DEPLOY_TOKEN` | Credential with **Staging-only access**. | Separate credential with **Production-only access**. | **Yes**. |
| `APP_MODE` | `staging` | `production` | No if it is just a label. |
| `HEALTHCHECK_URL` | Staging health endpoint. | Production health endpoint. | Depends on internal policy. |

**The values in the table are examples only**, not real secrets to commit to Git. How to create them:

1. Open **Repository Settings → Pipelines → Deployments**.
2. Select the `staging` environment → **Deployment variables**.
3. Add `DEPLOY_TARGET` (staging URL) and `DEPLOY_TOKEN` (staging credential, enable **Secured**).
4. Repeat for `production` using values/credentials **exclusive to Production**.
5. Verify the staging credential is not allowed to deploy to Production and vice versa.
6. Only authorized personnel should be allowed to modify variables or deployment permissions.

When a step sets `deployment: staging`, Bitbucket supplies Staging variables. A step with `deployment: production` receives Production variables (unless **overridden by a higher-precedence source**, see Section 7).

### 6.1. Default Variables for Auditing

- `BITBUCKET_COMMIT`: commit SHA associated with the pipeline.
- `BITBUCKET_BUILD_NUMBER`: sequential build number in the repository.
- `BITBUCKET_PIPELINE_UUID` and `BITBUCKET_STEP_UUID`: pipeline and step identifiers.
- `BITBUCKET_DEPLOYMENT_ENVIRONMENT`: environment name, **only in a deployment step**.
- `BITBUCKET_DEPLOYMENT_ENVIRONMENT_UUID`: environment identifier, **only in a deployment step**.

Do not assume `BITBUCKET_DEPLOYMENT_ENVIRONMENT` exists in a regular build step. Do not print secrets for debugging; log only safe metadata.

## 7. Precedence: Workspace, Repository, Deployment, Pipeline

| Level | Where is it configured? | Scope |
| --- | --- | --- |
| **Workspace** | Workspace settings → Pipelines → Workspace variables. | Multiple repositories in the same workspace. |
| **Repository** | Repository Settings → Pipelines → Repository variables. | Pipelines in a single repository. |
| **Deployment** | Repository Settings → Pipelines → Deployments → environment. | Step/stage with that environment context. |
| **Pipeline/run** | Variables entered when running a pipeline or via supported triggers. | A single run. |
| **Step `export`** | Inside the step's shell/script. | Does not automatically carry over to another Docker step. |

Atlassian's **Variables and secrets** documentation specifies the order from **highest to lowest**:

```text
Pipeline > Deployment > Repository > Workspace
```

For example, suppose `DEPLOY_TARGET` has Workspace = `https://shared.example.net`, Repository = `https://checkout.example.net`, and Deployment Staging = `https://staging-deployer.example.net`. If no Pipeline variable has the same name, the Staging step receives **`https://staging-deployer.example.net`**.

**Risk:** Variables passed at Pipeline/run level **can override** Deployment variables. If someone running Production can supply an arbitrary `DEPLOY_TARGET`, they can redirect the deployment target. Separate input variable names from secret/target names, restrict who can run pipelines, and validate allowlists/audiences in scripts.

**Exception:** Shared output variables from a previous step via `output-variables` follow separate precedence rules and can override deployment/repository/workspace and run-time input variables. Never allow untrusted output variables to share names like `DEPLOY_TOKEN` or `DEPLOY_TARGET`.

### 7.1. Variable Naming and Timing Rules

- Use letters, numbers, and underscores; **do not start with a digit**; case-sensitive.
- Do not define a custom variable named `PATH`, as it can prevent the shell from finding commands.
- Do not overwrite default `BITBUCKET_*` names.
- `export X=...` in Step A does not persist in Step B when using Docker steps.
- `$DEPLOY_TOKEN` in `script` is expanded at **runtime**; **YAML templating at parse time** does not have access to deployment variables and cannot use secured variables. Never inject secrets into `image`, `name`, or `deployment` properties in YAML.

## 8. Secured Variables and Safeguards

**Secured** variables are protected in the UI, and Bitbucket masks certain value patterns in build logs. However, masking **cannot stop a script from exfiltrating a secret**, encoding it differently, writing it to an artifact, or exposing it on the runner host:

1. Never run `echo "$DEPLOY_TOKEN"`, `env`, `printenv`, `set -x`, or print HTTP Authorization headers.
2. Never store secrets in Git, YAML, Dockerfiles, artifacts, test reports, or URL query strings.
3. Isolate credentials per environment, grant only required scopes, and enforce rotation/revocation schedules.
4. Review CI YAML/script changes as security-sensitive code.
5. Do not allow steps running unreviewed PR code to access Production credentials.
6. Secure self-hosted runners/networks and clean up secrets after jobs.
7. For external cloud providers, consider OIDC to avoid long-lived tokens.

### 8.1. Short-Lived OIDC Instead of Long-Lived Secrets When Appropriate

```yaml
pipelines:
  branches:
    main:
      - step:
          name: Deploy with OIDC identity
          deployment: production
          oidc: true
          script:
            - test -n "$BITBUCKET_STEP_OIDC_TOKEN"
            - sh ./ci/deploy-with-oidc.sh
```

`oidc: true` generates an ID token for the step per Bitbucket documentation. **It does not automatically grant deploy permissions**: you must configure a trust policy at the cloud provider binding the repository/workspace/environment/audience and provide a real `ci/deploy-with-oidc.sh` script. Never print the token.

## 9. Distinguishing `deployment` and `environment` Properties

Bitbucket Cloud supports both `deployment` and `environment` on a step/stage, though their purposes are not identical:

| Declaration | Effect | Records a deployment? |
| --- | --- | --- |
| `deployment: staging` | Selects the environment, injects variables/permissions, enables tracking and deployment concurrency control. | **Yes**, on the Deployments dashboard. |
| `environment: staging` | Provides **environment context/variables/permissions** to a step or stage that may not be releasing. | **No**, not a deployment record like `deployment`. |
| Neither | Regular CI step. | No. |

Example checking inputs of a Staging system **without recording a new release**:

```yaml
pipelines:
  branches:
    main:
      - step:
          name: Check staging config without deploying
          environment: staging
          script:
            - test -n "$HEALTHCHECK_URL"
            - echo "Staging variables are available"
```

The command in this example only checks for the **presence of the variable** and does not call the health endpoint. To perform a real health check, add an HTTPS connection to the real target with timeout, status validation, and sanitized logs. If you actually change the application version in Staging, use `deployment` and track the record accordingly.

## 10. Deployment Stage: Multiple Steps Sharing Context

Sometimes a deployment involves a sequence of tasks: pushing an artifact to a cluster, waiting for rollout, and running smoke tests. You can group them into a **deployment stage**:

```yaml
image: alpine:3.20

pipelines:
  branches:
    main:
      - step:
          name: Build release metadata
          script:
            - mkdir -p release
            - echo "release candidate" > release/revision.txt
          artifacts:
            - release/**
      - stage:
          name: Staging deployment and health checks
          deployment: staging
          trigger: manual
          steps:
            - step:
                name: Publish release to Staging
                script:
                  - test -n "$DEPLOY_TOKEN"
                  - sh ./ci/deploy.sh release/revision.txt
            - step:
                name: Verify rollout
                script:
                  - sh ./ci/check-health.sh
```

**Assumption:** `ci/deploy.sh` and `ci/check-health.sh` actually exist, work in the image/runner, and have been reviewed. If missing, the script fails; this is a structural example, not a complete release.

For a deployment stage:

- Child steps **run sequentially**, not as a parallel group.
- Child steps inherit **Staging's context and deployment variables**.
- On Docker runtime, each step still runs in its own container; use artifacts/external storage when a later step needs files from an earlier step.
- A deployment stage can hold the **environment lock across multiple steps**, preventing another pipeline from deploying between Publish and Health check.
- Child steps **cannot override `deployment`** set on the stage—for example, you cannot switch a child step to Production.
- A stage cannot contain a **parallel group** or an individual **`trigger: manual`** step; manual sits at the stage level. Any parallel group must be placed outside the stage.

### 10.1. Rerun and Redeploy

Atlassian allows rerunning an incomplete step within a deployment stage **as long as artifacts have not expired and no newer deployment to the same environment has occurred**. For a stage that has already completed successfully, redeploying requires re-running **the entire stage**. Do not arbitrarily use an old artifact to overwrite a newer state; check release ID, data migrations, locks, and permissions.

## 11. Manual Deployments and Deployment Permissions

### 11.1. Manual Gate

`trigger: manual` lets a user start a step/stage in the Pipelines UI once preceding steps have succeeded. Per documentation, the user clicking manual needs **Write** permission on the repository. A manual step/stage:

- **Cannot be the first element** of a commit-triggered automatic pipeline.
- Runs strictly in sequence; you cannot skip a failed or unrun preceding step.
- If you want the entire pipeline to run on demand, use `pipelines.custom`.
- May depend on previously created artifacts; Pipelines artifacts are usually retained for **14 days**, so do not delay a manual gate past artifact expiration.

```yaml
pipelines:
  branches:
    main:
      - step:
          name: Verify release
          script:
            - test -f bitbucket-pipelines.yml
      - step:
          name: Publish production release
          deployment: production
          trigger: manual
          script:
            - sh ./ci/deploy.sh
```

The deploy command is a **repo-dependent placeholder** and will fail if the script is missing. Manual does not mean only someone with a release owner title can click it; you must verify **deployment permissions** and organizational policy.

### 11.2. Premium Deployment Permissions

Bitbucket Cloud **Premium** lets you restrict permissions per environment:

- Restrict deployment to admins only when the corresponding option is enabled.
- Allow specific **users/groups** to trigger deployments.
- Restrict which **branches or patterns** are allowed to deploy.
- In some cases, automatic or scheduled deployments can also be **paused** and require an authorized person to resume them.

Path: **Repository Settings → Pipelines → Deployments → select environment → Deployment permissions** (exact button labels may vary across UI updates).

| Mechanism | What does it control? | What it does NOT replace |
| --- | --- | --- |
| `trigger: manual` | Whether human action is required for the step to run. | Fine-grained Production permissions. |
| **Deployment permissions** | Who/which branch can use an environment, especially on Premium. | Code review and quality verification. |
| **Branch restrictions** | Who can push/merge into `main` or protected branches. | Per-environment deployment permissions. |
| **Merge checks** | Tests/reviews/approvals before a PR merges. | Post-deployment health checks. |

Do not grant Production Admin rights to every CI step. Separate duties among developers, reviewers, variable managers, deployers, and automation accounts.

### 11.3. One Deployment In Progress per Environment

Bitbucket Cloud limits each environment to **one deployment in progress** at a time. If another pipeline tries to deploy to the same environment, the later run may be **paused**. Inspect which pipeline holds the environment, which release takes priority, and resume only after the prior run completes; do not disable protections just to clear a paused run.

## 12. Tracking Results in the Deployments Dashboard

After a step/stage with `deployment` has executed:

1. Open the repository → **Deployments**.
2. Select the `test`, `staging`, or `production` environment.
3. View deployment history, commits, and status.
4. Open a deployment summary to inspect version info, timestamp, and changes since the previous deployment.
5. Follow the pipeline/build link to view step logs.
6. For manual deployments, check who triggered the run when available.
7. Verify on the **target system**: image digest, release ID, readiness, HTTP error rate, and application logs.

**Do not treat a green dashboard as absolute proof.** Bitbucket primarily knows the script/step exit status; if a script returns exit code 0 before rollout finishes or merely prints "Done", the dashboard can still show success. A deployment step should wait for actual rollout and health checks before returning exit code 0.

### 12.1. Minimum Audit Information

| Data | Meaning |
| --- | --- |
| Workspace, repository, branch | Identifies release source and scope. |
| Commit SHA, artifact digest | Traces the exact code being run. |
| Environment name/UUID | Identifies Test/Staging/Production target. |
| Pipeline UUID, build number, step UUID | Correlates CI logs and execution. |
| Triggering principal | Records the responsible person/automation. |
| Timestamp and health result | Supports monitoring and incident response. |
| Release/rollback ID | Tracks versions before and after an incident. |

## 13. Credential Rotation, Artifacts, and Rollback

### 13.1. Environment-Scoped Secrets

- Staging and Production **must not share permissions**, even if both use the variable name `DEPLOY_TOKEN`.
- Do not place a Production secret at Workspace/Repository level when only one deployment environment needs it.
- Mark as Secured or use a secret manager; enforce expiration and least privilege.
- Never let unreviewed PR code run with Production deploy secrets.
- When a token needs rotation, create the new credential on the target, update **the right environment**, test in a controlled run, and then revoke the old token.
- Do not change a Workspace variable of the same name and expect it to replace a higher-precedence Deployment variable.

### 13.2. Why Does Artifact Promotion Matter?

An artifact built and tested at commit `C` should be promoted via an **immutable digest** to Test, Staging, and then Production. Do not rebuild from a branch at each stage, because dependencies, images, and toolchains can drift. Pipelines artifacts have size and retention limits, so long-term releases need an artifact/container registry with immutability policies and signature/checksum verification.

### 13.3. Rollback Is More Than One Button

When a Production release fails:

1. Identify the previously known-good artifact/digest and commit.
2. Assess database migrations, data, and backward compatibility; rolling back the app might not roll back the schema.
3. Inspect the current deployment and any queued release steps.
4. Trigger **redeploy/rollback via an authorized workflow**, using a trusted artifact and environment permissions.
5. Verify release ID, health, metrics, and user errors; record audit details.

Bitbucket provides a dashboard and supported redeploy actions, but **does not automatically revert all cloud resources or data**. Do not rerun an old step if a newer deployment has occurred without verifying the current state first.

## 14. Sandbox Lab: Verifying Variables Without Releasing an Application

### 14.1. Preparing an Isolated Environment for the Lab

In a test repository, e.g., `acme-eng/deployment-lab`:

1. Enable Pipelines.
2. Create an environment **`lab-verification`** of type **Test** under **Settings → Pipelines → Deployments**.
3. Add a non-secured deployment variable `APP_MODE=sandbox`.
4. Add a secured variable `LAB_ACCESS_KEY` using **a dummy string with no real permissions** to practice checking secret presence.
5. Do not connect this test to any real production endpoint or real credential.

### 14.2. Runnable YAML in the Prepared Sandbox

```yaml
image: alpine:3.20

pipelines:
  custom:
    verify-deployment-variables:
      - step:
          name: Verify pipeline prerequisites
          script:
            - test -f bitbucket-pipelines.yml
            - 'echo "Sandbox commit: $BITBUCKET_COMMIT"'

      - step:
          name: LAB ONLY - deployment context check
          deployment: lab-verification
          script:
            - test "$APP_MODE" = sandbox
            - test -n "$LAB_ACCESS_KEY"
            - test "$BITBUCKET_DEPLOYMENT_ENVIRONMENT" = lab-verification
            - echo "Variables validated; no application deployed"
```

**Tracking warning:** Because this is a `deployment` step, Bitbucket **can create a successful record** on the Deployments dashboard even though the script **does not release any software**. Therefore, label it **LAB ONLY** and use an isolated test environment only—never use this pattern on Production.

### 14.3. Lab Steps

1. Commit the YAML to branch `feature/deployment-lab`.
2. Open **Pipelines → Run pipeline**, select the branch and custom pipeline `verify-deployment-variables`.
3. Inspect step `Verify pipeline prerequisites`: it only checks the file and commit.
4. Inspect step `LAB ONLY`: tests variable presence and environment name; **does not print `LAB_ACCESS_KEY`**.
5. Open **Deployments → lab-verification** and view the record linked to the pipeline.
6. Run a negative test separately: change `APP_MODE` to `wrong` in the lab, rerun, and verify the step fails.
7. Restore `APP_MODE=sandbox`; try setting a different `APP_MODE` at Repository level while Deployment has `sandbox` and prove Deployment wins when there is no Pipeline override.
8. Record sanitized HTTP/log/status results in your lab report; revoke the dummy string afterward.

| Test Case | Expected Result |
| --- | --- |
| T1: Correct environment and `APP_MODE=sandbox`. | Lab step PASSES. |
| T2: Secured `LAB_ACCESS_KEY` has a value. | `test -n` passes, secret not printed. |
| T3: Wrong `APP_MODE`. | Lab step FAILS, failure visible in pipeline. |
| T4: Repository variable with same name, Deployment = `sandbox`. | Deployment variable wins. |
| T5: Missing `LAB_ACCESS_KEY`. | Step fails closed; missing secret is not treated as success. |
| T6: Check Deployments dashboard. | Lab context record exists; **no real app deployed**. |

**Passing criteria:** The learner can explain the difference between a **Bitbucket deployment record** and an **actual deploy**, verify environment variables, maintain secured logging, and observe fail status on missing/invalid config.

## 15. Team PAYMENTS Scenario: Using One Artifact for Three Targets

Suppose team `PAYMENTS` owns repository `checkout-api`. An writes features, Binh reviews PRs, Chi is release owner, and Dung operates runners/CI.

A release merged at commit `C` is built into artifact `checkout-api@sha256:...` and progresses through:

| Stage | Variables/target | People and policy | Evidence |
| --- | --- | --- | --- |
| **Build** | No Production credentials. | CI checks code after merge. | Commit C, artifact digest. |
| **Test** | Test `DEPLOY_TARGET` and credentials. | Can run automatically after CI. | Smoke tests. |
| **Staging** | Dedicated Staging target/credentials. | Manual after Test; QA approval. | E2E, release candidate. |
| **Production** | Dedicated Production target/credentials. | Manual + Premium deployment permissions + protected branch. | Health/metrics + release ID. |

After Production runs, Dung checks the release digest on the target system and reconciles it with the dashboard. If the system fails, the release owner follows the rollback workflow to a verified artifact; they do not create a new build and call it a rollback.

**Failure scenario:** someone runs a pipeline passing a run-time `DEPLOY_TARGET` variable with the same name pointing to a different host. Because Pipeline level has higher precedence than Deployment, an unchecked script deploys to the wrong place. Mitigation: **disallow arbitrary overrides of target/secret names**, enforce host/audience allowlists, restrict who can trigger deployments, and manage approvals independently.

## 16. Common Deployment Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| YAML reports invalid environment. | `deployment` name does not match a created environment or wrong YAML nesting. | Check Settings → Deployments, name/type, and property placement. |
| Production before Staging rejected. | Wrong environment type order. | Test → Staging → Production. |
| Step named "Deploy" missing from dashboard. | Missing `deployment` property or step has not run. | Check property/context and trigger. |
| Dashboard shows PASS but app unchanged. | Script only ran `echo` or exited 0 too early. | Execute real release and wait for health/rollout. |
| `DEPLOY_TOKEN` is empty in build step. | Deployment variables do not apply to regular build steps. | Use only in a step/stage with the right environment. |
| Production deploys to staging target. | Variable override or wrong environment selected. | Check precedence, run inputs, and allowlist. |
| Secret appears in artifact/log. | Masking does not block every output path. | Revoke/rotate, investigate, fix runner/script and permissions. |
| Cannot click `trigger: manual`. | Previous step failed, missing Write/permission, or artifact expired. | Check logs, permissions, retention, and step state. |
| Production pipeline paused. | Another deployment in progress or Premium deployment permissions. | Check environment/owner and resume legitimately. |
| Deployment stage rejects parallel. | Stages do not support parallel inside. | Place parallel groups outside the stage. |
| Child step overriding `deployment` fails. | Stage property cannot be overridden at step level. | Split into another stage or adjust stage context. |
| `BITBUCKET_DEPLOYMENT_ENVIRONMENT` empty. | Not inside a matching deployment step. | Check `deployment` property and trigger. |
| YAML templating does not substitute secret. | Deployment/secured variables are unavailable at parse time. | Use `$DEPLOY_TOKEN` at runtime in script. |
| External deploy API returns 401/403. | Expired token, wrong target, scope, or OIDC trust policy. | Verify environment-specific secret, permissions, and rotation. |
| Rerunning an outdated release. | Expired artifacts or newer deployment exists. | Check digest/registry and redeploy procedure. |
| Two pipelines contend to deploy Production. | One deployment in progress per environment. | Coordinate schedules and queues. |
| Production token exposed in PR pipeline. | Overly broad credential or unisolated script/runner. | Scope secrets, branch protections, and deployment permissions. |

**Diagnostic sequence:** (1) repository/branch/commit, (2) environment name/type, (3) YAML property, (4) highest-precedence variable source, (5) user/branch/token permissions, (6) artifact/digest, (7) runner/CLI/exit code, (8) target system state and audit. Never grant Admin or drop branch protection just to silence a 403.

## 17. Pre-Release Checklist

**Pipeline and artifacts:**

- [ ] Environments created with exact names/types, ordered Test → Staging → Production.
- [ ] Build/test separated from deployment; only tested artifacts are promoted.
- [ ] `deployment` placed on the right step/stage; not confused with `environment`.
- [ ] Deploy script is real, with timeouts, idempotency, health checks, and proper exit codes.
- [ ] Artifacts/digests have sufficient retention and a registry for long-term releases.
- [ ] Manual steps are not first in an automatic pipeline and do not bypass earlier checks.
- [ ] Deployment stages contain sequential steps without nested parallel/manual child steps.

**Variables, security, and permissions:**

- [ ] `DEPLOY_TARGET` and `DEPLOY_TOKEN` are separated per environment.
- [ ] Precedence Pipeline > Deployment > Repository > Workspace is understood; sensitive names cannot be overridden.
- [ ] Secured variables never appear in code, logs, artifacts, or URLs.
- [ ] Variable/runner/deployment administrators operate with least privilege.
- [ ] Branch restrictions, merge checks, and Premium deployment permissions (if needed) are verified.
- [ ] OIDC trust policy or secret provider is scoped per repo and environment.
- [ ] Unreviewed PR code never runs with Production tokens.

**Observability and recovery:**

- [ ] Dashboard/CI logs accurately record commit, environment, owner, and release ID.
- [ ] Health checks and monitoring verify the target system post-deploy.
- [ ] Credential rotation/revocation and change audit procedures exist.
- [ ] Immutable artifact/rollback plan is tested.
- [ ] Verified in sandbox without using real Production secrets or targets.

## 18. Self-Check Questions

**Q1.** Does declaring `deployment: production` alone deploy the application?  
**A:** No. The property provides context and tracking; `script` must execute and verify the release.

**Q2.** Where are deployment environments managed?  
**A:** **Repository Settings → Pipelines → Deployments**.

**Q3.** What are the three default environment groups?  
**A:** Test, Staging, and Production.

**Q4.** An environment named `uat` belongs to Staging; what goes in YAML?  
**A:** `deployment: uat`—use the **Name**, do not substitute the Type.

**Q5.** If all three types appear in one pipeline, what is the required order?  
**A:** Test → Staging → Production; having all three is not mandatory.

**Q6.** Is `deployment` a property of `script` or `step`?  
**A:** Of `step` or `stage`, not a command inside `script`.

**Q7.** Workspace, Repository, and Deployment all define `DEPLOY_TARGET`, with no Pipeline override: which value is used in a deployment step?  
**A:** The Deployment variable takes precedence over Repository and Workspace.

**Q8.** Can a Pipeline variable passed at runtime override a Deployment variable of the same name?  
**A:** Yes. Restrict inputs and validate allowlists to protect Production.

**Q9.** Does `export TOKEN=...` in a Build step automatically carry over into a Docker Deployment step?  
**A:** No. Each Docker step has an isolated environment; configure environment-scoped secrets properly.

**Q10.** Is it safe to print a Secured variable to logs just to verify it?  
**A:** No. Masking does not prevent all encoding/exfiltration methods; check presence without printing the value.

**Q11.** How do `environment` and `deployment` differ?  
**A:** Both supply environment context, but `deployment` also creates release tracking on the Deployments dashboard.

**Q12.** Can `trigger: manual` be placed on the first step of an automatic pipeline?  
**A:** No. For a completely manual pipeline, use a `custom` pipeline.

**Q13.** Does repository Write access always allow deploying to Production?  
**A:** No, when the environment uses Premium deployment permissions restricting users/groups/branches.

**Q14.** What happens if two deployments try to enter a busy Production environment at once?  
**A:** Bitbucket allows only one deployment in progress per environment; the later run may be paused.

**Q15.** Why promote the same artifact instead of rebuilding on Staging/Production?  
**A:** To avoid drift in dependencies, base images, timestamps, or toolchains; the same digest proves consistency.

**Q16.** Can a child step inside a deployment stage override `deployment`?  
**A:** No. Split into a separate stage if a different deployment environment is needed.

**Q17.** Should a secured deployment variable be used in YAML parse-time templating?  
**A:** No. Deployment/secured variables are unavailable during YAML parsing; reference them in `script` at runtime.

**Q18.** Does enabling OIDC on a step automatically grant cloud deploy permissions?  
**A:** Not yet. You need a trust policy scoped to the right repo/environment/audience and a real deployment script.

**Q19.** A deployment step is green, yet the health endpoint returns HTTP 500—is the deployment done?  
**A:** No. Verify actual rollout/health and make the script fail if the system is unhealthy.

**Q20.** If a manual gate waits so long that the artifact expires, should you try to deploy an old stale copy anyway?  
**A:** No. Create a valid new pipeline/release or pull an immutable artifact stored in a registry per approved workflow.

## 19. Key Takeaways

Managing deployments on Bitbucket Cloud starts with **creating environments**, declaring `deployment` on the proper step/stage, and using scripts that **actually deploy and verify target state**. Deployment variables let you reuse names like `DEPLOY_TARGET` and `DEPLOY_TOKEN` with different values across Test/Staging/Production; the primary precedence rule is **Pipeline > Deployment > Repository > Workspace**. Never let pipeline inputs or output variables unintentionally override secrets or targets. Combine **secured variables, OIDC when appropriate, manual gates, Premium deployment permissions, protected branches, artifact promotion, dashboard auditing, and real health checks** to prevent mis-deployments and protect Production.

### Official References

- [Atlassian — Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/): creating environments, types/order, variables, dashboard, and one deployment in progress per environment.
- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): Pipeline/Deployment/Repository/Workspace precedence, secured variables, and default variables.
- [Atlassian — Variable sharing](https://support.atlassian.com/bitbucket-cloud/docs/variable-sharing/): shared output variables and override rules.
- [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/): `deployment`, `environment`, `oidc`, and `trigger` properties.
- [Atlassian — Stage options](https://support.atlassian.com/bitbucket-cloud/docs/stage-options/): deployment stages, context/lock, limitations, rerun/redeploy.
- [Atlassian — Set custom deployment permissions for your environments](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/): Premium permissions and impact on deployment runs.
- [Atlassian — Scheduled and manually triggered pipelines](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-triggers/): manual gates, custom pipelines, and execution permissions.
- [Atlassian — Bitbucket deployment guidelines](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-deployment-guidelines/): artifact promotion, deployment review, and rollback.
- [Atlassian — YAML templating](https://support.atlassian.com/bitbucket-cloud/docs/yaml-templating/): parse-time variables and deployment/secured variable limitations.
- [Atlassian — Track deployment status on pull requests](https://support.atlassian.com/bitbucket-cloud/docs/track-deployment-status-on-pull-requests/): deployment status per commit/PR.
- [Atlassian — Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/): step identity and external trust configuration.
