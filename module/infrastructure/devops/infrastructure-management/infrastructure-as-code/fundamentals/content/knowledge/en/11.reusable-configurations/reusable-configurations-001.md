# When to Extract a Reusable Infrastructure Component

As an Infrastructure as Code (IaC) project grows, many configurations begin to share similar sections: subnets, security groups, servers, buckets, databases, or monitoring rules. Copying configurations speeds up initial deployment, but over time each copy can diverge in a different direction. When a shared policy needs to be updated, the team has to find and update multiple places while checking whether any place was missed.

Extracting a reusable infrastructure component into a module or component can reduce duplication and establish clear boundaries of responsibility. However, not every similar snippet should become a module. A module is only useful when it encapsulates a meaningful responsibility, provides a stable interface, and makes changes, testing, or operations easier.

This article focuses on the question: when should you extract a reusable infrastructure component, when should you keep configuration inline where it is used, and how can you perform the extraction without causing unintended changes?

## 1. What Is a Reusable Component?

A reusable component is a unit of configuration that describes an infrastructure responsibility that can be called from multiple places or managed as a distinct part. In Terraform, the common approach is a child module. In Pulumi, you can use a component resource or package. In CloudFormation, you can use a nested stack or module. In Ansible, you can use a role to package configuration tasks.

For example, an internal web service might require:

- A security group with ingress/egress rules following the organization's policy.
- One or more servers or a compute group.
- Standard tags to identify the environment and owner.
- Basic monitoring configuration.
- Outputs such as resource IDs or internal addresses.

If multiple services need this same pattern, the team can create a web-service module that accepts parameters such as service name, environment, subnet, instance type, and allowed network CIDRs. The module exposes the information that the root configuration needs.

A reusable component does not have to be a large collection of resources. It can be a small group of resources, as long as that group has a clear responsibility and is changed as a single unit.

## 2. Why Consider Extracting a Module?

Extracting a module can bring the following benefits:

**Reduce configuration duplication.** A shared rule is defined once and used in multiple places. When changes are needed, the team has one clear place to update.

**Maintain consistent behavior.** Services with the same requirements for tags, encryption, logging, or access permissions can share a single implementation.

**Create a clear interface.** Callers know what inputs the module requires and what outputs it returns without having to understand all internal details.

**Test independently.** A module can have its own examples, tests, and policies. Bugs in a shared component are caught before spreading across multiple environments.

**Separate responsibilities.** One team can own the platform module, while application teams consume the module through its published interface.

**Reduce long-term cost of change.** When the same behavior is used in many places, updating one module is usually easier to control than editing many copies.

However, modules also introduce overhead: designing inputs/outputs, writing documentation, managing versions, testing compatibility, and supporting module consumers. If a module is only called once, contains very little logic, and has no distinct responsibility boundary, this cost can outweigh the benefits.

## 3. Signs That You Should Extract a Reusable Component

There is no fixed repetition count to decide when to extract a module. Two small copies do not necessarily require abstraction; a component that appears only once may still warrant a module if it is complex, has a separate lifecycle, or is managed by another team. Consider multiple signals together.

### The Same Responsibility Appears in Multiple Places

If multiple configurations create the same type of component and follow the same policy, extraction can be beneficial.

For example, the catalog, payments, and search services all need a web server group with:

- Tags for environment and owning team.
- Security rules following a shared standard.
- Identical logging configuration.
- Similar input attributes.

If these configuration blocks change together whenever platform policy is updated, they likely belong in a shared module.

### Components Change Together

An important question is: when requirements change, do these parts usually need to be updated together?

A group of resources with the same purpose and lifecycle is usually a good candidate. For example, an application server and its dedicated security group can be created, tested, and modified as a single unit.

Conversely, if a shared network has its own lifecycle and is managed by the platform team, you should not put that network inside the application module just because the server needs a network ID. The application module should receive the subnet ID via an input or use a controlled lookup interface.

### A Stable Input and Output Interface Can Be Defined

