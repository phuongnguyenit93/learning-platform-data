# Creating Implicit Dependencies Through Attribute References

## 1. Why Does Terraform Need to Know Dependency Relationships?

An infrastructure system typically consists of many interrelated resources. A virtual machine needs a subnet to attach networking; a subnet needs a VPC; a load balancer needs to reference targets; an application may require an IAM role or a security group created beforehand. If resources are created in the wrong order, deployment can fail because the referenced object does not yet exist.

Terraform solves this problem using a **dependency graph**. When reading HCL configuration, Terraform analyzes references among resources, data sources, modules, and other values to determine which component must be ready before which. From that graph, Terraform plans and orders operations to create, update, or delete resources.

A common way to declare this relationship is through **attribute references**. When one resource uses an attribute of another resource in an expression, Terraform automatically infers that the referenced resource must be processed first. This is called an implicit dependency.

In a Terraform module, this approach helps configurations express data relationships directly. The author describes the values needed, and Terraform infers the execution order from those references.

## 2. How Do Attribute References Create Implicit Dependencies?

A basic resource address has the form:

```text
<resource_type>.<local_name>
```

When reading an attribute of a resource, the expression typically takes the form:

```hcl
<resource_type>.<local_name>.<attribute>
```

For example:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.20.0.0/16"
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.20.1.0/24"
}
```

In this example:

- `aws_vpc.main` is the VPC resource address.
- `aws_vpc.main.id` is an expression reading the `id` attribute of the VPC.
- `aws_subnet.app` uses that value in its `vpc_id` argument.

Because the subnet needs the VPC's ID, Terraform infers that the VPC must be created before creating the subnet. The author does not need to manually list the order of operations.

This resource creation relationship can be represented as follows:

```mermaid
flowchart LR
    VPC["aws_vpc.main"] -->|id| SUBNET["aws_subnet.app"]
```

The arrow in the diagram indicates the deployment relationship: the VPC must be ready before the subnet. This is a conceptual view of dependency ordering; Terraform's internal graph may represent edges pointing from the dependent node toward the node it requires.

### Dependencies Are Inferred from Expressions

Terraform does not require the attribute name to be `id` to recognize a dependency. Any valid expression referencing an attribute of another resource can create a dependency relationship.

For example:

```hcl
resource "aws_security_group" "app" {
  name   = "app-security-group"
  vpc_id = aws_vpc.main.id
}
```

The security group references `aws_vpc.main.id`, so Terraform knows the VPC must be processed before the security group.

Similarly, a resource can reference attributes such as `arn`, `name`, `subnet_id`, `endpoint`, or attributes computed by the provider after creation. What matters is that the expression references the object it depends on.

## 3. Dependency Chains in a Practical System

Suppose a web application needs a VPC, a subnet, a security group, and a virtual machine. We can declare the resources as follows:

```hcl
variable "vpc_cidr" {
  type    = string
  default = "10.20.0.0/16"
}

variable "subnet_cidr" {
  type    = string
  default = "10.20.1.0/24"
}

variable "availability_zone" {
  type    = string
  default = "ap-southeast-1a"
}

variable "ami_id" {
  type = string
}

resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr

  tags = {
    Name = "app-vpc"
  }
}

resource "aws_subnet" "app" {
  vpc_id            = aws_vpc.main.id
  cidr_block        = var.subnet_cidr
  availability_zone = var.availability_zone

  tags = {
    Name = "app-subnet"
  }
}

resource "aws_security_group" "app" {
  name   = "app-security-group"
  vpc_id = aws_vpc.main.id

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_instance" "app" {
  ami                    = var.ami_id
  instance_type          = "t3.micro"
  subnet_id              = aws_subnet.app.id
  vpc_security_group_ids = [aws_security_group.app.id]

  tags = {
    Name = "app-server"
  }
}
```

In this configuration, the relationships inferred by Terraform from references are:

- The subnet references the VPC via `aws_vpc.main.id`.
- The security group references the VPC via `aws_vpc.main.id`.
- The virtual machine references the subnet via `aws_subnet.app.id`.
- The virtual machine references the security group via `aws_security_group.app.id`.

Simplified deployment graph:

```mermaid
flowchart TD
    VPC["aws_vpc.main"]
    SUBNET["aws_subnet.app"]
    SG["aws_security_group.app"]
    EC2["aws_instance.app"]

    VPC -->|vpc_id| SUBNET
    VPC -->|vpc_id| SG
    SUBNET -->|subnet_id| EC2
    SG -->|security_group_ids| EC2
