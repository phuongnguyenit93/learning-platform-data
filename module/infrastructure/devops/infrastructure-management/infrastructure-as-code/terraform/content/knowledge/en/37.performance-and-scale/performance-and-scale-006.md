# Splitting state by ownership and lifecycle rather than resource count alone

Terraform state maps resource addresses in configuration to live objects under management. As a system grows, placing every resource into a single state can slow down plans, prolong state locks, and widen the blast radius of a single apply. However, splitting state solely because resource counts cross an arbitrary threshold often creates hard-to-operate boundaries: teams must exchange data across states, pipelines must coordinate multiple runs, and changing one component can require synchronized updates in multiple places.

A state should represent a boundary with a clear owner, change permissions, and lifecycle. Resource count, refresh duration, plan length, and lock contention are signals for evaluating scalability. They must be weighed alongside dependency depth, security requirements, and team structure. In this Terraform module, state partitioning must support controlled plan/apply workflows, protect state, and enable drift detection without raising operational risk.

## 1. What does state represent?

Terraform state stores the information Terraform needs to match resources in configuration to target platform objects. State can contain:

- Resource and module addresses, plus object identifiers returned by providers.
- Attributes read from APIs and values needed to plan changes.
- Dependency relationships recorded during management.
- Metadata on state version, lineage, and serial.
- Sensitive values placed into state by providers or configuration.

State is neither a full copy of HCL code nor an application data backup. HCL declares desired state; providers read and mutate APIs; state maintains the mapping so Terraform can continue managing objects across runs.

One root module is typically paired with one state. When running Terraform in a root module directory, Terraform interacts with the corresponding backend and workspace to read or update state. When multiple root modules use separate states, each root module can be planned and applied independently along its designed boundary.

Example:

```text
terraform/
  foundation/
    main.tf
    outputs.tf
    backend.tf
  platform/
    main.tf
    outputs.tf
    backend.tf
  workloads/
    main.tf
    backend.tf
```

In this layout, `foundation`, `platform`, and `workloads` are separate root modules. Each root module can use its own state if ownership and lifecycles differ. Child modules invoked from a root module normally reside in that root module's state; creating a child module directory does not automatically create a new state.

## 2. Choosing boundaries by ownership and lifecycle

Before splitting state, identify who owns each resource group and at what cadence it changes. These questions help uncover natural boundaries:

1. **Ownership:** Which team designs, reviews, applies, and troubleshoots this resource group?
2. **Lifecycle:** Alongside which components are these resources created, upgraded, replaced, and destroyed?
3. **Access permissions:** Should who or which pipeline can read state or apply changes be restricted?
4. **Change frequency:** Does this resource group change frequently and independently from the rest?
5. **Dependencies:** Do teams need each other's data during planning? Are dependencies stable and expressible via a small output contract?
6. **Blast radius:** Which services could an incorrect plan or accidental deletion impact?
7. **Atomicity:** Do multiple resource groups need to change together as a near-atomic unit?

For instance, shared networking may have a long lifecycle owned by a foundation team. Kubernetes clusters may be managed by a platform team, while namespaces and workloads are managed by application teams. Splitting along these lines lets application teams deploy frequently without needing permissions to alter networks or clusters.

| Resource group | Typical owner | Lifecycle | Suitable state |
| --- | --- | --- | --- |
| Shared network, subnets, routing | Foundation/network team | Long-lived, tightly controlled changes | `foundation` |
| Kubernetes clusters and node pools | Platform team | Follows platform versions and cluster capacity | `platform` |
| Application namespaces, service accounts, workloads | Application teams | Follows application lifecycle | `workload-<team>` or `workload-<service>` |
| Org-wide DNS zones or shared resources | Network/platform team | Long-lived, restricted change access | Dedicated state by ownership domain if permission boundary needed |

These are guiding examples, not mandatory layouts. A small team may manage networking and clusters in one state if they share ownership, change cadence, and permissions. A large organization may separate them to restrict privileges and blast radius. Boundaries should mirror operational reality.

## 3. Why is resource count alone insufficient?

Resource count is easy to measure, yet two states with identical resource counts can behave completely differently. A state full of simple DNS records can plan faster than a smaller state containing resources requiring multiple API calls or heavy data refreshes.

