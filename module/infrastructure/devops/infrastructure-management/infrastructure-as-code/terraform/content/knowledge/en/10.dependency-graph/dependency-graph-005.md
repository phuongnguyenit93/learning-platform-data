# Identifying Overly Broad Dependencies That Cause Unknown Values in Plans

Terraform builds a dependency graph to determine the order for reading data, creating, updating, and deleting resources. When the configuration accurately expresses relationships between components, Terraform can plan precisely and execute independent branches in parallel. If dependencies are declared more broadly than necessary, Terraform must be more conservative: many operations are deferred, data sources may only be read during apply, and many attributes display as `(known after apply)` even though some values could be determined earlier.

In managing infrastructure with Terraform and HCL, dependencies are part of how architecture is described. Authors need to know when a direct reference is enough for Terraform to infer order, when `depends_on` is needed for a hidden relationship, and why module-level dependencies can produce a broader impact scope than expected.

## 1. The Dependency Graph Controls Execution Order

Terraform represents components requiring evaluation or operations as nodes in a graph. Dependency relationships create directed edges: a component that needs data or requires another operation to finish is processed after the component it depends on.

For example, a subnet needs a VPC ID:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.20.0.0/16"
}

resource "aws_subnet" "app" {
  vpc_id            = aws_vpc.main.id
  cidr_block        = "10.20.1.0/24"
  availability_zone = "ap-southeast-1a"
}
```

The expression `aws_vpc.main.id` creates an implicit dependency. Terraform knows the subnet needs the VPC's ID so it must create the VPC first. When the ID does not yet exist, the plan may display `vpc_id` as `(known after apply)`. The unknown value here is necessary because AWS only assigns the ID once the VPC is created; the dependency relationship remains accurate and narrow.

The graph also allows nodes that do not depend on each other to be processed in parallel, within Terraform's configured parallelism limit. Therefore, every added dependency edge can reduce the number of operations that can run concurrently or cause some data to be determined later.

## 2. Implicit Dependencies via Expression References

Most relationships should be expressed by directly referencing outputs of resources, data sources, or modules. Terraform analyzes expressions to infer dependencies without requiring the author to add `depends_on`.

For example, a security group receives the VPC ID directly:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.20.0.0/16"
}

resource "aws_security_group" "app" {
  name   = "application-sg"
  vpc_id = aws_vpc.main.id
}
```

`aws_security_group.app` depends on `aws_vpc.main` because the `vpc_id` expression reads the VPC's ID attribute. This is an accurate dependency: Terraform only needs to ensure the VPC is ready before creating the security group.

Direct references also make configurations self-documenting. Readers clearly see which values are passed between components and Terraform can compute order based on the data actually used.

## 3. Explicit Dependencies with `depends_on`

Sometimes there is a real ordering relationship that does not appear in HCL expressions. For example, a resource needs an IAM policy attached to a role before the application starts using that role, while the application resource does not reference any attribute of the policy. When Terraform cannot infer the relationship from expressions, you can declare an explicit dependency:

```hcl
resource "aws_iam_role" "app" {
  name               = "application-role"
  assume_role_policy = data.aws_iam_policy_document.assume_role.json
}

data "aws_iam_policy_document" "assume_role" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

data "aws_iam_policy_document" "app_access" {
  statement {
    effect    = "Allow"
    actions   = ["s3:GetObject"]
    resources = ["arn:aws:s3:::example-assets-bucket/*"]
  }
}

resource "aws_iam_policy" "app" {
  name   = "application-access"
  policy = data.aws_iam_policy_document.app_access.json
}

resource "aws_iam_role_policy_attachment" "app_access" {
  role       = aws_iam_role.app.name
  policy_arn = aws_iam_policy.app.arn
}

resource "aws_iam_instance_profile" "app" {
  name = "application-instance-profile"
  role = aws_iam_role.app.name
}

resource "aws_instance" "app" {
  ami                  = var.ami_id
  instance_type        = var.instance_type
  iam_instance_profile = aws_iam_instance_profile.app.name

  depends_on = [aws_iam_role_policy.app_access]
}
```

