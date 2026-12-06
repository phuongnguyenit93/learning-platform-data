# Generating Plans for the Exact Commit, Input Variables, Backend, and Environment

A Terraform plan describes the changes Terraform intends to make against a specific state. In CI/CD, a plan is only valid for review when generated from the exact source code, exact input variable set, exact backend/state, and exact target environment. If any of these factors diverge, reviewers may approve a different change than the one the pipeline ultimately applies.

A safe workflow must bind four pieces of information: **commit SHA**, **input values**, **backend/workspace**, and **environment/root module**. The pipeline must check out an immutable commit, select the matching variable configuration, initialize the right backend, generate a saved plan, and store the artifact under access control. Once approved, the apply job must use that exact saved plan, with the same Terraform version and the same state context.

This lesson covers designing a traceable plan/apply workflow, keeping inputs and backends consistent across jobs, handling stale plans when state changes, and protecting plan artifacts in CI/CD.

## 1. Why Must a Plan Be Tied to the Exact Deployment Context?

A Terraform plan is not a generic preview for every environment. Its output depends on multiple factors:

- **Source code:** resources, modules, expressions, and HCL structure at the checked-out commit.
- **Input variables:** values from tfvars, environment variables, or other variable sources.
- **Provider selection:** provider versions selected and recorded in the lock file.
- **Backend/state:** the state Terraform reads and uses to compute changes.
- **Workspace:** the selected workspace if the root module uses workspaces.
- **Environment:** dev, staging, production, or another environment.
- **Toolchain:** Terraform CLI version and required dependencies.
- **Access permissions:** credentials and read permissions for the cloud/provider.

The same commit can yield different plans if inputs, state, or provider versions differ. Therefore, storing only the commit SHA is insufficient; the pipeline must record the entire critical context of the plan.

### 1.1. Four Questions Before Generating a Plan

Before running plan, answer:

1. Which exact commit is the pipeline checking out?
2. Which input values is Terraform receiving?
3. Which backend, state key, and workspace are selected?
4. Which environment does this root module represent?

If any of these answers cannot be clearly established, do not generate a plan for approval yet.

### 1.2. Plan and Apply Must Belong to the Same Deployment Run

~~~mermaid
flowchart TD
    A["Select commit SHA"] --> B["Checkout exact commit"]
    B --> C["Select root module and environment"]
    C --> D["Initialize exact backend/workspace"]
    D --> E["Load exact inputs and provider lock"]
    E --> F["Generate saved plan"]
    F --> G["Save plan artifact + metadata"]
    G --> H["Review and approval"]
    H --> I["Apply exact saved plan"]
    I --> J["Record result and commit"]
~~~

If after approval, the pipeline generates a new plan from a branch head or new inputs, the applied content may differ from what reviewers inspected. Whenever commits or inputs must change, generate a new plan and require re-review.

## 2. Checking Out the Exact Commit

A commit SHA pinpoints the exact version of source code. The pipeline should check out an immutable SHA rather than relying on a branch name that could move while jobs are running.

### 2.1. Recording the Commit Under Inspection

In the plan job, record:

~~~bash
git rev-parse HEAD
git status --short
~~~

The first output gives the current commit SHA. The second helps confirm the working tree has no untracked or modified changes outside the checked-out source.

The pipeline should store this SHA alongside the plan artifact or deployment metadata. If the repository uses submodules or separate Git dependencies, record their revisions according to the project's dependency policy.

### 2.2. Do Not Re-Checkout the Latest Branch in the Apply Job

A branch like `main` can receive new commits after a plan is generated. If the apply job checks out `main` again, the source code at apply time may differ from the code that produced the plan.

Instead:

- The plan job checks out the chosen commit SHA.
- The apply job checks out that same SHA.
- The plan artifact is produced from the matching checkout.
- The pipeline verifies the apply job's SHA matches the plan metadata.
- If the SHA differs, halt and generate a new plan.

Never use a branch name instead of commit identity in the final verification step.

### 2.3. Pull Request Commits and Merge Commits

A plan on a pull request may be generated from the proposal branch's head commit or from a merge commit simulating integration with the target branch. These two options have different meanings.

If the pipeline only plans the head commit, merging into main can introduce new commits or merge changes. The old plan no longer represents the deployed source.

A workflow can:

1. Generate a speculative plan on the pull request so reviewers see the impact.
2. After merging, check out the actual commit on the protected branch.
3. Generate a new deployment plan from that commit.
4. Review and approve per environment policy.
5. Apply the newly approved plan.

