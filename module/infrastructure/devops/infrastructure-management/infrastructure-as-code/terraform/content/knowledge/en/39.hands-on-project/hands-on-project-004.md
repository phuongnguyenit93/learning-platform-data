# Setting Up a Remote Backend, State Locking, and Pull Request Workflows

A team can safely collaborate on infrastructure with Terraform when everyone shares a single source of state, uses a locking mechanism to prevent concurrent writes, and reviews changes before applying. If each engineer keeps a separate local state, states can diverge, duplicate resources can be created, or one person's changes can overwrite another's.

This lab builds a team workflow: preparing a remote backend, enabling versioning and encryption for state, granting least-privilege permissions, enabling state locking, separating state per environment, and using pull requests (PRs) to review Terraform plans before deployment. The examples use an S3 backend for illustration; similar principles apply to other remote backends.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, this lesson connects backends, state, locking, Git, and CI/CD into a controlled workflow from branch creation through apply and post-deployment tracking.

## Objectives

After this lesson, learners will be able to:

- Explain why teams need a remote backend instead of sharing local state files.
- Design a backend with versioning, encryption, access control, and auditing.
- Configure an S3 backend with state locking appropriate for the Terraform version.
- Distinguish between state access permissions, provider API permissions, and CI permissions.
- Isolate state per environment and understand the limits of Terraform workspaces.
- Safely initialize or migrate a backend.
- Design a PR workflow with format, validate, plan, review, and post-merge apply.
- Protect plan artifacts, state, and credentials in pipelines.
- Handle lock contention and identify orphaned locks after incidents.
- Complete an end-to-end lab with a handoff checklist.

## 1. The Problem When Multiple People Use Local State

By default, Terraform stores state in a local `terraform.tfstate` file. This is convenient for personal experiments, but unsuitable when multiple engineers or CI pipelines modify an environment.

For example:

1. Engineer A and Engineer B both check out a repository.
2. Each has a separate local state file from the initial point in time.
3. A applies a change creating a new subnet, updating A's local state.
4. B applies from the stale state, unaware the new subnet exists.
5. B may attempt duplicate creation, hit naming conflicts, or record incorrect resource mappings.
6. If an older state file is committed or overwritten on top of a newer one, the team can lose critical management metadata.

Git is not a state-locking mechanism. Committing a state file does not serialize two apply runs, nor does it protect state from concurrent writes.

A remote backend solves storing state in a shared location. A backend supporting locking holds a lock while Terraform performs write operations, preventing other processes from modifying the same state simultaneously.

## 2. Overall Workflow Architecture

The lab workflow consists of the following components:

- A Git repository storing HCL, modules, provider lock files, and pipeline definitions.
- A remote backend storing state per environment.
- A lock mechanism preventing conflicting state writes.
- CI running checks and generating plans for PRs.
- Reviewers inspecting the plan, assessing impact, and approving.
- Apply running only from a protected branch or protected environment.
- The cloud provider receiving requests from a CI identity with scoped permissions.

```mermaid
flowchart TD
    A[Developer creates branch] --> B[Commit Terraform changes]
    B --> C[Open pull request]
    C --> D[CI: fmt, init, validate]
    D --> E[CI: plan against remote state]
    E --> F[Review plan and policy checks]
    F --> G{Approved and checks pass?}
    G -->|No| H[Revise or close PR]
    G -->|Yes| I[Merge to protected branch]
    I --> J[Protected apply job]
    J --> K[Acquire state lock]
    K --> L[Call provider APIs]
    L --> M[Write remote state]
    M --> N[Release lock and report result]
```

A remote backend and Git handle two different kinds of data: Git tracks configuration change history; the backend stores Terraform's observed state of infrastructure. PR reviews bridge the two using the plan.

## 3. What Does a Remote Backend Store?

A backend stores state so subsequent Terraform runs can continue managing the same set of resources. It does not store the project's full source code and does not replace Git.

Evaluate a backend against these criteria:

| Criterion | Question to Answer |
| --- | --- |
| Durability | Is state stored in a durable service with versioning? |
| Locking | Does the backend support a state-locking mechanism? |
| Encryption | How is data encrypted in transit and at rest? |
| Access control | Who can read, write, and delete state and locks? |
| Audit | Can we trace who accessed or modified state? |
| Recovery | Can a previous version of state be restored? |
| Isolation | Can state be separated across dev, staging, and production? |
| Availability | Do runners have a network path and permissions to reach the backend when needed? |

