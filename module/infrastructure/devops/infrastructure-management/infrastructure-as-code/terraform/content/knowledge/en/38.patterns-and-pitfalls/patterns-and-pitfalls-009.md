# Verifying Ownership Before Co-Managing Resources with Multiple Tools

An infrastructure resource can be visible to Terraform, cloud consoles, Ansible, Kubernetes, Helm, deployment pipelines, or policy engines. The fact that multiple tools can read the same resource does not mean they should simultaneously mutate that resource's lifecycle and configuration. If two tools write to the same attribute, the later run can overwrite the earlier one. Terraform may report drift and propose reverting the resource to code configuration, while another controller keeps rewriting the value.

Before bringing an existing resource into Terraform or letting another tool participate in management, determine **who owns the resource**, **who owns each mutable attribute**, **which state records the resource**, and **the handoff procedure when changing tools**. Clear boundaries prevent two systems from repeatedly overwriting each other, avoid duplicate imports, and reduce accidental destroy risk.

This lesson covers how to build an inventory and ownership map, distinguish read access from management authority, define boundaries between Terraform and other tools, onboard existing resources into state, handle drift, and design auditable coordination workflows.

## 1. Distinguishing viewing, consuming, and owning a resource

A tool can query resource metadata without owning that resource's lifecycle. Distinguish three roles:

- **Read/observe:** reads state to display, audit, or inform decisions.
- **Consume/reference:** uses an ID, endpoint, or output of a resource managed by another system.
- **Manage/own:** holds authority to create, modify, replace, and delete the resource or assigned attributes.

For example, Terraform creates a VPC and subnets. A Kubernetes pipeline reads the cluster endpoint to deploy workloads. Kubernetes controllers manage Deployments and ReplicaSets. All three tools can observe the same environment, yet each object type has a distinct owner.

### 1.1. Read access does not imply write authority

A `data` source in Terraform reads information from a provider API without taking lifecycle ownership over that object. Similarly, Ansible can gather facts about VMs without creating or deleting them.

When designing integrations, prefer passing outputs or IDs from owner to consumer. Consumers should receive read-only access if they do not need to mutate the resource.

### 1.2. Object-level vs. attribute-level ownership

Some systems allow multiple tools to update different portions of a single object. For example, Kubernetes Server-Side Apply tracks the field manager owning each field and can return a conflict when another manager writes to the same field.

Field-level ownership is safe only when the API or apply mechanism supports clear boundaries. If two tools write to the same field—such as replica count, image version, or an IAM policy document—conflicts still occur even if each tool claims ownership of part of the system.

### 1.3. One primary owner per lifecycle

For each resource, designate one tool responsible for:

- Creation and resource identity.
- Configuration attribute changes.
- Replacement and migration.
- Deletion and retention.
- Authoritative state or inventory.
- Auditing and drift remediation.

Other tools may read or manage dependent objects. If ownership must be shared, document precisely which fields are shared and how conflicts are resolved.

## 2. Why does multi-tool co-management easily cause conflicts?

IaC and automation tools typically compare desired state against actual state and apply changes to reconcile them. When two different sources of desired state exist, they can form an overwrite loop.

~~~mermaid
flowchart TD
    A["Terraform desired state: replicas = 3"] --> C["Kubernetes API"]
    B["Other controller: replicas = 5"] --> C
    C --> D["Actual value fluctuates continuously"]
    D --> E["Terraform detects drift"]
    E --> F["Terraform proposes resetting to 3"]
    F --> C
    C --> G["Other controller resets back to 5"]
    G --> D
~~~

Consequences can include plans continuously showing changes, pipelines overwriting operator-applied settings, controllers continuously reconciling, unexpected resource replacements or deletions, and audit logs where legitimate change sources are hard to trace.

### 2.1. Value conflicts

Two tools set the same field to different values. For example, Terraform sets `desired_capacity` to 3 while an autoscaler changes it to 5. If Terraform repeatedly forces 3, the two systems fight for control.

### 2.2. Lifecycle conflicts

One tool creates a resource, while another imports or manages it and may delete it when removed from configuration. If two states record the same remote object, a `destroy` from one state leaves the other state stale.

