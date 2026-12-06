# Applying Module Composition Instead of Deeply Nested Module Trees

Terraform modules encapsulate resources, inputs, and outputs into a reusable interface. As a system grows, modules are often nested inside one another: the root calls a platform module, platform calls a foundation module, foundation calls a network module, and network calls subnet and route modules. One level of nesting can be useful to encapsulate a capability, but an overly deep tree makes data flow, dependencies, providers, and ownership hard to trace.

**Module composition** organizes the root module as a layer that combines modules by capability. The root calls peer modules such as network, identity, compute, and database; then it passes outputs from one module as inputs to another. Each module focuses on a clear responsibility, while the root expresses the overall architecture and dependency order.

The goal is not to eliminate all nested modules. A module can still use child modules internally to implement a complex component. What should be avoided is creating multiple wrapper layers that force readers to trace through many files just to see which resources are created, where data flows, and which module owns the infrastructure lifecycle.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, this lesson belongs to the **Patterns and Pitfalls** chapter. The content covers how to identify overly deep module trees, design the root module as a composition layer, define input/output contracts, pass providers, keep the dependency graph clear, choose state boundaries, and migrate legacy structures safely.

## 1. What problem does module composition solve?

A Terraform module is a set of HCL files in the same directory. The root module is the module in the working directory where Terraform runs; other modules are called using `module` blocks.

Module composition is the practice of combining specialized modules through inputs and outputs. For example, an application might require:

- A network module that creates the VPC/VNet, subnets, and security boundaries.
- An identity module that creates roles, policies, or service accounts.
- A compute module that creates instances, clusters, or workloads.
- A database module that creates the database and connection permissions.
- An observability module that creates log groups, metrics, alerts, or dashboards.

The root module calls these components and passes the necessary values between them. Network publishes subnet IDs; compute receives those IDs. Identity publishes a role ARN; compute attaches the role to the workload. Database publishes an endpoint; the application receives the endpoint or secret reference according to the contract.

### 1.1. Composition clarifies responsibilities

Each module has a clear boundary of responsibility and a public interface:

| Module | Responsibility | Example inputs | Example outputs |
|---|---|---|---|
| network | Creates network and subnets | CIDR, AZ, subnet map | VPC ID, subnet IDs |
| identity | Creates workload identity | Service name, policy scope | Role ARN, service account |
| compute | Creates machines or workloads | Subnet IDs, role ARN, image | Instance IDs, service name |
| database | Creates database | Network ID, subnet IDs, sizing | Endpoint, database ID |
| observability | Creates monitoring resources | Resource IDs, labels | Dashboard URL, log group name |

Modules do not need to know each other's internal implementation. They only need to understand the input and output contracts.

### 1.2. The root module as the composition layer

The root module expresses the relationships between components. It is the appropriate place to:

- Select module sources and versions.
- Supply environment-specific variables.
- Connect outputs to inputs.
- Choose provider configurations and aliases.
- Declare dependencies that cannot be expressed through data flow.
- Publish stack-level outputs.
- Establish state boundaries and deployment workflows.

The root module can still declare resources directly when those resources belong to the stack's own responsibility. Composition does not require every resource to be wrapped in a separate module.

## 2. Identifying overly deep module trees

Deep module trees often emerge when every group of resources is wrapped in a small module, and that module is then wrapped in another module even though no new interface or business rule is introduced.

Example of a structure that is hard to follow:

```text
root
└── platform
    └── foundation
        ├── network
        │   └── connectivity
        │       ├── vpc
        │       └── subnets
        └── workloads
            └── application
                └── compute
```

To find where a subnet is created, a reader has to trace through multiple layers. To pass a subnet ID to compute, the value may have to travel through several outputs and inputs purely for forwarding.

Signs that warrant review:

- A value must pass through multiple modules just to reach its final consumer.
- A wrapper module does little more than declare a single `module` block and forward all variables and outputs.
- The root does not show how network, identity, compute, and database depend on one another.
- Provider aliases are declared or mapped across multiple layers.
- Changing one input requires editing many files simply to pass the value through.
- It is unclear which module owns a resource and its lifecycle.
- Debugging an error requires opening many module layers just to locate a resource address.
- A single module contains unrelated capabilities and serves many different consumers.

