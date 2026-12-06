# Protecting `.tfvars` Files, Plan Artifacts, Caches, and the `.terraform` Directory

A Terraform project routinely creates many files beyond HCL code: local variable files, saved plans, backend initialization data, downloaded modules, and provider plugin caches. These files can contain sensitive values, environment routing details, backend metadata, or executable code fetched from a registry. If committed by mistake, uploaded to a public artifact store, or shared across environments via working directories, teams risk leaking secrets or expanding infrastructure access.

Within the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, protecting generated files and data is part of secure infrastructure management. This lesson covers `.tfvars`, saved plans and plan JSON, the `.terraform` directory, provider/module caches, `.gitignore`, lock files, and how to respond when sensitive data has entered Git or CI artifacts.

## Objectives

After this lesson, learners will be able to:

- Identify what data can appear in `.tfvars`, saved plans, plan JSON, and the `.terraform` directory.
- Distinguish configuration files to commit from local data that must be protected.
- Configure `.gitignore` appropriately for variable files, plans, and the Terraform working directory.
- Manage secrets via runtime provisioning mechanisms instead of writing them directly into the repository.
- Protect saved plans and artifacts in CI/CD through access control, encryption, and retention policies.
- Explain the role of `.terraform.lock.hcl` and why it should be committed.
- Isolate plugin caches, module caches, and `TF_DATA_DIR` across environments.
- Inspect repositories and pipelines to detect tracked or accidentally published sensitive files.
- Respond when a secret or plan artifact has been exposed.

## 1. Terraform Files That Require Protection

A Terraform working directory can contain several types of data with different purposes and sensitivity levels.

| File/Directory | Typical Contents | How to Manage |
| --- | --- | --- |
| `*.tf` | HCL configuration; may accidentally include sensitive values | Commit after review; never hardcode secrets. |
| `*.tfvars`, `*.tfvars.json` | Environment-specific variable values, potentially including passwords/tokens | Usually kept local or injected via secret manager; never commit if sensitive. |
| `*.tfplan`, `tfplan` | Saved plan containing configuration data, inputs, and expected results | Treat as sensitive data; store in a private artifact store with expiration. |
| `*.json` exported via `terraform show -json` | Machine-readable representation of plan/state; may include sensitive values | Do not publish publicly; generate only when needed and protect like plan artifacts. |
| `.terraform/` | Init metadata, backend metadata, downloaded modules, and providers | Do not commit; isolate per working directory. |
| Plugin cache | Downloaded provider binaries | Do not commit; protect write access and binary sources. |
| `.terraform.lock.hcl` | Selected provider versions and checksums | Commit for reproducible provider installation. |
| `crash.log` | Diagnostics when Terraform crashes; may contain inputs or internal paths | Do not commit; inspect before sharing. |

Not every Terraform-generated file carries the same sensitivity. Distinguish locally generated execution data from metadata that must be reviewed and stored alongside source code.

## 2. What Can a `.tfvars` File Contain?

A `.tfvars` file assigns values to input variables. Teams commonly use them to store per-environment settings such as regions, instance sizes, CIDRs, workspace names, account identifiers, and credentials.

Example:

```hcl
# production.tfvars — illustrative example, do not commit if containing secrets
region        = "ap-southeast-1"
instance_type = "t3.medium"
db_username   = "application"
db_password   = "REPLACE_WITH_SECRET"
```

`db_password` is sensitive data. If this file is committed, anyone with read access to the repository can access that value; Git history and clones may also retain the contents.

Passwords are not the only items needing protection. Variable files can contain:

- API tokens, client secrets, or private keys.
- Account names, subscriptions, projects, and internal endpoints.
- CIDRs, subnets, hostnames, or unpublished topology details.
- Bucket names, state keys, and backend configurations.
- Tenant information or identifiers that could aid an attacker mapping the environment.

Classify data before deciding which files may be committed. A `.tfvars` file containing only region and instance size may be managed as ordinary configuration if organizational policy allows; files containing secrets require stricter protection.

## 3. How Terraform Loads Variable Values

