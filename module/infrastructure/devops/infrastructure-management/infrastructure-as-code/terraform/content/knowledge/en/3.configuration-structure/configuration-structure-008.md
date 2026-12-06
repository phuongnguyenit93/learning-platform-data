# Building an Appropriate .gitignore and Avoiding Sensitive Information in the Code Repository

Terraform turns infrastructure into source code that can be reviewed, versioned, and deployed repeatably. Therefore, the Git repository for a Terraform project needs to keep configuration files and information required for collaboration, while excluding runtime-generated data and secret values from shared history. A well-designed `.gitignore` reduces the risk of accidentally committing state, deployment plans, environment variables, or credentials.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, learners work with providers, resources, modules, the plan/apply workflow, state, backends, locks, and CI/CD. These components generate many file types with varying levels of sensitivity. This lesson, part of the **Configuration Structure** chapter, focuses on identifying files to manage in Git, building suitable ignore rules, and responding safely when secrets have already been committed to the repository.

## 1. Distinguishing files to commit and files to ignore

Not every file appearing in a Terraform directory should be shared via Git. Classify files by purpose and content before writing rules.

| File group | Examples | Typical handling | Reason |
|---|---|---|---|
| Terraform configuration | `*.tf`, `*.tf.json` | Commit | Source code describing infrastructure that must be reviewed |
| Modules and documentation | Module directories, README.md | Commit | Enables reuse and explains configurations |
| Provider lock file | `.terraform.lock.hcl` | Commit | Records provider versions and checksums so environments install dependencies consistently |
| Terraform working directory | `.terraform/` | Ignore | Contains working data and downloaded dependencies |
| Local state and backups | `*.tfstate`, `*.tfstate.*` | Ignore | May contain resource attributes, sensitive data, and infrastructure metadata |
| Plan files | `*.tfplan`, `*.plan` | Ignore | May contain input values and sensitive data used in the plan |
| Environment variable files | `*.tfvars`, `*.tfvars.json` | Usually ignore | Often contain environment-specific configs, sometimes passwords or tokens |
| Sample variable files | `*.tfvars.example` | Can commit | Illustrates variable structure and names using dummy values |
| Crash logs | `crash.log`, `crash.*.log` | Ignore | May contain paths, configuration data, or internal diagnostics |
| Local override files | `override.tf`, `*_override.tf` | Usually ignore | Can alter effective configuration only on one person's machine |
| Credentials | `.env`, private keys, credential files | Ignore and store outside repo | Grants access to accounts or resources |

An important rule: **`.terraform.lock.hcl` should be committed**. This file is neither state nor a place to store passwords. It records provider choices and checksums so Terraform can install the exact dependencies validated by the team. Ignoring the lock file reduces consistency between developer machines and CI.

State must be protected even when some values are declared `sensitive` in Terraform. The `sensitive` attribute primarily controls how values appear in output; it does not render data stored in state or plan files harmless.

## 2. How Git applies .gitignore

`.gitignore` is a text file placed in a Git repository containing filename and directory patterns that Git should ignore when scanning untracked files. Git reads rules from the current directory and parent directories; rules in subdirectories can apply specifically to that subtree.

Common syntax patterns:

| Pattern | Meaning |
|---|---|
| `.terraform/` | Ignores directories named `.terraform` at any depth within the rule file's scope |
| `*.tfstate` | Ignores filenames ending in `.tfstate` |
| `*.tfstate.*` | Ignores backups or auxiliary files with a suffix after `.tfstate.`, such as `terraform.tfstate.backup` |
| `/terraform.tfvars` | Applies only to the `terraform.tfvars` file at the same level as .gitignore |
| `logs/` | Ignores the `logs` directory |
| `!example.tfvars` | Negation: does not ignore files matching an earlier pattern, provided Git can still traverse its parent directories |

The `!` prefix re-includes a previously ignored path. If a parent directory has been completely ignored, simply adding a negation for a child file is usually not enough; you must also re-include the parent directory in the proper rule order. When using negations, verify the result with `git check-ignore`.

