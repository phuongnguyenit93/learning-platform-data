# Designing Clear Data Flows Instead of Unnecessary Forced Dependencies

Terraform builds its dependency graph from references among resources, data sources, modules, and expressions in the configuration. This graph determines the order in which Terraform reads data, creates, updates, or destroys resources. When one resource directly uses an output of another resource, Terraform can infer the dependency relationship from that data flow. Conversely, `depends_on` creates an explicit ordering relationship even when no value is passed from one object to the other.

In maintainable Terraform modules, describe the data needed right where it is used: an application module receives a VPC ID and subnet IDs from a network module; a virtual machine resource references a subnet; an output aggregates values from created resources. These references both pass data and tell Terraform the required order. `depends_on` is still needed in cases where a real dependency exists that cannot be represented with data, such as waiting for a policy attachment to complete before a virtual machine boots. Using both mechanisms appropriately keeps the dependency graph accurate, reduces unnecessary unknown values, and makes plans easier to read.

After this lesson, learners can:

- Explain how Terraform infers the dependency graph from data references.
- Distinguish implicit dependencies via expressions from explicit dependencies using `depends_on`.
- Design module inputs and outputs to express the required data flow.
- Recognize redundant `depends_on` declarations and their impact on data sources, unknown values, and plans.
- Identify cases requiring explicit dependencies due to hidden operational ordering.
- Detect dependency cycles and inspect the graph with `terraform graph`.

## 1. What Does the Dependency Graph Describe?

The dependency graph is a directed graph Terraform uses to represent relationships among operations in a configuration. A node can represent a resource, data source, module, provider configuration, or internal operation. A directed edge indicates that one operation must wait for information or results from another operation.

For example, a subnet needs a VPC ID:

```hcl
resource "aws_vpc" "application" {
  cidr_block = "10.70.0.0/16"
}

resource "aws_subnet" "private" {
  vpc_id     = aws_vpc.application.id
  cidr_block = "10.70.1.0/24"
}
```

The expression `aws_vpc.application.id` creates a dependency relationship. Terraform understands that it must have the VPC ID before sending the request to create the subnet. There is no need to write `depends_on` just to restate this relationship.

```mermaid
flowchart LR
    VPC[aws_vpc.application]
    SUBNET[aws_subnet.private]
    VPC -->|id passed to vpc_id| SUBNET
```

Terraform does not execute resources in the order they appear in a file. Placing `aws_subnet` before or after `aws_vpc` in code does not dictate execution order. Order is determined from the dependency graph and Terraform's parallelism limits.

### Dependency Does Not Mean Every Operation Must Run Sequentially

If two resources have no dependency relationship, Terraform can process them in parallel within configuration limits. For example, two independent buckets can be created concurrently. If one resource needs an attribute supplied by another resource, Terraform must wait for that piece of data to become ready.

The graph therefore both enforces mandatory ordering and lets Terraform leverage parallelism. Adding unnecessary edges can reduce parallel execution and force downstream operations to wait longer.

## 2. Implicit Dependencies Are Inferred from Data Flow

An implicit dependency forms when an expression references an attribute of a resource, data source, module, or a value computed from them. Terraform analyzes references to know where data comes from and which operations must finish first.

Example of a resource referencing a VPC:

```hcl
resource "aws_vpc" "application" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "private" {
  vpc_id     = aws_vpc.application.id
  cidr_block = var.private_subnet_cidr
}
```

Example of a data source receiving an ID from a resource:

```hcl
data "aws_subnets" "application" {
  filter {
    name   = "vpc-id"
    values = [aws_vpc.application.id]
  }
}
```

If the VPC is being newly created in the plan, the ID is unknown and the data source must wait until the ID has a value. If the VPC already exists in state and the ID is known, Terraform can read the data source during plan. In both cases, the dependency relationship is expressed directly through data.

References can pass through intermediate expressions while preserving dependencies:

```hcl
locals {
  application_vpc_id = aws_vpc.application.id
}

resource "aws_subnet" "private" {
  vpc_id     = local.application_vpc_id
  cidr_block = var.private_subnet_cidr
}
```