A module can be called repeatedly when the designer can clearly identify:

- Values the caller must provide.
- Values that can use safe defaults.
- Input validation rules.
- Attributes the module needs to expose.
- External dependencies the caller must prepare.

If the module needs to read internal variables of the root module, depends on environment filenames, or guesses the target deployment account on its own, the boundary is not yet clear. This is a sign that the interface needs to be redesigned before reuse.

### There Is a Need for Independent Testing or Release

A component may be worth extracting if the team wants to test it in an isolated environment, release it on its own version cadence, or change it on a different schedule from the rest of the system.

For example, a database module may have its own testing requirements for security, backups, encryption, and schema upgrades. Extracting the module helps centralize those checks in one place, even if only one root configuration uses it.

### There Is a Clear Owner and Operational Responsibility

A module is most useful when one team is responsible for maintaining it and other teams consume it through a stable interface. Owners need to know who receives change requests, who reviews them, who releases versions, and how breaking changes are communicated.

If no one takes ownership of a shared module, it can become a bottleneck or an outdated abstraction layer.

## 4. When Should Configuration Be Kept Where It Is Used?

Do not extract a module merely to make files shorter. Several cases call for keeping configuration directly in the root module:

- Small, simple resources that are only used in one place.
- Configuration blocks with only a few attributes and no distinct policy or lifecycle.
- Two blocks that look similar syntactically but express different business requirements.
- Creating a module forces adding many optional flags or conditional branches.
- Module users have to trace through multiple layers of indirection just to know what resources are created.
- The interface is not yet stable because requirements are still changing rapidly.

For example, two buckets share the same resource type, but one bucket holds temporary logs while the other stores business data. They may look similar in syntax, yet their retention policies, expiration, encryption, access permissions, and lifecycles are very different. Merging them into a generic module with many flags can make those policies harder to understand.

It is also important to distinguish syntactic duplication from knowledge duplication. Two identical code snippets do not necessarily represent the same rule. Conversely, two snippets with different syntax may still enforce the same policy that needs unified management.

## 5. Decision Framework Before Extracting a Module

You can use the following checklist table during design reviews:

| Question | Signal favoring extraction |
|---|---|
| Do multiple places use the same behavior? | Configuration is duplicated and places require the same policy |
| Do the resources share a single responsibility? | Together they serve one operational purpose |
| Do they share the same lifecycle? | They are usually created, modified, and destroyed together |
| Is there a stable interface? | Clear inputs, outputs, and validations can be defined |
| Can it be tested independently? | It has its own examples and test criteria |
| Is there an owner? | A team is responsible for maintenance and support |
| Does reuse reduce cost? | Long-term benefits outweigh versioning and support overhead |
| Can implicit dependencies be avoided? | The module only relies on declared inputs, outputs, and providers |

If many answers are yes, extraction is justified. If there is only a minor duplicated snippet with no need to change together, you can continue keeping the code where it is used.

A helpful way to evaluate this is to compare two costs:

- **Cost of keeping inline:** editing multiple copies, checking all usage sites, risk of configuration drift, and difficulty sharing improvements.
- **Cost of extracting:** designing the interface, testing, documentation, versioning, backward compatibility, and supporting users.

You do not need exact numbers. The goal is to clarify the rationale and avoid extracting a module solely out of a vague feeling that the code needs abstraction.

## 6. Module Boundaries: Cohesion, Coupling, and Lifecycle

A good module typically has high internal cohesion and low external coupling.

**Cohesion** reflects how closely the resources in a module serve a single responsibility. For example, an application server group, its security group, and basic monitoring configuration can belong together in a `service-node` module if they are operated as a single unit.

**Coupling** reflects how much a module depends on the details of another module or environment. If a module requires dozens of inputs to control every minor attribute of every resource, or must know the caller's directory structure, coupling is high.

A sensible boundary typically has:

- A purpose easily described in one sentence.
- A set of resources that change together.
- Just enough inputs to express intentional differences.
- Small, meaningful outputs for callers.
- No reading of root module files or locals.
- No ownership of resources managed by another module.
- Testability through a representative example.

### Do Not Merge Different Lifecycles

Suppose a shared network is managed by the platform team, while application servers are managed by the product team. The two components have a dependency relationship, but they do not necessarily belong in the same module.

The network may change on its own maintenance schedule, whereas application servers are deployed frequently. Combining them into one module increases coupling and causes a minor application change to pull network-level resources into the plan.

In this case, the application module receives the subnet ID passed in by the root module. The data relationship remains explicit while ownership and lifecycles stay separate.

## 7. Example: From Duplicated Configuration to a Shared Module

Suppose two services, catalog and payments, each need an application server along with a security group. Initially, each service declares its resources separately:

~~~hcl
resource "aws_security_group" "catalog" {
  name        = "catalog"
  description = "Security group for catalog"
  vpc_id      = var.vpc_id

  ingress {
    description = "HTTPS from approved networks"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = var.allowed_cidr_blocks
  }
}

resource "aws_instance" "catalog" {
  ami                    = var.catalog_ami_id
  instance_type          = var.catalog_instance_type
  subnet_id              = var.catalog_subnet_id
  vpc_security_group_ids = [aws_security_group.catalog.id]

  tags = {
    Name        = "catalog"
    Environment = var.environment
  }
}
~~~

The payments service has a similar group of resources with different variables and names. Whenever the HTTPS policy, tags, or server configuration changes, both sections must be reviewed.

If both services truly follow the same operational pattern, they can be extracted into a `service-node` module.

Module structure:

~~~text
modules/service-node/
├── main.tf
├── variables.tf
├── outputs.tf
├── versions.tf
└── README.md
~~~

The `variables.tf` file defines the interface:

~~~hcl
variable "name" {
  description = "Identifier name of the service"
  type        = string
}

variable "environment" {
  description = "Deployment environment"
  type        = string
}

variable "vpc_id" {
  description = "ID of the virtual network containing the server"
  type        = string
}

variable "subnet_id" {
  description = "ID of the subnet for the server"
  type        = string
}

variable "ami_id" {
  description = "Verified image ID"
  type        = string
}

variable "instance_type" {
  description = "Instance type"
  type        = string
}

variable "allowed_cidr_blocks" {
  description = "CIDR blocks allowed for HTTPS access"
  type        = list(string)
}

variable "tags" {
  description = "Additional tags"
  type        = map(string)
  default     = {}
}
~~~

The `main.tf` file contains the resources belonging to the module's responsibility:

~~~hcl
resource "aws_security_group" "service" {
  name        = format("%s-%s", var.name, var.environment)
  description = format("Security group for %s", var.name)
  vpc_id      = var.vpc_id

  ingress {
    description = "HTTPS from approved networks"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = var.allowed_cidr_blocks
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = merge(var.tags, {
    Name        = format("%s-%s", var.name, var.environment)
    Environment = var.environment
  })
}

resource "aws_instance" "service" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = var.subnet_id
  vpc_security_group_ids = [aws_security_group.service.id]

  tags = merge(var.tags, {
    Name        = format("%s-%s", var.name, var.environment)
    Environment = var.environment
  })
}
~~~

The `outputs.tf` file exposes only the information the caller needs:

~~~hcl
output "instance_id" {
  description = "Server ID of the service"
  value       = aws_instance.service.id
}

output "private_ip" {
  description = "Private IP address of the server"
  value       = aws_instance.service.private_ip
}

output "security_group_id" {
  description = "Security group ID of the service"
  value       = aws_security_group.service.id
}
~~~

The root module calls the same module for both services:

~~~hcl
module "catalog" {
  source = "../../modules/service-node"

  name                 = "catalog"
  environment          = var.environment
  vpc_id               = module.network.vpc_id
  subnet_id            = module.network.catalog_subnet_id
  ami_id               = var.catalog_ami_id
  instance_type        = var.catalog_instance_type
  allowed_cidr_blocks = var.application_cidr_blocks
  tags                 = local.common_tags
}

