# Balancing Duplicate Configuration and Over-Abstracted Layers

In Infrastructure as Code (IaC), configurations can be reused through local values, loops, modules, and shared components. Reuse helps reduce duplication, keep rules consistent, and make changes easier to control. However, every abstraction layer also introduces interfaces, parameters, dependencies, versioning, and a learning curve.

If you extract too little, the same rule appears in multiple places and gradually drifts apart. If you extract too much, a minor change may have to pass through multiple modules and confusing optional parameters. Good design balances two costs: **the cost of maintaining duplicate configuration** and **the cost of maintaining abstraction layers**.

## 1. What Are Duplicate Configuration and Abstraction Layers?

**Duplicate configuration** occurs when multiple parts of the codebase declare the same rule or the same structure. For example, multiple resource groups independently redefine `Project`, `Environment`, and `Owner` tags; multiple environments copy the same network setup; or multiple security groups repeat the same access rules.

Not all similar code snippets are duplication that must be eliminated. Two resources may look alike today yet have different lifecycles, owners, or future change requirements. Merging them into a shared component too early can make changing just one resource difficult.

An **abstraction layer** is a construct created to hide details and provide a simpler interface. In Terraform, common examples include local values, modules, module registries, input variables, outputs, and shared data structures. In other tools, abstraction layers may be templates, components, stacks, or configuration libraries.

An abstraction layer is valuable when it captures a stable responsibility, eliminates meaningful repetition, and makes results easier for users to understand. It becomes a burden when its interface is more complex than the original configuration, must accommodate numerous exceptions, or hides important differences.

## 2. Why You Should Not Apply DRY Mechanically