Ignore rules only affect files not yet tracked by Git. If a file has already been committed, adding its name to `.gitignore` does not automatically remove it from the index or history. Keep this in mind when handling a secret file that was committed by mistake.

There are three common places to declare ignore rules:

- `.gitignore` in the repository: rules shared across the entire team, which should capture project conventions.
- `.git/info/exclude`: rules specific to one local clone, not committed.
- Global Git ignore file: suitable for OS or IDE temporary files on a personal machine; should not replace shared project rules.

## 3. Sample .gitignore for a Terraform project

A starter configuration might look like this:

```gitignore
# Terraform working directory and downloaded dependencies
.terraform/

# Local state and state backups
*.tfstate
*.tfstate.*

# Saved plan files and exported plan data
*.tfplan
*.plan
*.tfplan.json
*.plan.json

# Crash logs
crash.log
crash.*.log

# Variable files that may contain environment-specific values or secrets
*.tfvars
*.tfvars.json

# Local override files
override.tf
override.tf.json
*_override.tf
*_override.tf.json

# User-specific Terraform CLI configuration
.terraformrc
terraform.rc

# Local environment files
.env
.env.*
!.env.example

# Private keys and certificate bundles (adjust to project conventions)
*.pem
*.key
*.p12
*.pfx
```

This is a baseline template and should be adapted to your project's conventions and actual file types. Understand the meaning of each group before copying:

- `.terraform/` holds working data, plugins, and modules downloaded for the configuration directory. These dependencies can be re-downloaded from registries when running `terraform init`.
- `*.tfstate` and `*.tfstate.*` cover local state and suffixed backups. State often holds resource identifiers, configuration attributes, connection details, and sometimes secret values.
- `*.tfplan` and `*.plan` cover plan files saved via the `-out` option. Plan files can contain sensitive input data even when certain values are marked `sensitive`.
- `*.tfvars` and `*.tfvars.json` cover files supplying values to input variables. Some projects may have safe sample variable files to commit; use clear names such as `dev.tfvars.example` and populate only dummy values.
- Override files can add to or replace configuration during a run, so they are normally meant for local testing. If a project actively manages overrides in Git, remove those patterns from `.gitignore` and review them like normal source code.
- `.terraformrc` and `terraform.rc` are per-user CLI configurations that may hold private registry credentials or personal machine settings.
- `.env` and `.env.*` typically hold local environment variables. The `!.env.example` exception preserves the template file to document variable structure without putting real values into the repo.
- Private key and certificate bundle patterns should only be included if project conventions use those formats. Avoid overly broad patterns if the project contains valid source files sharing the same extension.

Do not add `.terraform.lock.hcl` to the ignore list. Verify that the lock file still appears in `git status` when created or updated and is committed according to the team's review process.

### 3.1. Retaining safe template files

Teams can still share variable structure without sharing real values. For example, create `terraform.tfvars.example`:

```hcl
region        = "example-region-1"
instance_size = "example-small"
environment   = "development"
```

The values above merely illustrate formatting. Template files must not contain tokens, passwords, private keys, or sensitive IDs from real environments. When needed, users copy the template to a private file, such as `terraform.tfvars`, and fill in local values. That private file is ignored by the `*.tfvars` rule.

For multi-environment projects, use clear template names:

```text
environments/
├── dev.tfvars.example
├── staging.tfvars.example
└── production.tfvars.example
```

Template contents should document required variables, data types, and clearly recognizable dummy values. Never use a value that looks like a real credential as an example.

## 4. Identifying sensitive data in a Terraform project

Sensitive information is more than just passwords. When reviewing a change, watch for the following categories:

| Data category | Examples | Why it needs protection |
|---|---|---|
| Authentication secrets | API tokens, client secrets, database passwords | May allow signing in or calling APIs with granted privileges |
| Cryptographic keys | SSH private keys, signing keys, certificates with private keys | May allow identity spoofing or data decryption |
| Environment variable values | `.env`, per-environment variable files | May contain credentials, internal endpoints, or deployment details |
| Terraform state | Resource addresses, IDs, attributes, provider data | Can expose infrastructure topology and secret values |
| Saved plans and diagnostic output | Plan files, JSON plan exports, crash logs | Can contain configuration values and sensitive data used during evaluation |
| Registry access details | CLI config or private registry tokens | May allow downloading private modules/providers or accessing the organization |

Do not assume that marking a variable or output as `sensitive` encrypts the data. Example:

```hcl
variable "database_password" {
  type      = string
  sensitive = true
}

output "database_password" {
  value     = var.database_password
  sensitive = true
}
```

Declaring `sensitive` causes Terraform to mask the value in certain CLI and UI outputs. The value can still be stored in state and may appear in plan data or outputs with corresponding access permissions. Therefore, you still need to protect backends, state read permissions, plan files, logs, and backup locations.

## 5. Supplying secrets without committing to Git

Terraform needs configuration values and credentials at runtime. Choose a delivery mechanism suited to your environment, access controls, and operational workflow.

### 5.1. Using environment variables for input variables

Terraform supports reading input variables from environment variables prefixed with `TF_VAR_`. For example, a variable declared in configuration as `database_password` can be supplied via the `TF_VAR_database_password` environment variable.

In PowerShell:

```powershell
$env:TF_VAR_database_password = "example-only-not-a-real-secret"
terraform plan
Remove-Item Env:TF_VAR_database_password
```

In bash or zsh:

```shell
export TF_VAR_database_password="example-only-not-a-real-secret"
terraform plan
unset TF_VAR_database_password
```

The illustrative string above is not a real password. Do not write secret values into committed scripts, shared command histories, CI logs, or screenshots. Environment variables separate values from configuration files, but they do not eliminate all risks: processes with sufficient permissions can still read the environment, and shell history persistence varies by system.

### 5.2. Using a secret manager or platform identity mechanisms

In shared environments, prefer secret management systems or workload identities supported by the organization and platform. Examples include cloud secret managers, CI/CD secret stores, HashiCorp Vault, HCP Terraform variable sets, or workload identity mechanisms.

Principles to apply:

1. Grant least privilege to users, pipelines, and workloads.
2. Separate credentials by environment and purpose; avoid sharing one administrative key across all tasks.
3. Prefer short-lived identities or automated credential issuance when supported by the platform.
4. Restrict read access to state and secret stores by role.
5. Audit access and rotate credentials according to organizational policy.
6. Never print secret values into logs, outputs, artifacts, or pipeline error messages.

Cloud provider CLIs may support logging in and configuring profiles on developer machines. Personal config files typically live outside the repository; do not copy credential directories into the project for convenience.

### 5.3. Separating public configuration from secret values

A Terraform configuration can declare variable names, types, and how variables are used. Actual values are supplied from the runtime environment or a secret store.

```hcl
variable "region" {
  type        = string
  description = "Region used by the deployment"
}

variable "database_password" {
  type        = string
  sensitive   = true
  description = "Password supplied at runtime"
}
```

This configuration snippet can be committed because it only declares the input interface. The value for `database_password` must be provided through the chosen secret mechanism. Review default values, examples, test fixtures, and documentation as well to ensure they do not accidentally contain real access credentials.

## 6. Verifying ignore rules before committing

After creating or updating `.gitignore`, test both the rules and repository status. Do not rely solely on a file not appearing in the change list.

### 6.1. Checking whether a path is ignored

Use `git check-ignore -v` to see which files are ignored and which rule line matched:

```shell
git check-ignore -v terraform.tfstate
git check-ignore -v terraform.tfvars
git check-ignore -v .env
```

If the command prints no output, the path may not match an ignore rule or may already be tracked by Git. You can use `--no-index` to test patterns even if the file is already tracked:

```shell
git check-ignore --no-index -v path/to/file
```

