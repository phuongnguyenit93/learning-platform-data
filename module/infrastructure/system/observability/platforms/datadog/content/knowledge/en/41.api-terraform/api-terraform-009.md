# Separating Environment Configuration and Protecting Credentials and State

## 1. Lesson Goal

When using APIs and Terraform to manage Datadog, a change can hit the wrong environment even when HCL code is valid. The cause may be picking the wrong variable file, using production credentials in a development job, or initializing a backend pointing to another state.

This lesson shows how to separate four pieces: environment configuration, the identity calling Datadog, state storage, and plan/apply artifacts. The goal is to know explicitly **where changes go**, **who is executing**, **which state is read/written**, and **where sensitive data resides**.

After this lesson, you should be able to:

- Distinguish environment tags from permission boundaries.
- Organize root configurations, variables, and backends by management scope.
- Supply credentials to providers and backends without putting secrets in source.
- Understand the limits of `sensitive`, state, plans, and ephemeral values.
- Design locking, read/write access, versioning, and state recovery.
- Build a checklist to catch a job targeting the wrong environment.

Bucket names, accounts, paths, and IDs in this lesson are **mock examples**. Feature details were cross-checked on 2026-11-29; always verify actual Terraform, provider, backend, and organization behavior. This lesson does not create real backends, credentials, or resources.

## 2. Separate Four Management Planes

| Component | Question | Mock example |
| --- | --- | --- |
| Target configuration | What do we want to create or edit? | Checkout monitor for env dev |
| Datadog identity | Which identity calls the API, and what scope can it edit? | Dev job service account |
| State backend identity | Which identity reads/writes state? | Dev state storage role |
| Artifacts and execution | Where do plans, logs, and workspaces run? | CI job dedicated to dev |

Two different credentials may be needed for a single run: one for the Datadog provider, one for the state backend. Having permission to read state does not mean having permission to modify Datadog; having permission to modify Datadog does not grant access to the state store either.

```mermaid
flowchart LR
    A["Environment root and variables"] --> B["Terraform run"]
    C["Datadog calling identity"] --> B
    D["Backend access identity"] --> B
    B --> E["Datadog API and resources"]
    B --> F["Right environment state"]
    B --> G["Plan, logs, and artifacts"]
```

A tag like `env:dev` helps identify data or resources. It does not stop a broadly privileged credential from editing production resources. A state key containing `dev` also does not restrict access if the backend identity can read every key.

Therefore, an environment profile must record both names and actual permissions, not just naming conventions.

## 3. Choose the Unit of Environment Isolation