module "payments" {
  source = "../../modules/service-node"

  name                 = "payments"
  environment          = var.environment
  vpc_id               = module.network.vpc_id
  subnet_id            = module.network.payments_subnet_id
  ami_id               = var.payments_ami_id
  instance_type        = var.payments_instance_type
  allowed_cidr_blocks = var.application_cidr_blocks
  tags                 = local.common_tags
}
~~~

Both calls share the same implementation while receiving different values. The module holds the shared rules; the root module decides the service name, subnet, image, and instance size.

The network rules in this example are only intended to illustrate module structure. Actual configurations should be adjusted according to each service's architecture, security policy, and access requirements.

## 8. Using `for_each` When Multiple Instances Share the Same Structure

If there are multiple components of the same kind, the root module can use `for_each` to create multiple instances of a module from a configuration map. This approach is helpful when components share the same interface and differ primarily in input data.

Example:

~~~hcl
variable "services" {
  type = map(object({
    vpc_id               = string
    subnet_id            = string
    ami_id               = string
    instance_type        = string
    allowed_cidr_blocks = list(string)
  }))
}

module "service" {
  for_each = var.services
  source   = "../../modules/service-node"

  name                 = each.key
  environment          = var.environment
  vpc_id               = each.value.vpc_id
  subnet_id            = each.value.subnet_id
  ami_id               = each.value.ami_id
  instance_type        = each.value.instance_type
  allowed_cidr_blocks = each.value.allowed_cidr_blocks
  tags                 = local.common_tags
}

output "service_instance_ids" {
  value = {
    for name, service in module.service :
    name => service.instance_id
  }
}
~~~

This reduces duplication in the root module when the list of services has the same structure. However, do not use `for_each` to force fundamentally different components into a single schema with many optional fields or `null` values. If catalog and payments have significantly different lifecycle or structural requirements, two separate module calls may be easier to read.

Keep in mind that `for_each` on a module creates multiple instances of the module within the same root configuration and state. It does not automatically create an independent state for each instance.

## 9. A Module Does Not Equal a Separate State

This is a common point of confusion when starting to organize IaC code.

In Terraform, a child module creates an organizational and interface boundary, but the resources inside are still managed by the state of the calling root module. For example, a resource moved from the root module into the `service-node` module gets a new state address in the form `module.catalog.aws_instance.service`.

If the goal is solely code reuse, a child module is usually sufficient. If the goal is to separate deployment permissions, lifecycle, backend, or blast radius, an independent root configuration with its own state backend may be needed.

These two decisions should be evaluated separately:

| Decision | Question | Mechanism |
|---|---|---|
| Separate module | Does the component have a distinct reusable interface and responsibility? | Child module or component |
| Separate state | Does the component need an independent lifecycle, permissions, and deployment scope? | Separate root configuration and backend/state |

Splitting state too finely increases the work of passing outputs, synchronizing dependencies, and orchestrating pipelines. Merging too much into one state increases blast radius and access scope. Boundaries should be based on lifecycle and operational responsibility, not solely on directory structure.

## 10. Managing Providers in Reusable Modules

A reusable module should declare the providers it requires, including `source` and appropriate version constraints. Actual provider configurations such as region, account, and authentication are usually supplied by the root module or pipeline.

Example `versions.tf` file in a module:

~~~hcl
terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
    }
  }
}
~~~

The root module configures the provider:

~~~hcl
provider "aws" {
  region = var.aws_region
}
~~~

If a module requires provider aliases, the root module can pass the appropriate providers via the `providers` attribute of the module call. This allows the module to receive the correct account or region scope without hardcoding credentials into module code.

Do not place backend configuration inside a child module. The backend is a decision of the root configuration because it determines where and how the state for the entire deployment is stored.

## 11. Module Versioning and Compatibility