In this example, the instance receives the instance profile via a direct reference; the profile in turn references the role. Those expressions already create the necessary dependencies for the role and profile. The instance also needs to wait for the policy attachment to complete before starting a workload that uses the role's permissions, yet reads no attributes from the attachment. `depends_on` adds this specific hidden relationship.

`depends_on` accepts a list of references to resources or modules within a valid scope. It should only be used when there is a clearly identified hidden dependency. If the relationship is already expressed by an expression, adding a duplicate `depends_on` generally does not increase accuracy and can make the graph harder to understand.

## 4. What Is an Overly Broad Dependency?

An overly broad dependency occurs when a component is required to wait for an entire other resource or module even though it only needs one specific value or only depends on a small part of that component.

A common example is placing `depends_on` on a module call block:

```hcl
module "foundation" {
  source = "./modules/foundation"
}

module "application" {
  source = "./modules/application"

  depends_on = [module.foundation]
}
```

This declaration requires module `application` to wait on module `foundation` at the module dependency scope. Resources and data sources inside the application module may be deferred even if some components only need one specific output from foundation. Data source queries can shift from plan to apply; attributes depending on those results become unknown during plan.

If the application module only needs a VPC ID, passing a specific output generally expresses a narrower relationship:

```hcl
module "foundation" {
  source = "./modules/foundation"
}

module "application" {
  source = "./modules/application"

  vpc_id = module.foundation.vpc_id
}
```

Here, the input `vpc_id` clearly expresses the data application needs from foundation. Terraform can build the relationship based on the referenced value instead of forcing the entire application module to depend on the entire foundation module. The child module still needs to declare the corresponding `vpc_id` variable.

Not every module-level `depends_on` is wrong. It is appropriate when an entire module genuinely must wait for another module due to a hidden relationship that cannot be expressed via inputs/outputs. The issue is when the dependency scope is broader than what is actually required.

## 5. Why Do Broad Dependencies Make Many Values Unknown?

Terraform must ensure the plan does not assume data is stable when a dependency might change before the dependent component is processed. When a data source or resource is constrained to wait on another operation, Terraform may not read or compute that value during the plan stage.

Unknown values often propagate through expressions that use them. For example:

```hcl
data "aws_ami" "approved" {
  most_recent = true
  owners      = ["099720109477"]

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd/ubuntu-jammy-22.04-amd64-server-*"]
  }
}

resource "aws_instance" "app" {
  ami           = data.aws_ami.approved.id
  instance_type = var.instance_type
}
```

If the AMI query criteria are already known and the data source does not have to wait on a changing dependency, Terraform can usually read the data source during plan. Then the AMI ID is known and can be clearly displayed in the plan.

If an unnecessary explicit dependency is added:

```hcl
data "aws_ami" "approved" {
  most_recent = true
  owners      = ["099720109477"]

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd/ubuntu-jammy-22.04-amd64-server-*"]
  }

  depends_on = [module.foundation]
}
```

Terraform must wait for module foundation to complete according to the declared dependency before reading the data source. If foundation has changes pending apply, reading the data source may be deferred until apply; `data.aws_ami.approved.id` then becomes unknown in the plan and the EC2 `ami` attribute may also display `(known after apply)`.

The data source in the example does not actually need module foundation to look up the AMI. `depends_on` created an unnecessary constraint, preventing Terraform from determining the AMI early and making the plan less informative.

## 6. Data Sources Deferred from Plan to Apply

Terraform normally reads data sources during the plan stage if query arguments are known and required dependencies have no changes pending apply. If query arguments are unknown, or if the data source has a dependency waiting on a change, reading may be scheduled during apply.

In a plan, a deferred data source is typically indicated by a message stating that it will be read during apply. Its resulting attributes become unknown. When other resources use those attributes, the unknown state can propagate to the corresponding configuration arguments or outputs.

Common causes include:

- The data source receives an ID from a new resource, where the ID is only available after the resource is created.
- The data source has `depends_on` pointing to a resource being updated or replaced.
- The data source depends on a broad module-level `depends_on`.
- A query value is computed from an unknown output of another component.

Not every `(known after apply)` line is a sign of an error. A new resource's ID is naturally unknown. You need to examine whether the unknown comes from data that genuinely does not exist yet or from a redundant dependency forcing Terraform to defer an operation that could execute earlier.