For production environments, a post-merge deployment plan is usually a clearer basis for the commit entering operations.

### 2.4. Do Not Modify Source After Generating a Plan

If the pipeline runs formatters, file generators, or HCL modifications after planning, the source tree no longer matches the initial state. Complete all normalization steps before generating the plan.

If source changes after planning:

- Discard the old plan artifact.
- Regenerate the plan from the new commit/source.
- Re-review the diff.
- Do not reuse old approvals for the new plan.

## 3. Selecting the Exact Root Module and Environment

A repository can hold multiple root modules. Each root module is an independent configuration unit where Terraform is run and typically has its own backend/state.

Example:

~~~text
terraform/
├── environments/
│   ├── dev/
│   ├── staging/
│   └── production/
└── modules/
    ├── network/
    ├── compute/
    └── database/
~~~

Directories under `environments` can act as root modules. The `modules` directory contains child modules invoked by root modules.

### 3.1. Working Directory Must Be Explicit

Terraform reads `.tf` files in the current working directory. If the pipeline runs from the repository root while the root module sits at `environments/production`, Terraform may not process the intended configuration.

Before running Terraform commands:

- Change into the exact root module directory.
- Log the working directory path.
- Confirm the backend config belongs to that environment.
- Confirm tfvars and input files are in the expected location.

Do not rely on job names like `plan-production` to infer the working directory; the pipeline must select an explicit path.

### 3.2. Separating Root Modules by Environment

A common layout:

~~~text
environments/
├── dev/
│   ├── main.tf
│   ├── backend.tf
│   ├── variables.tf
│   ├── providers.tf
│   └── dev.tfvars
├── staging/
│   ├── main.tf
│   ├── backend.tf
│   ├── variables.tf
│   ├── providers.tf
│   └── staging.tfvars
└── production/
    ├── main.tf
    ├── backend.tf
    ├── variables.tf
    ├── providers.tf
    └── production.tfvars
~~~

This structure gives each environment its own configuration, state, and approval workflow. Root modules can reuse the same child modules while passing different inputs.

### 3.3. Using Workspaces When Appropriate

If environments share the exact same root module structure and permission/backend model, Terraform workspaces can isolate state by workspace.

The pipeline must select the workspace explicitly:

~~~bash
terraform workspace show
terraform workspace select production
terraform workspace show
~~~

The final output must confirm the workspace is `production`. Do not let the pipeline depend on a leftover workspace from a previous runner or job.

For environments with distinct cloud permissions, approvals, or lifecycles, separate root modules and backends usually provide clearer boundaries. Workspaces by themselves do not enforce security or credential boundaries.

## 4. Selecting the Environment-Specific Backend and State

The backend determines where Terraform stores state and how that state is accessed. A production plan must read production state; a dev plan must read dev state.

### 4.1. Backend Configuration Is Separate Initialization Data

The backend is initialized via `terraform init`. Backend configuration cannot use input variables or local values like resource configuration because the backend is set up before Terraform evaluates module expressions.

A root module can declare a backend with partial configuration:

~~~hcl
terraform {
  required_version = ">= 1.10.0, < 2.0.0"

  backend "s3" {}
}
~~~

Example `backend.hcl` file for production:

~~~hcl
bucket       = "org-terraform-state"
key          = "payments/production/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
~~~

`use_lockfile` is the S3 backend's native state locking mechanism and requires Terraform 1.10.0 or higher. When using a different backend or version, configure locking according to what the backend supports.

The backend file should contain only required configuration fields. Never put access keys, secret keys, or long-lived credentials in this file.

### 4.2. Initializing the Exact Backend in the Plan Job

~~~bash
terraform init -input=false -lockfile=readonly -backend-config=backend.hcl
~~~

This command:

- Initializes the specified backend.
- Uses provider selections from the lock file.
- Requires no interactive input.
- Uses the chosen partial backend configuration.

If the plan job uses a different backend config than the apply job, the two jobs may operate on two different states. The pipeline must use the exact same backend config file/contents across both phases.

### 4.3. Distinguishing Backend Config from Provider Credentials

Backend credentials grant access to where state is stored. Provider credentials are used to read or modify cloud resources.

The two permission sets can differ:

- Backend access allows reading state and acquiring/holding locks per backend.
- Provider access allows querying resources during plan.
- Apply access allows modifying resources according to the plan.

