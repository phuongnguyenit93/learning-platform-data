# Managing .terraform, .terraform.lock.hcl, state, and plan in Git

Terraform uses several types of files and data to turn HCL configurations into controlled infrastructure changes. Some components serve only the machine running Terraform, some record provider versions, some store resource state, and some describe proposed changes. When placing a project under Git, you must clearly identify which components belong to shared source code and which are operational data or may contain sensitive information.

In a Terraform infrastructure management workflow, Git stores configuration change history and reproducible dependency decisions. State and plans serve operational processes and must be managed with proper security, access control, and storage mechanisms. Accidentally committing these files to the repository can expose data, cause conflicts between team members, or lead pipelines to operate against the wrong state.

After this lesson, learners will be able to:

- Distinguish the `.terraform/` directory, `.terraform.lock.hcl` file, state, and saved plans.
- Determine which files should be committed and which should be excluded from Git.
- Write an appropriate `.gitignore` for a Terraform repository.
- Explain why the provider lock file should be reviewed and committed.
- Choose state and plan storage approaches suited to team collaboration and CI/CD.
- Build a Git workflow from configuration changes to plan review and controlled apply.

## 1. Four components with distinct roles

A Terraform project directory may contain `.tf` configurations, input variables, a provider lock file, a local working directory, state, and plans. These components do not share the same purpose and should not be managed identically.

| Component | Contents and purpose | Typical Git management |
| --- | --- | --- |
| `.terraform/` | Local working data created by Terraform during initialization, including backend metadata, installed providers, and downloaded modules. | Do not commit; add to `.gitignore`. |
| `.terraform.lock.hcl` | Records provider version selections and checksums so subsequent initializations use the same chosen dependencies. | Commit and review alongside configuration changes. |
| State, typically `terraform.tfstate` when using the local backend | Maps configuration to real-world objects, storing identifiers and attributes of resources managed by Terraform. | Do not commit; store using an appropriate backend and protection mechanisms. |
| Saved plan, e.g., `change.tfplan` | Saved plan output so that exact reviewed plan can be inspected or applied. | Do not commit; if sharing across CI/CD steps, use artifact storage with access controls and retention limits. |

A key point to remember is that the lock file is not a state lock. `.terraform.lock.hcl` pins provider version choices; state locking prevents multiple processes from writing state concurrently during operations and depends on backends that support locking.

## 2. The `.terraform/` directory: local working data

When you run `terraform init`, Terraform prepares the working directory for the current configuration. The `.terraform/` directory typically contains:

- Metadata for the initialized backend and working configuration details.
- Provider plugins downloaded for the project.
- Modules downloaded from declared sources.
- Other internal data Terraform needs to operate on the configuration directory.

This data is reproducible by re-initializing the project. Its contents depend on the configuration, platform, and host environment. Therefore, committing `.terraform/` bloats the repository, introduces machine-specific artifacts into Git history, and can cause unnecessary differences across environments.

Typically, after cloning the repository, a team member runs:

```bash
terraform init
```

Terraform reads the configuration, lock file, and backend to prepare `.terraform/` again on that machine. If the lock file is committed and no dependency upgrade is requested, Terraform can select the same provider versions already recorded by the team.

Do not manually delete or edit metadata inside `.terraform/` while Terraform is running. If the directory becomes corrupted or needs re-initialization, stop any process operating on the configuration directory, investigate the cause, and re-run `terraform init`. Never delete state just because you want to refresh `.terraform/`: state is separate data with a different lifecycle.

## 3. `.terraform.lock.hcl`: locking provider version selections

Terraform requires providers to communicate with infrastructure platforms. Configurations can set provider version constraints in the `required_providers` block, yet a constraint like `~> 5.0` still permits multiple concrete versions. The lock file records the selected version and the checksums Terraform uses to verify provider packages.

Example configuration declaring a provider:

```hcl
terraform {
  required_providers {
    example = {
      source  = "example-org/example"
      version = "~> 2.4"
    }
  }
}
```

After running `terraform init`, Terraform may create or update `.terraform.lock.hcl`. Its contents are in HCL format and may include the exact version along with `h1:` or `zh:` hashes used for package verification:

```hcl
provider "registry.terraform.io/example-org/example" {
  version     = "2.4.3"
  constraints = "~> 2.4"
  hashes = [
    "h1:...",
    "zh:...",
  ]
}
```

This is an abbreviated example to illustrate structure; actual checksums are generated by Terraform and must be preserved intact. Never enter fake checksums or edit versions in the lock file by hand.

### Why commit the lock file?

