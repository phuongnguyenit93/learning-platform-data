# Module Boundaries by Resource Responsibility and Lifecycle

Modules help package infrastructure configurations for reuse across multiple environments or projects. However, splitting a configuration into modules is not just moving resource blocks into separate directories. A good module boundary should reflect **management responsibility**, **relationships between resources**, and the **change lifecycle** of the encapsulated components.

If split too finely, users have to pass too many values between modules and lose sight of the overall architecture. If too many functions are packed into one module, a minor change can affect unrelated resources, and multiple teams struggle to determine who is responsible. Module design must balance internal cohesion with external dependencies.

## 1. A Module Is a Configuration Boundary with Responsibility

In Terraform, a module is a collection of configuration files processed as a single unit. A module can accept inputs, declare resources and data sources, call child modules, and expose outputs. The root module is the directory where the operator runs Terraform; modules called from it are child modules.

A module is meaningful when it encapsulates an infrastructure capability that users can understand from its purpose and interface. For example:

- A network module creates the VPC, subnets, routes, and associations belonging to application networking.
- A storage module creates a bucket along with encryption, versioning, and lifecycle configurations.
- A database module creates the database service, subnet group, backup configuration, and related parameters.
- A compute module creates a server group with the appropriate image, instance type, network interface, and role.

Every module should be able to answer three questions:

1. Which components is it responsible for creating or managing?
2. What information must callers provide to use it?
3. What values does it expose so other components can integrate?

If these cannot be answered clearly, the module boundary may not yet reflect an independent responsibility.

## 2. Partitioning Modules by Cohesion and Coupling

Two helpful concepts when designing boundaries are **cohesion** and **coupling**.

- A module with high cohesion contains resources that together serve one purpose or one infrastructure capability.
- A module with low coupling requires minimal information from other modules and does not depend on their internal implementation details.

For example, a VPC, subnets, and route tables are closely related because together they form the foundational network. They can belong to one network module. A database service has its own lifecycle, backup policy, and owner, so it can belong to a database module even though it uses subnets provided by the network module.

Do not partition modules solely by resource type or line count. A module containing a single resource can still make sense if it is a component with its own interface and lifecycle. Conversely, a module containing many resources can also make sense if they are always managed together as a unified capability.

Signs of a poor boundary include:

- A module must receive many IDs and internal attributes from another module just to perform a simple operation.
- Two modules frequently require each other's outputs, creating a bidirectional dependency.
- A change in one module forces multiple unrelated modules to update at the same time.
- Users must know the internal resource structure to call the module.
- A module can delete or replace resources belonging to another team's responsibility.

## 3. Using Resource Lifecycle to Define Boundaries

A lifecycle is the sequence of activities from creation, configuration, update, scaling, and replacement to decommissioning or deletion of a resource. Resources should generally belong in the same module when they share a common goal and typically change at the same cadence.

Consider these questions:

- Which resources are always created together?
- Which resources need to be updated or replaced in the same rollout?
- When one component is deleted, which components must be preserved?
- Which team is responsible for operating and approving changes?
- Which resources hold data or state requiring separate protection?

For example, an application may be deployed and upgraded frequently, while a shared VPC changes only according to a network plan. If networking and the application are bundled into one large module, an application change may force operators to review a plan containing many unrelated foundational resources. Separating the network module and the application module allows each team to make changes at an appropriate cadence.

A reference model:

| Component | Primary responsibility | Typical lifecycle |
|---|---|---|
| Network | VPC/VNet, subnets, routes, and foundational connectivity | Changes infrequently, impacts many services |
| Compute | Servers, instance groups, bootstrap configuration, and workload roles | Scaled, replaced, or updated with the application |
| Storage | Buckets, volumes, databases, and data protection policies | Has dedicated retention, backup, and deletion-protection requirements |
| DNS | Zones and records scoped to the service | Changes with endpoints, cutovers, or releases |
| Application | Deployment resources and application-specific configuration | Changes frequently with application releases |

This is a reference grouping. Actual boundaries should be based on ownership, operational requirements, and provider capabilities.

## 4. Distinguishing Module Boundaries from State Boundaries

A common misconception is that a module implies an independent state. In Terraform, child modules by default share the same state as the root module that calls them. Moving part of a configuration into a new module directory does not automatically create a new backend or state.

A **module boundary** primarily organizes configuration, interfaces, and reusability. A **state boundary** defines the set of resources tracked and managed together within a single unit of state.

These two boundaries can coincide when a root module manages an independent system. However, one root module can call many child modules and all resources still reside in the same state. Conversely, two separate root modules can share the same reusable module while maintaining independent states.

Consider a separate state when:

- Resources have different owners or approval groups.
- Deployment lifecycles are independent and blast radius during apply needs to be reduced.
- Resources have distinct access control or state protection requirements.
- A component is shared by multiple systems and should not be modified by a single application's pipeline.
- Volume or frequency of changes makes shared management difficult.

Splitting state increases the need to exchange data between root modules. You must define output interfaces, update procedures, and deployment ordering. Avoid creating too many tiny states that force complex pipeline orchestration.

## 5. Resource Ownership Must Be Clear

Each resource should have one primary source of management responsible for its lifecycle. If multiple states or tools manage the same resource, they can overwrite attributes, produce conflicting plans, or corrupt state mappings.

For example, the platform team manages the shared VPC and subnets. The application team receives the VPC ID and subnet IDs through an agreed interface and then creates the application servers. The application team does not re-declare the VPC as a resource it owns.

Common handoff mechanisms include:

- Inputs/outputs between modules within the same root module.
- Outputs published by a root module and passed via a pipeline.
- Data sources to query existing resources not owned by the current team.
- Remote state or a controlled information-sharing mechanism when integrating across states.
- An internal registry or module repository to distribute standardized configurations.

Remote state can cause one root module to depend on the structure and state access permissions of another root module. Expose only necessary values and grant least-privilege read access. For long-term interfaces, a dedicated output channel or stable API can reduce direct coupling to internal state structure.

## 6. Designing the Module Interface

An easy-to-use module needs a small, clear, and stable interface. An interface typically consists of:

- **Inputs:** values callers must supply, such as CIDR, environment name, instance type, or existing network IDs.
- **Outputs:** values callers need next, such as VPC ID, subnet IDs, endpoints, or bucket names.
- **Defaults:** safe defaults aligned with the module's purpose.
- **Validation:** checks for data types, value ranges, and required constraints.
- **Provider requirements:** provider sources and version constraints used by the module.

Example of an application module accepting a subnet ID instead of requiring the caller to know how subnets are created internally:

~~~hcl
variable "subnet_id" {
  type        = string
  description = "Subnet where the application instance will be placed"
}

variable "instance_type" {
  type        = string
  description = "Compute instance type"
}

variable "ami_id" {
  type        = string
  description = "Application machine image"
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}

output "instance_id" {
  description = "ID of the application instance"
  value       = aws_instance.application.id
}
~~~

The module only needs enough information to create the server. It does not need to receive the CIDR, route tables, or internal VPC attributes if it does not directly manage those components.

Do not expose every internal attribute as an output. Outputs are part of the public interface; the more unnecessary outputs there are, the easier it is for callers to depend on implementation details, making refactoring harder.

## 7. Composing Modules with Unidirectional Dependencies

A good structure typically has foundational modules providing outputs to dependent modules above them. For example:

~~~mermaid
flowchart TD
    A["Root module / environment"] --> B["Network module"]
    A --> C["Storage module"]
    A --> D["Application module"]
    B -->|"VPC ID, subnet IDs"| D
    C -->|"Bucket name / ARN"| D
~~~

The network module creates the VPC and subnets, then exports their IDs. The storage module creates the bucket and exports its name or ARN. The application module takes those values to configure the workload. The network module does not need to reference outputs back from the application.

Example calling these modules in the root module:

~~~hcl
module "network" {
  source     = "./modules/network"
  cidr_block = var.network_cidr
}

module "storage" {
  source      = "./modules/storage"
  bucket_name = var.application_log_bucket
}

module "application" {
  source         = "./modules/application"
  subnet_id      = module.network.private_subnet_ids[0]
  log_bucket_arn = module.storage.bucket_arn
}
~~~

Output references create natural dependency relationships. Terraform can infer that the application module must wait for outputs from the network and storage modules before completing related operations.

If two modules continually need outputs from each other, consider:

- Merging them if they truly represent one capability with the same responsibility and lifecycle.
- Extracting the shared communication layer into a third module.
- Making one value an input provided by the root module or pipeline.
- Splitting the process into stages if there is a bootstrap relationship.

Do not add bidirectional `depends_on` to force ordering; that does not resolve the underlying cause of a circular dependency.

## 8. Organizing Modules by Layer and by Service

There are two common organizational approaches:

**By infrastructure layer:** grouping modules into network, compute, storage, security, and DNS. This works well when layers have separate owners or lifecycles, or are shared across multiple applications.

**By service or workload:** each application has a root module assembling the network, compute, storage, and access components it requires. This makes it easy to see the entire infrastructure of a service in a single deployment point.

Both approaches can be combined. Shared layer modules are published for application root modules to call. Each application can still maintain its own configuration for resources owned by the application team.