Do not place credentials inside `backend.hcl` or provider blocks. Use roles, workload identity, OIDC, or an organization-approved credential chain.

### 4.4. State Keys Must Distinguish Environments and Root Modules

Example:

| Root module | State key |
|---|---|
| network/dev | network/dev/terraform.tfstate |
| network/production | network/production/terraform.tfstate |
| application/dev | application/dev/terraform.tfstate |
| application/production | application/production/terraform.tfstate |

Using the wrong state key can cause a plan to read or modify resources of another environment. Record the backend identity in plan metadata so reviewers can verify it before approval.

### 4.5. Do Not Silently Switch Backends Between Plan and Apply

If backend config changes after planning, re-evaluate the state context. Do not apply a plan generated from a different state than the backend initialized by the apply job.

When migrating backends, use a dedicated migration procedure, back up state, and verify the target state. Do not combine backend migration with routine infrastructure changes without a separate plan.

## 5. Managing Input Variables by Environment

Input variables directly affect resource values and plans. Identify the source of every variable and keep values identical between plan and approval.

### 5.1. Explicit Input Declarations

~~~hcl
variable "environment" {
  description = "Deployment environment"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "environment must be dev, staging, or production."
  }
}

variable "instance_type" {
  description = "EC2 instance type"
  type        = string
}

variable "desired_capacity" {
  description = "Desired instance count"
  type        = number
}
~~~

Inputs should have types, descriptions, and needed validations. Environment values must be explicitly managed to avoid accidentally using production defaults in dev or vice versa.

### 5.2. Using tfvars for Non-Secret Configuration

Example `production.tfvars`:

~~~hcl
environment      = "production"
instance_type    = "m7i.large"
desired_capacity = 3
~~~

Generate a plan with an explicit input file:

~~~bash
terraform plan -input=false -var-file=production.tfvars -out=tfplan
~~~

If using multiple variable files, document the load order since higher-precedence sources override earlier ones. Avoid having the pipeline auto-load every `.tfvars` file in a directory if that could accidentally load the wrong environment.

### 5.3. Do Not Put Secrets in Committed tfvars

For sensitive variables:

~~~hcl
variable "database_password" {
  description = "Database password"
  type        = string
  sensitive   = true
}
~~~

Values can be supplied via the CI secret store as environment variables following the `TF_VAR_database_password` convention.

Illustrative shell example:

~~~bash
export TF_VAR_database_password="$DATABASE_PASSWORD"
terraform plan -input=false -var-file=production.tfvars -out=tfplan
~~~

`DATABASE_PASSWORD` must be injected by CI from a secret manager. Do not print values to logs, pass them in easily logged command-line arguments, or store them in committed tfvars files.

### 5.4. Sensitive Does Not Mean Absent from Plan/State

Terraform masks sensitive values in certain outputs, but the data can still be stored inside state or saved plans. Protect backends, plan artifacts, JSON outputs, logs, and download permissions.

Do not post binary plans or plan JSON to public pull request comments if they might contain sensitive data.

### 5.5. Distinguishing Input Variables from Provider Credentials

`TF_VAR_*` passes Terraform input variables. Credentials authenticating providers or backends are usually supplied via provider/SDK/backend-specific mechanisms.

Do not use an input variable such as `aws_access_key` in tfvars to replace a managed credential chain. Prefer short-lived roles and identity federation per organizational policy.

## 6. Keeping Inputs Consistent Between Plan and Apply

A saved plan stores the computed plan along with the input values used for it. When applying a saved plan, Terraform uses the precomputed plan rather than recalculating from new variables.

Therefore, the pipeline must ensure:

- The plan is generated from the exact tfvars.
- Secret inputs are supplied accurately at plan time.
- Apply receives the exact saved plan artifact.
- Apply does not generate a new plan on its own.
- If inputs change, a new plan must be generated and re-reviewed.

### 6.1. Do Not Pass a New Set of Variables When Applying a Saved Plan

Proper workflow:

~~~bash
terraform plan -input=false -var-file=production.tfvars -out=tfplan
terraform apply -input=false tfplan
~~~

The apply command uses the `tfplan` file. Do not add `-var` or `-var-file` to try changing inputs after the plan is generated; when using a saved plan, planning options are not used to regenerate plan contents.

### 6.2. Provider Credentials Are Still Needed at Apply Time

