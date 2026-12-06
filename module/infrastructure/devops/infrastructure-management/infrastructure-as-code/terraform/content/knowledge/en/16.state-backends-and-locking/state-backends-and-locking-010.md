# Practicing Cross-Backend State Migration and Post-Migration Verification

## Why Migrate State?

Terraform stores state to bind resource addresses in configuration to real-world resources managed by providers. When a project moves from a local backend to a remote backend, changes storage accounts, alters backend structure, or consolidates operational workflows, state must be moved to the new location while preserving existing bindings.

State migration is the operation of transferring Terraform management data from a source backend to a target backend. The goal is to change where state is stored without recreating or deleting platform resources. If a new backend configuration is initialized without migrating state, Terraform may see an empty state and propose recreating the entire infrastructure. This is the largest risk to prevent during migration.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, state migration must be executed as a planned operational change: verify source and target, take backups, pause concurrent operations, use the right initialization option, inspect workspaces and resources after moving, and run a plan to confirm Terraform still recognizes the infrastructure accurately.

## Distinguishing migrate-state and reconfigure

When backend configuration changes, Terraform typically requires re-running `terraform init`. Two easily confused options serve different purposes:

| Option | Meaning | Copies State from Old Backend to New Backend? |
|---|---|---|
| `terraform init -migrate-state` | Initializes the new backend and prompts to move existing state to the target backend | Yes, if migration is confirmed and completes successfully |
| `terraform init -reconfigure` | Discards backend configuration saved in the working directory and initializes with the new configuration | No |

`-migrate-state` is appropriate when you want to change where state is stored while continuing to manage the same resources. Terraform may prompt for confirmation before copying state and may ask how to handle workspaces. Read every prompt carefully, especially when the target backend already holds state.

`-reconfigure` only changes how the working directory connects to the backend. It does not move old state. If the target backend lacks corresponding state, Terraform may treat this as a brand-new environment. Therefore, do not use `-reconfigure` instead of migration when the goal is preserving state.

Do not mechanically add `-force-copy` to skip confirmation prompts. This option auto-approves state copying; use it only in automated workflows with clearly defined source, target, backups, and approval controls.

## Preparing Before Migration

Before running init, fully define the migration scope and verify target backend readiness.

### Verify Source Backend and Workspaces

Inspect the working root module, initialized backend, and current workspace:

```bash
terraform workspace show
terraform workspace list
terraform state list
```

Record the count and key resource addresses. If the current state manages multiple workspaces, list all workspaces and determine how they will be migrated. Do not assume the currently selected workspace is the project's only state.

### Verify the Target Backend

Before migrating, ensure the target backend is ready:

- The target account, bucket, container, or project matches the environment being moved.
- The Terraform identity has permissions to read/write state and use the backend's locking mechanism.
- Encryption, versioning, retention, and auditing configurations meet operational requirements.
- Keys, prefixes, or workspace mappings do not collide with another environment's state.
- If the target already has state, determine its owner and contents before continuing.

Do not overwrite target state currently used by another system. If target state already exists, stop to determine whether it is old state needing consolidation, state for a different environment, or a previously completed migration.

### Stop Concurrent Terraform Operations

During the migration window, pause pipelines and ask operators not to run `plan`, `apply`, `destroy`, or state-modifying commands against source and target backends. State locking prevents multiple processes from writing concurrently when supported by the backend, but coordinating pipeline pauses is still needed so migration does not collide with an ongoing change.

If the backend has locking, confirm no legitimate lock is currently held. Do not delete lock files or use `force-unlock` merely to push migration forward. First verify the lock-holding process has ended and follow the backend's lock-handling procedure.

## Backing Up State Before Migration

State can contain passwords, tokens, connection strings, and other sensitive values. Create a backup in a protected storage area with restricted access and an appropriate retention period.

You can export current state using the read command:

```bash
terraform state pull > state-before-migration.json
```

`terraform state pull` retrieves the state of the currently selected workspace. If the project uses multiple workspaces, select and back up each workspace per the migration plan rather than treating one backup file as a copy of all workspaces.

Notes when creating and keeping backups:

- Do not commit JSON state files to Git.
- Do not send state via email, chat, or public artifacts.
- Protect files with restricted access permissions and proper encryption.
- Record the workspace, source backend, and backup timestamp alongside the backup.
- Keep backups until the target backend is verified and recovery procedures are clear.

If state has multiple workspaces, create separate backup filenames per workspace, such as `state-before-migration-production.json` and `state-before-migration-staging.json`. Ensure filenames do not expose sensitive details and storage locations are outside the repository.

## Migrating from a Local Backend to a Remote Backend

This is a common scenario when a project transitions from individual work to a team or CI/CD workflow.

### Target Backend Configuration

Example migrating to an S3 backend with partial configuration:

```hcl
terraform {
  backend "s3" {
    encrypt      = true
    use_lockfile = true
  }
}
```

