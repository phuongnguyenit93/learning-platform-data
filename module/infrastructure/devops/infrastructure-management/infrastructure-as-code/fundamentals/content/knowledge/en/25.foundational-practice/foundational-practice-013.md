# Testing State Recoverability and Full Teardown of Lab Resources

An IaC workflow is trustworthy only when a team can both recover resource management after a state incident and cleanly tear down test resources once work concludes. These two capabilities are related yet distinct: state is the record linking configuration to real resources; cloud resources and their data have lifecycles of their own.

If state is lost, infrastructure may keep running while Terraform no longer knows which resource addresses correspond to which objects. If you merely delete state to clean an environment, real resources stay alive and keep accruing charges. Conversely, restoring an old state snapshot without reconciling infrastructure can cause plans to propose creating, replacing, or deleting the wrong resources.

This lab walks through building a sandbox environment, backing up state, rehearsing recovery, re-verifying links to remote resources, creating a destroy plan, and confirming all test resources are decommissioned. The goal is generating evidence for both recoverability and clean teardown.

## 1. Distinguishing State Recovery, Data Recovery, and Service Recovery

Before practicing, distinguish three recovery layers:

| Layer | What gets recovered? | Example |
|---|---|---|
| State recovery | Management records of the IaC tool | Restoring state so Terraform recognizes resource addresses and remote IDs |
| Data recovery | Business data stored inside resources | Restoring databases, objects, volumes, or snapshots |
| Service recovery | Serving capability of the system | Rebuilding networks, compute, identity, apps, and routing |

Restoring state does not recreate a deleted database. Restoring a database does not automatically fix state. Rebuilding compute does not guarantee applications can reach databases or DNS.

A state recovery drill must preserve cloud resources while testing state. A data recovery drill must use backups or snapshots and validate data integrity. A service recovery drill must verify dependency order so the entire service functions again.

## 2. Lab Objectives and Scope

Upon completion, learners can:

- Identify the right backend, workspace, state key, account, and region.
- Create and protect a state backup before making changes.
- Restore state within an isolated environment.
- Inspect lineage, serial, resource addresses, and remote identities.
- Use refresh-only plans to detect differences between state and real resources.
- Distinguish resources missing from state from resources deleted in the cloud.
- Generate a destroy plan and review before tearing down.
- Handle leftover resources after a failed destroy.
- Verify cloud inventory, state, costs, and data post-cleanup.

The lab must run in an approved sandbox or test account. Never use production state, production credentials, live databases, or customer data to simulate losing state or destroying all resources.

## 3. Preparing the Sandbox Environment

Select an independently scoped environment:

- Dedicated test account or project if possible.
- Approved region.
- Dedicated workspace and state key.
- IAM role restricted to sandbox permissions.
- State backend with encryption and proper access controls.
- Budget or cost alerts.
- Naming conventions and tags identifying lab resources.
- Time-to-live (TTL) and owner accountable for cleanup.

Example tag set:

| Tag | Sample value | Purpose |
|---|---|---|
| `Environment` | `lab` | Identifies test environment |
| `Owner` | `platform-training` | Accountable team |
| `Purpose` | `state-recovery-practice` | Rationale for creation |
| `ManagedBy` | `terraform` | Management tool |
| `ExpiresOn` | `2026-12-15` | Teardown deadline |

Replace the expiration date with the actual lab session date. Tags assist inventory and cleanup yet do not auto-delete resources; enforce TTL and owner checks procedurally.

Before running commands, verify cloud identity, region, workspace, and backend. Never rely on terminal prompts or folder names to assume you are in the sandbox.

General check commands:

~~~bash
terraform version
terraform workspace show
terraform state list
terraform providers
~~~

With cloud CLIs, run the provider's identity command to confirm the active account/project. Never print tokens, secrets, or credentials into logs.

## 4. Separating State Backend from Test Resources

The state backend stores management records. If the backend itself is created and managed by the very state under test, a full destroy could delete the state store before cleanup or recovery completes.

