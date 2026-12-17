# Managing Variables Across Workspaces, Repositories, and Deployment Environments

> **Module:** `COLLABORATION_BITBUCKET` — learn how to organize team collaboration on Bitbucket across workspaces, Git repositories, permissions, branches, pull requests, and code reviews; apply merge checks, Bitbucket Pipelines, webhooks, runners, and security measures to manage code changes and releases as a team.  
> **Chapter:** Advanced Pipelines  
> **Scope:** **Bitbucket Cloud Pipelines**; do not apply mechanically to Bitbucket Data Center or other CI/CD systems. All URLs, workspaces, repositories, and configuration values in this lesson are **hypothetical** examples; deployment commands should only be executed when authorized by the team with real scripts prepared.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **default variables**, **workspace variables**, **repository variables**, **deployment variables**, pipeline runtime inputs, and variables shared across steps.
2. Choose the right scope for each configuration item to reduce duplication, prevent information leaks, and avoid accidentally using production credentials.
3. Explain the precedence order **pipeline > deployment > repository > workspace** per Bitbucket Cloud variable documentation, along with special behaviors of output variables and shell variables.
4. Create/update variables in the UI with appropriate permissions, mark secrets as **Secured**, and understand the limitations of log masking.
5. Reference variables properly in `bitbucket-pipelines.yml`: `$API_BASE_URL` resolves at runtime; `${{IMAGE_NAME}}` is YAML templating evaluated at parse time.
6. Attach a `step` or `stage` to the exact **deployment environment** so it receives environment-specific variables and appears on the Deployments dashboard.
7. Design a test → staging → production pipeline with role-based permissions, manual approvals, and least-privilege secret scoping.
8. Use output variables to share **non-sensitive metadata** between steps without passing tokens through this mechanism.
9. Diagnose empty variables, precedence mismatches, permission errors, masking issues, cross-environment variable leaks, and race conditions in parallel steps.
10. Verify configurations safely in a lab with concrete evidence without printing secret values to logs.

## 1. The Big Picture: What Are Variables in Bitbucket Pipelines?

A **pipeline** consists of steps executing build, test, and deployment commands. These steps require different configuration values:

- Product names and test commands may be **identical across many repositories**.
- API paths or container image names may be **specific to a single repository**.
- Endpoints, regions, cloud accounts, and tokens may **differ between staging and production**.
- Commit SHAs or build numbers are **automatically generated** by Bitbucket on each run.
- Build versions or artifact names may be **computed at runtime** and passed to a subsequent step.

Instead of committing values into YAML, administrators can define **variables** at the workspace, repository, and deployment environment levels. Pipelines injects them as **environment variables** for scripts running inside the container or runner.

```mermaid
flowchart TD
    W["Workspace variables\nShared across repositories"] --> R["Repository variables\nValues specific to one repo"]
    R --> S["Build / Test step"]
    R --> E["Deployment environment\nstaging / production"]
    E --> D["Deployment step / stage"]
    V["Default variables\nBITBUCKET_COMMIT, ..."] --> S
    V --> D
    C["Custom pipeline input\n(if present)"] --> S
    C --> D
    S --> OUT["Output variables\nnon-sensitive runtime metadata"]
    OUT --> D
    D --> AUDIT["Deployments dashboard\nstatus, environment"]
```

The arrows in the diagram illustrate **configuration sources**, not that every step automatically receives deployment secrets. An environment's variables are injected only into steps or stages bound to that environment that pass relevant permission checks.

### Why Not Hardcode Values in YAML?

What you should not do:

```yaml
pipelines:
  branches:
    main:
      - step:
          script:
            - export PROD_PASSWORD=real-secret-value
            - ./deploy.sh
```

A secret placed in YAML enters **Git history** and can appear in pull requests, artifacts, clones, and any environment that reads source code. Removing the line in a later commit does not revoke the secret; once exposed, it must be rotated/revoked according to incident policy.

Instead, do this:

```yaml
pipelines:
  branches:
    main:
      - step:
          name: Deploy production
          deployment: production
          script:
            - test -n "$DEPLOY_TOKEN"
            - ./scripts/deploy.sh production
```

In the second example, `DEPLOY_TOKEN` is a **Secured** variable on the `production` deployment environment; the script only references the variable without declaring its value. `scripts/deploy.sh` is a project-authored script, not a file generated by Bitbucket.

## 2. Map of Variable Types and Scopes

| Variable type | Where is it defined? | Scope of availability | Typical owner |
| --- | --- | --- | --- |
| **Default (built-in)** | Automatically provided by Bitbucket at runtime | Steps matching the pipeline context | Bitbucket; not user-created |
| **Workspace** | Workspace settings → Pipelines → Workspace variables | Pipeline builds across repositories in the workspace | Workspace admin |
| **Repository** | Repository settings → Pipelines → Repository variables | Pipeline builds of **one** repository | Repository admin |
| **Deployment** | Repository settings → Pipelines → Deployments → environment | Steps/stages bound to that specific environment | Repository admin or authorized role |
| **Pipeline/custom input** | Values entered when triggering a custom pipeline or supported orchestration config | The triggered pipeline run | User permitted to trigger the run |
| **Output (shared)** | Step writes `KEY=value` to the variable sharing file and lists it in `output-variables` | **Subsequent steps** in the same pipeline run | Step producing the metadata |
| **Shell-local** | `export VAR=value` inside a step | The shell and child processes of **that step only** | Script author |

**Do not conflate these seven types.** For instance, `export RELEASE_TAG=...` in a Build step does not automatically make `RELEASE_TAG` available in a Deploy step, because steps run in separate execution environments. To pass metadata, use output variables or artifacts as designed.

### 2.1. Common Default Variables

| Variable | Meaning | Notes |
| --- | --- | --- |
| `BITBUCKET_COMMIT` | Commit SHA that triggered the build | Use for build/artifact traceability rather than branch names |
| `BITBUCKET_BUILD_NUMBER` | Sequential build number | Metadata only; do not use as a secret |
| `BITBUCKET_WORKSPACE` | Current workspace slug | Preferred over deprecated `BITBUCKET_REPO_OWNER` |
| `BITBUCKET_REPO_SLUG` | Repository slug | Useful for building API links or artifact paths |
| `BITBUCKET_BRANCH` | Branch name when applicable | Absent in certain run types such as tags |
| `BITBUCKET_TAG` | Tag name if running a tag pipeline | Check existence before use |
| `BITBUCKET_PR_ID` | Pull request ID in PR pipelines | Should not be assumed present in branch pipelines |
| `BITBUCKET_DEPLOYMENT_ENVIRONMENT` | Environment name during deployment runs | Absent in regular non-deployment steps |
| `BITBUCKET_PIPELINES_VARIABLES_PATH` | Path to file for exporting output variables | Never write secrets into this shared file |

