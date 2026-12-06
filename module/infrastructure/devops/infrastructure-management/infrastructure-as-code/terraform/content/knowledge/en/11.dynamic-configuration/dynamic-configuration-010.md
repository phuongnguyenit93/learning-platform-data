# Keeping Configurations Readable as Resource Variants Grow

**Chapter: Replication and Dynamic Configuration**

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, learners practice managing infrastructure with Terraform and HCL, from providers, resources, and modules to the plan/apply workflow and dependency graph. As a system grows, a configuration may require many subnets, security groups, rules, instances, or modules with minor differences in names, zones, sizes, and policies. Copying individual blocks makes configurations verbose, hard to synchronize, and prone to drift across variants.

Terraform provides iteration expressions and data structures to describe multiple variants from a common template. Use **for_each** for resources or modules with distinct identities; use **dynamic blocks** when repeatedly generating nested blocks inside a resource; use **locals** and **for expressions** to normalize data before use. Choosing the right mechanism keeps configurations concise while still showing clearly which data drives each resource.

## 1. Why Do Configurations Need Dynamic Organization?

Suppose an application has three subnets: public, private for applications, and private for data. If each subnet is declared in a separate resource block, many attributes such as VPC ID, common tags, and encryption policies end up duplicated. When adding a fourth subnet, the author must copy another block and remember to update every attribute properly.

A dynamic configuration separates two parts:

- **Resource template:** describes attributes shared across variants.
- **Variant data:** describes differing values such as CIDRs, availability zones, names, and tags.

For example, data can be represented as a map:

~~~hcl
subnets = {
  public_a = {
    cidr_block        = "10.90.1.0/24"
    availability_zone = "ap-southeast-1a"
  }
  private_app_a = {
    cidr_block        = "10.90.11.0/24"
    availability_zone = "ap-southeast-1a"
  }
  private_data_b = {
    cidr_block        = "10.90.22.0/24"
    availability_zone = "ap-southeast-1b"
  }
}
~~~

Each element has a stable key and a group of attributes. Terraform can iterate over this map to create subnets using the same template. When a variant needs to be added, operators add data rather than copying an entire resource block.

Dynamic organization does not mean everything must go inside a loop. If two resources differ significantly in behavior, lifecycle, or security requirements, declaring them separately may be easier to read and review.

## 2. Choosing the Right Iteration Level: Resource, Module, or Nested Block

Terraform offers multiple iteration mechanisms, each solving a different structural pattern:

| Mechanism | When to Use | Result |
|---|---|---|
| **for_each** on resource | Multiple resources of the same type, each with an identifying key | One resource instance per element |
| **for_each** on module | Multiple deployments of the same module | One module instance per element |
| **dynamic block** | One resource or data source needs a variable number of sub-blocks | Multiple nested blocks inside the same configuration |
| **count** | Need an integer number of instances, often toggling one component on/off | Instances indexed starting at 0 |
| **for expression** | Need to transform, filter, or build maps/lists from existing data | A new value to use in configuration |

For example, multiple subnets are independent resources and therefore suit resource-level **for_each**. Multiple ingress rules sit inside a single security group and therefore suit a **dynamic block**. Multiple environments deploying the same module can suit module-level **for_each**.

Do not use dynamic blocks to create independent resources. Dynamic blocks only generate nested blocks according to the provider schema and do not create separate resource addresses in state.

## 3. Designing Input Data with Maps and Objects

A readable dynamic configuration usually starts with clear data types. Maps provide keys to identify variants; objects group the attributes of each variant.

Example input variable declaration for subnets:

~~~hcl
variable "subnets" {
  description = "Subnet definitions keyed by stable names"
  type = map(object({
    cidr_block        = string
    availability_zone = string
    tags              = map(string)
  }))
}

variable "common_tags" {
  description = "Tags applied to every subnet"
  type        = map(string)
  default     = {}
}
~~~

This type definition enforces that every subnet must have a CIDR, availability zone, and tag map. Terraform can validate the input structure before applying changes. Readers also immediately see what information each variant must provide.

Example input values:

~~~hcl
subnets = {
  public_a = {
    cidr_block        = "10.90.1.0/24"
    availability_zone = "ap-southeast-1a"
    tags = {
      Tier = "public"
    }
  }
  private_app_a = {
    cidr_block        = "10.90.11.0/24"
    availability_zone = "ap-southeast-1a"
    tags = {
      Tier = "private"
      Role = "application"
    }
  }
}

common_tags = {
  Project     = "payments"
  Environment = "staging"
  ManagedBy   = "Terraform"
}
~~~

The keys **public_a** and **private_app_a** are the logical identities of each subnet in the configuration. Attributes inside the object describe the differences between them. Choose meaningful, stable keys instead of list positions that can shift when elements are added or reordered.

## 4. Using locals to Normalize Data

Locals allow naming computed values and reusing them across multiple resources. When inputs have many variants, locals help separate data normalization from resource declarations.

Example merging common tags with each subnet's specific tags:

~~~hcl
locals {
  subnet_tags = {
    for name, subnet in var.subnets :
    name => merge(var.common_tags, subnet.tags)
  }
}
~~~

The **for** expression iterates over each key-value pair in the map. The **merge** function combines common tags with specific tags; if the same key appears in both maps, the value in the later map overrides the earlier one. In this example, subnet-specific tags take precedence over common tags.

You can use the result in a resource:

~~~hcl
variable "vpc_id" {
  type = string
}

resource "aws_subnet" "this" {
  for_each = var.subnets

  vpc_id            = var.vpc_id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.availability_zone
  tags              = local.subnet_tags[each.key]
}
~~~

Here, **each.key** is the subnet key and **each.value** is the corresponding object. Locals allow the tag expression to be defined once, while the resource block focuses on subnet attributes.

## 5. Creating Multiple Resources with for_each

**for_each** accepts a map or a set of strings. Terraform creates a separate instance for each element and uses the key or string value as part of the instance address.

Complete example:

~~~hcl
variable "vpc_id" {
  description = "VPC ID for application subnets"
  type        = string
}

variable "subnets" {
  type = map(object({
    cidr_block        = string
    availability_zone = string
    tags              = map(string)
  }))
}

variable "common_tags" {
  type    = map(string)
  default = {}
}

locals {
  subnet_tags = {
    for name, subnet in var.subnets :
    name => merge(var.common_tags, subnet.tags)
  }
}

resource "aws_subnet" "this" {
  for_each = var.subnets

  vpc_id            = var.vpc_id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.availability_zone
  tags              = local.subnet_tags[each.key]
}
~~~

With an input containing two keys **public_a** and **private_app_a**, Terraform creates the addresses:

~~~text
aws_subnet.this["public_a"]
aws_subnet.this["private_app_a"]
~~~

Each instance has its own state and lifecycle. Adding a new key creates an additional instance; changing an element's value affects only the corresponding instance as long as the changed attribute does not require resource replacement.

Resource-level `for_each` is especially useful when each variant has a stable name, may need independent updates or deletions, and should be clearly visible in the plan.

## 6. Filtering and Transforming Configuration Sets Before Iterating

Not every element in the input needs to be deployed in every environment. You can use a conditional `for` expression to build a sub-map containing only enabled elements.

Example:

~~~hcl
variable "vpc_id" {
  type = string
}

variable "services" {
  type = map(object({
    enabled = bool
    port    = number
    path    = string
  }))
}

locals {
  enabled_services = {
    for name, service in var.services :
    name => service if service.enabled
  }
}

resource "aws_lb_target_group" "service" {
  for_each = local.enabled_services

  name        = each.key
  port        = each.value.port
  protocol    = "HTTP"
  target_type = "ip"
  vpc_id      = var.vpc_id

  health_check {
    path = each.value.path
  }
}
~~~

The **if service.enabled** condition excludes disabled services from the map. Resources are created only for the remaining keys. If an existing service is switched from enabled to false, Terraform proposes deleting the corresponding instance. Therefore, changing an enabled flag is a real lifecycle change that must be reviewed in the plan.

Name locals after their business meaning, such as **enabled_services**, **private_subnets**, or **replica_regions**. Good names help readers understand how the dataset was filtered without having to parse the entire expression.

