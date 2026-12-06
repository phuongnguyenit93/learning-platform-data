# Reinitializing a Backend and Distinguishing -reconfigure from -migrate-state

A Terraform backend determines where state is stored and how Terraform coordinates state access during operations. When changing backend configuration, moving from local state to remote state, or transferring state between two storage repositories, you must reinitialize the working directory with `terraform init`. Two common options are `-reconfigure` and `-migrate-state`, but they serve two different purposes.

`-reconfigure` instructs Terraform to ignore the backend configuration saved in the working directory and use the current backend configuration. This option does not copy state. `-migrate-state` instructs Terraform to move existing state from the old backend to the new backend after confirmation. Choosing the wrong option can point the working directory to an empty state or the wrong environment's state, leading a plan to propose recreating existing resources.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, this operation directly relates to state, backends, workspaces, locking, and controlled deployment workflows. This lesson belongs to the **State Backends and Locking** chapter and focuses on choosing the right backend reinitialization method and verifying state after changes.

## 1. What Role Does a Backend Play in Terraform?

State records the mapping between resource addresses in Terraform configuration and actual objects on the target platform, along with attributes Terraform needs to plan changes. The backend determines where state is stored and certain state management operations.

Common state storage types:

- **Local backend:** state is stored on the machine or working workspace, typically in the `terraform.tfstate` file.
- **Remote backend:** state is stored in a remote service such as HCP Terraform, S3, Azure Blob Storage, or GCS, depending on the corresponding backend and provider.

A backend can provide state locking to prevent multiple processes from writing state at the same time. Locking capability depends on the backend type and its configuration.

A backend block is declared within the `terraform` block:

```hcl
terraform {
  backend "s3" {
    bucket = "company-terraform-state"
    key    = "network/production.tfstate"
    region = "ap-southeast-1"
  }
}
```

In this example, Terraform uses the S3 backend to store state at the specified bucket, key, and region. The backend must be initialized with `terraform init` before Terraform can execute plan/apply operations under that configuration.

The backend block has several limitations:

- Only one backend may be declared per root module.
- Input variables, local values, or data sources cannot be used to compute values in the backend block.
- Partial configuration can be used in the backend block with the remainder passed via `-backend-config`.
- Credentials should come from appropriate platform authentication mechanisms, such as environment variables, profiles, or workload identity.

Do not place access keys, secret keys, or tokens directly inside backend code. Backend details may be stored in initialization metadata and plan artifacts; putting secrets into configuration risks exposing them via the working directory or artifact storage systems.

## 2. When Do You Need to Reinitialize the Backend?

Terraform stores initialized backend details in the working directory's metadata. When the backend configuration in code differs from the stored configuration, `terraform init` may require reinitialization.

Common situations:

- Moving from a local backend to a remote backend.
- Moving state from one bucket or key to another location.
- Changing backend type, for example from S3 to HCP Terraform.
- Switching an environment to a different backend or state location.
- Updating backend details saved in the working directory.
- Changing authentication details or connection parameters while still needing to point to the same logical state.

Before running init, clearly determine the objective:

1. Do you only want the working directory to adopt the current backend configuration without moving state?
2. Do you want to copy state from the currently used backend to the target backend?

The answer determines whether to use `-reconfigure` or `-migrate-state`.

## 3. Distinguishing -reconfigure and -migrate-state

These two options cannot be used together in the same `terraform init` command.

| Criterion | `-reconfigure` | `-migrate-state` |
|---|---|---|
| Purpose | Reinitialize backend using the current configuration | Initialize the new backend and move state from the old backend |
| Uses previously saved backend configuration | Ignores saved backend configuration | Uses old backend info as the source to migrate state |
| Copies state | No | Yes, if state to move is detected and the operator confirms |
| Appropriate when | Only changing connection config or intentionally pointing to an existing state location | Actually moving state to a new backend or storage location |
| Impact on source state | Performs no migration; source state stays in its old location | State is copied to the target per the migration workflow |
| Primary risk | May point to an empty or wrong target state if the wrong backend is chosen | May move state to the wrong target or overwrite target state if confirmed incorrectly |

### 3.1. Understanding -reconfigure Properly

`-reconfigure` instructs Terraform to ignore the backend configuration saved in the working directory and reinitialize using the current backend configuration.

Syntax:

```shell
terraform init -reconfigure
```

Can be combined with a backend config file:

```shell
terraform init -reconfigure -backend-config="production.backend.hcl"
```

This option does not move state from the old backend to the new backend. After initialization, Terraform uses the backend defined by the current configuration. If the new configuration points to a different state location, Terraform may read existing state at that new location or treat it as an uninitialized state.

Example:

- Old backend pointed to bucket `team-state-old`, key `app/prod.tfstate`.
- New configuration points to bucket `team-state-new`, key `app/prod.tfstate`.
- Run `terraform init -reconfigure`.