Without sharing the lock file, each machine or pipeline could pick a different provider version within the allowed constraint range. This reduces reproducibility and can introduce discrepancies when provider behavior changes between releases.

For a Terraform application project, `.terraform.lock.hcl` is normally part of the source code tracked in Git. When a developer adds a provider or intentionally upgrades one, lock file changes should appear in the pull request so reviewers see which dependencies will be used.

### Working with the lock file

Initialize or synchronize dependencies according to the existing lock file:

```bash
terraform init
```

In pipelines that must ensure provider selections are not modified unexpectedly, use read-only lock file mode:

```bash
terraform init -lockfile=readonly
```

When intentionally updating providers within declared constraints, run:

```bash
terraform init -upgrade
```

The `-upgrade` flag allows Terraform to search for newer versions satisfying constraints and update the lock file. Therefore, use it only when intentionally upgrading dependencies. Afterward, review the diff, test the configuration, and commit lock file updates together with related changes.

If the team develops across multiple operating systems or architectures, the lock file may need checksums for multiple platforms. You can use `terraform providers lock` with appropriate platform flags to populate checksums for all target environments. Always generate the lock file with Terraform and review the result instead of editing checksum lists manually.

### The lock file does not lock every dependency

`.terraform.lock.hcl` focuses on providers. It does not replace managing module sources and versions. For modules fetched from a registry, declare an appropriate `version` in the `module` block; for modules fetched from Git, use stable refs such as tags or specific commit hashes rather than tracking a constantly moving branch.

The lock file also does not record the running Terraform CLI version. The CLI version is constrained separately using `required_version` in the `terraform` block and should be aligned in environment documentation or CI/CD configuration.

## 4. State: operational data that must be protected

Terraform state maps resource addresses in the configuration to identifiers of real-world objects. State lets Terraform know which resources have already been created, which attributes were recorded, and what to compare against when planning changes.

With the default local backend, state typically resides in `terraform.tfstate` in the configuration directory. Terraform may also create local backups, such as `terraform.tfstate.backup`. When using a remote backend, state is stored in the backend system rather than managed as a regular file inside the repository.

### Why not commit state?

State can contain:

- Names, identifiers, network addresses, and attributes of infrastructure resources.
- Connection details or sensitive values returned by providers.
- Secret values passed into configuration or recorded during resource creation.
- Internal topology details that reveal how the system is structured.

Marking a variable as `sensitive` primarily controls how Terraform displays values in certain outputs; it does not mean the value is excluded from state or all plans. Consequently, state must be treated as sensitive data even when the configuration uses `sensitive = true`.

Putting state into Git also creates copies across commit history, branches, clones, and backups. Deleting the file in a new commit does not automatically purge data from already-shared history. Therefore, a repository is not a place to store shared state.

### Using an appropriate backend for teams

When multiple people or pipelines manage an environment, use an appropriate remote backend to store state centrally. The backend should meet the organization's operational requirements, including:

- Durable storage with suitable encryption mechanisms.
- Access control by user, group, or workload identity.
- Support for state locking when offered by the backend.
- Version history or recovery mechanisms per operational requirements.
- Backup, monitoring, and incident response procedures.

Illustrative example of a remote backend:

```hcl
terraform {
  backend "remote" {
    organization = "example-organization"

    workspaces {
      name = "network-production"
    }
  }
}
```

This is an illustrative configuration for the corresponding remote backend; organization names, workspaces, and authentication must be replaced with actual environment values. Each backend type has different syntax and capabilities. Read the documentation for your chosen backend to configure storage, authentication, and locking.

Backend and provider are two distinct concepts. Providers manage platform resources; backends store state and may provide mechanisms to coordinate state access. Backend configuration is typically prepared during `terraform init`.

### State locking and concurrent operations

When a backend supports locking, Terraform locks state during certain write-capable operations to prevent processes from updating the same state simultaneously. If another process holds the lock, a new process may wait or exit with a state lock error.

Never attempt to bypass a lock merely to force a command to proceed. First, identify which process holds the lock and whether it is still active. Only use force-unlock according to your team's incident procedure after verifying the lock is orphaned and no valid process is still operating. Unlocking at the wrong time can cause two processes to write state simultaneously.

The `.terraform.lock.hcl` file does not provide this mechanism. Committing the lock file does not prevent two people from running `terraform apply` at the same time; that protection depends on the backend and operational workflow.

## 5. Saved plan: stored change plan

The `terraform plan` command reads configuration, state, and provider data to compute proposed changes. When run without `-out`, Terraform displays the plan in the terminal. If you need to save the plan to apply the exact reviewed contents, you can use:

```bash
terraform plan -out=change.tfplan
```

