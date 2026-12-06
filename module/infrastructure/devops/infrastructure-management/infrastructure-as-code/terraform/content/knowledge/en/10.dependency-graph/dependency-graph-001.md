# Understanding the Dependency Graph and Why File Writing Order Does Not Determine Creation Order

## 1. Why Does Terraform Need a Dependency Graph?

An infrastructure system typically consists of many interrelated resources. A virtual machine needs a subnet; a subnet needs a virtual network; a service may need a role and policy before starting; a DNS record needs the address of a load balancer. If resources are created in an unsuitable order, the operation can fail because foundational resources do not yet exist or required information is not ready.

Terraform solves this problem using a **dependency graph**. The graph represents resources and the ordering relationships between them. From those relationships, Terraform determines which operations must finish first, which operations can run in parallel, and the appropriate order when destroying resources.

The dependency graph also explains why the order in which `resource` blocks are written, the naming order of `.tf` files, or the position of a block within a file does not determine the infrastructure creation order. Terraform reads configuration files in the same root module directory as a unified configuration, and then infers dependency relationships from references and dependency declarations.

## 2. What Is a Dependency Graph?

A graph is a collection of **nodes** and **edges**. In the context of Terraform, a node typically represents a resource instance, data source, module, or a processing step required during planning and execution. An edge represents a dependency relationship: one operation needs to wait for another operation to complete.

For example, an application needs a network, a subnet, and a virtual machine:

```mermaid
flowchart TD
  VPC[aws_vpc.main]
  SUBNET[aws_subnet.app]
  INSTANCE[aws_instance.web]
  VPC -->|must be created before| SUBNET
  SUBNET -->|must be created before| INSTANCE
```

In the diagram, the virtual network must be ready before creating the subnet; the subnet must be ready before creating the virtual machine. Terraform can execute in that order without requiring the configuration author to arrange resource blocks in exact sequence inside the file.

A graph can have multiple independent branches. If two subnets both depend on one VPC but do not depend on each other, Terraform can create them in parallel after the VPC is ready. The graph enables Terraform both to guarantee the required order and to leverage concurrent execution.

## 3. Terraform Reads Configuration as a Single Unit

`.tf` files in the same working directory are combined into a single root module. For example:

```text
terraform/
  versions.tf
  providers.tf
  variables.tf
  network.tf
  compute.tf
  outputs.tf
```

The files above are commonly split by purpose so humans can easily find and maintain them. Terraform does not treat `network.tf` as having to run before `compute.tf` merely because of their filenames or positions. Declarations in the same directory are evaluated as a single shared configuration.

You can write the virtual machine resource in `compute.tf` before declaring the VPC in `network.tf`; if the virtual machine references the subnet and the subnet references the VPC, Terraform still constructs the required order. Similarly, renaming `network.tf` to `01-network.tf` does not create a new orchestration mechanism.

Splitting files is a source code organization convention. The dependency graph is the mechanism that determines operation order. You should name files and group them by function so readers can understand the configuration, rather than relying on lexicographical filename order to control deployment.

## 4. Implicit Dependencies via References

Most dependency relationships are inferred automatically by Terraform from references between values. These are **implicit dependencies**.

For example:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.20.0.0/16"
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.20.1.0/24"
}

resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.small"
  subnet_id     = aws_subnet.app.id
}
```

The expressions `aws_vpc.main.id` and `aws_subnet.app.id` create dependency relationships. Terraform knows the subnet needs the VPC ID so it must wait for the VPC to be created; the virtual machine needs the subnet ID so it must wait for the subnet to be ready.

References also pass values between resources. When resource A uses an attribute of resource B, Terraform both obtains the data needed to configure A and knows that A depends on B. Therefore, you should prefer referencing the needed attribute directly instead of guessing an ID or hardcoding a value that may change.

Implicit dependencies are usually the best way to express dependencies because they tie ordering relationships to the exact data a resource needs. When the configuration changes, Terraform can update the graph based on the new references.

## 5. Explicit Dependencies with `depends_on`

Not every ordering relationship is expressed through a referenced value. Sometimes a resource needs to wait for another operation to complete for operational reasons or side effects, even though the configuration does not use any output from that operation. In such cases, you can use the `depends_on` meta-argument to declare an **explicit dependency**.

For example, a virtual machine uses an instance profile to receive S3 access permissions. The virtual machine configuration references the instance profile, yet it may need to ensure the policy has already been attached to the role before the workload starts:

```hcl
resource "aws_iam_role" "app" {
  name = "app-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Principal = {
        Service = "ec2.amazonaws.com"
      }
      Action = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy_attachment" "app_read" {
  role       = aws_iam_role.app.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonS3ReadOnlyAccess"
}