Terraform does not copy state from the old bucket to the new bucket. If the new bucket has no state yet, the next plan command may treat the resources in configuration as unmanaged and propose creating them. Applying that plan could cause duplicate resources or naming collisions.

Therefore, only use `-reconfigure` when intentional, such as updating authentication parameters or switching the working directory to a prepared state location that already holds the right state. If you want to move the current state to a new location, use `-migrate-state`.

### 3.2. Understanding -migrate-state Properly

`-migrate-state` instructs Terraform to move state from the previously initialized backend to the currently declared backend.

Syntax:

```shell
terraform init -migrate-state
```

Or with a backend config file:

```shell
terraform init -migrate-state -backend-config="production.backend.hcl"
```

When Terraform detects state to migrate, it displays details and prompts for confirmation before proceeding. Read the source, destination, and confirmation questions carefully. Do not confirm if the target backend is for the wrong environment or already holds state whose ownership is unknown.

The goal of migration is to preserve state mappings while changing storage location. Moving state does not mean recreating resources in the cloud. After a successful migration, resource addresses should continue pointing to the same remote objects.

When the backend supports multiple workspaces, inspect migration results for every workspace the team uses. Do not assume only the current workspace is migrated or that every backend supports workspaces identically.

## 4. Decision Tree for Selecting an Option

You can choose based on the actual objective:

```mermaid
flowchart TD
    A["Backend configuration changed"] --> B{"Need to move current state to target backend?"}
    B -- "Yes" --> C["Verify source, target, and backup"]
    C --> D["terraform init -migrate-state"]
    D --> E["Verify state and workspaces at target"]
    B -- "No" --> F{"Only want to reload current backend config?"}
    F -- "Yes" --> G["terraform init -reconfigure"]
    G --> H["Verify backend points to the right state"]
    F -- "Unclear" --> I["Stop and determine state ownership"]
```

Typical scenarios:

| Scenario | Typically Appropriate Choice | Reason |
|---|---|---|
| Updating credentials while pointing to the same state location | `-reconfigure` | Needs to reload backend config, not move state |
| Moving state from local to S3 | `-migrate-state` | Needs to copy local state to remote backend |
| Moving state from an old bucket to a new bucket | `-migrate-state` | Needs to move state to target location |
| Switching working directories and connecting to a backend that already has the right state | `-reconfigure` | No need to copy state if target is already the managed state source |
| Moving from remote backend back to local state | `-migrate-state` | Needs to move state from remote back to local |
| Unclear whether target backend already holds state | Do not run migration or apply yet | Must verify state ownership and back up first |

The deciding factor is not whether the backend changed its name, but whether existing state needs to be moved to a new storage location.

## 5. Preparing Before Migrating State

Migration affects where Terraform reads and writes state. Before running it, have a clear plan.

### 5.1. Identify Exact Source and Target

Record the following details:

- Current backend and state location in use.
- Target backend, bucket/container, key/path, and region if applicable.
- Current workspace or existing workspaces.
- Environment identity: development, staging, or production.
- Root module and commit currently in use.
- Authentication mechanisms and read/write permissions at both source and target.

Do not share a single backend key across independent environments if the team's state design requires separation. Avoid pointing the target configuration to the state of another project or environment by mistake.

### 5.2. Pause Concurrent Terraform Activity

Before migration:

- Pause pipelines that might run `plan`, `apply`, or state operations on the same backend.
- Notify operators working with the environment.
- Confirm no Terraform operations are currently running.
- Keep state locking active if the backend supports it.
- Define a change window and an accountable owner.

State locking helps prevent concurrent updates during lock-protected operations. However, locking does not replace pipeline and user coordination. If the backend does not support locking, operations must be serialized at the process level.

Do not disable locking with `-lock=false` just to make migration faster. If a lock cannot be acquired, investigate the process holding the lock and handle it according to the backend's procedure.

### 5.3. Back Up State Before Migration

State can contain passwords, tokens, connection strings, or other sensitive attributes. Create a backup in a private, encrypted location with restricted access.

For backends supporting the pull command, you can save a copy of current state:

```shell
terraform state pull > state-before-migration.json
```

Before running this command, make sure the directory is connected to the source backend and the right workspace. The state copy must be protected as sensitive data; never commit it to Git or place it in public artifacts.

If the target backend already has state, also inspect and back up the target state before deciding to proceed. Do not overwrite target state without knowing which system it belongs to or who manages it.

### 5.4. Check Configuration and Versions

Before running init:

- Read the backend block in the correct root module.
- Check the selected backend config file.
- Verify authentication permissions for source and target.
- Confirm the project-supported Terraform CLI version.
- Preserve `.terraform.lock.hcl` if there is no requirement to change providers.
- Do not delete `.terraform` or state simply to bypass an init error without understanding its cause.