DRY (Don't Repeat Yourself) encourages avoiding duplication of the same knowledge or rule. In IaC, what should be avoided is duplicating **decisions that must remain consistent**, such as encryption policies, mandatory tagging rules, or standard network topologies.

However, copying two snippets does not automatically mean they represent the same decision. For example, two application teams might use the same VM size today, yet one team optimizes for cost while the other prioritizes high performance. Merging them into a module with numerous flags and conditionals to handle every possibility can make the abstraction harder to understand than two separate configurations.

Distinguish between three cases:

- **Syntactic duplication:** the same expression or configuration snippet is written in multiple places. Local values, loops, or functions can reduce this repetition.
- **Rule duplication:** the same technical decision or policy must be maintained consistently. There should be a single authoritative source, such as a shared module or policy as code.
- **Superficial similarity:** code blocks look alike yet serve different purposes, lifecycles, or owning teams. They can be kept separate so each side can evolve independently.

The goal is to reduce the number of places that must be edited when a rule changes, while keeping meaningful differences explicit.

## 3. The Cost of Duplicate Configuration

When the same rule is copied, every change requires finding and updating all copies. Missing even one place can produce inconsistent environments.

Common costs include:

- **Drift over time:** one environment receives a patch or policy update while another keeps the old configuration.
- **Difficult reviews:** pull requests edit many similar blocks, making it hard for reviewers to spot real differences.
- **Fragmented testing:** each copy may need to be tested separately; a rarely used copy easily becomes stale.
- **Poor traceability:** it is unclear which configuration block is authoritative and which are merely copies.
- **Security risk:** a permission, encryption, or network rule policy is updated on most—but not all—resources.

For example, three resource groups declare `Owner` and `Environment` tags independently. When the organization renames a tag or adds a `CostCenter` tag, operators must search every location. If one place is missed, cost reports or compliance policies may fail to identify that resource.

## 4. The Cost of Abstraction Layers

Extracting modules also carries costs. Every module adds an interface to design, documentation to maintain, and versions to manage.

| Cost | Symptom | Consequence |
|---|---|---|
| Input interface | Many variables, boolean flags, and defaults | Callers struggle to know what to pass |
| Conditional logic | Multiple branches by environment or resource type | Module becomes hard to read and hard to test |
| Dependencies | Modules calling other modules or depending on internal structure | Changes ripple through multiple layers |
| Difficult customization | Module cannot represent special cases | Users resort to workarounds or forks |
| Obscured behavior | One simple input creates many resources or permissions | Plans are hard to understand without reading deep into the module |
| Version management | Multiple repositories or differing module sources | Requires upgrades and version compatibility |
| Debugging | Errors arise inside nested modules | Hard to pinpoint which input or layer caused the failure |
| Learning curve | Newcomers must understand multiple abstractions before understanding resources | Increases onboarding and review time |

A module with excessive flags like `enable_public`, `enable_private`, `use_special_mode`, `create_extra_route`, `allow_legacy_access`, and `skip_validation` is usually a sign that its scope of responsibility has grown too wide. Those flags likely represent distinct architectures being forced into a single interface.

## 5. Choosing the Right Level of Reuse

Creating a module is not always necessary. You can progress from simpler mechanisms to broader shared constructs.

| Mechanism | Appropriate when | Example |
|---|---|---|
| Variables and local values | Naming internal expressions or rules | Name prefixes, common tags |
| `for_each` or `count` | Multiple resources of the same type share a similar structure | Creating multiple subnets or buckets from a map |
| Dynamic blocks | Repeating nested blocks based on input data | Multiple ingress rules in one security group |
| Child modules | A group of resources forms a unit with clear responsibility | Network module, database module |
| Versioned shared modules | Multiple root configurations or teams need the same stable capability | Standard network module in a private registry |
| Policy as code | A rule must be enforced across many modules and repositories | Mandatory encryption, tags, and region restrictions |

Choose the smallest mechanism that solves the problem cleanly. If you only need to compute a name prefix, a local value suffices. If you need to create multiple resources of the same type from data, `for_each` is usually easier to understand than duplicating resource blocks. If you need to package a group of resources with a clear interface and lifecycle, a module may fit.

## 6. Example: From Duplicated Configuration to `for_each`

Suppose you need to create two buckets for logs and artifacts. If both resources share the same structure and differ only in name, tags, or a few attributes, they can be declared separately:

~~~hcl
resource "aws_s3_bucket" "logs" {
  bucket = "payments-prod-logs"

  tags = {
    Project     = "payments"
    Environment = "prod"
    Purpose     = "logs"
  }
}

resource "aws_s3_bucket" "artifacts" {
  bucket = "payments-prod-artifacts"

  tags = {
    Project     = "payments"
    Environment = "prod"
    Purpose     = "artifacts"
  }
}
~~~

The snippet is readable, though the resource structure and common tags are repeated. If the number of buckets grows, you can switch to an input map and `for_each`:

~~~hcl
variable "project_name" {
  type = string
}

variable "environment" {
  type = string
}

variable "buckets" {
  type = map(object({
    purpose = string
  }))
}

locals {
  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}

resource "aws_s3_bucket" "this" {
  for_each = var.buckets

  bucket = format("%s-%s-%s", var.project_name, var.environment, each.key)

  tags = merge(local.common_tags, {
    Purpose = each.value.purpose
  })
}
~~~

Inputs can be:

~~~hcl
buckets = {
  logs = {
    purpose = "logs"
  }
  artifacts = {
    purpose = "artifacts"
  }
}
~~~

This keeps a single resource definition and uses data to instantiate multiple instances. It works well when buckets share the same lifecycle and set of managed attributes.

However, if the `logs` bucket needs completely different retention, lifecycle, and access permissions from the `artifacts` bucket, adding many optional attributes and conditionals to one resource can make the configuration hard to follow. When differences become significant, separating into two resources or two modules may be clearer.

When migrating from individual resources to `for_each`, resource addresses in state also change. Use a `moved` block or an appropriate state migration workflow so Terraform recognizes that old resources map to the new instances. Do not treat structural refactors as zero-impact changes; always inspect the plan to avoid proposed deletions and recreations.

## 7. When Should You Extract a Module?

A module adds value when it represents a capability or infrastructure unit with clear boundaries. Good signs include:

- A responsibility users can describe in one sentence.
- A group of resources typically created, modified, and decommissioned together.
- A stable input interface with a moderate number of parameters.
- Useful outputs for calling components.
- Ability to be tested and documented independently.
- Multiple environments or teams genuinely needing the same behavior.
- A team or owner responsible for maintenance.

For example, a network module can create the VPC, subnets, route tables, and necessary associations. Callers supply the CIDR, region, subnet layout, and tags; the module returns the VPC ID, subnet IDs, and details needed by other modules.

A good module allows callers to clearly understand its results from its name and interface. Callers do not need to know every internal detail, yet they must know what resources the module creates, what permissions it sets, what costs may arise, and which changes can trigger resource replacement.

### Example of a Network Module Interface

Directory structure:

~~~text
modules/
  network/
    main.tf
    variables.tf
    outputs.tf
~~~

Module inputs:

~~~hcl
variable "name" {
  type        = string
  description = "Network name"
}

variable "cidr_block" {
  type        = string
  description = "VPC CIDR"
}

variable "private_subnets" {
  type = map(object({
    cidr_block        = string
    availability_zone = string
  }))
  description = "Private subnets to create"
}

variable "tags" {
  type    = map(string)
  default = {}
}
~~~

Resources in the module can consume input data:

~~~hcl
resource "aws_vpc" "this" {
  cidr_block = var.cidr_block

  tags = merge(var.tags, {
    Name = var.name
  })
}

resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id            = aws_vpc.this.id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.availability_zone

  tags = merge(var.tags, {
    Name = format("%s-%s", var.name, each.key)
    Tier = "private"
  })
}
~~~