### 2.3. Dependency conflicts

One tool may delete or replace a network, disk, identity, or cluster that another tool relies on. If dependencies are not modeled within a coordinated workflow, consumers can lose connectivity or lose underlying resources.

## 3. Building an inventory before claiming ownership

Before bringing a resource into Terraform, determine where it currently exists and which system manages it.

| Field | Meaning |
|---|---|
| Resource ID | ID from API/provider |
| Resource type | Resource type |
| Account/project/region | Management scope |
| Current owner | Tool or team currently managing it |
| State/inventory reference | State file, workspace, or inventory record |
| Consumers | Systems depending on it |
| Writable fields | Attributes the current tool may change |
| Lifecycle policy | Who may create, replace, or delete |
| Criticality | Impact radius when modified |
| Handoff status | Not started, in progress, completed |

Do not rely solely on resource names or tags to infer ownership. Tags can be missing, wrong, or outdated; cross-check IDs, states, API metadata, pipeline histories, and accountable owners.

### 3.1. Verifying current resources and states

Cross-check resource ID, account/project, and region. The same name can exist across multiple accounts or regions; querying the wrong context can mislead a team into thinking a resource does not exist and creating duplicate infrastructure.

Within a confirmed root module and workspace, read-only state commands can help:

~~~bash
terraform workspace show
terraform state list
terraform state show 'aws_instance.application'
~~~

A resource may live in another state, so cross-reference approved backend/workspace inventories. Never conclude a resource is unmanaged merely because it does not appear in the current state.

### 3.2. Inspecting change history

Review recent pipeline runs, audit events, and change records. If the console or automation modified the resource, determine whether the change was intentional or out-of-band drift.

### 3.3. Designating technical and accountable owners

The technical owner is the authoritative tool or system. The resource owner is the business/engineering team accountable for it. These two roles may differ, but an accountable person must exist to confirm changes, handle incidents, and approve handoffs.

## 4. Building an ownership map

An ownership map specifies which tool owns each resource or field. It serves as an operational reference so reviewers and pipelines know which changes are allowed.

| Resource/field | Primary owner | Consuming tools | Rule |
|---|---|---|---|
| VPC, subnets, route tables | Terraform network state | Kubernetes, Ansible | Consumers only read IDs/outputs |
| VM lifecycle and instance type | Terraform compute state | Ansible | Ansible configures OS; does not create/delete VMs |
| OS packages and service config | Ansible | Monitoring agent | Terraform does not edit configuration inside OS |
| Kubernetes cluster/node pools | Terraform platform state | Kubernetes controllers | Controllers manage workloads inside cluster |
| Deployments and replicas | Kubernetes/Helm controller | Monitoring | Never let Terraform and autoscaler both write replicas |
| DNS zone | Terraform DNS state | ExternalDNS | Specify exactly which records ExternalDNS manages |
| IAM policy document | Single designated owner | Workload identities | Prevent multiple tools overwriting the same policy |

This table is illustrative only. In practice, evaluate API, provider, and controller capabilities.

### 4.1. Resource-level ownership

One tool owns the entire resource lifecycle. Other tools reference the resource via IDs, outputs, data sources, or inventories. This is usually the easiest model to operate for resources with tightly coupled attributes.

### 4.2. Field-level ownership

Some APIs support multiple writers when field ownership is explicitly tracked. Kubernetes Server-Side Apply is an example: a field manager records who owns applied fields and returns conflicts if another manager writes to the same field.

When using such a mechanism, assign a distinct field manager per tool, designate allowed fields per writer, monitor conflicts and ownership transfers, never force-overwrite conflicts without verifying ownership, and verify that providers/controllers actually use that mechanism.

Do not assume every provider or cloud API supports field-level ownership.

### 4.3. Environment-level ownership and exceptions

Permissions can be separated by environment or account/project. The dev Terraform state manages dev resources; the production state manages production. Never let one state manage the same remote resource as another state simply because their configs look similar.

When emergency console changes happen, record the operator, resource ID, modified field, reason, timestamp, and reconciliation deadline. An exception must never harden into a permanent second source of desired state.