The local merely names the value and makes the expression easier to read. It does not erase the dependency relationship with `aws_vpc.application`.

### Module Outputs Also Propagate Dependencies

When a module outputs a resource attribute and another module uses that output as an input, Terraform can connect the dependency across module boundaries.

**modules/network/outputs.tf**

```hcl
output "vpc_id" {
  description = "ID of the VPC created by the module"
  value       = aws_vpc.application.id
}

output "private_subnet_ids" {
  description = "Private subnet IDs keyed by stable keys"
  value = {
    for key, subnet in aws_subnet.private : key => subnet.id
  }
}
```

**root/main.tf**

```hcl
module "network" {
  source = "./modules/network"

  vpc_cidr        = var.vpc_cidr
  private_subnets = var.private_subnets
}

module "application" {
  source = "./modules/application"

  vpc_id     = module.network.vpc_id
  subnet_ids = module.network.private_subnet_ids
}
```

The `application` module receives values supplied by the `network` module. Terraform infers that operations needing those values must wait for the network module to finish creating the relevant resources. This is a clear, meaningful data flow: the application needs the VPC ID and subnet IDs to configure its resources.

## 3. Explicit Dependencies with `depends_on`

`depends_on` declares that a resource or module must wait for another resource or module to complete its relevant operations before Terraform continues. This mechanism is used when an ordering relationship is real yet cannot be expressed through a direct data reference.

For example:

```hcl
data "aws_iam_policy_document" "assume_role" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "application" {
  name               = "application-role"
  assume_role_policy = data.aws_iam_policy_document.assume_role.json
}

resource "aws_iam_role_policy_attachment" "read_config" {
  role       = aws_iam_role.application.name
  policy_arn = var.read_config_policy_arn
}

resource "aws_iam_instance_profile" "application" {
  name = "application-profile"
  role = aws_iam_role.application.name
}

resource "aws_instance" "application" {
  ami                  = var.ami_id
  instance_type        = "t3.small"
  iam_instance_profile = aws_iam_instance_profile.application.name

  depends_on = [aws_iam_role_policy_attachment.read_config]
}
```

The instance references the instance profile, and the instance profile references the IAM role. However, those references do not by themselves express that the specific policy `read_config` must be attached before the instance starts. If the application needs configuration-reading permissions right during bootstrap, creating the instance before the policy attachment completes can cause bootstrap to fail. `depends_on` expresses that hidden business requirement.

### Scope of `depends_on`

`depends_on` can be used in resource and module blocks. Its value is a list of static references to resources or modules to wait on. Do not use it to pass values; if a downstream object needs an ID, ARN, name, or configuration from an upstream object, pass the value with an expression.

Example of a module-level dependency:

```hcl
module "application" {
  source = "./modules/application"

  vpc_id     = module.network.vpc_id
  subnet_ids = module.network.private_subnet_ids

  depends_on = [module.identity_baseline]
}
```

In this example, the inputs already create a dependency on `module.network`. `depends_on` adds a wait relationship on `module.identity_baseline` because the application module needs the identity baseline established first, even though it receives no direct output from that module. Keep this dependency only if the operational requirement genuinely exists.

### Outputs Can Carry Hidden Dependencies

An output may need to wait for multiple internal operations in a module to complete before being considered ready for the calling module. For example, an identity module outputs a role ARN, yet the application must only start after the policy attachment completes:

```hcl
output "role_name" {
  value = aws_iam_role.application.name

  depends_on = [aws_iam_role_policy_attachment.read_config]
}
```

The output value is still the role name, but the output's dependency requires Terraform to wait for the policy attachment. When the root module passes `module.identity.role_name` into the application module, this wait relationship propagates with the output. This approach fits when readiness is part of the module contract; document the meaning clearly so module users understand why the output waits.

## 4. Designing Clear Data Flows Through Modules

Modules should accept the values they need via input variables and expose the values other modules need via outputs. This design creates a clear interface and gives Terraform the information required to infer dependencies.

### Network Module Example

**modules/network/variables.tf**

```hcl
variable "vpc_cidr" {
  type = string
}

variable "private_subnets" {
  type = map(object({
    cidr = string
    az   = string
  }))
}
```

