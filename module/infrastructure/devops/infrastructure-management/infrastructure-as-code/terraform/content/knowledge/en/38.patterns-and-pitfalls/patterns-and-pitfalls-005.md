# Avoiding Overly Broad States or Cyclic Dependencies Between Many States

In the **Patterns and Pitfalls** chapter of the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, this lesson covers how to choose Terraform state boundaries so a system can be changed, operated, and recovered in a controlled manner. An overly broad state forces multiple teams and deployment lifecycles to share a single lock, access permissions, and blast radius. Conversely, splitting states too finely can create a dense web of dependencies, forcing pipelines to run in complex sequences and even introducing cycles between states.

Good design balances three factors: each state has a clear scope of ownership, states exchange data through stable output contracts, and dependency relationships between them form a directed acyclic graph (DAG). Terraform builds a dependency graph within a single plan run of one state; independent states do not automatically share a unified deployment graph. Therefore, state boundaries are also coordination, security, locking, and recovery boundaries that teams must design intentionally.

## Learning Objectives

After this lesson, learners will be able to:

- Explain the impact of overly broad states and overly fragmented states.
- Choose state boundaries based on lifecycle, ownership, change frequency, security, and dependencies.
- Distinguish Terraform modules from state and understand the limitations of CLI workspaces.
- Design unidirectional dependency flows, and identify and untangle cyclic dependencies between states.
- Share data across states through outputs with clear contracts and select mechanisms matching security requirements.
- Plan state splits or merges, inspect plans, and prevent two states from managing the same resource.

## 1. State as a management and operational boundary

Terraform state maps resource addresses in configuration to real-world objects on target platforms. State also records attributes needed for Terraform to plan changes. Every `plan`, `apply`, refresh, or state command operates against the state of the currently selected root module and backend.

When unrelated components reside in the same state, a minor change may have to wait for the lock of the entire state. Anyone with state read access may see data from more systems than necessary. A failure during apply or a state restore can affect multiple resource groups at once.

When every small resource group is split into its own state despite dense interdependencies, operations teams must manage numerous backend keys, access permissions, pipelines, backups, and deployment schedules. A change in one state may trigger cascading updates across other states. If states reference each other's outputs bidirectionally, deployments form a dependency cycle with no safe ordering.

| Design | Benefits | Costs or risks |
|---|---|---|
| One large state for multiple systems | Fewer backend keys and fewer coordination steps | Shared lock, broad read permissions, large plans, wide incident and recovery blast radius |
| One state per small resource | Narrow scope per state | Excessive interface contracts, complex pipelines, many synchronization steps, hard to change atomically |
| State aligned with ownership and lifecycle boundaries | Clear change scope and access control; dependencies can form a DAG | Requires designing inter-state contracts and layered deployment workflows |

There is no universal optimal number of states for every system. A sound boundary is where one team can manage a set of resources with a relatively cohesive lifecycle and responsibility while providing stable values to dependent teams.

## 2. Which criteria guide state boundaries?

Do not split state merely because a resource type has its own HCL block, or merge everything into one state just to reduce directory count. Evaluate the following criteria together.

### Lifecycle and rate of change

Resources typically created, upgraded, and destroyed together can fit well in a single state. For example, an application cluster and tightly coupled components can be managed together if they share an owning team and release process.

Conversely, a shared foundational network serving many applications usually has a longer lifecycle. Daily application configuration changes should not force pipelines to plan across the entire core network. Separating the network into its own state allows application teams to consume published network IDs without needing write access to the network state.

### Ownership and access permissions

State is an important security unit because it can contain sensitive values. If two teams have different read permissions, or one team is allowed to modify resources while another only consumes outputs, consider splitting state. Remote state read access can be broader than viewing a handful of outputs published in Terraform code.

Ownership boundaries must answer: which team is responsible for modifying resources, who can run `apply`, who handles drift, who takes backups, and who performs recovery during an incident. A single resource should never simultaneously be managed by two states.

### Dependencies and independent changeability

Resources with dense dependencies that require atomic changes or frequent joint updates often belong in the same state. Components that can consume stable information via outputs or APIs and evolve independently are better suited to separate states.

If splitting two resources means nearly every change to resource A also requires updating B, the split may simply shift complexity from the Terraform graph into the pipeline. Re-evaluate the boundary or establish a stable interface between them.