## 5. Boundaries between Terraform and other tools

Terraform is generally well suited for infrastructure with explicit lifecycles: networking, compute, storage, IAM, managed services, and cloud foundations. Other tools handle OS configuration, workloads, application delivery, or runtime state.

### 5.1. Terraform and Ansible

A common division of responsibilities:

- Terraform provisions VMs, network interfaces, disks, security groups, and load balancers.
- Terraform exports IPs, hostnames, instance IDs, or connection metadata.
- Ansible consumes pipeline-generated inventory from outputs to configure the OS, packages, users, and services.
- Ansible does not create or delete VMs when Terraform owns VM lifecycles.

Do not let Terraform and Ansible manage the same config file or write to the same attribute without a clear handoff mechanism. If Ansible modifies cloud tags that Terraform owns, Terraform plans will report drift.

### 5.2. Terraform and Kubernetes/GitOps

A common boundary:

- Terraform provisions the cluster, node pools, networking, and IAM integrations.
- Kubernetes controllers manage Pods, ReplicaSets, Deployments, Services, and runtime reconciliation.
- Helm, Argo CD, or Flux manage releases/workloads per agreed conventions.
- Terraform should not co-manage the same Kubernetes object with a GitOps controller if both reconcile the full spec.

Terraform can bootstrap namespaces or controllers if ownership is explicitly handed off afterward. After handoff, remove the object from Terraform management using the appropriate state procedure.

### 5.3. Terraform and the cloud console

The console is valuable for inspection and emergency intervention. For Terraform-owned resources, out-of-band changes must be logged. Subsequent plans must be reviewed to inspect drift. If the change is desired long-term, update HCL and inputs; if temporary, schedule reverting to desired state. Never apply a plan that could overwrite an emergency fix before the owner confirms.

### 5.4. Terraform and autoscalers

Autoscalers adjust capacity with load. When Terraform owns min/max bounds or scaling policies, define clearly which field the autoscaler is allowed to adjust.

For instance, Terraform can own `min_size`, `max_size`, and scaling policies, while the autoscaler owns runtime `desired_capacity`. This split must be supported by the provider and resource API; apply narrowly scoped `ignore_changes` if needed so Terraform does not repeatedly force desired capacity back to a static value.

### 5.5. Terraform and policies/controllers

Admission controllers, cloud policies, or security automation can mutate tags, encryption, network rules, or metadata. Determine whether a policy is purely a validator that blocks non-compliant resources, or a mutator that alters resources. If a mutator writes fields Terraform also owns, establish an ownership contract or adjust configuration so the two systems do not clash.

## 6. Terraform state as an ownership registry

Terraform state binds resource addresses in configuration to remote object IDs. When Terraform manages a resource, state serves as the reference for refresh, plan, update, and destroy.

State is not a global registry. Two different states can hold the same remote ID if processes allow duplicate writes; Terraform cannot automatically detect every case of overlapping ownership across separate backends.

### 6.1. One remote resource must not be managed by two states

If two root modules/states declare the same resource ID, both can read the same remote object; one state can apply changes unknown to the other; and one state can destroy the resource while the other assumes it still exists. Drift and planning become unpredictable.

Sharing outputs or using data sources to reference resources does not require importing those resources into a second state.

### 6.2. State locking has limited scope

Backend locking protects concurrent operations against the same state when supported by the backend. It does not lock the cloud console, direct API scripts, Ansible/external controllers, other Terraform states, or other backends pointing to the same remote object.

Therefore, state locking is no substitute for an ownership map or coordination workflow.

### 6.3. State backups and access controls

State can contain sensitive values. Before transferring ownership, use a protected backend with locking enabled if supported, control read/write permissions, take procedural backups, never commit state to Git, never send raw state over tickets or chat, and record state keys/workspaces and operators performing handoffs.

## 7. Using data sources when only references are needed

When a resource is owned by another tool, Terraform can read it via a `data` source instead of declaring a managed `resource`.

~~~hcl
data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}

resource "aws_subnet" "application" {
  vpc_id            = data.aws_vpc.shared.id
  cidr_block        = var.application_subnet_cidr
  availability_zone = var.availability_zone
}
~~~