For this lab, keep the backend in a separate foundational layer or use a local backend inside the sandbox. Never place the state storage bucket and lab resource bucket inside the same destroy lifecycle.

If using a remote backend:

- Verify bucket/container, key, workspace, and region.
- Enable versioning or state history mechanisms if supported.
- Enable encryption and restrict read permissions.
- Enable locking or concurrent-write prevention per backend.
- Confirm the provider's supported state version restoration steps.
- Deny backend deletion rights to workload cleanup roles.

If using a local backend for a personal lab, state sits in the root configuration's state file. Protect backup files and never commit them to repositories.

## 5. Creating a Simple Sandbox Resource

The example uses an empty S3 bucket to demonstrate bindings between state and remote resources. Real-world configurations require globally unique bucket names, approved regions, and pinned provider versions.

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

variable "region" {
  type = string
}

variable "lab_bucket_name" {
  type        = string
  description = "Unique name for the practice bucket"
}

provider "aws" {
  region = var.region
}

resource "aws_s3_bucket" "lab" {
  bucket = var.lab_bucket_name

  tags = {
    Environment = "lab"
    Owner       = "platform-training"
    Purpose     = "state-recovery-practice"
    ManagedBy   = "terraform"
  }
}
~~~

This is a sample resource. Do not put business objects into the bucket. If your organization uses another resource for labs, pick one that is low-cost, safely deletable, and holds no retained data.

Initialize and check configuration:

~~~bash
terraform init
terraform fmt -check
terraform validate
terraform plan
~~~

Read the plan to confirm only the intended test resource is created. Then apply via approved workflow:

~~~bash
terraform apply
~~~

Record the bucket name, region, resource address, remote ID, and creation time. Never use a live resource managed by another system as a test target.

## 6. Inventorying State After Creating Resources

After apply, list resources in state:

~~~bash
terraform state list
terraform state show aws_s3_bucket.lab
~~~

Verify:

- Resource address matches configuration.
- Remote ID or bucket name matches the newly created resource.
- Provider and region are right.
- State belongs to the right workspace/backend.
- Zero out-of-scope resources appear.
- Key attributes read back cleanly from the provider.

You can save `state pull` output to a secured backup file. State may contain secrets or sensitive data; protect this file like a credential and never push it to Git, public issues, or CI logs.

## 7. Creating and Protecting a State Backup

Create a state copy before the drill:

~~~bash
terraform state pull > state-before-recovery.json
~~~

With remote backends, beyond this export, know how to restore object/state versions per backend guidance. State storage versioning and manual exports complement each other.

A backup needs metadata:

- Backend and state key.
- Workspace.
- Account/project and region.
- Commit or configuration version.
- Backup timestamp.
- Terraform/OpenTofu version.
- Operator.
- Drill purpose and scope.

Never rename or overwrite backups in ways that obscure version identification. Store copies in an encrypted location with restricted read access and clear retention.

### Validating the Backup

A backup is only useful if it can be read and accurately identifies state. In a test environment, validate JSON integrity and key metadata without printing the full state contents to terminals or logs.

Cross-check details including:

- **Lineage:** unique history identifier of the state.
- **Serial:** monotonically increasing state version number.
- **Resource addresses.**
- **Provider configurations.**
- **Remote IDs.**
- **Corresponding workspace and backend.**

Never hand-edit state JSON just to "make the plan pass." For recovery, use mechanisms supported by your backend and Terraform version.

## 8. Rehearsing State Recovery in an Isolated Environment

Two common rehearsal approaches exist:

**Approach A — Local backend:** create a copy of the root configuration and state in a dedicated lab directory. After backing up, simulate the state file disappearing from its location, then restore the backup back into the local backend path. Do this only when Terraform is not running and no other process writes state.

**Approach B — Remote backend:** use a state key or workspace reserved for drills, create a backup version, then restore via the backend's versioning/state recovery feature. Never roll back a production state key for testing.

