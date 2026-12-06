# Splitting State by Ownership Boundaries, Lifecycle, and Blast Radius

Terraform state is the record mapping resource addresses in configuration to real objects on the platform. When an organization's entire infrastructure sits in one large state, multiple teams may have to wait on one another during plan/apply, a minor change can affect many systems, and state access permissions are difficult to scope by responsibility.

Splitting state separates independent deployment units. Good boundaries generally reflect three factors: who owns the resources, what lifecycle and change cadence the resources follow, and how wide the impact would be if an operation went wrong. Splitting too little turns state into a bottleneck; splitting too much increases cross-state dependencies and coordination overhead.

This lesson guides you through defining state boundaries, designing cross-state dependencies, choosing between workspaces and separate root modules, and performing controlled state splits.

## 1. Learning Objectives

After this lesson, learners can:

- Explain the role of state and why state should be split along operational boundaries.
- Analyze ownership, lifecycle, blast radius, access permissions, and change frequency to determine state boundaries.
- Distinguish root module, backend, workspace, and state.
- Recognize signs that a state is too large or overly fragmented.
- Design state splits for shared networking, platform foundations, and applications.
- Share information between states without creating dual ownership of the same object.
- Understand the limitations of `terraform_remote_state` and cross-state dependency graphs.
- Plan a state split with backups, freezes, binding removal, and imports.
- Distinguish refactoring addresses within the same state from moving objects to another state.
- Verify both old and new states after a split.

## 2. State Is the Resource Management Boundary

### 2.1. State stores bindings

Terraform uses state to record which resource address corresponds to which object on the platform. For example:

```text
State: platform-network

aws_vpc.shared                 -> vpc-0123456789abcdef0
aws_subnet.private["az-a"]     -> subnet-0123456789abcdef0
aws_subnet.private["az-b"]     -> subnet-0abcdef1234567890
aws_route_table.private       -> rtb-0123456789abcdef0
```

State also stores metadata and attributes required for Terraform to compare configuration against the state read by providers. This is critical operational data that can contain sensitive values and must be protected.

### 2.2. One state is one plan/apply unit

When running `terraform plan` or `terraform apply`, Terraform evaluates the current root module configuration alongside its corresponding state and the dependency graph inside that configuration. A state lock typically protects write operations on that state.

Resources in the same state can be planned as a single unified change. If one state contains networking, databases, clusters, and multiple applications, a single plan touches all of those parts even when the author only intended to modify one area.

### 2.3. Each object has only one owning state

For every API object managed by Terraform, maintain one authoritative ownership binding: one resource address in one specific state. Never import the same VPC, database, or bucket into multiple independent states so different teams can co-manage it.

Other states can reference that object through outputs, data sources, or a published shared interface. Reading information does not mean owning its lifecycle.

### 2.4. State boundaries are not just file boundaries

Creating an extra directory or splitting `.tf` files does not create a new state. One root module typically corresponds to one state context in the selected backend/workspace. To split state, separate root modules/backends/workspaces appropriately and transfer bindings to the target state.

## 3. Three Principles for Determining State Boundaries

### 3.1. Ownership: who is responsible?

The owning team should be responsible for configuration, changes, incidents, and access permissions for the resources in a state. When multiple teams edit the same state, clear ownership mechanisms are needed to avoid conflicting changes.

Questions to ask:

- Which team is responsible for operating the resource during an incident?
- Who reviews plans and approves changes?
- Who manages credentials and state write permissions?
- Does another team require independent apply permissions?
- Is the resource shared across multiple consumers?

If two teams need independent deployment and approval permissions, consider splitting state by ownership while publishing outputs or contracts for consuming teams.

### 3.2. Lifecycle: do resources change together?

Resources with similar lifecycles generally belong in the same state. For example, an application cluster and its dedicated supporting resources can be created, upgraded, and destroyed together.

Conversely, a shared VPC has a much longer lifecycle than the many applications running inside it. If every application deployment has to plan/apply alongside the VPC, the state introduces unnecessary coupling.

