# Distinguishing dynamic Blocks from Resources or Modules Using for_each

Terraform has two common ways to repeat configuration: a `dynamic` block creates multiple nested blocks inside a resource or data source, while the `for_each` meta-argument creates multiple independent instances of a resource or module. Both mechanisms accept iterable data, but they produce different structures in configuration, the dependency graph, state addresses, and how results are referenced.

When designing infrastructure with Terraform and HCL, choose the mechanism based on the object you want to replicate. If a provider expects a single resource containing multiple sub-blocks such as `ingress`, `rule`, or `setting`, a `dynamic` block can generate those blocks from a collection. If each element needs its own Terraform lifecycle and address, use `for_each` on a resource or module.

## 1. Two Mechanisms Solving Two Different Levels of Iteration

A `dynamic` block repeats the contents of a provider-supported nested block. It does not create a new Terraform resource and does not have an independent instance address in state. The generated blocks become part of the configuration of the containing resource or data source.

By contrast, `for_each` placed on a resource or module creates a separate instance for each element in a map or string set. Each instance has a stable identifying key and is managed and referenced separately in state.

| Criterion | `dynamic` block | `for_each` on resource/module |
|---|---|---|
| Iterated target | Nested block in provider schema | Resource or module instance |
| Result | Multiple sub-blocks inside the same parent object | Multiple independent Terraform instances |
| Separate state address per element | No | Yes, keyed by `for_each` |
| Input data | Collection or iterable structure | Map or `set(string)` |
| How elements are accessed | Iterator, defaulting to the dynamic block's label | `each.key` and `each.value` |
| Suitable when | One resource needs multiple sub-configurations | Each element needs its own lifecycle |

Do not choose `dynamic` just to reduce HCL line count. First determine whether the provider defines a nested block or a separate resource type, then decide whether elements should be managed independently or only as configuration inside a parent resource.

## 2. Syntax and Behavior of a dynamic Block

A `dynamic` block has the following main parts:

```hcl
dynamic "ingress" {
  for_each = var.ingress_rules
  iterator = rule

  content {
    from_port   = rule.value.from_port
    to_port     = rule.value.to_port
    protocol    = rule.value.protocol
    cidr_blocks = rule.value.cidr_blocks
  }
}
```

- `"ingress"` is the nested block type allowed by the provider inside the parent resource.
- `for_each` supplies the collection used to generate repeated blocks.
- `iterator` names the iterator variable; if omitted, Terraform uses the label name `ingress`.
- `content` describes the body of each generated block.
- `labels` can be used when the nested block requires one or more labels in addition to the block name.

Each iteration produces one `ingress` nested block. The iterator has two attributes: `key` is the key or element position depending on collection type, and `value` is the element value. Using a dedicated iterator name such as `rule` keeps expressions readable when a configuration has multiple nested dynamic blocks.

A `dynamic` block can only generate nested block types supported by the resource or data source schema. It cannot generate arbitrary arguments or Terraform meta-arguments such as `lifecycle`, `provisioner`, or `depends_on`.

## 3. Example: Generating Multiple Ingress Rules in a Security Group

Suppose a security group needs to allow access from multiple network ranges. Instead of writing repeated `ingress` blocks, you can pass a list of rules via an input variable.

Declare input variables for the VPC and list of rules:

```hcl
variable "vpc_id" {
  type        = string
  description = "VPC ID containing the security group"
}

variable "ingress_rules" {
  description = "Inbound rules for the application"
  type = list(object({
    from_port   = number
    to_port     = number
    protocol    = string
    cidr_blocks = list(string)
  }))
  default = [
    {
      from_port   = 443
      to_port     = 443
      protocol    = "tcp"
      cidr_blocks = ["10.20.0.0/16"]
    },
    {
      from_port   = 8443
      to_port     = 8443
      protocol    = "tcp"
      cidr_blocks = ["192.0.2.0/24"]
    }
  ]
}
```

Resource using a dynamic block:

```hcl
resource "aws_security_group" "app" {
  name        = "application-sg"
  description = "Inbound access for application"
  vpc_id      = var.vpc_id

  dynamic "ingress" {
    for_each = var.ingress_rules
    iterator = rule

    content {
      from_port   = rule.value.from_port
      to_port     = rule.value.to_port
      protocol    = rule.value.protocol
      cidr_blocks = rule.value.cidr_blocks
      description = "Managed by Terraform"
    }
  }
}
```