Factors affecting performance and scalability include:

- **Refresh time:** Providers must query APIs for current state. Some APIs respond quickly; others are slow or rate-limited.
- **Provider complexity:** Resources with huge schemas, numerous data sources, or heavy read operations lengthen plans.
- **Dependency graph:** Tightly coupled dependencies reduce parallel execution and make changes harder.
- **State locking:** Writes to the same state are typically serialized. Multiple pipelines waiting on one lock create contention.
- **State and plan size:** Large state increases download, decryption, processing, and artifact storage overhead.
- **Change volume:** Changing many resources simultaneously produces long plans and bursts of API calls during apply.
- **Permission scope:** One state spanning multiple ownership domains may force overly broad access for people or pipelines.

Measure `terraform init`, refresh/plan durations, lock wait times, and apply times per root module. Track trends across multiple runs rather than reacting to one anomalous plan. If a state is slow because of provider APIs or network latency, splitting state may not solve the root cause.

Resource count can prompt a review as a state grows, but final decisions must weigh blast-radius reduction against cross-state coordination overhead.

## 4. Comparing one large state vs. multiple ownership-scoped states

| Criterion | One large state | Multiple ownership-scoped states |
| --- | --- | --- |
| Internal dependencies | Direct references within a single Terraform graph | Requires data contracts between root modules |
| Plan/apply | One run can span multiple domains | Runs independently per domain |
| Permission scope | Typically requires broader state read/write access | Permissions can be scoped per state |
| Lock contention | Multiple teams on one state wait on each other | Contention is isolated per state |
| Blast radius | One apply can affect many systems | Changes remain bounded to one domain |
| Orchestration | Fewer pipelines, but plans can be huge | Requires pipelines and ordering across domains |
| Complexity | Fewer cross-state contracts | Must manage outputs, versions, and dependencies |
| Resource moves | Usually simpler within one state | Requires formal cross-state ownership transfer |

Neither choice is universally superior. A single state works well when resources always change together under one operating team. Multiple states fit resource groups with distinct permissions, lifecycles, or deployment schedules. Avoid over-splitting down to one state per resource, as contract, pipeline, access, and incident overhead grows rapidly.

## 5. Example layered platform split

Suppose an organization has three layers:

- Foundation creates networking and publishes shared connection info.
- Platform provisions Kubernetes clusters within that network.
- Workloads deploy namespaces and applications onto the cluster.

Dependency diagram:

```mermaid
flowchart TD
    A[Foundation state] -->|network outputs| B[Platform state]
    B -->|cluster connection contract| C[Workloads state]
    C --> D[Application resources]
    B --> E[Cluster resources]
    A --> F[Network resources]
```

Each state has its own root module and backend key. S3 backend example:

```hcl
# foundation/backend.tf
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "foundation/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

```hcl
# platform/backend.tf
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "platform/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

```hcl
# workloads/backend.tf
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "workloads/payments/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

Bucket, key, and region values here are examples. Backend configuration must match the actual backend type, Terraform version, and locking mechanism used by your organization. With S3 backends, verify lock-file locking support in your Terraform version and ensure permissions cover both state and lock objects. Never copy example configs into live environments without validating current backend settings.

Backends are configured per root module. When initializing for the first time or changing backends, Terraform requires `terraform init` with matching settings. Backend blocks do not support standard Terraform variable references; environment-specific settings can be supplied via `-backend-config` or standardized initialization wrappers. Never commit backend secrets into source code.

## 6. Designing output contracts between states

Once state is split, one root module can no longer reference another root module's resources directly. Publish a stable set of outputs so consuming states know how to connect to upstream dependencies.

For example, foundation publishes network details:

```hcl
output "network_id" {
  description = "Shared network ID"
  value       = aws_vpc.shared.id
}