Outputs publish necessary information:

~~~hcl
output "vpc_id" {
  description = "ID of the VPC"
  value       = aws_vpc.this.id
}

output "private_subnet_ids" {
  description = "IDs of private subnets by name"
  value = {
    for name, subnet in aws_subnet.private :
    name => subnet.id
  }
}
~~~

The root module uses this component:

~~~hcl
module "network" {
  source = "./modules/network"

  name       = format("%s-%s-network", var.project_name, var.environment)
  cidr_block = var.vpc_cidr

  private_subnets = var.private_subnets
  tags            = local.common_tags
}
~~~

This is a meaningful boundary: the network module owns network resources and provides IDs to other components. If subnet creation changes later while preserving the interface and output semantics, callers may not need to change at all.

## 8. Designing a Just-Enough Module Interface

A module interface should express the decisions callers genuinely need to control. Do not expose every provider attribute if most users do not need to change them.

A good interface typically includes:

- **Clear names:** variables convey intent, not just raw provider attribute names.
- **Specific data types:** use appropriate `string`, `number`, `bool`, `list`, `map`, or `object` types.
- **Descriptions and validation:** explain requirements, value limits, and valid conditions.
- **Intentional defaults:** set defaults only when they represent safe behavior suitable for most cases.
- **Stable outputs:** publish only the information calling modules need.
- **Clear ownership:** which resources the module manages and which it does not.

Do not create a boolean variable for every minor variation. For example, a network module might have `enable_nat`, `enable_vpn`, `enable_firewall`, `enable_peering`, `enable_endpoint`, `enable_flow_logs`, and many more. If these features have different lifecycles or requirements, consider splitting them into separate modules or components that users compose as needed.

### Using Objects to Group Related Data

If multiple values are always passed together and share a unified meaning, they can be grouped into an object:

~~~hcl
variable "network" {
  type = object({
    name       = string
    cidr_block = string
    private_subnets = map(object({
      cidr_block        = string
      availability_zone = string
    }))
  })

  description = "Network configuration for the application"
}
~~~

Objects help express structured input, yet unrelated values should not be lumped together just to reduce variable count. One massive object containing network, database, backup, logging, and access configurations makes the interface hard to read and couples independent responsibilities.

## 9. Avoiding Overly Composite Modules with Too Many Responsibilities

A single large module might create networking, databases, clusters, IAM roles, servers, logging, and application deployments in one call. Initially this feels convenient, yet a small change in one part can affect the entire system.

Signs a module has become an overly broad abstraction:

- The module name describes a product or an entire environment rather than a single responsibility.
- Many variables are only used inside a single conditional branch.
- Outputs contain extensive information that few callers consume.
- Changing one component forces a version bump for the entire module.
- The module needs to know too much about the internal structure of other components.
- Users must toggle multiple flags to avoid creating unwanted resources.
- It is hard to test one feature without provisioning the entire system.

Split along responsibility and lifecycle boundaries. For example:

~~~mermaid
flowchart TD
    A["Root configuration"] --> B["Network module"]
    A --> C["Database module"]
    A --> D["Compute module"]
    A --> E["Observability module"]
    B --> D
    B --> C
    D --> E
    C --> E
~~~

The root module orchestrates the components and passes necessary outputs. Each module focuses on a group of resources with a clear responsibility. Not every project must have these exact modules; boundaries should reflect the actual architecture and organizational setup.

## 10. Reuse Does Not Mean Sharing Everything

Some rules should be shared broadly, while some details belong locally.

| Item | Appropriate sharing scope | Rationale |
|---|---|---|
| Mandatory tags and encryption standards | Shared policy or platform module | Requires consistency and centralized enforcement |
| Project naming conventions | Local value or shared convention library | Easy to reuse while letting each module have distinct names |
| Standard network topology | Shared network module | Relatively stable responsibility and interface |
| Application-specific bucket name | Root/application module | Tied to business domain and separate lifecycle |
| Specific configuration of one database | Database module or local config | Avoid adding flags for every exception to a shared module |
| Mandatory security rules | Policy as code and CI checks | Must apply across multiple modules, including third-party ones |
| Application artifact version | Release pipeline | Belongs to application lifecycle, not infrastructure lifecycle |

Some rules, such as encryption or region restrictions, should not rely solely on everyone calling the same module. Modules can be bypassed or pinned to older versions. Policy as code and platform-level permission controls enforce rules consistently even when configurations are written in different ways.

## 11. Impact on State, Dependencies, and Resource Lifecycles

A module is a code organization boundary, not automatically a state boundary. Many child modules often reside within the calling root module's state. Splitting modules does not mean each module can be deployed or locked independently.

This matters during refactors:

- Moving a resource into a child module can change the resource's address in state.
- Renaming a module or resource can cause Terraform to see it as a new resource without a `moved` block or proper state migration.
- Changing inputs can cause resources to be updated or replaced.
- Changing outputs can affect calling modules and pipelines.
- Splitting state creates new deployment boundaries, requiring dependency design and cross-state data passing.

When refactoring, inspect the plan to catch unintended destroy/create actions. Use `moved` blocks when appropriate to declare resource address moves within the same state. For moves across different states, follow a controlled state migration process and ensure two states never manage the same resource simultaneously.

Do not split modules simply to have more directories. Boundaries should reflect responsibility, ownership, and the need for independent change.

## 12. Versioning and Compatibility of Shared Modules

When multiple root configurations share one module, interface changes can impact multiple teams. Shared modules need a versioning policy.

Key principles:

- Pin tested module versions or commits in production environments.
- Backward-compatible additions should follow the organization's versioning convention.
- Changes to input names, data types, defaults, or outputs must be evaluated as interface changes.
- Breaking changes should include migration guides and an appropriate major version bump.
- Never automatically pull the latest version in production pipelines without review and testing.
- Maintain a changelog, usage examples, and information about behaviors that could replace resources.

Shared modules should not be modified merely to accommodate a one-off exception for a single project. If a new requirement only applies to one team, consider local configuration or a specialized module. If multiple teams genuinely need it, design the interface change and test it before release.

## 13. Testing and Documenting Abstraction Layers

A module reused in many places has wide impact. Therefore, testing rigor should match its usage scope and risk.

Combine these checks:

- **Format and validate:** check formatting and Terraform structure.
- **Static analysis:** catch common mistakes, security misconfigurations, and convention violations.
- **Unit-style tests:** test `locals` logic, validations, and input scenarios.
- **Plan tests:** verify the module proposes the expected resources and attributes.
- **Integration tests:** deploy in an ephemeral environment to test provider interactions.
- **Policy checks:** verify mandatory requirements such as encryption, tags, regions, and permissions.
- **Compatibility tests:** test the module against supported inputs and provider versions.

