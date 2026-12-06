# Prefer Composing Small Components with Specific Responsibilities

An infrastructure system is typically composed of many parts with distinct functions: networking, security, application servers, databases, load balancing, DNS, and monitoring. When writing Infrastructure as Code (IaC), a team can place all resources into a single monolithic configuration or split them into smaller components and compose them into a complete environment.

Composing small components (composition) helps reuse configurations, limit the scope of changes, and clarify the responsibility of each part. However, breaking things down does not mean splitting every single resource into its own module. A component should group tightly related resources that serve a single purpose and are typically modified or managed together.

This lesson explains how to choose module boundaries, design input/output contracts, and compose components into a system that can be understood, tested, and operated.

## 1. What Is Composition in IaC?

Composition is the practice of building a complete configuration by combining multiple components with clear responsibilities. Each component encapsulates one piece of functionality, accepts required input values, and provides outputs to other components.

For example, a web environment can be composed from:

- A network component creating the VPC, subnets, and routing.
- A security component creating security groups and access rules.
- A database component creating the data service and backup configuration.
- An application component creating server groups or application workloads.
- An edge component creating the load balancer and entry-point configuration.
- An observability component configuring logs, metrics, and alerts.

A root module or orchestration layer is responsible for wiring these components together by passing outputs from one component as inputs to another.

~~~mermaid
flowchart TD
    ROOT["Root module / environment"] --> NET["Network module"]
    ROOT --> SEC["Security module"]
    ROOT --> DB["Database module"]
    ROOT --> APP["Application module"]
    ROOT --> EDGE["Edge / Load balancer module"]
    NET --> SEC
    NET --> DB
    NET --> APP
    SEC --> DB
    SEC --> APP
    DB --> APP
    APP --> EDGE
~~~

The diagram illustrates high-level relationships. Modules do not necessarily depend directly on every other module. The root module passes the required values and lets the tool determine ordering from those references.

Composition provides three main benefits:

1. **Reuse:** the same component can be used across multiple environments or projects with different inputs.
2. **Scoped changes:** network configuration changes can be reviewed separately from application deployment changes.
3. **Clear ownership:** readers know which part owns the resources, policies, and lifecycle of each functional group.

## 2. A Component Should Have One Specific Responsibility

The single responsibility principle encourages each module to focus on one primary purpose and have a relatively cohesive set of reasons to change.

For example, a network module can be responsible for creating the network, subnets, and route tables. These resources together form a network domain and are usually designed, tested, and operated together. If the network module also creates databases, deploys applications, and configures dashboards, it has too many reasons to change.

A module with a clear responsibility typically has these characteristics:

- A purpose that is easy to state in one sentence.
- Internal resources that together serve that purpose.
- Clear enough inputs and outputs for other components to consume.
- No management of attributes owned by another module.
- Explainable lifecycle and change boundaries.
- Testability by supplying defined inputs and verifying outputs.

One responsibility does not mean exactly one resource. A network module can contain a VPC, subnets, route tables, and associations because together they form one networking unit. Splitting each resource into a separate module can force users to pass too many IDs and make the configuration harder to read.

## 3. Choosing Module Boundaries by Cohesion and Coupling

Two helpful concepts when designing components are **cohesion** (internal relatedness) and **coupling** (inter-component dependency).

**High cohesion** means resources in the same module have a clear functional relationship and serve one purpose. For instance, a VPC, subnets, and route tables have high cohesion when the module is responsible for building an application network.

**Low coupling** means modules need minimal knowledge of each other's internal details. The application module only needs to receive subnet lists, a security group ID, and a database endpoint. It does not need to know how the network module names individual route tables or how many internal resources it uses to create subnets.

| Indicator | High cohesion, low coupling design | Low cohesion or high coupling design |
|---|---|---|
| Responsibility | Resources serve one unified purpose | One module mixes multiple unrelated functions |
| Interface | Uses clear inputs/outputs | Accesses or assumes internal implementation details |
| Changes | A change usually stays within one component | A minor change requires editing multiple modules |
| Reuse | Reusable with different inputs | Hardcoded to a specific environment |
| Testing | Each component can be tested independently | The entire system must be stood up to test one part |