## 7. Signs of Overly Broad Dependencies in a Plan

When reviewing a plan, watch for the following signs:

| Sign | What May Be Happening | How to Check |
|---|---|---|
| Many data sources shift to “will be read during apply” | Data sources are waiting on changing or unknown dependencies | Check direct `depends_on` and dependencies inherited from modules |
| Many previously known attributes become `(known after apply)` | An upstream value or data source is deferred | Trace the expressions producing the values and the first node that became unknown |
| Changing one module causes many other modules to have broad plans | There is a module-level dependency or an output depending on too many things | Inspect `module` blocks and inputs/outputs between them |
| Plan updates many resources even though their configurations did not change | A broad dependency forces Terraform to recompute or wait for data | Compare before/after dependency graphs and identify unnecessary edges |
| Plan is hard to review because many values are only known after apply | Data relationships are not clearly expressed or are deferred | Check inputs, outputs, data sources, and explicit dependencies |

A plan with many unknowns does not automatically prove the configuration has overly broad dependencies. Classify each value: values assigned by the API after creation, values depending on actual changes, deferred data source values, and values unknown due to redundant dependency edges.

## 8. Analyzing the Dependency Graph

You can export the dependency graph to view the relationships Terraform built:

```bash
terraform graph
```

This command produces a DOT representation of the dependency graph. You can save it and pass it through Graphviz for visual inspection:

```bash
terraform graph > dependency-graph.dot
dot -Tsvg dependency-graph.dot -o dependency-graph.svg
```

The graph can contain many internal nodes such as variables, outputs, providers, resources, and modules. When investigating, focus on the branch involving the data source or resource with many unknown values. Look for edges pointing from unrelated modules or resources to the deferred node.

You can inspect a saved plan to compare against the graph:

```bash
terraform plan -out=review.tfplan
terraform show review.tfplan
```

The plan shows proposed actions and values; the graph helps explain ordering relationships. Combining both sources helps determine whether an unknown is due to a genuine dependency or an overly broad `depends_on` configuration.

## 9. Designing Modules with Narrow Inputs and Outputs

A module is easy to compose when it exposes outputs matching the exact data other modules need and accepts clear inputs. If the application module needs a VPC ID, subnet IDs, and a security group ID, pass those values instead of making the entire module depend on the network module.

Example network module exposing outputs:

```hcl
output "vpc_id" {
  description = "VPC ID"
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "List of private subnet IDs"
  value       = aws_subnet.private[*].id
}
```

The root module passes the exact data to the application module:

```hcl
module "network" {
  source = "./modules/network"
}

module "application" {
  source = "./modules/application"

  vpc_id            = module.network.vpc_id
  private_subnet_ids = module.network.private_subnet_ids
}
```

Inside the application module, declare the corresponding inputs:

```hcl
variable "vpc_id" {
  type        = string
  description = "VPC ID for deploying the application"
}

variable "private_subnet_ids" {
  type        = list(string)
  description = "Private subnets used for the application"
}
```

This interface expresses a clear data relationship. If the application module also needs to wait on another hidden operation in the network module, identify the exact resource or module responsible for that operation and add an explicit dependency at the narrowest possible scope.

## 10. Narrowing `depends_on` Properly

Once a hidden dependency is identified, place `depends_on` on the resource or module that actually needs to wait. Avoid placing it at the module level if only one child resource needs that relationship.

Example of a narrow resource-level dependency:

```hcl
resource "aws_iam_role_policy_attachment" "app" {
  role       = aws_iam_role.app.name
  policy_arn = aws_iam_policy.app.arn
}

resource "aws_iam_instance_profile" "app" {
  name = "application-instance-profile"
  role = aws_iam_role.app.name
}

resource "aws_instance" "app" {
  ami                  = var.ami_id
  instance_type        = var.instance_type
  iam_instance_profile = aws_iam_instance_profile.app.name

  depends_on = [aws_iam_role_policy_attachment.app]
}
```

If only the EC2 resource needs to wait for the policy attachment, declaring it on that resource keeps other resources in the module from receiving the same dependency edge.

