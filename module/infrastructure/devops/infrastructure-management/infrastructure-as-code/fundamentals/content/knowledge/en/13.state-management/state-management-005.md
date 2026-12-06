# State Locking and Preventing Concurrent Run Writes

Terraform uses state to remember the relationship between resource addresses in a configuration and real objects on an infrastructure platform. When a person or pipeline runs `plan`, `apply`, import, or state management operations, the tool needs to read and potentially update the same state data. If two processes read the same state version and write results independently, the second write can overwrite information from the first. State can then lose bindings to real resources or cause subsequent deployments to produce incorrect plans.

**State locking** is a mechanism that locks state while an operation requiring exclusive access is in progress. Locking prevents Terraform processes sharing the same state from writing over each other concurrently. For locking to be effective, the team must use a backend that supports locking, ensure every pipeline for the same management unit points to the right backend and state key, and avoid disabling locking in normal runs.

## Why is state locking needed?

### State stores resource management information

State is not merely a list of resource names. It stores Terraform addresses, provider IDs, attributes needed for comparison, dependency relationships, and management metadata. During apply, Terraform updates state to reflect the operations performed.

For example, a state may record that `aws_instance.web` corresponds to instance ID `i-0123456789abcdef0`. When the configuration changes, Terraform uses state and data read from the provider to determine whether the instance should be updated, replaced, or left unchanged.

If two processes write state concurrently without coordination, one process may fail to see changes the other just wrote. This creates a race condition.

### Example of overwriting due to concurrent runs

Suppose two pipelines A and B share one state:

1. A reads state at the initial version.
2. B also reads that exact same version.
3. A creates a new resource and writes the updated state.
4. B performs a different change based on the stale data and writes B's state.
5. Information that A just wrote may be overwritten or no longer fully represented in the final state.

```text
                 Initial state
                  /        \
                 v          v
          Pipeline A     Pipeline B
             |              |
        reads version 0  reads version 0
             |              |
        creates resource A  edits resource B
             |              |
        writes state A      writes state B
             |              |
             +------> Final state risks losing updates
```

Cloud resources are not necessarily deleted immediately when state loses information. However, Terraform may no longer manage the right resources, and the next apply could create duplicates, fail with errors, or propose dangerous actions. Recovering from that takes far more effort than preventing two concurrent writes.

## How does state locking work?

When a command requiring a state lock runs, Terraform requests a lock for the corresponding state from the backend. If the lock is granted, the process continues. Meanwhile, another process requesting a lock on the same state must wait or receive an error indicating the lock is held. When the operation finishes normally, Terraform releases the lock.

```text
Pipeline A                         Pipeline B
    |                                  |
    | requests state lock              | requests lock on same state
    v                                  v
Backend grants lock to A           Backend reports state is locked
    |                                  |
    v                                  v
Read / compute plan / write state   Wait or exit with error
    |
    v
Complete and release lock
    |
    +-------------------------------> B can request lock again
```

Locks are scoped to the state identified by the backend. Two processes using the same bucket with two different state keys usually do not contend for the same state lock; two processes using the same state key and the same backend locking mechanism will be coordinated with each other.

Terraform typically manages the lock lifecycle automatically during operations that need state protection when supported by the backend. If it cannot acquire the lock, Terraform halts the operation instead of proceeding with concurrent writes. This is an important safeguard; a "state locked" error should be investigated by checking the owner and process holding the lock.

## What scope does a lock protect?

### Locks by state, not the entire cloud account

State locking protects Terraform operations sharing one state and a lock-capable backend. It does not lock the entire cloud account, project, or network. Another team can still change resources via the console, provider CLI, or another IaC tool if they have permission.

Locking also does not automatically coordinate two different states managing the same resource. If `prod/network.tfstate` and `prod/app.tfstate` both declare ownership of one cloud object, each state can have its own lock and remain unaware that the other state is operating. That is an ownership boundary design flaw; each resource should have one primary management unit, while other units consume published outputs or interfaces.

### Workspaces and state keys

With backends supporting multiple workspaces, each workspace usually has its own state by path or backend identifier. Locking applies to the currently selected state. Therefore, pipelines must verify the right workspace before plan/apply; using separate `prod` and `dev` workspaces does not automatically guarantee isolated access permissions.

