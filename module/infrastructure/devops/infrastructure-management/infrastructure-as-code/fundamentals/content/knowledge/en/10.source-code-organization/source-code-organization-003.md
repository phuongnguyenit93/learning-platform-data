# Which Files Belong in Git and Which Must Be Excluded from Version Control

An Infrastructure as Code (IaC) repository needs to store enough information for the team to understand, review, test, and reproduce infrastructure. However, during workflows, IaC tools also generate many local files such as state, plans, caches, logs, and files containing credentials. Committing all of these files can expose secrets, store inappropriate environment state, or make the repository hard to maintain.

The organizational principle is to put intentional inputs that describe and test infrastructure into Git; exclude secrets, operational state, temporary files, and regenerable artifacts from Git. Classify files by their content and purpose rather than relying solely on file extensions.

## 1. The Role of Git in an IaC Project

Git stores the change history of infrastructure code. Each commit can show who changed a configuration, what changes were introduced, why the change was made, and how it was reviewed.

In an IaC project, a repository typically contains:

- Resource and module declaration code.
- Non-sensitive input files, such as default values or sample configurations.
- Dependency and tool lock files needed to reproduce the working environment.
- Templates, policies, check scripts, and CI/CD pipelines.
- Documentation on initialization, testing, deployment, and recovery.
- Tests, fixtures, and sanitized sample data.

The repository should not become the place to store the actual live state of infrastructure or credentials used to access the cloud. That data needs its own storage, access control, encryption, and lifecycle mechanisms.

A quick classification:

| File Group | Typical Decision | Reason |
|---|---|---|
| IaC code such as `.tf`, modules, YAML/JSON templates | Put in Git | Source describing infrastructure that needs review |
| Dependency lock files | Put in Git | Helps reproduce provider or package versions |
| Sample variable files without secrets | Put in Git | Shows required inputs and expected formats |
| Environment variable files with sensitive data | Exclude from Git | May contain passwords, tokens, sensitive IDs, or internal data |
| State and state backups | Exclude from Git | Reflects operational state, may contain secrets |
| Generated plans | Exclude from Git | Deployment artifact, may contain sensitive data and is tied to a specific state |
| Credentials, private keys, secrets | Exclude from Git | Information granting access to systems |
| Caches, plugins, binaries, temporary build files | Exclude from Git | Can be regenerated from code and locked dependencies |
| Logs and crash dumps | Usually exclude from Git | May contain sensitive information or environment data |

## 2. Files That Should Be Put in Git

### 2.1. Infrastructure Declaration Code

Files describing resources are the core of the repository. For Terraform or OpenTofu, these are usually `.tf` files; for Pulumi, program code and project configuration; for CloudFormation, YAML or JSON templates.

Simple example structure:

```text
infrastructure/
├── modules/
│   ├── network/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   └── application/
│       ├── main.tf
│       ├── variables.tf
│       └── outputs.tf
├── environments/
│   ├── dev/
│   │   └── main.tf
│   ├── staging/
│   │   └── main.tf
│   └── production/
│       └── main.tf
├── policies/
├── tests/
├── scripts/
├── .gitignore
└── README.md
```

This is a reference organization. Teams can choose a different structure depending on scale, but must ensure modules, environments, and entry points are clearly identifiable.

IaC code should be reviewed like application code: understandable resource names, modules with clear input/output interfaces, no hardcoded credentials, and no environment-specific values that could be safely passed via variables or a secret manager.

### 2.2. Dependency Lock Files

Lock files keep dependency selections consistent between developer machines and CI/CD runners.

With Terraform, `.terraform.lock.hcl` records selected provider versions and checksum information to verify provider packages. This file should usually be committed. It ensures subsequent initializations use the exact provider versions accepted by the team, rather than automatically picking newer versions within configuration constraints.

With OpenTofu, manage the corresponding lock file according to the project workflow and tool version in use. Do not delete or ignore the lock file just to avoid merge conflicts; resolve conflicts and review provider version changes.