**modules/network/main.tf**

```hcl
resource "aws_vpc" "application" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id            = aws_vpc.application.id
  cidr_block        = each.value.cidr
  availability_zone = each.value.az
}
```

**modules/network/outputs.tf**

```hcl
output "vpc_id" {
  value = aws_vpc.application.id
}

output "private_subnet_ids" {
  value = {
    for key, subnet in aws_subnet.private : key => subnet.id
  }
}
```

### Application Module Example

**modules/application/variables.tf**

```hcl
variable "vpc_id" {
  type = string
}

variable "subnet_ids" {
  type = map(string)
}

variable "ami_id" {
  type = string
}

variable "role_name" {
  type = string
}
```

**modules/application/main.tf**

```hcl
resource "aws_security_group" "application" {
  name   = "application-sg"
  vpc_id = var.vpc_id
}

resource "aws_iam_instance_profile" "application" {
  name = "application-profile"
  role = var.role_name
}

resource "aws_instance" "application" {
  for_each = var.subnet_ids

  ami                    = var.ami_id
  instance_type          = "t3.small"
  subnet_id              = each.value
  vpc_security_group_ids = [aws_security_group.application.id]
  iam_instance_profile   = aws_iam_instance_profile.application.name
}
```

**root/main.tf**

```hcl
module "network" {
  source = "./modules/network"

  vpc_cidr = "10.80.0.0/16"

  private_subnets = {
    app_a = {
      cidr = "10.80.1.0/24"
      az   = "ap-southeast-1a"
    }
    app_b = {
      cidr = "10.80.2.0/24"
      az   = "ap-southeast-1b"
    }
  }
}

module "application" {
  source = "./modules/application"

  vpc_id     = module.network.vpc_id
  subnet_ids = module.network.private_subnet_ids
  ami_id     = var.application_ami_id
  role_name  = var.application_role_name
}
```

The application module receives the VPC ID, subnet IDs, AMI ID, and IAM role name via inputs. Resources in the application module use these values to create the security group, instance profile, and instances. Terraform can infer the necessary dependencies without adding `depends_on = [module.network]`.

### Choosing a Just-Right Module Interface

Module inputs should reflect the exact interface needed. If the application module only needs subnet IDs, pass a map of IDs rather than passing a large object containing CIDRs, tags, display names, and unused fields. Small interfaces make dependencies and data contracts easier to understand.

Conversely, do not split one structure into too many scattered inputs if the fields always belong together and make sense as a single object. Choose appropriate data types to express relationships between values.

## 5. Why Does Redundant `depends_on` Make Plans Less Clear?

Suppose the application module already receives the VPC ID and subnet IDs from the network module:

```hcl
module "application" {
  source = "./modules/application"

  vpc_id     = module.network.vpc_id
  subnet_ids = module.network.private_subnet_ids

  depends_on = [module.network]
}
```

Here `depends_on` duplicates the dependency already created by the two input references. Terraform already knows the application module needs outputs from the network module. The added edge supplies no additional data information.

When a module has many resources, data sources, or read operations, an explicit dependency at module scope can force Terraform to be more conservative when deciding read timing. Some data sources inside the module may be deferred to apply even though their own arguments are already known, because the module-level dependency requires waiting on operations in the upstream module.

Possible consequences:

- Data sources are marked as to be read during apply instead of during plan.
- Data source values become unknown in the plan.
- Downstream resources receive additional unknown attributes.
- `count` or `for_each` keys depending on deferred data may become undeterminable.
- Reviewers see fewer concrete values in the plan and find changes harder to evaluate.

If there is no additional ordering relationship, remove the redundant `depends_on` and keep the inputs/outputs expressing the data flow.

### Do Not Use `depends_on` as a Substitute for Outputs

Suboptimal example:

```hcl
module "network" {
  source = "./modules/network"
}

module "application" {
  source = "./modules/application"

  depends_on = [module.network]
}
```

The application module is told to wait for the network module, yet the configuration does not express which values the application module needs from network. If the application module needs the VPC ID and subnet IDs, export and pass them:

```hcl
module "application" {
  source = "./modules/application"

  vpc_id     = module.network.vpc_id
  subnet_ids = module.network.private_subnet_ids
}
```

If you genuinely only need to wait for a hidden action, such as an IAM baseline configuration completing, use `depends_on` for the corresponding module and clearly document the reason in a comment or design doc.

## 6. Using Locals to Organize Data While Preserving Dependencies

`locals` help name expressions, normalize data, and avoid repeating computations. If a local references a resource or module output, the dependency is carried along with that expression.

```hcl
locals {
  application_network = {
    vpc_id     = module.network.vpc_id
    subnet_ids = module.network.private_subnet_ids
  }

  common_tags = merge(var.default_tags, {
    Environment = var.environment
    ManagedBy   = "Terraform"
  })
}

module "application" {
  source = "./modules/application"

  vpc_id     = local.application_network.vpc_id
  subnet_ids = local.application_network.subnet_ids
  tags       = local.common_tags
}
```

The local `application_network` does not break the relationship to the network module. It simply groups related values into an object to make the configuration more readable.

### Avoid Locals Creating Reference Cycles

Locals must be computed from input values or other values without forming a loop. The following example creates a logical cycle:

```hcl
locals {
  first_name  = local.second_name
  second_name = local.first_name
}
```

Terraform cannot determine the value of either local because each needs the other. Similarly, resource A cannot need an output of resource B while resource B needs an output of resource A. Split the configuration into independent input values or adjust module boundaries to eliminate reference cycles.

## 7. Dependencies in `for_each` and `count`

`for_each` and `count` determine how many instances Terraform manages. Keys for `for_each` and counts for `count` must be known during plan so Terraform can determine instance addresses. Therefore, designing data flow for these meta-arguments requires special care.

### Use Known Input Keys

```hcl
variable "subnets" {
  type = map(object({
    cidr = string
    az   = string
  }))
}

resource "aws_subnet" "private" {
  for_each = var.subnets

  vpc_id            = aws_vpc.application.id
  cidr_block        = each.value.cidr
  availability_zone = each.value.az
}
```

The keys of `var.subnets` are already known from inputs, so Terraform can determine the address of each subnet. `aws_vpc.application.id` may be unknown until apply, yet it is only used in the `vpc_id` attribute; this does not prevent Terraform from determining which instances need to be created.

### Avoid Using Unknown IDs as Keys

Do not use a list of IDs returned by the provider only during apply as the key source for `for_each`:

```hcl
resource "aws_instance" "worker" {
  for_each = toset(data.aws_subnets.application.ids)

  subnet_id     = each.value
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

If the data source is only read after apply, Terraform does not know the keys and cannot plan instance addresses. Use stable keys from inputs or design the data source so it can be read during plan when the data already exists and arguments are known.

### Use count When the Quantity Is Known

```hcl
variable "worker_count" {
  type    = number
  default = 2
}

variable "worker_subnet_ids" {
  type = list(string)
}

resource "aws_instance" "worker" {
  count = var.worker_count

  ami           = var.ami_id
  instance_type = "t3.small"
  subnet_id     = var.worker_subnet_ids[count.index]
}
```

The worker count is known from an input variable. Each instance uses its corresponding subnet ID. Add validation to ensure `worker_subnet_ids` has enough elements for `worker_count` and all required IDs are valid.

## 8. When Should You Use `depends_on`?

Use `depends_on` when there is a real ordering condition that Terraform cannot infer from data references. Common situations include:

- A resource must wait for a policy attachment or permission configuration to complete before starting the application.
- A data source must read after another modifying operation because it needs to observe new state without a direct attribute to reference.
- A module must wait for a foundational module to finish a side-effect action not represented through an output.
- A provider API is eventually consistent and the workflow requires a specific established operation order, even though no attributes are passed between the two resources.

Before adding `depends_on`, ask yourself:

1. Which specific value does the downstream object need from upstream?
2. Can that value be passed using a resource attribute, module output, or input variable?
3. If a data reference already exists, is the current dependency already sufficient?
4. What is the missing business ordering relationship that cannot be expressed with data?
5. Can the dependency be scoped to the exact resource that needs to wait rather than the entire module?

If the answers show that the relationship is already adequately expressed with references, an extra `depends_on` is usually unnecessary.

### Scope Dependencies as Narrowly as Possible

If only one resource needs to wait for a policy attachment, put `depends_on` on that resource rather than the entire module. If multiple consumers need to wait on the same readiness condition, consider placing the dependency on the corresponding output to carry the condition through the module interface. Both approaches keep the dependency scope narrower than blocking unrelated resources across an entire module.

## 9. Recognizing Dependency Cycles

The dependency graph must have a feasible ordering. If A needs B to finish first, while B needs A to finish first, Terraform cannot schedule the operations and reports a cycle error.

Example illustrating a dependency cycle:

```hcl
resource "example_a" "first" {
  value = example_b.second.id
}