Evaluate:

- Are resources created and destroyed in the same batch or independently?
- Are change frequencies similar?
- Do resources have different maintenance windows or approvals?
- Does a resource need to outlive the consuming applications?
- Is a component shared by multiple systems with independent lifecycles?

### 3.3. Blast radius: how far can a change reach?

Blast radius is the scope of systems or resources that could be impacted by a bad change, a misunderstood plan, or an unintended destroy operation.

A single state combining production networking, identity, and all applications creates a huge blast radius. Splitting by domain and ownership limits both apply permissions and review scope.

Evaluate:

- How many services can a single configuration mistake disrupt?
- Are there foundational resources depended upon by many systems?
- Could a destroy action wipe out another team's data or connectivity?
- Can backend and provider permissions be scoped per state?
- Can different approval levels be required for high-risk areas?

## 4. Additional Factors When Splitting State

Beyond the three core principles, consider:

| Factor | Signs to split | Signs to keep together |
|---|---|---|
| Access permissions | Teams or environments need different backend/apply permissions | Same team, same permission policy |
| Change frequency | One part changes very frequently while another stays stable | Parts typically change in the same batch |
| Data lifecycle | Databases or storage must persist independently of applications | Resources can be recreated with the application |
| Dependencies | Consumers can rely on stable contracts/outputs | Resources are tightly coupled and need atomic apply in one root module |
| State size | Slow plan/refresh, overly broad reviews | State remains easy to understand and fast to operate |
| Audit/compliance | Separate approval history or permissions required | Same control requirements |
| Operations team | Separate owners and deployment schedules | Same team holds end-to-end responsibility |

Do not split merely because a state has many resources or HCL files. A large state with clear ownership where resources always change together can still be appropriate. Conversely, a small state containing resources belonging to two teams with independent apply rights may need to be split.

## 5. Signs That State Is Too Large or Too Small

### 5.1. State is too large

Symptoms:

- Plans read and refresh far too many resources for a minor change.
- Multiple teams must coordinate apply schedules even for unrelated changes.
- A single state lock forces independent pipelines to wait on each other.
- Reviewers must inspect a sprawling plan and struggle to focus on critical changes.
- State write permissions are overly broad relative to each team's responsibilities.
- Resources with different lifecycles are deployed or deleted together.

When encountering these signs, analyze domains and dependencies to identify resource groups that can be separated cleanly.

### 5.2. State is too small or over-fragmented

Symptoms:

- Multiple states must be applied in a fixed sequence for a minor change.
- Consumers must read many different states just to obtain a simple configuration.
- Cross-state outputs change frequently, triggering cascading updates.
- Teams must maintain too many backend keys, pipelines, permissions, and docs.
- A single logical change requires coordinating multiple pull requests or repositories.

Over-fragmenting state can weaken dependency management and increase coordination complexity. Re-consolidate when resources share an owner and lifecycle and must change atomically.

### 5.3. The goal is operational independence

A good state boundary lets the owning team plan, review, apply, and respond to incidents within a clear scope. Other states depend only on published information without needing direct access to or edits on internal bindings.

## 6. Examples of State Boundary Design

### 6.1. Splitting by platform and application domains

Suppose an organization operates a shared VPC, an orders database, and multiple applications:

```text
Terraform root modules / states

platform-network
  - VPC
  - Subnets
  - Route tables
  - Network gateways

platform-identity
  - Shared IAM roles
  - Shared policies

orders-data
  - Orders database
  - Database subnet group
  - Database parameter group

orders-application
  - Application service
  - Load balancer
  - Application security group
```

`platform-network` owns the VPC and subnets. `orders-application` does not redeclare resources to manage the VPC; it receives VPC/subnet IDs from the contract published by platform. The database can sit in its own state if the data team needs an independent lifecycle, backups, and access controls.

### 6.2. Splitting by environment and permissions

For dev and prod, you can organize:

```text
environments/
  dev/
    root module -> state dev
  staging/
    root module -> state staging
  prod/
    root module -> state prod
```