With two elements in `var.ingress_rules`, Terraform generates two `ingress` nested blocks inside the same `aws_security_group.app` resource. State still manages a single security group under one resource address; individual ingress blocks do not become separate Terraform resources.

This example illustrates AWS provider nested block syntax. In real projects, check the provider version and choose one consistent way to manage security group rules; do not mix inline nested rules with standalone rule resources if the provider warns that they can overwrite or conflict over the same configuration.

## 4. Using labels and iterator in a dynamic Block

Some nested blocks require labels. The `labels` attribute of a dynamic block supplies a list of labels for each generated block. Illustrative example with a block that takes one label:

```hcl
dynamic "setting" {
  for_each = var.settings
  iterator = item
  labels   = [item.key]

  content {
    value = item.value
  }
}
```

The snippet above is valid only if the parent resource's schema defines a `setting` nested block with exactly one label and a `value` argument. The number of labels in the list must match the schema requirement. `labels` is not a way to name a Terraform instance; it only supplies labels for the generated nested block.

If `iterator` is not specified, the default iterator name matches the dynamic block label. When multiple repeated blocks sit within the same configuration, setting an explicit iterator avoids confusion:

```hcl
dynamic "origin" {
  for_each = var.origins
  iterator = origin_item

  content {
    domain_name = origin_item.value.domain_name
  }
}
```

## 5. `for_each` on a Resource Creates Independent Instances

When each element represents a resource with its own lifecycle, use `for_each` directly on the resource. For example, creating multiple buckets from a map:

```hcl
variable "buckets" {
  type = map(object({
    tags = map(string)
  }))
}

variable "project_name" {
  type        = string
  description = "Unique prefix for bucket names"
}

resource "aws_s3_bucket" "assets" {
  for_each = var.buckets

  bucket = "${var.project_name}-${each.key}"
  tags   = each.value.tags
}
```

Each key in `var.buckets` creates an independent instance, for example:

```hcl
buckets = {
  logs = {
    tags = {
      Purpose = "logs"
    }
  }
  artifacts = {
    tags = {
      Purpose = "build-artifacts"
    }
  }
}
```

The corresponding Terraform addresses are `aws_s3_bucket.assets["logs"]` and `aws_s3_bucket.assets["artifacts"]`. You can reference a specific instance by key or iterate over the entire instance map to build outputs.

Each key creates a bucket with its own set of tags. If you need to manage versioning or other auxiliary configurations, you can create corresponding resources using the same map keys to maintain a one-to-one relationship across instances.

## 6. `for_each` on a Module

The `for_each` meta-argument can also be placed on a `module` block. Terraform creates one module instance per element of a map or `set(string)`. This works well when each environment, region, or application group needs the same module structure with different inputs.

```hcl
variable "networks" {
  type = map(object({
    cidr_block = string
    region     = string
  }))
}

module "network" {
  for_each = var.networks
  source   = "./modules/network"

  name       = each.key
  cidr_block = each.value.cidr_block
  region     = each.value.region
}
```

If `var.networks` has keys `development` and `production`, Terraform creates two module instances at `module.network["development"]` and `module.network["production"]`. You can access the output of a specific instance using:

```hcl
output "production_vpc_id" {
  value = module.network["production"].vpc_id
}
```

A module instance is not a nested block inside another resource. It is part of the module tree structure, and resources inside each instance are managed under addresses containing the corresponding key.

## 7. Collection Types and for_each Keys

For resources and modules, `for_each` accepts a map or `set(string)`. A map is suitable when each instance has multiple attributes; `set(string)` is suitable when the element value itself is the instance identifier.

Example using a set of strings:

```hcl
variable "bucket_names" {
  type    = set(string)
  default = ["logs", "artifacts", "backups"]
}

resource "aws_s3_bucket" "named" {
  for_each = var.bucket_names
  bucket   = "${var.project_name}-${each.key}"
}
```

With `set(string)`, `each.key` and `each.value` are both the current element's string. With a map, `each.key` is the key and `each.value` is the mapped value.