Although input values are saved inside the plan, apply still requires authentication to access the backend and provider. The apply job must receive credentials for the right environment with required permissions.

This differs from changing input variables. Credentials represent the executing identity, whereas variables are configuration data already evaluated during planning.

### 6.3. If a Secret Rotates After Planning

If a secret input is rotated after planning, the saved plan still holds the value used when the plan was created. Do not apply an old plan if that secret is no longer valid or policy requires using the latest value.

Generate a new plan with the current secret, protect the artifact, and require re-review if the change affects configuration.

## 7. Creating a Saved Plan and Storing Artifacts

The plan command should produce a plan file transferable from the plan job to the apply job:

~~~bash
terraform plan -input=false -lock-timeout=5m -var-file=production.tfvars -out=tfplan
~~~

`-out=tfplan` saves the plan. Reviewers can inspect the contents using:

~~~bash
terraform show tfplan
~~~

JSON can be generated for scanners or policy engines:

~~~bash
terraform show -json tfplan > tfplan.json
~~~

Both binary plans and JSON must be treated as sensitive artifacts.

### 7.1. Storing Metadata Alongside the Plan

A CI manifest or metadata record should log:

| Field | Value to Record |
|---|---|
| Commit SHA | Exact checked-out commit |
| Repository | Repository and revision |
| Root module | Working directory |
| Environment | dev/staging/production |
| Backend identity | Backend, bucket/container, state key, or workspace |
| Terraform CLI | CLI version |
| Provider lock | Hash/revision of `.terraform.lock.hcl` |
| Input set | tfvars filename and secret bundle version/identifier |
| Plan artifact | Artifact name and checksum if supported by platform |
| Created at | Plan creation timestamp |
| Approval | Approver and approval timestamp |

Do not include secret values in the manifest. Only record identifiers or versions of secret bundles if traceability is needed.

### 7.2. Artifacts Must Be Tied to a Pipeline Run

Do not reuse a plan artifact from another run just because the filename matches. Tie artifacts to run ID, commit SHA, environment, and state identity.

The apply job should only download artifacts from an approved pipeline run. If you cannot prove an artifact belongs to the right run, halt apply.

### 7.3. Retention and Artifact Access Control

Plan artifacts need:

- Read permissions restricted to reviewers and the apply job.
- Encryption at rest per the CI platform.
- Short retention matching the approval window.
- No public visibility.
- No sharing over uncontrolled chat channels.
- Checksums or integrity verification if supported by the platform.
- Deletion upon expiration or when superseded.

## 8. Applying the Exact Approved Saved Plan

After approval, the apply job must restore the exact commit, root module, backend/workspace, and download the exact plan artifact.

~~~bash
terraform init -input=false -lockfile=readonly -backend-config=backend.hcl
terraform apply -input=false -lock-timeout=5m tfplan
~~~

This applies when the apply job runs in a clean workspace and must reinitialize the backend. The backend config file must point to the exact state used during planning.

### 8.1. Do Not Generate a New Plan in the Apply Job

If the apply job runs:

~~~bash
terraform apply -auto-approve
~~~

Terraform generates a new plan and applies it. This is no longer the saved plan reviewers previously inspected.

For workflows with approval tied to a plan artifact, pass the saved plan path to `terraform apply`. If the plan is no longer valid, create a new plan and re-review.

### 8.2. Apply Must Use the Same Toolchain

Use the exact same Terraform CLI version and provider selection used when creating the plan. `required_version` and `.terraform.lock.hcl` help constrain the toolchain and providers.

If the apply job uses a different CLI or provider, the saved plan may be rejected or behavior may no longer match the reviewed environment.

### 8.3. Pre-Apply Verification

The apply job should verify:

- Commit SHA matches the plan metadata.
- Environment and root module are correct.
- Backend identity and workspace are correct.
- Plan artifact belongs to the right pipeline run.
- Terraform CLI version matches.
- Provider lock file has not changed.
- Approval is still valid.
- No halt conditions or new incidents exist.

If any condition mismatches, halt and require generating a new plan.

## 9. Plans Can Become Stale

A saved plan reflects the state Terraform read when computing the plan. If state changes before apply, the plan may no longer be valid.

Example:

1. Pipeline A generates a plan for production.
2. Pipeline B applies another change to the same state.
3. Pipeline A later receives approval.
4. Pipeline A attempts to apply the old saved plan.