With the default local backend, the state file is usually `terraform.tfstate` in the root directory. In the sandbox, copy the backup, rename the current file to simulate state loss, then restore the backup into place. Actual filenames and paths depend on backend configuration.

With remote backends, no universal restore command exists across all vendors. Some backends expose object history or dedicated state versions; use official mechanisms and confirm the right workspace/key before restoring.

### Rehearsal Sequence

1. Halt apply jobs and other Terraform processes on the lab state.
2. Confirm the right workspace, backend, and state key.
3. Save a copy of the current state so you can revert if needed.
4. Select the backup recorded in the previous step.
5. Perform the restore via the matching local or backend mechanism.
6. Confirm state is readable and lineage/serial are valid.
7. Verify resource addresses and remote IDs.
8. Run a refresh-only plan.
9. Inspect any discrepancies between state and cloud.
10. Run a normal plan to see Terraform's projected actions.
11. Apply only if necessary, reviewed, and within lab scope.

Never perform a restore while another apply is running. If the backend holds a lock, resolve the lock cause procedurally; never delete locks just to rush ahead.

## 9. Understanding Lineage, Serial, and Stale State Risks

Terraform uses state metadata to guard against unsafe state writes. Lineage distinguishes state histories; serial tracks version order. When pushing an older state or a state from another lineage, Terraform may reject it to avoid overwriting newer state.

`terraform state push` is an advanced operation that can write state into a backend. Its `-force` flag can bypass certain lineage/serial checks and overwrite valid state. Never use `-force` as a routine fix.

If a backup was taken prior to a recent apply, restoring that backup can leave state unaware of newer resources. In that case:

- Do not apply immediately.
- Reconcile state against cloud inventory.
- Identify resources created or changed after the backup timestamp.
- Import existing resources missing bindings where appropriate.
- Handle resources present in state yet deleted in reality.
- Generate a new plan and review before any writes.

A state file with a higher serial is not automatically the right one; inspect timestamp, lineage, remote identities, and operation history.

## 10. Refresh-Only Plan After Recovery

After restoring state, run:

~~~bash
terraform plan -refresh-only
~~~

A refresh-only plan assesses differences between state and attributes read by the provider from current resources. It does not replace a normal plan and does not restore data.

If the refresh-only plan shows the bucket still exists and attributes align, that signals the state binding recovered cleanly. If the resource no longer exists or IDs mismatch, stop and investigate.

Next, run a normal plan:

~~~bash
terraform plan
~~~

A normal plan reveals whether desired configuration triggers updates, replacements, creates, or destroys. For a drill checking pure state recovery, you expect zero unexpected infrastructure edits.

Never apply solely to clean up a plan without understanding the cause. If the plan proposes destroy/create, inspect workspace, provider, account, region, state lineage, remote IDs, and configuration first.

## 11. When to Import or Reconcile Resources

If a real resource exists yet state lacks a binding, Terraform may propose creating a new resource. Depending on resource type, creation may fail due to existing names or create a duplicate object.

You may need to import the existing resource into the proper Terraform address. Importing only adds the state binding; it does not complete configuration or guarantee a clean follow-up plan.

If state holds a resource address yet the cloud resource was deleted, refresh detects the missing resource and a normal plan may propose recreating it. That may be right if configuration expects the resource to exist, yet requires review against recovery goals.

Never use `terraform state rm` to delete cloud resources. This command removes only the state binding. Real resources stay alive and keep accruing charges.

## 12. Preparing Full Teardown of Lab Resources

Once the state recovery drill completes, determine exact cleanup scope.

Build an inventory from multiple sources:

- `terraform state list` and `state show`.
- Resource graphs or plans.
- Cloud console/CLI inventory filtered by tags and account.
- Resources created via scripts, consoles, or tools outside Terraform.
- Supporting services like log groups, snapshots, IPs, NATs, load balancers, and backups.