State can contain sensitive values recorded by providers. Treat state read access nearly on par with read access to sensitive infrastructure configuration data.

## 4. Preparing the Backend Before Use

The backend must exist and be accessible before Terraform initializes a root module configured to use it. For instance, an S3 bucket storing state must be created before the application stack runs `terraform init`.

One approach is maintaining a small bootstrap stack to manage the state foundation:

- A dedicated S3 bucket for Terraform state.
- Versioning enabled.
- Public access blocked.
- Server-side encryption enabled.
- Appropriate lifecycle and retention rules.
- A bucket policy allowing only required identities.
- CloudTrail or audit logging tracking access if required by architecture.
- A KMS key and key policy if using a customer-managed key.

The bootstrap stack may use local state initially or an independently existing backend. Avoid placing the backend bucket and a stack using that same bucket into a single backend initialization that creates a circular dependency.

Abbreviated HCL example for a bootstrap bucket:

```hcl
resource "aws_s3_bucket" "terraform_state" {
  bucket = var.state_bucket_name

  tags = {
    Purpose = "terraform-state"
    Managed = "terraform"
  }
}

resource "aws_s3_bucket_versioning" "terraform_state" {
  bucket = aws_s3_bucket.terraform_state.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "terraform_state" {
  bucket = aws_s3_bucket.terraform_state.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "terraform_state" {
  bucket                  = aws_s3_bucket.terraform_state.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
```

This is a structural example. Production environments must also review bucket policies, TLS-only access, logging, replication, KMS policies, lifecycle rules, and version deletion permissions. Do not assume enabling versioning alone prevents all accidental deletions or account compromise scenarios.

## 5. Configuring the S3 Backend

In the application root module, declare the backend type:

```hcl
terraform {
  required_version = ">= 1.10.0"

  backend "s3" {}

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

Supply backend details separately via a backend configuration file:

```hcl
bucket       = "company-terraform-state"
key          = "network/dev/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
```

Store this file, such as `backend/dev.hcl`, in the repository if it contains only non-sensitive metadata and organizational policy permits. Never put access keys, secret keys, or session tokens in a backend config.

Initialize:

```bash
terraform init -backend-config=backend/dev.hcl
```

Terraform processes backend configuration during `init`. Changing the backend or backend key should be reviewed as a critical change because it can point the CLI to a completely different state.

## 6. State Locking

State locking prevents multiple Terraform operations from writing to the same state concurrently. When a command acquires a lock, the backend records lock metadata so other processes know the state is in use.

For the S3 backend, Terraform supports lock files via `use_lockfile = true`. The legacy DynamoDB locking mechanism may still appear in existing configurations for compatibility, but is marked deprecated in current Terraform documentation. For new projects, use lock files if your Terraform version and backend support them; when migrating legacy setups, plan the transition and check version requirements first.

When using an S3 lock file, the identity needs permissions for both the state object and the corresponding lock object. Typically:

- The state object requires read and write permissions.
- The lock object requires read, create, and delete permissions to acquire and release locks.
- Permission to delete the state object should be more tightly restricted than permission to update state.

Scope IAM policies to the exact bucket and key prefix rather than granting bucket-wide or account-wide access.

## 7. Why Not Disable Locking for Quick Fixes?

The `-lock=false` flag bypasses the locking mechanism. If an apply is already running, another process could read or write state at an unsafe moment. The result may be a state that no longer reflects remote resources or a conflicting apply.

Do not use `-lock=false` as a routine way to resolve lock contention. When a lock cannot be acquired:

1. Read the lock ID and owner information from the error message.
2. Check the CI run or process holding the lock.
3. Confirm whether that run is still active or has finished.
4. Wait for the legitimate process to finish or coordinate with the owner.
5. Consider `force-unlock` only after confirming the lock is orphaned and the old process is no longer running.

Do not delete the lock object directly via console or storage CLI to bypass the workflow. If `terraform force-unlock` is needed, verify the workspace, backend, and lock ID, and record the reason in an incident or change record. Running `force-unlock` while an apply is still active can corrupt state.

## 8. Separating State by Environment

A project can use different keys within the same bucket:

```text
network/
  dev/terraform.tfstate
  staging/terraform.tfstate
  prod/terraform.tfstate
application/
  dev/terraform.tfstate
  staging/terraform.tfstate
  prod/terraform.tfstate