`terraform init` also manages provider and module dependencies. Reinitializing a backend does not mean you must upgrade providers. Do not add `-upgrade` if the goal is solely to change the backend.

## 6. Example: Migrating from Local Backend to S3

Suppose a root module initially uses the default local backend and state is stored in the working directory. The team wants to move state to S3 to share state and adopt a centralized operational workflow.

### 6.1. Declare the S3 Backend

In a Terraform file, declare:

```hcl
terraform {
  backend "s3" {}
}
```

Create a backend config file, such as `production.backend.hcl`:

```hcl
bucket = "company-terraform-state"
key    = "platform/production/terraform.tfstate"
region = "ap-southeast-1"
```

AWS credentials are supplied via profile, environment variables, or an appropriate role/workload identity mechanism. Do not put access keys or secret keys in the backend config file.

### 6.2. Inspect Source State and Back Up

Ensure the directory is using the right local state for the production environment. Save a copy before making changes:

```shell
terraform state pull > state-before-migration.json
```

Protect the backup file as it may contain sensitive data. Verify the S3 bucket, access permissions, encryption, versioning, and retention policies per organizational standards.

### 6.3. Migrate State

After confirming source, target, backup, and access permissions, run:

```shell
terraform init -migrate-state -backend-config="production.backend.hcl"
```

Terraform initializes the S3 backend and prompts for confirmation when migrating state. Read the confirmation details carefully before proceeding. If an unexpected state is found in the target backend, stop and investigate instead of choosing to overwrite.

### 6.4. Post-Verification

After migration:

```shell
terraform workspace list
terraform state list
terraform state pull
terraform plan
```

Verify:

- Expected workspaces are still present and properly selected.
- Important resource addresses remain in state.
- State is read from the target backend.
- The plan does not propose recreating the entire infrastructure.
- There are no abnormal changes to resources, IDs, or attributes.
- Pipelines and operators have been switched to the new backend.

The plan may reveal drift or configuration differences that existed prior to migration. Analyze those changes separately; do not apply just to make the plan empty without understanding their origin.

## 7. Example: Changing Backend Config Without Migrating State

Suppose the team changes authentication mechanisms or updates backend configuration while the actual state location remains the same place. Here, the goal is to reload the current backend configuration without copying state.

Example:

```hcl
terraform {
  backend "s3" {}
}
```

The new backend config file still points to the same bucket and key:

```hcl
bucket = "company-terraform-state"
key    = "platform/production/terraform.tfstate"
region = "ap-southeast-1"
```

Reinitialize:

```shell
terraform init -reconfigure -backend-config="production.backend.hcl"
```

This command discards the saved backend configuration and uses the current configuration. State continues to be read from the location declared in the config file. No state copy takes place between two locations.

Afterward, confirm the right backend and state are being used. If the config file accidentally changed the bucket or key to a different state location, `-reconfigure` still will not transfer old state to the target. This is a dangerous configuration mistake that must be caught before plan/apply.

## 8. How to Handle a Target Backend That Already Has State

One of the riskiest scenarios is when the target backend already has state before migration. It could be state from another environment, stale state, or state managed by another team.

Before continuing, you must:

1. Determine which root module and environment the target state belongs to.
2. Check whether workspaces and resource addresses overlap or conflict.
3. Back up both source state and target state.
4. Determine whether overwriting or replacing the target state is permitted.
5. Clarify who owns the state and who approves the operation.
6. Only proceed according to the migration option Terraform displays and organizational procedures permit.

Do not treat a successful init as proof that the target state is right. If the target backend holds a different state, moving could create management conflicts or cause a team to lose control over resources.

Do not delete the target state manually just to make migration easier. If merging or restructuring state is required, that is a separate state management change requiring dedicated planning and review.

## 9. What Stays Unchanged and What Must Be Rechecked

Reinitializing a backend focuses on how Terraform stores and accesses state. It does not automatically change cloud resources merely because the backend moved.

| Component | Upon Successful Migration |
|---|---|
| Resources on target platform | Not automatically recreated or deleted just because state storage moved |
| Resource addresses in state | Must be preserved during state copying |
| State location | Moves to target backend per migration operation |
| Workspaces | Workspaces and corresponding state must be verified after transfer |
| Provider versions | Not automatically upgraded just because the backend changed |
| `.terraform.lock.hcl` | Still manages provider selection; should not be deleted arbitrarily |
| `.terraform` metadata | Updated to reflect new backend configuration |
| Backend credentials | New authentication mechanism and permissions must be verified |

After migration, subsequent plan/apply operations must use the new backend. If a machine or pipeline still retains old backend configuration, it might continue accessing old state or prompt for reinitialization. Update the working configuration of all related pipelines and operators.

