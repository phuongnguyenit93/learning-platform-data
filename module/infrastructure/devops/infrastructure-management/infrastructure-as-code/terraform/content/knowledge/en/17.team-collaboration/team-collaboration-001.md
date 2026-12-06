# Setting Up a Git Repository for Terraform Configurations and Contribution Rules

A Git repository for Terraform needs to help the entire team understand which configuration manages which infrastructure, who is responsible for reviews, and how a change moves from a developer's workstation to the deployment environment. Repository structure, branch conventions, dependency storage, and pull request workflows all directly affect the safety of state and infrastructure.

Unlike typical application code, a Terraform change can create, replace, or destroy real resources. Therefore, repository contributions must be tied to plan reviews, apply permission controls, state and secret protection, and coordination among teams sharing resources.

This lesson guides you through setting up a Terraform repository, organizing root modules and reusable modules, establishing Git and pull request rules, assigning reviews, protecting sensitive data, and integrating automated checks.

## 1. Learning Objectives

After this lesson, you will be able to:

- Design a repository structure that distinguishes root modules, reusable modules, and examples.
- Choose how to organize configurations by environment and state boundary.
- Configure an appropriate `.gitignore` while still managing the provider lock file.
- Apply branch, commit, and pull request rules for Terraform changes.
- Identify what needs to be reviewed in a plan before approval.
- Assign ownership using CODEOWNERS or branch protection rules.
- Protect state, plans, tfvars, and credentials from being committed or exposed in logs.
- Integrate fmt, init, validate, plan, and approval into CI/CD.
- Coordinate when changing modules, state ownership, or shared resources.
- Handle rollbacks, drift, and hotfixes through a controlled process.

## 2. Principles for Designing a Terraform Repository

### 2.1. Distinguish Between Root Modules and Reusable Modules

A root module is the configuration in the directory where the team runs Terraform. It typically defines the backend, providers, input values, module calls, and state for a specific deployment scope.

A reusable module is a configuration called from a root module or another module via a `module` block. Shared modules typically expose a stable interface through variables and outputs; they should not decide the backend of the root module calling them.

Example structure:

```text
infrastructure/
  environments/
    dev/
      main.tf
      providers.tf
      backend.tf
      variables.tf
      outputs.tf
      terraform.tfvars
    prod/
      main.tf
      providers.tf
      backend.tf
      variables.tf
      outputs.tf
  modules/
    network/
      main.tf
      variables.tf
      outputs.tf
    application/
      main.tf
      variables.tf
      outputs.tf
  examples/
    network-basic/
      main.tf
  .gitignore
  README.md
```

In this example, `environments/dev` and `environments/prod` are two independent root modules that can use separate backend keys or workspaces. `modules/network` and `modules/application` are reusable modules. `examples/network-basic` is a sample root module for users to try out the module.

Not every repository is required to have this exact structure. Choose an organization suited to the scale, access permissions, and lifecycle of your infrastructure; what matters is that readers can identify which directory is a root module and which state will be affected.

### 2.2. Define State Boundaries

Each root module needs a clear state boundary and ownership. You can split them by environment, system, owning team, or deployment lifecycle.

Examples:

| Root module | Management scope | State boundary |
|---|---|---|
| `environments/dev` | Dev application resources | Dedicated dev state |
| `environments/prod` | Production application resources | Dedicated prod state, stricter access control |
| `platform/network` | Shared VPC and networking | State platform-network |
| `platform/identity` | Platform roles and policies | State platform-identity |

Do not split state solely based on the number of files. Choose boundaries so that resources that typically change together share the same owning team and can be deployed with the same permission level.

Do not let two root modules declare resources to manage the same remote object. Other stacks should reference it via outputs, data sources, or a documented shared interface.

### 2.3. Organize by Environment

There are two common patterns:

- **Separate root module directory per environment:** each environment has its own backend, provider configuration, variables, and state. This keeps deployment boundaries explicit.
- **One root module with multiple workspaces:** shares the configuration structure and selects state via workspace. Variable values, backends, and access permissions between workspaces must be strictly controlled.

Do not use workspaces as a substitute for security boundaries if environments require different access permissions, policies, or lifecycles. Production typically requires access control and approvals independent from dev.

### 2.4. Do Not Commit Runtime Data

The repository should contain reviewable and reproducible configuration. Runtime data such as state, plan artifacts, provider cache directories, or credentials are not source code.

The `.terraform.lock.hcl` file is an important exception: it is the root module's provider dependency lock file, which should normally be committed so the team and CI use the same verified provider selection. Do not confuse it with the `.terraform/` directory created by `terraform init`.

## 3. Configuring `.gitignore`

### 3.1. Files and Directories to Exclude from Git

A basic `.gitignore` for Terraform may include:

```gitignore
# Terraform working directory
.terraform/

# Local state and state backups
*.tfstate
*.tfstate.*

# Crash logs
crash.log
crash.*.log

# Saved plan files
*.tfplan
*.plan

# Local override files
override.tf
override.tf.json
*_override.tf
*_override.tf.json

# Variable files that may contain secrets
secret.tfvars
secrets.tfvars
*.secret.tfvars

# Local CLI configuration
.terraformrc
terraform.rc
```

The list above is a starting point. Adjust it according to your repository conventions and check the patterns so you do not accidentally exclude configuration files that need review.

### 3.2. Do Not Ignore the Provider Lock File

Do not add `.terraform.lock.hcl` to `.gitignore` by default. Root modules should commit the lock file to record selected provider versions and checksums. When upgrading providers, review the lock file diff alongside the plan.

Lock files are managed per root module. Independent root modules can have separate lock files because they have different dependency graphs and provider requirements. For shared modules called as child modules, consumers typically lock providers in their own root modules.

### 3.3. Handling tfvars

Not every `.tfvars` file contains secrets. Files with only non-sensitive configuration values can be version-controlled if the team wants to review inputs per environment. Files containing passwords, tokens, private keys, or sensitive data must be kept out of Git and retrieved from a secret manager or secure CI mechanism.

You can provide a sample file without secrets:

```hcl
# terraform.tfvars.example
project_name = "orders"
environment  = "dev"
aws_region   = "ap-southeast-1"
```

The README should instruct users to copy the example file and supply secrets through an appropriate source. Do not place fake values that look like real secrets in the repository.

### 3.4. If a Sensitive File Has Already Been Committed

Deleting the file in a new commit does not remove the secret from Git history. You must revoke or rotate the credential, assess the access scope, clean repository history according to security procedures, and check any copies or artifacts that were created.

Do not rely solely on `.gitignore`: files already tracked by Git continue to be tracked after adding a pattern. Check status with `git status` and handle already-tracked files according to the team's procedure.

## 4. Managing Terraform and Provider Versions

### 4.1. Constraining the Terraform Version

A root module should declare the minimum Terraform version and tested compatibility range:

```hcl
terraform {
  required_version = ">= 1.5.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

This is an illustrative example; choose constraints suitable for the HCL features, import blocks, tests, or providers used by the module. CI and developer workstations must run a compatible Terraform version.

### 4.2. Committing and Reviewing `.terraform.lock.hcl`

The lock file records the selected provider versions along with verified checksums. Committing this file prevents subsequent `init` runs from unexpectedly selecting newer providers within the constraint range.

When proactively upgrading a provider:

1. Create a separate branch for the upgrade.
2. Update constraints if needed.
3. Run `terraform init -upgrade` in the relevant root module.
4. Review changes to `.terraform.lock.hcl`.
5. Run fmt, validate, and plan.
6. Read the release notes and confirm behavioral changes.

Do not run `init -upgrade` automatically in every pipeline if the pipeline's goal is to reproduce the exact reviewed dependencies.

### 4.3. Pinning Module Sources

Modules fetched from a registry or Git should have a stable version or revision according to team policy. For example:

```hcl
module "network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "5.8.1"

  name = "application"
  cidr = "10.40.0.0/16"
}
```

For Git modules, you can reference a specific tag or commit. Avoid having production depend on a continuously changing branch without an appropriate control process.

## 5. Branch and Commit Rules

### 5.1. Use Short-Lived Branches

Each change should be made on a short-lived branch with a clear purpose. Examples:

```text
feature/add-private-subnets
fix/iam-policy-scope
chore/upgrade-aws-provider
refactor/network-module-addresses
hotfix/prod-security-rule
```

Short-lived branches reduce conflicts and minimize the time a configuration drifts from the main branch. Before opening a pull request, sync the branch with the target branch and re-run checks.

### 5.2. Keep Commits Small and Purpose-Driven

Each commit should represent one cohesive group of related changes. Examples:

```text
feat(network): add private application subnets
fix(iam): restrict artifact bucket permissions
chore(terraform): pin aws provider version
refactor(state): move network resource addresses
```

Commit messages should state the scope and intent. For state changes or replacements, describe the reason and migration approach in the pull request rather than simply writing “update terraform”.

### 5.3. Do Not Mix Unrelated Changes

Separate provider upgrades, network architecture changes, policy fixes, and repository-wide formatting into separate pull requests whenever possible. Reviews become more focused, and it is easier to pinpoint the cause if unexpected changes appear in a plan.

If a formatter produces a large diff due to a CLI version change, consider a separate formatting commit so reviewers can distinguish formatting changes from infrastructure changes.

## 6. Pull Request Workflow for Terraform

### 6.1. Pull Request Contents

A pull request should provide enough information for reviewers to understand the impact before reading the plan:

- Goal and context of the change.
- Root modules, environments, and states that may be affected.
- Expected newly created, updated, replaced, or destroyed resources.
- Provider/module version or backend changes, if any.
- State migrations, imports, moved blocks, or resource address changes.
- Impact on security, data, downtime, cost, and quotas.
- Verification steps and recovery steps if deployment fails.

### 6.2. Example Pull Request Description Template

```markdown
## Goal
Describe the problem and expected outcome.

## Scope
- Root module / environment:
- Backend / workspace:
- Related resources or modules:

## Expected Changes
- Create:
- Update:
- Replace:
- Destroy:

## Checks
- [ ] terraform fmt -check
- [ ] terraform validate
- [ ] terraform plan reviewed
- [ ] Security and cost checked

## Operations
- Risks and downtime:
- Migration or state operation:
- Backup / rollback:

## Reviewers
- Team or CODEOWNER:
```

Fill in the relevant sections; do not leave reviewers guessing which root module or state will be affected.

### 6.3. Attaching Plans Safely

The plan is critical evidence for reviewing Terraform actions. CI can store the plan as a controlled artifact or display a summary with sensitive data stripped.

Plan files and `terraform show -json` output can contain secrets or sensitive data. Do not commit them to Git, post them publicly in pull requests, or store artifacts indefinitely. Restrict download permissions, retention periods, and log access.

If the workflow uses a saved plan, apply the exact reviewed plan and ensure the plan is still valid. When state or configuration changes make an old plan stale, generate a new plan and review it again instead of trying to apply the outdated artifact.

### 6.4. Do Not Treat Summary Counts as Sufficient

Reviewers must read every resource that has an action. A plan showing “1 to destroy” can still delete a critical database; a plan with many updates can alter policies across a wide scope.

Prioritize checking:

- `-/+` or `+/-` replacements and the `forces replacement` reason.
- Destroyed resources and dependent data.
- IAM, security groups, routes, firewalls, and network exposure.
- Encryption, backups, retention, and logging.
- Tags, cost, quotas, and regions.
- Provider defaults, data sources, and `known after apply` values.

## 7. Review Rules and Access Control

### 7.1. CODEOWNERS

You can use CODEOWNERS to require owning teams to review sensitive areas:

```text
# .github/CODEOWNERS
/environments/prod/       @platform-operations
/modules/network/         @network-team
/modules/identity/        @security-team
/.github/workflows/       @devops-platform
```

Replace the paths and team names in the example with your repository's actual teams. Combine CODEOWNERS with branch protection to require approval before merging; having only a CODEOWNERS file without branch protection rules does not enforce mandatory reviews.

### 7.2. Separate Plan and Apply Permissions

You can grant state read and plan generation permissions to CI or reviewers, while restricting apply permissions to an approved deployment pipeline. Production should have approvals or environment protections according to organizational policy.

Do not share full-privilege credentials among all contributors. Use dedicated CI identities with least privilege per root module and environment, and audit backend and cloud platform logs.

### 7.3. Protect the Main Branch

Commonly applied rules:

- Block direct pushes to `main` or protected deployment branches.
- Require pull requests and an appropriate number of approvals.
- Require CODEOWNER review for sensitive areas.
- Require mandatory CI checks to pass.
- Require branches to be up to date before merging when conflicts or base changes occur.
- Restrict who can bypass branch protection.

For production, you can require an independent approval before apply even after the pull request has been merged.

## 8. CI Checks for a Terraform Repository

### 8.1. Verification Layers

| Step | Purpose | Common requirements |
|---|---|---|
| `terraform fmt -check` | Check formatting | No cloud credentials required |
| `terraform init -backend=false` | Install providers and modules | Requires access to registry or module sources |
| `terraform validate` | Check syntax and structure | Requires an initialized working directory |
| Static/security scan | Find risky configurations against policy | Choose organizational tools and rules |
| `terraform plan` | Compute expected changes against state and providers | Requires backend, credentials, and appropriate read permissions |
| Approval/apply | Deploy changes | Write permissions, approval, and state lock |

Fmt and validate do not prove a plan is safe. Nor does a plan replace human review for high-risk changes.

### 8.2. Run Checks per Root Module

`terraform fmt -recursive` can format files across a directory tree. However, `terraform validate` must be run inside each independent root module after initialization. CI needs to know which directories are root modules and check each of them.

Example for one root module:

```bash
terraform fmt -check -diff -recursive
terraform -chdir=environments/dev init -backend=false
terraform -chdir=environments/dev validate
```

Repeat init/validate for other root modules such as `environments/prod` or `examples/minimal`. For production root modules, the plan step needs the real backend and appropriate permissions; do not use `-backend=false` if the goal is to inspect production state.

### 8.3. CI Matrix

With multiple root modules, you can configure a CI matrix to run validate in parallel for each directory. Each job should:

1. Check out the same commit.
2. Install the same pinned Terraform version.
3. Run the fmt check across the repository or selected directories.
4. Initialize each root module separately with the backend appropriate for the check type.
5. Validate and store logs without secrets.

Do not run plan/apply concurrently on the same backend/workspace without locking and coordination mechanisms. State locks protect state write operations, while CI concurrency groups help prevent jobs from competing on the same environment.

### 8.4. Apply After Merge

A controlled deployment workflow typically generates a plan for the merged commit, stores the artifact with restricted access, displays a summary, and requires approval for sensitive environments. After approval, the pipeline applies the exact valid plan.

If state changes or another pipeline applies after the plan was created, Terraform may reject the stale plan. Generate a new plan and repeat review/approval per policy rather than bypassing the error.

## 9. Coordinating When Multiple People Work on Terraform

### 9.1. Avoid Concurrent Applies on the Same State

Backend locking prevents multiple processes from writing to the same state simultaneously, but it does not replace coordination. One person may be editing a configuration while another pipeline has already applied a newer commit. Communicate ongoing deployments and ensure plans are generated from the right commit.

Do not use `-lock=false` to skip waiting for a state lock in normal workflows. If a lock persists unusually long, verify running processes and follow backend guidance before intervening.

### 9.2. Sharing Shared Resources

When multiple teams share a VPC, cluster, DNS zone, or IAM role, designate one team and one state responsible for managing the foundational resource. Consuming teams use outputs, data sources, or a documented contract.

Contribution workflows for shared resources should specify reviewers from the owning team, impact on consumers, and deployment timing. Never import the same object into each team's state.

### 9.3. Modifying Shared Modules

When modifying a reusable module, check examples and consuming root modules within the repository. If the module is consumed via a registry or Git across multiple repositories, release a new version and update consumers according to plan.

Input/output changes can break compatibility. Clearly document new variables, defaults, changed outputs, moved blocks, and required module versions. Do not change the meaning of an output simply because the internal implementation was refactored.

### 9.4. State Migration and Import

Changes such as `moved` blocks, imports, `state mv`, `state rm`, or transferring ownership between two states must be described specifically in the pull request. Identify the source/target states, remote IDs, backups, apply freeze windows, and verification plan.

When transferring between two independent states, locking one state does not lock the other. Coordinate so that no pipeline or user writes to either state during the handoff.

## 10. Rollback, Hotfix, and Drift

### 10.1. Reverting Git Does Not Automatically Revert Infrastructure

Reverting a commit only changes source code in Git. It does not automatically call providers to restore previously applied infrastructure. After a revert, generate a new plan and review the actions Terraform proposes to take.

For example, if a commit changing an instance type was applied, reverting the commit may cause the plan to propose changing back to the old instance type. Actual behavior still depends on the provider and current state.

Do not use force push to “rollback” deployed configurations on the main branch. Create a reviewed revert commit or hotfix so history and operational decisions are recorded.

### 10.2. Production Hotfixes

Hotfixes may require an expedited workflow during an incident, but they must still preserve records of the approver, plan, state scope, and how Git will be resynchronized. If changes are made directly outside Terraform, record the drift and create a corresponding configuration change once the service is stable.

Do not leave a manual hotfix as an unrecorded state. The next plan run may propose overwriting that change.

### 10.3. Detecting Drift

Periodically generate plans or refresh-only plans according to operational policy to detect changes made outside Terraform. Classify drift into:

- Valid approved changes that need to be updated in HCL.
- Temporary changes that need to be restored to the desired configuration.
- Changes managed by another system assigned to own specific attributes.
- Unintended changes requiring a security or incident investigation.

Do not automatically apply all drift without understanding the cause, especially for databases, network policies, IAM, and stateful data resources.

## 11. Documentation Needed in the Repository

The repository README should help contributors get started without guessing:

- Repository purpose and infrastructure scope.
- List of root modules and environments.
- State boundaries, backends, and workspace naming conventions; do not include credentials.
- Terraform CLI version and installation instructions.
- How to init, fmt, validate, and generate a plan.
- How to supply inputs and secrets safely.
- Branch, commit, pull request, and approval workflows.
- CODEOWNER teams and contacts when modifying shared resources.
- Procedures for imports, state migrations, hotfixes, and rollbacks.
- Policies for artifacts, logs, and sensitive data.

Example command section in a README:

```bash
# Run from the repository root
terraform fmt -check -diff -recursive

