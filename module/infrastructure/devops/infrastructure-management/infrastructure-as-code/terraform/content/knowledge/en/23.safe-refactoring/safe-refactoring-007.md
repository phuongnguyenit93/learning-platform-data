# Splitting or Merging State With Locking, Backups, and Step-by-Step Verification

## 1. Why Split or Merge Terraform State?

Terraform state records the infrastructure objects managed by a root module. As systems grow, initial state boundaries may no longer fit team structure, access permissions, deployment cadence, or resource lifecycles.

**State split** is moving a subset of resources from a current state to another state to establish independent management boundaries.

**State merge** is moving resources from multiple states into a single shared state when components need to be managed together.

Common reasons include:

- Separating production from development to restrict permissions and blast radius.
- Separating networking foundation from workloads so two teams can deploy on independent schedules.
- Moving resources into a new root module after repository restructuring.
- Merging small states that create excessive coordination steps and operational dependencies.
- Transferring ownership from one team to another.
- Adjusting state boundaries for security, compliance, or approval workflow requirements.

Splitting or merging state alters the relationship between resource addresses and states. It does not inherently create, update, or delete resources in the cloud. Done incorrectly, Terraform may think resources vanished from the old state and need recreation in the new state, or propose deleting real resources when configuration and state fall out of sync.

Therefore, every state boundary change requires planning, locking concurrent operations, backups, address verification, mapping confirmation, and a full plan before resuming deployments.

## 2. Distinguishing Configuration Changes From State Boundary Changes

Three different things often happen simultaneously during a refactor:

| Action | What Changes | Example |
|---|---|---|
| Configuration refactor | Organization of HCL and modules | Moving a resource from root module into a child module |
| Address move | Resource address within the same state changes | `aws_instance.app` to `module.application.aws_instance.app` |
| State split/merge | Resource moves between two independent states | Moving a VPC from workload state to network state |

An address change within the same state can be declared with a `moved` block or performed via `terraform state mv`. However, when a resource must move to a different state, changing the address in HCL alone is not enough. State mappings must be transferred through an appropriate workflow.

Do not confuse `moved` blocks with a state splitting mechanism. Moved blocks help Terraform understand old and new addresses within the same state lineage. They do not automatically transfer resources to another independent backend or workspace.

## 3. Choosing State Boundaries Before Operating

Do not split state just because an HCL file got too long, or merge just because there are many states. State boundaries should reflect ownership and operational lifecycle.

Criteria to consider:

- **Ownership:** which team is responsible for changes and incident response?
- **Lifecycle:** are resources typically created, upgraded, and destroyed together?
- **Deployment cadence:** do they need to deploy on independent schedules?
- **Security boundary:** are different access permissions required?
- **Blast radius:** what scope could a mistake or misoperation affect?
- **Dependency:** do states need to read each other's outputs, and could relationships create circular dependencies?
- **Recovery:** can teams recover parts independently?

For example, a VPC shared across multiple workloads may belong in a network foundation state. Applications consume the VPC ID and subnet IDs via outputs or a data-sharing mechanism. This creates clear ownership boundaries, though pipelines must ensure networking deploys before workloads.

Conversely, resources with tightly coupled lifecycles, always changed together and owned by the same team, may belong in the same state.

## 4. How Splitting State Changes the Dependency Graph

Terraform builds a dependency graph within the scope of a single run/root module. When splitting resources into another state, the graph is no longer a unified graph across both runs.

Initial example:

~~~mermaid
flowchart TD
    VPC["VPC"] --> SUBNET["Subnet"]
    SUBNET --> APP["Application instance"]
    APP --> DNS["DNS record"]
~~~

After separating network state from application state:

~~~mermaid
flowchart TD
    subgraph Network state
      VPC["VPC"] --> SUBNET["Subnet"]
      OUT["Outputs: VPC ID, subnet IDs"]
    end
    subgraph Application state
      IN["Inputs: VPC ID, subnet IDs"] --> APP["Application instance"]
      APP --> DNS["DNS record"]
    end
    OUT -. "pipeline / remote state / catalog" .-> IN