File `backend/production.s3.tfbackend` contains state routing details:

```hcl
bucket = "company-terraform-state"
key    = "application/production/terraform.tfstate"
region = "ap-southeast-1"
```

`.tfbackend` files are not autoloaded by Terraform; they must be passed explicitly during init. This file should not contain access keys or secrets. Let the AWS SDK/backend provider obtain credentials from the runner's profile, environment, role, or workload identity.

### Running the Migration

After backing up state and pausing active pipelines, run:

```bash
terraform init -migrate-state \
  -backend-config="backend/production.s3.tfbackend"
```

Terraform detects that the backend configuration changed and offers to migrate state from the local backend to S3. Read the prompt and verify the exact target backend before approving. If the project has multiple workspaces, confirm Terraform will migrate the required workspaces and that the target backend supports that layout.

After init finishes, inspect again:

```bash
terraform workspace show
terraform workspace list
terraform state list
```

Resource addresses in the target state should match the source state. Switching backends should not automatically create or destroy platform resources. Continue checking details of critical resources with `terraform state show` and compare saved outputs.

## Migrating Between Two Remote Backends

Migrating from one remote backend to another follows a similar workflow, while requiring attention to both access permissions and any existing state at the target.

Example replacing an old backend with S3:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state-v2"
    key          = "platform/production/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

After verifying bucket, key, permissions, and target status, run:

```bash
terraform init -migrate-state
```

Terraform uses the new backend configuration in the root module or passed partial configuration. When prompted about migrating state, carefully inspect source and target. If the target backend already has state, do not approve overwriting without verifying its origin and deciding how to reconcile it.

After migration, keep the source backend in an unused state to prevent two copies of state from being updated independently. Do not delete source state immediately; retain it per backup policy and the defined rollback window, while clearly establishing the target backend as the sole authorized place to continue management.

## Migrating State with Multiple Workspaces

Workspaces are independent states tied to the same root module and backend. When a backend supports multiple workspaces, migration must preserve each state, not just the `default` workspace or the currently selected workspace.

Before moving, list workspaces:

```bash
terraform workspace list
```

Record the state corresponding to each workspace. When running `terraform init -migrate-state`, Terraform may ask whether to migrate other workspaces as well. Review the prompt and confirm the list of workspaces to migrate; do not skip production workspaces or workspaces with managed resources.

After migration, inspect the workspace list again and select each workspace in turn to verify:

```bash
terraform workspace select production
terraform state list

terraform workspace select staging
terraform state list
```

Do not use a single `state list` result to conclude all workspaces were migrated. For each workspace, cross-check the addresses, outputs, and state details recorded before migration.

If the target backend does not support workspaces in the same way the source backend did, design separate state mappings before migrating. Do not merge multiple workspaces into a single state key, as doing so can put multiple environments into one state and break management boundaries.

## Post-Migration Verification

Migration is only complete once the target backend holds the right state and Terraform continues recognizing resources accurately. Verify across multiple layers.

### 1. Verify Backend and Workspaces

Confirm Terraform initialized the new backend and selected the intended workspace:

```bash
terraform workspace show
terraform workspace list
```

If you need to inspect backend metadata saved in the working directory, view `.terraform` details per internal procedure and do not share credential data. Do not delete the `.terraform` directory while verifying because it contains backend initialization metadata.

### 2. Verify Resource Addresses

List the target state:

```bash
terraform state list
```

Compare the address list against records from before migration. Addresses such as `aws_vpc.main`, `module.network.aws_subnet.private["app"]`, or `aws_instance.worker[0]` should continue to be recognized in the new state.

Inspect details of several key resources:

```bash
terraform state show 'module.network.aws_vpc.main'
terraform state show 'aws_instance.worker[0]'
```

Cross-check cloud IDs, ARNs, regions, key attributes, and outputs. Values in state do not have to match byte-for-byte if Terraform or providers normalize data, but bindings and resource identities must be accurate.

### 3. Cross-Check State Metadata

If you saved a pre-migration copy, you can inspect metadata fields such as `lineage` and `serial` in the protected state JSON. `lineage` identifies the state's history chain; `serial` increments as state changes. In a pure migration, ensure the target state continues representing the same management history rather than accidentally initializing a brand-new state.

Do not hand-edit state JSON to alter `lineage`, `serial`, or resource bindings. If unexpected metadata is discovered, halt operations and investigate using backups and migration logs before continuing.

### 4. Run a Plan to Confirm Infrastructure Is Not Recreated

After verifying the backend and state, run a standard plan:

```bash
terraform plan -detailed-exitcode
```

With `-detailed-exitcode`, exit codes typically mean:

| Exit Code | Meaning |
|---|---|
| `0` | Plan succeeded, no changes proposed |
| `1` | Error during planning |
| `2` | Plan succeeded, changes proposed |