resource "aws_iam_instance_profile" "app" {
  name = "app-profile"
  role = aws_iam_role.app.name
}

resource "aws_instance" "app" {
  ami                  = var.ami_id
  instance_type        = "t3.small"
  iam_instance_profile = aws_iam_instance_profile.app.name

  depends_on = [aws_iam_role_policy_attachment.app_read]
}
```

The virtual machine resource references the instance profile, so it already has an implicit dependency on the profile and role. `depends_on` adds the requirement that the virtual machine wait for the policy attachment operation to complete. This relationship expresses a readiness condition that ordinary data references do not describe.

`depends_on` can be used in resource, data source, and module blocks according to Terraform's rules. Its value must be static references to the resources or modules to wait on, not an arbitrary string name.

### 5.1. Use depends_on Sparingly

Do not add `depends_on` to every resource. If a reference already expresses the data relationship, Terraform has already inferred the necessary dependency. Duplicate declarations make the configuration longer without increasing accuracy.

Overly broad explicit dependencies can force Terraform to plan more conservatively, defer reading data sources until apply, or leave more values determinable only after apply. That leads to plans with more `known after apply` values and reduces parallelism.

Only use `depends_on` when there is a real relationship that must be guaranteed and cannot be naturally expressed through value references. Add a brief comment explaining why if the relationship is not obvious to readers.

## 6. Terraform Executes Operations According to the Graph

When running `terraform plan` or `terraform apply`, Terraform builds a graph suited to the operation being performed. Required steps must follow dependency relationships. If a node has multiple dependencies, those dependencies must be ready before Terraform executes that node.

For example, a VPC can have two independent subnets:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.30.0.0/16"
}

resource "aws_subnet" "public" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.30.1.0/24"
}

resource "aws_subnet" "private" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.30.2.0/24"
}
```

Relationship diagram:

```mermaid
flowchart TD
  VPC[VPC]
  PUB[Public subnet]
  PRIV[Private subnet]
  VPC --> PUB
  VPC --> PRIV
```

Terraform must create the VPC first. After that, the two subnets do not depend on each other, so they can be processed concurrently. Terraform coordinates the degree of parallelism according to execution limits and graph dependencies.

The `-parallelism` option of plan/apply commands can limit the number of concurrent operations, for example `terraform apply -parallelism=1`. A smaller value reduces parallelism without changing dependency relationships and does not allow skipping required ordering. Increasing parallelism also cannot make two operations run concurrently if one operation needs the result of the other.

## 7. Creation Order and Destruction Order Are Reversed

If resource A depends on resource B, Terraform needs to create B before A. When destroying, Terraform normally must destroy A before B so it does not delete a foundational resource while a dependent resource still exists.

For example:

```mermaid
flowchart TD
  subgraph Create[Creation Order]
    V1[VPC] --> S1[Subnet] --> I1[Instance]
  end
  subgraph Destroy[Destruction Order]
    I2[Instance] --> S2[Subnet] --> V2[VPC]
  end
```

The dependency graph allows Terraform to determine both directions based on the same relationship. Operators do not need to write a separate reverse-order deletion procedure for each resource.

Some `lifecycle` attributes can change how Terraform handles the lifecycle. For example, `create_before_destroy = true` instructs Terraform to create the replacement object before deleting the old object when possible. This can help reduce disruption, though it may not be feasible if the platform requires unique names or if resources cannot coexist. Always read the plan to understand the actual order and impact of changes.