There is no single maximum depth number that applies to every system. Nesting one or two levels can be reasonable when a module encapsulates an internal capability. The problem lies in the cost of understanding, changing, testing, and operating that those layers introduce.

### 2.1. Distinguishing useful abstractions from redundant wrappers

A useful child module usually has at least one clear reason to exist:

- Encapsulating multiple resources that together implement a capability.
- Enforcing invariants or configuration rules.
- Standardizing inputs and outputs across multiple stacks.
- Reusing a structure with an independent lifecycle.
- Hiding a complex implementation behind a stable contract.

A redundant wrapper typically only forwards inputs and outputs without adding rules, validation, ownership, or meaningful reuse value.

Before adding a new module, ask: if this layer were removed, would consumers have to know additional internal details or duplicate logic? If the answer is no, that module may be unnecessary.

## 3. Moving from a nested tree to root composition

Suppose a platform module currently creates both network and application internally:

```hcl
module "platform" {
  source = "./modules/platform"

  name     = var.name
  vpc_cidr = var.vpc_cidr
  app_ami  = var.app_ami
}
```

Inside the platform module, network and application are called in a nested structure:

```hcl
module "network" {
  source = "../network"

  name     = var.name
  vpc_cidr = var.vpc_cidr
}

module "application" {
  source = "../application"

  name            = var.name
  vpc_id          = module.network.vpc_id
  private_subnets = module.network.private_subnet_ids
}
```

This structure is not wrong if platform is a complete product with its own owner and lifecycle. However, if the root needs to combine the network with other stacks, or control the network and application modules independently, you can lift those modules to the same level:

```hcl
module "network" {
  source = "./modules/network"

  name     = var.name
  vpc_cidr = var.vpc_cidr
}

module "application" {
  source = "./modules/application"

  name            = var.name
  vpc_id          = module.network.vpc_id
  private_subnets = module.network.private_subnet_ids
}
```

The root now directly expresses the producer/consumer relationship. Network and application remain encapsulated; only the place where they are composed has changed.

### 3.1. Before and after diagram

```mermaid
flowchart TD
    subgraph Before["Multi-level nested tree"]
        R1["Root"]
        P["Platform"]
        F["Foundation"]
        N["Network"]
        C["Connectivity"]
        S["Subnets"]
        A["Application"]
        W["Workloads"]
        R1 --> P --> F --> N --> C --> S
        F --> A --> W
    end
    subgraph After["Root composition"]
        R2["Root"]
        N2["Network module"]
        I2["Identity module"]
        A2["Application module"]
        D2["Database module"]
        R2 --> N2
        R2 --> I2
        R2 --> A2
        R2 --> D2
        N2 --> A2
        I2 --> A2
        N2 --> D2
    end
```

The second diagram shows specialized modules called from the same root; the arrows represent dependencies via outputs and inputs. These are dependencies between modules, not a manual invocation order.

## 4. Designing the root module and stack directories

A clear directory layout separates reusable modules from root configurations:

```text
terraform/
├── modules/
│   ├── network/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   ├── identity/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   ├── application/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   └── database/
│       ├── main.tf
│       ├── variables.tf
│       └── outputs.tf
└── stacks/
    ├── development/
    │   ├── main.tf
    │   ├── variables.tf
    │   ├── outputs.tf
    │   └── terraform.tfvars
    └── production/
        ├── main.tf
        ├── variables.tf
        ├── outputs.tf
        └── terraform.tfvars
```

Each stack directory is an independent root module. If development and production share the same topology, they can call the same reusable modules while passing different inputs. If their lifecycles or ownership differ, they can be split into separate roots and states.

You do not need a root module for every resource. Stack boundaries should be based on lifecycle, permissions, blast radius, deployment cadence, and owner responsibility.

### 4.1. Root module orchestrates, child modules implement

The root module should read like an architecture map:

```hcl
module "network" {
  source = "../../modules/network"

  name        = var.name
  environment = var.environment
  cidr_block  = var.vpc_cidr
}

module "identity" {
  source = "../../modules/identity"

  service_name = var.name
  environment  = var.environment
}

module "application" {
  source = "../../modules/application"

  name              = var.name
  subnet_ids        = module.network.private_subnet_ids
  workload_role_arn = module.identity.workload_role_arn
}

module "database" {
  source = "../../modules/database"

  name       = var.name
  subnet_ids = module.network.database_subnet_ids
}
```