If migration only moved state storage while configuration, providers, and infrastructure remained unchanged, the plan should generally not propose recreating the entire infrastructure. If numerous unexpected create or destroy actions appear, stop. Check the backend, workspace, key, provider configuration, input variables, and whether the target state is genuinely the migrated state.

A plan may propose changes due to drift or external data updates since the previous plan. Do not automatically blame every diff on migration; trace each address and cause. However, never apply a plan with unexplained creates/destroys just to make the target state appear complete.

## Rollback Workflow When Migration Fails

If init or post-migration verification fails, halt pipelines and avoid running apply. Before rolling back, determine exactly which state was written at source and target, which workspaces were moved, and whether any operations ran after migration.

A safe handling workflow:

1. Pause all Terraform operations on source and target backends.
2. Identify which backend the working directory is using and the current workspace.
3. Inspect source state, target state, and pre-migration backups; do not assume they are identical.
4. If migration did not complete and source state is intact, restore connection to the source backend using the verified configuration.
5. If state was moved but the target backend is invalid, plan a reverse move with `terraform init -migrate-state` after verifying the return target and ensuring no newer updates are lost.
6. Use backups to restore only under an approved workflow; do not overwrite newer state with an older backup without assessing intervening changes.
7. After restoring, run `state list`, `state show`, and `plan` to confirm Terraform recognizes resources accurately before reopening pipelines.

`terraform init -reconfigure` can be used to reconnect to a backend that already has the right state without copying state. It does not restore lost data and should not be used to mask a failed migration. If state must be moved back, use a confirmed migration workflow with proper backups.

## Protecting State Throughout Migration

State and state backups can contain sensitive data. Controls to maintain before, during, and after migration:

- Use encryption in transit and at rest if supported by the backend.
- Grant least-privilege permissions to the identity reading/writing state and lock files.
- Keep state backups in restricted-access storage.
- Never commit state, plan files, `.terraform`, or credentials to Git.
- Never output state contents into CI/CD logs or public ticketing systems.
- Stop old jobs and allow only one backend as the active write source once migration finishes.
- Keep version history or backend backups per the organization's recovery policy.
- Record the operator, timestamp, source/target backends, workspace, and verification outcome.

State locking protects concurrent write operations if supported by the backend. During migration, confirm no process continues writing to the old state after transfer. Once the target backend becomes the primary source, update pipelines and permissions so all subsequent runs use that exact backend.

## Common Errors and Troubleshooting

**Running `-reconfigure` and thinking state was moved.** `-reconfigure` only connects to the new backend; it does not copy state. If the target backend is empty, Terraform may propose recreating resources. Use `-migrate-state` when the goal is moving state.

**Target backend already has state.** Do not approve overwriting immediately. Verify which environment the target state belongs to, what resource bindings it has, and whether it represents an earlier migration or active state. Stop if ownership is undetermined.

**Migrating only the current workspace.** A project can have multiple workspaces. Compare workspace lists before and after migration, then verify each workspace that needed transfer.

**`state list` is empty after migration.** Check backend, bucket/container, key/prefix, workspace, and access permissions. Terraform may be connected to the wrong state or the target state was not migrated. Do not apply to test.

**Plan proposes recreating many resources.** Stop and verify the target state has the same bindings as the source. Inspect module paths, providers, variables, workspaces, and refresh behavior. Do not apply an unexplained plan.

**Credentials exposed in backend files or logs.** Revoke/rotate credentials if needed, switch to credential chains or workload identity, and protect `.terraform` metadata and plan artifacts.

**Lock not released.** Check whether a Terraform process is running, inspect the lock ID and backend permissions. Only force-unlock once certain the lock was abandoned and no legitimate process remains.

## Migration Completion Checklist

| Item | Passing Condition |
|---|---|
| Source backend | Exact backend type, state address, and workspaces identified |
| Target backend | Permissions, key/prefix, encryption, and locking verified |
| Backup | State of each workspace saved in a protected area |
| Concurrent processes | Pipelines and state-writing operations paused |
| Migration | Used `terraform init -migrate-state` and confirmed exact source/target |
| Workspaces | Workspace list and state of migrated workspaces preserved |
| Resource bindings | `state list` and `state show` recognize resources accurately |
| Plan | No unexpected create/destroy actions; every diff explained |
| Old backend | Retained per backup policy and no longer an active write location |
| Pipelines | Updated to use target backend and appropriate identity |
| Security | State, backups, plans, and metadata have restricted access |

## Conclusion

Migrating state between backends requires `terraform init -migrate-state` to transfer bindings managed by Terraform; `-reconfigure` only changes backend connections and does not copy state. Before moving, verify source, target, workspaces, permissions, and locking, take protected backups, and pause concurrent state-writing processes. After migration, inspect workspaces, `terraform state list`, `terraform state show`, state metadata, and run a plan to confirm Terraform still recognizes resources accurately without proposing unintended infrastructure creation or deletion. Reopen pipelines only once the target backend is confirmed as the primary state source and a clear rollback procedure is in place.