# Check a root module
terraform -chdir=environments/dev init -backend=false
terraform -chdir=environments/dev validate

# Generate a plan in an environment with backend and credentials configured
terraform -chdir=environments/dev plan -out=dev.tfplan
```

The README should clearly distinguish which commands perform static checks only and which access the backend or cloud APIs. Prevent newcomers from accidentally running apply on production.

## 12. Common Mistakes

| Mistake | Consequence | How to improve |
|---|---|---|
| Not distinguishing root modules and reusable modules | Init/validate/plan run in the wrong directory or against the wrong state | Explicitly list each root module in the README |
| Committing `.terraform/` or state | Repository contains caches or sensitive data | Use `.gitignore` and check staged files |
| Ignoring `.terraform.lock.hcl` | Workstations and CI may select different providers | Commit the lock file for each root module |
| Committing secrets in tfvars | Secrets can remain in Git history | Use a secret manager and rotate if exposed |
| Reviewing HCL only, skipping the plan | Misses replacements, destroys, or wide diffs | Enforce appropriate plan reviews |
| Merging directly into the main branch | Bypasses approvals and CI | Enable branch protection |
| Using full-privilege credentials for every contributor | Increases blast radius if credentials leak | Use dedicated identities and least privilege |
| Multiple root modules managing the same object | State conflicts and unexpected deletions | Designate one owning state |
| Running `init -upgrade` in every CI job | Dependencies can change unexpectedly | Only upgrade in a dedicated pull request |
| Assuming Git revert undoes apply | Infrastructure remains in the deployed state | Generate a new plan to evaluate recovery actions |
| Concurrent applies on the same state | Competing jobs or stale plans | Locking and CI concurrency per state/workspace |

## 13. Standard Contribution Workflow

1. Read the README, identify the affected root module, environment, and state.
2. Create a short-lived branch with a name reflecting the goal.
3. Edit the configuration and update related documentation or examples.
4. Run `terraform fmt` and review the diff.
5. Run init/validate for each root module that needs checking.
6. Generate a plan in the appropriate environment; store the artifact per security policy.
7. Write a pull request stating scope, actions, risks, and recovery steps.
8. Obtain reviews from CODEOWNERS and teams responsible for related resources.
9. Wait for CI and required approvals to pass before merging.
10. The deployment pipeline generates or verifies the plan, requests approval, and applies according to granted permissions.
11. Verify infrastructure after apply, monitor for drift, and update documentation if needed.

## 14. Repository and Pull Request Review Checklist

- [ ] Repository structure clearly distinguishes root modules, reusable modules, and examples.
- [ ] Each root module has a clear backend/workspace and state boundary.
- [ ] No two states share ownership of the same remote object.
- [ ] `.gitignore` excludes caches, state, plans, and local files that may contain secrets.
- [ ] Root module `.terraform.lock.hcl` files are committed and reviewed.
- [ ] No credentials or secrets exist in files, commits, logs, or artifacts.
- [ ] Terraform/provider/module versions are constrained and upgraded in a controlled manner.
- [ ] Branches and commit messages clearly state the purpose of changes.
- [ ] Pull requests describe root modules, environments, state, and expected actions.
- [ ] Plans are reviewed, especially replacements, destroys, and security changes.
- [ ] CODEOWNERS and branch protection require the right reviewers.
- [ ] CI runs fmt, init, and validate for each relevant root module.
- [ ] Plan/apply use the right backend, identity, locking, and concurrency controls.
- [ ] Production applies have approvals and an audit trail.
- [ ] State migrations, imports, and hotfixes have dedicated plans.
- [ ] README describes how to contribute and operate safely.

## 15. Self-Assessment Questions

1. How does a root module differ from a reusable module in terms of its role in the repository?
2. Why does each root module need a clear state boundary?
3. Which Terraform files should be ignored, and why should `.terraform.lock.hcl` be committed?
4. Should every tfvars file be excluded from Git? Explain how to tell them apart.
5. What information should a Terraform pull request describe so reviewers can assess risk?
6. How do CODEOWNERS and branch protection work together?
7. Why should plan artifacts be protected like sensitive data?
8. Why does CI need to init/validate each root module separately?
9. Does reverting a commit automatically restore already-applied infrastructure?
10. How do you coordinate transferring ownership between two Terraform states?

You are ready to collaborate on a Terraform repository when you can organize root modules and state clearly, contribute via pull requests with reviewed plans, protect state and secrets, and coordinate with resource-owning teams throughout the change lifecycle.