Some resources are created indirectly by providers or cloud services; they may not appear as standalone resources in state. Some out-of-IaC resources might share tags or naming prefixes. Confirm ownership before deleting.

### Confirming Target Environment

Before generating a destroy plan, re-confirm:

- Sandbox account/project.
- Region.
- Workspace.
- Backend and state key.
- Repository and commit.
- Lab resource names.
- Owner and cleanup deadline.
- Zero production or shared service resources in state.

Use clear naming patterns such as `lab-<team>-<date>-<random>` and a `Purpose` tag for differentiation. Never rely solely on names; verify real IDs.

## 13. Generating and Reviewing the Destroy Plan Before Execution

Never run raw destroy commands in risky environments without previewing the plan. Create a saved destroy plan:

~~~bash
terraform plan -destroy -out=cleanup.tfplan
terraform show cleanup.tfplan
~~~

Inspect the entire plan and confirm:

- Every listed resource belongs to the lab.
- Zero state keys, backends, or shared resources are deleted.
- Zero databases, buckets, volumes, or backups needing retention appear.
- Zero out-of-scope DNS, IAM, KMS keys, or foundational networks appear.
- Dependencies tear down in sensible order.
- Zero resources are missed due to being outside state.
- Impact and cost of leftover resources are reviewed.

If out-of-scope resources appear in the plan, stop. Never strip resources out of a plan blindly without confirming their owner.

Once reviewed and authorized, apply the exact saved plan:

~~~bash
terraform apply cleanup.tfplan
~~~

If state changes invalidate the saved plan, Terraform may reject it. Inspect state and inventory, generate a new destroy plan, and review again. Never force an old plan.

## 14. Understanding Destroy Blockers

Destroy can be blocked or fail because:

- A resource carries `lifecycle.prevent_destroy`.
- Database deletion protection remains enabled.
- A bucket still holds objects or object versions.
- Snapshots/backups carry retention or legal holds.
- A KMS key is actively in use or pending deletion scheduling.
- A volume still has active attachments.
- A security group or subnet still has dependencies.
- A resource is managed by another state or tool.
- The IAM role lacks delete permissions.
- API rate limits or transient service outages occur.

These are not reasons to strip protections in bulk. Identify the resource, owner, dependencies, and retention rules first. If the resource genuinely requires decommissioning, adjust protections in a separately reviewed step, back up data, and obtain appropriate approval.

Never delete state backends, state backups, or KMS keys merely to push cleanup through. They may be required for audits, recovery, or decrypting retained data.

## 15. Handling Partial Destroy Failures

A destroy apply can delete some resources and fail on others. State normally updates for operations Terraform recorded, yet actual status must be verified before re-running.

Procedure:

1. Save logs and the cleanup plan artifact.
2. Identify succeeded vs. failed operations.
3. Run `state list` and `state show`.
4. Check cloud inventory to verify which resources remain.
5. Diagnose cause: dependency, retention, permission, quota, or API.
6. Fix root cause in configuration or permissions per workflow.
7. Generate a fresh destroy plan.
8. Review all remaining actions.
9. Apply the new plan.
10. Repeat checks until all in-scope resources are handled.

Never re-run an old saved destroy plan after part of the infrastructure has been deleted. The old plan reflects state and actual infrastructure prior to the failed run.

## 16. Out-of-State Resources and Leftovers

Terraform destroys only resources managed by its state/configuration within plan scope. Resources created manually, via scripts, or spawned by other services may remain behind.

Examples:

- Elastic IPs or public IPs allocated out of band.
- Manually taken snapshots.
- Log groups auto-created by applications.
- Residual objects or versions inside buckets.
- NAT gateways or load balancers from another stack.
- DNS records managed by another team.
- Backup vaults or recovery points under retention.
- Detached yet undeleted volumes.
- Images or artifacts produced by pipelines.

Use cloud inventory, tags, audit logs, and billing to locate these objects. Identify the owner and authoritative tool before deleting. If a resource belongs to another system, ask its owner to handle it or use that system's cleanup workflow.