Terraform can accept variable values from several sources:

- `default` values inside `variable` blocks.
- `terraform.tfvars` or `terraform.tfvars.json`.
- Files ending in `.auto.tfvars` or `.auto.tfvars.json`.
- Files specified via `-var-file`.
- The `-var` flag on the command line.
- Environment variables prefixed with `TF_VAR_`.

Example specifying a variable file:

```bash
terraform plan -var-file="environments/staging.tfvars"
```

Example passing variables via environment:

```bash
$env:TF_VAR_db_password = "value-injected-by-secret-manager"
terraform plan
Remove-Item Env:TF_VAR_db_password
```

The PowerShell example above only illustrates how a runner receives a variable from a secret-injection step. Never put real values in scripts, command logs, or shell history. Environment variables must also be protected since processes with matching privileges or debug tools can inspect the runner's environment.

Do not pass secrets directly via `-var="db_password=..."` if commands can appear in process lists, audit logs, or shell history. Prefer CI runner secret injection or secret managers while restricting environment and log read access.

## 4. Marking `sensitive` Does Not Encrypt Variable Files

Declaring `sensitive = true` tells Terraform to mask values in certain display outputs, such as plan text and standard outputs.

```hcl
variable "db_password" {
  type      = string
  sensitive = true
}
```

This is a display-control label, not a data encryption mechanism. Values can still be saved in state or saved plans when needed by Terraform to execute and diff resources. Anyone with access to the artifact or state can extract the value appropriately.

Therefore:

- Do not treat `sensitive = true` as justification for committing `.tfvars` files containing passwords.
- Do not treat `sensitive` flags or terminal masking symbols as proof that data is encrypted.
- Do not share plan files merely because `terraform show` output masked certain fields.
- Control access to state, plans, and their copies.

## 5. Using Safe Example Files

You can store a template file to document required variables without storing real secrets.

Example `terraform.tfvars.example`:

```hcl
region        = "ap-southeast-1"
instance_type = "t3.small"
db_username   = "application"
# db_password is supplied via secret manager at runtime
```

Operators create separate local files or let pipelines supply variables at runtime. Example files should contain placeholders that cannot authenticate against real systems.

Do not copy a real production file to `.example` and change only a few values. Build the template from the required variable list and inspect every line before committing.

## 6. Configuring `.gitignore` for Terraform

`.gitignore` prevents Git from adding untracked local files. A common starter configuration:

```gitignore
# Local variable values; may contain secrets
*.tfvars
*.tfvars.json

# Terraform working directory and downloaded modules/providers
.terraform/

# Local state and backups
*.tfstate
*.tfstate.*

# Saved plans and exported plan JSON
*.tfplan
tfplan
*.plan
tfplan.json
*.tfplan.json

# Crash diagnostics
crash.log
crash.*.log
```

Depending on the project, you can add patterns for specific artifact filenames like `plan.out`, `plan.json`, or `production.tfvars`. Avoid broadly ignoring all `*.json` or `*.hcl` files, which can exclude configuration and test files that belong in Git.

Key principles:

- Ignore `.terraform/` in every module working directory.
- Ignore local variable files that could hold secrets.
- Ignore saved plans and JSON exported from plans.
- Do not ignore all `.tf` files.
- Do not ignore `.terraform.lock.hcl`; this file should be reviewed and committed.
- Keep secret-free template files, such as `terraform.tfvars.example`.

## 7. `.gitignore` Does Not Protect Already-Tracked Files

A `.gitignore` rule only stops Git from automatically adding untracked files. If `production.tfvars` was committed previously, adding `*.tfvars` to `.gitignore` does not remove it from the Git index or history.

Checking status:

```bash
git check-ignore -v production.tfvars
git ls-files -- production.tfvars
git status --short --ignored
```

- `git check-ignore -v` shows which rule ignores a file.
- `git ls-files` shows whether a file is already tracked by Git.
- `git status --ignored` helps inspect ignored files in the working tree.

If a file is already tracked, update the index per team review procedures—for example, untracking the file in the next commit while keeping the local copy. Removing a file from a new commit does not delete old copies from Git history or clones.