Example reading **only non-sensitive metadata**:

```bash
printf 'Repository: %s/%s\n' "$BITBUCKET_WORKSPACE" "$BITBUCKET_REPO_SLUG"
printf 'Commit: %s\n' "$BITBUCKET_COMMIT"
printf 'Build number: %s\n' "$BITBUCKET_BUILD_NUMBER"
```

Do not run unbounded `printenv`/`env` in pipeline logs, as they may expose secrets.

## 3. Workspace Variables: Shared Configuration

A workspace contains multiple repositories, for example:

```text
acme-engineering/
  checkout-api
  order-service
  catalog-service
```

All three can share **non-sensitive configuration keys** such as:

| Variable name | Example value | Reason to place at workspace |
| --- | --- | --- |
| `ORG_NAME` | `CommercePlatform` | Shared across repos |
| `NODE_RUNTIME_CHANNEL` | `lts` | Team runtime policy |
| `ARTIFACT_NAMESPACE` | `commerce-services` | Artifact naming convention |
| `SECURITY_SCANNER_URL` | `https://scanner.example.org` | Shared service endpoint if permitted |

These values are **illustrative**. A runtime channel variable does not automatically alter `image:` in YAML unless valid YAML templating and a real image tag are used.

### 3.1. Creating a Workspace Variable in the UI

Users with **workspace admin** permissions:

1. Navigate to the target Bitbucket Cloud workspace.
2. Open **Workspace settings → Pipelines → Workspace variables**.
3. Click **Add variable** (or the equivalent action).
4. Enter the name, e.g., `ORG_NAME`, and sample value `CommercePlatform`.
5. If the value is a credential, enable **Secured** before saving.
6. Save and verify the variable appears in the list.
7. Run a **lab** pipeline to confirm **the variable is present** in the intended step.

Menu labels may vary slightly across UI updates. Workspace variable creation permissions are not automatically granted to every user with repository push access.

### 3.2. When Should You Avoid Workspace Scope?

If you have a `PROD_DEPLOY_TOKEN` for **only one application**, do not place it at workspace scope just for convenience. Workspace variables can be exposed to builds across many repositories in the workspace, widening the blast radius if a single repository or pipeline config is poorly controlled. Prefer repository-scoped or **`production` deployment-scoped** secrets.

## 4. Repository Variables: Customizing a Single Application

In `checkout-api`, a team might define:

| Name | Illustrative value | Type |
| --- | --- | --- |
| `SERVICE_NAME` | `checkout-api` | Non-sensitive |
| `API_BASE_URL` | `https://dev-api.example.org` | Non-sensitive if URL is permitted to be public |
| `CONTAINER_REPOSITORY` | `checkout-api` | Non-sensitive |
| `INTEGRATION_API_TOKEN` | Value issued by secret manager | **Secured** |
| `ENABLE_EXPERIMENTAL_TESTS` | `false` | Non-sensitive |

### 4.1. Steps

1. Open the exact Bitbucket Cloud repository.
2. Go to **Repository settings → Pipelines → Repository variables**.
3. A repository admin chooses to add a new variable.
4. Enter a valid name and value.
5. Select **Secured** for secrets, then save.
6. Verify the variable is in **the correct repository**, not a similarly named project or workspace.
7. In a lab pipeline, verify the variable is set **without printing the secret value**.

Repository variables affect **all builds of that repository**, not just the `main` branch. Do not store production credentials here if only production deployment steps should access them.

### 4.2. Naming Rules

Per Atlassian:

- Use only letters, digits, and underscores `_`.
- **Case-sensitive**: `API_BASE_URL` differs from `api_base_url`.
- **Cannot start with a digit**.
- The documented **value** length limit is **120,000 characters**; do not abuse variables to store large files or artifacts.
- Avoid naming a variable `PATH`, as it can break command lookup inside steps.

Follow uppercase-with-underscores conventions such as `API_BASE_URL`, `DEPLOY_TOKEN`, and `SERVICE_NAME`. Avoid colliding with Bitbucket's built-in variables or standard shell environment variables.

## 5. Deployment Environments: Separating Test, Staging, and Production

A **deployment variable** is attached to a specific environment within **a single repository**. Variable names can match across environments while holding different values.

For example, a team creates three environments:

| Environment | `API_BASE_URL` | `DEPLOY_TOKEN` | Risk level |
| --- | --- | --- | --- |
| `test` | `https://test-api.example.org` | Test account secret | Lower |
| `staging` | `https://staging-api.example.org` | Dedicated staging secret | Medium |
| `production` | `https://api.example.org` | Dedicated production secret | Highest |

**Never reuse one omnipotent credential across all three environments** just because the variable names match. Isolate accounts, roles, and tokens per environment.

### 5.1. Creating and Governing Environments in Bitbucket

Users with repository admin rights:

1. Open the repository → **Repository settings → Pipelines → Deployments**.
2. Select an existing environment or click **Add environment** to create one.
3. Set the environment name, e.g., `staging`; the name must **match the YAML exactly**.
4. Inside that environment's settings, add `API_BASE_URL` and `DEPLOY_TOKEN`.
5. Mark `DEPLOY_TOKEN` as **Secured**.
6. For production, configure **deployment permissions** (permitted users/groups and branch restrictions) where supported by your plan and permissions.
7. Verify environment type ordering and the Deployments dashboard after running a lab pipeline.

Bitbucket Cloud provides **Test, Staging, and Production** environment types to organize deployments. When a pipeline defines multiple deployment steps, Atlassian requires the type order **test → staging → production**. Environment names can be chosen by the organization, provided they belong to the appropriate type.

### 5.2. Variable Scope of a Deployment Step

A step without a deployment binding:

```yaml
- step:
    name: Unit tests
    script:
      - npm test
```

does not automatically receive `DEPLOY_TOKEN` from `staging` or `production`. To inject deployment environment variables into the step within proper scope:

```yaml
- step:
    name: Deploy staging
    deployment: staging
    script:
      - test -n "$DEPLOY_TOKEN"
      - ./scripts/deploy.sh staging
```

`deployment: staging` must match the environment name in Repository settings. Anyone reading the YAML must understand: **naming a branch "staging" does not automatically inject deployment variables**. You must declare `deployment:` (or the corresponding supported stage/environment configuration) and satisfy permission checks.

### 5.3. Deployment Stage Sharing the Same Environment

If a single environment requires multiple steps (deploy + smoke tests), bind `deployment: staging` at the `stage` level:

```yaml
- stage:
    name: Deploy and verify staging
    deployment: staging
    steps:
      - step:
          name: Deploy application
          script:
            - ./scripts/deploy.sh staging
      - step:
          name: Smoke tests
          script:
            - ./scripts/smoke-test.sh staging
```

Per Bitbucket Cloud documentation, steps inside a deployment stage share the deployment variables, share environment context, and the stage holds the **deployment lock** throughout execution. Do not repeat `deployment: staging` on child steps when the parent stage already declares it.

### 5.4. `environment` and `deployment` Do Not Serve Identical Purposes

Recent Bitbucket Cloud documentation also describes the **`environment:`** attribute on steps/stages to attach an environment context (granting variable access subject to permission checks) without necessarily recording it as **a deployment action**.

- **`deployment: staging`**: used when **deploying/releasing**, integrating with the Deployments dashboard.
- **`environment: staging`**: used for tasks needing environment context per your current version's documentation (such as staging verification); check exact runtime and permission rules for the feature.
- Do not swap the two attributes arbitrarily just because they take the same environment name; verify Step/Stage options and actual environment types.

## 6. Precedence Order When Variable Names Collide

This is the most critical concept in multi-level variable management.

Per Atlassian's current **[Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)** documentation, the precedence order across variable levels is:

```text
Pipeline > Deployment > Repository > Workspace
(higher overrides lower, when names match and within applicable scope)
```

Distinguish **precedence** from **availability**: a deployment variable overrides a repository variable inside a **step bound to that deployment**, yet **is completely absent in a regular build step**.

### 6.1. Sample Value Matrix

Suppose `API_BASE_URL` is defined at multiple levels:

| Level | Hypothetical value |
| --- | --- |
| Workspace | `https://shared.example.org` |
| Repository `checkout-api` | `https://repo-dev.example.org` |
| Deployment `staging` | `https://staging.example.org` |
| Deployment `production` | `https://api.example.org` |

Expected effective value **when there are no pipeline-level overrides or colliding output variables**:

| Step | Environment attached? | Effective `API_BASE_URL` |
| --- | --- | --- |
| Build `checkout-api` | No | `https://repo-dev.example.org` |
| Unit test `checkout-api` | No | `https://repo-dev.example.org` |
| Deploy staging | `deployment: staging` | `https://staging.example.org` |
| Smoke test in staging stage | `stage.deployment: staging` | `https://staging.example.org` |
| Deploy production | `deployment: production` | `https://api.example.org` |
| Build in another repo without override | No | `https://shared.example.org` |

These URLs are purely illustrative. **Never print credentials during a precedence test.** To observe effective values, use an organization-approved non-sensitive variable such as `API_BASE_URL`, or check behavior with a script that only confirms the target host belongs to an allowlist without exposing real secrets.

### 6.2. Pipeline-Level Variables Can Override Deployment Variables

Some custom pipelines let authorized users **supply variables at trigger time**. Variable docs state that **Pipeline** scope takes precedence over **Deployment** scope.

Risk: if a pipeline accepts arbitrary `DEPLOY_TOKEN` or `API_BASE_URL` inputs, a user permitted to click Run could override values the team assumed were locked by the environment. Therefore:

- Never expose **production secret names** as arbitrary custom pipeline inputs.
- Only allow low-risk metadata inputs such as `RELEASE_LABEL` or `TEST_PROFILE` when genuinely needed.
- When using `allowed-values`, define explicit allowlists and re-validate them inside scripts.
- For production, validate the branch, commit SHA, environment, and approver **independently of variable comparisons**.
- Do not treat variable precedence as an authorization boundary; anyone able to edit YAML and run scripts must be accounted for in your threat model.

### 6.3. Output Variables Have a Special Rule