The modules are declared as peers. Terraform automatically builds the dependency graph from expressions referencing outputs. Application depends on network and identity; database depends on network. Network does not need to call back into application or database.

### 4.2. Do not turn the root into a monolithic module

Composition does not mean the root must contain every resource directly. The root should focus on wiring and the resources that truly belong to the stack. Resource groups with distinct logic, lifecycles, or contracts belong in child modules.

If the root contains hundreds of resource blocks, repeated logic, and multiple owner groups, split modules by capability. The goal is to reduce coupling while preserving a clear architectural flow.

## 5. Defining input/output contracts between modules

Inputs and outputs form a module's interface. A good contract describes data semantics, types, validation conditions, and stability guarantees.

Example network module:

```hcl
variable "name" {
  description = "Identifier name of the network stack"
  type        = string
}

variable "cidr_block" {
  description = "CIDR block of the VPC"
  type        = string
}

variable "private_subnets" {
  description = "Map of private subnets by availability zone"
  type = map(object({
    cidr_block = string
  }))
  default = {}
}

output "vpc_id" {
  description = "VPC ID for consumer modules"
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "Map of subnet IDs by availability zone"
  value = {
    for az, subnet in aws_subnet.private : az => subnet.id
  }
}
```

The consumer module declares a corresponding input:

```hcl
variable "subnet_ids" {
  description = "Subnets that the workload is allowed to use"
  type        = map(string)

  validation {
    condition     = length(var.subnet_ids) > 0
    error_message = "At least one subnet must be provided."
  }
}
```

The root passes the output directly:

```hcl
module "application" {
  source = "../../modules/application"

  subnet_ids = module.network.private_subnet_ids
}
```

Avoid vague variable names such as `value` or `data`. Use names that convey semantics, like `private_subnet_ids_by_az` or `workload_role_arn`, so readers immediately know what the data represents.

### 5.1. Choose data types based on consumer needs

| Type | When appropriate | Example |
|---|---|---|
| `string` | A single ID, ARN, endpoint, or name | `vpc_id` |
| `list(string)` | A collection of values without key relationships | `subnet_ids` |
| `map(string)` | A collection of values with stable keys | Subnet ID by AZ |
| `object` | Multiple attributes belonging to one contract | Network interface |
| `set(string)` | A set of unique values where order has no meaning | List of feature flags |

If the consumer needs to know which AZ a subnet belongs to, a map is better than a list. If the consumer only needs to attach all subnets to a single resource, a list may suffice.

### 5.2. Do not expose implementation details

Outputs should publish what consumers need, not entire resource objects. For example, the application needs subnet IDs, not knowledge of whether the network module uses a resource named `aws_subnet.private` or an internal child module.

Keeping contracts stable allows implementation changes without modifying every consumer.

### 5.3. Avoid pass-through outputs

A chain of wrapper modules may have outputs that simply take values from a child module and return them unchanged to the parent, which then forwards them further. If the intermediate layer does not need to use or control that value, consider lifting the consumer module to root composition to shorten the data path.

However, if the wrapper is genuinely the public API of a platform module, forwarding outputs may be intentional. Identify which module serves external callers and which contracts must be preserved.

## 6. Let Terraform infer dependencies from outputs and inputs

When module A exports a value and module B accepts that value as an input, Terraform creates an implicit dependency.

Example:

```hcl
module "network" {
  source = "../../modules/network"
}

module "application" {
  source = "../../modules/application"

  subnet_ids = module.network.private_subnet_ids
}
```

Terraform knows that application needs network's output before completing dependent operations. There is no need to add `depends_on` just to repeat a dependency already expressed by references.

### 6.1. When to use depends_on on a module

There can be dependencies not expressed through inputs and outputs, such as a module needing to wait for a policy attachment or association to complete even without directly using an output from that resource.

```hcl
module "application" {
  source = "../../modules/application"

  subnet_ids = module.network.private_subnet_ids

  depends_on = [
    module.identity
  ]
}
```

Only add explicit dependencies when there is a clear technical reason. Module-level `depends_on` can create broader dependencies than necessary, reducing parallelism and making plans harder to understand.

Whenever possible, express relationships through meaningful outputs rather than using `depends_on` to mask an incomplete data contract.

### 6.2. Do not create circular dependencies