Check sample files and the provider lock file:

```shell
git check-ignore -v terraform.tfvars.example
git status --short
```

Safe template files and `.terraform.lock.hcl` should normally not be ignored. If a file that should be committed is ignored, inspect the matching rule, pattern order, and `!` exceptions.

### 6.2. Inspecting files staged for commit

Before committing, inspect the list of changes:

```shell
git status --short
git diff --cached --name-only
git diff --cached
```

The first command shows changes in the working tree and index. The second lists filenames added to staging. The third displays the staged diff for review.

Manually verify that:

- State, state backups, and plan files are not in the commit list.
- Variable files with real values, `.env` files, and credentials are not in the list.
- Private keys, certificate bundles, and logs containing secrets are not staged.
- Terraform configurations, documentation, safe template files, and `.terraform.lock.hcl` are retained as needed.
- The diff contains no tokens, passwords, private endpoints, or user data.

You can enable secret scanning in the repository or pipeline to catch common credential patterns. Scanning tools support review, but they do not replace proper access design and secret management.

## 7. Responding when sensitive files have already been committed to Git

If a sensitive file was already committed, adding a rule to `.gitignore` only prevents untracked files in the future. Git still keeps the committed copy in the index and history.

For a tracked file where you want to preserve the local copy, you can stop tracking it with:

```shell
git rm --cached -- path/to/secret-file
git commit -m "Stop tracking local secret file"
```

The `git rm --cached` command removes the file from the index while keeping the working copy on disk. Next, ensure the appropriate ignore rule is in `.gitignore`. Use this approach only when the file no longer needs to be tracked and a safe mechanism is in place to supply the data.

If real credentials appeared in a commit or were shared externally:

1. Revoke or rotate the credentials immediately. Treat exposed credentials as compromised even if a later commit deleted the file.
2. Check logs, CI artifacts, clones, forks, and backups that may still hold that value.
3. If data must be purged from history, follow a team-approved Git history-rewriting procedure and coordinate with everyone using the repository. This changes commit hashes and can affect branches, forks, or clones.
4. Re-check the repository after remediation and confirm the old credentials are no longer accepted.
5. Conduct a root-cause review to add appropriate ignore rules, secret scanning, review checks, or pipeline controls.

Deleting a file in a new commit does not remove its contents from earlier commits. Rewriting history also does not replace revoking credentials: old copies may still exist on other machines or in storage systems.

## 8. Checklist before pushing Terraform changes to the code repository

- [ ] `.gitignore` includes a rule to ignore the `.terraform/` directory.
- [ ] Local state and state backups are ignored.
- [ ] Saved plan files and exported plans containing sensitive data are ignored.
- [ ] Environment variable files and `.env` files with real values are not committed.
- [ ] Credential files, private keys, and certificate bundles are stored outside the repository.
- [ ] Sample files contain only dummy values and can be committed to document configuration.
- [ ] `.terraform.lock.hcl` is retained and reviewed as part of dependencies.
- [ ] Local override files and personal CLI configs are handled according to project conventions.
- [ ] `git check-ignore -v` confirms key patterns work as expected.
- [ ] `git status` and the staged diff were inspected before committing.
- [ ] No tokens, passwords, or sensitive data appear in code, documentation, logs, or artifacts.
- [ ] Secrets are supplied via a secret manager, environment variables, or appropriate identity mechanisms.
- [ ] If credentials were exposed, old credentials were revoked or rotated and history was handled per team procedure.

## References

- [Git documentation: gitignore](https://git-scm.com/docs/gitignore)
- [Git documentation: git check-ignore](https://git-scm.com/docs/git-check-ignore)
- [Terraform documentation: Sensitive data in state](https://developer.hashicorp.com/terraform/language/state/sensitive-data)
- [Terraform CLI documentation: plan](https://developer.hashicorp.com/terraform/cli/commands/plan)
- [Terraform documentation: Input variables](https://developer.hashicorp.com/terraform/language/values/variables)
