# Using Dynamic Blocks for Repeated Nested Blocks

In Terraform, a resource sometimes has multiple nested blocks of the same type. For example, a security group has multiple ingress rules, a listener has multiple actions, or a service configuration has multiple sub-entries. Writing each block manually makes the configuration long and hard to scale when the number of elements changes.

A **dynamic block** allows Terraform to generate nested blocks from a collection such as a list, map, or set. You describe the block structure once inside the **content** block and use **for_each** to generate the number of blocks matching the input data. This keeps HCL configurations concise, consistent, and well suited for modules supporting multiple infrastructure variants.

This lesson focuses on how to declare a dynamic block, how to use iterators and content, how to generate optional or nested blocks, and how to choose between a dynamic block and resource-level **for_each**. The primary example uses an AWS security group to generate multiple ingress rules from an input map.

## 1. Nested Blocks and Dynamic Blocks

Some resources contain repeatable nested blocks inside them. These are part of the resource schema defined by the provider.

For example, a security group resource can contain multiple **ingress** blocks:

~~~hcl
resource "aws_security_group" "application" {
  name        = "application-sg"
  description = "Security group for application"
  vpc_id      = var.vpc_id

  ingress {
    description = "HTTP from internal network"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["10.20.0.0/16"]
  }

  ingress {
    description = "HTTPS from internal network"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["10.20.0.0/16"]
  }
}
~~~

Both **ingress** blocks share the same structure but have different values. As the number of rules grows, manual repetition easily causes inconsistencies or omitted attributes.

A dynamic block replaces manual repetition with a collection:

~~~hcl
dynamic "ingress" {
  for_each = var.ingress_rules

  content {
    from_port = ingress.value.from_port
    to_port   = ingress.value.to_port
    protocol  = ingress.value.protocol
  }
}
~~~

Terraform iterates over each element in **var.ingress_rules** and generates one **ingress** block per element. The name in **dynamic "ingress"** must be a nested block type supported by the parent resource.

A dynamic block does not create an independent resource. The generated blocks belong to the parent resource's configuration and are processed by the provider according to that resource's schema.

## 2. Structure and Components of a Dynamic Block

General syntax:

~~~hcl
dynamic "BLOCK_TYPE" {
  for_each = COLLECTION
  iterator = ITERATOR_NAME
  labels   = LABEL_EXPRESSIONS

  content {
    # Arguments and nested blocks of BLOCK_TYPE
  }
}
~~~

Where:

- **BLOCK_TYPE** is the nested block name supported by the provider.
- **for_each** is the collection Terraform iterates over to generate blocks.
- **iterator** names the object representing the element currently being processed.
- **labels** supplies labels for the block if the nested block schema requires them.
- **content** describes the body of each generated block.

In many cases, only **for_each** and **content** are needed. **iterator** and **labels** are used when scope clarity is needed or when satisfying a schema that requires labels.

### 2.1. for_each Determines the Number of Blocks

**for_each** can accept a list, tuple, set, map, or compatible object. Each element produces one block.

Example with a list:

The examples below place the dynamic block inside **aws_security_group**, a resource whose schema supports **ingress** blocks.

~~~hcl
variable "vpc_id" {
  type = string
}

variable "allowed_ports" {
  type    = list(number)
  default = [80, 443, 8080]
}

resource "aws_security_group" "example" {
  name   = "example-sg"
  vpc_id = var.vpc_id

  dynamic "ingress" {
    for_each = var.allowed_ports

    content {
      from_port   = ingress.value
      to_port     = ingress.value
      protocol    = "tcp"
      cidr_blocks = ["10.20.0.0/16"]
    }
  }
}
~~~

With three elements in the list, Terraform generates three **ingress** blocks. Here each element is a number, so **ingress.value** can be used directly.

Example with a map:

~~~hcl
variable "vpc_id" {
  type = string
}

variable "rule_ports" {
  type = map(number)

  default = {
    http  = 80
    https = 443
  }
}