If a secret appeared in a commit or artifact accessible to unauthorized parties, treat that secret as exposed and follow the response steps below. Do not rely on file deletion or history rewriting to consider the old credential safe again.

## 8. Why Are Saved Plans Sensitive Data?

A saved plan is generated with `terraform plan -out=...` to store planning output for later review and apply.

```bash
terraform plan -out=deployment.tfplan
terraform show deployment.tfplan
terraform apply deployment.tfplan
```

A saved plan can contain:

- Configuration and input values used to generate the plan.
- Sensitive values Terraform needs to describe changes.
- State data and resource-related details.
- Backend configuration or metadata required for the apply.
- Expected resource values and known computed attributes.

A plan file is a binary artifact, but binary format must not be mistaken for encryption. Anyone possessing the file can use Terraform to inspect its contents; certain values can be read via `terraform show` or JSON export.

Therefore, saved plans need protection equivalent to sensitive configuration data and state. Never commit plan files, send them over public chat, or attach them to unrestricted issues.

## 9. Plan JSON Can Expose Sensitive Values

Terraform can convert a saved plan to JSON for pipeline analysis:

```bash
terraform show -json deployment.tfplan > deployment-plan.json
```

Plan JSON is useful for policy engines, dashboards, and automated checks. However, JSON can contain actual values of sensitive attributes alongside resource structures and environment details.

Apply these rules:

- Treat plan JSON as a sensitive artifact, even when plan text masked values.
- Do not print full JSON into build logs or pull request comments.
- Export JSON only when a validation step genuinely requires it.
- Delete temporary files after analysis finishes if storage is unnecessary.
- When storage is required, use a private artifact store with clear access controls and expiration.
- Never use public online tools to analyze plan JSON from real environments.

## 10. Using Saved Plans in CI/CD

Pipelines often create a plan in one job and apply the exact reviewed plan in a subsequent job. This is a sound workflow, provided the artifact between both jobs is protected.

Illustrative workflow:

```mermaid
flowchart TD
    A[Pull request or release] --> B[Inject variables securely]
    B --> C[terraform plan -out]
    C --> D[Private artifact store]
    D --> E[Review plan and approval]
    E --> F[Apply exact saved plan]
    F --> G[Expire artifact per retention policy]
```

Safeguards:

- Allow only authorized pipeline identities and reviewers to download the artifact.
- Enable encryption in transit and at rest in the artifact store.
- Set a short retention aligned with approval and deployment windows.
- Bind the artifact to the specific commit, workspace, environment, and run ID.
- Block fork pull requests or untrusted pipelines from downloading production artifacts.
- Never use public artifact stores or non-expiring share links.
- Delete artifacts once operational need ends per retention policy.
- Generate a fresh plan if the old plan no longer matches state or environment changes.

A saved plan can contain sensitive data and is tied to the state snapshot at creation time. Do not reuse a stale plan merely to save time after state or remote infrastructure has changed.

## 11. Protecting Artifacts in Pull Requests and Logs

Some pipelines post plans to pull requests so reviewers can inspect them easily. Distinguish a safe summary from the full plan artifact.

Appropriate practices:

- Post a summary filtered of sensitive fields to the pull request.
- Store the full plan file in a private artifact store.
- Do not automatically print plan JSON or environment variables into logs.
- Restrict who can view deployment job logs.
- Do not forward production logs into workspaces or tickets with broader access.
- Audit whether third-party actions/plugins have permission to read artifacts and environments.

If reviewers need detailed inspection, grant time-limited artifact download permissions and log access per organizational procedure.

## 12. What Does the `.terraform` Directory Contain?

`terraform init` creates `.terraform/` in the working directory by default. This directory stores initialization and operational data for Terraform, such as:

- Backend metadata and selected initialization configuration.
- Downloaded module sources.
- Provider plugins installed in the working directory.
- Metadata related to dependencies and the init process.

Some backend configuration may be stored in Terraform's local metadata. If credentials are passed directly in the backend block or `-backend-config`, sensitive data may appear inside `.terraform` and saved plans.

