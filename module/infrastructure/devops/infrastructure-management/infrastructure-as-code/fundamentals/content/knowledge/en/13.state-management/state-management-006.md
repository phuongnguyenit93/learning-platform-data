# Partitioning State by Ownership and Blast Radius

Terraform state records the resources managed by a configuration scope. As a system grows, a team must decide which resources belong in the same state and which resources should be managed separately. This decision directly affects access permissions, the scope of each plan/apply, independent deployability, and cross-team coordination.

A practical way to partition state is based on **ownership** and **blast radius**. Resources sharing the same responsible team, lifecycle, and change requirements can usually live in the same state. Shared components, components with different administrative permissions, or components capable of causing broad impact should be considered for separation.

State partitioning is not simply splitting configuration files into multiple directories. It defines resource management boundaries, state read/write permissions, and how deployments coordinate with one another.

## 1. What management scope does state represent?

Terraform state maps resource addresses in a configuration, such as `aws_instance.orders_api`, to identifiers and attributes of real resources. When running plan, Terraform uses the configuration, state, and data read from providers to determine proposed changes.

A root module is typically initialized with one backend and one active state. Resources within that scope are managed together. Multiple child modules called from one root module still belong to that same state; creating separate modules does not automatically create state boundaries.

For example, a single root module might call a network module, a database module, and an application module. Even though the code is split across multiple module directories, Terraform still manages that deployment's resources in the same state.

Conversely, two independent root modules can share the same module while using different backend keys. Each root module will have its own state and manage a separate set of resources.

Three concepts must be distinguished:

| Concept | Role | Meaning for management boundaries |
|---|---|---|
| Module | Packages code, input variables, and outputs | Reuses configuration; does not split state by itself |
| Root module | Entry point for a Terraform run | Defines the configuration scope being planned |
| State/backend | Stores bindings for managed resources | Establishes state boundaries and access permissions |

Therefore, when talking about "splitting state," a team must determine which root module manages which set of resources, which backend stores each state, and which identities have permission to operate on each state.

## 2. Why does state partitioning matter?

If an organization's entire infrastructure resides in one large state, a minor change may require reading and evaluating a vast number of unrelated resources. State write permissions may also cover more systems and teams than necessary.

If state is split into too many tiny pieces, interdependent components must coordinate across many deployments, shared interfaces, and backends. Changing a single feature may require updating multiple states in an exact order.

Sensible partitioning balances several factors:

- **Blast radius:** an apply should affect a directly related set of resources.
- **Ownership:** the responsible team can manage its state without needing write access to another team's state.
- **Lifecycle:** resources with similar creation, update, and decommissioning cycles can be managed together.
- **Change frequency:** foundational components that change rarely can be separated from frequently deployed applications.
- **Security:** state contains sensitive information and must be restricted to authorized people and systems.
- **Coordination:** teams can deploy independently when interfaces between states are clearly defined.

## 3. Choosing boundaries by ownership

Ownership is the first question: which team is responsible for designing, deploying, maintaining, and troubleshooting the resources?

For example, an e-commerce platform might have these teams:

| Team | Ownership scope | Typical resources |
|---|---|---|
| Platform | Shared foundational infrastructure | VPCs, subnets, route tables, network connectivity, shared DNS |
| Database | Shared data services | Database clusters, backup policies, parameter groups |
| Orders | Dedicated components of the orders service | Compute, service security groups, autoscaling |
| Payments | Dedicated components of the payments service | Compute, service security groups, queues |
| Security | Organization-wide security policies and controls | Guardrails, policies, logging baselines |

Resources owned by one team and changed under the same workflow should generally reside in a state that team can manage. This clarifies who is allowed to apply, who approves plans, and who is accountable when drift occurs.

Do not split state purely by team name if the actual resources have overly tight lifecycles or dependencies. For example, separating a database instance from its subnet configuration could mean network changes require coordinating across multiple states. Evaluate both technical relationships and operational responsibilities before choosing boundaries.

## 4. Choosing boundaries by blast radius

Blast radius is the scope of systems that can be impacted when a change or incident occurs. The larger the state and the broader the apply permissions, the more resources a mistaken operation can affect.

You can evaluate blast radius with these questions:

- If a plan proposes deleting resources, which services could be impacted?
- If a state is corrupted or locked, which teams are blocked from deploying?
- If pipeline credentials are exposed, which resources can be modified?
- If a foundational module changes, how many applications must redeploy?
- If state must be restored, does the restoration scope cover unrelated systems?

A single shared state for networking, databases, and multiple application services gives one team's pipeline the ability to alter a wide scope. Separating components by ownership and impact helps constrain permissions and reduce the number of resources appearing in each plan.

However, overly small states can create operational blast radius in another way: a single change requires multiple applies across many states, and one failed step can leave the system in a half-deployed state. Thus, choose boundaries independent enough to reduce risk while keeping changes that routinely happen together in an easily coordinated workflow.

## 5. Example state partitioning for a multi-service platform

Suppose an organization has a shared VPC, a database cluster, and two services: orders and payments. Each team has its own permissions and deployment schedule.

A reference partitioning layout:

```text
infrastructure/
├── modules/
│   ├── network/
│   ├── database/
│   └── service/
└── live/
    ├── platform-network/
    │   └── main.tf
    ├── shared-database/
    │   └── main.tf
    ├── orders/
    │   └── main.tf
    └── payments/
        └── main.tf
```

Each directory under `live/` is a root module with its own backend key and state:

| Root module | Owner | Resource set | Example state key |
|---|---|---|---|
| `platform-network` | Platform team | VPC, subnets, routes, endpoints | `platform/network/terraform.tfstate` |
| `shared-database` | Database team | Database, subnet group, backup policy | `shared/database/terraform.tfstate` |
| `orders` | Orders team | Compute, queues, and orders-specific configuration | `services/orders/terraform.tfstate` |
| `payments` | Payments team | Compute, queues, and payments-specific configuration | `services/payments/terraform.tfstate` |

Deployment-level dependency graph:

```mermaid
flowchart TD
    NET["State: platform-network"]
    DB["State: shared-database"]
    ORD["State: orders"]
    PAY["State: payments"]
    NET --> DB
    NET --> ORD
    NET --> PAY
    DB --> ORD
    DB --> PAY
```

The diagram represents conceptual data ordering and foundational prerequisites. Terraform does not build a single dependency graph across multiple independent states. Arrows between states represent relationships that pipelines or operational procedures must orchestrate; they do not automatically become execution order inside a single plan/apply command.

For example, when provisioning a new environment, pipelines can deploy networking first, database next, and then orders and payments. When changing only orders compute configuration, the orders pipeline can run independently if network and database interfaces have not changed.

## 6. Configuring separate backends per state

You can use a single protected S3 bucket to store multiple state keys, or use separate backends per scope if stronger permission isolation is needed.

In a root module, the S3 backend can be declared without credentials:

```hcl
terraform {
  backend "s3" {}
}
```

The network root module can be initialized with:

```hcl
bucket       = "org-iac-state"
key          = "platform/network/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
```

The orders root module uses a different key:

```hcl
bucket       = "org-iac-state"
key          = "services/orders/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
```

The S3 lockfile example requires a Terraform version and backend supporting `use_lockfile`. If your organization uses another locking mechanism, apply the verified configuration.

Sharing one bucket does not mean every team needs read and write permissions to every object. IAM policies should restrict the platform team's role to the network prefix, the database team to the database prefix, and the orders team to the orders state. Bucket administration, encryption, versioning, and recovery permissions should be restricted to the responsible platform team.

## 7. Separating access permissions by state

Splitting state creates a useful security boundary only when backend and cloud resource permissions also align.

Reference permission model:

| Identity | Read state | Write state | Modify resources |
|---|---|---|---|
| Platform pipeline | Network state | Network state | Assigned network resources |
| Database pipeline | Database state and published network info | Database state | Database resources |
| Orders pipeline | Orders state and required interfaces | Orders state | Orders resources |
| Payments pipeline | Payments state and required interfaces | Payments state | Payments resources |
| Auditor/read-only | Per approved scope | No | No |

State can contain sensitive information, including values marked `sensitive` in configuration. Consequently, state read permissions must be carefully reviewed; granting permission to read outputs does not necessarily mean granting permission to read the entire state.