resource "aws_security_group" "example" {
  name   = "example-sg"
  vpc_id = var.vpc_id

  dynamic "ingress" {
    for_each = var.rule_ports

    content {
      description = ingress.key
      from_port   = ingress.value
      to_port     = ingress.value
      protocol    = "tcp"
      cidr_blocks = ["10.20.0.0/16"]
    }
  }
}
~~~

A map lets you use **ingress.key** as the rule name or description, while **ingress.value** holds the port number.

### 2.2. Default Iterator

If **iterator** is not declared, Terraform uses the dynamic block's name as the iterator name. With **dynamic "ingress"**, you can access:

- **ingress.key**: the key or index of the element.
- **ingress.value**: the value of the element.

When the collection is a map, **key** is the map key. When it is a list or tuple, **key** is the index. With a set, **key** and **value** have the same value.

Use an explicit iterator when blocks are complex or when multiple dynamic blocks are nested. This helps clearly distinguish the current element at each level.

### 2.3. Naming the Iterator with iterator

Example renaming the iterator to **rule**:

~~~hcl
dynamic "ingress" {
  for_each = var.ingress_rules
  iterator = rule

  content {
    from_port = rule.value.from_port
    to_port   = rule.value.to_port
    protocol  = rule.value.protocol
  }
}
~~~

The iterator name is valid only within the corresponding dynamic block and its **content** block. Choose names close to the data's meaning such as **rule**, **listener**, **volume**, or **environment_variable**.

### 2.4. content Describes Each Generated Block

The **content** block contains valid arguments and nested blocks for the block type being generated. Its content is evaluated for each element in the collection.

Example:

~~~hcl
dynamic "ingress" {
  for_each = var.ingress_rules
  iterator = rule

  content {
    description = rule.value.description
    from_port   = rule.value.from_port
    to_port     = rule.value.to_port
    protocol    = rule.value.protocol
    cidr_blocks = rule.value.cidr_blocks
  }
}
~~~

If the map has two elements, Terraform evaluates **content** twice, each time with a different **rule.value**. Attributes inside content must still follow the types and rules defined by the provider for the nested block.

Dynamic blocks do not allow inventing an arbitrary schema. If the provider does not support a block or argument declared inside **content**, Terraform will report an error during validate or plan.

## 3. Practical Example: Generating Multiple Ingress Rules

Suppose an application has HTTP, HTTPS, and internal management endpoints. Instead of writing multiple ingress blocks, we define a map containing the configuration for each rule.

### 3.1. Declaring Input Variables

File **variables.tf**:

~~~hcl
variable "vpc_id" {
  description = "VPC ID containing the security group"
  type        = string
}

variable "ingress_rules" {
  description = "Ingress rules keyed by name"
  type = map(object({
    description = string
    from_port   = number
    to_port     = number
    protocol    = string
    cidr_blocks = list(string)
  }))

  default = {
    http = {
      description = "HTTP from application network"
      from_port   = 80
      to_port     = 80
      protocol    = "tcp"
      cidr_blocks = ["10.20.0.0/16"]
    }

    https = {
      description = "HTTPS from application network"
      from_port   = 443
      to_port     = 443
      protocol    = "tcp"
      cidr_blocks = ["10.20.0.0/16"]
    }

    admin = {
      description = "SSH from management subnet"
      from_port   = 22
      to_port     = 22
      protocol    = "tcp"
      cidr_blocks = ["10.30.5.0/24"]
    }
  }
}
~~~

Each map key is the rule's logical name. The corresponding object provides the description, starting port, ending port, protocol, and allowed CIDR ranges.

Using **map(object(...))** allows Terraform to check the input structure. If a rule is missing a required attribute or has an invalid type, an error appears before the provider makes infrastructure changes.

### 3.2. Generating Nested Blocks with dynamic

File **main.tf**:

~~~hcl
resource "aws_security_group" "application" {
  name        = "application-sg"
  description = "Security group for application"
  vpc_id      = var.vpc_id

  dynamic "ingress" {
    for_each = var.ingress_rules
    iterator = rule

    content {
      description = rule.value.description
      from_port   = rule.value.from_port
      to_port     = rule.value.to_port
      protocol    = rule.value.protocol
      cidr_blocks = rule.value.cidr_blocks
    }
  }

  tags = {
    Name      = "application-sg"
    ManagedBy = "terraform"
  }
}
~~~

Terraform generates three ingress blocks corresponding to keys **http**, **https**, and **admin**. These blocks are internal components of **aws_security_group.application**.

The number of rules changes with the input data. Adding a key to **ingress_rules** generates an extra nested block; removing a key removes the corresponding block from the desired configuration and the plan reflects the change to the security group.

This example illustrates declaring inline ingress blocks in an AWS security group. In real projects, choose one consistent security group rule management model according to the documentation of the AWS provider version in use; avoid managing the same rules simultaneously with inline blocks and standalone rule resources.

### 3.3. Passing Data from a tfvars File

A **terraform.tfvars** file can override the default map:

~~~hcl
vpc_id = "vpc-0123456789abcdef0"

ingress_rules = {
  web = {
    description = "HTTP from load balancer subnet"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["10.40.0.0/20"]
  }

  tls = {
    description = "HTTPS from partner network"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["192.0.2.0/24"]
  }
}
~~~

Terraform generates only two nested blocks from this new map. Illustrative data must be replaced with VPC IDs and CIDRs appropriate for the actual deployment environment.

## 4. Filtering Elements Before Generating Blocks

Not every input element needs to generate a nested block. You can add an **if** condition inside a **for** expression to filter the collection before passing it to **for_each**.

Example of an input variable with an **enabled** field:

~~~hcl
variable "ingress_rules" {
  type = map(object({
    enabled     = bool
    description = string
    from_port   = number
    to_port     = number
    protocol    = string
    cidr_blocks = list(string)
  }))

  default = {
    http = {
      enabled     = true
      description = "HTTP"
      from_port   = 80
      to_port     = 80
      protocol    = "tcp"
      cidr_blocks = ["10.20.0.0/16"]
    }

    debug = {
      enabled     = false
      description = "Debug port"
      from_port   = 9000
      to_port     = 9000
      protocol    = "tcp"
      cidr_blocks = ["10.30.0.0/16"]
    }
  }
}
~~~

You can filter enabled rules:

~~~hcl
dynamic "ingress" {
  for_each = {
    for name, rule in var.ingress_rules :
    name => rule
    if rule.enabled
  }

  iterator = rule

  content {
    description = rule.value.description
    from_port   = rule.value.from_port
    to_port     = rule.value.to_port
    protocol    = rule.value.protocol
    cidr_blocks = rule.value.cidr_blocks
  }
}
~~~

The **for** expression creates a new map containing only elements with **enabled = true**. The dynamic block generates nested blocks only for the remaining elements.

This filtering approach is useful when a module supports multiple configurations while an environment enables only a subset. Conditions should be simple and have clear attribute names so reviewers can easily determine which blocks will be created.

## 5. Generating Optional Blocks: Zero or One Block

Some resources have optional nested blocks. You can use a dynamic block with an empty collection or a single-element list to control block generation.

Example where the **health_check** variable may be null or an object:

~~~hcl
variable "health_check" {
  description = "Optional health check configuration"
  type = object({
    path                = string
    healthy_threshold   = number
    unhealthy_threshold = number
    timeout             = number
    interval            = number
  })
  default = null
}
~~~

Using a dynamic block to generate 0 or 1 nested block:

Place this dynamic block inside a resource whose schema defines the **health_check** nested block.

~~~hcl
dynamic "health_check" {
  for_each = var.health_check == null ? [] : [var.health_check]
  iterator = check

  content {
    path                = check.value.path
    healthy_threshold   = check.value.healthy_threshold
    unhealthy_threshold = check.value.unhealthy_threshold
    timeout             = check.value.timeout
    interval            = check.value.interval
  }
}
~~~