Therefore:

- Never commit `.terraform/`.
- Do not share this directory via chat, tickets, or public artifacts.
- Never place backend passwords, access keys, or tokens directly in HCL.
- Use environment/credential chains or short-lived authentication to supply credentials during init.
- Isolate working directories across production, staging, and development.

## 13. `TF_DATA_DIR` and Working Data Location

By default Terraform uses `.terraform/` inside the working directory. The `TF_DATA_DIR` variable can relocate this working data directory.

Example:

```bash
export TF_DATA_DIR="/secure-runner-data/terraform/prod-network"
terraform init
terraform plan
```

In PowerShell:

```powershell
$env:TF_DATA_DIR = "D:\secure-runner-data\terraform\prod-network"
terraform init
terraform plan
Remove-Item Env:TF_DATA_DIR
```

When using `TF_DATA_DIR`:

- Choose a dedicated directory per working directory and environment.
- Ensure filesystem permissions grant access only to the required runner or user.
- Do not place this directory in publicly synced regions or broadly shared folders.
- Keep the same `TF_DATA_DIR` value across all commands in a workflow.
- When changing the data location, re-run init properly and confirm backend/workspace before planning.

Changing `TF_DATA_DIR` does not automatically secure the data. The new directory itself still requires proper access permissions, encryption, and cleanup policies.

## 14. Provider Plugin Cache and Module Cache

Terraform downloads provider plugins and module sources during init. Provider plugins are executable programs permitted to interact with cloud APIs using the runner's credentials. Module sources can contain HCL and logic executed indirectly through Terraform/providers.

A plugin cache can be configured via CLI configuration or the `TF_PLUGIN_CACHE_DIR` environment variable depending on the runtime environment.

CLI configuration example:

```hcl
plugin_cache_dir = "$HOME/.terraform.d/plugin-cache"
```

Caching reduces download overhead and speeds up init, but requires protection:

- Never allow untrusted jobs or users to write to a cache used by production pipelines.
- Do not share writable caches across untrusted tenants or repositories.
- Use explicit provider sources and organization-approved registries.
- Review checksums in `.terraform.lock.hcl`.
- Never replace provider source verification with mere reliance on a cache.
- Purge corrupted or unknown-origin caches per runner administration procedures.

Module caches typically reside under `.terraform/modules` in the working directory. Do not edit module cache contents directly because Terraform may redownload or overwrite them on the next init. Modify module sources in the repository or use explicitly versioned registry modules.

## 15. Distinguishing `.terraform` and `.terraform.lock.hcl`

These two names are easily confused but serve different purposes.

| Component | Contents | Commit? |
| --- | --- | --- |
| `.terraform/` | Local working data, downloaded modules and providers, backend init metadata | No |
| `.terraform.lock.hcl` | Approved provider version selections and checksums | Yes, usually committed with configuration |

The lock file ensures repeated `terraform init` runs pick the same provider versions and verify packages against recorded checksums. It supports reproducibility and dependency change control.

The lock file is not a secret store and does not replace module version management. Provider dependency selections are recorded in the lock file; module sources need explicit versions or revisions in module source configurations and separate governance.

Do not add `.terraform.lock.hcl` to `.gitignore` alongside `.terraform/`. If the lock file is omitted from the repository, different machines or pipelines may resolve different provider versions depending on constraints and init timing.

## 16. Complete `.gitignore` Example for a Project

A project can start with:

```gitignore
# Terraform local working data
.terraform/

# Local variable files
*.tfvars
*.tfvars.json

# State and local state backups
*.tfstate
*.tfstate.*

# Saved plans and plan exports
*.tfplan
tfplan
*.plan
tfplan.json
*.tfplan.json

# Crash logs
crash.log
crash.*.log
```

The following files are normally committed after review:

```text
main.tf
variables.tf
outputs.tf
providers.tf
versions.tf
terraform.tfvars.example
.terraform.lock.hcl
```