## 10. Protecting Backend Metadata and State

Terraform can store initialized backend information inside the `.terraform` directory. This directory holds local metadata and working data, and may contain backend configuration details. Do not commit this directory to Git.

Example `.gitignore`:

```gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
*.plan
```

The `.terraform.lock.hcl` file should generally be committed to pin verified provider selections and checksums. Do not confuse it with the `.terraform` directory.

State and state backups must be protected separately:

- Encrypt at rest and in transit according to backend capabilities.
- Restrict state read/write permissions following least privilege.
- Enable versioning or an equivalent backup mechanism when supported by the backend.
- Use state locking if supported by the backend.
- Do not output state, plans, or credentials to public logs.
- Monitor audit logs and backend access history.
- Define recovery procedures for corrupted or miswritten state.

Do not delete source state immediately after migration merely because the plan on the target backend looks clean. Keep backups per retention policy and only clean up the source through a process with verified ownership.

## 11. Common Errors When Reinitializing a Backend

| Symptom | Common Cause | Resolution |
|---|---|---|
| Terraform prompts to reinitialize backend | Backend config differs from saved metadata | Determine whether state needs to be moved or config simply reloaded |
| Plan proposes recreating all resources after `-reconfigure` | Target backend lacks corresponding state | Stop before apply; verify source state and use migration if needed |
| Init reports unable to migrate state | Missing read/write permissions, unreachable backend, or invalid config | Check auth, network, backend config, and permissions |
| Target backend already has state | Target is in use or has old data | Verify owner, back up, and choose handling plan before confirming |
| Workspaces do not appear as expected | Target backend lacks support or migration did not transfer workspaces properly | Check backend workspace support and workspace list |
| Apply reports state lock | Another operation is using state or lock was not released | Coordinate processes, wait for lock, or handle per backend procedure |
| Others still use old state | Machine or pipeline has not reinitialized backend | Update backend config and verify state location on each working environment |
| Providers change unexpectedly | Used `-upgrade` or modified lock file unintentionally | Keep provider lock and separate provider upgrades from backend migration |

When encountering an error, stop before the apply step. Inspect the actual backend, workspace, state location, and resource addresses. Do not delete state files or metadata directories wholesale just to retry initialization.

## 12. Standard Workflow for Switching Backends

A controlled migration workflow can follow this order:

1. **Define the goal:** merely reconfigure or genuinely migrate state.
2. **Confirm source and target:** backend type, location, workspace, environment, and owner.
3. **Pause concurrent operations:** stop apply pipelines and other state operations.
4. **Verify permissions:** confirm source read, target write, and state locking permissions.
5. **Back up state:** save a secure copy of source state and, if present, target state.
6. **Review configuration:** backend block, backend config file, and authentication mechanism.
7. **Run init with the right option:** `-reconfigure` or `-migrate-state`.
8. **Read output and confirm:** check prompts, workspace, and state location.
9. **Post-verify:** check state list, state pull, and plan; investigate any unexpected changes.
10. **Update pipelines:** ensure other working environments use the new backend.
11. **Retain backups per policy:** only clean up source or old artifacts after confirming migration and ownership.

If only updating connection settings without moving state, use `-reconfigure`. If moving existing state to a new backend, use `-migrate-state`. Until source and target are clearly identified, do not proceed with plan/apply.

## Checklist

- [ ] Read the backend block and identified the current backend.
- [ ] Identified target backend, state location, and environment.
- [ ] Clearly distinguished reconfigure vs. migrate-state goals.
- [ ] Did not combine `-reconfigure` and `-migrate-state`.
- [ ] Paused concurrent pipelines and Terraform operations.
- [ ] Verified source and target backend access permissions.
- [ ] Backed up source state and target state if target already held data.
- [ ] Checked workspaces and backend workspace support.
- [ ] Carefully read migration confirmation prompts.
- [ ] Did not apply while target state remained unverified.
- [ ] Verified resource addresses with `terraform state list`.
- [ ] Ran post-verification plan and investigated any unexpected create/delete/replacement actions.
- [ ] Protected `.terraform`, state, plan artifacts, and backups.
- [ ] Updated pipelines and working environments to the new backend.

## References

- [Terraform CLI: init](https://developer.hashicorp.com/terraform/cli/commands/init)
- [Terraform Language: Backend Configuration](https://developer.hashicorp.com/terraform/language/backend)
- [Terraform Language: Backend Initialization](https://developer.hashicorp.com/terraform/language/backend#initialization)
- [Terraform CLI: state pull](https://developer.hashicorp.com/terraform/cli/commands/state/pull)
- [Terraform CLI: workspaces](https://developer.hashicorp.com/terraform/cli/workspaces)
- [Terraform Language: State](https://developer.hashicorp.com/terraform/language/state)