If **var.health_check** is **null**, the expression returns an empty list and no block is generated. If an object is present, the expression returns a single-element list and the dynamic block generates one **health_check** block.

This pattern can be applied to optional nested blocks such as health check, encryption, logging, or a group of parameters depending on the provider schema.

Do not pass **null** directly to **for_each**. Normalize it to an empty collection when absent, or use a single-element list when configured.

## 6. Nested Dynamic Blocks

A nested block may contain another repeatable nested block. In that case, you can place a dynamic block inside the **content** of the outer dynamic block.

The general example below illustrates the structure for a provider resource with **listener** blocks containing **target** blocks. Block names and arguments must be adjusted to match the actual resource schema:

~~~hcl
dynamic "listener" {
  for_each = var.listeners
  iterator = listener

  content {
    port     = listener.value.port
    protocol = listener.value.protocol

    dynamic "target" {
      for_each = listener.value.targets
      iterator = target

      content {
        arn    = target.value.arn
        weight = target.value.weight
      }
    }
  }
}
~~~

There are two iterator scopes:

- **listener.value** is the listener object currently being processed.
- **target.value** is the current target belonging to that listener.

The inner iterator does not replace the outer iterator. You can continue accessing **listener.value** inside the inner block to read data from the parent element.

### 6.1. Declaring Nested Data

A variable can describe the corresponding structure:

~~~hcl
variable "listeners" {
  type = map(object({
    port     = number
    protocol = string

    targets = list(object({
      arn    = string
      weight = number
    }))
  }))
}
~~~

Example data:

~~~hcl
listeners = {
  https = {
    port     = 443
    protocol = "HTTPS"

    targets = [
      {
        arn    = "arn:aws:elasticloadbalancing:ap-southeast-1:111122223333:targetgroup/app-a/0123456789abcdef"
        weight = 70
      },
      {
        arn    = "arn:aws:elasticloadbalancing:ap-southeast-1:111122223333:targetgroup/app-b/abcdef0123456789"
        weight = 30
      }
    ]
  }
}
~~~

One listener is generated, containing two targets. Nesting dynamic blocks allows representing multi-level data configurations, but it also makes HCL more complex.

Use nested dynamic blocks only when the provider schema genuinely has the corresponding nested blocks and the number of elements must vary by input. If the structure gets too deep, consider splitting into modules or normalizing input data into smaller, clearly named parts.

## 7. Using labels When a Nested Block Takes Labels

Some nested blocks in HCL use labels in addition to the block name. When the schema requires labels, a dynamic block can set values using the **labels** attribute.

Structure:

~~~hcl
dynamic "BLOCK_TYPE" {
  for_each = var.items
  iterator = item
  labels   = [item.key]

  content {
    # Block arguments
  }
}
~~~

The example above illustrates syntax only. The actual block type must be defined by the provider as a block with the corresponding number of labels. If the schema does not require labels, do not declare **labels**.

The **labels** expression is evaluated per element. You can use the iterator to supply keys or values as labels. Labels must be strings and their count must match the block's schema.

## 8. Differences Between dynamic Blocks and for_each on Resources

Both a dynamic block and **for_each** on a resource iterate over a collection, but they produce different results.

| Criterion | dynamic block | for_each on a resource |
|---|---|---|
| Purpose | Generates nested blocks inside a resource or data block | Creates multiple independent resource instances |
| Terraform address | Does not create separate resource addresses for each nested block | Each instance has its own address containing its key |
| State | Part of the parent resource's state per provider schema | Each resource instance is tracked by its own address |
| Lifecycle | Follows the parent resource lifecycle and provider schema | Each resource instance can be managed by address |
| Repeated data | Sub-block configs such as ingress, setting, action | Objects such as EC2 instances, buckets, subnets |
| Changing one element | Terraform updates the parent resource configuration per schema | Terraform can create, update, or delete the corresponding instance |