### Scale, locking, and blast radius

Large states can increase read, refresh, and planning times, as well as the likelihood of operators waiting on the same lock. Splitting states by independently changing groups reduces lock contention and limits the impact of a single apply. However, each new state also requires its own backend, access policy, retention, alerting, and recovery procedure.

### Environments and compliance requirements

Development, staging, and production typically need separate states to isolate permissions, data, and deployment schedules. When environments require distinct cloud accounts, subscriptions, projects, regions, or encryption policies, use independent backend keys and access permissions. Simply switching CLI workspaces does not provide a security boundary equivalent to isolated backends or accounts.

## 3. Modules, workspaces, and states serve different roles

These three concepts are often confused during project design:

| Concept | What problem does it solve? | Does it create an independent state? |
|---|---|---|
| Module | Organizes and reuses HCL configuration | No. Child modules normally share the root module's state |
| CLI workspace | Uses multiple states for the same configuration and backend | Creates per-workspace state, but does not automatically create independent access boundaries or lifecycles |
| Separate backend key / root configuration | Separates state storage and operational workflows | Yes, when backend configs and permissions are designed independently |

Splitting a large configuration into multiple modules improves readability and reuse, but does not shrink state scope. If modules are called from the same root module, Terraform still builds a single graph and writes to the same state. To achieve independent state boundaries, you need separate root configurations or deployment units, each using appropriate backend keys and access controls.

CLI workspaces are helpful when the same configuration is deployed as similar replicas in one backend. However, workspaces typically share backend configurations, authentication mechanisms, and storage access permissions. Workspaces are not a strong security boundary for environments with differing access control requirements. Review your project's workspace model before choosing it as an environment boundary.

## 4. Designing a unidirectional dependency graph

When splitting states, sketch the dependency relationships before creating backend keys. A common structure has long-lived foundational layers feeding information to upper layers:

```mermaid
flowchart TD
    A[Foundation: accounts, DNS zones, shared identities] --> B[Network: VPC, subnets, routes]
    B --> C[Platform: cluster, node pools, add-ons]
    C --> D[Workloads: namespaces, applications, services]
    A --> D
```

In this diagram, each state publishes a set of outputs required by the next layer. Network changes may require re-evaluating the platform layer, while workload changes normally do not touch the network state. Pipelines deploy from foundation up to workloads; during teardown, the order generally runs in reverse after dependent components are handled.

Characteristics of a healthy dependency graph:

- Arrows clearly show which state supplies information to which state.
- Dependency relationships flow primarily in one direction, from foundational layers to consuming layers.
- Inter-state outputs are small in number, clear in meaning, and infrequently changed.
- No two states need to read each other's outputs to complete a single deployment.
- Every resource has a single owning state.

Terraform automatically builds its dependency graph within a single plan run. If the `platform` state reads outputs from the `network` state, Terraform does not automatically ensure the pipeline applied the latest version of `network` before running `platform`. That is the responsibility of the CI/CD orchestrator or release workflow. Splitting state means you must design deployment ordering and cross-step failure handling.

## 5. Sharing data across states via output contracts

The producer state should publish only what consuming states actually need. For example, the network state can provide the VPC ID and list of private subnets to a cluster deployment state.

In the root configuration of the network state:

```hcl
output "network_contract" {
  description = "Network details published for consuming states"
  value = {
    vpc_id             = aws_vpc.main.id
    private_subnet_ids = aws_subnet.private[*].id
  }
}
```

In the root configuration of the cluster state:

```hcl
variable "state_bucket" {
  type        = string
  description = "Bucket storing platform Terraform state"
}

variable "aws_region" {
  type        = string
  description = "Region hosting state and infrastructure"
}

data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = var.state_bucket
    key    = "network/prod/terraform.tfstate"
    region = var.aws_region
  }
}

module "cluster" {
  source = "./modules/cluster"

  vpc_id             = data.terraform_remote_state.network.outputs.network_contract.vpc_id
  private_subnet_ids = data.terraform_remote_state.network.outputs.network_contract.private_subnet_ids
}
```

This example illustrates a network state stored in S3 and a cluster state reading its output. Backend authentication must be configured according to the runtime environment; never embed access keys or secrets in HCL. The consuming root module must run after the network state has been initialized and populated with the corresponding outputs.