Terraform may reject it because state changed since the plan was created. This is a safeguard to prevent applying a plan based on an outdated snapshot.

### 9.1. When a Plan Is Stale

Handling procedure:

1. Do not force-apply the old plan.
2. Identify what changed the state.
3. Check out the target commit again.
4. Confirm inputs and backend are still accurate.
5. Generate a new plan.
6. Re-review the diff.
7. Request new approval per policy.

Do not use force-unlock or edit state to make an old plan acceptable. State locking and plan freshness protect deployment consistency.

### 9.2. Locking Does Not Keep State Immutable Across Approval Wait Times

Backend locking protects Terraform operations while the lock is held. Once plan completes, the lock is normally released; state can change while waiting for approval.

Therefore, locking does not guarantee a saved plan remains valid indefinitely. Apply must verify freshness and accept that outdated plans get rejected.

### 9.3. Limiting Concurrency per State

Pipelines should have a concurrency group keyed by state identity or root module to prevent multiple concurrent applies on the same state.

Example rules:

- Only one apply job may write to a given state at a time.
- Older pipelines can be canceled or forced to re-plan when a new commit arrives.
- Never let two environments share a state key.
- Outdated plan artifacts must be marked invalid when state changes.

Backend locking must still remain enabled; CI concurrency control is an added workflow-level layer.

## 10. Organizing Plans by Environment

Each environment may differ in inputs, backends, provider roles, and approvals.

| Factor | Dev | Staging | Production |
|---|---|---|---|
| Commit | Commit selected for dev | Commit verified in dev | Release-verified commit |
| Input file | `dev.tfvars` | `staging.tfvars` | `production.tfvars` |
| Backend state | Dedicated dev state | Dedicated staging state | Dedicated production state |
| Provider identity | Dev role | Staging role | Production role |
| Approval | Per policy | Reviewer/owner | Stricter approval |
| Apply | Dev pipeline | Staging pipeline | Protected deployment |

Do not share the same tfvars file or state key across all environments just to reduce configuration. Differences must be represented explicitly.

### 10.1. Promotion Across Environments

A commit can be promoted from dev to staging and then production. However, a separate plan must be generated for each environment because inputs, state, and permissions may differ.

Do not copy a dev plan to apply in production. A saved plan is generated from a specific environment's state and inputs.

### 10.2. Production Needs Release Commit Verification

Production pipelines should verify the release-approved commit. If release tags are used, verify the tag points to the exact commit SHA and tags are immutable per repository policy.

Do not fetch latest `main` at apply time as the commit source if the plan was generated from a different SHA.

## 11. Example Command Sequence for a Production Root Module

Assume the working directory is `environments/production`, backend config file is `backend.hcl`, and non-secret input file is `production.tfvars`.

### 11.1. Plan Job

~~~bash
git rev-parse HEAD
terraform version
terraform init -input=false -lockfile=readonly -backend-config=backend.hcl
terraform workspace show
terraform plan -input=false -lock-timeout=5m -var-file=production.tfvars -out=tfplan
terraform show tfplan
~~~

Before planning, CI must check out the selected commit SHA and inject required secret inputs. If the root module does not use workspaces, the workspace show step can be replaced with appropriate backend/state identity verification.

### 11.2. Approval

Reviewers inspect:

- Commit SHA and release identity.
- Root module/environment.
- Backend and workspace/state key.
- Input file and secret bundle version.
- Resource create/update/replace/destroy actions.
- Policy scans and lint/security findings.
- Plan artifact belonging to the right pipeline run.

Approval must be tied to the specific plan artifact. If the artifact is regenerated, old approvals do not automatically carry over to the new content.

### 11.3. Apply Job

~~~bash
git rev-parse HEAD
terraform version
terraform init -input=false -lockfile=readonly -backend-config=backend.hcl
terraform workspace show
terraform apply -input=false -lock-timeout=5m tfplan
~~~

The apply job must download `tfplan` from the exact approved run. Compare SHA, environment, backend, and version against the plan metadata before invoking apply.

## 12. Example Two-Job Pipeline

The example below illustrates general logic, independent of any specific CI platform:

~~~yaml
plan_production:
  stage: plan
  variables:
    TF_IN_AUTOMATION: "true"
  script:
    - checkout_exact_commit
    - verify_commit_sha
    - cd environments/production
    - terraform version
    - terraform init -input=false -lockfile=readonly -backend-config=backend.hcl
    - terraform plan -input=false -lock-timeout=5m -var-file=production.tfvars -out=tfplan
    - terraform show tfplan
    - write_plan_metadata
  artifacts:
    paths:
      - environments/production/tfplan
      - plan-metadata.json
    access: restricted
    expire_in: 1 day