A module must not require an output from another module while that other module also requires an output from it. For example, network needing a compute ID to create a rule while compute needs a subnet ID from network can create a dependency cycle.

Extract shared parts into inputs or a third specialized module. For instance, security rules can be managed in a separate network/identity module taking stable selectors as inputs, or the root module can create the connecting resource after both outputs are ready.

## 7. Managing providers at the root and passing them to child modules

Provider configuration usually belongs in the root module because the root knows the stack's region, account, subscription, project, and credentials. Child modules should declare provider requirements and receive provider configurations from the caller.

In a child module, declare source and version requirements:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
  }
}
```

The root module configures the provider:

```hcl
provider "aws" {
  region = var.region
}
```

When a child module uses the default provider of the same source, Terraform passes the default provider configuration via inheritance. For aliases or multiple accounts/regions, pass providers explicitly using the `providers` meta-argument.

Example of a root with two configurations:

```hcl
provider "aws" {
  region = var.primary_region
}

provider "aws" {
  alias  = "replica"
  region = var.replica_region
}

module "replication" {
  source = "../../modules/replication"

  providers = {
    aws.primary = aws
    aws.replica = aws.replica
  }
}
```

The child module declares the aliases it requires:

```hcl
terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
      configuration_aliases = [
        aws.primary,
        aws.replica
      ]
    }
  }
}
```

Resources inside the child module can then specify the appropriate provider alias. Do not place standalone provider configurations inside reusable child modules in a way that prevents callers from coordinating accounts and regions. Root composition should decide the provider context.

### 7.1. Provider aliases are part of the operational contract

If a module needs two accounts or two regions, document which alias is used for source/destination, the corresponding principal/role, region/project, who supplies credentials, and which resources are permitted on each side.

Provider aliases are not secrets. Actual credentials should be supplied via the environment, workload identity, or secure runner mechanisms.

## 8. Choosing module boundaries by capability and lifecycle

Do not split modules purely by resource count or file count. Group resources with related responsibilities, change patterns, and lifecycles.

A network module can own the VPC, subnets, route tables, and gateways because together they form the network foundation. An application module can own compute, load balancer attachments, and service configuration if they jointly serve a single workload.

Consider splitting a module when:

- Two groups of resources have different owners.
- They have different deployment cadences or maintenance windows.
- One part requires higher apply privileges than the rest.
- One part is reused across multiple stacks.
- A shared state makes the blast radius too large.
- A module accumulates too many unrelated inputs because it serves too many distinct use cases.

Conversely, avoid wrapping a single resource in a module just to add another layer. If the module provides no useful abstraction or contract, keeping the resource in the current module may be simpler.

### 8.1. Separating composition from state boundaries

Module boundaries and state boundaries do not have to be identical. Multiple modules can be composed in one root module and share a single state. Conversely, two root modules can share a reusable module while keeping separate states.

State boundary decisions should be based on lifecycle, owner, state read and apply permissions, blast radius, inter-stack coupling, independent deployment needs, and output sharing patterns.

Do not split workspaces just because two components live in two different modules. Nor should you merge two stacks merely because they have a data dependency.

## 9. When stacks have separate states

When network and application live in separate root modules/workspaces, root composition can no longer directly pass `module.network.output`. A cross-stack contract is needed.

You can use `terraform_remote_state` if the consumer is permitted to read the producer's state. However, this data source may require permission to read the entire state snapshot, not just the published outputs.

Across different teams or security boundaries, consider publishing required data via Parameter Store/secret manager, DNS/service discovery, an authenticated internal API, a service catalog, or a metadata store with its own schema and access controls.

Only use remote state when state read permissions are appropriate for the consumer and the organization accepts that security boundary.

### 9.1. Do not simulate cross-workspace module composition

A module call only composes modules within the same root configuration and state context. You cannot invoke a module block in another workspace as an independently running child module.

If two stacks have separate states, design an explicit sharing contract and separate pipeline orchestration. Do not use temporary local files or undeclared environment variables to pass outputs implicitly.

### 9.2. Managing release ordering

If application requires network before deployment, the pipeline should express that ordering. When network outputs change, you must know which consumers need to be re-planned.

Document owners, contract versions, and breaking change notification procedures. Reading remote state does not automatically create a release dependency or ensure consumers are redeployed after the producer.

## 10. Versioning modules and controlling contract changes

Reusable modules should have stable versions or source references. Root modules should intentionally bump versions and review changes.

Example registry module:

```hcl
module "network" {
  source  = "app.terraform.io/acme/network/aws"
  version = "~> 3.0"