Terraform manages the subnet created by the root module, while reading the VPC externally. Ensure the data source queries the correct account/region and receives IDs from an authoritative source.

### 7.1. Data sources do not transfer ownership

Data sources are read-only. They do not place the VPC into state as a managed resource that Terraform can destroy or update.

### 7.2. Avoid ambiguous lookups

Do not look up resources using broad tags like `Environment=production` if multiple matches could be returned. Prefer stable IDs or sufficiently narrow filters; verify result count and scope.

### 7.3. Remote state outputs

One module can export a VPC ID or subnet ID for another module to reference via remote state. Consumers receive output data without owning the resource in the producer's state.

Remote state access can also expose broader state data; grant access carefully and consider exposing required values via dedicated interfaces.

## 8. Importing existing resources into Terraform

When deciding Terraform should become the owner of an existing resource, transfer ownership in a controlled way. Importing binds a remote object to a Terraform resource address in state. Importing does not automatically guarantee HCL accurately describes every attribute.

### 8.1. Preparation before import

1. Identify the remote resource ID and account/region.
2. Identify the tool or state currently owning the resource.
3. Agree on a freeze time for the old writer.
4. Back up relevant states.
5. Write the resource block with a stable address.
6. Verify provider version and schema.
7. Confirm no other state already manages the resource.

Never import before knowing which state currently manages the resource. Importing the same remote object into another state creates dual ownership.

### 8.2. Using `import` blocks

In Terraform versions supporting `import` blocks, you can declare:

~~~hcl
import {
  to = aws_s3_bucket.artifacts
  id = "existing-artifacts-bucket"
}

resource "aws_s3_bucket" "artifacts" {
  bucket = "existing-artifacts-bucket"
}
~~~

Then run `init` and `plan` to inspect what Terraform intends to import and whether it proposes any other configuration changes. `import` blocks are supported starting in Terraform 1.5.0. Check documentation and provider import identifiers for the specific resource type.

### 8.3. Using the `terraform import` command

~~~bash
terraform import aws_s3_bucket.artifacts existing-artifacts-bucket
~~~

This command writes the mapping into state. It does not generate complete HCL configuration and does not replace reviewing a plan after import.

### 8.4. Planning after import

After importing, run `plan` to compare configuration against the remote object. If the plan proposes updates, replacements, or destroys, do not apply immediately. Identify which attributes are missing or different and refine HCL to match the desired state.

The goal of handoff is a clean post-import plan with no unintended changes. If real changes are required, split them into a separate reviewed change.

## 9. Transferring ownership out of Terraform

When another tool takes over a resource, properly remove the mapping from Terraform state and hand configuration off to the new owner.

### 9.1. Distinguishing forgetting from destroying remote objects

`terraform state rm` removes the mapping from state without deleting the remote resource. Afterward, Terraform no longer manages the object at that address.

Never run `terraform destroy` when the goal is transferring ownership while keeping the resource alive.

### 9.2. Using `removed` blocks when appropriate

In Terraform versions supporting `removed` blocks, you can declaratively drop a resource from state without destroying the remote object:

~~~hcl
removed {
  from = aws_instance.application

  lifecycle {
    destroy = false
  }
}
~~~

Review the plan to verify the action is forgetting/removing the mapping rather than deleting the remote object. `removed` blocks are supported starting in Terraform 1.7.0; verify version constraints and CLI documentation in use.

### 9.3. Ordered handoff

- Pause the old owner's write pipeline.
- Confirm the new owner has valid configuration and permissions.
- Execute state removal following the reviewed plan.
- Verify the resource still exists and the new owner can read it.
- Enable the new owner on schedule.
- Monitor drift and audits after handoff.
- Remove legacy configuration only after confirming the new owner operates stably.

Never enable the new writer before confirming the old writer has stopped, unless the API supports field ownership and the transition has been explicitly engineered.

## 10. Using `lifecycle.ignore_changes` sparingly

`ignore_changes` can be helpful when an attribute is actively driven by another tool. For example, an autoscaler adjusts desired capacity while Terraform manages the rest of the configuration.