## 7. Distinguishing count and for_each

Both meta-arguments can create multiple instances, but their identification models and behavior when inputs change differ.

| Criterion | count | for_each |
|---|---|---|
| Input | Non-negative integer | Map or string set |
| Instance identifier | Numeric index | Map key or string element |
| Reference | resource.name[index] | resource.name[key] |
| Suitable for | Simple counts or on/off toggles | Variants with distinct names and attributes |
| Impact of inserting element | May shift indices | Stable keys preserve addresses of other elements |

Example using `count` to enable or disable an optional resource:

~~~hcl
variable "enable_dashboard" {
  description = "Whether to create the shared dashboard"
  type        = bool
  default     = false
}

variable "dashboard_body" {
  description = "Dashboard definition in CloudWatch dashboard JSON format"
  type        = string
}

resource "aws_cloudwatch_dashboard" "application" {
  count          = var.enable_dashboard ? 1 : 0
  dashboard_name = "application-overview"
  dashboard_body = var.dashboard_body
}
~~~

In this example there are zero or one dashboards, so `count` is simple and clear. When multiple dashboards with different names, owners, or contents are needed, a map with `for_each` expresses each dashboard's identity better.

Do not use `count` for a list of variants where elements can be added or removed in the middle if element order does not represent identity. Terraform uses indices as addresses; reordering the list can alter the mapping between instances and data.

## 8. Generating Nested Blocks with dynamic

Some resources have repeatable nested blocks. For example, a security group has multiple ingress blocks, a load balancer has multiple listener rules, or a configuration has multiple nested settings per the provider schema.

A dynamic block generates nested blocks from a dataset. Syntax:

~~~hcl
dynamic "<BLOCK_TYPE>" {
  for_each = <COLLECTION>
  iterator = <ITERATOR_NAME>

  content {
    # Nested block attributes
  }
}
~~~

Where:

- **BLOCK_TYPE** is the nested block name supported by the resource or data source schema.
- **for_each** is the list, map, or set of values used to generate blocks.
- **iterator** names the loop variable to access the current element; if omitted, the default name is the dynamic block's name.
- **content** describes the body of each generated block.

Example of a security group with multiple ingress rules:

~~~hcl
variable "vpc_id" {
  type = string
}

variable "security_groups" {
  type = map(object({
    description = string
    ingress = list(object({
      description = string
      from_port   = number
      to_port     = number
      protocol    = string
      cidr_blocks = list(string)
    }))
  }))
}

resource "aws_security_group" "this" {
  for_each = var.security_groups

  name        = each.key
  description = each.value.description
  vpc_id      = var.vpc_id

  dynamic "ingress" {
    for_each = each.value.ingress
    iterator = rule

    content {
      description = rule.value.description
      from_port   = rule.value.from_port
      to_port     = rule.value.to_port
      protocol    = rule.value.protocol
      cidr_blocks = rule.value.cidr_blocks
    }
  }
}
~~~

There are two levels of iteration here:

1. **for_each** on the resource creates one security group per key in the map.
2. **dynamic ingress** creates multiple nested ingress blocks inside each security group from its rule list.

The **rule** iterator distinguishes the current rule element from the outer resource's **each**. This naming approach is especially helpful when nesting multiple loops.

Dynamic blocks work only with nested blocks published in the provider schema. They do not create standalone resources and cannot be used to generate meta-arguments such as `lifecycle` or `depends_on`. If a structure needs its own address, lifecycle, or management permissions, declare a standalone resource instead of bundling it into a dynamic block.

## 9. Combining for_each and dynamic in One Model

When you have multiple resource groups, each with multiple nested configurations, you can use a map of objects as the primary data model. For example, each security group has a set of ingress rules:

~~~hcl
security_groups = {
  web = {
    description = "Ingress for web tier"
    ingress = [
      {
        description = "HTTPS from approved clients"
        from_port   = 443
        to_port     = 443
        protocol    = "tcp"
        cidr_blocks = ["203.0.113.0/24"]
      }
    ]
  }
  admin = {
    description = "Administrative access"
    ingress = [
      {
        description = "SSH from operations network"
        from_port   = 22
        to_port     = 22
        protocol    = "tcp"
        cidr_blocks = ["198.51.100.0/24"]
      },
      {
        description = "HTTPS from operations network"
        from_port   = 443
        to_port     = 443
        protocol    = "tcp"
        cidr_blocks = ["198.51.100.0/24"]
      }
    ]
  }
}
~~~