  name       = var.name
  cidr_block = var.vpc_cidr
}
```

For Git sources, pin reviewed tags or commit references. Avoid pointing production at a continuously changing branch without appropriate change controls.

### 10.1. Compatible changes vs. breaking changes

Changes are generally less likely to break consumers when adding new outputs, adding optional inputs with safe defaults, adding validations that do not reject existing valid inputs, or modifying internal resources without changing the contract.

Breaking changes can occur when renaming inputs/outputs, changing types (e.g., list to map), changing semantics, removing outputs still in use, requiring new provider aliases/permissions, or changing resource addresses/lifecycles in ways that trigger replacement.

Write release notes, update version constraints, and test consumers before rolling out to production.

## 11. Refactoring from deep trees while preserving resources

Moving a module from a nested tree up to root composition can change resource addresses in state even though the remote objects have not changed.

Example old address:

```text
module.platform.module.network.aws_vpc.main
```

After lifting network to a peer module:

```text
module.network.aws_vpc.main
```

Without a mapping, Terraform may treat the old address as removed and the new address as a resource to be created. Before applying, inspect the plan to ensure there are no unexpected destroy/create actions.

### 11.1. Using moved blocks for address refactoring

You can declare mappings in the root module:

```hcl
moved {
  from = module.platform.module.network.aws_vpc.main
  to   = module.network.aws_vpc.main
}