There is no fixed formula for the number of resources or lines of code in a module. A good boundary is one that helps the team understand ownership, changes, and operations for that component.

## 4. Avoiding Both Extremes: God Modules and Over-Fragmentation

### God Modules

A god module may create networking, databases, servers, DNS, access permissions, and dashboards in a single block. Initially this looks convenient because users only call one module. Over time, however, functions with different lifecycles become tightly bound together.

For example:

- The network team wants to change a CIDR without touching the database.
- The application team wants to upgrade an image without altering network policy.
- The data team wants to upgrade the database during its own maintenance window.
- The security team needs to review rules independently of application deployments.

If everything resides in one module, every change can produce a large plan that is difficult to review. The module is also hard to reuse because it must support many option combinations.

### Over-Fragmentation

At the other extreme, every individual resource is wrapped into its own module. Users must invoke many modules, pass numerous IDs, and maintain fragmented links.

For example, a module that only creates a single subnet with no reuse rationale or distinct policy can make the root configuration longer without increasing clarity. A change to subnet creation might require simultaneous edits to the subnet module, route association module, and root network module.

### Balancing by Purpose

Group resources that are functionally related and share similar lifecycles. Split when a group has a clearly distinct responsibility, ownership, change cadence, or control requirement.

Helpful decision questions:

- Are these resources always created and modified together?
- Is there a dedicated team or operational role responsible for them?
- Can another component use this part without needing all the rest?
- Can inputs and outputs be expressed concisely and stably?
- Does splitting reduce change scope or improve testability?
- Does the cost of passing data and coordinating across modules outweigh the benefits?

## 5. Designing Contracts Between Modules

Modules communicate through an **interface**, or contract: the set of inputs a module requires and outputs it provides.

A good contract should:

- Name inputs and outputs according to business or infrastructure intent.
- Require only truly necessary inputs.
- Define data types, default values, and validation constraints.
- Not require callers to know internal resources.
- Avoid exposing sensitive data unless necessary.
- Keep the interface stable when internal implementation changes.

For example, a network module can accept a CIDR and subnet specifications, then export the VPC ID and lists of subnet IDs. The application module only needs to consume those outputs.

~~~hcl
module "network" {
  source = "./modules/network"

  name                = var.environment_name
  vpc_cidr            = var.vpc_cidr
  application_subnets = var.application_subnet_cidrs
  database_subnets    = var.database_subnet_cidrs
}

module "application" {
  source = "./modules/application"

  name              = var.environment_name
  subnet_ids        = module.network.application_subnet_ids
  security_group_id = module.application_security.security_group_id
  image_id          = var.application_image_id
}
~~~

This example illustrates module composition. The network module can change how many internal resources it uses or how subnets are constructed without forcing the application module to know those details, provided the output contract stays stable.

### Inputs Should Express Intent

Instead of requiring the application module to reference an internal resource name like `aws_subnet.private_a`, pass a meaningful list of subnet IDs. Callers only need to specify which subnets the application will run in.

An input can be checked using data types and validation:

~~~hcl
variable "application_subnet_ids" {
  description = "List of subnets for application workloads"
  type        = list(string)

  validation {
    condition     = length(var.application_subnet_ids) > 0
    error_message = "At least one application subnet must be provided."
  }
}
~~~

Validation should check conditions that fall within what the module itself can verify. Do not duplicate every system-wide policy inside each child module.

### Outputs Expose Only What Is Necessary

Outputs allow other modules to use results. Do not expose every resource attribute merely because you can. The wider the interface, the more likely calling modules will depend on internal details.

~~~hcl
output "application_subnet_ids" {
  description = "Subnets for application workloads"
  value       = aws_subnet.application[*].id
}

output "vpc_id" {
  description = "ID of the virtual network"
  value       = aws_vpc.this.id
}
~~~