```

Terraform can create the subnet and security group in parallel once the VPC is ready, because these two resources are independent of each other in the configuration. The virtual machine requires both the subnet and the security group, so it can only be created after both dependencies complete.

This is a key benefit of the dependency graph: Terraform can execute independent operations in parallel while still respecting required relationships.

## 4. Attributes Unknown Before Apply

Many resource attributes are only returned by the provider after the resource is created. For instance, a VPC ID, a public IP address, or a service endpoint is typically unknown during the initial plan.

Terraform represents these values as **unknown values** during the plan stage. Even though the concrete value is not yet available, Terraform still knows which resource the expression references and can establish the dependency.

For example:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.30.0.0/16"
}

resource "aws_subnet" "private" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.30.10.0/24"
}
```

On the first plan, `aws_vpc.main.id` may be shown as an unknown value until apply. However, Terraform still determines that the subnet depends on the VPC. Once the VPC is created and the provider returns its ID, Terraform uses that ID to create the subnet.

This explains why you do not need to know every ID upfront to write declarative configuration. References in HCL provide both the value to pass and the dependency information for Terraform.

### Unknown Values Are Not Errors

An unknown value in a plan is normal when depending on the result of an operation that has not yet executed. It differs from a syntax error or configuration error.

Distinguish between:

- **Known value:** Terraform can determine the value during planning, such as a literal string or a provided variable.
- **Unknown value:** a value that will be returned by the provider or determined after a dependency completes.
- **Invalid reference:** the configuration references a nonexistent or invalid resource, data source, or attribute.

If an unknown attribute is used in another resource, Terraform can still plan the dependency. If an expression has an invalid attribute name or incompatible type, validate or plan may report an error.

## 5. Referencing Through Locals Preserves Dependencies

Local values help name expressions and avoid repeating logic. Putting a reference inside `locals` does not break the dependency relationship.

For example:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.40.0.0/16"
}

locals {
  application_vpc_id = aws_vpc.main.id
}

resource "aws_subnet" "app" {
  vpc_id     = local.application_vpc_id
  cidr_block = "10.40.1.0/24"
}
```

Even though the subnet references `local.application_vpc_id`, the local's expression in turn references `aws_vpc.main.id`. Terraform analyzes this reference chain and still infers that the subnet depends on the VPC.

Locals can be used to:

- Standardize names and tags.
- Collect attributes from other resources.
- Construct shared configuration objects.
- Reduce repeated expressions across multiple resources.
- Clarify the meaning of a value passed across multiple components.

A local value is not an independent resource and creates no provisioning operation. It is a value computed from an expression. Dependencies of resources using a local are inferred from the references inside that local's expression.

## 6. Dependencies Through Data Sources

Data sources are used to read information from a provider rather than directly creating a Terraform-managed resource. Data sources also participate in the dependency graph.

For example, a data source needs the ID of a newly created VPC:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.50.0.0/16"
}

data "aws_subnets" "in_vpc" {
  filter {
    name   = "vpc-id"
    values = [aws_vpc.main.id]
  }
}
```

The data source references `aws_vpc.main.id`, so Terraform knows the VPC is needed before executing the data source query. If the ID is only available after creating the VPC, reading the data source may be deferred to the apply stage.

When all arguments of a data source are already known and there are no pending dependencies, Terraform can typically read the data source during plan. If inputs depend on a resource being created or modified, Terraform may mark the data source result as unknown during plan and read it during apply.

Data sources are not a replacement for resources. Use a resource when you want Terraform to manage the object's lifecycle; use a data source when you need to query an existing object or external data.

## 7. Dependencies Between Modules via Outputs

A module can create resources and expose needed attributes via outputs. The calling module can reference those outputs to pass values to another module.

For example, a network module outputs a VPC ID:

```hcl
# modules/network/outputs.tf
output "vpc_id" {
  description = "ID of the VPC created by the module"
  value       = aws_vpc.main.id
}
```

The root module calls the network module and the application module:

```hcl
module "network" {
  source = "./modules/network"
}

module "application" {
  source = "./modules/application"

  vpc_id = module.network.vpc_id
}
```

In this example, `module.application` receives the value `module.network.vpc_id`. Because the network module's output depends on `aws_vpc.main.id`, Terraform infers that the application module needs the network module to finish creating the VPC before using that value.

Dependencies between modules are established through data passed via inputs and outputs. This approach clearly defines the module interface and makes inter-module relationships easy to read.