Module documentation should answer: what does the module create, what inputs does it require, what outputs are usable, what permissions are needed, which resources can be replaced, and how to upgrade versions.

A module with few users and a simple interface may need only brief documentation. A foundational module called by dozens of teams needs thorough examples, versioning conventions, tests, and migration guides.

## 14. Decision Workflow for Whether to Extract

When you encounter a repeated configuration block, follow this sequence:

1. **Identify what is repeating:** is it syntax, a rule, data, or simply two blocks that look similar?
2. **Compare lifecycles:** are the resources typically created, modified, and decommissioned together?
3. **Compare reasons for change:** do consuming teams share the same policies and future needs?
4. **Pick the smallest mechanism:** local value, `for_each`, dynamic block, child module, or policy as code.
5. **Design the interface:** expose only needed inputs and outputs; avoid unowned flags and exceptions.
6. **Check state impact:** determine whether resource addresses change and whether migration or `moved` blocks are needed.
7. **Test and review:** compare before/after plans, verify created resources, and assess readability.
8. **Monitor after reuse:** if the module repeatedly requires workarounds, revisit the boundary or interface.

A simple decision table:

| Question | If yes | If no |
|---|---|---|
| Do the snippets represent the same rule that must stay consistent? | Consider moving the rule to a shared source | Keep separate if only syntactically similar |
| Are resources the same type differing mainly in data? | Use `for_each` or structured data | Keep separate resources or consider different modules |
| Does the resource group have a clear responsibility and lifecycle? | Consider a child module | Do not merge solely to reduce line count |
| Do multiple root configurations genuinely need the same behavior? | Consider a versioned module | Use a local module or separate configuration |
| Does the module interface need many exception flags? | Revisit boundaries and split responsibilities | The interface may be simple enough |
| Could the refactor change state addresses or replace resources? | Plan migration and review the plan | Still inspect the plan to confirm |

## 15. Common Mistakes

**Extracting a module as soon as two snippets look alike.** Two blocks may only look similar right now while having different reasons to change. Before merging, verify the shared rule and lifecycle.

**Trying to eliminate every repeated line.** A bit of duplication can keep configurations readable and let two components evolve independently. Do not create modules solely to reduce line counts.

**Creating modules with too many optional variables.** Numerous boolean flags and conditional branches indicate a module is carrying too many responsibilities. Split into components with clear interfaces.

**Creating overly generic modules.** A module that merely passes through every provider attribute without establishing conventions or shared value may only add another layer to read and upgrade.

**Using modules as a substitute for policy as code.** Shared modules can be bypassed or pinned to old versions. Mandatory policies should be checked independently in pipelines or at the platform level.

**Ignoring state during refactors.** Moving resources into a module or changing addresses can cause plans to propose deleting and recreating resources. Use `moved` blocks or proper migration and verify the plan.

**Not versioning modules.** Changes to shared modules can affect multiple environments. Pin versions and test upgrades before broad rollout.

**Grouping components with different lifecycles.** For example, creating networking and releasing application versions in the same module makes both workflows hard to change independently. Split by responsibility and lifecycle.

**No owner for the abstraction.** An unmaintained shared module accumulates exceptions and goes stale. Every shared component needs an owner, documentation, and a process for handling changes.

## 16. Key Takeaways

Configuration reuse aims to maintain a shared rule in a single place and keep related components consistent. However, abstraction layers also introduce costs in interfaces, dependencies, testing, versioning, and debugging.

Distinguish syntactic duplication from rule duplication and superficial similarity. Use local values or loops for simple patterns; use modules when there is a clear responsibility and lifecycle; use policy as code for mandatory rules across many components. Keep meaningful differences where they belong, design a just-enough module interface, and verify state impact before refactoring.

A good configuration is not the one with the fewest lines. It is the one operators can understand, review, test, reuse, and modify without introducing unnecessary risk.