If production requires separate credentials, backend access, and approvals, separate root modules and pipelines are usually easier to govern than just using different workspaces in the same root module.

### 6.3. Do not split tightly coupled resources just because their types differ

An application service and its own security group can share the same lifecycle and owner. Splitting them into two states purely because they are different resource types introduces unnecessary cross-state dependencies.

Conversely, a shared network used by multiple applications with its own lifecycle usually belongs in an independent foundational state.

## 7. Distinguishing Root Module, Backend, and Workspace

### 7.1. Root module

A root module is the configuration directory where Terraform commands execute. It defines the module graph, provider requirements, backend configuration, and variables for a deployment.

Different root module directories can share reusable modules while maintaining separate backends/states.

### 7.2. Backend

A backend determines where and how Terraform stores state and may provide locking and its own authentication mechanism. Use distinct backend keys or storage boundaries to separate root module states.

Example S3 backend:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "platform/network/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
  }
}
```

An application root module can use another key such as `applications/orders/terraform.tfstate`. Ensure each state has a unique key or workspace mapping and access permissions matching its owner.

Backend configuration has specific rules around interpolation; do not assume `terraform.workspace` can be used directly in every backend argument. When distinct values are needed, use per-environment backend configs or separate root modules.

### 7.3. CLI workspace

CLI workspaces create multiple states from the same root module and backend. Workspaces share HCL source and provider configuration; selecting a workspace does not automatically separate credentials or access permissions.

Workspaces suit similar replicas sharing the same operational model. If environments require different ownership, credentials, backend permissions, or lifecycles, consider separate root modules/backends.

### 7.4. Comparison table

| Concept | Role | What boundary does it create? |
|---|---|---|
| Root module | Configuration and deployment unit | Module graph and configuration scope |
| Backend key/state | State storage | State snapshot and backend permissions per policy |
| CLI workspace | Multiple states in the same root module | Separate state instances sharing configuration |
| Cloud account/project | Platform governance scope | Identity, policies, and resources on the platform |

Do not use workspaces as a substitute for backend or IAM boundaries when security isolation is required.

## 8. Designing Dependencies Between States

### 8.1. Dependency graphs do not cross state boundaries

Terraform builds a dependency graph within a single root module run. It does not automatically construct a unified graph across multiple independent backend states.

For example, `orders-application` depends on the VPC managed by `platform-network`. Terraform does not automatically know to apply `platform-network` before every apply of `orders-application` merely because the two states have a logical relationship.

Teams must define contracts, deployment order, and orchestration across states.

### 8.2. Sharing via outputs

A root module can publish necessary values:

```hcl
output "vpc_id" {
  description = "Shared VPC ID"
  value       = aws_vpc.shared.id
}

output "private_subnet_ids" {
  description = "Map of subnet IDs by logical name"
  value = {
    for name, subnet in aws_subnet.private :
    name => subnet.id
  }
}
```

Outputs should be small, stable, well-documented contracts. Avoid forcing consumers to depend on entire resource objects or internal implementation details.

### 8.3. Using `terraform_remote_state` thoughtfully

A consumer can read root outputs of another state using the `terraform_remote_state` data source:

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"
  config = {
    bucket = "company-terraform-state"
    key    = "platform/network/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

resource "aws_security_group" "application" {
  name        = "orders-application"
  description = "Security group for orders service"
  vpc_id      = data.terraform_remote_state.network.outputs.vpc_id
}
```

`terraform_remote_state` only exposes root outputs in Terraform expressions, yet backend permissions may grant read access to the entire state snapshot. State can contain sensitive attributes; do not treat output-only consumption as a complete security boundary.

If consumers only need a few public values, consider publishing them to Parameter Store, a service registry, DNS, a configuration system, or an API contract with restricted access.

### 8.4. Data sources reading platform resources

When a provider offers a suitable data source, consumers can look up objects by ID or stable attributes:

```hcl
variable "vpc_id" {
  description = "VPC ID published by the platform team"
  type        = string
}

data "aws_vpc" "shared" {
  id = var.vpc_id
}

resource "aws_security_group" "application" {
  name        = "orders-application"
  description = "Security group for orders service"
  vpc_id      = data.aws_vpc.shared.id
}
```

Data sources read objects without owning their lifecycle. Consumers still need a trusted source for the ID and provider permissions to read the object.

### 8.5. Avoiding circular dependencies

Never let state A require outputs from state B while state B requires outputs from state A. Circular dependencies make linear deployment ordering impossible and usually indicate poorly placed domain boundaries.

This can be resolved by:

- Extracting an independent foundational contract as a shared source of truth.
- Moving tightly coupled resources back into the same root module/state.
- Defining inputs/outputs in one clear direction.
- Using an independent registry or service discovery to publish required information.

## 9. Coordinating Changes Across Multiple States

### 9.1. Deployment ordering

When a change requires updating multiple states, pipelines or operational procedures must specify the order. For example:

1. Deploy the network change and publish new outputs.
2. Verify the network contract is ready.
3. Update the application to use the new outputs.
4. Verify traffic and health checks.
5. Only after consumers have switched over, remove the old network configuration.

This is a multi-step workflow; Terraform does not provide an atomic transaction across independent states.

### 9.2. State locks protect only one state

Backend locking prevents concurrent writes to the same state when supported by the backend. A lock on the network state does not lock the application state. Thus, two pipelines can still run in parallel and observe different contract versions.

For cross-state changes, use CI concurrency groups, deployment orchestration, or change windows to coordinate. Track which output/contract version each consumer uses.

### 9.3. Versioning contracts

When outputs act as interfaces between states, renaming or removing an output can break consumers. Before changing:

- Identify all consumers using the output.
- Publish the new output while keeping the old output during a transition period if needed.
- Update consumers in order.
- Confirm no consumers remain on the old contract.
- Only then remove the old output following a versioning process.

Never alter a shared output without knowing which consuming teams will be impacted.

## 10. Procedure for Splitting an Existing State

Splitting state is a migration that affects bindings. Do not simply move HCL files and run plan; if bindings are not transferred properly, Terraform may propose creating new resources or destroying live objects.

### 10.1. Map the current state

First, list resource addresses and group them by owner, lifecycle, dependencies, and blast radius:

```bash
terraform workspace show
terraform state list
terraform state show aws_vpc.shared
```

Record remote IDs, provider/account/region, module addresses, and dependent resources. Determine which resources move to the new state, which stay in the old state, and which outputs must be published.

### 10.2. Design the target state first

Prepare the new root module with:

- Separate backend and workspace/key.
- Appropriate provider requirements and identity.
- Resource blocks describing the objects whose ownership is transferring.
- Necessary input variables and outputs.
- Documentation of owner, permissions, and deployment order.

Run `terraform init` for the target state and validate the configuration. Do not apply to create new resources while preparing for import.

### 10.3. Freeze changes

Before moving bindings:

1. Announce the migration window to relevant teams.
2. Pause CI plan/apply and state operations on both source and target.
3. Confirm no apply is currently running.
4. Confirm backend, workspace, provider identity, and remote IDs.
5. Back up both source and target states safely.

Do not rely on state locks as a substitute for a migration window; locks on two independent states do not form a shared transaction.

### 10.4. Remove bindings from the source state without destroying

You can use a `removed` block with `lifecycle { destroy = false }` so Terraform stops managing a resource from state while keeping the real object. `removed` blocks are supported starting in Terraform 1.7.

```hcl
removed {
  from = aws_vpc.shared

  lifecycle {
    destroy = false
  }
}
```

Review the plan in the source state and confirm the action is forgetting the binding rather than destroying the VPC. Apply the source change during the frozen migration window.

For workflows or Terraform versions without `removed` blocks, `terraform state rm` can be used after verifying addresses and taking backups. This command removes the binding from the current state without deleting the object on the platform.

Never simply delete a resource block and run apply: without a `removed` block or appropriate state operation, Terraform normally proposes destroying it.