Beyond backend permissions, provider permissions must also be separated. A pipeline with write access only to the orders state but an account-wide admin IAM role can still alter resources outside the orders scope through other actions. State access permissions and cloud resource permissions must both follow ownership boundaries.

## 8. Sharing information between states

When state is partitioned, one root module may need information created by another root module. For example, orders needs the VPC ID, subnet IDs, and database endpoint published by foundational states.

Several ways to share information exist:

- Terraform remote state.
- Parameter Store or configuration services.
- Service catalogs or internal registries.
- APIs providing platform metadata.
- Pipelines passing verified outputs between steps.

### 8.1. Remote state

Example of the orders root module reading outputs from the network state:

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "org-iac-state"
    key    = "platform/network/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

module "orders_service" {
  source = "../../modules/service"

  vpc_id     = data.terraform_remote_state.network.outputs.vpc_id
  subnet_ids = data.terraform_remote_state.network.outputs.private_subnet_ids
}
```

This approach is convenient when root modules already use Terraform and the backend can be shared safely. However, remote state read access generally allows reading the entire state object, not just the referenced outputs. Do not grant broad permissions to a consumer simply because it needs a few IDs.

### 8.2. Publishing outputs via Parameter Store

If a narrower access boundary is required, the network team can publish only the needed values:

```text
/platform/network/prod/vpc-id
/platform/network/prod/private-subnet-ids
/platform/network/prod/endpoint-dns
```

Orders is only granted read permission for the parameters it needs. This reduces the need to read an entire state and allows the interface to be managed independently. Teams must agree on formats, versioning, update permissions, and notification workflows when values change.

Whichever method is used, shared outputs should act as a contract with a clear owner. Consumers should not access internal details directly or guess resource names.

## 9. Locking and concurrent deployments

Terraform backends provide state locking to prevent multiple processes from writing to the same state at once, provided the backend supports it and locking is properly configured.

Locking is scoped per state. If orders and payments use two separate states, both pipelines can run concurrently without blocking each other. This is a benefit of state partitioning when teams are genuinely independent.

However, separate locks do not coordinate cross-state dependencies. The orders pipeline might read old network outputs while the network pipeline is changing interfaces. Therefore, foundational changes affecting consumers require separate release and compatibility processes.

Teams should:

- Never disable locking to quickly bypass a waiting pipeline.
- Never delete locks or edit state manually without identifying the lock-holding process.
- Restrict backend write permissions and use supported locking mechanisms.
- Maintain timeouts and runbooks for handling stale locks.
- Coordinate pipelines when changing multiple interdependent states.
- Avoid having two states manage the same real resource.

## 10. When should states be combined or split?

There is no single optimal state size for every system. Use these criteria:

| Criterion | Consider same state | Consider separate states |
|---|---|---|
| Ownership | Same team and same approval workflow | Different teams or owners |
| Lifecycle | Created, updated, and deleted together | Independent lifecycles |
| Change frequency | Usually changed together | One part changes much more frequently |
| Blast radius | Impact confined within the same service scope | One part has broad impact or high sensitivity |
| Security | Same read and write permission level | Separate access control needed |
| Dependencies | Tightly coupled and requires a combined plan | Stable interface exists to coordinate across deployments |
| Operations | Same on-call and recovery team | Separate deployment schedules and responsibilities |

For example, a security group serving only one service can usually stay in that service's state. A VPC shared across multiple services typically fits a platform state. A shared database may need its own state if the database team independently owns, controls backups for, and approves changes to it.

Avoid both extremes:

- One monolithic state giving every team overly broad permissions and change scope.
- Dozens of tiny states turning every change into a complex deployment chain with hard-to-manage compatibility.

## 11. Coordinating changes across multiple states

When a change stays within one state, the owning team can plan, review, and apply via its own pipeline. When a change impacts multiple states, an ordering and compatibility plan is needed.

For instance, the platform team wants to replace a subnet CIDR currently used by orders and payments. A safe workflow might be:

1. Inventory current consumers and dependencies.
2. Determine whether the change can run in parallel or requires a transition phase.
3. Generate a plan for the network state and assess impact on services.
4. If needed, create new subnets and publish new outputs first.
5. Update each service to use the new subnets.
6. Verify traffic, applications, and rollback capability.
7. Decommission old subnets only after all consumers have switched over.

Specific implementation depends on network architecture and resource migration capabilities. Some changes require creating parallel resources and shifting traffic; do not assume every network attribute updates in place.

Pipelines can use multiple stages to represent the sequence:

```mermaid
flowchart TD
    A["Review network change"] --> B["Apply compatible network"]
    B --> C["Publish new outputs"]
    C --> D["Plan and apply orders"]
    C --> E["Plan and apply payments"]
    D --> F["Verify consumers"]
    E --> F
    F --> G["Decommission old resources if safe"]