## 8. Dependencies Between Modules

Modules can also create dependency relationships. The most common approach is for the calling module to pass an output of a foundational module into an input of an application module:

```hcl
module "network" {
  source = "./modules/network"
}

module "application" {
  source = "./modules/application"

  subnet_id = module.network.private_subnet_id
}
```

The reference `module.network.private_subnet_id` creates a dependency relationship between the two modules. Terraform knows the application module needs a value from the network module and must wait for the network module to produce that value.

If the application module needs to wait for an operation in the network module without any output representing that relationship, you can declare `depends_on` on the module block:

```hcl
module "application" {
  source = "./modules/application"

  depends_on = [module.network]
}
```

This declaration makes the application module depend on the network module at the module level. Because the dependency scope is broad, Terraform may have to wait for more operations in the network module than strictly necessary. When possible, pass specific outputs to describe the data relationship clearly.

## 9. Data Sources Also Participate in the Graph

Data sources do not create managed resources like `resource` blocks, yet the timing of when they read data can still depend on the graph. If query arguments are already known during plan, Terraform can usually read the data source during planning. If arguments depend on a resource that has not yet been created or on an operation declared in `depends_on`, reading may be deferred until apply.

For example:

```hcl
data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"]

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd/ubuntu-jammy-22.04-amd64-server-*"]
  }
}

resource "aws_instance" "web" {
  ami           = data.aws_ami.ubuntu.id
  instance_type = "t3.small"
}
```

The virtual machine resource needs the AMI ID provided by the data source. Terraform must have the query result before creating the virtual machine. If the data source is read during plan, the AMI value can appear directly in the plan; if reading is deferred, some values may only be known after apply.

## 10. Dependency Cycles and Cycle Errors

A valid dependency graph must allow Terraform to determine an operation order. If A depends on B, B depends on C, and C in turn depends on A, we have a cycle. No node in the cycle can be executed before the remaining nodes.

Conceptual example:

```mermaid
flowchart LR
  A[Resource A] --> B[Resource B]
  B --> C[Resource C]
  C --> A
```

Terraform will report a dependency cycle error because it cannot find a valid execution order. Common causes include:

- Two resources referencing each other through attributes.
- Using `depends_on` bidirectionally or creating a closed dependency chain.
- Module A needing an output from module B while module B needs an output from module A.
- Designing a resource that combines two phases into a reference loop.

To resolve a cycle:

1. Read the error message to identify the resources or modules involved in the cycle.
2. Determine which values truly need to exist beforehand and which values are only needed after creation.
3. Remove unnecessary `depends_on` declarations or replace explicit dependencies with specific references.
4. Split the configuration into steps or modules with clear boundaries if two resources need information from each other at different stages.
5. Re-run `terraform plan` to confirm the graph no longer has a cycle.

Do not try to fix a cycle by arbitrarily deleting references or dropping required dependencies. You need to understand the service's actual relationships to avoid deploying a resource before its operational prerequisites are ready.

## 11. Inspecting the Graph with `terraform graph`

Terraform provides the `terraform graph` command to output the graph in DOT format, a text format that Graphviz can read to draw diagrams.

```bash
terraform init
terraform graph
```

The output consists of node and edge declarations. You can save it to a file and use Graphviz to convert it into an image:

```bash
terraform graph -type=plan > dependency-graph.dot
dot -Tsvg dependency-graph.dot -o dependency-graph.svg
```

The command `terraform graph -type=plan` generates the graph for planning. Depending on the Terraform version and supported graph types, the command accepts different `-type` values; use `terraform graph -help` to view the types available in your installed CLI.

The full graph can contain many technical nodes such as provider configuration, module expansion, and internal processing steps. When reading it, focus on the resources related to the change under review, then trace their dependency edges. Not every node corresponds to a resource visible in the cloud console.