~~~

Dependencies previously expressed by resource references within the same graph become an interface between two states. Clearly design shared data, deployment ordering, and how to handle output changes.

You can use platform state outputs, data sources, remote state, or an appropriate catalog/service discovery mechanism. Share only necessary values; do not use remote state as an ad-hoc channel for passing secrets.

Once states are independent, Terraform does not automatically guarantee state A applies before state B. Pipelines or operational procedures must orchestrate that order.

## 5. What Must Be Prepared Before Splitting or Merging

Before making changes, build a handoff table for each resource:

| Information | Details to Determine |
|---|---|
| Source state | Current backend, workspace, and state key |
| Destination state | New backend, workspace, and state key |
| Source address | Current resource address |
| Destination address | Resource address after transfer |
| Remote identity | Actual resource ID |
| Configuration owner | Which root module will contain the resource block |
| Provider | Provider source, alias, account/project/region |
| Dependencies | Required resources/outputs on both sides |
| Lifecycle | Delete, replace, prevent_destroy, and retention rules |
| Reviewer | Approver for the state change |

Also identify:

- All relevant root modules and workspaces.
- Active plan/apply pipelines.
- Who holds write permissions for source and destination states.
- Locking mechanisms for each backend.
- Backup and restore procedures.
- Post-cutover verification steps.
- Rollback plan if mappings or plans are incorrect.

Do not start with state commands before knowing which resources are moving and who will manage them afterward.

## 6. Locking State and Freezing Pipelines

State locking prevents concurrent Terraform operations from writing to the same state when the backend supports locking. However, splitting or merging involves at least two states. Locking one state does not create an atomic lock across both states.

A Terraform command typically acquires a lock for the duration of execution and releases it upon completion. You cannot assume that because one command just finished, the state remains locked for the next step.

Therefore, combine:

1. **Maintenance window or freeze:** pause automated plan/apply pipelines and ask users not to modify either state.
2. **Backend locking:** keep default locking enabled for every state-manipulating command.
3. **Orchestration lock:** if the CI/CD platform supports it, lock jobs or environments to prevent two migration workflows from running concurrently.
4. **Owner confirmation:** notify consuming teams and those with state write permissions.
5. **Resume control:** only re-enable pipelines after both source and destination are verified.

Do not disable locking with `-lock=false` to speed up operations. You can use `-lock-timeout` to wait for a lock for a specified duration:

~~~bash
terraform plan -lock-timeout=5m
~~~

Supported locking options may vary by command and version; check help output for the specific command. The key principle is never bypassing lock protection during state-writing operations.

## 7. Backing Up Both Source and Destination State

Before making changes, take snapshots of all involved states. For supported backends, enable backend-side versioning or snapshots for additional recovery capability.

Current snapshots can be pulled via:

~~~bash
terraform state pull > source-before.tfstate
terraform state pull > destination-before.tfstate
~~~

Run both commands in their corresponding root modules/workspaces/backends. Do not use a single shared backup filename for both states, as that will overwrite snapshots.

State can contain passwords, tokens, private keys, connection strings, and other sensitive attributes. Snapshots must be stored in a protected location, access-restricted, encrypted, and given a clear retention period. Do not commit state backups to Git or expose them in public artifacts/logs.

Record metadata to identify snapshots:

- Root module and workspace names.
- Backend and state key.
- Creation timestamp.
- State lineage and serial if inspected.
- Operator and migration objective.
- Secure backup location.

A state backup is not an infrastructure backup. It only protects Terraform's management metadata; if a cloud resource is deleted or database data is lost, a state snapshot cannot restore that object.

## 8. Understanding Lineage and Serial Before Moving State

State includes metadata that helps Terraform protect consistency:

- **Lineage:** identifier of a state lineage.
- **Serial:** sequence number of snapshots within that state lineage.

When writing state, Terraform may reject a snapshot with a mismatched lineage or older serial to prevent overwriting newer data.

When splitting/merging, retain backups and understand source/destination states. Do not manually edit `lineage`, `serial`, or other JSON fields to force an operation to succeed.

`terraform state push` performs safety checks when writing state, but it is not a tool for arbitrarily merging two states. The force option can bypass protections and lose mappings if misused. Do not use `terraform state push -force` as a default step in a split/merge workflow.

If state recovery is needed, use backend restore procedures or an organization-approved state workflow, verify lineage/serial, and ensure no concurrent writes are occurring.

## 9. Splitting or Merging Local State With terraform state mv

For local state files, `terraform state mv` supports moving resources between two state files using `-state` and `-state-out`.

Example moving a resource from `source.tfstate` to `destination.tfstate`:

~~~bash
terraform state mv \
  -state=source.tfstate \
  -state-out=destination.tfstate \
  'aws_instance.web' \
  'aws_instance.web'
~~~

Source and destination addresses can be identical because they belong to two different state files. If you need to change the address while moving, specify the new destination address:

~~~bash
terraform state mv \
  -state=source.tfstate \
  -state-out=destination.tfstate \
  'aws_instance.web' \
  'module.application.aws_instance.web'
~~~

The command moves state mappings; it does not create or delete the EC2 instance. However, source and destination configurations must still be adjusted to reflect the new ownership.

These state file options are meant for local state files. Do not assume the same syntax can write directly across two remote backends. For remote backends, use a controlled import/removal workflow or migration mechanisms supported by the backend and Terraform.

Before running on real state:

- Practice on backup copies in a test environment if possible.
- Verify exact source and destination files.
- Check resource addresses.
- Ensure destination has no conflicting mapping.
- Keep backups before and after the command.
- Inspect state after the move and run plan with the right configuration.

## 10. Splitting Remote State Using import and state rm

For two remote backends or two independent workspaces, a common handoff approach is importing the resource into the destination and then removing the mapping from the source with `terraform state rm`. This is a multi-step, non-atomic workflow; freeze both states throughout the entire cutover.

Example:

- Source state manages `aws_instance.web`.
- Destination state will manage `module.application.aws_instance.web`.
- The remote object remains EC2 instance `i-0123456789abcdef0`.

Before cutover, prepare the destination resource configuration and import block:

~~~hcl
import {
  to = module.application.aws_instance.web
  id = "i-0123456789abcdef0"
}
~~~

Conceptual workflow:

1. Freeze pipelines and manual operations across both workspaces.
2. Back up source and destination states.
3. Update destination configuration to describe the incoming resource.
4. Update source configuration so the resource is no longer declared after the transfer.
5. Run plan in destination and confirm the exact import target.
6. Apply only after reviewing the entire plan; ensure no unintended updates/replacements/deletions accompany the import. If other changes appear, separate them into an independent review decision before applying.
7. While still frozen, verify destination state holds the right resource address and remote ID.
8. Remove the old mapping from source state using `terraform state rm`.
9. Run full plans for both source and destination.
10. Resume pipelines only once dual ownership is eliminated and both plans are clean.

CLI command to remove the mapping from source after destination has adopted and verified the resource:

~~~bash
terraform state rm 'aws_instance.web'
~~~

This command only deletes the mapping from state; it does not delete the EC2 instance. However, if the resource block remains in the source configuration, the next plan may propose creating a new instance. Therefore, move or remove the resource block from the source configuration within the same refactor change.

During the brief window between destination import and source `state rm`, the same remote object may appear in both states. Do not run plan/apply or allow automated pipelines during this window. Once the source mapping is removed, verify only the destination manages that object.

## 11. Why Not Use state push to Merge Arbitrarily?