moved {
  from = module.platform.module.network.aws_subnet.private["app-a"]
  to   = module.network.aws_subnet.private["app-a"]
}
```

Mappings must accurately reflect old and new addresses in each workspace. For resources using `count` or `for_each`, preserve the corresponding indices or keys. A `moved` block does not move remote objects; it instructs Terraform to update the managed address in state.

### 11.2. Safe refactoring workflow

1. Record the current workspace, backend, and state version.
2. Identify module and resource addresses before refactoring.
3. Design the new root composition and contracts.
4. Update module calls and provider mappings.
5. Add `moved` blocks for addresses that actually change.
6. Run `plan` in an authorized environment and review every action.
7. Stop if the plan proposes unexpected destroys or recreations.
8. Verify outputs and the dependency graph after refactoring.
9. Roll out across workspaces in an agreed order.
10. Remove `moved` mappings only after all states requiring migration have completed the transition.

Do not run bulk `state mv` commands to mask an unmapped or unreviewed refactor. If state commands are necessary, take a backup and verify source and destination addresses beforehand.

## 12. Anti-patterns in module composition

| Anti-pattern | Why it causes difficulty | How to improve |
|---|---|---|
| Overly deep module trees | Hard to trace inputs/outputs and ownership | Lift capability modules to root composition where appropriate |
| Wrappers that merely forward all variables | Adds layers without adding abstraction | Remove the wrapper or define a real contract |
| Monolithic modules | Multiple owners, inputs, and lifecycles mixed together | Split by capability and lifecycle |
| One module per resource | Increases boilerplate and graph complexity | Group resources with related responsibilities |
| Child modules configuring providers themselves | Hard to coordinate accounts/regions and credentials | Configure providers at root and pass them down |
| Using `depends_on` for every module | Broad dependencies, reduced parallelism | Pass outputs as inputs to create implicit dependencies |
| Circular dependencies between modules | Terraform cannot order the graph | Extract shared contracts or connecting resources to root |
| Outputs forwarded across many layers | Hard to know the true producer/consumer | Shorten data paths or maintain an intentional facade |
| Using remote state as a public API | Consumers may need read access to the entire state | Publish outputs through a narrowly scoped channel |
| Treating module splits as automatic state splits | Creates unnecessary state boundaries | Decide module and state boundaries independently |
| Unpinned module sources | Results can change outside review | Pin appropriate versions, tags, or commits |
| Refactoring without `moved` mappings | Plans may propose recreating resources | Build address mappings and review the plan |

## 13. Testing modules and composition

Testing should validate both individual modules and how the root combines them.

### 13.1. Testing module contracts

For each module, verify required inputs and defaults, type constraints and validations, output types/semantics, sensitive outputs, provider aliases, and module sources/versions.

### 13.2. Testing root composition

The root configuration should be tested to verify that:

- Network outputs are passed to the right consumers.
- Identity outputs are used by the right workloads.
- The dependency graph contains no cycles.
- Provider mappings point to the correct accounts and regions.
- Environment variables and tfvars are not mixed across stacks.
- The plan does not create duplicate resources or unintended replacements.
- Root outputs publish only the values needed.

You can use `terraform validate`, `terraform test`, plan reviews, and environment-specific integration tests. Do not treat each child module passing in isolation as proof that root composition is correct.

### 13.3. Testing migrations

When refactoring module addresses, tests should confirm that the plan recognizes moved resources rather than creating new ones. Use a test workspace or suitable state fixture to verify mappings for single resources, `count`, and `for_each`.

After migration, cross-check state addresses, provider IDs, and remote objects. Do not apply if the plan still proposes unexpected destroy/create actions.

## 14. Module composition design workflow

1. **List capabilities:** network, identity, compute, database, observability, and related components.
2. **Identify owners/lifecycles:** which team owns each part, who reviews it, and which parts deploy independently.
3. **Choose module boundaries:** group resources by responsibility and contract.
4. **Design inputs/outputs:** choose types, semantics, validations, and minimal outputs.
5. **Build root composition:** call specialized modules at the same level when possible.
6. **Wire dependencies:** connect producer outputs to consumer inputs.
7. **Manage providers:** configure at the root and pass required aliases.
8. **Choose state boundaries:** base decisions on lifecycle, permissions, and blast radius—not solely on module boundaries.
9. **Pin module sources:** use registry versions or stable Git refs.
10. **Inspect the graph:** check for circular dependencies and redundant `depends_on`.
11. **Refactor with mappings:** use `moved` blocks for changed addresses.
12. **Review plans:** inspect create/update/destroy/replace actions before applying.
13. **Roll out by stack:** deploy according to dependencies and ownership.
14. **Track contracts:** update release notes, consumers, and version constraints.

## Checklist

- [ ] Root module clearly shows the main capabilities of the stack.
- [ ] Module boundaries are based on responsibility, lifecycle, and contracts.
- [ ] No wrappers exist solely to pass data through without adding value.
- [ ] Modules are not over-split just to wrap a single resource.
- [ ] Inputs/outputs have clear names, types, descriptions, and validations.
- [ ] Consumers receive data via outputs/inputs rather than implicit variables or temporary files.
- [ ] The dependency graph is expressed via expressions whenever possible.
- [ ] `depends_on` is used only for dependencies that cannot be expressed through data flow.
- [ ] No circular dependencies exist between modules.
- [ ] Provider configurations live at the root and aliases are passed explicitly.
- [ ] Module sources/versions are pinned and reviewed.
- [ ] Module boundaries are evaluated separately from state boundaries.
- [ ] Remote state is used only when access permissions are appropriate.
- [ ] Address refactors have corresponding `moved` blocks or migration plans.
- [ ] Plans contain no unexpected destroys or recreations.
- [ ] Both individual modules and root composition have been tested.
- [ ] Clear ownership and release processes exist when contracts change.

## References

- [Terraform: Module Composition](https://developer.hashicorp.com/terraform/language/modules/develop/composition)
- [Terraform: Module Structure](https://developer.hashicorp.com/terraform/language/modules/develop/structure)
- [Terraform: Module Blocks](https://developer.hashicorp.com/terraform/language/modules/syntax)
- [Terraform: Module Sources](https://developer.hashicorp.com/terraform/language/modules/sources)
- [Terraform: Module Requirements](https://developer.hashicorp.com/terraform/language/modules/develop/providers)
- [Terraform: Providers Within Modules](https://developer.hashicorp.com/terraform/language/modules/develop/providers)
- [Terraform: Output Values](https://developer.hashicorp.com/terraform/language/values/outputs)
- [Terraform: Input Variables](https://developer.hashicorp.com/terraform/language/values/variables)
- [Terraform: depends_on Meta-Argument](https://developer.hashicorp.com/terraform/language/meta-arguments/depends_on)
- [Terraform: Refactoring Modules](https://developer.hashicorp.com/terraform/language/modules/develop/refactoring)
- [Terraform: Testing](https://developer.hashicorp.com/terraform/language/tests)