```

This is orchestration at the CI/CD or release-process level. Terraform does not create an atomic transaction across multiple backend states; if one stage fails, the team must be able to resume, repair, or roll back each scope individually.

## 12. Moving resources from one state to another

State boundaries may need adjustment when an organization changes ownership, splits out a service, or narrows blast radius. This is a sensitive operation because state determines which resources Terraform manages.

A migration workflow should include:

1. **Inventory:** identify exact resource addresses to move, dependency relationships, and source/target states.
2. **Change freeze:** pause pipelines and manual operations on both scopes during the transition.
3. **Backup:** save secure copies of both source and target states; verify recoverability.
4. **Prepare target configuration:** declare matching resources in the new root module and verify provider, backend, and permissions.
5. **Transfer management:** use a state transfer procedure or untrack in the source and import into the target, ensuring no window exists where two states manage the same resource.
6. **Verify:** run plan in both root modules; confirm no unintended recreate or delete actions occur.
7. **Reopen pipelines:** resume deployments only after the new state is verified and consumers operate properly.

`terraform state rm` only removes an address from state without deleting the real resource. `terraform import` binds an existing resource to an address in the target state; after import, the configuration must match the desired state. Perform these operations under a tested plan with state backups and proper permission controls.

Never leave two states managing the same resource. Doing so can cause both pipelines to propose changes or one pipeline to delete a resource the other still thinks it owns.

## 13. Auditing and observing state partition quality

State partitioning must be reviewed over time. As organizations, services, or ownership evolve, old boundaries may no longer fit.

Signs that warrant re-evaluation:

- One state contains too many resources belonging to different teams.
- Unrelated pipelines frequently wait on the same state lock.
- Application teams hold unnecessary read or write access to foundational state.
- Every minor change plans across a very large scope.
- Independent states frequently require simultaneous updates without stable interfaces.
- Resources are declared in multiple states or lack clear team ownership.
- Restoring state requires coordinating multiple unrelated teams.

You can track resource counts, plan/apply durations, lock contention frequency, state change frequency, pipeline failures, and drift counts. These metrics help identify whether a state is too large, too small, or poorly bounded by ownership.

During periodic reviews, inspect backend policies, state access permissions, resource lists, published outputs, pipelines, and ownership documentation.

## 14. Common mistakes when partitioning state

- **Splitting state by directory instead of ownership:** multiple directories may still share one state, or have separate states with no clear operational rationale.
- **Confusing modules with state:** modules only package code; state is determined by root modules and backends.
- **Partitioning only by environment:** dev/staging/prod is one dimension; within the same environment you may still need separation by team and blast radius.
- **Splitting too finely:** too many states increase coordination and interface management overhead.
- **Using remote state without reviewing read permissions:** consumers may read the entire state rather than just needed outputs.
- **Assuming locking resolves all conflicts:** locks only protect concurrent writes to the same state, not cross-state changes.
- **Letting multiple states manage one resource:** leads to conflicts and unintended deletions or updates.
- **Moving state while pipelines are still running:** can cause state divergence or lost resource tracking.
- **Lacking output owners:** consumers do not know who is responsible when an interface changes.

## Conclusion

Terraform state partitioning should reflect resource ownership, lifecycle, security requirements, and blast radius. Shared components such as networking or databases can be managed in dedicated states by platform teams; individual services maintain separate root modules, backends, and deployment identities. States coordinate via published outputs, remote state, or registries, while pipelines orchestrate cross-scope changes. Well-chosen boundaries constrain permissions and the impact of each apply while keeping deployment workflows understandable, controllable, and recoverable.