The `change.tfplan` file is a saved plan in binary format. You can inspect its contents in human-readable form using:

```bash
terraform show change.tfplan
```

And apply that exact saved plan using:

```bash
terraform apply change.tfplan
```

When passing a saved plan file to `terraform apply`, Terraform executes the actions in that plan without prompting to generate a new interactive plan. If state or related conditions have changed such that the plan can no longer be applied, Terraform may reject it and require generating a new plan.

### Why not commit saved plans?

Saved plans can contain sensitive data and resource details, including values marked `sensitive`. The binary format is also unsuitable for review via Git diffs. Furthermore, a plan is tied to the state and moment it was created; keeping it around or reusing it after the environment has changed can render it stale.

Therefore, do not put `*.tfplan` or similar saved plan files in the repository. If a CI/CD workflow needs to pass a plan from a review step to an apply step, use dedicated artifact storage with access control, encryption, short retention periods, and clear linkage to the commit, workspace, or environment that produced the plan. Only authorized people or workloads should have permission to read and use that artifact.

Text output from `terraform plan` should also be reviewed before posting to pull requests or public log systems. It can expose internal details and values that should not be widely shared. JSON output from `terraform show -json` especially requires protection because it can contain rich structured data and sensitive values.

## 6. Configuring `.gitignore` for a Terraform repository

The repository should ignore reproducible working data, local state, saved plans, and crash logs. Example:

```gitignore
# Terraform working directory
/.terraform/

# Local state and state backups
*.tfstate
*.tfstate.*

# Saved plan files
*.tfplan
*.plan

# Crash logs
crash.log
crash.*.log

# Local CLI configuration and override files
.terraformrc
terraform.rc
override.tf
override.tf.json
*_override.tf
*_override.tf.json
```

Do not add `.terraform.lock.hcl` to the ignore list. This is a dependency file that should be committed so environments use consistent provider selections.

You do not necessarily have to ignore all `*.tfvars` mechanically. Some projects commit sample variable files or non-sensitive default values. For files containing passwords, tokens, private keys, or sensitive data, exclude them from Git and use a secret manager or CI/CD secret injection. You can add specific paths to `.gitignore`, for example:

```gitignore
# Examples: ignore only local files that contain secrets
secrets.tfvars
secrets.auto.tfvars
local.private.tfvars
```

Template files can be committed once secrets are removed and dummy values are used, such as `terraform.tfvars.example`. Align naming conventions across the team to avoid confusing template files with files containing real data.

After updating `.gitignore`, verify what Git is tracking:

```bash
git status --short
git check-ignore -v .terraform/ terraform.tfstate change.tfplan
```

`git check-ignore -v` identifies which rule ignores a given path. If a file was already tracked by Git beforehand, adding an ignore rule will not automatically remove it from the index. You must untrack it intentionally, for example:

```bash
git rm --cached terraform.tfstate
```

This command only removes the file from Git's index without deleting it from the working tree. If state was ever committed or pushed to a remote, this does not purge copies from history; treat it as a data incident and execute appropriate remediation, credential revocation, or rotation procedures.

## 7. What should be committed in a Terraform project?

A repository typically retains infrastructure configurations and dependencies reviewed by the team:

| Should commit | Commit only after inspection | Do not commit |
| --- | --- | --- |
| `.tf` configuration files, module structure, docs, and secret-free examples. | `.tfvars` files containing environment parameters verified to have no secrets and comply with project policy. | `.terraform/` directory. |
| `.terraform.lock.hcl`. | Sanitized output files or plan reports cleared for disclosure with a clear review purpose. | `terraform.tfstate`, state backups, and any state exports. |
| Sample variable files such as `terraform.tfvars.example`. | Sample backend configuration files stripped of environment identifiers or secrets. | Saved plans such as `change.tfplan`, `*.tfplan`, or sensitive plan artifacts. |
| `.gitignore`, workflow docs, and CI/CD check configurations. | Non-sensitive environment configs per organizational storage policy. | Credentials, private keys, tokens, secret files, and logs that may contain sensitive data. |

Commit decisions must consider both content and organizational policy. Filenames do not guarantee a file is safe: a `.tf` file or log can still contain secrets if an author puts values directly into the configuration.

## 8. Git workflow for Terraform changes

A controlled workflow can be structured as follows:

```mermaid
flowchart TD
    A[Clone repository] --> B[terraform init]
    B --> C[Edit HCL configuration]
    C --> D[terraform fmt and validate]
    D --> E[Review configuration and lock file diff]
    E --> F[Commit and open pull request]
    F --> G[CI generates terraform plan]
    G --> H[Review plan per environment]
    H --> I{Approved?}
    I -- No --> J[Revise or close request]
    I -- Yes --> K[Apply per approved workflow]
    K --> L[Verify results and record deployment audit trail]
```