When a module is used across multiple root configurations or multiple repositories, module changes can affect consumers. You need to decide how releases and upgrades are handled.

**Internal modules via relative paths.** Suitable when the module and its usage sites live in the same repository and are typically updated in the same pull request. Module changes can immediately affect every root configuration calling it, so pipelines need to check affected consumers.

**Modules from Git or a registry.** Suitable when the module is released and consumed independently. Pin a specific tag or version so deployments do not automatically pick up new changes. With Git sources, choose a stable ref such as a tag or specific commit.

You can apply a compatibility versioning convention:

| Change type | Example | Suggested release |
|---|---|---|
| Backward-compatible bug fix | Fixing a condition or tag without changing the interface | Patch |
| Backward-compatible addition | Adding an optional input with a safe default or a new output | Minor |
| Breaking interface change | Removing/renaming an input, changing type, or changing output semantics | Major |

This is a common versioning convention; the team should explicitly document its compatibility policy. A new required input or a changed default can impact consumers and should be treated as a major change even if variable names remain unchanged.

Do not upgrade all consumers to a new version immediately without appropriate plans, tests, and review time.

## 12. Testing a Module Before Sharing

A reusable module has a wider blast radius than a one-off snippet. Therefore, both the interface and behavior must be tested.

Testing layers may include:

- **Format and validate:** code is formatted consistently and configuration is valid.
- **Input checks:** invalid, missing, or out-of-range values produce clear error messages.
- **Output checks:** outputs have stable names, types, and semantics.
- **Plan checks:** the module proposes the expected resources without unintended replacements.
- **Integration testing:** deploy in a test account or environment and verify behavior.
- **Security checks:** access permissions, encryption, logging, public exposure, and secret handling comply with policy.

For example, the `service-node` module should verify that:

- Names and tags are applied consistently.
- The server uses the passed-in subnet and image.
- The security group opens only the required ports.
- Outputs return the ID and private IP of the correct server.
- Changing an input does not cause unintended resource replacement.

Provide examples so module users understand how to call it. One minimal example and one realistic configuration example are usually more useful than multiple redundant examples.

## 13. Documentation and Module Support Ownership

A reusable module needs a README describing:

- Purpose and scope of responsibility.
- Resources the module creates or manages.
- Required inputs, optional inputs, data types, and defaults.
- Published outputs.
- Required providers and versions.
- External dependencies.
- Usage examples.
- Limitations, breaking behaviors, and upgrade guidance.

Identify the person or team that owns the module. Ownership includes reviewing changes, fixing bugs, releasing versions, updating documentation, and notifying consumers.

For critical modules, you can use `CODEOWNERS` or branch protection rules to require owner review. However, human review does not replace automated testing; the two mechanisms complement each other.

## 14. Extracting a Module from Managed Code: Watch State Addresses

A refactor may only change declaration locations in the repository, yet it changes the resource address Terraform stores in state.

For example, before extraction, the server has the address:

~~~text
aws_instance.catalog
~~~

After moving it into the `catalog` module, the address may become:

~~~text
module.catalog.aws_instance.service
~~~

If the tool does not recognize this as the same resource, the plan may propose destroying the old resource and creating a new one. This can cause downtime or change identities.

When refactoring, use the state-address migration mechanism supported by Terraform, such as a `moved` block:

~~~hcl
moved {
  from = aws_instance.catalog
  to   = module.catalog.aws_instance.service
}
~~~

If multiple resources need to be moved, each resource must be mapped accurately from its old address to its new address. For cases where `moved` blocks are not suitable, the `state move` command can be used under a controlled process.

Safe workflow:

1. Verify the old resources and current state.
2. Back up the state according to the backend's procedure.
3. Create the module and move the configuration without changing resource semantics.
4. Declare the appropriate old-to-new address mappings.
5. Generate a plan and verify that Terraform recognizes the move operations and does not propose unintended destroy/create actions.
6. Review and apply according to the environment's process.
7. Verify actual resources, state, and a subsequent plan.