If two pipelines select different workspaces, they may not contend for the same lock even on the same backend. If they accidentally manage the same resource, state locking does not resolve that conflict.

### Locks are not held while humans review a plan

When creating a saved plan, Terraform locks state while generating the plan and releases the lock once the command finishes. Reviewers may take minutes or hours before applying. During that interval, another pipeline may update state.

When applying a saved plan, Terraform checks whether the plan is still valid against the current state and can reject a stale plan. Workflows must handle this by generating a new plan and reviewing it again. Never assume a lock stays held continuously from plan creation until human approval finishes.

## Choosing a backend with locking support

State can be stored locally or in a remote backend. When multiple people and pipelines collaborate, a remote backend with a suitable locking mechanism is generally required.

| Backend or platform | Locking method | Points to note |
|---|---|---|
| Local backend | Locks local state file in supported environments | Coordinates only processes using the same file and environment; not a multi-machine state sharing solution |
| Amazon S3 backend | Can use S3 lockfile with `use_lockfile` on supported Terraform versions | Requires read, create, and delete permissions on lock object; versioning should be enabled for state |
| AzureRM backend | Uses lease mechanism on state blob | Requires configuring access permissions and handling leases per backend guidelines |
| Google Cloud Storage backend | Uses locking based on backend conditional operations | Requires properly configured bucket and access permissions |
| HCP Terraform / Terraform Enterprise | Manages state and orchestrates workspace operations remotely | Provides queuing and workspace-level execution controls; requires configuring appropriate workspace permissions |

Locking capabilities and details depend on the Terraform version and backend. Before choosing a backend, verify documentation for your pinned version, how locks are created, required permissions, lock lifetime, and procedures for handling abandoned locks.

## Example state locking configuration on Amazon S3

For Terraform versions supporting S3 lockfile, the backend can be configured as follows:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-iac-state"
    key          = "production/network/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

`use_lockfile = true` instructs the S3 backend to use a separate lockfile object to coordinate state access. A Terraform version supporting this feature is required. The identity running Terraform must have appropriate permissions for both the state object and the lockfile object; lacking permissions to create or delete the lockfile can cause operations to fail when acquiring or releasing locks.

The S3 backend also previously supported locking via DynamoDB using `dynamodb_table`. DynamoDB locking has been marked deprecated in newer Terraform versions; for existing systems, check upgrade guidance for your version and plan migration to lockfile when appropriate. Do not delete an active DynamoDB table before confirming all clients have switched to the same locking mechanism.

S3 versioning should be enabled on the state bucket to support restoring a prior version if state is updated erroneously. Versioning preserves object history; it does not replace state locking.

## Lock timeout and behavior when state is locked

If one process holds a lock, a subsequent process can wait for a specified duration. The wait duration can be configured with `-lock-timeout`:

```bash
terraform plan -lock-timeout=5m
terraform apply -lock-timeout=5m
```

A value of `5m` instructs Terraform to retry acquiring the lock for up to roughly five minutes before failing. Choose a timeout based on actual run times and how pipeline queues are organized. A longer timeout does not make an operation safer; it simply makes the process wait longer.

When receiving a lock error, check:

- Is another pipeline or user running plan/apply on the same state?
- Is that job active, queued, or already failed?
- Is a local process still holding a Terraform session?
- Did the backend experience network, permission, or service errors preventing lock release?
- Are jobs accidentally sharing the same state key?

If the other process is still running, wait for it to finish or coordinate the queue. Do not delete lockfiles, remove lock records, or run force-unlock just to push the current pipeline forward.

## Handling abandoned locks (stale locks)

A process can terminate abruptly due to power loss, runner termination, or system failure. Depending on the backend and locking mechanism, a lock may remain after the process is no longer active. This situation requires careful investigation.

### Verifying before unlocking

First, read the lock information provided by Terraform or the backend. Information typically includes the lock ID, creator, operation, Terraform version, timestamp, and state path. Next, inspect the CI system, runner host, and logs to confirm the process owning the lock has truly terminated.

Do not conclude a lock is stale just because it has existed for a long time. An apply can run long while resources take time to provision; a pipeline might be waiting on APIs or processing many resources. Unlocking while a process is still active can allow another process to write state concurrently.