output "private_subnet_ids" {
  description = "List of private subnets for workloads"
  value       = aws_subnet.private[*].id
}
```

Platform can read foundation outputs via `terraform_remote_state`:

```hcl
data "terraform_remote_state" "foundation" {
  backend = "s3"

  config = {
    bucket = "company-terraform-state"
    key    = "foundation/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

resource "aws_eks_cluster" "main" {
  name = "platform-cluster"

  # IAM and node group configuration omitted for brevity.
  vpc_config {
    subnet_ids = data.terraform_remote_state.foundation.outputs.private_subnet_ids
  }
}
```

This illustrates a contract between two states. In real configurations, the cluster resource also requires roles, security groups, Kubernetes version, and other mandatory attributes. Verify against your pinned provider schema.

`terraform_remote_state` is convenient but carries an important security caveat: reading outputs requires backend access to the state snapshot. A state snapshot may contain far more sensitive attributes than the published outputs alone. Therefore, never treat declaring an output as a security boundary between teams.

If consumers only need a few connection values, publish them via a narrower-scoped channel such as a parameter store, secret manager, service catalog, or controlled artifact. For example, foundation can write the network ID and subnet IDs to a parameter store, and platform receives read access only to those parameters. This avoids granting full state read permissions.

Output contracts should:

- Have clear names and documented purposes.
- Expose only data consumers genuinely need.
- Avoid placing secrets or sensitive identifiers in unnecessary outputs.
- Preserve backward compatibility across structural changes.
- Follow versioning conventions or deprecation notices when outputs are renamed or removed.
- Document producer, consumers, and owner.

Avoid letting consumers depend on dozens of internal producer attributes. Smaller contracts let producers refactor internal resources without breaking downstream states.

## 7. Distinguishing state, workspaces, and modules

Three concepts often confused:

| Concept | Purpose | Creates an independent state boundary? |
| --- | --- | --- |
| Child module | Reuse and organize HCL configuration | No; child modules live inside the calling root module's state |
| Workspace | Maintain multiple separate states for one root module configuration | Separate state per workspace, but does not inherently enforce strong access boundaries |
| Separate root module/backend key | Separate configuration, backend, and deployment lifecycle | Yes, when each root module uses its own state/backend |

Workspaces are handy when identical configurations deploy multiple structurally similar copies, such as short-lived test environments. However, workspaces within the same backend often share access controls and pipelines. When production needs stricter access, approvals, or deployment schedules than staging, consider separate root modules/backends/states and dedicated IAM roles.

Child modules break code into reusable pieces without shrinking the root module's state. If the goal is separating ownership or narrowing blast radius, moving code into a child module folder alone will not achieve it.

## 8. Managing dependencies across states

Terraform builds a dependency graph within a single run. That graph does not orchestrate independent states. When platform depends on foundation, pipelines or orchestration systems must ensure foundation is applied and its outputs are ready before running platform.

Typical workflow:

1. Run plan/apply on foundation when networking changes.
2. Verify outputs and live network API status.
3. Run plan/apply on platform with the verified input contract.
4. Wait for the cluster API to be ready and validate access.
5. Run plan/apply on workloads.

Do not make one state automatically re-run every producer just because a consumer needs an output. Doing so expands privileges and risks propagating foundational changes unexpectedly into applications.

Cross-state dependencies must be unidirectional. If foundation needs outputs from platform while platform needs outputs from foundation, the two states form a pipeline-level cycle. Extract shared data into an independent contract or adjust ownership boundaries to break the loop.

When producer outputs change, verify and deploy consumers in sequence. Add contract checks or output schema validation before running consumers. Keep stable identifiers like network IDs under consistent output names long-term, changing them only through planned migrations.

## 9. State locking, concurrency, and access controls

Locking protects state against concurrent writes. Every state needs backend-supported locking configured properly. However, locking one state never creates a cross-state transaction lock.

For instance, foundation and platform could be updated simultaneously because they have separate states. If platform reads a network ID while foundation alters or replaces the network, results can become inconsistent. Pipelines must sequence execution and verify preconditions before deploying consumers.

Operational rules:

- Use a backend with proper locking and never disable locks for speed.
- Allow only one apply stream with write access per state at a time.
- Separate state read permissions from write permissions where supported by the backend and workflow.
- Grant access by owning team; workload pipelines should not hold write access to foundation unnecessarily.
- Protect state and plans as sensitive data; restrict artifact downloads.
- Log the actor, commit, workspace, backend key, and timestamp for every apply.
- Configure pipelines so consumers run only against confirmed producer states.

When backends lock state, apply normally holds the lock throughout the state-mutating phase. Long lock holds can stem from slow refreshes, provider API timeouts, or long sequential chains. Measure lock wait times and execution durations separately to diagnose issues. Never delete lock records or run force-unlock before confirming the lock-holding process has terminated.

## 10. Splitting state to reduce blast radius

Blast radius is the scope of resources exposed to a change or error. Splitting state by owner and lifecycle limits the resources a single plan/apply can touch. Yet separate states do not guarantee safety if one pipeline holds write access to every state or if multiple teams modify the same underlying object through different tools.

A sound design ensures:

- Every infrastructure object has one clearly defined owning state.
- Two states never manage the same live resource.
- State write permissions align with operational responsibility.
- Consumers read only required data from producers.
- Deployments and teardowns are sequenced along dependencies.
- Tightly coupled resources requiring atomic updates stay in the same deployment unit when consistency demands it.

For example, if a security group is shared across multiple applications, one team should own it and publish its ID or contract. Workloads must not redeclare that resource in their own states. If each application needs custom rules, clarify rule ownership and restrict edits to avoid conflicts.

## 11. Workflow for migrating resources between states

Splitting an existing state into multiple states is an ownership transfer, not merely moving HCL files. Ensure every resource ends up managed by exactly one state. Because separate state backends lack cross-state atomic transactions, schedule a maintenance window and prepare a rollback plan.

Reference workflow:

1. **Map ownership.** List resources with `terraform state list`, assign target root modules, owners, providers, and dependencies. Do not split purely by directory names.
2. **Select migration batch.** Prefer groups with clear lifecycles and owners. Record source and destination resource addresses.
3. **Prepare the new root module.** Author HCL matching the existing live objects, configure providers, and set a dedicated backend key. Do not apply creations or deletions yet.
4. **Plan dependencies.** Define producer-consumer outputs/contracts, access controls, and post-split pipeline order.
5. **Freeze applies.** Pause pipelines and manual runs on both source and destination states. Per-state locks do not prevent two states from managing the same object.
6. **Back up states.** Save secure backups of both source and destination states, noting serial, lineage, timestamp, and storage location. State backups can contain secrets.
7. **Import objects into the destination state.** Use `import` blocks or `terraform import` depending on Terraform version and resource provider. Verify import IDs, providers, and resource addresses.
8. **Verify destination state.** Run plan in the destination root module and confirm zero unexpected changes. Adjust HCL to match live objects before proceeding.
9. **Release ownership from source state.** Once destination state is verified, remove old bindings from source state via approved workflow without destroying live infrastructure. With the CLI, `terraform state rm` removes only the state binding, not the live object. Double-check exact addresses before running.
10. **Verify both sides.** Source state no longer tracks moved resources; destination state manages the right objects; plans on both propose no unintended creates or deletes.
11. **Unfreeze pipelines.** Re-enable applies only after ownership maps, contracts, and permissions are updated.

In Terraform 1.5 and later, `import` blocks can declare resource imports in configuration:

```hcl
import {
  to = aws_vpc.shared
  id = "vpc-0123456789abcdef0"
}

resource "aws_vpc" "shared" {
  # Declare desired attributes matching the existing VPC.
  cidr_block = "10.40.0.0/16"
}
```

This is illustrative; resources must declare all required attributes matching the live object and pinned provider schema. Import blocks execute during Terraform plan/apply, so review plans carefully and do not apply during a migration window without approval.

`terraform state mv` and `moved` blocks refactor resource addresses within the same state—such as moving a resource into a child module or renaming it. They do not establish a new independent backend/state. Transferring ownership to another state requires importing into the destination state and removing bindings from the source state under a controlled plan.

If a migration stalls midway, maintain the freeze, determine which state currently tracks each resource, and cross-check backups. Never run apply on both states to "fix" overlapping management. Restore ownership per the runbook and resume pipelines only once mappings are unambiguous.

## 12. Common design mistakes

| Design mistake | Consequence | Correction |
| --- | --- | --- |
| Splitting state at a fixed resource count | Different lifecycles stay mixed; small states still have tangled dependencies | Identify owners, lifecycles, permissions, and dependencies first |
| One state per resource | Multiplies backend keys, pipelines, outputs, and failure points | Group resources sharing ownership and lifecycle |
| Creating child modules expecting separate states | Child modules remain in the root module's state | Create separate root modules/backends when independent states are truly needed |
| Using workspaces as security boundaries | Backend permissions may still expose multiple workspaces | Separate backends, IAM roles, or state keys with scoped access |
| Two states managing the same object | Applies can overwrite or destroy each other's changes | Establish a single owner and complete state handoff |
| Consumers reading too much remote state | Tight coupling and overbroad state read permissions | Publish minimal outputs via contracts or configuration stores |
| Skipping cross-state pipeline orchestration | Consumers run before producers are ready | Enforce ordering, output validation, and readiness checks |
| Splitting resources requiring atomic updates | Partial deployments across multiple states | Keep tightly coupled resources in one deployment unit or design compensating orchestration |
| Running force-unlock casually | Risks allowing two processes to write state concurrently | Verify lock owner and process status before clearing locks |

## 13. Assessing when to split state

Consider splitting state when one or more signs apply:

- Multiple teams require independent apply rights and should not hold write access to each other's states.
- Resource groups have clearly distinct lifecycles or deployment cadences.
- One plan/apply exposes too broad a scope compared to routine changes.
- Lock contention or plan duration grows due to multiple teams sharing one state.
- Sensitive state data must be isolated by ownership domain.
- A small, stable output contract can cleanly bridge teams.

Keep a shared state when resources must change together, share an owner, and are coupled so tightly that splitting makes operations harder to control. If performance is the sole concern, measure refresh, API latency, concurrency, and provider behavior first. Optimizing providers, trimming redundant data sources, tuning pipelines, or raising API capacity may solve the problem without changing state architecture.

Any state-split decision should come with brief documentation covering:

- Resource scope and owner.
- Backend, workspace, and access permissions.
- Published contract outputs.
- Consumers and deployment order.
- Locking and apply coordination rules.
- Import/migration and recovery procedures.
- Metrics tracking plan time, lock wait, and change frequency.

## 14. Scenario exercise

A platform currently uses one state to manage networking, a Kubernetes cluster, DNS, and workloads for three applications. The network team deploys a few times a month, the platform team upgrades the cluster on its own schedule, and application teams deploy multiple times a day. Application pipelines frequently wait on the state lock even when updating a single Deployment image.

Redesign the state boundaries:

1. Identify owners and lifecycles for networking, cluster, DNS, and each workload.
2. Decide which resource groups should stay in the same state due to tight dependencies and joint updates.
3. Propose backend keys and access permissions per state.
4. Select the minimal data published from network to cluster, and from cluster to workloads.
5. Define which pipeline runs first and what readiness checks prove a producer is ready.
6. Draft a migration plan with apply freeze, state backups, imports, old binding removals, and verification.
7. Propose metrics proving the split reduces lock wait times and blast radius.

One design might keep shared networking and DNS in a foundation state, the cluster in a platform state, and each application's workloads in its own state if teams have independent permissions and release cadences. However, if a DNS record is created and deleted alongside an application, it may belong in the workload state. Justify choices using ownership, lifecycle, and dependency contracts rather than resource counts alone.

## 15. Self-check questions

1. Why is resource count insufficient for defining state boundaries?
2. Distinguish root modules, child modules, and workspaces in state management.
3. How does a dedicated state limit blast radius and access permissions?
4. Why must `terraform_remote_state` be evaluated for access permissions and sensitive data?
5. Why does per-state locking not replace pipeline orchestration across multiple states?
6. Contrast `terraform state mv` with transferring resource ownership to another state.
7. When should multiple resources remain in the same state to guarantee synchronized updates?
8. What steps must finish before unfreezing applies after a state migration?

State partitioning is a decision about ownership, lifecycle, and operations. When boundaries reflect how the organization actually manages infrastructure, Terraform plans within sensible scopes, cuts contention, and contains change impact. When boundaries rely purely on an arbitrary resource threshold, coordination costs and cross-state risks can outweigh performance gains.