A state file is not a JSON collection you can combine by concatenating `resources` arrays. State also holds lineage, serial, provider metadata, instance data, and other internal structures.

If you take state A and state B and splice their JSON manually:

- You can create duplicate resource addresses.
- You can lose metadata or dependency information.
- You can mix invalid lineage and serial values.
- You can create duplicate mappings for the same remote object.
- You can render state unreadable by Terraform or trigger dangerous proposed changes.

`terraform state push` writes a state snapshot to a backend with safety checks. It does not parse two states, resolve address collisions, or merge dependencies.

Do not edit JSON with an editor or `jq` to merge. Use `terraform state mv` within supported local state scopes, or a controlled import and state removal workflow for remote backends following a reviewed plan.

## 12. Local State Split Workflow: Step-by-Step Example

Suppose a local state manages a VPC, subnet, and EC2 instance. The team wants to split the EC2 instance into an application root module.

Initial state:

~~~text
network/
  main.tf
  terraform.tfstate
    aws_vpc.main
    aws_subnet.app
    aws_instance.web
~~~

Target after refactoring:

~~~text
network/
  main.tf
  terraform.tfstate
    aws_vpc.main
    aws_subnet.app

application/
  main.tf
  terraform.tfstate
    aws_instance.web
~~~

Workflow:

**Step 1 — Freeze and back up**

- Stop plan/apply in both root modules.
- Back up source state.
- Prepare destination state and initial backup (if it already exists).
- Verify both files are the right states.

**Step 2 — Prepare HCL**

- Remove the EC2 resource block from source configuration.
- Create the corresponding resource block in destination configuration.
- Pass VPC/subnet IDs via appropriate inputs or outputs.
- Confirm provider and account/region match.

**Step 3 — Move mapping**

~~~bash
terraform state mv \
  -state=network/terraform.tfstate \
  -state-out=application/terraform.tfstate \
  'aws_instance.web' \
  'aws_instance.web'
~~~

This is an illustrative example; state paths must match your actual local backend layout and the command must be run from the appropriate directory. Do not run against the sole copy without backups.

**Step 4 — Inspect both states**

In each root module, run:

~~~bash
terraform state list
terraform state show 'aws_instance.web'
~~~

Confirm the EC2 instance is no longer in source state and is present in destination state with the exact ID. Confirm VPC/subnet still belong to source state.

**Step 5 — Plan both sides**

Run full plans independently in the network and application root modules. Source must not propose deleting or recreating the moved resource. Destination must not propose creating a new EC2 instance once the mapping has moved and HCL accurately describes the state.

Resume only after both plans are reviewed and dependencies between the two root modules are properly wired.

## 13. Merging Two Local States Workflow

Suppose an application state and a database state are merged into a new root module. Before moving:

- Check for address collisions.
- Choose destination addresses for each resource.
- Identify required provider aliases.
- Move HCL into the target root module.
- Identify previous outputs/data flows between the two root modules.

You can move each resource from source states to the destination state using `terraform state mv -state=...` and `-state-out=...` within supported local state files.

For example:

~~~bash
terraform state mv \
  -state=database/terraform.tfstate \
  -state-out=platform/terraform.tfstate \
  'aws_db_instance.primary' \
  'module.database.aws_db_instance.primary'
~~~

If the destination state already has a resource at that address, the command cannot safely overwrite the mapping. Choose a different destination address or resolve the collision after checking identities; do not delete the destination mapping just to force the command through.

After moving:

1. Check each resource address in the destination state.
2. Verify corresponding mappings are gone from source states.
3. Check provider configurations and aliases.
4. Check references between resources.
5. Run a full plan from the target root module.
6. Run plans for any remaining source root modules if applicable.
7. Review all updates/replacements/deletes.
8. Retire old root modules only after confirming they no longer manage any resources.

Merging states does not mean immediately merging entire repositories or deleting old root modules. Keep old configurations and states until the migration is verified and retention policies allow retirement.