### Using `terraform force-unlock` with control

Once you have confirmed the lock-holding process is no longer running and the lock did not release automatically, you can run:

```bash
terraform force-unlock LOCK_ID
```

Replace `LOCK_ID` with the exact ID of the lock to release. Only someone responsible for that state should perform this. This command removes the lock in the backend; it does not restore resources, repair state, or roll back cloud operations that already occurred.

After unlocking, run a full plan to reconcile state with infrastructure, determine how far the previous operation got, and address the remainder. If state shows signs of inconsistency, halt deployments and execute a reviewed recovery procedure.

Do not manually edit or delete lock metadata directly in the backend without understanding backend internals. Nor should you use `force-unlock` to bypass a lock actively used by another process.

## Why shouldn't locking be disabled?

Terraform has a `-lock=false` option for some commands. This option bypasses the state locking mechanism. It may allow a command to proceed when state is held, but it also removes the barrier against concurrent writes.

```bash
# Do not use in normal deployment workflows
terraform apply -lock=false
```

Consider disabling locking only during a special investigation when you fully understand the backend, guarantee no other process is accessing state, and have a specific recovery plan. In pipelines or multi-user environments, keep default locking enabled and resolve the root cause of lock contention.

## State locking in CI/CD

Remote backend locking is the protection layer on the state side. Pipelines should also coordinate work to avoid multiple jobs contending for the same state, reducing errors and wait times.

### Serializing write operations on the same state

CI/CD can use concurrency groups or queues keyed by state identity. The group key should be built from stable components such as backend, state key, and workspace—not merely branch name.

Conceptual example:

```text
Concurrency key:
  backend = s3://company-iac-state
  key     = production/network/terraform.tfstate
  workspace = default

Every job writing the same state shares one queue.
```

Operations such as apply, import, `state mv`, or others that can update state must be serialized per state. Plans with refresh may also need locks while reading/comparing; let the Terraform backend handle locking and configure pipelines around command behavior.

### Do not arbitrarily cancel a running apply job

Some CI platforms allow canceling an older job when a new job enters the same concurrency group. With apply, canceling a process mid-run can leave part of the operations complete and another part undone. Even though Terraform usually attempts to release the lock on exit, an abrupt stop still requires inspecting state and real infrastructure.

Queue apply runs on the same state or require operator confirmation before canceling an active job. If a job is canceled, the next run must generate a new plan based on current state; do not reuse an older plan without verification.

### Separate queues by state, do not lock the entire organization

Two independent states can be processed in parallel if they do not manage overlapping resources and have no deployment dependencies requiring coordination. Using a single global concurrency group can unnecessarily degrade throughput. Conversely, grouping by branch may fail to prevent two different branches from writing the same state.

Use backend and state identity as the coordination key. For root modules with dependencies via outputs or remote state, add system-level pipeline ordering because state locking does not automatically coordinate across multiple states.

## Locking is not a transaction and does not replace backups

A state lock prevents cooperating processes from writing concurrently. It does not turn an apply into an atomic transaction. If an apply succeeds in creating some resources and fails at a later step, changes that already occurred may persist. Terraform updates state according to execution progress and provider responses; after a failure, re-plan to understand the current state.

Locking also does not protect against configuration errors, accidental deletions, provider bugs, manual edits, or corrupted state. Therefore, combine it with:

- **State versioning or backups:** keep prior versions for investigation and recovery.
- **Encryption and access control:** state can contain sensitive data, so grant only required permissions.
- **Auditing:** record who or which pipeline read, wrote, and modified state.
- **Plan review:** inspect create, update, replace, and destroy actions before apply.
- **Recovery procedures:** define how to restore state and reconcile real infrastructure.

With S3, enabling bucket versioning is a useful measure. With other backends, use appropriate snapshot, versioning, or backup capabilities. Backups must be protected like primary state, and recoverability should be tested periodically.

## Recovery and verification after an interrupted run

If a job fails or stops mid-apply, follow this sequence:

1. Confirm the job has stopped and no other Terraform process is running against the state.
2. Check lock status; only force-unlock after confirming the lock is abandoned.
3. Read logs to see which operation started or completed last.
4. Run a full `terraform plan` with the right backend, workspace, provider, and inputs.
5. Reconcile real infrastructure with state and desired configuration.
6. If the plan shows sensible changes, review and apply through the normal workflow.
7. If state lost bindings or unmanaged resources exist, investigate before importing, moving, or editing state.
8. Confirm the subsequent plan shows no unexpected changes.

Helpful commands for inspecting state:

```bash
# List resource addresses in state
terraform state list

# View details of an address
terraform state show aws_instance.web

# Pull current state to back up safely
terraform state pull > state-backup.json
```

The `state-backup.json` file can contain sensitive data. Store it in an encrypted location, restrict read permissions, and do not commit it to a repository. Only use `terraform state push` or state-editing commands with a clear plan, backup, and review; overwriting a newer state with an older version can erase valid updates.

## Example workflow: two pipelines sharing one state

Suppose pipelines `network-deploy` and `network-maintenance` both update the `production/network` state.

```text
Network deployment request       Network maintenance request
          |                                  |
          v                                  v
       Pipeline A                         Pipeline B
          |                                  |
          +---------------+------------------+
                          v
               Queue by state key
                          |
                  A acquires lock first
                          |
                  A plan / apply
                          |
                  A releases lock
                          |
                  B acquires lock next
                          |
                  B plan / apply
                          |
                  B releases lock
```

Pipeline B should not reuse a plan generated before A applied. After acquiring the lock, B needs to generate or verify a plan based on current state. If objectives or inputs changed, B must create a new plan and request review per procedure.

If Pipeline B only reads data from another state, use published output interfaces and appropriate read permissions. B does not need write access to A's state just to retrieve a network ID.

## Common errors and troubleshooting

| Symptom | Possible cause | Troubleshooting approach |
|---|---|---|
| `Error acquiring the state lock` | Another process is holding the lock | Identify owner and job; wait in queue or coordinate the active process |
| Lock persists after job failure | Runner stopped or lost connectivity before releasing lock | Confirm no process remains; only then consider `force-unlock` |
| Pipelines continuously waiting for lock | Many jobs targeting same state or old job running too long | Serialize by backend/key/workspace and tune timeout reasonably |
| Two pipelines still overwrite state | One pipeline uses a different backend/key or bypassed locking | Standardize backend/state key and keep locking enabled; audit overlapping state ownership |
| Terraform does not lock despite remote backend | Backend unsupported, locking not enabled, or misconfigured | Check backend type, Terraform version, and lock configuration |
| Unable to release lock | Missing permissions to delete lockfile/lease or backend error | Check permissions and backend logs; do not delete metadata manually without verification |
| Apply canceled mid-run | Job canceled or runner lost connectivity | Check processes, locks, state, and resources; generate a new plan before continuing |
| State diverges after using multiple tools | Another tool modified the same resource or state | Establish one owner, use exchange interfaces, and align change workflows |

## State locking design and operation checklist

Before putting a root module into CI/CD, verify:

- Does the backend support state locking and is that feature enabled?
- Does the pinned Terraform version support the configured locking mechanism?
- Do all users and pipelines use the same backend, key, and workspace for the same state?
- Do backend permissions allow creating, reading, and releasing locks properly?
- Does CI/CD serialize write operations by state rather than by branch?
- Are apply jobs protected from arbitrary cancellation while running?
- Is the lock timeout suited to operation durations and queues?
- Does the lock error procedure identify the owner before waiting or unlocking?
- Is `force-unlock` restricted to cases where the old process is confirmed terminated?
- Is `-lock=false` avoided in routine deployments?
- Does state have versioning/backups, encryption, and restricted read/write permissions?
- After a failure or targeted operation, is a new full plan generated to reconcile?
- Is each resource ensured to be managed by only one primary state?
- Is state restoration from backup tested periodically?

State locking is an essential coordination mechanism when multiple people or pipelines operate a Terraform configuration. When the backend locks the right state, CI/CD serializes writes, permissions are scoped properly, and recovery procedures are prepared in advance, teams reduce the risk of lost updates and state drifting out of sync with infrastructure. Locking must be paired with backups, auditing, and plan review to protect the entire infrastructure management lifecycle.