apply_production:
  stage: deploy
  needs:
    - plan_production
  when: manual
  script:
    - checkout_same_commit
    - verify_commit_and_plan_metadata
    - cd environments/production
    - terraform version
    - terraform init -input=false -lockfile=readonly -backend-config=backend.hcl
    - terraform apply -input=false -lock-timeout=5m tfplan
~~~

Command names like `checkout_exact_commit`, `verify_commit_sha`, `write_plan_metadata`, and `verify_commit_and_plan_metadata` are placeholders illustrating logic. Replace them with actual checkout, verification, and artifact mechanisms from your CI platform; do not run these placeholders literally.

In real deployments, ensure:

- Plan and apply jobs use the exact same commit SHA.
- The `tfplan` artifact is transferred from the exact run.
- Both jobs use the same root module, backend config, and workspace.
- The apply job receives credentials with appropriate permissions.
- Artifacts have secure ACLs and retention.
- Approval is bound to the exact generated plan.
- If state changes, the pipeline requires a new plan.

## 13. Handling Multiple Input Sources with Different Precedence

Terraform supports multiple ways to provide input variables: defaults, environment variables, variable files, and command-line options. When the same variable appears across multiple sources, precedence rules may yield a final value different from what the pipeline author expected.

### 13.1. Choosing One Primary Source per Input Group

An easy-to-review convention:

- Non-secret environment values: environment-specific tfvars.
- Secret inputs: CI secret store injected into `TF_VAR_*`.
- Provider credentials: workload identity/role or credential chain.
- Backend config: backend file or init flags containing no secrets.
- CLI flags: used only for intentional, documented overrides.

Do not pass the same variable from multiple sources without a clear reason.

### 13.2. Recording Input Identity

Do not record secret values in metadata. You can record:

- tfvars filename.
- Commit SHA of tfvars.
- Secret bundle/version identifier.
- Names of sensitive variables supplied.
- Selected environment.
- Pipeline run ID.

This lets reviewers know which input set the plan used without exposing secret data.

### 13.3. Avoiding Undefined Inputs

If the pipeline leaves a required variable unset, Terraform may prompt interactively or error out. Use `-input=false` so CI never hangs on prompts and supply all variables per contract.

Do not set fake defaults for critical production variables just to let a plan pass. A missing input should fail the pipeline with a clear error.

## 14. Distinguishing Saved Plans from Plan Text

The command:

~~~bash
terraform plan
~~~

displays the plan in the terminal without creating an artifact that can be applied faithfully later.

The command:

~~~bash
terraform plan -out=tfplan
~~~

saves a saved plan. This is the file that must be passed to the apply job if you want to apply the exact reviewed contents.

### 14.1. Do Not Use Text Output as Apply Input

Terminal text output cannot be fed into `terraform apply` to guarantee the same plan. Keep the saved plan binary and protect it as a sensitive artifact.

### 14.2. Do Not Modify Plan Artifacts

Do not edit or repackage saved plan contents with external tools. If inputs or configuration must change, create a new plan.

### 14.3. Plan JSON Is for Analysis, Not a Saved Plan Replacement

`terraform show -json tfplan` generates a JSON representation for policy engines or scanners to read. This JSON is not a replacement for the saved plan binary at the apply step.

Keep both if the workflow needs them: binary for apply, JSON for policy analysis. Protect both because they can contain sensitive information.

## 15. Exit Codes and Plan Outcomes in CI

You can use `-detailed-exitcode` to distinguish plan states:

~~~bash
terraform plan -detailed-exitcode -out=tfplan
~~~

In this mode:

| Exit code | Meaning |
|---|---|
| 0 | Plan succeeded with no changes |
| 1 | Error |
| 2 | Plan succeeded and has changes |

CI must handle exit code 2 as a valid plan with changes, not as a generic error. If the CI system treats any non-zero exit code as failed by default, configure explicit handling steps.

Even when there are no changes, the pipeline should still store metadata and log that the commit/environment was checked if required for auditing.

## 16. Security in the Plan/Apply Workflow

Saved plans and state can contain sensitive information. Protect them throughout the entire CI lifecycle.

### 16.1. Plan Job Permissions