Depending on the project, patterns for specific artifact names may be needed. Check with `git check-ignore -v` and `git status` to ensure ignore rules do not inadvertently block configuration files that need tracking.

## 17. Never Let Secrets Enter Git History

If a `.tfvars` file containing a secret is committed, deleting the file in a new commit only fixes the current branch state. The secret can still exist in:

- Git history and tags.
- Forks, mirrors, local clones, and bundles.
- Pull request diffs, code review caches, and notifications.
- CI workspaces, build logs, and artifacts.
- Repository backups or other storage systems.

When a committed secret is discovered:

1. Identify the credential type, environment, permission scope, and potential exposure window.
2. Immediately revoke or rotate the credential per incident response procedures.
3. Inspect audit logs for anomalous usage.
4. Restrict access to artifacts, logs, and repositories containing the secret.
5. Handle Git history per organizational procedure if necessary, without delaying rotation to wait for history rewriting.
6. Delete artifacts and retrievable copies per retention policy.
7. Replace the secret with runtime injection or a secret manager.
8. Add secret scanning and `.gitignore` checks to the pipeline.

Rewriting history cannot guarantee deletion from all clones or external copies. Old credentials must be treated as untrusted after exposure.

## 18. CI Runner Access and Cleanup

Runners can retain the working directory, `.terraform/`, tfvars, saved plans, and logs after a job completes. If a runner is reused across multiple jobs or repositories, data can cross trust boundaries.

Controls:

- Prefer ephemeral runners for jobs handling production secrets.
- On persistent runners, use isolated workspaces and clean up after jobs.
- Restrict filesystem permissions for the user running Terraform.
- Never mount production credential directories or caches into jobs from untrusted forks.
- Never allow untrusted pipelines to read environment variables of production pipelines.
- Delete tfvars, plans, JSON exports, and temporary log files upon completion.
- Control shared caches via write permissions, job origins, and checksums.
- Set retention for artifacts and logs according to sensitivity.

Cleanup must target only the current job's directory. Avoid broad deletion commands on shared runners where they could affect other jobs' data.

## 19. Checks Before Committing or Publishing Artifacts

Pull request checklist:

- No literal secrets in `.tf`, `.tfvars.example`, scripts, or test fixtures.
- Local `.tfvars` and `.tfvars.json` files ignored with accurate scope.
- `.terraform/` absent from staged files.
- Saved plans and plan JSON not committed.
- `.terraform.lock.hcl` preserved and reviewed when providers change.
- No crash logs or debug artifacts containing sensitive inputs.
- Module/provider sources come from clear, approved origins.
- Pipeline does not print entire environments or plan JSON to logs.

Artifact checklist:

- Artifacts stored in a private location.
- Download permissions limited to authorized people and jobs.
- Artifacts encrypted in transit and at rest.
- Commit SHA, run ID, workspace, and environment attached to artifacts.
- Explicit expiration and cleanup configured.
- Artifact links never shared outside review scope.
- Fresh plan generated if state or environment changed.

## 20. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `.tfvars` still shows in `git status` | Incorrect ignore pattern or file is already tracked | Use `git check-ignore -v` and `git ls-files`; update the index per procedure. |
| `.terraform/` appears in a commit | Missing ignore rule or force-add | Add `.terraform/`, untrack committed files, and review staged files. |
| Secret masked in terminal but present in plan | `sensitive = true` only controls display | Protect saved plans and state as sensitive data. |
| Plan JSON contains passwords | `terraform show -json` outputs data needed for automation | Never log or publish JSON; restrict access and retention. |
| Next runner job sees files from previous job | Workspace or runner reused without cleanup | Use ephemeral runners or isolated workspaces with scoped cleanup. |
| Provider cache altered unexpectedly | Cache write permissions too broad or untrusted package source | Isolate cache, use trusted registries, and verify lock file checksums. |
| `terraform init` redownloads modules/providers | `.terraform/` was cleaned up or new working directory used | Run init properly; lock file preserves provider selections. |
| Pipeline uses different provider version than local | Lock file not committed or altered | Commit `.terraform.lock.hcl`, review updates, and run init appropriately. |
| Secret remains after deleting file from branch | Secret persists in Git history or artifacts | Rotate/revoke, audit, recall artifacts, and handle history. |
| Saved plan fails to apply in later job | Artifact from wrong run/workspace, state changed, or context differs | Attach metadata, preserve exact artifact, and regenerate plan when context changes. |