```

Example backend config for staging:

```hcl
bucket       = "company-terraform-state"
key          = "network/staging/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
```

Separating keys keeps states independent and reduces the risk of an apply accidentally impacting another environment. For critical production environments, consider dedicated buckets or accounts, dedicated IAM roles, and separate approval environments.

Do not derive keys solely from branch names. State identity must remain stable and map explicitly to a workspace/environment.

## 9. Workspaces and Isolation Limits

Terraform workspaces allow a single root module configuration to maintain multiple state instances. Workspaces are useful when the same configuration is repeated across similar environments.

However, workspaces are not a security boundary. Workspaces typically share the same backend configuration and backend access permissions. If production requires separate permissions, approvals, retention, or account boundaries, use clearly separated backends, keys, accounts, and roles.

Do not use workspaces to paper over two environments with vastly different topologies or lifecycles. When environments require distinct configurations, permissions, or change workflows, separating root modules or states is easier to control.

## 10. Credentials for Backend and Provider

The backend and provider may require two separate permission sets:

- Backend identity: read/write state and manage locks.
- Provider identity: read and modify cloud resources.

You do not need to use the same broad administrative role for both. Separating permissions limits blast radius and simplifies auditing.

In CI, prefer workload identity/OIDC or short-lived platform credentials over long-lived access keys. Trust policies should restrict which repository, branch, workflow, and environment may assume a role.

Never commit credentials into:

- HCL or backend configs.
- `.tfvars` files in Git.
- Pipeline YAML.
- Shell scripts or command lines.
- PR comments, build logs, or public artifacts.

For local development, use an organization-approved profile or credential chain. For CI, scope permissions per job and revoke them automatically when the job finishes.

## 11. Least-Privilege Access Control

Separate permissions by role:

| Identity | Backend | Provider API | Purpose |
| --- | --- | --- | --- |
| Local developer | Can read state per policy; usually no production apply rights | Read-only or dev permissions | Development and generating appropriate plans |
| PR plan job | Read state and lock as required for planning | Read-only/data-source permissions | Generate plans for review |
| Protected apply job | Read/write state and lock | Permissions to modify resources within scope | Apply after merge/approval |
| Recovery operator | Controlled state restore permissions | Necessary investigation/recovery permissions | Incident handling |

`terraform plan` sometimes requires provider read permissions and a backend lock. Do not assume `plan` is completely side-effect-free across every provider or data source; review data sources, external calls, and policies.

## 12. Initial Backend Setup

Initial workflow:

1. Create and verify the bucket/backend using the bootstrap stack.
2. Verify versioning, encryption, public access block, and auditing.
3. Grant backend identity permissions scoped to the target prefix.
4. Create a backend config file containing no secrets.
5. Add the `backend` block to the root module.
6. Run `terraform init -backend-config=backend/dev.hcl`.
7. Confirm the workspace and backend identity are correct.
8. Run `terraform plan` and review before the first apply.

If the directory currently has local state, `terraform init` may prompt whether to migrate state to the new backend. Read the prompt carefully and choose migration if that is the intended goal.

## 13. Migrating from Local State to a Remote Backend

Before migrating:

- Stop all other applies for the root module.
- Confirm the local state is the latest copy.
- Back up the local state to a protected location.
- Verify the new backend bucket, key, and region.
- Confirm permissions to write state and create locks.
- Record the current workspace.

Then run:

```bash
terraform init -backend-config=backend/dev.hcl -migrate-state
```

Carefully read the confirmation prompt and migration output. Once complete:

1. Verify the state exists in the backend.
2. Run `terraform state list` to confirm resource addresses.
3. Run `plan` to check for unexpected changes.
4. Verify locks can be acquired and released.
5. Clean up local state only after backups and migration are verified per policy.

`terraform init -reconfigure` tells the CLI to reconfigure the backend without automatically migrating state the way `-migrate-state` does. Do not use these two options interchangeably; choose based on your goal and check CLI documentation for your version.

## 14. Organizing the Repository for a PR Workflow

A reference structure:

```text
terraform-network/
  backend/
    dev.hcl
    staging.hcl
    prod.hcl
  environments/
    dev/
      terraform.tfvars
    staging/
      terraform.tfvars
    prod/
      terraform.tfvars
  modules/
    vpc/
    subnet/
  main.tf
  variables.tf
  outputs.tf
  versions.tf
  .terraform.lock.hcl
  .gitignore
  .github/
    workflows/
      terraform-pr.yml
      terraform-apply.yml