If an output contains sensitive data, carefully evaluate where it is displayed and stored in state. Marking an output as `sensitive` only helps mask certain console displays; the value can still persist in state.

## 6. The Root Module as the Composition Layer

The root module typically serves as the composition root: where child modules are declared, inputs are supplied, and outputs are wired together. It describes a specific environment's architecture, while child modules package how each infrastructure capability is built.

Example directory layout:

~~~text
infrastructure/
  environments/
    development/
      main.tf
      variables.tf
      outputs.tf
      terraform.tfvars
    production/
      main.tf
      variables.tf
      outputs.tf
      terraform.tfvars
  modules/
    network/
      main.tf
      variables.tf
      outputs.tf
    security-group/
      main.tf
      variables.tf
      outputs.tf
    database/
      main.tf
      variables.tf
      outputs.tf
    application/
      main.tf
      variables.tf
      outputs.tf
    load-balancer/
      main.tf
      variables.tf
      outputs.tf
~~~

In this structure:

- `modules/` contains reusable components.
- `environments/development/` and `environments/production/` are root modules for each environment.
- The root module selects which modules to use and supplies environment-specific values.
- Each root module can have its own backend/state according to architectural decisions.

Not every project requires this exact structure. Smaller projects may need just one root module and a few child modules. What matters is separating reusable configuration from the orchestration of a specific environment.

## 7. Composing Modules to Form the Dependency Graph

When outputs from one module are passed as inputs to another, the tool can infer dependencies between modules.

For example, a root module can wire together network, security, database, application, and load balancer:

~~~hcl
module "network" {
  source = "../../modules/network"

  vpc_cidr            = var.vpc_cidr
  application_subnets = var.application_subnets
  database_subnets    = var.database_subnets
}

module "edge_security" {
  source = "../../modules/security-group"

  vpc_id = module.network.vpc_id
  role   = "edge"
}

module "application_security" {
  source = "../../modules/security-group"

  vpc_id       = module.network.vpc_id
  role         = "application"
  source_sg_id = module.edge_security.security_group_id
}

module "database_security" {
  source = "../../modules/security-group"

  vpc_id       = module.network.vpc_id
  role         = "database"
  source_sg_id = module.application_security.security_group_id
}

module "database" {
  source = "../../modules/database"

  subnet_ids         = module.network.database_subnet_ids
  security_group_id = module.database_security.security_group_id
}

module "application" {
  source = "../../modules/application"

  subnet_ids        = module.network.application_subnet_ids
  security_group_id = module.application_security.security_group_id
  database_endpoint = module.database.endpoint
  image_id          = var.application_image_id
}

module "load_balancer" {
  source = "../../modules/load-balancer"

  public_subnet_ids = module.network.public_subnet_ids
  security_group_id = module.edge_security.security_group_id
  target_ids        = module.application.instance_ids
}
~~~

Outputs/inputs establish dependency relationships. For example, the `application` module needs network, security, and database; `load_balancer` needs network, edge security, and application instances.

~~~mermaid
flowchart TD
    N["network"] --> ES["edge security"]
    N --> AS["application security"]
    ES --> AS
    N --> DS["database security"]
    AS --> DS
    N --> DB["database"]
    DS --> DB
    N --> APP["application"]
    AS --> APP
    DB --> APP
    N --> LB["load balancer"]
    ES --> LB
    APP --> LB
~~~

The example above illustrates module-level contracts and graphs, not a complete copy-paste codebase. Output names and resource creation must match each module's actual interface.

## 8. Module Boundaries Do Not Equal State Boundaries

A common misunderstanding is that every module must have its own state. In Terraform, child modules typically live inside one root module and are managed within the same state. Modules are a boundary for code organization and reuse; state is a boundary for managing the lifecycle and state of a deployment.

Splitting state is a separate architectural decision. It may be needed when:

- Two infrastructure domains have different owners or access permissions.
- Parts have vastly different lifecycles and change frequencies.
- One part must be deployed independently.
- State size or blast radius becomes too large.
- Security policy requires isolating state data.