resource "example_b" "second" {
  value = example_a.first.id
}
```

Each resource needs the other resource's ID before it can be created. This is a reference loop that cannot be solved by changing line order in the file.

Loops can also arise when adding `depends_on` inappropriately:

```hcl
resource "example_a" "first" {
  depends_on = [example_b.second]
}

resource "example_b" "second" {
  depends_on = [example_a.first]
}
```

To resolve:

- Identify which edge creates the loop from diagnostics.
- Check whether one side truly needs the other side's ID or attribute.
- Split resources into steps or modules with sensible boundaries.
- Use an independent input or configuration value if both objects can be determined from the same input source.
- Remove unnecessary `depends_on` declarations and avoid circular references between modules.

Do not solve a cycle by adding even more `depends_on`. Redesign the data flow so the graph has a valid ordering.

## 10. Inspecting the Dependency Graph with Terraform

Several commands help inspect configurations, dependencies, and actual plans.

### `terraform validate`

```bash
terraform init
terraform validate
```

`validate` checks syntax and internal consistency of the configuration after initialization. It catches many reference or structural errors, though it does not replace plan for evaluating data and changes in a real environment.

### `terraform graph`

```bash
terraform graph
```

The command generates the graph in DOT format. You can save it to a file:

```bash
terraform graph > dependency.dot
```

If Graphviz is installed, you can convert DOT to SVG for visual inspection:

```bash
dot -Tsvg dependency.dot -o dependency.svg
```

Terraform's graph can include internal nodes, providers, and module expansions, making it more complex than a conceptual diagram. Start from the resource or module under investigation and trace the relevant edges.

### `terraform plan`

```bash
terraform plan
```

Plan shows which resources Terraform expects to create, update, or destroy, and which data sources will be read during apply. If an unknown value appears, trace the expression producing that value to see whether it stems from a resource not yet created, a deferred data source, or an overly broad explicit dependency.

### Comparing Before and After Removing Redundant Dependencies

When suspecting `depends_on` is making a plan less clear, you can:

1. Save the current plan and note which data sources or attributes are unknown.
2. Confirm whether the dependency is already expressed via outputs/inputs.
3. Remove the explicit edge only if it is genuinely redundant.
4. Re-run validate and plan with the same workspace, variables, and state.
5. Compare data source operations, unknown values, and resource changes.

Do not treat reducing the number of `depends_on` lines as a goal in itself. The goal is a graph that accurately reflects data and operational ordering.

## 11. Comprehensive Example: Network Module and Application Module

Suppose the infrastructure has three parts:

- Module `network` creates the VPC and subnets.
- Module `identity` attaches policies to the application role.
- Module `application` creates virtual machines in subnets and uses the role.

The root module can express the data flow as follows:

```hcl
module "network" {
  source = "./modules/network"

  vpc_cidr = var.vpc_cidr
  private_subnets = var.private_subnets
}

module "identity" {
  source = "./modules/identity"

  role_name = var.application_role_name
}

module "application" {
  source = "./modules/application"

