# Separating Configuration Code from Secrets, State Files, and Generated Data

Infrastructure as Code (IaC) turns infrastructure configuration into code that can be version-controlled, reviewed, and reused. However, an IaC working directory typically contains many types of data with different purposes and sensitivity levels: source code describing desired state, credentials, state reflecting managed resources, plan files, provider caches, logs, and data generated during runs.

If everything is placed in the same source repository, the team risks accidentally exposing secrets, overwriting state, committing temporary data, or bloating the repository. By separating them along clear boundaries, the team can still reproduce deployment workflows without storing all operational data in Git.

The organizational principle is to keep code and non-sensitive configuration in version control; put secrets into a secret management system; store state in an access-controlled backend; and manage plan files, logs, and generated data under their own lifecycles. Each data type needs an appropriate owner, access permissions, retention period, and recovery method.

## 1. Distinguishing Data Types in an IaC Project

Before designing a directory structure, it is necessary to know what each data type is used for.

| Data Type | Example | Role | Appropriate Storage |
|---|---|---|---|
| IaC source code | `.tf`, `.tf.json`, modules, templates | Describes resources and desired state | Git repository |
| Non-sensitive configuration | Environment name, region, CIDR, instance size | Provides reviewable deployment values | Git or managed configuration store |
| Secrets and credentials | Passwords, tokens, private keys, access keys | Authentication and service access | Secret manager or CI/CD secret store |
| State | `terraform.tfstate`, remote state | Maps resource addresses to real resources | Protected state backend |
| Plan files | `*.tfplan` | Records calculated changes for review/apply | Artifact store with restricted permissions and TTL |
| Caches and downloaded dependencies | `.terraform/`, downloaded plugins | Supports initialization and execution | Runner cache or working directory |
| Generated data | Rendered config, manifests, temporary files | Output of generators or pipelines | Separate build/artifact directory |
| Logs and reports | CLI logs, policy checks, test results | Diagnostics, auditing, and traceability | Controlled log/artifact system |

The key point is that not every configuration file is a secret. A `prod.tfvars` file containing only region, instance size, and replica count can be managed in Git if organizational policy permits. Files with passwords, tokens, or sensitive data must be kept out of the repository. Conversely, state can contain sensitive data even when most of the source configuration contains no secrets.

## 2. Organizing Directory Structure

A clear structure helps developers recognize which code is reviewed, which data is generated, and which components are stored in other systems. Example:

```text
infrastructure/
  modules/
    network/
    application/
    database/
  environments/
    dev/
      main.tf
      variables.tf
      outputs.tf
      dev.tfvars
    staging/
      main.tf
      variables.tf
      outputs.tf
      staging.tfvars
    production/
      main.tf
      variables.tf
      outputs.tf
      production.tfvars
  scripts/
    validate.sh
  policies/
  docs/
  .gitignore
  .terraform.lock.hcl
```

In this example:

- `modules/` contains IaC components with clear input/output interfaces.
- `environments/` contains root configurations or non-sensitive value sets for each environment.
- `scripts/` contains version-controlled validation or orchestration utilities.
- `policies/` contains configuration check policies if the team uses policy as code.
- `docs/` contains deployment guides, conventions, and operational documentation.
- `.terraform.lock.hcl` records Terraform's provider version selection and usually needs to be committed so initializations use controlled versions.

This exact structure does not need to be applied identically to every project. Each environment can be organized as a separate root module, or a single root module with variable files can be used. What matters is that operators know which directory is the working directory, which state is used, and which environment a command targets.

Do not store state, credentials, caches, or plan files in committed source directories. If tools generate `generated/` or `build/` directories, clearly determine whether they are reproducible outputs or data that must be stored as artifacts.

## 3. Keeping Secrets Out of Source Code

Secrets include data that grants system access or can cause harm if disclosed: database passwords, API tokens, access keys, private keys, private certificates, and service credentials.

Do not write secrets directly into:

- Committed `.tf` files or modules.
- `.tfvars` or `.auto.tfvars` files containing secret values.
- JSON/YAML files created by generators and saved in the repository.
- Shell commands, command-line arguments, or pull request descriptions.
- Logs, outputs, screenshots, and pipeline reports.

Fetch secrets from the platform's secret manager, the organization's secret management service, or CI/CD's built-in secret store. Runners can receive secrets at execution time via protected mechanisms and supply them to providers or tools appropriately.

Example Terraform declaration of a sensitive variable:

```hcl
variable "database_password" {
  description = "Database connection password"
  type        = string
  sensitive   = true
}
```

The variable can be supplied via the `TF_VAR_database_password` environment variable set by the CI/CD system from the secret store. The command example below only illustrates how Terraform receives environment variables; do not write secret values directly into commands:

```bash
terraform plan
```

`sensitive = true` masks values in certain Terraform outputs, but it does not automatically guarantee secrets will not appear in state, plan files, debug logs, or data stored by providers. Therefore, protect all places that may hold values after tool processing.

Prefer short-lived identities, workload identities, or roles attached to runners instead of long-lived access keys. Grant least privilege, limit who can read secrets, and rotate credentials upon personnel changes or suspected leaks.