~~~hcl
resource "aws_autoscaling_group" "application" {
  min_size         = var.min_size
  max_size         = var.max_size
  desired_capacity = var.initial_desired_capacity

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
~~~

Illustrative example: Terraform does not request changes to `desired_capacity` during routine updates after creation; the autoscaler adjusts the runtime value.

### 10.1. `ignore_changes` does not transfer ownership

The resource remains in Terraform state. Terraform can still create or destroy the resource, manage other attributes, and refresh status. `ignore_changes` only alters how Terraform handles diffs for listed attributes.

If another tool needs to own the entire resource lifecycle, use a data source or transfer ownership rather than piling up ignore rules.

### 10.2. Ignore specific fields only

Avoid `ignore_changes = all` except in carefully evaluated special cases. Overly broad ignores can conceal security drift, misconfigurations, or unintended edits.

### 10.3. Document owners of ignored fields

Module documentation should state which fields are ignored, which tool writes them, why the field is shared, how runtime values are verified, and who intervenes if that writer stops. Without an explicit owner, ignore rules simply degrade drift visibility.

## 11. Drift in multi-tool environments

Drift is the difference between Terraform's expected configuration/state and actual state read by providers. Drift can stem from legitimate changes by another owning tool, console edits, controllers, or unauthorized modifications.

| Drift type | Example | Handling |
|---|---|---|
| Authorized drift | Autoscaler modifies desired count | Confirm field ownership / ignore rule |
| Emergency change | Operator temporarily opens firewall | Log change, evaluate, and reconcile |
| Accidental drift | User edits a tag by mistake | Restore desired state or update code |
| Ownership conflict | Two controllers write the same field | Stop one writer and clarify owner |
| Unknown drift | Unclear who made the change | Preserve evidence; investigate audits before applying |

### 11.1. Refresh-only plans

A refresh-only plan shows how Terraform would update state to match current remote state:

~~~bash
terraform plan -refresh-only
~~~

Refresh-only plans focus on updating state from remote objects; they do not propose resource changes to force remote objects back to HCL. Review carefully before applying refresh-only because state will change to record what providers currently observe.

### 11.2. Do not blindly overwrite all drift

If drift reflects a legitimate change made by another owner, do not rush to apply Terraform and overwrite it. Identify the field owner and update the ownership map or ignore rules if permitted by design.

If drift is invalid, update configuration or restore desired state per change management. Always preserve audit evidence.

### 11.3. Tracing the source of drift

Combine Terraform plans with cloud audit logs, controller events, CI runs, and change tickets. Terraform detects differences, but rarely has enough context on its own to tell exactly who changed a field and why.

## 12. Managing tags and metadata across multiple tools

Tags are often shared across systems for classification, cost allocation, inventory, and cleanup. If each tool writes the entire tag map, tools can delete or overwrite one another's tags.

### 12.1. Partitioning tag namespaces

| Prefix/key | Owner | Examples |
|---|---|---|
| `infra:*` | Terraform platform | environment, managed-by |
| `config:*` | Ansible | configuration profile |
| `runtime:*` | Kubernetes/controller | workload metadata |
| `cost:*` | FinOps platform | cost center, allocation |
| `security:*` | Security automation | classification, scan status |

Apply this only if the provider supports key-level conventions and tools genuinely update only their own tag subset.

### 12.2. Avoiding full tag map overwrites

Some resources/providers treat the tag map as a single monolithic attribute. Submitting a map replaces the whole map, wiping out tags added by other tools. Check provider semantics: whether tags are merged, replaced, or managed via separate tag resources.

If the API lacks safe partial updates, designate one writer for the entire tag map or build a central service that aggregates tags.

### 12.3. `default_tags` and custom tags

Provider-level `default_tags` standardize Terraform-managed tags. However, if external systems add tags, understand provider refresh and diff behavior so Terraform does not continually strip external tags.

Do not ignore all `tags` by default; doing so can mask ownership, security, and cost metadata.

## 13. Ownership for IAM policies and document-style configs

Some resources contain documents or rule lists that multiple tools easily collide on, such as IAM policies, firewall rules, routing rules, or Kubernetes manifests.

### 13.1. One document, one writer

If two tools manage the same policy document, the second writer can replace the whole document and wipe out statements from the first writer. Split statements into separate resources only when the provider/API genuinely supports independent attachments.

### 13.2. Aggregating configuration in one place

When multiple teams contribute rules, collect rule inputs in a controlled source and have one designated owner render and apply the final document. Each team owns its inputs; one pipeline owns the document resource.

### 13.3. Reviewing mutation permissions

For IAM and network policies, ownership is not purely operational. Document who may edit, who reviews, resource scope, and rollback paths. Never grant broad permissions to work around ownership conflicts.

## 14. Controlled ownership handoff

Transferring ownership is an operational change. It requires a cutover point, evidence, and completion criteria.

### 14.1. Before handoff

- Identify resource ID and current owner.
- Identify the tool/state/inventory currently tracking the resource.
- Identify fields and lifecycle operations managed by the current owner.
- Identify consumers and dependencies.
- Select the new owner and required permissions.
- Back up state/configuration.
- Prepare target configuration matching remote state.

### 14.2. During handoff

- Freeze unrelated writers.
- Verify no pipelines are currently applying.
- Transfer or import state as planned.
- Review plan and confirm no unintended create/replace/destroy actions.
- Specify the exact time the new owner begins reconciling.
- Retain audit logs and change records.

### 14.3. After handoff

- Confirm the new owner can read the resource.
- Confirm the old owner no longer writes to the resource.
- Run a plan or read-only reconciliation.
- Monitor drift and alerts.
- Confirm consumers experience no disruption.
- Update inventories and the ownership map.

Handoff is complete only when one authoritative owner exists, state/inventory is accurate, the old writer is stopped or restricted to read-only, the new owner operates within policy, and post-transfer verification evidence is captured.

## 15. Incident response when two tools have co-written a resource

If you discover two tools concurrently writing to the same resource, first stop the loop from continuing:

1. Identify the resource ID, conflicting fields, and both writers.
2. Pause one writer as decided by the accountable owner.
3. Gather audit events, plans, controller events, and state snapshots.
4. Select the valid desired value and final owner.
5. Update configuration or field ownership.
6. Reconcile using the single designated writer.
7. Verify the resource and its consumers.
8. Record root cause and preventive measures.

Never run two pipelines back-to-back just to see which tool wins. That mutates live state and can destroy forensic evidence.

## 16. Guardrails in CI/CD

Pipelines can prevent ownership conflicts prior to apply.

### 16.1. Pre-plan checks

- Verify root module, backend, workspace, and account.
- Verify resource addresses against the ownership inventory.
- Detect resource IDs already registered to another state if a central registry exists.
- Verify provider aliases and credentials.
- Check lock files and commit SHA.

### 16.2. Plan policy

Policies can enforce that resource types fit module scope, avoid duplicate resource addresses/IDs per inventory, do not destroy resources owned by other teams, restrict `ignore_changes` to fields in the ownership map, require approvals for IAM/network changes, and ensure import plans do not include unexpected replacements.

Plan policies can evaluate only the data provided to the pipeline. Without a cross-tool registry, supplement with inventories or reliable API queries.

### 16.3. Apply controls

- Only one pipeline writes to the same state at a time.
- Enforce concurrency groups keyed by state identity.
- Tie approvals to a specific saved plan.
- Apply using the exact commit, backend, workspace, and identity.
- Audit logs record principal and run ID.
- If state changes make a plan stale, generate and review a fresh plan.

State-level concurrency groups do not block console edits or external tools from mutating resources. Ownership rules and API permissions must still be enforced.

## 17. Boundary example: Terraform and Ansible

Terraform provisions VMs and exports connection metadata:

~~~hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  tags = {
    ManagedBy = "terraform"
    Role      = "application"
  }
}