```

This is just one way to organize files. For modules with differing lifecycles or permissions, splitting into multiple root modules or repositories may be better. What matters is clearly identifying the working directory, backend key, variable set, and owner for each state.

Example `.gitignore`:

```gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
crash.log
override.tf
override.tf.json
*_override.tf
*_override.tf.json
```

Keep `.terraform.lock.hcl` in Git to pin provider selections. Do not commit `.terraform/`, state files, or saved plans.

## 15. Pull Request Workflow

A PR should progress through these steps:

1. Developer creates a branch from a protected branch.
2. Modifies HCL, variables, modules, or backend configs.
3. Runs format and validate locally.
4. Opens a PR explaining purpose, scope, and risks.
5. CI runs init, validate, policy checks, and plan.
6. CI posts a safe plan summary to the PR.
7. Reviewers inspect create/update/replace/destroy actions, IAM, networking, data loss risks, and state impact.
8. Reviewers approve and branch protection permits merge.
9. Protected apply job runs from the merged commit.
10. Job reports results, state status, and deployment evidence.

PRs are where intended changes are reviewed before modifying infrastructure. Never run production applies automatically from arbitrary branches or unreviewed code.

## 16. Local Checks Before Opening a PR

Common commands:

```bash
terraform fmt -check -recursive
terraform init -backend-config=backend/dev.hcl
terraform validate
terraform plan -var-file=environments/dev/terraform.tfvars
```

`terraform validate` checks configuration validity in the context of initialized providers and modules. It does not prove cloud permissions, network connectivity, or apply success.

Plans require the right backend key and environment variables. Before reviewing, confirm the CLI is operating in the intended root module, workspace, and account/project.

## 17. CI for Pull Requests

PR validation typically includes:

- Checking out the exact commit.
- Installing the pinned Terraform version.
- Configuring provider credentials via OIDC/short-lived identity.
- Initializing the right backend and workspace.
- Running `terraform fmt -check`.
- Running `terraform validate`.
- Running policy/security checks.
- Running `terraform plan -out=...`
- Generating a readable summary without exposing sensitive data.

The plan job needs minimal state read and provider API permissions. For PRs from forks or untrusted sources, do not expose secrets or production credentials. You can run only static checks on forks, then generate plans in a trusted workflow after verifying the source and receiving approval.

## 18. Saved Plans and Artifact Protection

A saved plan ensures apply executes the exact generated plan, but plan files can contain sensitive details and must be protected like state.

If a pipeline stores plan artifacts:

- Restrict which users and workflows can download the artifact.
- Use short retention periods as needed.
- Do not attach raw plan files to public PRs.
- Bind artifacts to commit SHA, backend key, workspace, and Terraform version.
- Never apply an old plan after configuration or state has changed.
- Regenerate the plan if the artifact expires or no longer matches the commit.

Some teams choose to re-run `plan` in a protected post-merge apply job to ensure the plan reflects the merged commit and current state. Others use approved saved plans with strict artifact protection. Whichever approach is chosen, it must be clear which plan reviewers approved and that the apply job executes that exact plan.

Do not rely solely on `terraform show` marking an attribute as sensitive to assume a plan file is safe to share. Restrict access to both raw plan files and rendered output.

## 19. Post-Merge Apply

The apply job must run only from a protected branch or commit. Before applying, verify:

- The commit SHA is the merged, reviewed commit.
- Backend key and workspace are correct.
- Terraform version and provider lock file match.
- Credentials come from trusted OIDC/environment bindings.
- No other run is currently modifying the same state.
- Required approvals have been satisfied.

You can apply directly after generating a fresh plan:

```bash
terraform plan -out=tfplan
terraform apply tfplan
```

If using a saved plan generated during the PR, verify that neither commit nor state has changed in a way that makes the plan stale. Do not use `-auto-approve` as a way to bypass branch protection or approvals; if CI passes an auto-approval flag at the CLI step, human approval must be enforced beforehand via a protected environment gate.

## 20. Coordinating Multiple Pipelines and States

Locking protects competing operations on the same state, but does not replace CI concurrency controls.

Pipelines should:

- Allow only one concurrent apply job per state key.
- Use concurrency groups tied to backend/workspace identity.
- Avoid arbitrarily canceling an in-progress apply job.
- Wait for the prior job to finish before starting the next apply.
- Allow independent states to run in parallel when dependencies permit.

If two root modules use separate states yet modify the same shared resource, state locking will not prevent conflicts between them. Design ownership so each remote resource has one clear state owner.

## 21. Branch Protection and Approvals

Main deployment branches should require:

- Pull requests rather than direct pushes.
- One or more reviewers scaled by risk level.
- Passing required CI checks.
- CODEOWNERS review for backend, IAM, network, or production changes.
- Disallowing force pushes or arbitrary deletion of protected branches.
- Protected environment approval prior to production apply.

Changes to backend config, state keys, IAM, and encryption policies can affect every deployment. Require platform/security owners to review these files.

## 22. Drift Detection in the PR Workflow

Drift occurs when remote infrastructure diverges from desired configuration/state due to changes outside Terraform or management by another system.

A scheduled plan can detect drift:

```bash
terraform plan -detailed-exitcode
```

Exit codes typically distinguish:

- `0`: no changes proposed.
- `1`: error.
- `2`: changes proposed.

A drift pipeline should report findings and trigger a review workflow; it should not automatically apply every difference. Some out-of-band changes may be emergency fixes or intentionally accepted changes. Identify the owner and decide whether to import, update code, or revert the remote change.

## 23. Handling Lock Contention

If a PR plan or apply cannot acquire a lock:

1. Record the lock ID, workspace, and backend key.
2. Check the run holding the lock in CI/HCP Terraform or local processes.
3. Determine whether it is a legitimate active plan/apply or a dead process.
4. If the job is still running, wait for it to finish.
5. If the job is stuck, the owner follows the runbook and verifies no process is still making provider calls.
6. Run `force-unlock` only after confirming the lock is orphaned.
7. Run a fresh plan to assess state and remote resources.

Do not delete lock files directly via storage operations for a quick fix. Doing so bypasses metadata and safety checks used by the Terraform backend.

## 24. Recovering When CI Is Interrupted Mid-Apply

If a runner loses connectivity or is canceled during an apply:

- Do not immediately trigger a second apply.
- Determine whether the old run finished or a process is still running.
- Check lock status and backend access.
- Inspect provider logs and cloud audit events.
- Check the actual state of remote resources.
- Confirm up to which version state was written.
- Generate a fresh plan once the system is stable.

A provider request may have succeeded even if the runner never received the response. Terraform does not guarantee rollback of changes made prior to a failure. Never `force-unlock` while the previous apply might still be active.

## 25. Backend Migration and Key Changes

Changing a backend or state key is a high-impact operation. It can cause Terraform to see an empty state or a completely different state.

Before migrating:

- Save a backup copy of the current state.
- Pause pipelines writing to state.
- Record the old workspace, backend, and key.
- Prepare the new backend/key and IAM permissions.
- Choose migration or reconfiguration appropriate for the goal.
- Verify resource mappings after migration.
- Run `plan` and review before applying.

If changing state keys to split environments, never copy state into two keys and leave both managing the same remote resources. Each resource must have a single state owner.

## 26. Anti-Patterns to Avoid

| Anti-Pattern | Risk | Better Practice |
| --- | --- | --- |
| Committing `terraform.tfstate` | Data exposure and state conflicts | Remote backend with access control |
| Sharing state via chat/file share | Lacks locking and full auditing | Shared backend |
| Disabling locks for parallel pipelines | Competing state writes | Per-state concurrency control |
| Granting cloud admin to every PR | Untrusted PRs could alter production | OIDC and per-job least privilege |
| Applying from feature branches | Unreviewed changes | Apply only from protected branches |
| Making plan artifacts public | May expose sensitive data | Private artifacts, short retention |
| Using one state for all environments | Large blast radius | Separate states/keys/accounts |
| Using workspaces as security boundaries | Workspaces share backend permissions | Separate identities/backends/accounts |
| Manually deleting lock objects | Risk of concurrent state writes | Verify owner and controlled `force-unlock` |
| Creating fresh state and applying over existing resources | Duplicates or unintended replacements | Restore state or import resources |

## 27. End-to-End Practice Lab

### Scenario

The Platform team manages a VPC for dev and production environments. Terraform code resides in a Git repository. The team wants to move state from local to an S3 remote backend, enable locking, and require all changes to go through PRs.

### Part A — Bootstrap Backend

1. Choose a unique bucket name and region for storing state.
2. Use a bootstrap stack to create the bucket.
3. Enable versioning, encryption, and public access block.
4. Set up the bucket policy and IAM roles for backend access.
5. Configure audit logging per policy.
6. Verify lockfile permissions.

### Part B — Migrate Root Module to Remote State

Add the backend block:

```hcl
terraform {
  backend "s3" {}
}
```

Create `backend/dev.hcl`:

```hcl
bucket       = "company-terraform-state"
key          = "network/dev/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
```

Execute:

1. Back up local state.
2. Stop any other applies.
3. Run `terraform init -backend-config=backend/dev.hcl -migrate-state`.
4. Verify state appears in the remote backend.
5. Run `terraform state list`.
6. Run `plan` and confirm no unexpected changes.

### Part C — Test Locking

1. Open a terminal and run a Terraform operation long enough to hold a lock, in a safe lab environment.
2. In a second terminal, attempt an operation requiring the same state.
3. Observe the lock contention message.
4. Wait for the first process to finish.
5. Verify the lock is released.
6. Document the behavior without deleting the lock manually.

Do not intentionally corrupt state or run `force-unlock` in a normal lab exercise.

### Part D — Set Up the PR Workflow

1. Create a branch `feature/add-private-subnet`.
2. Modify HCL to add the subnet and required routes.
3. Run `terraform fmt -check`, `init`, `validate`, and `plan`.
4. Open a PR with purpose, impact diagram, and plan summary.
5. CI re-runs checks on the exact commit.
6. Reviewers verify CIDRs, routes, security groups, environment, and destroy/replace actions.
7. Merge after required checks and approvals pass.
8. Protected apply job runs from the merged commit.
9. Verify new state, cloud resources, and pipeline result.

### Part E — Error Scenario Exercises

Answer and document the procedure for these scenarios:

- Two PRs modify the same state concurrently.
- An apply job times out, though the provider may already have created the resource.
- A backend lock object cannot be deleted due to missing IAM permissions.
- A developer accidentally changes the backend key.
- A plan artifact was generated from an older commit.
- A PR originates from an untrusted fork.
- Current state was overwritten incorrectly while remote resources still exist.

For each scenario, document the responsible owner, required evidence to collect, and preconditions before running `plan`/`apply` again.

## 28. Pull Request Review Checklist

Reviewers can use this checklist:

- PR explains the purpose and scope of the change.
- Working directory, backend key, and environment are correct.
- Provider version and `.terraform.lock.hcl` are controlled.
- `terraform fmt` and `terraform validate` pass.
- Plan was generated from the commit under review.
- All create/update/replace/destroy actions are explained.
- No critical resources are unexpectedly replaced.
- CIDRs, routing, IAM, and firewall rules are reviewed.
- State/backend/lock configuration is not altered unexpectedly.
- No secrets appear in source, tfvars, plan output, or PR comments.
- Policy/security checks pass.
- Required reviewers and CODEOWNERS approved.
- Apply job runs only from a protected branch/environment.
- Rollback/recovery plan exists for high-risk changes.

## 29. Post-Deployment Evidence to Retain

After each apply, the pipeline should record audit metadata:

- Repository and commit SHA.
- PR number and reviewer approvals.
- Terraform version.
- Provider lock file digest.
- Workspace/backend key.
- CI run ID and apply timestamp.
- Plan/apply result and resource summary.
- Protected environment approval record.
- Links to logs and monitoring evidence.

Do not store raw state, credentials, or saved plans where unauthorized users can download them. If plans must be retained for auditing, apply appropriate access control, encryption, and retention policies.

## 30. Self-Check

- Why can't Git replace a remote backend and state locking?
- What protective properties does a remote backend require?
- What permissions does an S3 backend lockfile require?
- Why must the backend bucket exist before `terraform init`?
- When is `terraform init -migrate-state` used?
- Are workspaces a security boundary?
- Why should backend identity and provider identity be separated?
- What permissions does a PR plan need compared to an apply job?
- Why shouldn't production credentials be granted to PRs from forks?
- What sensitive information can a saved plan contain?
- How do you handle lock contention safely?
- Why doesn't state locking replace CI concurrency controls?
- What should you inspect when CI is interrupted mid-apply?
- What evidence should be stored after merge and apply?

## References

- Terraform backends: https://developer.hashicorp.com/terraform/language/backend
- S3 backend: https://developer.hashicorp.com/terraform/language/backend/s3
- Terraform state locking: https://developer.hashicorp.com/terraform/language/state/locking
- Terraform init: https://developer.hashicorp.com/terraform/cli/commands/init
- Terraform plan: https://developer.hashicorp.com/terraform/cli/commands/plan
- Terraform apply: https://developer.hashicorp.com/terraform/cli/commands/apply
- GitHub Actions OIDC: https://docs.github.com/actions/security-for-github-actions/security-hardening-your-deployments/about-security-hardening-with-openid-connect