`terraform_remote_state` is convenient for reading outputs, but the consumer needs permission to read the state object. In many backends, that permission grants read access to the entire state contents, including sensitive values not exposed as outputs. If teams have differing trust levels, consider a narrower data interface such as Parameter Store parameters, DNS, a secret manager, an internal API, or provider data sources. Never export secrets in outputs simply to pass them between states.

### Output contracts must remain stable

Inter-state outputs form an interface that consuming states depend on. Use meaningful names, document purposes, maintain clear data types, and publish only necessary fields. Renaming an output or altering an object's structure can break consumers even while the underlying infrastructure remains healthy.

When a contract change is required, roll it out in phases: add the new output, update consumers to read the new output, confirm all consumers have switched over, and only then remove the old output. For major changes, version the contract explicitly or keep both formats during a transition period.

Do not use outputs to share data merely out of convenience. If a consumer can query a stable resource using a data source with appropriate permissions, direct lookup can reduce coupling to the producer state's structure. However, pick a single source of truth and avoid configurations that both read outputs and independently look up the same resource inconsistently.

## 6. Identifying and breaking cyclic dependencies

Cyclic dependencies occur when two states need information from each other in order to deploy. For example, the `network` state exports subnet IDs to the `platform` state, while the `network` state also needs a role ARN created only in the `platform` state to complete network configuration. In that case:

```mermaid
flowchart LR
    A[Network state] -->|subnet IDs| B[Platform state]
    B -->|role ARN| A
```

No deployment order can resolve this loop if both outputs become available only after their respective states apply successfully. Running `network` first lacks the role ARN; running `platform` first lacks the subnet IDs. Retrying pipelines cannot fix a cyclic design.

### Approach 1: Extract shared components into a foundational state

If both states need a shared resource, move ownership of that resource into a foundational state with an appropriate lifecycle. Both consuming states read outputs from the foundational state; the foundational state never reads consumer outputs back.

For example, if multiple applications need a private DNS zone, the foundation state owns the zone and publishes the zone ID. Application states create their own records inside that zone. Foundation does not need to read IP addresses or service names created by applications in order to exist.

### Approach 2: Reverse ownership responsibility

Sometimes a cycle happens because one state is managing a resource that belongs to a different group. Transfer ownership to the state whose lifecycle and responsibility fit better. For example, the network state should not have to manage an IAM role dedicated solely to a workload if that role belongs in an identity or workload state.

### Approach 3: Supply inputs at deployment time

If a value does not need to be managed by the producer state, it can be passed into the consumer by the pipeline, configuration system, or a controlled API. This suits environment metadata or identifiers provisioned by another process. Document the source of truth, validate types, and verify values before planning.

### Approach 4: Use data sources to look up stable resources

A consumer can use a provider data source to look up an existing resource instead of reading the entire producer state. This works when the resource has a stable name or ID and the API can query it. Ensure read permissions, sufficiently specific filters, and unambiguous results across environments.

Never break a cyclic dependency by manually copying outputs across `.tfvars` files without a synchronization process. That only hides the loop, produces stale values, and obscures the source of truth.

## 7. Signs that a project is merging or splitting states poorly

| Observable symptom | Potential issue | Direction to investigate |
|---|---|---|
| Pipelines frequently wait on state locks despite changes to different systems | Multiple teams share an overly large state | Split by owning team and independent lifecycle |
| Plans take a long time even for tiny changes | State contains many unrelated resources or overly broad refresh | Review root module scope and state boundaries |
| A team needs read access to many systems' states just to get one ID | Inter-state contract is too broad | Publish narrow data via outputs or a configuration system |
| Changing one output breaks multiple pipelines | Consumers tightly coupled to output structure | Stabilize contracts, add new outputs in phases |
| One deployment requires running a long chain of states | Over-fragmentation or dense coupling | Merge components with the same lifecycle or reduce dependency edges |
| Two states read each other's outputs | Cyclic dependency | Extract shared resources or reassign ownership |
| Two states declare the same physical resource | Overlapping ownership | Choose a single owning state and plan an ownership transfer |
| A change in dev can impact production | Poorly isolated environment boundaries or permissions | Separate backends, keys, credentials, and pipelines per environment |