In this flow, Git stores configurations, the lock file, and review history. The backend stores state. Saved plans are produced in CI or the deployment environment and stored appropriately only if carried forward to the apply step.

### Step 1: Sync repository and initialize

```bash
git switch main
git pull --ff-only
terraform init
```

If a pipeline or environment must strictly adhere to the lock file, use `terraform init -lockfile=readonly`. With a remote backend, verify you are operating in the intended workspace or state scope for the target environment.

### Step 2: Verify changes before committing

```bash
terraform fmt -check -recursive
terraform validate
git status --short
git diff -- . ':!*.tfstate'
```

Review both HCL configuration and `.terraform.lock.hcl`. If the lock file changed unexpectedly, investigate the cause before committing. Do not stage state, plans, or secret files.

### Step 3: Create pull request and plan

After changes are committed, the pipeline should initialize the right CLI and provider versions, then generate a plan for the target environment. For example:

```bash
terraform init -lockfile=readonly
terraform plan -out=review.tfplan
terraform show review.tfplan
```

If the plan must be preserved so the apply step executes the exact reviewed result, pass the file via protected artifact storage. Do not push that file to Git. Pull requests should give reviewers visibility into the environment scope, tested commit, proposed changes, and required approvals.

### Step 4: Apply and verify

Once approvals are met, the pipeline or authorized operator executes apply following the environment's workflow. If using a reviewed saved plan, apply the exact artifact generated from the corresponding commit. After deployment, verify actual results, check for errors, and ensure state was updated successfully in the backend.

Never reuse an old plan after configuration, state, or environmental changes invalidate it. When Terraform rejects a plan as stale, generate and review a fresh plan.

## 9. Common scenarios

| Scenario | Cause or risk | Resolution |
| --- | --- | --- |
| `.terraform/` appears in `git status` | Repository is missing an ignore rule for the working directory or the directory is already tracked. | Add `/.terraform/` to `.gitignore`; if already tracked, remove from the index after verifying the path. |
| `.terraform.lock.hcl` changes after `terraform init` | A new provider was added, the lock file lacks selections for the current platform, or an upgrade command ran. | Review the diff, verify versions and checksums; commit only when changes are intentional. |
| CI reports lock file needs updating | Provider configuration and lock file are out of sync, or the pipeline uses readonly mode. | Update the lock file in a dev environment, review, and commit; do not disable readonly to hide discrepancies in CI. |
| State conflicts or is locked | Multiple processes operating concurrently or a previous run terminated abnormally. | Identify the process holding the lock and check the backend; wait or follow incident procedures. Only force-unlock after verifying it is safe. |
| State committed to Git | `.gitignore` lacked rules or the file was previously tracked. | Stop further sharing, notify owners, remediate history and copies per procedure; assess, revoke, or rotate potentially exposed secrets. |
| Apply reports saved plan is no longer valid | State or relevant conditions changed since the plan was created. | Generate a new plan, review it again, and obtain approvals per workflow. |
| Different team members select different provider versions | Lock file was not committed or members upgraded dependencies individually. | Commit the lock file, run `terraform init` honoring the lock file, and upgrade only via reviewed changes. |

## 10. Checklist before pushing Terraform changes to Git

Before opening a pull request or running a deployment pipeline, check:

1. `.tf` files and modules contain only configuration, with no embedded credentials or secrets.
2. `.terraform/` is ignored by Git.
3. `.terraform.lock.hcl` is tracked and its changes have been reviewed.
4. `terraform.tfstate`, state backups, and state exports are not staged or committed.
5. Saved plans are not committed; if carried into an apply step, artifacts are stored with appropriate permissions and retention.
6. Variable files containing secrets are managed via a secret manager or environment secret injection.
7. Pipelines use Terraform CLI and provider versions matching the repository.
8. Plans are generated for the correct environment and reviewed before applying.
9. The backend has access controls, state protection, and locking suited to the number of users or pipelines operating concurrently.

## Conclusion

Managing Terraform in Git requires separating source code, dependencies, and operational data. The `.terraform/` directory is reproducible and should be ignored; `.terraform.lock.hcl` should be committed to keep provider selections consistent; state must be stored in a secure backend; saved plans must be protected as operational artifacts and kept out of the repository. Combining `.gitignore`, lock file reviews, access-controlled backends, and clear pull request, plan, and apply workflows allows teams to reproduce infrastructure changes and reduce the risk of data leaks or concurrent state writes.