output "app_private_ip" {
  value = aws_instance.app.private_ip
}
~~~

Ansible receives IPs from pipeline-generated inventory and configures the OS. Ansible installs packages, updates application config files, and starts services. Terraform retains ownership over VM lifecycle, subnets, and network interfaces.

If Ansible needs to modify cloud tags, define which tag namespace it owns. Never let Ansible overwrite attributes Terraform treats as authoritative without an explicit handoff or ignore rule.

## 18. Boundary example: Terraform and Kubernetes

Terraform creates the cluster and networking; a GitOps controller manages workloads:

~~~hcl
resource "aws_eks_cluster" "platform" {
  name     = var.cluster_name
  role_arn = var.cluster_role_arn

  vpc_config {
    subnet_ids = var.private_subnet_ids
  }
}

output "cluster_name" {
  value = aws_eks_cluster.platform.name
}
~~~

A bootstrap pipeline can use outputs to configure kube contexts and install the GitOps controller. Thereafter, the controller manages Deployments, Services, and manifests in the application repository.

Never declare the same Deployment in both the Terraform Kubernetes provider and a GitOps repository if both reconcile the spec. When transferring an existing object, execute a clear handoff and verify the old owner no longer applies that object.

## 19. Common pitfalls

### Two Terraform states importing the same remote object