## 14. Address Collisions When Merging

Two independent states might both contain an address like `aws_security_group.app`, even though they manage different remote objects. When moved into the same state, two resources cannot occupy the same address.

Before merging, create a mapping:

| Source state | Source address | Destination address | Remote ID |
|---|---|---|---|
| network-dev | `aws_security_group.app` | `module.dev.aws_security_group.app` | `sg-...` |
| network-prod | `aws_security_group.app` | `module.prod.aws_security_group.app` | `sg-...` |

Use module paths, instance keys, or logical names to differentiate them. Destination addresses must match HCL configuration and remain stable going forward.

Also check whether the same remote ID appears in both states. If so, determine which state is the primary owner and why duplicate mapping occurred. Do not import the same remote object twice into the destination state.

If renaming addresses within the same state after merging, use moved blocks or `terraform state mv` properly so Terraform does not mistake them for new resources.

## 15. Designing Cross-State Communication After Splitting

After splitting, root modules do not share a dependency graph. If application needs the VPC ID from network state, publish a clear data interface.

Example network root module:

~~~hcl
output "vpc_id" {
  description = "VPC ID used for workloads"
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "Subnet IDs for workloads"
  value       = [for subnet in aws_subnet.private : subnet.id]
}
~~~

The application root module can accept values via input variables:

~~~hcl
variable "vpc_id" {
  type        = string
  description = "VPC ID provided by the network stack"
}

variable "private_subnet_ids" {
  type        = list(string)
  description = "Subnet IDs for workloads"
}
~~~

Pipelines can fetch outputs from the network deployment and pass them into the application deployment. Some organizations use `terraform_remote_state` or a service catalog to read data. When using remote state, remember state read permissions may expose more outputs than intended; do not store secrets in outputs solely to pass between states.

Deployment order must be orchestrated: network before application; during teardown, application generally must be destroyed before network. This is a pipeline-level dependency, not an automatic cross-state dependency graph.

## 16. State Splitting and Access Control

One benefit of splitting can be independent authorization. For instance, the network team gets write access to network state and manages the VPC; the application team only reads network outputs and writes to application state.

Design both permission layers:

- Backend/state access permissions.
- Provider API permissions to manage cloud resources.

Splitting state does not automatically restrict provider permissions. If the application role still has permissions to modify the VPC, ownership boundaries exist only on paper. Align IAM, backend access, and pipeline credentials with the new boundaries.

State can hold sensitive data. State read permissions also require careful review, even when a team only wants to consume a single output.

## 17. Verification After Split or Merge

Do not treat a migration as finished just because `state mv`, `import`, or `state rm` returned exit code 0. Verify state, configuration, and plan.

Verification checklist:

1. Right backend, workspace, and state key in each root module.
2. Resource address appears in destination state.
3. Resource address no longer exists in source state.
4. Remote ID in destination state matches initial inventory.
5. No remote object is managed by two states.
6. HCL source moved accurately.
7. Provider source, version, alias, and credentials match.
8. Input/output or remote-state contract works.
9. Full plan in each root module has no unintended create/delete/replace.
10. Pipelines follow the right apply/destroy order.
11. Post-migration backups are stored safely.
12. New owner confirms handoff acceptance.

You can run:

~~~bash
terraform state list
terraform state show ADDRESS
terraform plan
~~~

Run commands in the exact root module and workspace. Do not check only destination; source state must also be planned to ensure no unmapped resource blocks or unintended actions remain.

## 18. Rollback If the Migration Goes Wrong

State rollback and infrastructure rollback are two distinct things.

- **State rollback:** restoring state mappings to the pre-migration snapshot.
- **Infrastructure rollback:** reversing actual cloud changes if an apply already modified resources.

If the migration only moved mappings and did not apply infrastructure changes, you can restore state using backups and an appropriate backend procedure. However, freeze all operations and verify snapshots, lineage/serial, and current status before restoring.