A module should expose the outputs actually required by calling modules. Avoid exposing all internal attributes when module consumers only need a few stable values.

## 8. Distinguishing Implicit Dependencies from depends_on

Terraform supports two ways of declaring dependency relationships:

- **Implicit dependency:** Terraform automatically infers it from references in expressions.
- **Explicit dependency:** the author explicitly declares it using the `depends_on` meta-argument.

When a resource uses an attribute of another resource, prefer a direct reference:

```hcl
resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.60.1.0/24"
}
```

The reference `aws_vpc.main.id` is already sufficient for Terraform to know the subnet depends on the VPC. There is no need to add:

```hcl
resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.60.1.0/24"
}
```

If you only wanted to declare an explicit relationship, `depends_on = [aws_vpc.main]` would go inside the resource body. In this example, it is redundant because `vpc_id` already directly references the VPC.

Conversely, there are operational relationships not reflected by values passed between resources. For example, a virtual machine needs to be created after an IAM policy has been attached to a role, yet the virtual machine configuration only references the instance profile. If no reference links the virtual machine to the policy attachment resource, Terraform will not automatically infer that relationship.

When a real dependency exists that cannot be expressed via an attribute, you can declare it explicitly. The full example below creates a role, attaches a policy, creates an instance profile, and requires the virtual machine to wait for the policy attachment to complete:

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

resource "aws_iam_role_policy_attachment" "app" {
  role       = aws_iam_role.app.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_instance_profile" "app" {
  name = "app-instance-profile"
  role = aws_iam_role.app.name
}

resource "aws_instance" "app" {
  ami                  = var.ami_id
  instance_type        = "t3.micro"
  iam_instance_profile = aws_iam_instance_profile.app.name

  depends_on = [
    aws_iam_role_policy_attachment.app
  ]
}
```

The example assumes the role policy attachment must complete before the virtual machine is created. The reference to the instance profile creates a dependency between the virtual machine and the profile; `depends_on` adds the operational relationship with the policy attachment.

Keep `depends_on` narrow in scope and only use it when the relationship cannot be expressed through data references. Overly broad explicit dependencies can cause Terraform to wait on unnecessary operations, reduce plan parallelism, and force some data source values to be read only during apply.

## 9. A Reference Does Not Guarantee Application Readiness

The dependency graph controls the order of operations Terraform executes through providers. It does not by itself guarantee that an external service is ready to serve application traffic.

For example, Terraform finishes creating a virtual machine and the provider returns success. That does not necessarily mean:

- The operating system has finished booting.
- The application has finished installing.
- The web process is listening on its port.
- DNS has updated and propagated to all resolvers.
- External services have finished synchronizing.

Referencing `aws_instance.app.id` in another resource only indicates that the resource needs the instance created from the provider's perspective. If you need to wait for the application to be ready, use health checks, readiness probes, deployment orchestration, or appropriate status checks.

Do not create a fake dependency merely to try to wait for a period of time. `depends_on` only orders operations among Terraform objects; it is not an application readiness verification mechanism.

## 10. When Does a Reference Fail to Create the Expected Dependency?

Terraform can only infer relationships when the configuration contains an expression referencing the relevant object. A plain text string containing an ID that looks like a resource does not automatically create a dependency.

For example:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.70.0.0/16"
}

resource "aws_subnet" "app" {
  # This is a fixed string, not referencing aws_vpc.main
  vpc_id     = "vpc-0123456789abcdef0"
  cidr_block = "10.70.1.0/24"
}
```

In this case, Terraform does not infer that the subnet depends on `aws_vpc.main`, because `vpc_id` is a literal string. The fact that the two values might point to the same VPC in the real environment is not represented in the configuration.

How to declare it with a clear dependency:

```hcl
resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.70.1.0/24"
}
```

Several other situations also deserve attention:

- Putting an ID in a comment does not create a dependency.
- Manually concatenating strings from a fixed ID does not create a dependency.
- Placing two resources next to each other in the same file does not create a dependency.
- Naming resources according to the same convention does not create a dependency.
- A variable receiving a literal ID does not tell Terraform which resource created that ID.

To have Terraform infer the relationship, pass the attribute via a reference expression, or declare `depends_on` if it is a hidden relationship that cannot be expressed with data.

## 11. Dependency Cycles and Cycle Errors

Terraform's dependency graph must have an acyclic structure (directed acyclic graph — DAG) so Terraform can determine an execution order.

If resource A needs an attribute of B, while B also needs an attribute of A, the configuration forms a dependency cycle. Terraform cannot find a valid creation order and will report a cycle error.