A plan job typically needs:

- Read access to the source repository.
- Ability to download providers/modules.
- Read access to backend state and lock acquisition per backend.
- Read access to cloud info needed for refresh/data sources.
- Read access to required secret inputs.

Grant least privilege fitting the configuration. Do not assume a plan job needs zero backend write permissions, since some backends require write rights to create/hold locks.

### 16.2. Apply Job Permissions

The apply job has permission to modify resources, so it requires:

- Environment-specific role/service identity.
- Permissions scoped to account/project and resource scope.
- An approval gate for critical environments.
- Short-lived credentials whenever possible.
- Audit logs for approver and executor.

Do not grant apply permissions to lint or source scanner jobs.

### 16.3. Protecting Artifacts and Logs

- Do not write plan binaries or JSON to public artifacts.
- Do not print secret variables.
- Do not commit state or plans to Git.
- Restrict who can download artifacts.
- Use short retention.
- Delete artifacts when plans expire.
- Control debug logging.
- Do not send plans to unapproved external services.

### 16.4. Approval Does Not Replace Identity Validation

Reviewers may approve the right plan contents while the pipeline still points to the wrong account or backend. Before apply, verify both the approval and the execution environment's identity.

## 17. Common Pitfalls

### Checking Out a Branch Instead of Commit SHA

Branches can move between plan and apply. Use an immutable SHA and verify it in both jobs.

### Planning Dev but Applying Production

Saved plans are bound to specific state and inputs. Generate separate plans for each environment; never promote plan binaries across different states.

### Different Backend Config Between Two Jobs

Plan and apply could view two separate states. Use the same backend identity and verify the state key/workspace.

### Apply Generating a New Plan

`terraform apply -auto-approve` does not use the reviewed saved plan. Pass the saved plan file to apply.

### Inputs Changing After Approval

If inputs or secrets change, the plan may no longer represent the approved configuration. Create a new plan and re-review.

### Provider Lock File Changing

Different provider selections can affect schemas and plans. Use the committed lock file and `-lockfile=readonly` in verification/deployment jobs when appropriate.

### Plan Becoming Stale After Another Apply

State changed since the plan was created. Do not force; create a new plan.

### Leftover Workspace from Previous Runner

The pipeline may operate on the wrong state. Explicitly select and verify the workspace before plan/apply.

### Fetching an Artifact from Another Pipeline Run

Matching filenames do not guarantee the same commit or environment. Tie artifacts to run ID and metadata.

### Storing Plans Publicly

Plans can contain secrets and infrastructure data. Enforce ACLs, encryption, and retention.

## 18. Pre-Apply Plan Review Checklist

Before approving a plan, verify:

- [ ] The checked-out commit SHA is the intended commit.
- [ ] Pull request is merged or plan was generated from the exact merge/release commit.
- [ ] Working directory is the target root module to deploy.
- [ ] Environment is clearly identified.
- [ ] Backend identity and state key match the environment.
- [ ] Workspace is selected and verified if used.
- [ ] Terraform CLI version satisfies `required_version`.
- [ ] Provider lock file was not unexpectedly modified.
- [ ] tfvars file matches the environment.
- [ ] Secret inputs come from a secret store and are not exposed in logs.
- [ ] Saved plan is stored under the right pipeline run.
- [ ] Plan artifact is protected and not expired.
- [ ] Resource create/update/replace/destroy actions have been reviewed.
- [ ] No other state changes have made the plan stale.
- [ ] Apply job will use the exact approved saved plan.
- [ ] Apply identity has permissions for the exact environment.
- [ ] Approval is tied to the specific commit and plan artifact.

## 19. Key Takeaways

A trustworthy Terraform plan must be generated from the exact commit, inputs, provider selection, backend/state, workspace, and root module. Check out an immutable commit SHA, choose tfvars explicitly, supply secrets via a secret store, initialize the exact backend, and record plan metadata.

Use `terraform plan -out=tfplan` to save the reviewed plan. Transfer that artifact securely to the apply job, check out the same commit, initialize the same backend/workspace, and run `terraform apply tfplan`. Never generate a new plan after approval and treat it as the same plan.

Saved plans can become stale when state changes; backend locking only protects operations while the lock is held. When a plan becomes invalid, regenerate and re-review it. Separate plan/apply permissions, protect state and plan artifacts, and verify environment identity right before apply to avoid deploying to the wrong environment.