If Graphviz is not installed, you can still read the DOT output as text or use a suitable DOT viewer. Exporting the graph does not modify state and does not deploy resources.

## 12. Why You Should Not Control Order by Arranging Files

Arranging resources in their intended creation order can help readers understand the configuration, but it is not a mechanism that guarantees order. For example, placing a VPC at the top of `main.tf` and a virtual machine at the bottom does not create a dependency relationship if the configuration lacks corresponding references or `depends_on`.

Conversely, when dependency relationships are declared, Terraform still executes in the right order even if the dependent resource is written earlier in the file or resides in another file. This allows teams to organize configuration by responsibility without having to sort entire files along the resource creation chain.

Describe relationships using data: assign `vpc_id = aws_vpc.main.id`, `subnet_id = aws_subnet.app.id`, or reference outputs of a foundational module. Only use `depends_on` when a relationship cannot be represented through values. This keeps the graph aligned with the architecture rather than relying on naming conventions or line order.

## 13. Common Mistakes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Resource is created in an unexpected order | No reference or explicit dependency expressing the required relationship | Add a data reference or an intentional `depends_on` |
| Renaming files does not change deployment order | Filenames do not control the dependency graph | Check actual references and relationships between resources |
| Terraform reports a dependency cycle | There is a reference cycle or `depends_on` cycle | Trace the nodes in the error, break the cycle, and re-run plan |
| Operations do not run in parallel | They have a dependency relationship or are constrained by parallelism | Inspect the graph and the `-parallelism` option |
| Data source is only read during apply | Query inputs are unknown at plan time or deferred by a dependency | Check references and `depends_on` that delay reading |
| Module waits on too many operations | Overly broad module-level `depends_on` is used | Prefer passing specific outputs to express precise dependencies |
| Foundational resource is deleted while child resources remain | Dependency relationship is not modeled properly | Add proper references or dependencies and check the destroy plan |

Do not use `-target` as a routine way to force order. This option restricts the operation scope and can omit part of the configuration that needs to be evaluated together. Only use it in special recovery situations when you clearly understand the impact, and then run a full plan to resynchronize state.

## 14. Practice Workflow for Inspecting the Dependency Graph

You can practice with three resources: a VPC, two subnets, and a virtual machine. Place the blocks in different files or reverse their declaration order to observe that Terraform still relies on reference relationships.

```hcl
# compute.tf - virtual machine written before subnet and VPC
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.small"
  subnet_id     = aws_subnet.public.id
}
```

```hcl
# network.tf - network and subnet declared in another file
resource "aws_vpc" "main" {
  cidr_block = "10.40.0.0/16"
}

resource "aws_subnet" "public" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.40.1.0/24"
}
```

Steps:

1. Run `terraform fmt` to format the configuration.
2. Run `terraform init` to initialize providers and modules.
3. Run `terraform validate` to validate the configuration.
4. Run `terraform plan` and observe the planned operations.
5. Run `terraform graph -type=plan > dependency-graph.dot` to export the graph.
6. Open the DOT file or convert it to SVG with Graphviz to trace the relationships among the VPC, subnet, and virtual machine.
7. Try reordering the blocks or renaming the two files and re-run plan; the dependency relationships still originate from references.
8. Try adding a `depends_on` with a clear reason, then compare the graph and plan output.

This example only requires planning and inspecting the graph; it is not mandatory to apply real resources to observe the order. If deploying to a cloud account, verify costs and permissions before applying, and then clean up resources according to your lab environment's procedure.

## 15. Conclusion

Terraform builds the dependency graph from data references and dependency declarations. The graph tells Terraform which resources must be created first, which operations can run in parallel, the destruction order, and any cycles that prevent Terraform from determining an execution order.

`.tf` files in the same directory are processed as a unified configuration; declaration order or filenames do not determine creation order. Express relationships using direct references, only use `depends_on` for dependencies that cannot be inferred from data, and use `terraform graph` to inspect them when needed. Configurations with clear dependency relationships enable Terraform to deploy consistently and help operators understand the order of infrastructure changes.