Terraform CLI workspaces allow multiple states within a single configuration for supported backends. HashiCorp notes this is not the right choice for deployments needing separate credentials and access controls. [Terraform Workspaces](https://developer.hashicorp.com/terraform/language/state/workspaces)

Self-authored structure for two environments:

```text
observability/
  modules/
    checkout-monitoring/
  environments/
    dev/
      main.tf
      variables.tf
      values.tfvars
      backend.hcl
      .terraform.lock.hcl
    prod/
      main.tf
      variables.tf
      values.tfvars
      backend.hcl
      .terraform.lock.hcl
```

This is an illustrative directory tree, not a description of files existing in the learner's workspace. Shared modules hold reusable logic; each root has its inputs, state, and credential provisioning decided separately.

| Organization pattern | What to evaluate |
| --- | --- |
| Single root with multiple var files | Jobs must bind the right variables, backend, and credentials |
| Separate roots per environment | Keep shared logic in modules and avoid structural drift |
| CLI workspaces | Separate states, but do not create credential boundaries automatically |
| HCP Terraform workspaces | Separate run/state/variable management model; configure permissions per that platform |

Do not equate Terraform CLI workspaces with every other product that uses the word "workspace". Know which unit holds state, variables, runners, and permissions.

## 4. Separate Non-Secret Config from Credentials

Example non-secret provider configuration:

```hcl
terraform {
  required_version = ">= 1.10.0, < 2.0.0"

  required_providers {
    datadog = {
      source  = "DataDog/datadog"
      version = "= 4.31.0"
    }
  }
}

provider "datadog" {
  api_url = var.datadog_api_url
}

variable "environment" {
  type = string

  validation {
    condition     = contains(["dev", "prod"], var.environment)
    error_message = "environment must be dev or prod."
  }
}

variable "datadog_api_url" {
  type = string
}

locals {
  common_tags = [
    format("env:%s", var.environment),
    "managed_by:terraform"
  ]
}
```

Provider 4.31.0 is the release cross-checked for the examples; every project should choose and verify an appropriate version. The provider takes `api_url` matching the Datadog site's API host. [Datadog provider](https://registry.terraform.io/providers/DataDog/datadog/latest/docs)

Example non-secret `values.tfvars`:

```hcl
environment     = "dev"
datadog_api_url = "https://api.datadoghq.eu"
```

The API URL in the example illustrates one specific site. Sharing a URL does not prove sharing an organization; actual identity and configuration still require confirmation.

The environment value must also be wired into queries, names, or resource parameters per design. Creating a local tag alone does not automatically filter every monitor by env.

## 5. Select Variable Files Explicitly and Understand Precedence

Terraform auto-loads certain files such as `terraform.tfvars` and `*.auto.tfvars`; variable sources follow precedence rules. Files can be selected with `-var-file`. [Input variables](https://developer.hashicorp.com/terraform/language/values/variables)

If both `dev.auto.tfvars` and `prod.auto.tfvars` sit in the same root, Terraform can read both per its loading rules. Do not use that naming pattern as an environment selection menu.

Illustrative plan command in a prepared root:

```text
terraform plan -var-file=values.tfvars -out=review.tfplan
```

In pipelines, avoid letting operators mix unrelated pieces:

```text
Selecting "dev" must point to one controlled bundle:
- dev root
- dev variables
- dev backend
- dev Datadog identity
- dev backend identity
- dev artifact storage location
```

Check values inherited from runners, environment variables, auto-loaded files, and CI platform variable sets. There is no need to print secret values; confirm which source supplies each setting.

Validation on `environment` only checks whether the value belongs to an allowed set. It does not prove the token belongs to the desired organization or that the backend points to the right key.

## 6. Supply Credentials by Task Identity

The Datadog provider supports API/application keys via `DD_API_KEY` and `DD_APP_KEY`, plus token or federation mechanisms depending on configuration and support. Read precedence and requirements for the provider version in use. [Provider authentication](https://registry.terraform.io/providers/DataDog/datadog/latest/docs)

Mock binding pattern:

| Job | Datadog identity | Backend identity |
| --- | --- | --- |
| Dev plan/apply | Service account assigned to dev | Only dev-related state and locks |
| Prod plan/apply | Service account assigned to prod | Only prod-related state and locks |
| Code checks needing no API | No Datadog credential if unneeded | No state access if unneeded |

Runners receive secrets through organization-managed mechanisms. Never place real values in HCL, committed variable files, or logged command arguments.

A production credential could still write to the same organization as dev if actual permissions allow it. Naming secrets `DEV_TOKEN` and `PROD_TOKEN` is only data organization; you must confirm the identities hold matching permission scopes.

Even with federation or short-lived credentials, manage identity mappings, scopes, TTLs, and who can trigger jobs. Reducing static secrets does not replace runner access controls.

When diagnosing, record credential IDs, identity types, and scopes—not secrets. Check for leftover authentication variables on the runner, as they can affect which authentication method the provider selects.

## 7. State Is Data That Must Be Protected

State holds mappings between resource addresses and remote objects along with management attributes. It can contain sensitive information. Local state is stored in plaintext; sharing it requires evaluating who can read it and its copies. [Manage sensitive data](https://developer.hashicorp.com/terraform/language/manage-sensitive-data)

Locations to inventory:

| Location | What to manage |
| --- | --- |
| Current state | Read/write permissions and integrity |
| Backups or older versions | May still retain rotated values |
| Saved plans | Can contain sensitive inputs and attributes |
| Working directory | Backend metadata, caches, and temp files |
| Log/debug/crash output | Can expose config or response contents |
| CI artifacts | Who can download, retention, and copy locations |
| Personal machines | Local permissions, backups, and cleanup procedures |

Write access to state has a different impact than read access. Anyone able to corrupt mappings or replace state can affect subsequent runs. Design must protect both confidentiality and integrity.

Never paste state into a ticket to illustrate a small error. Extract minimal permitted metadata or use a controlled sharing mechanism.

## 8. Sensitive and Ephemeral Solve Two Different Problems

`sensitive = true` makes Terraform mask values in applicable UI outputs; it does not remove values from state or plans. `ephemeral` prevents storing values in state/plans in supported contexts; input variables gained this capability in Terraform 1.10. [Sensitive and ephemeral values](https://developer.hashicorp.com/terraform/language/manage-sensitive-data)

Example temporary credential input for a provider, used when a project chooses variable injection:

```hcl
variable "datadog_run_token" {
  type      = string
  sensitive = true
  ephemeral = true
}

provider "datadog" {
  api_url      = var.datadog_api_url
  bearer_token = var.datadog_run_token
}
```

This is an **alternative** to having the provider read credentials from environment variables, without configuring overlapping sources. It requires a provider version supporting tokens and a compliant Terraform version.

Ephemeral values can only be referenced in permitted contexts, including provider configuration. An ephemeral value cannot be passed arbitrarily into every resource argument. Write-only arguments also depend on specific resources and providers. [Ephemeral contexts](https://developer.hashicorp.com/terraform/language/manage-sensitive-data#omit-values-from-state-and-plan-files)

Comparing goals:

| Goal | Mechanism to evaluate |
| --- | --- |
| Keep secrets out of normal output | `sensitive` and logging controls |
| Keep temporary inputs out of state/plans | `ephemeral` in valid contexts |
| Keep secrets out of commits | Secret provisioning, reviews, and repo controls |
| Keep outsiders from viewing state | Backend access control and copy management |
| Expire credentials | Revocation or TTL at issuing system |

How a secret is fetched does not guarantee all related data in the config is treated identically. If a token is interpolated into a message, output, or ordinary resource attribute, evaluate that path separately.

## 9. Backend Configuration Differs from Input Variables

Backends are selected in the `terraform` block. A backend block cannot directly reference input variables, locals, or data source attributes. Backends also have their own credential mechanisms per type. [Backend configuration](https://developer.hashicorp.com/terraform/language/backend)

Partial backend declaration example:

```hcl
terraform {
  backend "s3" {}
}
```

Non-secret environment details can be managed separately in an appropriate backend config file. Never place access keys or secret keys inside that file.

Illustrative initialization:

```text
terraform init -backend-config=backend.hcl
```

This command can access or configure the state backend. Run only in a prepared root and environment; this lesson does not execute commands.

HashiCorp warns that credentials placed in backend configuration or `-backend-config` can be saved inside `.terraform` and plans. Use backend-supported credential mechanisms such as environment variables or runner identities instead. [Backend credentials](https://developer.hashicorp.com/terraform/language/backend/s3#credentials-and-shared-configuration)

When changing backends, distinguish:

- Re-selecting backend config for the root.
- Migrating existing state to a new location.
- Creating a brand-new state.
- Restoring state from a copy.

Each has different consequences. Never change a key and keep running without deciding how old state must be preserved or migrated.

## 10. S3 Example: Separate Keys, Separate Permissions, Locks, and Versioning

Mock `backend.hcl` example:

```hcl
bucket       = "example-observability-state"
key          = "datadog/dev/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
```

The bucket name is illustrative only. The backend does not automatically create underlying storage infrastructure or IAM permissions; prepare those in the real environment.

The S3 backend supports lockfiles via `use_lockfile`. HashiCorp recommends enabling bucket versioning to support recovery from accidental deletions or operational errors. State and lockfile permissions must be granted per backend documentation. [S3 backend](https://developer.hashicorp.com/terraform/language/backend/s3)

Design table:

| Layer | What to lock down |
| --- | --- |
| Address | Environment-specific bucket/key |
| Access | Dev identity sees only assigned state |
| Encryption | At-rest encryption and key permissions where applicable |
| Transit | Protected transport per backend |
| Locking | Lock config and lock-operation permissions |
| Versioning/backup | Retention and recovery policy |
| Audit | Who read, wrote, or changed configuration |
| Old copies | Who still has access and retention period |

Keys `datadog/dev/...` and `datadog/prod/...` inside the same bucket create no boundary if IAM still permits reading/writing the entire bucket. To isolate permissions, policies and identities must enforce that scope.

Versioning aids recovery while also retaining older versions that could contain sensitive data. When handling an exposed secret, inspect old versions and backups per organizational procedure.

Terraform locking depends on backend support. Never use `-lock=false` to bypass an active lock; force-unlocking is only appropriate after confirming an abandoned lock from that specific run, avoiding multiple concurrent writers. [State Locking](https://developer.hashicorp.com/terraform/language/state/locking)

Locks prevent concurrent writes per backend mechanics; they do not verify whether a job is targeting dev or prod.

## 11. Plans and Artifacts Need the Same Environment Boundaries

A saved plan holds configuration, inputs, and change-related values; sensitive data may exist inside the file even if terminal output masked it. HashiCorp advises treating saved plans as potentially sensitive artifacts. [Terraform plan](https://developer.hashicorp.com/terraform/cli/commands/plan)

A pipeline should bind plans to:

```text
Commit:
Root:
Environment:
Backend identity/location:
Datadog organization/site:
Provider identity:
Provider lock and toolchain:
Plan artifact ID/digest:
Timestamp and reviewer:
```

Never take a plan generated for dev and apply it in a job holding prod permissions. A filename like `review.tfplan` does not describe the target sufficiently.

Artifact design rules:

| Aspect | What to manage |
| --- | --- |
| Download access | Only authorized people and jobs |
| Retention | Duration needed for review or investigation |
| Stage promotion | Use the exact identified artifact |
| Integrity | Know whether the artifact was altered |
| Display logs | Do not dump sensitive full plans/states |
| Untrusted-source jobs | Never automatically grant secrets or state access |
| Runners | Avoid reusing environments with leftover credentials |

Secret masking in CI UIs is a display protection layer. It does not automatically scrub every artifact file, debug command, environment dump, or copy written by a job.

A plan can become stale if configuration or remote state changed in a way requiring re-evaluation. Have rules to regenerate and review rather than keeping a plan indefinitely as a blanket command across runs.

## 12. Repository Hygiene and Sharing Outputs

Example ignore patterns to evaluate for a project:

```gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
tfplan
*.secret.tfvars
*.secret.auto.tfvars
crash.log
crash.*.log
.env
```

These are discussion patterns to adapt to project conventions. Avoid overly broad patterns that exclude non-secret configs needing review.

`.terraform.lock.hcl` records provider selections and checksums; it should be tracked in version control so runs use reviewed selections per workflow. It is distinct from `.terraform/` and from state. [Dependency Lock File](https://developer.hashicorp.com/terraform/language/files/dependency-lock)

Non-secret var files like `values.tfvars` may need committing to review targets. Secret files must follow a separate path; adding a file to ignore after committing it does not remove the secret from history or clones.

When sharing a value across configurations, avoid granting broad state access just because a consumer needs one small output. `terraform_remote_state` exposes outputs, yet consumers of that mechanism need access to the entire state snapshot. HashiCorp recommends considering publishing shared data to a dedicated store with appropriate permissions. [Remote state data](https://developer.hashicorp.com/terraform/language/state/remote-state-data)

For instance, a reporting job needing only a dashboard ID does not need read access to an entire state managing credentials or connections. Pick a minimal sharing pattern suited to the system.

## 13. Binding Environments in Pipelines

Instead of accepting independent parameters, pipelines can map a chosen environment to one managed configuration bundle.

Self-authored mapping template:

```text
dev:
  root: environments/dev
  variables: values.tfvars
  backend_config: backend.hcl
  backend_identity: state-dev-runner
  datadog_identity: datadog-dev-deployer
  artifact_scope: dev-review

prod:
  root: environments/prod
  variables: values.tfvars
  backend_config: backend.hcl
  backend_identity: state-prod-runner
  datadog_identity: datadog-prod-deployer
  artifact_scope: prod-review
```

Names are illustrative management labels, not syntax for a specific CI platform.

Before planning, the job should confirm:

| Check | Required evidence |
| --- | --- |
| Root | Exact directory from chosen mapping |
| Variables | File and override sources identified |
| Backend | Right backend type/location and identity |
| Datadog | Right site, organization, and identity |
| Credentials | Only the selected auth source present |
| Provider/toolchain | Matches reviewed versions and lock |
| Resource scope | Modules/queries/tags match requirements |
| Artifacts | Storage location has right environment permissions |

Do not print the full environment to diagnose. You may log non-secret values like root, environment name, API host, job ID, and credential ID if permitted.

For production, controls over who can trigger jobs and who can modify mappings are part of the permission boundary. If anyone can edit the workflow to fetch prod secrets in an arbitrary job, separating filenames is not enough.

Each run should use a clean working environment to avoid leftover backend metadata and credentials from earlier runs. When reusing runners, enforce cleanup procedures and verify configuration sources.

## 14. Mock Scenario: Dev Backend with Prod Credentials

Suppose two organizations share the same Datadog site. A job selects dev, yet a secret binding is misconfigured:

| Component | Expected | Mock actual |
| --- | --- | --- |
| Root | Dev | Dev |
| Variable file | Dev | Dev |
| State key | Dev | Dev |
| Datadog credential | Dev identity | Prod identity with create permission |
| API URL | Organization's site | Same site; wrong org undetectable from URL alone |
| Artifact | Dev review | Dev review |

Without proper checks and preventive permissions, the job can call the API using the prod identity and record mappings into dev state. Valid HCL and tags containing `dev` do not stop this misbinding.

Clarify before continuing:

```text
- Which identity actually called the API?
- Which remote organization received the request?
- Were any resources created or modified?
- Which IDs are currently recorded in dev state?
- Which plans or artifacts were created with the bad binding?
- Could any other jobs share the same binding?
```

Never delete dev state to hide the error and rerun. If remote changes happened, reconcile resources and mappings with the owner; deleting state does not undo remote resources.

Second variant: dev credentials with backend pointing to prod state. The job can read unrelated mappings and produce unexpected plans. This is both a state access issue and a correctness issue.

Third variant: all configuration is right, yet a prod plan is uploaded to a broadly readable channel. Environment isolation applies not just at API call time, but across the entire artifact lifecycle.

Incident output should specify changes that occurred, affected artifacts, states needing reconciliation, and evidence the binding was fixed.

## 15. Rotating Credentials, Changing Backends, and Restoring State

Three tasks with distinct goals:

| Task | What changes | What must be preserved or verified |
| --- | --- | --- |
| Rotate credentials | Identity or secret used for access | Valid tasks and target permissions |
| Change backend | Where or how state is stored | State mappings, permissions, locks, and backups |
| Restore state | Earlier state version reused | Alignment with live remote resources |

### Rotating Credentials

List consumers, verify new permissions, cut over jobs in narrow scopes, verify behavior, then revoke old credentials per plan. If a credential is exposed or access must end urgently, prioritize incident response procedures.

State does not need to change merely because an auth token rotated. However, if a token was ever stored in a resource, plan, log, or backup, handle that data separately.

### Changing Backends

Prepare a plan containing:

```text
Current backend:
Target backend:
Involved state and root:
Read/write identities on both sides:
Locking mechanism:
Controlled backups:
How mappings are verified post-move:
Monitor/owner and stop conditions:
```

Terraform has re-initialization and backend migration flows; read guidance for your exact version and backend. Changing backend configuration must be reviewed as a state migration plan, not just editing a key string. [Backend initialization](https://developer.hashicorp.com/terraform/language/backend)

### Restoring State

A file-valid backup may still lag behind the latest remote state. Before restoring, identify applies that happened since, active writers, and involved remote resources.

Never restore old state and run apply without inspecting a plan. Resources created after the backup may need reconciliation, and old state may contain credentials no longer needed.

Store recovery evidence under appropriate permissions rather than broadcasting full state as a public report.

## 16. Design Test Suite

The cases below use mock identities and resources or an authorized practice environment. These are lesson expectations, not executed results.

| Case | What must be demonstrated |
| --- | --- |
| Dev job with dev config bundle | Plan targets exact root, state, and organization |
| Dev job attempts to read prod state | Denied by backend permissions |
| Dev job has leftover prod env var | Guard or check detects it before changes |
| Two writers on same state | Locking works per backend |
| Unexpected `auto.tfvars` file | Value source is detected |
| Secret marked `sensitive` | Clear understanding of what is masked and where it remains stored |
| Valid `ephemeral` input | Input omitted per supported mechanism |
| Plan sent to wrong artifact scope | Pipeline policy blocks or flags it |
| State backups/versions | Verified read and restore procedure exists |
| Reader needing only one output | Does not accidentally receive full unrelated state |
| Old credential revoked | Target job uses new credential and old secret fails |
| Backend migration | Target state matches, no lost mappings or parallel writers |

Never test prod read access by distributing real credentials to learner machines. Authorized owners can run permission tests within approved environments and procedures.

Invariants to maintain:

```text
- Selected environment uniquely determines one config bundle.
- Backend and provider identities are verified independently.
- Never put secrets into source or logs.
- Never treat `sensitive` as state encryption.
- Never drop locking to work around operational errors.
- Never apply a plan unlinked from its environment and artifact.
- Never share state more broadly than needed.
- Never mark migration/rotation done from a single passing command alone.
```

Test records must include timestamp, verifier, and scope. A passing dev check does not prove prod has matching permission controls.

## 17. Exercises and Handover Record

### Exercise A: Separate Configuration Bundles

Design two environments, dev and prod, for the checkout monitor. For each environment, record root, variables, backend, Datadog identity, backend identity, and plan storage. Explain which pieces are merely names and which enforce permissions.

### Exercise B: Hunt Remaining Sensitive Data

A token was removed from `values.tfvars`, yet previously existed in a plan and state backup. List every place to inspect, how to revoke the credential, and how to handle copies per policy. Explain why adding the file to ignore is not enough.

### Exercise C: Sensitive and Ephemeral

Write two sample inputs: a value to hide in UI output and a temporary credential used only in the provider. Specify version requirements and valid contexts. Do not make a mock credential a default value and treat that as a real secret model.

### Exercise D: Analyze Misbinding

Use the scenario in Section 14. Propose evidence to identify affected state and organization, then write a plan to fix the binding and re-verify. Do not propose deleting state or recreating resources before reconciling.

### Handover Template

```text
ENVIRONMENT
Name, root, variables, and override sources

DATADOG
Site, intended organization, identity, and permission scope

BACKEND
Type, location, identity, state/lock permissions, encryption, and versioning

SECRETS
Credential type, managed ID, source, expiration
Do not record secrets

TOOLCHAIN
Terraform, provider selection, and lock

ARTIFACT
Plan ID/digest, build source, access permissions, and retention

VERIFICATION
Expected, actual, test identity, timestamp, and evidence

CHANGES
Rotation/migration/recovery if any, impacted resources

REMAINING
Limits, accountable owner, and next steps
```

A recipient needs to know where configuration can be reproduced, which credential must be supplied, and which state is authoritative, without receiving secrets or full state over chat.

## 18. Reference Documentation

Official sources to verify version-specific behavior:

- [Datadog Terraform provider](https://registry.terraform.io/providers/DataDog/datadog/latest/docs): authentication, API URL, and provider schema.
- [Input variables](https://developer.hashicorp.com/terraform/language/values/variables): variable files and precedence order.
- [Terraform Workspaces](https://developer.hashicorp.com/terraform/language/state/workspaces): scope and limitations of CLI workspaces.
- [Manage sensitive data](https://developer.hashicorp.com/terraform/language/manage-sensitive-data): state, plans, sensitive, and ephemeral.
- [Backend configuration](https://developer.hashicorp.com/terraform/language/backend): backend configuration and credentials.
- [S3 backend](https://developer.hashicorp.com/terraform/language/backend/s3): lockfile, versioning, and related permissions.
- [State Locking](https://developer.hashicorp.com/terraform/language/state/locking): locking and force unlock.
- [Terraform plan](https://developer.hashicorp.com/terraform/cli/commands/plan): saved plans and sensitive data.
- [Dependency Lock File](https://developer.hashicorp.com/terraform/language/files/dependency-lock): provider selections and checksums.
- [Remote state data](https://developer.hashicorp.com/terraform/language/state/remote-state-data): limits when sharing outputs from state.

Store environment mappings, identities, backends, and plan evidence together. Configuration isolation achieves its goal only when real permissions, state, and artifacts follow the exact scope chosen.