Do not combine a module refactor with major architectural changes in the same step if they can be separated. When an incident occurs, root-cause analysis and recovery are easier when each change has a clear scope.

## 15. Anti-Patterns When Creating Reusable Modules

| Anti-pattern | Problem | Improvement |
|---|---|---|
| Creating a module just to reduce line count | Adds indirection with no operational benefit | Keep small code inline where used |
| Generic module with too many flags | Confusing interface, many branches and untested combinations | Split by responsibility or create specialized components |
| Grouping resources with different lifecycles | Small changes can impact unrelated components | Separate by lifecycle and ownership |
| Hardcoding account, region, or environment names | Module cannot be safely reused elsewhere | Pass values via inputs and providers |
| Reading root module variables or files from a child module | Creates implicit dependencies and hinders reuse | Use an explicit input/output interface |
| Exposing too many outputs | Couples consumers to internal details | Expose only necessary attributes |
| Using modules as a substitute for state boundaries | Misunderstands ownership and deployment scope | Use separate root configurations/backends when needed |
| Not pinning module versions | Consumers can receive unplanned changes | Pin version, tag, or commit |
| Not testing consumers | Module upgrades can break usage sites | Test examples and relevant root configurations |
| Extracting a module without handling state addresses | Plan may propose replacing resources | Use `moved` blocks or an appropriate state move process |

## 16. Decision and Module Extraction Workflow

The following workflow can be used during design reviews:

~~~mermaid
flowchart TD
    A["Detect duplicated config or complex component"] --> B["Identify responsibility and lifecycle"]
    B --> C{"Do parts share purpose and change together?"}
    C -- "No" --> D["Keep separate or split by responsibility"]
    C -- "Yes" --> E["Design inputs, outputs, and providers"]
    E --> F{"Is interface stable with minimal implicit dependencies?"}
    F -- "Not yet" --> G["Clarify boundaries and data first"]
    G --> E
    F -- "Yes" --> H["Create module and examples"]
    H --> I["Test module and consumers"]
    I --> J["Inspect plan and state addresses"]
    J --> K["Review, release, and update docs"]
~~~

Execution steps:

1. Find similar configuration blocks and determine whether they truly enforce the same policy.
2. Identify which resources belong to the same responsibility, lifecycle, and owning team.
3. Distinguish invariant parts from parts that vary by environment or service.
4. Design the required inputs, outputs, and providers.
5. Create the module with a simple usage example.
6. Migrate one consumer first and inspect the plan.
7. Test remaining consumers, especially cases with differing configurations.
8. Update documentation, versioning, and support processes.
9. Monitor initial deployments to catch missing interface elements or wrong assumptions.

If extraction makes the module more complex, introduces too many parameters, or forces many exceptions, revisit the boundary. The similar code snippets may only look alike on the surface and should not share a module.

## Checklist Before Extracting a Module

- [ ] The component has a single, easily describable responsibility.
- [ ] Resources share a lifecycle or are modified as a single unit.
- [ ] There is a need for reuse, independent testing, or separate management.
- [ ] A module owner or owning team has been identified.
- [ ] Inputs clearly express valid differences across environments and consumers.
- [ ] Outputs expose only necessary attributes.
- [ ] Providers and external dependencies are declared explicitly.
- [ ] The module does not read internal variables or files from the root module.
- [ ] There are not too many optional flags forcing disparate cases into one interface.
- [ ] A README and usage examples exist.
- [ ] Format, validate, input, output, and plan checks are in place.
- [ ] Existing consumers have been identified and tested.
- [ ] If moving managed resources, state addresses have been handled.
- [ ] Versioning and upgrade processes are defined if the module is released separately.

An infrastructure component should be extracted when responsibility boundaries are clear and sharing reduces the cost of change, testing, or operations. Keep the interface small, dependencies explicit, and lifecycle aligned. When done well, a module becomes a unit that can be understood, tested, and maintained, rather than just a wrapper around similar lines of code.