Map keys become part of the Terraform address and instance identity. Therefore, choose stable keys with business meaning such as `logs`, `monitoring`, or `production`, rather than using positions or values that change frequently. When a key changes, Terraform treats it as a different instance; if the address change is not handled, the plan may propose deleting the old instance and creating a new one.

You cannot use `list(object)` directly as `for_each` on a resource or module. You can convert it into a map with stable keys:

```hcl
variable "network_list" {
  type = list(object({
    name       = string
    cidr_block = string
  }))
}

locals {
  networks_by_name = {
    for network in var.network_list : network.name => network
  }
}

module "network" {
  for_each = local.networks_by_name
  source   = "./modules/network"

  name       = each.key
  cidr_block = each.value.cidr_block
}
```

Ensure `network.name` values are unique; if two elements produce the same key, the map expression will report a duplicate key error unless explicit grouping is handled.

## 8. Differences in Addresses and State

The most important difference between the two mechanisms appears in Terraform addresses:

| Configuration | Address or Reference Form |
|---|---|
| Resource with dynamic nested blocks | `aws_security_group.app` |
| Resource using `for_each` | `aws_s3_bucket.assets["logs"]` |
| Module using `for_each` | `module.network["production"]` |

With a dynamic block, elements are treated as part of the parent resource's configuration. The provider processes all nested blocks when creating, reading, or updating the object. Terraform does not provide an independent resource address for each dynamic element.

With `for_each`, each key creates a separate instance in state. You can plan, update, or delete an individual instance by address. This is advantageous when objects have different lifecycles, ownership, or operational requirements.

Because `for_each` keys are part of identity, key changes must be considered carefully. If you only rename a key while wanting Terraform to keep the existing object, you may need a `moved` block or an appropriate `terraform state mv` workflow to move the address. Always review the plan before applying address changes.

## 9. Plan-Time Known Values and Limits of for_each

For resources and modules, `for_each` keys must be determinable before Terraform performs remote operations. Terraform needs to know instance addresses to build a plan. Therefore, an ID granted by a provider only after apply cannot serve as a `for_each` key within the same plan.

Inappropriate example:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.30.0.0/16"
}

resource "aws_subnet" "private" {
  for_each = toset([aws_vpc.main.id])

  vpc_id     = each.key
  cidr_block = "10.30.1.0/24"
}
```

If the new VPC has not yet been created, `aws_vpc.main.id` is unknown at plan time. Terraform cannot determine the subnet instance address and reports an error because the `for_each` key is unknown.

Use static or pre-known keys, while unknown values can be placed inside map values:

```hcl
locals {
  subnet_specs = {
    private_a = {
      vpc_id     = aws_vpc.main.id
      cidr_block = "10.30.1.0/24"
    }
    private_b = {
      vpc_id     = aws_vpc.main.id
      cidr_block = "10.30.2.0/24"
    }
  }
}