  vpc_id     = module.network.vpc_id
  subnet_ids = module.network.private_subnet_ids
  role_name  = module.identity.role_name
}
```

The application module receives the VPC ID, subnet IDs, and IAM role name. Output references automatically create dependencies on both network and identity. If the identity module only outputs the role name and has no requirement to wait on policy attachment, there is no need to add `depends_on = [module.identity]`.

If the application needs to ensure the policy attachment completes before instances boot, the identity module can declare `depends_on` directly on the `role_name` output as in the earlier example. Then the output both passes the value and carries the readiness condition. Do not assume that a role name output automatically proves every policy is attached; the module contract must express this condition explicitly.

```mermaid
flowchart TD
    N[Module network] -->|vpc_id, subnet_ids| A[Module application]
    I[Module identity] -->|role_name| A
    V[Input variables] --> N
    V --> I
```

The diagram shows that the two foundational modules can execute independently if there are no other hidden relationships. The application module waits for both because it needs their respective output values.

## 12. Common Mistakes When Designing Dependencies

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Many data sources are read during apply | Module-scoped `depends_on` or dependency on a changing resource. | Review whether the dependency is truly needed; scope it to the exact object that must wait. |
| Resources have many unknown attributes | Inputs come from deferred data sources or an upstream module has broad changes. | Trace each input expression and identify the first source of unknown. |
| `for_each` cannot determine keys | Collection keys depend on IDs or data available only after apply. | Use stable keys known during plan; only use unknown values in resource attributes where appropriate. |
| Resource runs before permission setup operations | Hidden operational dependency is not represented. | Add `depends_on` on the resource that actually must wait or design an explicit readiness output. |
| Terraform reports a dependency cycle | References or `depends_on` create a circular path between objects. | Trace the cycle and redesign data boundaries or operation ordering. |
| Changing file order does not change behavior | Terraform relies on the dependency graph, not line position. | Create valid data references or dependencies instead of reordering files. |
| Module has too many confusing inputs/outputs | Module interface does not accurately reflect the data the module needs. | Group related fields into objects, remove redundant inputs, and export exactly what downstream needs. |

## 13. Workflow for Reviewing a Dependency Graph

When reviewing a Terraform change with multiple modules or resources, follow this sequence:

1. **Identify each object's input data.** Note which IDs, ARNs, names, lists, or states a resource or module needs.
2. **Trace the source of each value.** Determine whether the value comes from an input variable, resource attribute, data source, local, or module output.
3. **Check whether references already create dependencies.** If downstream directly uses an upstream output or attribute, Terraform usually already has the needed edge.
4. **Audit `depends_on`.** For each explicit dependency, state the operational order to be guaranteed and why data references cannot express it.
5. **Limit scope.** Place dependencies on specific resources or data sources when only those objects must wait; avoid locking an entire module unnecessarily.
6. **Check unknown values.** See whether they are valid inside resource attributes or are affecting `count`, `for_each` keys, or critical conditions.
7. **Check for cycles.** Confirm there are no circular references or explicit edges forming a cycle.
8. **Inspect graph and plan.** Use `terraform graph`, `terraform validate`, and `terraform plan` to verify the model after edits.
9. **Review actual behavior.** Ensure initialization order, permissions, data, and resources align with operational requirements.

## 14. Checklist

Before finalizing a dependency design, check:

- Are values needed downstream passed cleanly via inputs/outputs or resource attributes?
- Do locals merely organize expressions or accidentally create reference cycles?
- Do modules export the exact needed data instead of forcing other modules to use `depends_on` to wait?
- Does every `depends_on` have a specific operational reason?
- Are explicit dependencies placed at the narrowest possible scope?
- Are any data sources deferred to apply merely because of an unnecessary broad dependency?
- Do unknown values affect `count` or `for_each` keys?
- Do any resources or modules create a dependency cycle?
- Does the plan show the expected order and changes?
- Does the graph preserve parallel execution among independent components?

## Conclusion

A clear dependency graph starts with clear data flow. When resources reference the attributes they need and modules pass outputs into inputs, Terraform can infer operation order without adding redundant `depends_on`. Only use explicit dependencies for hidden operational relationships that data cannot represent, keep them narrowly scoped, and verify them with both the graph and the plan. This design approach reduces unnecessary unknown values, preserves parallel execution, and makes infrastructure changes more predictable.