Splitting state also creates additional work: passing data across states, managing deployment order, handling remote outputs, controlling versions, and recovering multiple states during incidents.

Do not split state merely because you created another module. A network, security groups, and servers can reside in the same root module if the team wants to manage them as one change unit. Conversely, a database can live in a separate state when it has an independent owning team and lifecycle policy.

## 9. Managing Dependencies and Avoiding Cycles Between Modules

One module should not require an output from another module while that second module requires an output back from the first. Circular relationships prevent the tool from determining a valid ordering.

For example, the `application` module needs the load balancer address to configure a callback; meanwhile, the `load_balancer` module needs an output from `application` to register targets. If both modules directly reference each other, a cycle can form.

Ways to redesign:

1. Determine which value actually needs to be known first.
2. Extract a shared contract or resource into an independent module.
3. Use a stable endpoint created in a separate layer if architecture permits.
4. Pass values via inputs from the root module or a defined configuration system.
5. Split the workflow into phases when a relationship genuinely requires data created in an earlier phase.

Do not add module-level `depends_on` to mask a circular relationship. Restructure the contracts or lifecycles so dependencies become unidirectional.

## 10. Sharing Configuration Without Sharing Resource Ownership

Reusing a module does not mean multiple root modules or tools co-own a single resource.

For example, a `security-group` module can be called in development and production. Each call creates a separate security group with its own inputs. Both environments share code, not state or edits to the same resource.

Distinguish among:

- **Code sharing:** multiple places use the same module or configuration library.
- **Input data sharing:** multiple modules receive the same value such as a VPC ID or image digest.
- **Resource sharing:** multiple components reference an existing resource.
- **State sharing:** multiple users or pipelines access the same state data.

Code sharing promotes standardization. Resource sharing requires a clear contract. State sharing requires permission controls and concurrency locking. Avoid having two independent modules declare management of the same resource, as that can cause conflicts and drift.

## 11. Reusing Across Environments

One module can be used across multiple environments with different inputs. Infrastructure structure may be identical while scale, policies, and operational settings differ.

| Attribute | Development | Production |
|---|---|---|
| Application server count | Few replicas | Multiple replicas sized for load |
| Instance size | Small | Sized for performance requirements |
| Database backups | Scheduled appropriately for testing | Strict policy with recovery testing |
| Administrative access | Development team granted access | Restricted by operational roles |
| Observability | Enough to catch development bugs | Metrics, logs, alerts, and retention per policy |

The root module can pass different values into the same module:

~~~hcl
module "application" {
  source = "../../modules/application"

  environment   = var.environment
  subnet_ids    = module.network.application_subnet_ids
  instance_type = var.application_instance_type
  min_replicas  = var.application_min_replicas
}
~~~

The goal is to share deployment rules while explicitly expressing intentional differences in environment configurations. Do not copy an entire module for each environment and tweak it independently, as copies will gradually diverge.

## 12. Versioning and Compatibility of Shared Modules

When a module is consumed by multiple teams or repositories, interface changes can affect many places. Versioning and compatibility must be managed.

Good practices:

- Document inputs/outputs and usage examples clearly.
- Use Semantic Versioning or an equivalent versioning convention.
- Keep changes backward-compatible in minor updates whenever possible.
- Announce when renaming inputs/outputs or changing impactful defaults.
- Write upgrade guides when removing or altering legacy behavior.
- Test modules standalone and run integration tests at the root module level.
- Pin tested module versions in critical environments.

Example referencing a registry module with a specific version:

~~~hcl
module "network" {
  source  = "example-org/network/cloud"
  version = "2.4.1"

  vpc_cidr = var.vpc_cidr
}
~~~

If a module is sourced from Git, reference an immutable release or commit per team convention. A development branch can change without updating the calling code, causing subsequent initializations to fetch different contents.

## 13. Component Testing and Integration Testing

Modules can be tested independently before composing them into a large environment.

**Module testing** focuses on the module's own contract and behavior:

- Do valid inputs produce outputs in the expected format?
- Do missing or invalid inputs produce clear error messages?
- Are resources created with mandatory attributes?
- Do outputs accidentally expose secrets?
- Does the module create extra resources outside its stated responsibility?

**Integration testing** verifies that modules work together:

- Can network outputs be consumed by the application module?
- Do security rules allow the right connection flows?
- Can the application connect to the database?
- Does the load balancer receive healthy targets?
- Do modules create dependency cycles or unintended replacement actions?

Validation, plans, tool test frameworks, policy checks, and test environments can all be used. Standalone module tests do not replace integration tests because errors can emerge at the boundaries between modules.

## 14. Common Misconceptions

**“Smaller modules are always better.”** Over-fragmented modules increase the number of interfaces and dependencies. Size should be based on responsibility and cohesion.

**“One module must create exactly one resource.”** A module can manage multiple resources if they together serve one capability and have similar lifecycles.

**“Shared modules mean state must also be shared.”** Code sharing and state sharing are two separate decisions. Multiple root modules can use the same module code while managing independent states.

**“The root module is just a place to call modules.”** The root module also describes how components are composed for an environment, passes configuration, and expresses system-level dependencies.

**“Outputs mean you can export every attribute.”** Overly broad outputs couple calling modules to internal details and make interfaces hard to change.

**“Sharing a module means every environment is identical.”** Environments can share structure while receiving different input values per policy.

**“Adding `depends_on` solves every ordering issue.”** Explicit dependencies do not replace proper interface design and cannot resolve all readiness issues or cycles.

**“Internal module changes are always safe.”** Changing implementation details can replace resources, alter outputs, or affect state. Plans must be checked in the root modules that consume it.

## 15. End-to-End Example: Composing Modules for a Web Service

Suppose a team builds a web service with three environments: development, staging, and production. The team wants to standardize networking, security, database, application, and entry points.

Component design:

- **Network:** creates the VPC, application subnets, database subnets, and routing.
- **Security:** creates role-based security groups allowing only necessary connection flows.
- **Database:** creates the database, configures backups, and exports endpoints along with non-sensitive connection info.
- **Application:** creates application workloads, receiving subnets, security groups, image, and database endpoint.
- **Load balancer:** creates the entry point and registers targets from the application module.

The root module is responsible for wiring outputs and inputs. Development may use fewer replicas, a smaller database, and shorter log retention; production may use more replicas, strict backups, and restricted access.

When the team wants to update the application image:

1. Update only the image input of the application module.
2. Generate a plan in the production root module.
3. Check whether application resources are replaced and whether the load balancer is affected.
4. Verify that database, network, and security show no unintended changes.
5. Review, apply, and verify health checks.
6. Record the module version, image digest, and deployment result.

When the team wants to change a network CIDR, the change lies in the network module yet can affect many downstream modules. The plan must be reviewed across the entire root module because subnet IDs, routes, and application/database connectivity may be modified or replaced.

This example shows that modules help bound responsibilities in code, but do not eliminate system-level dependencies. The root module still needs to express and control overall impact.

## 16. Checklist Before Creating or Modifying a Module

Before packaging a group of resources into a module, answer:

- Which specific purpose does the module solve?
- Do the resources inside have high enough cohesion?
- Are any resources owned by another team?
- Do inputs express intent and avoid leaking internal details?
- Are outputs minimal and sufficient for calling components?
- Can the module be used in another environment simply by changing inputs?
- Are dependencies expressed explicitly via outputs/inputs?
- Is there any risk of a dependency cycle?
- Does the module's lifecycle align with its resources and state?
- Are versioning and upgrade guides needed?
- Are there standalone module tests and integration tests?
- Does the plan at the root module replace or delete any unintended resources?

Preferring composition of small components with specific responsibilities makes IaC configurations easier to understand and reuse. Group resources with closely aligned purpose, ownership, and lifecycle; expose just-right input/output contracts; use the root module to wire components together; and verify system-wide impact before applying changes.