resource "aws_subnet" "private" {
  for_each = local.subnet_specs

  vpc_id     = each.value.vpc_id
  cidr_block = each.value.cidr_block
}
```

In this example, the keys `private_a` and `private_b` are known beforehand. `vpc_id` can remain unknown in the plan because it is only a value passed into the resource, not what determines the instance address.

In addition, the `for_each` expression must not be marked `sensitive`, because Terraform must display keys in addresses and plan output. Do not use secrets as keys; if input data contains secrets, separate the non-sensitive key set from the sensitive values and look up secrets only inside the configuration that needs them. Also do not use ephemeral collections as the source of long-lived instance identities. Keep identities stable and known before apply.

## 10. When Should You Choose a dynamic Block?

Use a dynamic block when a provider expects multiple nested blocks of the same kind inside one resource or data source and the number of blocks depends on input data.

Suitable cases:

- Multiple ingress or egress rules defined by the provider inside one resource.
- Multiple listener, route, condition, or setting configurations that are nested blocks of a parent resource.
- A module that accepts a collection to generate repeated sub-configurations.

Do not use a dynamic block if each element is actually an independent resource for which the provider already supplies a separate resource type. In that case, resource-level `for_each` usually gives each element clearer independent state addresses, lifecycles, and plans.

If the number of nested blocks is small and fixed, writing explicit blocks may be easier to read than a dynamic block. Dynamic blocks are useful when collections vary in length or configurations are reused across multiple environments.

## 11. When Should You Choose for_each on a Resource or Module?

Use `for_each` when each element needs to be tracked by Terraform as a separate instance. Examples:

- Creating one bucket per storage purpose.
- Creating multiple VPCs, subnets, or security groups from a configuration map.
- Calling the same module for multiple environments or service groups.
- Managing multiple accounts or projects with distinct configurations.

`for_each` is especially useful when a map has stable business keys. When adding or removing a key, Terraform can identify which instance is added or removed without changing the addresses of remaining elements.

If you only need a count of identical instances and do not need meaningful per-instance keys, `count` may be a simpler choice. However, `count` identifies instances by index; removing an element from the middle of a list can shift indices for subsequent elements. For collections of objects with distinct identities, `for_each` is usually easier to control.

## 12. Cannot Use dynamic Blocks to Generate Resources or Meta-Arguments

A common design mistake is trying to generate resources with a dynamic block:

```hcl
# Invalid: dynamic blocks do not generate Terraform resources.
dynamic "resource" {
  for_each = var.instances
  content {
    # Resource bodies cannot be generated this way.
  }
}
```

Terraform only allows dynamic blocks to generate nested blocks supported by the parent block's schema. To create multiple resources, place `for_each` directly on the resource:

```hcl
variable "instances" {
  type = map(object({
    ami_id        = string
    instance_type = string
    tags          = map(string)
  }))
}

resource "aws_instance" "app" {
  for_each = var.instances

  ami           = each.value.ami_id
  instance_type = each.value.instance_type
  tags          = each.value.tags
}
```

Similarly, dynamic blocks cannot generate `lifecycle`, `provisioner`, `depends_on`, or `provider` meta-arguments. Terraform needs to process these meta-arguments during graph construction, before dynamic block contents can be evaluated. If you need per-instance lifecycle or dependency control, use separate resource/module instances with `for_each` and appropriate static meta-argument configuration.

## 13. Common Errors and Troubleshooting

| Error or Situation | Common Cause | Resolution |
|---|---|---|
| `Unsupported block type` | Dynamic block generates a nested block type not in the resource schema | Verify the exact block name and provider documentation |
| `Unsupported argument` inside content | Assigning an argument that does not exist in the nested block | Check the schema and fix the argument name or structure |
| Resource/module `for_each` rejects list | Passing a list or object instead of a map/`set(string)` | Convert to a map with stable keys or `set(string)` |
| Invalid for_each argument | Keys or identifying elements are unknown during plan | Use static pre-known keys and keep unknown values in map values |
| Duplicate object key | Multiple elements map to the same key | Ensure unique keys or handle grouping intentionally |
| Multiple instances destroyed/created after key rename | Keys are part of the state address | Review new addresses and use `moved` blocks or state moves when appropriate |
| Hard-to-read dynamic block | Nested loop logic or colliding iterator names | Use clearly named iterators, build normalized locals, and keep content concise |
| Wanting per-element lifecycle on dynamic elements | Dynamic blocks do not create resource instances or generate meta-arguments | Switch to resource/module `for_each` or design a separate module |

## 14. Selection and Verification Workflow

When you need to repeat configuration, follow this sequence:

1. Check provider documentation to determine whether the repeated item is a nested block or a separate resource type.
2. If it is a nested block inside the same resource, consider a dynamic block; specify `iterator`, `content`, and `labels` if required by the schema.
3. If each element needs an independent lifecycle, use `for_each` on a resource or module.
4. With `for_each`, choose a map or `set(string)`, design stable keys, and ensure keys are known at plan time.
5. Verify that `sensitive`, unknown, or ephemeral values are not used as identifying keys.
6. Run `terraform fmt` and `terraform validate` to check HCL.
7. Run `terraform plan`, inspect instance addresses, nested blocks, and create/delete/update actions.
8. If keys change, carefully review state address changes before applying.

Both dynamic blocks and `for_each` reduce repetition in HCL, but they affect Terraform differently. Dynamic blocks generate nested configuration inside a parent resource; `for_each` generates resource or module instances with separate addresses and lifecycles. Choosing the right iteration level keeps state clear, plans predictable, and component changes well controlled.