## 21. Secure File and Artifact Management Workflow

A workflow can proceed in this order:

1. Write HCL free of literal credentials.
2. Commit `.terraform.lock.hcl` and reviewed configuration files.
3. Put `.tfvars`, local state, plans, and `.terraform/` on appropriate ignore lists.
4. Inject secrets into the runner via secret manager or short-lived identity.
5. Initialize Terraform in a job-isolated working directory.
6. Create a saved plan and store it in a private artifact store.
7. Display only a data-filtered summary to reviewers.
8. Apply the exact saved plan after approval within the same valid context.
9. Revoke runtime secrets and clean up temporary files per policy.
10. Verify log/artifact retention and record the deployment result.

```mermaid
flowchart TD
    A[Reviewed HCL and lock file] --> B[Private CI runner]
    B --> C[Inject short-lived credentials]
    C --> D[Init in isolated working directory]
    D --> E[Create saved plan]
    E --> F[Private encrypted artifact store]
    F --> G[Review summary and approve]
    G --> H[Apply approved plan]
    H --> I[Cleanup local files and expire artifact]
```

## 22. Hands-On Exercise

Create a small Terraform repository and practice separating committed configuration files from protected local data. Do not use real secrets.

Example structure:

```text
terraform-lab/
├── .gitignore
├── .terraform.lock.hcl
├── main.tf
├── variables.tf
├── terraform.tfvars.example
└── tests/
```

Contents of `variables.tf`:

```hcl
variable "environment" {
  type = string
}

variable "db_password" {
  type      = string
  sensitive = true
}
```

Contents of `terraform.tfvars.example`:

```hcl
environment = "development"
# db_password is supplied from secret manager at runtime
```

Steps:

1. Create `.gitignore` following the lesson example.
2. Create a `development.tfvars` file containing dummy values—never use real credentials.
3. Use `git check-ignore -v development.tfvars` to verify the ignore rule.
4. Use `git status --short --ignored` to inspect which files are ignored.
5. Initialize Terraform in the lab working directory and observe `.terraform/` being created.
6. Check that `.terraform.lock.hcl` is created or updated; keep this file in the list to commit.
7. Generate a saved plan with `terraform plan -out=lab.tfplan` in an appropriate lab configuration.
8. Use `terraform show lab.tfplan` to observe the artifact and discuss why it requires protection.
9. If exporting JSON, save to a local temporary file and never commit or print it to logs.
10. Delete the plan and dummy variable file when done; verify staged files contain no local data.

You can complete this exercise via static analysis if no Terraform runtime is available. Never use production accounts or real secrets in the lab.

## Self-Check

- Why can `.tfvars` files contain sensitive data?
- What does `sensitive = true` protect, and what does it not protect?
- Why must saved plans and JSON exports be protected as sensitive data?
- What effect does `.gitignore` have on files already tracked by Git?
- Why should `.terraform.lock.hcl` be committed while `.terraform/` is ignored?
- What metadata can `.terraform/` store?
- What does `TF_DATA_DIR` change, and how should the new directory be protected?
- What risk arises if multiple untrusted jobs write to a shared provider plugin cache?
- How should pipelines control access and retention for plan artifacts?
- What must be done when a secret has been committed or published in a public artifact?

## References

- Terraform input variables: https://developer.hashicorp.com/terraform/language/values/variables
- Terraform CLI configuration: https://developer.hashicorp.com/terraform/cli/config/config-file
- Terraform dependency lock file: https://developer.hashicorp.com/terraform/language/files/dependency-lock
- Terraform saved plan: https://developer.hashicorp.com/terraform/cli/commands/plan
- Terraform show: https://developer.hashicorp.com/terraform/cli/commands/show