The hypothetical HCL example below illustrates a cyclic relationship. `example_service` is a representative resource name used to explain a dependency cycle, not an actual AWS provider resource:

```hcl
resource "example_service" "a" {
  peer_id = example_service.b.id
}

resource "example_service" "b" {
  peer_id = example_service.a.id
}
```

Graph:

```mermaid
flowchart LR
    A["example_service.a"] --> B["example_service.b"]
    B --> A
```

Both resources need each other's ID before creation. If the provider only assigns IDs after creation, Terraform cannot create either object first.

How to resolve this depends on the resource model:

- Split object creation and association into two separate resources if supported by the provider.
- Create one object first, then update the relationship using an association resource.
- Redesign the module interface so one side receives an existing ID.
- Use a single resource that manages the bidirectional relationship if the provider offers one.

Do not add `depends_on` to fix a cycle when references already form a loop. Adding explicit dependencies only adds edges to the graph and will not break the cycle.

## 12. Reading and Inspecting the Dependency Graph

You can view the dependency graph Terraform constructs with the command:

```bash
terraform graph
```

This command outputs the DOT representation of the graph. You can save the output to a file:

```bash
terraform graph > dependency.dot
```

If Graphviz is installed, you can generate an image:

```bash
dot -Tpng dependency.dot -o dependency.png
```

The actual graph may contain more nodes than the resources directly declared by the author, such as provider configurations, modules, outputs, or internal processing nodes. Therefore, when viewing the graph, focus on the edges related to the resources or modules you want to inspect rather than trying to read every node as an application architecture diagram.

You can use the following commands to validate the configuration and plan:

```bash
terraform fmt -recursive
terraform validate
terraform plan
terraform graph
```

- `terraform fmt` standardizes HCL formatting.
- `terraform validate` checks configuration validity.
- `terraform plan` shows planned changes and any values still unknown.
- `terraform graph` lets you inspect the dependencies Terraform inferred.

These commands serve different purposes. A syntactically valid configuration can still miss a business or operational dependency; therefore, review both expressions and the graph when deployment order matters.

## 13. Workflow for Designing Dependencies with Attribute References

When writing configurations for a system with multiple resources, you can follow this workflow:

1. List the required resources and input data.
2. Identify which attributes of earlier resources are used by later resources.
3. Declare resources according to the desired model; textual order does not dictate execution order.
4. Use attribute reference expressions instead of copying fixed IDs.
5. Use locals when you need to name or reuse expressions, while keeping references intact inside the local.
6. Use outputs and inputs to pass data between modules.
7. Identify operational relationships that cannot be represented with data; add `depends_on` only for those relationships.
8. Run validate, plan, and inspect the graph when necessary.
9. Review cycles, unknown values, and operations that may replace resources.
10. Review the plan before applying.

This workflow helps configurations express data flow and deployment order without having to manually maintain a list of resource creation commands.

## 14. Common Misconceptions

- **“Resources written earlier in a file are created first.”** Incorrect. Terraform determines order based on the dependency graph, not textual position.
- **“Only referencing an ID attribute creates a dependency.”** Incorrect. Referencing any attribute of another resource generally creates a dependency.
- **“Using locals loses the dependency.”** Incorrect. Terraform analyzes expressions inside locals and preserves reference relationships.
- **“Hardcoding an ID that matches a resource ID makes Terraform understand the relationship.”** Incorrect. A literal string does not indicate the origin of the ID.
- **“Terraform automatically recognizes every business relationship.”** Incorrect. Terraform infers relationships from references present in the configuration; hidden relationships must be explicitly declared when truly needed.
- **“depends_on guarantees the application is ready.”** Incorrect. It only controls Terraform's operation order, not service readiness.
- **“Adding depends_on fixes all cycle errors.”** Incorrect. Additional dependencies can make the graph more complex; cyclic relationships must be redesigned.

## 15. Takeaways

Attribute references are the natural way to create implicit dependencies in Terraform. When a resource uses an expression like `aws_vpc.main.id`, Terraform both obtains the value to pass and knows that resource must be processed first. This mechanism works across resources, data sources, locals, and module outputs.

Values may be unknown during plan while dependencies are still determined from the configuration. Use references instead of hardcoded IDs, pass data between modules via inputs/outputs, and only use `depends_on` when there is a real relationship that cannot be expressed through data. A clear dependency graph helps Terraform order operations, execute independent parts in parallel, and reduce errors caused by out-of-order deployments.