Resource-level `for_each` uses the keys **web** and **admin** to create two security groups. The dynamic block iterates over each group's own ingress list. Adding a rule to `web` changes only `web`'s nested configuration; there is no need to duplicate an entire resource block.

In practice, design appropriate egress, traffic sources, and security policies. Do not use illustrative example CIDRs as a production allowlist unless approved.

## 10. Iterating Over Modules to Standardize Multiple Components

Modules also support **for_each**. This approach fits when a set of services shares the same structure but must be deployed multiple times with different inputs.

~~~hcl
variable "services" {
  type = map(object({
    port        = number
    instance_type = string
    subnet_ids  = list(string)
  }))
}

module "service" {
  for_each = var.services
  source   = "./modules/service"

  name          = each.key
  port          = each.value.port
  instance_type = each.value.instance_type
  subnet_ids    = each.value.subnet_ids
}
~~~

Terraform creates one module instance per service key. Resources inside the module are replicated per module instance and have state addresses containing the corresponding key. Therefore, service keys must also be stable and meaningful.

When a module is iterated, each instance can use different inputs while sharing the same source code. This maintains one consistent deployment pattern for multiple services while letting input data control the number of services.

## 11. Keeping for_each Keys Stable

With `for_each`, map keys or set elements become part of the instance address in Terraform state. For example:

~~~text
aws_subnet.this["public_a"]
aws_subnet.this["private_app_a"]
~~~

If the key **private_app_a** is changed to **application_private_a**, Terraform may see the old address as deleted and the new address as created. Even though the CIDR and other attributes are unchanged, changing the key affects state identity.

With Terraform 1.1 or later, when you need to rename a key while preserving the existing object, you can use a `moved` block to inform Terraform of the address change:

~~~hcl
moved {
  from = aws_subnet.this["private_app_a"]
  to   = aws_subnet.this["application_private_a"]
}
~~~

Every key change must be reviewed carefully. A `moved` block must reflect the exact old and new addresses, and remain in the configuration long enough for workspaces or environments applying the change to process the state move.

`for_each` keys must be determinable before Terraform executes remote operations. Do not use an ID only available after resource creation as a key if Terraform cannot know the map key during the plan phase. Also do not use sensitive data as keys, because keys appear in resource addresses and can be displayed in plans or state.

## 12. Optional Conditions and Handling Missing Data

Some variants may omit an optional attribute or not need nested blocks generated. You can pass an empty list so zero blocks are created:

~~~hcl
variable "vpc_id" {
  type = string
}

variable "ingress_rules" {
  type = list(object({
    from_port   = number
    to_port     = number
    protocol    = string
    cidr_blocks = list(string)
  }))
  default = []
}

resource "aws_security_group" "application" {
  name   = "application"
  vpc_id = var.vpc_id

  dynamic "ingress" {
    for_each = var.ingress_rules

    content {
      from_port   = ingress.value.from_port
      to_port     = ingress.value.to_port
      protocol    = ingress.value.protocol
      cidr_blocks = ingress.value.cidr_blocks
    }
  }
}
~~~

When the list is empty, the dynamic block generates no ingress blocks. This is cleaner than creating a dummy rule just to satisfy an iteration construct.

If a fallback value is needed, normalize it using locals, conditionals, or appropriate functions. Avoid repeating null-handling expressions across individual resource attributes. Decide the missing-data policy in one place and name the normalized result.

## 13. Validating Input Data Before Replicating

When one input creates multiple resources, a single data error can impact multiple instances. Validate critical conditions on input variables.

Example verifying ports fall within a valid range:

~~~hcl
variable "service_ports" {
  description = "Ports exposed by application services"
  type        = map(number)

  validation {
    condition = alltrue([
      for port in values(var.service_ports) :
      port >= 1 && port <= 65535
    ])
    error_message = "Every service port must be between 1 and 65535."
  }
}
~~~