## 4. Separating State from the Repository

Terraform state maps resource addresses in configuration to actual objects on the platform. State can contain IDs, attributes returned by providers, and sensitive data. Therefore, do not commit `terraform.tfstate`, `terraform.tfstate.backup`, or state copies into Git.

In a team setting, use a remote backend with appropriate capabilities:

- Encryption in transit and at rest.
- Authentication and authorization by team or workload identity.
- State locking to prevent concurrent writes by multiple processes.
- Backups or versioning to support recovery.
- Access and change logs for auditing.
- State separation by environment or resource ownership boundaries.

Example Terraform backend declaration using remote storage:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-iac-state"
    key          = "production/application/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

This is an S3 backend configuration example; the bucket, access permissions, encryption, versioning, and authentication mechanisms must be set up appropriately before use. Backends and locking capabilities depend on the specific Terraform version and backend. With other backends, configuration and locking mechanisms may differ.

Do not let production and dev states share a single key or an overly broad permission scope. Separating state by environment and lifecycle scope limits the impact of a single run. State read permissions must also be protected because state can contain sensitive data.

## 5. Plan Files and Generated Data

Terraform can write a plan to a file using `terraform plan -out=change.tfplan`. This file is useful when you want to apply the exact plan that was reviewed:

```bash
terraform plan -out=change.tfplan
terraform show change.tfplan
terraform apply change.tfplan
```

However, plan files can contain sensitive data and infrastructure details. Do not commit them to Git or send them over unprotected chat channels. If a pipeline needs to pass a plan between jobs, use an artifact store with restricted permissions, encryption, and a short retention period; only authorized jobs should be able to download and apply it.

Other generated data also needs classification:

- **Provider/module caches:** can be regenerated via `terraform init`; `.terraform/` usually does not need to be committed.
- **Rendered configuration:** if generated from templates, decide whether it is a deployment artifact or can be regenerated from source code and inputs.
- **Logs:** useful for investigation, but secrets must be masked, read permissions restricted, and retention periods set.
- **Test outputs and policy reports:** can be stored as pipeline artifacts for reviewers to inspect.
- **Temporary files and local results:** must be cleaned up according to runner policies to avoid retaining unintended data.

A useful rule is to know which commit, which tool and version, and which parameter set generated an artifact, and who has permission to use it. If outputs cannot be reproduced from known inputs, consider storing artifacts with metadata and verification workflows.

## 6. Intentional `.gitignore` Configuration

`.gitignore` prevents accidentally adding local files or generated data to Git. For Terraform, rules such as these can be used:

```gitignore
# Terraform working directory and downloaded providers
.terraform/

# Local state and backups
*.tfstate
*.tfstate.*

# Saved plans
*.tfplan
*.plan

# Variable files that may contain secrets
*.secret.tfvars
*.secret.tfvars.json
secrets.auto.tfvars

# Local CLI overrides
override.tf
override.tf.json
*_override.tf
*_override.tf.json

# Local crash and debug output
crash.log
crash.*.log
*.log

# Generated or temporary output
generated/
build/
tmp/
```

The list above is a starting point and needs adjustment per project. Do not mechanically ignore all `.tfvars` files: files containing only non-sensitive configuration can be committed for review and environment reproduction. Clearly name files containing secrets and exclude them from Git.

In particular, do not ignore `.terraform.lock.hcl` in a typical Terraform project. The lock file records selected provider versions and checksums needed for consistent initializations. It is normally managed in Git. The `.terraform/` directory is downloaded working data that can be regenerated, so it is not committed.

`.gitignore` only prevents untracked files from being automatically added. If secrets or state were committed earlier, adding ignore rules does not remove them from Git history. Treat the incident as a data exposure: revoke or rotate secrets, assess access scope, clean history if needed, and check related clones, forks, or artifacts.

## 7. Managing Per-Environment Variable Files

Variable files separate deployment values from resource code. Non-sensitive per-environment values can be stored in Git:

```hcl
# production.tfvars: contains non-sensitive values only
environment    = "production"
region         = "ap-southeast-1"
instance_count = 3
instance_type  = "m6i.large"
```

Secrets such as database passwords or tokens should be fetched from a secret manager at runtime. Do not put them into `production.tfvars` just because that file is already designated for production.

In CI/CD, pipelines should explicitly select the value set corresponding to the environment and verify that required variables are present. Avoid letting runner environment variables or old auto-loaded files override values unintentionally. Record the configuration source and input version in deployment logs, without logging secret values.

## 8. Inspecting the Repository Before Committing

Before creating a pull request, the team should check both the content intended for commit and files that must stay out of the repository.

Basic workflow example:

```bash
terraform fmt -check
terraform validate
git status --short
git diff --cached --stat
git diff --cached
```

Git commands help inspect the file list and content about to be committed. Carefully inspect `.tfvars` files, generated JSON/YAML, logs, and temporary files. Secret scanning can be added to detect credentials accidentally appearing in diffs or history.

A suitable verification workflow can include:

1. Check IaC formatting and syntax.
2. Validate modules and providers.
3. Scan for secrets in code and staged changes.
4. Check `.gitignore` and the staged file list.
5. Generate plans in a CI environment with appropriate permissions.
6. Review plans and policies before applying.
7. Store logs and artifacts in systems with controlled access permissions.

Do not rely solely on `.gitignore` or individual engineers' vigilance. Secret scanning, automated pull request checks, and repository policies help detect mistakes earlier.

## 9. If a Secret Has Been Committed

When credentials are detected in a repository, assume the secret may have been copied, even if the commit was just created or the repository is private.

Response steps typically include:

1. Immediately revoke or rotate the credential at the system that issued it.
2. Check access logs and identify resources or accounts that may be affected.
3. Replace the credential in the secret manager and update pipelines.
4. Remove the value from current source code.
5. Evaluate cleaning Git history and repository copies per organizational procedures.
6. Check artifacts, logs, caches, forks, and clones that may still retain the old value.
7. Add secret scanning or review rules to prevent recurrence.

Simply deleting the line containing the secret in a new commit does not remove the old secret from history. History rewriting can affect commit hashes and cloned branches, so coordinate with repository governance processes. It does not replace revoking the credential.

## 10. Access Permissions and Data Lifecycle

Separating storage locations is not enough if access permissions remain too broad. Each data type needs corresponding permissions and retention periods:

| Data | Recommended Access Permissions | Lifecycle |
|---|---|---|
| Source code | Project members per repository permissions | Per code retention policy and review history |
| Non-sensitive configuration | Deployment team and reviewers | Kept alongside code versions or release configs |
| Secrets | Workload identities and authorized personnel | Rotated, revoked when no longer needed |
| State | Runners and operators with state management permissions | Backed up, versioned, and retained per recovery policy |
| Plan files | Review/apply jobs and authorized reviewers | Deleted or expired after a suitable short period |
| Logs and reports | Operations, security, or audit teams as needed | Per log policy and audit requirements |
| Caches and temporary files | Runners generating the data | Cleaned after job or per cache policy |

Separating permissions by environment is also crucial. A dev pipeline should not have permission to read production secrets or write production state. Deployment identities should be scoped by account, subscription, project, workspace, and operation type.

## 11. Example CI/CD Workflow with Clear Data Boundaries

Suppose a team deploys an application on AWS using Terraform. The repository contains modules, root modules per environment, non-sensitive variable files, policies, and pipelines. State resides in an encrypted and locked S3 backend; credentials are issued via a runner role; plan files are temporary artifacts with restricted access.

The workflow can look like this:

1. An engineer modifies `.tf` or non-sensitive `.tfvars` files and opens a pull request.
2. The pipeline runs formatter, validator, secret scanning, and diff checks.
3. The runner assumes a short-lived role, initializes providers, and connects to the state backend.
4. The pipeline generates a plan, saves a controlled artifact, and displays changes with sensitive data masked.
5. Reviewers confirm the right environment, resources, and impact.
6. After approval, the apply job retrieves the exact plan artifact and uses an authorized deployment identity.
7. State is updated in the backend; logs and check results are stored in the CI/CD system.
8. The runner cleans up the workspace and temporary files; artifacts expire per policy.

```mermaid
flowchart TD
    A[Git: IaC code and non-sensitive config] --> B[Pull request]
    B --> C[Format, validate, and secret scan]
    C --> D[Runner receives short-lived credentials]
    D --> E[Read/lock remote state]
    E --> F[Generate plan]
    F --> G[Store controlled plan artifact]
    G --> H[Review and approve]
    H --> I[Apply exact plan]
    I --> J[Update remote state]
    I --> K[Logs and reports]
    K --> L[Expire artifact, clean workspace]
```

This flow separates source code from data needing protection, while retaining enough information to trace the deployment. If a pipeline needs to use an artifact in another job, the artifact must be bound to the specific commit and run to avoid applying an outdated plan by mistake.

## 12. Key Takeaways

- Commit IaC code, modules, documentation, and non-sensitive configurations useful for review and reproduction.
- Keep passwords, tokens, private keys, and credentials out of the repository; fetch them from a secret manager or CI/CD secret mechanisms.
- Do not commit state, state backups, `.terraform/` caches, or plan files.
- Store remote state in a backend with appropriate encryption, access control, locking, and backups.
- Protect plan artifacts, logs, and generated data as they may contain sensitive information.
- Commit `.terraform.lock.hcl` to control provider versions; do not confuse it with the `.terraform/` cache directory.
- Use `.gitignore` intentionally and inspect staged diffs; ignoring does not delete already committed data.
- If a secret is exposed, revoke or rotate it first, then address history and related copies.
- Separate permissions per environment and clean up temporary data according to pipeline lifecycle.

A good IaC repository keeps only what is needed to review and reproduce source code. Secrets, state, and generated data remain necessary for operations, but must be stored where access permissions, protection, and lifecycle are appropriate. Clear boundaries reduce data exposure risk, prevent state conflicts, and make CI/CD workflows easier to govern.