The [Variable sharing](https://support.atlassian.com/bitbucket-cloud/docs/variable-sharing/) documentation notes that output variables emitted by an earlier step can **override** workspace, repository, deployment, and custom pipeline variables of the same name in subsequent steps.

For example, if a build step accidentally exports `API_BASE_URL=...` as an output variable, a downstream deployment step could receive that value instead of its deployment environment setting. That is why you should give metadata distinct names like `BUILD_VERSION` or `ARTIFACT_NAME` and **never** use output variables to pass `DEPLOY_TOKEN`, `API_BASE_URL`, or production keys.

### 6.4. Shell Commands Can Override Values Inside the Same Step

Consider:

```bash
# Inside a step script
export API_BASE_URL="https://temporary.example.org"
./scripts/run-test.sh
```

The `API_BASE_URL` seen by `run-test.sh` is the new shell variable, even though Bitbucket injected one of the same name. That is standard shell behavior **within that step**, not Bitbucket modifying the setting in Repository settings. The next step does not automatically inherit this `export`.

**Recommendation:** avoid using `export` to overwrite core environment variables in YAML; use a distinct temporary variable name such as `TEST_TARGET_URL` and verify its origin clearly.

### 6.5. Caution Regarding Inconsistent Legacy Documentation

Some older or specialized support articles may describe different precedence details. When documentation appears conflicting, rely on the current **Variables and secrets** and **Variable sharing** pages for Bitbucket Cloud, then **verify with a non-sensitive variable in a lab repo**. Do not apply an old AWS credential precedence doc to infer Bitbucket variable precedence: the AWS CLI has its own internal resolution order after receiving environment variables.

## 7. Secured Variables: Value Masking and Protection Limits

A **Secured** variable is marked so Bitbucket protects its value in the UI and logs while injecting it into builds as an environment variable. When creating one:

1. Select the appropriate scope (workspace, repository, or deployment).
2. Enter a valid name, e.g., `DEPLOY_TOKEN`.
3. Check **Secured**.
4. Paste the value through an organization-approved channel.
5. Save; Bitbucket displays a padlock icon.
6. Do not expect to view the plaintext value again: to change it, you must **replace/rotate** it via the system controls.

### 7.1. Secured Does Not Mean Unleakable

Atlassian describes masking Secured values in build logs, including URL-encoded variants. However, **masking is not a sandbox against malicious pipeline code**:

- A script can deliberately transmit the secret to an external endpoint if the author controls the script.
- Code can transform the string before printing, preventing exact-match log masking from recognizing it.
- Secrets can leak via artifacts, screenshots, crash dumps, process arguments, or third-party tools.
- Users authorized to edit pipelines and trigger steps holding secrets have significant reach.
- A common or short secret string might also get masked in unrelated log lines, making logs harder to read.

Therefore, **combine secured variables with branch restrictions, PR reviews, merge checks, deployment permissions, runner isolation, and cloud IAM controls**. Never enable Secured and then allow every branch to run production deployments.

### 7.2. Practices to Strictly Avoid

```bash
# DO NOT do these in a pipeline holding secrets:
# env
# printenv
# set -x
# echo "$DEPLOY_TOKEN"
# curl "https://debug.example.org/?token=$DEPLOY_TOKEN"
```

When diagnosing configuration:

```bash
# Check presence without printing the value.
if [ -z "$DEPLOY_TOKEN" ]; then
  echo "Missing DEPLOY_TOKEN" >&2
  exit 1
fi
echo "Deployment credential is configured (value hidden)."
```

This snippet does not prove the token **has valid permissions or is unexpired**; verify that safely against the target API without logging the token.

### 7.3. Should You Use Workspace-Level Secrets?

Use them only if **multiple repositories genuinely must share the same service/privilege** and the organization has assessed the impact if one repository is compromised. Never share **a single production credential** across all repositories merely because workspace configuration is more convenient.

### 7.4. Secret Lifecycle

| Event | Required action |
| --- | --- |
| Create credential | Least privilege, named owner, expiration, and secure storage |
| Add to Pipelines | Choose narrowest scope, mark Secured, never hardcode |
| Change endpoint/role | Verify correct environment and test per policy |
| Staff or vendor change | Rotate/revoke old credentials |
| Suspected exposure | Incident response, immediate rotation, inspect logs/artifacts |
| Delete environment/repo | Revoke credential at external provider, not just in Bitbucket |
| Periodic audit | Confirm owner, scope, deploy permissions, and token expiry |

## 8. `bitbucket-pipelines.yml`: Build, Staging, and Production

The example below illustrates a **Build → Staging → Production** flow using variables across scopes. `scripts/deploy.sh` and `scripts/smoke-test.sh` are **hypothetical repository-provided scripts**, not built-in Bitbucket commands. Use only for design and testing in an authorized lab repository.

### 8.1. Variables Configured Outside YAML

| Scope | Variable name | Contents |
| --- | --- | --- |
| Workspace | `ORG_NAME` | `CommercePlatform` |
| Repository | `SERVICE_NAME` | `checkout-api` |
| Repository | `API_BASE_URL` | `https://repo-dev.example.org` |
| Staging | `API_BASE_URL` | `https://staging.example.org` |
| Staging | `DEPLOY_TOKEN` | **Staging** secret, Secured |
| Production | `API_BASE_URL` | `https://api.example.org` |
| Production | `DEPLOY_TOKEN` | **Production** secret, Secured |

### 8.2. Recommended YAML

```yaml
image: node:22

pipelines:
  pull-requests:
    "**":
      - step:
          name: Validate PR (no deployment secrets)
          script:
            - npm ci
            - npm test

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
          name: Deploy staging
          deployment: staging
          script:
            - test -n "$API_BASE_URL"
            - test -n "$DEPLOY_TOKEN"
            - ./scripts/deploy.sh staging

      - step:
          name: Verify staging
          script:
            - ./scripts/smoke-test.sh staging

      - step:
          name: Deploy production (manual)
          deployment: production
          trigger: manual
          script:
            - test -n "$API_BASE_URL"
            - test -n "$DEPLOY_TOKEN"
            - ./scripts/deploy.sh production
```

**Important observation:** the `Verify staging` step in this example does **not** set `deployment: staging`; if `smoke-test.sh` requires the staging `API_BASE_URL` or staging token, it **does not automatically inherit** deployment variables from the previous step. You have two options:

- Pass verified **non-sensitive** URLs via artifacts/metadata, or explicitly configure `TEST_TARGET_URL`.
- Group **Deploy staging + Verify staging** inside **a single deployment stage** with `deployment: staging` so both receive the deployment variables.

Do not arbitrarily attach `deployment: staging` to two separate independent steps if that would create two unwanted deployment records; use a stage when a single deployment spans multiple steps.

### 8.3. Staging Version Using a Deployment Stage

```yaml
pipelines:
  branches:
    main:
      - step:
          name: Build and test
          script:
            - npm ci
            - npm test

      - stage:
          name: Deploy and check staging
          deployment: staging
          steps:
            - step:
                name: Deploy
                script:
                  - test -n "$DEPLOY_TOKEN"
                  - ./scripts/deploy.sh staging
            - step:
                name: Smoke test
                script:
                  - ./scripts/smoke-test.sh staging

      - step:
          name: Deploy production
          deployment: production
          trigger: manual
          script:
            - test -n "$DEPLOY_TOKEN"
            - ./scripts/deploy.sh production
```

This is an illustrative skeleton and cannot deploy a real project without scripts, credentials, dependencies, and policies. It follows the environment type ordering **staging before production**.

### 8.4. Manual Triggers and Production Permissions

`trigger: manual` requires a user to click Run when the step is reached. **It does not replace deployment permissions.** On Bitbucket Cloud **Premium**, you can restrict which users/groups or branches are permitted to deploy to an environment. If your organization lacks that feature, design compensating controls externally such as least-privilege cloud roles, release approvals, branch restrictions, and governance policies.

**Do not treat `branch: main` alone as a sufficient secret boundary** if someone able to edit YAML or trigger pipelines can alter execution paths. Protect the code, reviews, execution permissions, environments, and cloud credentials together.

## 9. Runtime Variables and YAML Templating Are Two Different Mechanisms

There are two distinct evaluation times for variables in Bitbucket Pipelines:

| Reference syntax | When evaluated? | Valid variable sources |
| --- | --- | --- |
| `$VAR`, `${VAR}` | **Runtime** inside the shell/container | Environment variables actually present in the step |
| `${{VAR}}` | **Parse-time** of Pipelines YAML | Certain **non-secured** workspace/repo variables and supported built-ins |

### 9.1. Runtime Shell Expansion

```yaml
pipelines:
  default:
    - step:
        script:
          - test -n "$SERVICE_NAME"
          - printf 'Build number is %s\n' "$BITBUCKET_BUILD_NUMBER"
```

The shell reads values when the step runs. If `SERVICE_NAME` is unset or empty, `test -n` fails and the pipeline stops with a clear message.

### 9.2. Parse-Time YAML Templating

Suppose the repository has a **non-secured** variable `IMAGE_NAME=node:22`:

```yaml
image: ${{IMAGE_NAME}}

pipelines:
  default:
    - step:
        name: Build for ${{SERVICE_NAME}}
        script:
          - npm ci
          - npm test
```

`${{IMAGE_NAME}}` is substituted **before the step starts** and is supported in certain YAML fields such as image, name, cache paths, deployment/environment names, or scripts where supported. However:

- **Secured variables cannot be used in YAML templating.**
- **Deployment variables are unavailable at YAML parse time.**
- **Runtime output variables are unavailable at parse time.**
- Never write `${{DEPLOY_TOKEN}}` for a secret.
- Parse-time substitution is distinct from reading `$DEPLOY_TOKEN` in the shell inside an authorized step.

**Check [YAML templating](https://support.atlassian.com/bitbucket-cloud/docs/yaml-templating/) when targeting specific YAML fields.** Do not confuse this with YAML anchors `&name` and `*name`: anchors reuse YAML structure within the file and do not pull values from Variables settings.

### 9.3. Common Mistakes

| Written syntax | What happens |
| --- | --- |
| `image: ${{IMAGE_NAME}}` with non-secured `IMAGE_NAME` | Parser can substitute the value before execution |
| `image: $IMAGE_NAME` | Does not perform shell expansion because `image` is a YAML field, not a script |
| `script: - ./deploy.sh $DEPLOY_TOKEN` | Shell passes secret as a process argument, risking exposure; prefer subprocess env vars |
| `script: - ./deploy.sh ${{DEPLOY_TOKEN}}` | Secured templating is unsupported; risk of exposure if hardcoded |
| `deployment: ${{DEPLOY_ENV}}` | Use only when `DEPLOY_ENV` comes from a valid parse-time source and the environment exists |
| `echo $SERVICE_NAME` | Safe for non-secrets, though log hygiene still applies |

## 10. Sharing Metadata Between Steps with Output Variables

An `export` in step A does not automatically appear in step B. Bitbucket Cloud supports **variable sharing**:

1. Step A writes `KEY=VALUE` to the file path in `BITBUCKET_PIPELINES_VARIABLES_PATH`.
2. Step A lists `KEY` under `output-variables`.
3. **Steps starting after step A completes** receive `KEY` as an environment variable.

### 10.1. Example Passing a Non-Sensitive Build Version

```yaml
pipelines:
  default:
    - step:
        name: Compute build version
        script:
          - export BUILD_VERSION="0.1.$BITBUCKET_BUILD_NUMBER"
          - printf 'BUILD_VERSION=%s\n' "$BUILD_VERSION" >> "$BITBUCKET_PIPELINES_VARIABLES_PATH"
        output-variables:
          - BUILD_VERSION

    - step:
        name: Use build version
        script:
          - test -n "$BUILD_VERSION"
          - printf 'Version %s\n' "$BUILD_VERSION"
```

`BUILD_VERSION` is non-sensitive metadata. Never use this mechanism to pass tokens or passwords, because output variable values can appear in logs or pipeline metadata and **do not carry the same protections as Secured variables**.

### 10.2. Limits

Per [Variable sharing](https://support.atlassian.com/bitbucket-cloud/docs/variable-sharing/):

- Maximum of **50 output variables per pipeline run**.
- Maximum combined output variable size of **100 KB**.
- Output variable names must follow alphanumeric/underscore rules and cannot start with a digit.
- Step A's outputs are available **only after step A finishes**.
- Inside `parallel`, do not expect step B to read an output variable from step C running **concurrently**.
- Outputs do not automatically propagate into a **child pipeline**; declare `input-variables` explicitly where supported by child pipeline docs.
- An output variable from an earlier step can override variables of the same name from other scopes.

### 10.3. Never Use Output Variables to Cross Production Boundaries

Bad example:

```yaml
- step:
    name: Build untrusted branch
    script:
      - echo "DEPLOY_TOKEN=something" >> "$BITBUCKET_PIPELINES_VARIABLES_PATH"
    output-variables:
      - DEPLOY_TOKEN
```

In a pipeline containing a downstream deployment step, the name `DEPLOY_TOKEN` collides with the real credential, altering its effective value and causing misbehavior. Name output variables strictly in a metadata namespace such as `BUILD_VERSION`, `IMAGE_DIGEST`, or `ARTIFACT_NAME`.

**Separate secrets from metadata:** secrets must never travel through output variables, console logs, artifacts, or untrusted inputs. If sensitive values are needed in downstream steps, design the workflow around secret stores or identity federation so each step fetches least-privilege credentials for its own environment.

## 11. OIDC and Secret Managers: Reducing Reliance on Static Credentials

For cloud deployments, an advanced alternative is **OpenID Connect (OIDC)** between Bitbucket Pipelines and a resource server (AWS, GCP, Azure, Vault, or compatible providers). Instead of storing long-lived access keys in repository or workspace variables:

1. Create a trust relationship on the cloud identity provider.
2. Constrain the trust policy by workspace, repository, environment, and supported claims.
3. Configure the Pipelines step with **`oidc: true`**.
4. The step exchanges `BITBUCKET_STEP_OIDC_TOKEN` for **temporary credentials** matching the granted permissions.
5. Never print the token or place it in artifacts; credentials expire automatically and can be revoked via policy.

```yaml
pipelines:
  branches:
    main:
      - step:
          name: Check release input
          script:
            - test -n "$BITBUCKET_COMMIT"
      - step:
          name: Assume cloud role (outline)
          deployment: production
          trigger: manual
          oidc: true
          script:
            - test -n "$BITBUCKET_STEP_OIDC_TOKEN"
            - echo "OIDC token available; configure your cloud-specific role exchange."
```

This example **performs no deployment or role exchange**; the organization must configure its identity provider and cloud-specific CLI commands per official documentation. Never print `BITBUCKET_STEP_OIDC_TOKEN`, and do not assume `oidc: true` grants cloud access without an explicit trust policy.

In a branch pipeline, `trigger: manual` **cannot be placed on the first step**; hence this example includes a metadata check step before the manual production step. If the entire pipeline should run only on demand, use `pipelines: custom:` per Atlassian guidance.

OIDC reduces static token exposure but does not replace deployment permissions or PR/code reviews. A malicious step with a valid OIDC token can still exercise any permissions granted by the trust policy, so **cloud policies** must strictly constrain the repository, environment, and allowed actions.

Reference: [Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/).

## 12. Permissions and Environment Governance Policies

A variable cannot protect itself if the script reading it can be modified arbitrarily. Consider **three rings of control**:

1. **Who can change configuration?** Workspace admin, repository admin, and permissions to edit `bitbucket-pipelines.yml`.
2. **Who can run the step?** Branch triggers, custom/manual triggers, deployment permissions, and related policies.
3. **What is the step granted?** Variable scopes, cloud IAM roles, runner access, network routes, and secret stores.

### 12.1. Recommended Responsibility Matrix

| Task | Owner | Required controls |
| --- | --- | --- |
| Set workspace variables | Workspace admin | Only values genuinely needed across multiple repos |
| Set repository variables | Repository admin | Scope review, naming conventions, documented owner |
| Set staging variables | Repo/deployment admin | Dedicated staging token, marked Secured |
| Set production variables | Authorized repo/deployment admin | Dedicated production token, least privilege |
| Edit pipeline YAML | Developer with branch push rights via PR | Code review, branch restrictions |
| Merge YAML to `main` | Maintainer/reviewer per policy | Merge checks, current build status |
| Trigger production deploy | Authorized user/group | Manual approval and deployment permissions if available |
| View logs/artifacts | Authorized operations team | No secrets logged, appropriate retention |
| Rotate credentials | Integration owner + security/SRE | Revoke old token, verify service health |

### 12.2. Plan-Based Deployment Permissions

Atlassian documentation states **custom deployment permissions** are available only on **Premium**. When configured for a production environment, administrators can restrict which users/groups and branches may deploy. Some policies can automatically **pause a pipeline awaiting an authorized user** rather than running immediately.

If your environment lacks Premium or access to this feature, **do not** claim that adding `trigger: manual` achieves equivalent authorization. Implement compensating controls: branch permissions, protected release workflows, separate cloud roles, external approvals, and least privilege.

### 12.3. Pull Requests and Untrusted Code

- PRs may modify `bitbucket-pipelines.yml` or build scripts.
- Never run steps holding production secrets on branches/PRs where untrusted contributors can alter scripts.
- For forks and external contributions, evaluate secret access and runner exposure separately per policy.
- Never grant production write access to test jobs just to run end-to-end tests.
- Never treat the "Secured" badge in the UI as an exfiltration sandbox.
- Production deployments should release **already-tested artifacts** rather than arbitrarily rebuilding from an unverified branch.

### 12.4. Self-Hosted Runners and Network Boundaries

Self-hosted runners can reach internal networks and private services unavailable to Cloud-hosted runners. Therefore:

- Bind runners only to appropriately trusted repositories/workspaces; never run untrusted code on runners with production network/secret access.
- Separate runner pools by environment sensitivity if necessary.
- Clean workspaces, temporary files, Docker credentials, and logs between jobs per runner guidance.
- Restrict outbound egress and OS service permissions; apply host OS hardening.
- Never assume a Secured environment variable automatically cleans up files written to disk by scripts.

## 13. Variable Management Troubleshooting Table

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `$API_BASE_URL` empty in build step | Not defined at workspace/repo or typo in name | Check Settings and exact case |
| Variable exists in UI but container misses it | Pipeline ran on wrong repo, step, branch, or didn't restart run | Verify scope location and start a new build |
| Repository variable has no effect | Collides with pipeline, deployment, or output variable | Check precedence and all variable sources |
| Workspace variable overridden | Repository defines a variable with the same name | Inspect repo settings; test with a non-sensitive variable |
| Staging receives dev URL | Step is missing `deployment: staging` | Bind the right environment or deployment stage |
| Production receives staging URL | Wrong environment name in YAML or copied values | Verify environment name and permissions; halt deployment |
| Production token appears in test step | Secret placed too broadly at workspace/repo or wrong YAML scope | Move token to production environment and rotate if needed |
| `$DEPLOY_TOKEN` disappears from UI after saving | Marked Secured | Expected protection behavior; replace when updating |
| Build logs mask value yet secret leaks via artifact | Script wrote secret to a file/artifact | Revoke/rotate, stop exporting, and investigate |
| Basic shell commands fail to run | Variable named `PATH` created | Rename variable and restore `PATH` |
| Variable name `1_API_URL` rejected | Name starts with a digit | Rename to `API_URL_1` |
| `api_base_url` not read as `API_BASE_URL` | Case sensitivity | Standardize variable naming |
| `image: ${{IMAGE_NAME}}` not substituted | Variable missing at parse time or is Secured/deployment-scoped | Store non-secret image name at repo/workspace scope |
| `${{DEPLOY_TOKEN}}` not substituted | Secured variables are unsupported in YAML templating | Use `$DEPLOY_TOKEN` at runtime in an authorized step |
| Staging variable present in Deploy but missing in Smoke Test | Smoke test runs in a plain step outside deployment scope | Use a deployment stage or pass non-sensitive metadata |
| Cannot click deploy production | Deployment permissions, branch restrictions, or unauthorized actor | Admin reviews policy; do not bypass via another branch |
| Deployment step "paused" | Another deployment currently holds the environment lock | Check dashboard and complete/rerun per policy |
| `output-variables` missing in next step | Not written to path or missing from `output-variables` list | Check `BITBUCKET_PIPELINES_VARIABLES_PATH` and list entry |
| Output variable missing in parallel sibling | Both steps run concurrently | Place the consumer step after the `parallel` block |
| Passing output to child pipeline fails | Outputs do not propagate automatically | Use `input-variables` as supported |
| Output variable overrides production config | Output name collides with deployment variable | Rename output to metadata-only name |
| Too many output variables | Exceeded 50 variables or 100 KB limit | Trim count or use artifacts for non-secret data |
| OIDC token present but cloud returns AccessDenied | Mismatched trust policy, role, audience, or claims | Inspect OIDC integration and IAM policy |
| Cloud returns 401/403 for token | Expired, wrong region, role, or permissions | Check identity and permissions without printing token |
| Deploy uses old credentials after rotation | Secret manager/Bitbucket out of sync or stale run | Check run timestamp and re-execute rotation workflow |
| Pipeline YAML parse error | Wrong indentation, stage/step nesting, or missing environment | Run YAML validator and check config reference |
| Variables appear to "change randomly" | Multi-level governance lacks clear ownership | Document catalog and review names/precedence |
| PR branch can run production deploy | Uncontrolled trigger or permission rules | Block deploy path, assess exposed credentials, enforce permissions |

### Debugging Workflow Without Exposing Secrets

1. Choose an authorized **lab repo**; never test with production credentials.
2. Verify the variable was created at the right **workspace/repository/environment**.
3. Check the exact **spelling and case** in YAML without relying on assumptions.
4. Confirm the step has the proper `deployment:` or stage binding.
5. Check for name collisions across precedence tiers, including earlier `output-variables`.
6. Verify existence with `test -n "$VAR"`, **never printing secret values**.
7. For permitted non-secret variables, compare effective values against your expected matrix.
8. Inspect CI logs, deployment permissions, and the Deployments dashboard.
9. If a credential shows signs of exposure, **rotate/revoke first** and investigate afterward per incident policy.
10. After fixing, trigger a fresh pipeline run and verify on the **current commit**.

## 14. Real-World Scenario: Three Services, Three Environments

Team Commerce owns three repos: `checkout-api`, `order-service`, and `catalog-service`. They need build/test on PRs, staging deployment upon merge to `main`, and production deployment after approval.

### 14.1. Variable Partitioning

| Scope | Variable | Value / rationale |
| --- | --- | --- |
| Workspace | `ORG_NAME` | `CommercePlatform`, shared |
| Workspace | `NODE_RUNTIME_CHANNEL` | `lts`, shared policy if used |
| Repository `checkout-api` | `SERVICE_NAME` | `checkout-api` |
| Repository `checkout-api` | `IMAGE_REPOSITORY` | `checkout-api` |
| Repository `order-service` | `SERVICE_NAME` | `order-service` |
| Repository `catalog-service` | `SERVICE_NAME` | `catalog-service` |
| Checkout staging | `API_BASE_URL` | `https://staging-api.example.org` |
| Checkout staging | `DEPLOY_TOKEN` | Dedicated staging secret |
| Checkout production | `API_BASE_URL` | `https://api.example.org` |
| Checkout production | `DEPLOY_TOKEN` | Dedicated production secret |
| Repository `checkout-api` | `API_BASE_URL` | `https://dev-api.example.org` for build/test |

This is a **recommended** scoping pattern, not variables Bitbucket creates automatically. Production environments across repositories should each use dedicated accounts/roles or tightly scoped policies so one credential cannot unintentionally grant access across all services.

### 14.2. Flow of Change COM-142

```mermaid
flowchart TD
    PR["PR COM-142 (no prod token)"] --> TEST["Build + unit tests\nrepo/workspace variables"]
    TEST --> MERGE["Merge to main via merge checks"]
    MERGE --> STAGE["Deployment: staging\nstaging API_BASE_URL + staging token"]
    STAGE --> VERIFY["Smoke tests, QA"]
    VERIFY --> APPROVE{"Authorized and approved?"}
    APPROVE -- "No" --> HOLD["Hold release, no prod credentials exposed"]
    APPROVE -- "Yes" --> PROD["Manual deployment: production\nprod endpoint + prod token"]
    PROD --> MONITOR["Dashboard/monitoring/rollback"]
```

**Critical boundary:** staging and production deployments differ not only in variable values, but also in **credentials, roles, execution permissions, and approval gates**. If staging tests fail, never trigger production simply because the manual button is clickable.

### 14.3. Testing Precedence with Dummy Variables

In a lab (with no real secrets), intentionally set `API_BASE_URL` at three levels:

1. Workspace → `https://shared.example.org`.
2. Repository → `https://dev-api.example.org`.
3. Deployment `staging` → `https://staging-api.example.org`.

Run:
- Build step without deployment: expected value from repository.
- Deploy staging step: expected value from staging.
- Deploy production step with its own production variable: expected value from production.

Record results **using only dummy/non-secret URLs**, without recording or logging any production tokens. Clean up unused lab variables afterward.

### 14.4. Common Mistake in This Scenario

If an author adds `export API_BASE_URL=...` inside the Build script expecting Deploy production to pick it up, that assumption is **wrong** because steps are isolated. Worse, if Build emits an output variable of the same name, that output can override the deployment variable. Pass only `BUILD_VERSION` or artifact digests—never target endpoints or secrets.

## 15. Modifying, Rotating, and Rolling Back Variable Configurations

### 15.1. Changing Non-Secret Variables

1. Document the reason, owner, and scope of the change.
2. Check whether the same variable name exists at another scope.
3. Validate the change in test/staging first.
4. Run builds/smoke tests with safe logging.
5. Obtain policy approval before updating production if applicable.
6. Record the timestamp, verifying build/commit, and rollback plan.

If a value uses parse-time `${{VAR}}`, updating a repository variable affects **subsequent pipeline runs** when YAML is re-parsed; do not expect already-started runs to update retroactively.

### 15.2. Secret Rotation Workflow

1. Provision a new credential in the target system with **least privilege**.
2. Test the new credential in lab/staging if the integration type matches.
3. Replace the `Secured` variable in the exact scope (dedicated production scope).
4. Run an authorized deployment or health check without logging the token.
5. Revoke the old credential after confirming cutover per policy.
6. Audit old runs, artifacts, logs, and check for hardcoded occurrences.
7. Record the owner, reason, rotation timestamp, and next rotation date.

**Never simply delete a variable in Bitbucket** and assume the credential was revoked at the cloud provider. Actual token authority lives at the resource server or cloud provider.

### 15.3. When a Production Rollback Is Needed

A rollback is a **release process**, not merely reverting a variable to an older value. Verify:

- Which artifact or commit is currently running in production?
- Which region, cluster, or service account do production variables currently target?
- Are there database schema/data changes that cannot be rolled back simply by deploying older code?
- Who has authority to restore service, and can it be verified in staging?
- Do tokens need rotation or trust policies restored?

Never use `git push --force` or arbitrarily alter production variables during an emergency outside approved incident procedures.

## 16. Guided Lab Exercise

**Use only a Bitbucket Cloud sandbox workspace and repository.** Never create real cloud credentials or modify your organization's production environments without authorization.

### 16.1. Preparation

- Lab workspace: `acme-lab`.
- Lab repository: `checkout-api-training`.
- Appropriate admin permissions to create workspace/repository/deployment variables, or administrator assistance.
- Pipelines enabled in the lab repo with `bitbucket-pipelines.yml`.
- Create at least two lab environments, `staging` and `production`, without pointing at production infrastructure.
- Use placeholders and **non-sensitive** values to test precedence.
- If you lack permission to create workspace-level variables, document the model on paper and complete the repository/deployment exercises without requesting overly broad permissions.

### 16.2. Task A — Classify and Define Variables

1. Create workspace variable `ORG_NAME=CommerceLab`.
2. Create repository variable `SERVICE_NAME=checkout-api-training`.
3. Create repository variable `API_BASE_URL=https://repo-dev.example.org`.
4. Create deployment `staging` with `API_BASE_URL=https://staging.example.org`.
5. Create deployment `production` with `API_BASE_URL=https://prod.example.org`.
6. If permitted in the lab, create `LAB_SECRET` in staging/production marked **Secured**; the value must be a fake/test token and **never printed to logs**.
7. Record in a table which level overrides which, and who has permission to edit each level.

### 16.3. Task B — Verify Precedence

Create a pipeline that reads **only non-sensitive variables**:

```yaml
pipelines:
  custom:
    inspect-variable-scopes:
      - step:
          name: Repository-scope test
          script:
            - printf 'Repository URL = %s\n' "$API_BASE_URL"
      - step:
          name: Staging-scope test
          deployment: staging
          script:
            - printf 'Staging URL = %s\n' "$API_BASE_URL"
      - step:
          name: Production-scope test (lab only)
          deployment: production
          trigger: manual
          script:
            - printf 'Production LAB URL = %s\n' "$API_BASE_URL"
```

**Print only public dummy URLs in the lab.** Never swap `API_BASE_URL` for `DEPLOY_TOKEN` to print it. If deployment permissions are configured, verify the user clicking the manual step is authorized and record the result. Never run this example on a real environment holding sensitive endpoints or accounts.

### 16.4. Task C — Output Variables

1. In step A, compute `BUILD_VERSION` from `BITBUCKET_BUILD_NUMBER`.
2. Write `BUILD_VERSION=...` to `BITBUCKET_PIPELINES_VARIABLES_PATH`.
3. Declare `output-variables: [BUILD_VERSION]` on step A.
4. Read `BUILD_VERSION` in step B after step A and observe the result.
5. Try placing step B in the same `parallel` block as step A and explain why you cannot rely on the value.
6. Never use secrets as output variables; verify only non-sensitive metadata is passed.

### 16.5. Task D — Templating and Security

1. Create a **non-secured** repository variable `IMAGE_NAME=node:22` and test `image: ${{IMAGE_NAME}}`.
2. Explain why `${{LAB_SECRET}}` is not substituted if `LAB_SECRET` is Secured.
3. Compare `$API_BASE_URL` inside `script` with `${{API_BASE_URL}}` in YAML.
4. Inspect logs when `LAB_SECRET` is configured: verify **presence only** using `test -n`; never print the value.
5. If authorized to inspect policies, identify who can edit production variables and who can trigger production deployments.
6. Describe how to remediate a Build step unexpectedly receiving a production credential.

### 16.6. Completion Criteria

| Criterion | Evidence |
| --- | --- |
| Scope distinction | Workspace/repository/deployment used appropriately |
| Valid naming | No leading digit, case-sensitive, avoids `PATH` |
| Precedence | Lab results table using non-secrets |
| Deployment | YAML properly binds `deployment: staging`/`production` |
| Secured variables | Padlock visible, values never exposed |
| Pipeline YAML | Valid branch/step/stage structure |
| Templating | Understands parse-time vs. runtime; no secrets in templates |
| Output variables | Metadata only; no collision with secrets |
| Production permissions | Distinguishes manual triggers from deployment permissions |
| Security | No tokens written to logs or artifacts |
| Operations | Includes rotation, rollback, and troubleshooting plans |

### 16.7. Self-Check Questions

1. How do workspace variables differ from repository variables in scope?
2. Why should production secrets live in deployment environments rather than at workspace scope?
3. What does `Pipeline > Deployment > Repository > Workspace` mean in Bitbucket Cloud docs?
4. Does a normal test step receive `staging` deployment variables?
5. Why isn't naming a branch `staging` enough to automatically grant staging secrets?
6. Do `deployment: staging` and `environment: staging` have identical purposes?
7. Why should deployment steps follow the Test → Staging → Production environment type order?
8. When should you use a deployment stage instead of multiple independent deployment steps?
9. Why does `trigger: manual` not constitute production authorization on its own?
10. Which plan includes custom deployment permissions per the documentation?
11. Does `Secured` guarantee a malicious script cannot exfiltrate a secret?
12. Are `API_BASE_URL` and `api_base_url` the same variable?
13. Why should you avoid creating a variable named `PATH`?
14. How do `$API_BASE_URL` and `${{API_BASE_URL}}` differ in evaluation time and scope?
15. Why cannot secured or deployment variables be used directly in parse-time YAML templating?
16. Does `export BUILD_VERSION=...` in step A carry over automatically to step B?
17. Which file must be written and which attribute declared to share metadata between steps?
18. Should `DEPLOY_TOKEN` be placed in `output-variables`? Why or why not?
19. Why can a colliding output variable alter deployment configuration?
20. Are output variables automatically forwarded to child pipelines?
21. Which type of static secrets does OIDC help eliminate, and what policy is still needed on the cloud side?
22. What should you do if a production variable leaks into build logs or artifacts?
23. Why does deleting a secured variable in Bitbucket not necessarily revoke the cloud token?
24. When a production deploy hits 403, which permissions should be checked before requesting broader access?
25. If staging smoke tests need staging variables, how should you structure the steps/stage?
26. How can you prove the precedence matrix works without displaying secrets?

## 17. Official References

- [Atlassian — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/): workspace/repository/deployment variables, precedence, naming rules, Secured, default variables, and YAML templating.
- [Atlassian — Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/): creating environments, deployment variables, Test/Staging/Production ordering, deployment permissions, and dashboard.
- [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/): `deployment` and `environment` step attributes.
- [Atlassian — Stage options](https://support.atlassian.com/bitbucket-cloud/docs/stage-options/): deployment stages, shared variable scope, stage locking, and limitations.
- [Atlassian — Set custom deployment permissions](https://support.atlassian.com/bitbucket-cloud/docs/set-custom-deployment-permissions-for-your-environments/): restricting who/which branches can deploy, Premium feature.
- [Atlassian — Variable sharing](https://support.atlassian.com/bitbucket-cloud/docs/variable-sharing/): `BITBUCKET_PIPELINES_VARIABLES_PATH`, `output-variables`, 50/100 KB limits, parallel/child pipelines, and precedence.
- [Atlassian — YAML templating](https://support.atlassian.com/bitbucket-cloud/docs/yaml-templating/): parse-time `${{VAR}}`, non-secured variables, and deployment/secured/runtime restrictions.
- [Atlassian — Bitbucket Pipelines configuration reference](https://support.atlassian.com/bitbucket-cloud/docs/bitbucket-pipelines-configuration-reference/): YAML syntax, branch pipelines, scripts, steps, and stages.
- [Atlassian — Integrate Pipelines with resource servers using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/integrate-pipelines-with-resource-servers-using-oidc/): identity federation, `oidc: true`, tokens, and trust policies.
- [Atlassian — Deploy on AWS using OIDC](https://support.atlassian.com/bitbucket-cloud/docs/deploy-on-aws-using-bitbucket-pipelines-openid-connect/): example exchanging temporary tokens with a cloud provider.
- [Atlassian — Use branch permissions](https://support.atlassian.com/bitbucket-cloud/docs/use-branch-permissions/): protecting main branches from unauthorized changes.
- [Atlassian — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/): approvals, tasks, and build checks.
- [Atlassian — Workspace-level access token permissions](https://support.atlassian.com/bitbucket-cloud/docs/workspace-access-token-permissions/): scopes for managing Pipelines/variables by token type.

> **Key takeaway:** Choose **workspace** for configuration shared across repositories, **repository** for service-specific settings, and **deployment environment** for values/credentials scoped to test, staging, and production. **Precedence does not replace permissions.** Bind the right `deployment:` or stage, mark secrets **Secured**, restrict pipeline editing/execution rights, and keep tokens out of logs, artifacts, and output variables. Pass non-sensitive runtime metadata to downstream steps, restrict YAML templating to non-sensitive parse-time variables, and consider OIDC to eliminate long-lived cloud credentials.