Example repository structure:

~~~text
infrastructure/
  modules/
    network/
    application/
    storage/
  environments/
    dev/
    staging/
    production/
~~~

The `modules` directory holds reusable units. Each `environments` directory can be a root module with its own variables and state for that environment. Directory layout is just a convention; what matters is that each root module has a clear backend, inputs, and resource scope.

## 9. When Should You Not Create a Module?

Not every repeated configuration block needs to become a module. Modules add interfaces, dependencies, and maintenance overhead. If an abstraction does not improve understanding or reusability, it can make the configuration more complicated.

Consider keeping configuration inline when:

- There are only one or two simple resources with no practical likelihood of reuse.
- Values vary frequently per case and do not form a stable interface.
- The module simply forwards nearly all attributes of a single resource without adding conventions or responsibilities.
- Users must pass too many variables to control every internal detail.
- The abstraction obscures lifecycle behavior or makes plan review harder.

When configuration starts repeating and resources have a clear purpose, a module can be extracted later. Creating a module should solve a real need rather than just making the directory structure look uniform.

## 10. Refactoring Modules Without Losing Resource Mappings

When moving resources from a root module into a child module or changing module structure, resource addresses in Terraform can change. For example, an address like `aws_vpc.main` may become `module.network.aws_vpc.this`.

Without informing Terraform that this is the same resource, the plan may propose deleting the old resource and creating a new one. For networks, databases, or buckets containing data, that can cause outages or data loss.

When refactoring:

1. Record resource addresses before and after the change.
2. Identify which resources remain the same physical object.
3. Use a `moved` block or an appropriate `state mv` workflow to update address mappings.
4. Avoid simultaneously changing attributes or providers unless necessary for the refactor.
5. Run a plan and verify the tool does not propose unintended creations or deletions.
6. Record the plan and execute within a controlled workflow.

Example `moved` block:

~~~hcl
moved {
  from = aws_vpc.main
  to   = module.network.aws_vpc.this
}
~~~

A `moved` block helps Terraform recognize address changes during a refactor. Syntax and availability must match the project's Terraform version. For manual state changes, back up the state and follow backend locking and authorization procedures.

## 11. Testing and Versioning Modules

Shared modules can affect multiple environments, so they should be tested before release:

- Format and validate configurations.
- Test input value ranges and validation rules.
- Run plans with input sets representative of target environments.
- Check policies such as encryption, tags, access permissions, and public exposure.
- Test deployments in a temporary or staging environment when appropriate.
- Verify outputs, dependencies, and update or destroy behaviors.

For modules shared via a registry or Git, release versions deliberately. Changes to input/output interfaces, defaults, or lifecycle behavior may be breaking changes. Document upgrade notes, compatibility rules, and migration steps for consumers.

When calling a module from a registry, pin an appropriate version. When sourcing a module from Git, prefer a specific tag or commit for reproducible workflows. Do not let production environments automatically pull from a continuously changing branch.

## 12. Example Boundary Design for a Web Application

A web application might use three modules:

1. **Network module:** creates the VPC, private subnets, routes, and foundational network associations. The platform team owns it and modifies it according to the network plan.
2. **Storage module:** creates log buckets with encryption, versioning, and lifecycle enabled. The application or data team is responsible for retention.
3. **Application module:** creates servers or instance groups, attaches subnets, roles, and service configuration. The application team updates it per release version.

The root module connects the three modules using outputs and inputs. If the VPC is shared across multiple applications, the network module can be deployed in a separate root module and state. Applications receive subnet IDs through an agreed interface. If the network serves only a small application with the same lifecycle, the network module can stay in the same root module as the application.

The decision depends on actual ownership and lifecycles. The same reusable module can be called across multiple root modules, while each call still produces resource instances belonging to that respective root module's state. Avoid managing the same real resource across multiple different states.

## 13. Principles for Designing Module Boundaries

- Encapsulate by infrastructure capability and clear responsibility.
- Keep resources with high cohesion and similar lifecycles in the same module.
- Limit inter-module dependencies; prefer small, stable input/output interfaces.
- Design unidirectional dependencies flowing from foundation to workload.
- Distinguish modules from state; determine state boundaries by owner, permissions, and lifecycle.
- Maintain a single primary source of management for each real resource.
- Do not create abstractions if they do not make configurations easier to understand or reuse.
- When refactoring resource addresses, preserve state mappings and inspect the plan.
- Test shared modules and manage versions before releasing.

Good module boundaries help teams know which resources are managed together, who owns their lifecycle, and through which interfaces components exchange data. When responsibilities, dependencies, and state are clearly delineated, configurations can be reused while remaining easy to modify, test, and operate.