Do not use resource count or HCL line count as the sole criterion. A state with many resources can still be reasonable if they belong to the same system and change together. Conversely, a small state can still be poorly designed if it reads numerous outputs, depends on many pipelines, and cannot deploy independently.

## 8. Safe state-splitting procedure

Splitting state changes Terraform ownership over existing resources. If performed without controls, Terraform may propose recreating or deleting resources, or two states may end up managing the same object. Follow this sequence:

1. **Inventory the current state.** Record backend, workspace, lineage, serial, resource addresses, real-world IDs, modules, dependencies, and current owning teams.
2. **Define new boundaries.** Determine which resources stay in the source state, which move to the target state, and which outputs must be published. Sketch the new DAG to detect cycles before editing configuration.
3. **Prepare consumers and producers.** Create minimal output contracts, required read permissions, and deployment order. Never expose secret data.
4. **Freeze writers.** Pause applies and related state operations. Confirm locks are released through proper procedures and no other pipelines are running.
5. **Back up and record metadata.** Save a complete state backup before moving, protect the file, and record lineage/serial for verification.
6. **Transfer resource ownership.** Use state move or import workflows appropriate for your backend and Terraform version. If migrating via import, coordinate adding the resource to the target state and removing the binding from the source state so only one state ultimately manages the object. Never run `apply` in either state during the transition window.
7. **Verify each state independently.** Plan the source state to confirm it no longer tries to create, replace, or destroy moved resources. Plan the target state to confirm resources are recognized properly and not proposed for unexpected creation.
8. **Verify orchestration.** Test pipelines in DAG order, confirm producer outputs exist before consumers run, and evaluate failure handling between steps.
9. **Reopen deployments and document.** Record new state ownership, backend keys, output contracts, access permissions, and rollback plans. Re-enable writers only after both sides are verified.

If you are only renaming resource addresses within the same state during module refactoring, `moved` blocks or `terraform state mv` can preserve mappings. That is an in-state address refactor; it does not create a new backend or state boundary by itself. Moving resources between two independent backends requires a dedicated workflow and tracking ownership transfer on both sides.

## 9. Architecture selection example

A platform team manages AWS infrastructure for several products. VPCs and subnets change a few times a year, Kubernetes clusters are upgraded on a platform schedule, and applications release multiple times a week. Three teams have different access permissions and deployment schedules.

A sound structure could include:

| State | Owned resources | Published outputs |
|---|---|---|
| `foundation-prod` | Shared resources, DNS zones, account-level platform config | Zone IDs, required platform identifiers |
| `network-prod` | VPC, subnets, routes, gateways, shared security boundaries | VPC ID, subnet IDs, stable network metadata |
| `platform-prod` | Kubernetes cluster, node pools, platform add-ons | Cluster endpoint/ID and required non-secret connection details |
| `orders-prod` | Namespaces, services, and dedicated infrastructure for orders app | Published service endpoints or identifiers |
| `billing-prod` | Namespaces, services, and dedicated infrastructure for billing app | Published service endpoints or identifiers |

Applications consume network and platform information via contracts. Changing the `orders` configuration does not lock the `billing` state. The network team can update subnets without managing application configs. Pipelines run foundation before network, network before platform, and platform before workloads. If one workload needs details from another workload, evaluate whether that service metadata should be exchanged via DNS or a service registry rather than forcing two Terraform states to depend directly on each other.

This architecture is only an example. If a product has a small team owning networking, cluster, and workloads together, changing on the same schedule and requiring synchronized deployments, merging some layers may be simpler. Decisions should rest on actual ownership, lifecycle, security, and dependency structure.

## 10. Self-check

1. Why does splitting a root module into multiple child modules not automatically reduce Terraform state scope?
2. Under what circumstances does a large state increase operational and security risks?
3. Why can splitting every single resource into its own state complicate deployment workflows?
4. If the `network` state needs an output from `platform` while `platform` also needs an output from `network`, what ways can break the dependency cycle?
5. When moving resources to a new state, what must be verified to avoid having two states manage the same object?

Choose state boundaries according to resource ownership and lifecycle. Keep inter-state dependencies unidirectional, publish data through stable contracts, and verify both source and target states before reopening pipelines. That organization lets Terraform manage scalable infrastructure while preserving change control and recoverability.