Never use `state rm` as a cleanup step. It merely makes Terraform forget the resource; it makes zero API calls to delete the actual object.

## 17. Verifying Full Cleanup Completion

Cleanup is finished only when both state and the real environment are verified.

### Checking Terraform State

~~~bash
terraform state list
terraform plan
~~~

An empty `state list` indicates zero managed resources remain in the active root. A clean normal plan indicates configuration and state propose no actions, yet neither proves the cloud account holds zero resources outside state.

### Checking Cloud Inventory

Search by account, region, owner, tags, and naming prefixes. Check resource types liable to incur ongoing charges:

- Compute instances, nodes, and container services.
- Block volumes, file systems, and object storage.
- Snapshots, backups, and recovery points.
- NAT gateways, load balancers, public IPs, and private endpoints.
- Databases, replicas, and proxies.
- Log groups, metrics, traces, and artifacts.
- DNS, certificates, secrets, and KMS keys.
- Network interfaces and dependent resources.

Billing data carries lag. Record the cleanup timestamp and re-verify costs/billing after an appropriate billing cycle update.

### Checking Data and Protections

Confirm no retained data was deleted by mistake, drill backups conform to policy, state backups stay secured, and required encryption keys remain intact. If the lab requires deleting backups too, ensure an explicit decision and compliant retention rules exist.

## 18. When Is It Safe to Delete State Backends and Workspaces?

Never delete a state backend before:

- The destroy plan has completed.
- Cloud inventory confirms in-scope resources are decommissioned.
- Out-of-state resources are handled by owners.
- Residual costs have been reviewed.
- Backups and recovery evidence are stored per requirements.
- The owner confirms the environment can retire.

If a state backend serves multiple workspaces or modules, never delete the backend just because one lab finished. With local backends, archive or delete the lab state file per policy once zero resources remain and evidence retention rules allow.

An empty state remains valuable during verification. Keeping it until cleanup is confirmed proves Terraform managed and tore down the exact intended scope.

## 19. Sample Recovery and Cleanup Runbook

A concise runbook can cover two sections.

### State Recovery

1. Halt writers and apply pipelines.
2. Confirm backend, key, workspace, and account.
3. Back up current state.
4. Choose backup with proper lineage, serial, and timestamp.
5. Restore via backend-supported mechanism.
6. Verify resource addresses and remote identities.
7. Run refresh-only plan.
8. Run normal plan and review.
9. Reconcile/import if needed.
10. Record outcomes and re-enable pipeline.

### Full Cleanup

1. Confirm sandbox, owner, and resource inventory.
2. Check backups, retention, and resource protections.
3. Generate destroy plan saved as an artifact.
4. Review every resource and dependency.
5. Apply the exact saved destroy plan.
6. Handle partial failures with a fresh plan.
7. Check `state list`.
8. Check cloud inventory and out-of-state resources.
9. Reconcile costs after billing lag.
10. Store evidence and close environment per policy.

~~~mermaid
flowchart TD
    A["Create sandbox and resources"] --> B["Back up state"]
    B --> C["Rehearse state restore"]
    C --> D["Check lineage, serial, IDs"]
    D --> E["Refresh-only and normal plan"]
    E --> F["Confirm state recovery"]
    F --> G["Inventory lab resources"]
    G --> H["Create and review destroy plan"]
    H --> I{"Matches full lab scope?"}
    I -->|No| J["Stop and confirm owner"]
    J --> G
    I -->|Yes| K["Apply saved destroy plan"]
    K --> L["Check state and cloud inventory"]
    L --> M{"Lab resources remain?"}
    M -->|Yes| N["Investigate and create new cleanup plan"]
    N --> K
    M -->|No| O["Reconcile cost and store evidence"]
~~~

## 20. Evidence to Retain After the Lab

Outcomes should not be just a "success" message. Save a reviewable evidence bundle:

| Evidence | Required contents |
|---|---|
| Lab scope | Account, region, workspace, state key, and owner |
| State backup | Timestamp, lineage, serial, and secure storage location |
| Recovery record | Restored state version and operations performed |
| Resource identity | Addresses and remote IDs before/after recovery |
| Refresh/normal plan | Outcomes and resolved discrepancies |
| Destroy plan | Artifact, reviewer, approval, and deletion scope |
| Apply result | Logs and cleanup timestamp |
| Final inventory | Verification result confirming remaining resources |
| Cost check | Reconciliation timestamp and residual charges |
| Lessons learned | Errors, recovery duration, and improvement actions |

Never store sensitive state or plans in public locations just to produce evidence. Store metadata, checksums, redacted logs, and links to artifacts inside an access-controlled repository.

## 21. Lab Evaluation Criteria

Use this checklist to evaluate completion:

- [ ] Sandbox account/project, region, workspace, and backend verified.
- [ ] State backup created and secured.
- [ ] Lineage, serial, resource addresses, and remote IDs identified.
- [ ] Restore drill performed in an isolated environment.
- [ ] Refresh-only plan shows zero unexplained diffs.
- [ ] Normal plan shows zero unexpected creates/destroys.
- [ ] Destroy plan contains only test resources.
- [ ] Saved destroy plan reviewed before applying.
- [ ] No needed backends, backups, or keys deleted.
- [ ] `state list` and cloud inventory inspected.
- [ ] Out-of-state resources handled by owners.
- [ ] Residual costs reconciled after billing lag.
- [ ] Recovery and cleanup evidence saved.

If a criterion is unmet, document the cause and owner. Never mark completion merely because Terraform returned exit code 0.

## 22. Common Mistakes

**Confusing state recovery with data recovery.** Restoring state restores only management bindings, not lost data. Data backups and state need separate procedures.

**Testing restore on production.** An old state version can drop tracking for newer resources or create destructive plans. Rehearse in a sandbox with dedicated backends and resources.

**Restoring state without stopping writers.** Another apply can overwrite state mid-restore. Freeze pipelines and enforce locking first.

**Using `state push -force` to bypass serial errors.** Force can overwrite newer state and break bindings. Verify lineage, serial, and use backend recovery mechanisms.

**Assuming empty `state list` means the cloud is clean.** Out-of-state resources remain alive and incur costs. Inspect cloud inventory by account, region, tags, and owner.

**Using `state rm` to delete resources.** This removes only the binding. Destroy via the authoritative tool or proper cleanup workflow.

**Applying destroy without review.** Risks deleting databases, buckets, backups, or shared resources. Generate a saved destroy plan and check every resource.

**Deleting the backend before cleanup finishes.** Loses state and evidence while resources remain live. Retain the backend until inventory confirms completion.

**Overlooking supporting resources.** IPs, NATs, snapshots, logs, and detached volumes keep billing. Run inventory and cost checks post-cleanup.

**Equating backup job success with restore success.** Only a restore rehearsal verifies accessibility, decryption, and usability of state/data.

**Re-running an old destroy plan after partial failure.** State and infrastructure may have shifted. Check actual state and generate a new plan.

**Removing `prevent_destroy` or deletion protection in bulk.** Protections may guard critical data. Remove per resource with owner, backup, and approval.

## 23. Takeaways

State recoverability and resource teardown are twin pillars of responsible IaC operations. State backups must be protected, restorable, and reconciled against remote identities. Post-restore, refresh-only plans and normal plans catch discrepancies before applying. Cleanup requires thorough inventory, reviewed destroy plans, partial-failure handling, and verifying cloud inventory outside state.

Practice inside a sandbox, keep backends separate from test resources, never use force to bypass state checks, never confuse `state rm` with destroy, and never delete backups or keys still needed. Close an environment only once state, cloud inventory, data, costs, and evidence are all verified. Rehearsing this workflow periodically gives teams proof they can both restore management control and cleanly tear down test resources without impacting other systems.