State lacks a global registry to automatically block all duplicates. Designate one owning state; the other state uses outputs or data sources.

### Using data sources while retaining broad write permissions

Data sources are read-only in Terraform, yet the execution identity may still hold write permissions in the cloud. Scope IAM permissions to actual need.

### Treating state locks as locks on all cloud resources

State locking protects operations on the same state via supported backends. It does not lock the console, Ansible, controllers, or other states.

### Using `ignore_changes` to hide all drift

Broad ignores discard critical signals and do not transfer lifecycle ownership. Ignore only fields assigned to another writer.

### Importing and immediately running apply

Import only creates the state mapping. Plans may still propose replacements or destroys if HCL does not match the remote object. Always review the plan before applying.

### Using `terraform state rm` to delete resources

`state rm` only removes the mapping from state; the remote object remains alive. Use it strictly for intentional handoffs with a receiving owner.

### Two tools writing tags or policy documents simultaneously

One tool can replace the entire map or document and erase the other's entries. Designate a single writer or use a supported merge mechanism.

### Unrecorded emergency console changes

Subsequent plans can overwrite the fix or trigger replacements. Record audits, tickets, and reconcile per owner decisions.

### Transferring ownership while the old writer stays active

Both tools continue reconciling and overwriting each other. Freeze the old writer, verify state, and activate the new owner only after cutover.

## 20. Ownership verification checklist before co-management

- [ ] Resource ID and account/project/region are verified.
- [ ] Current owner and accountable team are clear.
- [ ] Authoritative state or inventory is identified.
- [ ] Consuming tools have read-only access when writes are not required.
- [ ] Owner of every mutable field is documented.
- [ ] No two states manage the same remote object.
- [ ] Create/replace/delete lifecycle has one authoritative owner.
- [ ] Dependencies and consumers are listed.
- [ ] Field-level ownership has genuine API support where applied.
- [ ] Tags and policy documents are not overwritten wholesale by multiple writers.
- [ ] Handoffs include freeze, backup, plan review, and audit trail.
- [ ] CI checks backend, workspace, identity, and concurrency.
- [ ] Drift has identifiable sources and remediation procedures.
- [ ] Rollback or recovery criteria exist if handoff fails.

## 21. Key takeaways

Multiple tools can observe or consume the same resource, but write authority and lifecycle ownership must be clearly partitioned. Every resource needs one authoritative owner; if field ownership is shared, API support and explicit field-manager conventions must exist.

Terraform state links resource addresses to remote IDs; state locks protect operations on that same state via supported backends, not the console or external tools. Use data sources or remote state outputs when only references are needed. When Terraform onboards existing resources, verify prior owners, import into a single state, and review plans before applying. When handing resources off outside Terraform, remove mappings without destroying remote objects and confirm the old writer has stopped.

An ownership map, inventory, IAM least privilege, plan policies, audit logs, and handoff procedures allow tools to collaborate without overwriting each other. Whenever two writers mutate the same field, pause one writer, establish the valid desired state, and reconcile through the agreed owner.