With Pulumi, commit the manifest and lock files of the package manager the project uses, such as `package.json` with `package-lock.json`, `pnpm-lock.yaml`, or `requirements.txt` and the corresponding Python lock file. Lock files must match how the project installs dependencies and runs CI.

With CloudFormation, templates, nested templates, and non-sensitive policy or parameter files are inputs that need version control. If additional build or packaging tools are used, commit the source code and configuration to regenerate artifacts, and separately define which artifacts need to be stored in a registry or release system.

### 2.3. Sample Configuration Files and Documentation

Sample files show deployers which values must be supplied without revealing real values. Example:

```hcl
# staging.example.tfvars
aws_region    = "ap-southeast-1"
environment   = "staging"
instance_size = "t3.small"
```

This file can be committed if it contains only safe sample data. Teams can supply the actual `staging.tfvars` from the pipeline's configuration management system or a controlled storage location.

The README should describe:

- CLI versions and environment requirements.
- How to install dependencies and initialize the backend.
- Required input variables and how to supply them.
- Commands for format, validate, test, plan, or preview.
- Review, approval, and deployment workflows.
- How to handle state, drift, and incidents.
- Which files are allowed to be committed and which must stay outside the repository.

Documentation should instruct how to fetch secrets from a secret manager or CI provisioning mechanism, without including sample secret values that could be mistaken for real credentials.

## 3. Files That Must Be Excluded from Git

### 3.1. State and State Copies

Terraform or OpenTofu state maps resource addresses in code to actual resources. State can contain sensitive attributes, output data, and internal infrastructure information. For collaborative teams, state should be stored in a remote backend with proper access control, encryption, locking, and backups.

Do not commit files such as:

- `terraform.tfstate`
- `terraform.tfstate.backup`
- Per-workspace state files.
- State copies created during backup or incident handling.
- Exported state from other tools if it contains internal or sensitive information.

Do not assume that marking an output or variable as `sensitive` removes the data from state. This flag primarily controls how values are displayed in certain outputs; the data can still be stored in state or appear in other artifacts.

If state needs to be shared for investigation, use an approved backend or storage with restricted access, retention periods, and encryption mechanisms. Do not attach state to pull requests or public issues.

### 3.2. Plans and Deployment Artifacts

Terraform can create a saved plan with `terraform plan -out=tfplan`. A plan saves expected changes at a point in time and may contain sensitive values. It is also tied to specific configuration, state, and inputs; if these factors change, an old plan may no longer be valid.

Therefore, do not commit plan files such as `tfplan`, `*.tfplan`, or `plan.out`. In CI/CD, if a plan needs to be passed between a review job and an apply job, store the artifact in the CI system with access control, expiration time, and a link to the corresponding commit.

Build packages, binaries, bundles, and cache directories also generally do not need to be in Git if they can be regenerated from code and lock files. For example, do not commit Pulumi local build directories, installed package directories, or downloaded plugins.

### 3.3. Secrets and Credentials

Do not commit:

- Access keys, secret keys, and tokens.
- Passwords, client secrets, and connection strings containing credentials.
- Private keys, certificate private keys, and PEM/PFX files containing private keys.
- `.env` files containing real values.
- CLI configuration files storing login credentials.
- Secrets copied into variables, outputs, logs, or variable files.
- Plan, state, or crash dump files that may contain secret values.

Instead, use a secret manager, workload identity, OIDC, or short-lived credential issuance from the CI/CD platform. Grant least privilege per environment and do not use the same credentials across dev, staging, and production when they can be separated.

If a secret has been committed, deleting the file in a new commit is not enough: the value may still remain in Git history, forks, caches, or clones. Immediately revoke or rotate the secret, assess the exposure scope, and handle repository history according to the organization's incident response procedure.

## 4. Classifying Terraform and OpenTofu Files

The following table summarizes common file types:

| File or Directory | Git? | Notes |
|---|---|---|
| `*.tf`, `*.tf.json` | Yes | Infrastructure configuration code |
| `*.tftest.hcl` | Yes | Configuration tests if used by the project |
| `*.example.tfvars`, `*.sample.tfvars` | Yes | Contains only safe sample values |
| `*.tfvars` containing real environment values | Depends on content; usually exclude if private data is present | Commit only if reviewed and free of secrets |
| `.terraform.lock.hcl` | Yes | Locks selected providers |
| `.terraform/` | No | Plugins, downloaded modules, and local working data |
| `*.tfstate`, `*.tfstate.*` | No | State and backups |
| `*.tfplan`, `tfplan`, `plan.out` | No | Generated plans |
| `crash.log`, `crash.*.log` | No | Crash logs that may contain sensitive data |
| `.terraformrc`, `credentials.tfrc.json` | No if containing personal config or credentials | Usually belongs to user machine config |
| `*.pem`, `*.key`, `.env` | No | Private keys and secrets |

The `.terraform.lock.hcl` file sits in the configuration root directory and should not be confused with the `.terraform/` directory. The lock file is tracked in Git; the working directory containing downloaded plugins and modules is not.

## 5. Example .gitignore for an IaC Repository

A basic `.gitignore` file can start like this:

```gitignore
# Terraform / OpenTofu local working directory
.terraform/

# Terraform / OpenTofu state and backups
*.tfstate
*.tfstate.*
*.tfstate.backup

# Saved plans
*.tfplan
tfplan
plan.out

# Crash logs
crash.log
crash.*.log

# Local variable files: keep only sanitized examples
*.tfvars
!*.example.tfvars
!*.sample.tfvars

# Local environment and credentials
.env
.env.*
!.env.example
*.pem
*.key
credentials.tfrc.json

# Local build and cache outputs
.pulumi/
node_modules/
.venv/
__pycache__/
dist/
build/
```

This is a starting point, not a complete policy for every project. Teams need to adjust it based on tools, package managers, and repository conventions.

Notes:

- Do not add `.terraform.lock.hcl` to the exclusion list.
- If the project needs to commit a non-sensitive `.tfvars` file, use an explicit exception and review its content before adding.
- Do not ignore all `Pulumi.*.yaml` files mechanically. Stack configuration may contain encrypted values; commit only when the team has verified the secrets provider and encryption key protection process. Do not commit passphrases or decryption keys.
- Not every `build/` or `dist/` directory can be excluded from Git in every repository; check their role in the release workflow.
- `.gitignore` only affects files not yet tracked by Git. If a secret file has already been committed, adding an ignore rule does not remove it from history.

## 6. How Should Pulumi and CloudFormation Files Be Handled?

### 6.1. Pulumi

A Pulumi repository should typically contain program code, `Pulumi.yaml`, package manifests and lock files, tests, documentation, and stack configurations needed by the team.

`Pulumi.<stack>.yaml` files can hold stack configuration. If secret values are encrypted using an organization-approved secrets provider and decryption keys are managed outside the repository, the encrypted config file can be committed per team policy. Check actual content before committing; not every value in a file is automatically safe just because the filename says Pulumi.

Pulumi state should be managed via a supported backend with access control. Do not commit state exports, local working files, caches, credentials, or unencrypted secrets.

### 6.2. AWS CloudFormation

With CloudFormation, YAML/JSON templates, nested templates, policies, deployment scripts, and non-sensitive parameter files are inputs that should be version-controlled.

Do not put secret values in parameter files, AWS credential files, private keys, deployment logs, or temporary artifacts that may contain internal data into Git. For sensitive information, use dynamic references to AWS Secrets Manager or Systems Manager Parameter Store as supported by the service, or supply values through secure pipeline mechanisms.

If using AWS SAM or packaging tools, commit templates and source code; local build directories, caches, and temporary packages should be rebuilt in CI or stored in an appropriate artifact repository.