Before keeping `depends_on`, ask yourself:

1. Is there a real ordering relationship that expression references cannot express?
2. Which component actually has to wait?
3. Can it be replaced by passing a specific output or direct reference?
4. Does adding the edge cause data sources to be deferred or many values to become unknown?

If you cannot identify a specific hidden relationship, do not add `depends_on` just to "be sure." Redundant dependencies can reduce parallelism and make plans harder to read.

## 11. Distinguishing Valid Unknowns from Design-Induced Unknowns

When viewing a plan, compare when Terraform can know a value against that value's dependency graph.

| Value Type | Example | Is Unknown Reasonable? |
|---|---|---|
| ID of a new resource | `aws_vpc.main.id` before creating the VPC | Yes, the platform has not yet assigned an ID |
| Attribute from API after creation | Endpoint of a new service | Yes, the provider has not yet received the result |
| Data source with arguments depending on a new resource | Querying details by newly created ID | Possibly, needs to be read after the resource is ready |
| Data source with known query criteria but `depends_on` an unrelated module | Looking up AMI while waiting on logging module | Usually a redundant dependency to review |
| Output depending on multiple changing resources | Aggregating endpoints from modules being deployed | Possibly reasonable, trace the upstream unknown source |

Do not optimize by trying to force every value to be known during plan. The goal is for Terraform to know early what can be known and only defer operations that genuinely depend on apply results.

## 12. Workflow for Troubleshooting a Plan with Many Unknown Values

When a plan suddenly has many `(known after apply)` values, you can troubleshoot in this sequence:

1. Identify which data sources or resources are deferred by searching for “will be read during apply” in the plan.
2. Trace unknown attributes back to the first expression that produced them.
3. Check whether data source query arguments depend on unknown IDs or outputs.
4. Check `depends_on` on resources and modules, especially newly added module-level dependencies.
5. Identify which relationships are already expressed by direct references and which are genuinely hidden dependencies.
6. Remove unnecessary edges or narrow dependencies down to the exact resource that needs to wait.
7. Generate a new plan and compare the number of data sources read during plan, unknown values, and scope of changed resources.

Do not alter state or apply just to make a plan shorter. First fix how dependencies are described, then check whether the new plan still preserves proper deployment order and system behavior.

## 13. Common Errors and Resolutions

| Situation | Common Cause | Resolution |
|---|---|---|
| Adding `depends_on` to an entire module | Wanting to guarantee order without identifying the specific node to wait on | Replace with input/output references or place the dependency on the specific resource |
| Data source read during apply despite having inputs | Data source has a changing dependency or overly broad module-level dependency | Inspect direct and indirect `depends_on` declarations |
| Many outputs become unknown | Outputs aggregate values from deferred resources/data sources | Trace each output and find the first source of unknown |
| Adding `depends_on` to fix a race condition makes the plan broad | Hidden relationship is not scoped properly | Identify the operation that actually needs to wait, place the dependency on the smallest suitable resource |
| Removing all `depends_on` causes out-of-order deployment | A hidden dependency was required | Restore the necessary edge, replace remaining ones with explicit references |
| Graph is hard to read or has many edges | Modules depend on one another or dependencies are declared redundantly | Split modules, design clear outputs/inputs, and review circular dependencies |

Some dependencies are mandatory to ensure order and safety. Do not remove a dependency just because it produces unknowns in the plan. Keep real relationships, remove redundant ones, and verify with a plan and graph after making changes.

## 14. Best Practices When Designing the Dependency Graph

When writing Terraform, prefer direct references so Terraform infers dependencies. Design modules with specific inputs/outputs to express the data that must be exchanged. Use `depends_on` when there is a hidden relationship and place it at the narrowest possible scope. When a plan has many unknown values, inspect deferred data sources and trace dependency edges before modifying configuration.

A good dependency graph does not necessarily have the fewest edges; it has the exact edges needed for Terraform to perform changes safely and accurately. Overly broad dependencies lose information that could be determined early, reduce parallel execution, and make plans harder to review. When relationships are clearly described and properly scoped, Terraform can produce easier-to-understand plans, detect changes more reliably, and deploy infrastructure with fewer unnecessary delays.