Example of **for_each** on a resource:

~~~hcl
resource "aws_s3_bucket" "logs" {
  for_each = var.log_buckets

  bucket = each.value.bucket_name

  tags = {
    Name = each.key
  }
}
~~~

Each bucket has its own address such as **aws_s3_bucket.logs["application"]**. These are independent resources.

By contrast, a dynamic block:

~~~hcl
resource "aws_security_group" "application" {
  name   = "application-sg"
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

The ingress rules do not have independent resource addresses. They are nested blocks of **aws_security_group.application**.

Choose a dynamic block when the provider defines a repeatable nested block. Choose **for_each** on a resource when each element is an infrastructure object that needs independent management.

## 9. Limitations of Dynamic Blocks

Dynamic blocks are useful, but they cannot replace every HCL construct.

### 9.1. Generates Only Provider-Supported Nested Blocks

A dynamic block must have a name matching a nested block in the schema of the resource, data source, or provider block. You cannot use a dynamic block to generate an arbitrary argument.

If the provider defines **ingress** as a nested block, you can generate **dynamic "ingress"**. If the provider defines **tags** simply as a map argument, assign the map directly:

~~~hcl
tags = {
  Environment = var.environment
  ManagedBy   = "terraform"
}
~~~

Do not use a dynamic block to create map keys inside **tags**.

### 9.2. Cannot Generate Meta-Arguments Such as lifecycle or depends_on

Terraform must process certain meta-arguments before expanding dynamic blocks. Therefore, dynamic blocks cannot be used to generate constructs such as **lifecycle**, **provisioner**, or **depends_on**.

For example, you cannot create per-element lifecycle blocks by writing:

~~~hcl
dynamic "lifecycle" {
  for_each = var.lifecycle_rules

  content {
    prevent_destroy = lifecycle.value.prevent_destroy
  }
}
~~~

This construct is invalid because **lifecycle** is a meta-argument handled specially by Terraform, not an ordinary nested block that a dynamic block can generate.

### 9.3. Does Not Create Separate Resource Addresses

A generated block cannot be managed with commands like **terraform state show** using an independent per-element address. If you need to import, move, replace, or apply an independent lifecycle per element, consider converting them into standalone resources if the provider supports it.

### 9.4. Collections Need an Appropriate Structure

Input data should have clear types matching the schema. If an element is missing a required attribute or passes the wrong type, Terraform will report an error when evaluating the configuration or when the provider validates the block.

Use **map(object(...))** or **list(object(...))** instead of loosely structured data. Concrete types catch errors early and make module interfaces easier to use.

### 9.5. Keep Collections Determinable During Plan

The number and structure of blocks must be sufficiently determined for Terraform to build a plan. If the collection depends on data only known after apply, Terraform may be unable to expand the structure as desired or may have to defer related operations.

Prefer deriving the element set from input variables, local values, or data already available at plan time. Individual attribute values inside the block can still depend on other resources, but the set of blocks and labels should be clear so Terraform can plan.

## 10. Element Order and Configuration Stability

A dynamic block iterates over a collection to generate blocks. How the collection is defined affects ordering:

- Lists and tuples have element order.
- Maps have keys, and Terraform uses deterministic key ordering when iterating.
- Sets do not guarantee business order; do not rely on element position in a set.

If nested block order matters to the provider, use a list to represent that order. If elements are identified by name and order does not matter, a map is usually easier to read.

Do not use a list index as a durable identifier if elements may be added or removed in the middle. While dynamic blocks do not create separate resource addresses, changing the list can still cause the provider to update the parent resource's configuration.

## 11. Validating Data Before Generating Blocks

Validate inputs before passing them into a dynamic block. For example, check that ports fall within a valid range:

~~~hcl
variable "ingress_rules" {
  type = map(object({
    from_port   = number
    to_port     = number
    protocol    = string
    cidr_blocks = list(string)
  }))

  validation {
    condition = alltrue([
      for rule in values(var.ingress_rules) :
      rule.from_port >= 0 &&
      rule.from_port <= 65535 &&
      rule.to_port >= rule.from_port &&
      rule.to_port <= 65535
    ])

    error_message = "Each ingress rule must have ports from 0 to 65535 and to_port not less than from_port."
  }
}
~~~

Validation checks rules that can be verified from input data. Providers and platforms may still enforce additional constraints of their own, such as allowed protocols or CIDRs.

You can validate protocol strings and empty maps with separate validation rules:

~~~hcl
variable "ingress_rules" {
  type = map(object({
    from_port   = number
    to_port     = number
    protocol    = string
    cidr_blocks = list(string)
  }))

  validation {
    condition = alltrue([
      for rule in values(var.ingress_rules) :
      contains(["tcp", "udp", "icmp"], rule.protocol)
    ])

    error_message = "protocol must be tcp, udp, or icmp in this module."
  }
}
~~~

The list of valid protocols depends on the configuration goal and provider. Choose the allowed value set according to actual requirements rather than copying one generic list across all environments.

## 12. Common Errors When Using Dynamic Blocks

### Using the Wrong Nested Block Name

The name after **dynamic** must match the provider schema. If the resource does not support an **ingress** block, Terraform cannot generate that block even if the HCL syntax is valid.

### Referencing the Wrong Iterator

If you declare **iterator = rule** but use **ingress.value** inside content, the expression does not point to the defined iterator. Use one consistent name throughout content.

### Overlooking the Difference Between key and value

With a map, **key** is the map key and **value** is the object or value. With a list, **key** is the index. Identify the exact input structure before using the iterator.

### Passing null to for_each

A null collection is not an empty block set. Use a conditional expression to turn null into **[]** or an empty map before iterating.

### Using Dynamic Blocks to Create Independent Resources

Dynamic blocks only generate nested blocks. If each element needs its own address, lifecycle, or import, use a resource block with **for_each**.

### Generating Too Many Unnecessary Blocks

A dynamic block with deeply nested conditions can be hard to read. Extract data into local values or child modules, give fields clear names, and keep filtering logic simple.

### Ignoring Provider Schema and Version

Nested blocks can change across provider versions. Always check the documentation for the exact version locked in **.terraform.lock.hcl** and run **terraform validate**.

### Using Dynamic Blocks for Collection Arguments

If the schema expects a list, set, or map argument, assign the collection directly. Dynamic blocks are strictly for nested blocks, not a replacement syntax for every repetitive construct.

## 13. Workflow for Implementing Dynamic Blocks

When converting manually repeated configuration into a dynamic block, follow this sequence:

1. Identify the nested block in the resource or data source schema.
2. Identify which parts of the data vary across blocks.
3. Design the input variable as a list, map, or object with a concrete type.
4. Choose a clearly named iterator.
5. Write a **content** block representing one valid nested block.
6. Use a filter expression or empty collection if optional blocks are needed.
7. Check nested blocks and labels if required by the schema.
8. Run **terraform fmt** and **terraform validate**.
9. Run **terraform plan** to verify the block count and values received by the provider.
10. Review changes on the parent resource before applying.

During review, test empty collections, single-element collections, and multi-element collections. This helps catch errors when the module is used across different environments.

## 14. Takeaways

A dynamic block generates nested blocks from a collection. **for_each** determines the number of elements, **iterator** represents the current element, and **content** describes each generated block. You can use **labels** when the schema requires them, filter elements with a **for** expression, generate optional blocks from an empty or single-element list, and nest dynamic blocks when a provider has multi-level nested schemas.

A dynamic block differs from **for_each** on a resource: it does not create separate resource addresses and does not provide independent lifecycles per block. Use it only for provider-supported nested blocks; for independent infrastructure objects, declare separate resources. Clear input data types, readable iterators, and carefully reviewed plans keep dynamic configurations maintainable.