If cloud changes were already applied after migration, restoring old state will not automatically revert those cloud changes. Assess actual infrastructure and build a separate recovery plan.

Controlled rollback procedure:

1. Stop pipelines and notify owners.
2. Determine the last completed operation in source and destination.
3. Verify no cloud apply is currently running.
4. Preserve current snapshots for investigation.
5. Select the backup matching the exact backend/workspace and timestamp.
6. Use a backend-supported restore mechanism.
7. Verify lineage/serial and resource mappings.
8. Run full plans before resuming.
9. Document root cause and update the migration plan.

Do not use `state push -force` or edit JSON for a quick rollback. If unsure which snapshot is right, stop and request help from a state/backend administrator.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Splitting state while pipelines run | One side may write state during migration | Freeze both root modules and lock orchestration |
| Backing up only source | No restore point for destination | Back up both source and destination |
| Checking only destination state | Source may still propose creating/deleting resources | Run full plans on both sides |
| Using moved blocks to transfer across backends | Resources are not actually moved to the new state | Use an appropriate state transfer method |
| Using state push to merge JSON | Risk of losing mappings or lineage | Use local `state mv` or controlled import/removal |
| Removing source mapping too early | Destination may not have properly adopted the resource | Verify destination before removing source |
| Keeping mappings in both states after cutover | Two root modules manage the same object | Finish source `state rm` before resuming |
| Forgetting to move HCL | Plan may propose create/destroy | Align configuration with new state boundaries |
| Overlooking address collisions | Resource address cannot enter destination state | Build a source/destination address table upfront |
| Not designing cross-state contracts | Root modules depend on unclear data sources | Use outputs/inputs or catalog and pipeline ordering |
| Treating state backup as infrastructure backup | Cannot restore deleted resources | Maintain separate data/infrastructure backups |
| Disabling locking to move faster | Risk of concurrent state overwrites | Keep locking enabled and coordinate maintenance window |

## 20. Standard Workflow for a Split/Merge

A practical runbook can be divided into five phases:

**Preparation**

- Define the goal and reason for changing boundaries.
- List resources, source/destination addresses, and remote IDs.
- Design HCL, modules, providers, and cross-state interfaces.
- Identify owners, reviewers, and freeze window.

**Protection**

- Stop pipelines and manual operations.
- Verify exact workspaces/backends.
- Back up both source and destination.
- Confirm locking is active.
- Record snapshot metadata and rollback plan.

**Mapping Transfer**

- For local state files, use `terraform state mv` and `-state-out` within supported scope.
- For remote state, use destination import followed by source mapping removal in reviewed order, or a backend-supported migration method.
- Do not edit JSON directly.
- Do not let pipelines apply during cutover.

**Verification**

- Inspect `state list`/`show` on both sides.
- Confirm remote IDs and resource addresses.
- Check there is no remaining dual ownership.
- Run full plans in every relevant root module.
- Review cross-state outputs and pipeline ordering.

**Completion**

- Store post-migration backups.
- Update ownership and operational docs.
- Notify consuming teams.
- Resume pipelines in the designed order.
- Monitor the first plan/apply after cutover.

## 21. Key Takeaways

Splitting or merging Terraform state changes ownership boundaries and resource mappings, so confirm resource addresses, remote identities, backends, workspaces, and dependencies before operating. Locking protects individual states during a command but does not provide an atomic transaction across two states; freeze pipelines, back up both sides, and coordinate cutover.

For local state files, `terraform state mv` with `-state-out` can move mappings between files within supported scope. For remote backends, use a destination import and source mapping removal workflow or appropriate migration mechanism; never splice JSON or use `state push` as a merge tool. After moving, verify state on both sides, ensure only one state owns each remote object, run full plans, and resume only once all changes are reviewed. State backups restore management metadata, whereas infrastructure rollback must be handled separately if cloud changes have already occurred.