### 10.5. Import into the target state

Declare the corresponding resource block in the new root module and import the object into the target address.

You can use an import block:

```hcl
import {
  to = aws_vpc.shared
  id = "vpc-0123456789abcdef0"
}
```

Or use the CLI:

```bash
terraform import aws_vpc.shared vpc-0123456789abcdef0
```

ID formats depend on the resource and provider. Check the import documentation for the specific resource. After importing, run plan to compare configuration against the real object; adjust HCL if the plan proposes unexpected updates or replacements.

### 10.6. Verify both states

In the source state:

```bash
terraform state list
terraform plan
```

Confirm the moved resource no longer has a binding and the plan does not propose recreating or destroying it.

In the target state:

```bash
terraform state list
terraform state show aws_vpc.shared
terraform plan
```

Confirm the remote ID is exact and the plan does not propose unexpected creations or replacements. Once both sides pass, update outputs/contracts, re-enable pipelines, and announce the new ownership.

### 10.7. Handling migration failures

If the source state has dropped the binding but target import fails, keep the freeze window active. Verify the target state has no duplicate binding, then either re-import into the source state or execute an approved recovery plan.

Never manually overwrite state JSON or blindly restore an old full snapshot if the state may have received other changes. Every recovery step must verify the exact backend/workspace and remote IDs.

## 11. Choosing the Right Migration Tool

### 11.1. `moved` block

The `moved` block is used when a resource address changes within the same state, such as renaming a resource or moving it into a child module. It helps Terraform map the old binding to the new address in the same state.

```hcl
moved {
  from = aws_instance.old_app
  to   = module.application.aws_instance.app
}
```

Do not use `moved` blocks as a mechanism to transfer bindings between two independent backends/states.

### 11.2. `terraform state mv`

`terraform state mv` moves a binding from an old address to a new address within the active state context. It is suited for address refactoring within the same state.

```bash
terraform state mv \
  aws_instance.old_app \
  aws_instance.application
```

When moving resources between independent states/backends, do not assume this command coordinates two remote states as a single transaction. Use a source/target handoff workflow with backups, removing source bindings and importing into target in order.

### 11.3. `terraform init -migrate-state`

`terraform init -migrate-state` helps move state when changing backend configuration—for instance, relocating where a root module's state is stored. It does not automatically split a multi-resource state into multiple states by ownership.

```bash
terraform init -migrate-state
```

When the goal is splitting resource groups into independent states, identify target root modules and transfer each group's bindings through a separate migration procedure.

### 11.4. Tool selection table

| Goal | Typical appropriate approach |
|---|---|
| Change resource address within the same state | `moved` block or `terraform state mv` |
| Bring an unmanaged object into state | Import block or `terraform import` |
| Stop managing while keeping the real object | `removed` block with `destroy = false` or `terraform state rm` |
| Move a group of resources to another root module/state | Source/target state handoff: remove source binding then import into target |
| Relocate state storage for the same root module | `terraform init -migrate-state` per backend migration |

## 12. Risks When Splitting State

| Risk | Why it happens | Mitigation |
|---|---|---|
| Two states own the same resource | Importing into target before removing source binding | Freeze applies, remove source then import target sequentially |
| Resource unintentionally destroyed | Deleting block from source without safely removing binding | Use `removed` block or `state rm` after backup |
| Consumers read a removed output | Contract changed before consumer migration | Keep old output during transition period |
| Applying out of order | Dependency graph does not cross state boundaries | Coordinate pipelines and publish clear contracts |
| State lock does not block cross-state edits | Locks protect only individual states | CI concurrency and change windows for migrations |
| State too small | Splitting resources sharing the same lifecycle and owner | Re-evaluate dependencies and merge where sensible |
| State too broad | Multiple owners and large blast radius | Split by domain, permissions, and lifecycle |
| Data exposure via remote state | Backend read access may expose the entire state | Publish minimal data through another interface |
| Drift during migration | Out-of-band changes during transfer | Freeze changes and verify remote IDs before/after |