## 7. Pre-Commit and CI/CD Checks

Git rules need to be backed by automated checks. A workflow can perform:

1. Check repository status and identify new, modified, and deleted files.
2. Inspect the list of staged files before committing.
3. Run secret scanning to find tokens, private keys, passwords, and credential strings.
4. Run formatting, validation, linting, and policy checks for IaC code.
5. Verify dependency lock files were updated intentionally.
6. Generate plans or previews in CI with appropriate permissions; store artifacts in a protected location.
7. Review change contents and approve before applying.

You can quickly inspect files staged for Git with:

```bash
git status --short
git diff --cached --name-only
git diff --cached
```

To screen staged filenames that look related to state, plans, or credentials:

```bash
git diff --cached --name-only | grep -Ei '(^|/)(\.env|credentials)|\.tfstate|\.tfplan|\.pem$|\.key$'
```

This command only looks for filenames matching some common patterns; having no results does not prove the staged changes are safe. A file with an ordinary name can still contain secrets, and secrets can appear in source code, documentation, JSON, YAML, or logs. Therefore, content-based secret scanning and actual review are required.

Before putting a file into Git, the commit author should ask:

- Is this file a source input that needs review and reproduction?
- Can this file be regenerated from code or locked dependencies?
- Does this file contain credentials, customer data, or sensitive infrastructure attributes?
- Does this file depend on a specific environment or deployment run?
- Should this file be stored in an artifact registry or secret manager instead of Git?

## 8. If a Disallowed File Was Accidentally Committed

If state, plans, credentials, or secrets have been committed, respond according to sensitivity:

1. **Stop propagation:** restrict access to the repository and related artifacts if necessary.
2. **Revoke or rotate secrets:** invalidate exposed access keys, tokens, passwords, or certificates. Perform this step even if the file has already been deleted from the current branch.
3. **Assess impact:** identify commits, branches, tags, forks, clones, caches, and logs that may contain the data.
4. **Clean history when appropriate:** coordinate with repository administrators to rewrite history and notify users to update clones. This requires planning as it affects commit hashes and active branches.
5. **Restore workflow:** move state data into an appropriate backend, move secrets to a secret manager, update `.gitignore`, and add secret scanning.
6. **Verify:** check the repository, history, artifacts, and pipelines to ensure data is no longer leaking through identified paths.

Deleting the file in a new commit should not be considered a complete fix. Git preserves history; an exposed secret must be considered compromised until it is revoked or replaced.

## 9. Safe Workflow Example

Suppose a pull request adds a new network module for the staging environment. The developer updates `main.tf`, `variables.tf`, adds tests, and updates `.terraform.lock.hcl`. These changes are committed because they describe source configuration and selected dependencies.

The developer uses `staging.example.tfvars` to illustrate non-sensitive inputs. Real values are supplied from the pipeline or secret manager. Local `staging.tfvars`, state, plans, the `.terraform/` directory, and logs are excluded from the commit.

When the pull request is opened, CI checks formatting, validation, secret scanning, and policies. The pipeline generates a plan using staging credentials, saves the plan in a protected artifact, and displays changes to reviewers. After approval, the deployment job applies the appropriate plan. Results, commit, and approver are recorded for traceability.

If a pull request accidentally adds a file containing an access key, secret scanning must fail CI. If the key was already committed, the team must revoke the key and clean history per the response procedure, even if the file was subsequently deleted.

## Conclusion

An IaC repository should store configuration code, modules, templates, tests, documentation, safe sample configurations, and lock files so teams can review and reproduce environments consistently. State, plans, credentials, secrets, caches, logs, and temporary artifacts must be managed in appropriate places and excluded from Git. A properly designed `.gitignore`, combined with secret scanning, staged content checks, CI/CD, and change reviews, will keep the repository's history useful without turning Git into a storage place for operational data or secrets.