Validation can check formats, value ranges, or business rules evaluable from inputs. For relationships across multiple attributes, use readable conditions and error messages that describe how to fix them.

In addition to validation, check:

- Whether map keys are unique and stable.
- Whether CIDRs are valid and non-overlapping per network requirements.
- Whether common tags and specific tags have clear precedence rules.
- Whether the iterated list can be empty or must have elements.
- Whether values used as keys are already known at plan time.
- Whether removing an element from a map will lead to unintended resource deletion.

## 14. Keeping Configurations Readable and Avoiding Over-Abstraction

Dynamic configuration helps when variants genuinely share one template. If a resource has many exceptions, nested conditionals, or multiple dynamic branches, reviewers may struggle to understand the final outcome.

Some organizational principles:

1. Use a map of objects when each variant has a name and multiple attributes.
2. Name keys after their role, such as **public_a**, **private_app_b**, or **worker_batch**.
3. Use locals to normalize or filter data rather than stuffing all logic into a single attribute.
4. Split modules when a group of resources has its own interface, lifecycle, or responsibility.
5. Use dynamic blocks for repeatable nested blocks per provider schema; keep static blocks when there are few items and the structure is clearer.
6. Limit nested conditionals; if a rule has many cases, represent the cases in a data map or named locals.
7. Read the plan to confirm each key creates the intended address and attributes.

A shorter configuration is not automatically more maintainable. The goal is to make the relationship between input data, instances, and deployment behavior understandable during review.

## 15. Common Errors and Fixes

| Error | Cause | Fix |
|---|---|---|
| Using `count` for a list with distinct identities | Indices shift when elements are added or reordered | Use a map and `for_each` with stable keys |
| `for_each` keys unknown during plan | Keys depend on attributes only available after apply | Use stable, pre-known input keys |
| Using sensitive data as keys | Keys appear in instance addresses | Use non-sensitive identifiers |
| Dynamic block rejected | Block name is not in the provider schema | Check resource documentation and use the right nested block |
| Confusing `dynamic` with resource `for_each` | Trying to create separate resources via nested blocks | Use resource-level `for_each` |
| Changing keys causes Terraform to propose destroy/create | Instance address changed | Keep keys stable or declare proper `moved` blocks |
| Map missing required attribute | Incomplete object type or input data | Declare proper types and validation |
| Overly complex loop conditions | Mixing filtering, normalization, and resource creation in one expression | Extract into clearly named locals |
| Removing map element without checking plan | Corresponding instance is removed from desired configuration | Review destroy operations before applying |
| Using `dynamic` for non-repeating structures | Over-abstraction hurts readability | Keep static blocks when simpler |

## 16. Verification Workflow for Dynamic Configurations

Before applying a change with multiple variants:

1. Check the type and structure of input maps/lists/objects.
2. Confirm `for_each` keys are stable, non-sensitive, and known at plan time.
3. Verify locals and `for` expressions produce the intended set of elements.
4. Confirm dynamic blocks generate the right nested blocks per the provider schema.
5. Run **terraform fmt -check** and **terraform validate**.
6. Run **terraform plan** with the target environment's inputs.
7. Review resource/module instance addresses, especially when adding, removing, or renaming keys.
8. Inspect destroy, replacement, and security policy changes.
9. Apply only once the variant set and lifecycle impacts are confirmed.

Example commands:

~~~bash
terraform fmt -check
terraform validate
terraform plan
~~~

The plan is where you verify results after Terraform expands `for_each` and dynamic blocks. Review both instance addresses and final attributes rather than reviewing only the input map.

## 17. Conclusion

As the number of resource variants grows, maps and objects help describe structured data; locals and `for` expressions help normalize or filter data; `for_each` creates resource or module instances with distinct identities; dynamic blocks generate repeatable nested blocks per provider schema.

Choose iteration mechanisms at the right configuration level, keep `for_each` keys stable, validate data types, and review plans after Terraform expands the configuration. Dynamic structures with clear naming and sound module boundaries reduce duplication, maintain consistency, and keep infrastructure changes controllable as systems scale.