## 13. Governing State After Splitting

Each state should have minimum documentation:

- Root module name and backend key/workspace.
- Owning team and approvers.
- Scope of managed resources.
- Required provider identity and backend permissions.
- Input/output contracts published for consumers.
- Dependent states and deployment ordering.
- Backup, locking, migration, and recovery procedures.
- State decommissioning and ownership handoff procedures.

An organization-level state catalog can help teams look up owners, backends, and dependencies. Update the catalog in the same pull request whenever states are added or split.

Never record credentials, secrets, or raw state contents in catalog documentation.

## 14. Decision Example: Should the Shared Network Be Split?

Suppose a single state currently manages a VPC, subnets, route tables, security groups for three applications, and load balancers. The network team wants to deploy routing changes independently; application teams frequently update services and security rules.

Analysis:

- The VPC, subnets, and route tables are owned by the network team.
- Networking has a long lifecycle and lower change cadence than applications.
- Routing changes have a blast radius affecting many consumers.
- Application resources have their own lifecycles and release cadences.
- Security groups can belong to an application if rules serve only that application; shared security policies can belong to the platform/security team.

A design can split into `platform-network` and individual `application` states. The network state publishes VPC/subnet IDs. Application states accept those IDs as inputs or read them from a controlled contract.

When the network team modifies subnets, pipelines must verify consumer compatibility and deploy in order. If a subnet is created solely for a single application with the same owner and lifecycle, it can stay in that application's state rather than putting every network resource into a shared state.

## 15. State Boundary Review Process

1. List resources and remote IDs currently managed by the state.
2. Assign owner, lifecycle, change cadence, dependencies, and blast radius to each group.
3. Identify who needs backend read/write permissions and provider permissions.
4. Group resources that share owner, lifecycle, and deployment unit.
5. Select root modules/backends/workspaces matching the identified boundaries.
6. Define output/data contracts between states and avoid circular dependencies.
7. Estimate operational cost: pipelines, locks, approvals, catalog, and consumer coordination.
8. If splitting existing state, draft a migration plan with backups, freeze, removal, and import.
9. Run plans on both source and target, confirming no unexpected creates or destroys.
10. Update the ownership catalog and re-enable pipelines after both sides confirm.

## 16. Pre-Approval Checklist for State Splits

- [ ] Every resource has a single authoritative owner and owning state.
- [ ] Boundaries reflect lifecycle and change frequency.
- [ ] Blast radius and apply permissions are appropriately scoped.
- [ ] State is not fragmented to the point of excessive cross-state dependencies.
- [ ] Root modules, backend keys, and workspaces are clearly distinguished.
- [ ] Consumers rely on output/data contracts instead of redeclaring owned resources.
- [ ] No circular dependencies exist across states.
- [ ] `terraform_remote_state` is used only when state read permissions are appropriate.
- [ ] Deployment order and CI concurrency are defined.
- [ ] Source/target states are backed up and related applies are frozen.
- [ ] Resources are removed from source without destroying them.
- [ ] Resources are imported into target with exact remote IDs.
- [ ] Plans on source and target show no unexpected creates or destroys.
- [ ] Ownership, backends, and contracts are updated in documentation.

## 17. Self-Assessment Questions

1. Why is state both where bindings are stored and the unit of plan/apply?
2. How do ownership, lifecycle, and blast radius help determine state boundaries?
3. What signs indicate a state is too large?
4. Why does splitting state too small also cause operational difficulty?
5. What is the difference between a root module, a backend, and a CLI workspace?
6. Does the dependency graph automatically bridge across two independent states?
7. What security risk does `terraform_remote_state` carry?
8. Why does state locking not replace a change window when migrating between two states?
9. When do you use a `moved` block, import, a `removed` block, or `terraform init -migrate-state`?
10. What must be verified on both source and target after splitting state?

Learners are ready to design state boundaries when they can clearly explain who owns each resource group, what lifecycle and blast radius that group has, what contracts states use to exchange data, and how to transfer bindings without creating duplicate resources or unintended destroys.
