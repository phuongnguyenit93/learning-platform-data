# Distinguishing Dependencies Among Resources, Data Sources, and Modules

Terraform builds a dependency graph from references and declarations in the configuration to determine which operations must execute first, which operations can run in parallel, and when a value can be read. Resources, data sources, and modules all participate in the graph, yet each plays a distinct role.

A resource describes an object whose lifecycle Terraform manages. A data source queries information from a system or existing objects. A module groups declarations into a unit of configuration with an input and output interface. Understanding these differences helps you predict plan/apply ordering, avoid redundant dependencies, and handle cases where Terraform defers data reads.

## 1. What Does the Dependency Graph Describe?

The dependency graph models required relationships among components in a Terraform run. A node can represent a resource, data source, module, provider configuration, or a related operation. An edge indicates that one component needs another component to be processed first.

For example, a subnet needs a VPC ID to be created. If the subnet configuration references **aws_vpc.main.id**, Terraform understands that the VPC must be ready before the subnet:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.70.0.0/16"
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.70.1.0/24"
}
~~~

The relationship can be represented as follows:

~~~mermaid
flowchart TD
    VPC["resource aws_vpc.main"] -->|"referenced id"| SUBNET["resource aws_subnet.application"]
~~~

In the diagram, the arrow goes from the component that must be processed first to the component that depends on it. Terraform uses the graph to sequence operations rather than relying simply on the order blocks appear in HCL files.

If two resources do not depend on each other, Terraform can execute their corresponding operations in parallel, within the configured parallelism limit. Thus, the graph not only determines order but also enables Terraform to take advantage of concurrent execution.

## 2. Dependencies Between Resources

Resources represent objects Terraform is responsible for managing, such as VPCs, subnets, security groups, virtual machines, or buckets. One resource can depend on another through an output attribute of that resource.

### 2.1. Implicit Dependencies via Attribute References

This is the preferred way to declare dependencies. When a resource argument references an attribute of another resource, Terraform automatically infers the dependency relationship.

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.70.0.0/16"
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.70.10.0/24"
}

resource "aws_security_group" "application" {
  name   = "application-sg"
  vpc_id = aws_vpc.main.id
}

resource "aws_instance" "application" {
  ami                    = var.ami_id
  instance_type          = "t3.micro"
  subnet_id              = aws_subnet.application.id
  vpc_security_group_ids = [aws_security_group.application.id]
}
~~~

The inferred relationships are:

- The subnet depends on the VPC via **aws_vpc.main.id**.
- The security group depends on the VPC via **aws_vpc.main.id**.
- The EC2 instance depends on the subnet via **aws_subnet.application.id**.
- The EC2 instance depends on the security group via **aws_security_group.application.id**.

Corresponding graph:

~~~mermaid
flowchart TD
    VPC["aws_vpc.main"] --> SUBNET["aws_subnet.application"]
    VPC --> SG["aws_security_group.application"]
    SUBNET --> EC2["aws_instance.application"]
    SG --> EC2
~~~

Terraform can create the VPC first, then create the subnet and security group. Only once both the subnet and security group are ready does the EC2 instance have all the values needed to be created.

References both supply data and express ordering relationships. Consequently, the configuration describes the reason for the dependency rather than merely forcing an execution order.

### 2.2. Explicit Dependencies with depends_on

There are cases where one resource must wait for another resource to finish without using any attribute of that resource. Terraform cannot infer this relationship from data, so you can declare **depends_on**.

For example, the application needs the IAM policy attachment to finish before creating the instance, even though the instance resource does not reference any attribute of the attachment:

~~~hcl
data "aws_iam_policy_document" "ec2_assume_role" {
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
  assume_role_policy = data.aws_iam_policy_document.ec2_assume_role.json
}

resource "aws_iam_role_policy_attachment" "application" {
  role       = aws_iam_role.application.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_instance_profile" "application" {
  name = "application-profile"
  role = aws_iam_role.application.name
}

resource "aws_instance" "application" {
  ami                  = var.ami_id
  instance_type        = "t3.micro"
  iam_instance_profile = aws_iam_instance_profile.application.name

  depends_on = [
    aws_iam_role_policy_attachment.application
  ]
}
~~~

The EC2 instance references the instance profile, so Terraform has already inferred a dependency on the role through the profile. However, referencing the profile does not express that the policy attachment must also finish before the instance is created. **depends_on** adds this exact missing operational relationship.

**depends_on** accepts a list of static references to resources or modules. Do not use it to replace attribute references. Whenever a dependency can be represented by a value that is actually used, use a direct reference.

### 2.3. Why Is an Overly Broad depends_on Disadvantageous?

An explicit dependency can force Terraform to wait on all operations of the referenced object, even when some operations do not directly affect the needed value. This can:

- Reduce the number of operations that can run in parallel.
- Force Terraform to wait until apply to read certain values.
- Cause more **known after apply** values to appear in the plan.
- Obscure the actual data relationships between resources.

Only add **depends_on** when there is a specific operational relationship that attribute references cannot express.

## 3. Dependencies Related to Data Sources

Data sources are used to query data from systems or existing objects. Unlike resources, declaring a data source does not instruct Terraform to create, update, or delete the queried object. Even so, a data source is still an element in the graph because its read result can serve as input to other resources or modules.

### 3.1. Resources Depending on Data Source Results

For example, an EC2 instance needs an AMI ID queried from AWS:

~~~hcl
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
  instance_type = "t3.micro"
}
~~~

The resource **aws_instance.web** uses the result **data.aws_ami.ubuntu.id**. Therefore, Terraform needs the data source result before it can fully determine the instance configuration.

Data and operation graph:

~~~mermaid
flowchart TD
    QUERY["data.aws_ami.ubuntu"] -->|"AMI id"| EC2["aws_instance.web"]
~~~

Data sources are normally read during the plan stage if query arguments are known and no pending dependencies are changing. In that case, the plan can display the specific AMI ID before apply.

### 3.2. Data Sources Depending on Resources

A data source may need a value produced by a resource. In that case, the data source references the resource's attribute in its query arguments.

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.70.0.0/16"
}

data "aws_subnets" "in_vpc" {
  filter {
    name   = "vpc-id"
    values = [aws_vpc.main.id]
  }
}
~~~

The data source **aws_subnets.in_vpc** needs the VPC ID created by **aws_vpc.main**. On the initial deployment, the VPC ID does not exist at plan time. Terraform may defer reading the data source until apply, after the VPC is created and the ID is available.

This is an important point when reading a plan: a data source may be marked as being read during apply or have attributes that are unknown before apply. That is not necessarily an error; it reflects the order in which data must be created before being queried.

### 3.3. When Does Terraform Read a Data Source During Plan vs. Apply?

Typically, Terraform reads a data source during plan when:

- All query arguments are already known.
- The data source does not depend on a resource being created or modified in the same plan.
- No explicit dependency forces the read operation to wait.

Terraform may defer reading until apply when:

- An argument of the data source depends on a value only available after a resource is created.
- The data source has a **depends_on** pointing to a resource changing in the plan.
- Another condition or reference prevents the read from being performed safely during plan.

For example:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.70.0.0/16"
}

data "aws_subnets" "in_vpc" {
  filter {
    name   = "vpc-id"
    values = [aws_vpc.main.id]
  }
}
~~~

Here, the reference **aws_vpc.main.id** already creates an implicit dependency. Because the VPC ID only exists after the VPC is created, Terraform can defer reading the data source until apply. There is no need to add **depends_on** because the data relationship already fully expresses the required order.

### 3.4. Data Sources Can Also Use depends_on

Data sources support the **depends_on** meta-argument. It may be needed when reading data must wait for another change even though query arguments do not directly reference an attribute of that resource.

For example, after creating a subnet, the configuration needs to query the subnet list by tag. The data source uses a static filter and thus does not reference an attribute of the resource; **depends_on** indicates that the subnet must be created before querying:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.70.0.0/16"
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.70.20.0/24"

  tags = {
    Name = "application-subnet"
  }
}

data "aws_subnets" "application" {
  depends_on = [
    aws_subnet.application
  ]

  filter {
    name   = "tag:Name"
    values = ["application-subnet"]
  }
}
~~~

Here the data source waits for the subnet resource to finish before querying by tag. In real configurations, only set **depends_on** if the read operation genuinely needs to wait for a related change. Do not add dependencies to a data source just because you want blocks to run in textual order.

## 4. Dependencies Related to Modules

A module is a collection of Terraform files in a directory. The root module or another module can call that module via a **module** block. Modules help group resources, data sources, variables, and outputs into a unit with a clear interface.

A module is not an independent cloud resource. When we say one module depends on another module, it means the resources or data sources inside the calling module need results from or must wait for components of the called module.

### 4.1. Inter-Module Dependencies via Outputs

The most common way to express a dependency between two modules is for the later module to reference an output of the earlier module.

The network module exposes a VPC ID:

~~~hcl
# modules/network/outputs.tf
output "vpc_id" {
  description = "Created VPC ID"
  value       = aws_vpc.main.id
}
~~~

The root module calls the network module and passes the output to the compute module:

~~~hcl
module "network" {
  source = "./modules/network"
}

module "compute" {
  source = "./modules/compute"
  vpc_id = module.network.vpc_id
}
~~~

Module **compute** needs the value **module.network.vpc_id** to configure its internal resources. Terraform understands that this value depends on the VPC managed by the network module.

Graph at the module and resource levels:

~~~mermaid
flowchart TD
    N["module.network"] -->|"output vpc_id"| C["module.compute"]
    V["aws_vpc.main in network"] --> N
    C --> I["compute resource using vpc_id"]
~~~

Output references clearly express the data exchanged between two modules. They also tell Terraform which part of a module is used to produce the input value for the next module.

### 4.2. Root Module Resources Depending on Module Outputs

Two modules are not required to form a module dependency. A resource in the root module can consume an output of a child module:

~~~hcl
module "network" {
  source = "./modules/network"
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.micro"
  subnet_id     = module.network.private_subnet_id
}
~~~

The resource **aws_instance.application** depends on the output **private_subnet_id**. Terraform will wait for the operations inside the network module required to produce that output.

This is better than having the root module guess internal resource addresses inside a child module. Outputs form a public interface, allowing a module to change its internal implementation without forcing calling modules to know the details.

### 4.3. Module Dependencies with depends_on

Module blocks support **depends_on**. It can be used when an entire module must wait for another resource or module to complete, without any output being used directly to express that relationship.

~~~hcl
module "network" {
  source = "./modules/network"
}

module "application" {
  source = "./modules/application"

  depends_on = [
    module.network
  ]
}
~~~

This declaration creates an explicit dependency from the application module to the network module. Terraform may have to wait for the network module's operations before processing resources and data sources inside application.

A module dependency has a broader scope than a specific output reference. It can cause many data sources in the application module to be deferred to apply and make the plan less deterministic. If the application module only needs a VPC ID or subnet ID, pass that output through an input to describe the relationship more precisely.

### 4.4. Child Modules Can Use Multiple Other Modules

A module can call multiple child modules and connect them via outputs:

~~~hcl
module "network" {
  source = "./network"
}

module "database" {
  source = "./database"
  subnet_ids = module.network.database_subnet_ids
}

module "application" {
  source   = "./application"
  subnet_id = module.network.application_subnet_id
  db_endpoint = module.database.endpoint
}
~~~

In this example, database depends on the subnet output from network; application depends on the subnet from network and the endpoint from database. Terraform can infer the relationships from the inputs passed into the modules.

Graph at the module level:

~~~mermaid
flowchart TD
    NETWORK["module.network"] --> DATABASE["module.database"]
    NETWORK --> APP["module.application"]
    DATABASE --> APP
~~~

The application module must wait for both network and database to provide the needed outputs. Network can be processed before database and application; some independent operations in database and application can run in parallel if there are no other data relationships.

## 5. Comparing Resource, Data Source, and Module Dependencies

The three configuration constructs participate in the graph in different ways:

| Component | Role in the Graph | Common Way to Express Dependencies | Primary Impact |
|---|---|---|---|
| Resource | Manages the lifecycle of an infrastructure object | Referencing another resource's attribute; **depends_on** when needed | Determines order of creation, update, replacement, and deletion |
| Data source | Reads data from a system or existing object | Referencing attributes in query arguments; **depends_on** when needed | Determines when data is read and when results become known |
| Module | Groups resources/data sources into a configuration unit | Passing outputs into another module's inputs; **depends_on** on the module block when needed | Coordinates dependencies across components inside modules |

Some typical scenarios:

| Relationship | Example | Result |
|---|---|---|
| Resource → resource | Subnet references VPC ID | VPC is processed before subnet |
| Data source → resource | EC2 uses AMI ID from data source | AMI is read before EC2 needs the value |
| Resource → data source | Data source filters by ID of a new resource | Data source may be read after the resource finishes creating |
| Module → module | Compute module receives VPC ID from network module | Network module supplies output before compute uses it |
| Module → root resource | Root resource receives subnet ID from child module | Root resource waits for module output |
| Explicit dependency | Block has **depends_on** | Terraform waits for the specified component even without a data reference |

Arrows in the table indicate the component that provides data or must be processed first. You need to inspect exact expressions to determine dependency direction, because seeing two blocks next to each other in a file is not enough to conclude they have a relationship.

## 6. How Do Dependencies Affect the Plan?

The plan shows proposed changes and values Terraform cannot yet know at planning time. Dependency relationships determine when Terraform can read a data source or determine resource attributes.

### 6.1. Values Known During Plan

If a data source has sufficient inputs and does not have to wait for a changing resource, Terraform can read it during plan:

~~~hcl
data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"]

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd/ubuntu-jammy-22.04-amd64-server-*"]
  }
}
~~~

If the query succeeds, the plan can show the specific AMI ID. Resources using that ID can be planned with a known value.

### 6.2. Values Known Only After Apply

If a data source needs a newly created resource, Terraform cannot read the data before that resource has an ID:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.70.0.0/16"
}

data "aws_subnets" "in_vpc" {
  filter {
    name   = "vpc-id"
    values = [aws_vpc.main.id]
  }
}
~~~

In the plan, Terraform may mark the data source as to be read during apply and its attributes as unknown. After the VPC is created, the provider reads the matching subnet list and subsequent steps use the result.

### 6.3. depends_on Can Make Plans Less Specific

A **depends_on** at the module or data source level can force Terraform to wait on more operations than necessary. Then a data source that could otherwise be read during plan is deferred because Terraform cannot be certain the data is unaffected by the pending operations.

If a plan has an unusual number of **known after apply** values, inspect explicit dependencies, especially **depends_on** on module blocks. Replace broad dependencies with specific output passing whenever possible.

## 7. Dependencies During Destroy

The dependency graph also determines deletion order. If a subnet depends on a VPC, Terraform must delete the subnet before deleting the VPC. If an EC2 instance depends on a subnet and security group, instances need to be processed before the foundational components they use.

Given the relationship:

~~~mermaid
flowchart TD
    VPC["VPC"] --> SUBNET["Subnet"]
    SUBNET --> EC2["EC2 instance"]
~~~

Creation order is VPC, subnet, EC2. Destruction order proceeds in the opposite direction: EC2, subnet, VPC.

A data source does not have an object create/delete lifecycle like a resource. It can be re-read when needed, but Terraform does not delete the object queried by a data source during destroy.

A module is also not a single cloud resource to delete. During destroy, Terraform processes resources inside the module according to the dependency graph, in the reverse order of the corresponding creation operations.

## 8. Identifying Dependency Cycles

The dependency graph must be sortable into a valid order. If A needs B before executing, while B also needs A before executing, the configuration creates a dependency cycle.

Illustrative example:

~~~hcl
resource "example_resource" "a" {
  peer_id = example_resource.b.id
}

resource "example_resource" "b" {
  peer_id = example_resource.a.id
}
~~~

Each resource needs the other resource's ID to be created. If the provider has no mechanism allowing creation first and updating later, Terraform cannot find a valid order and reports a cycle error.

When encountering a cycle error:

1. Read the list of addresses named in the error message.
2. Identify which references create dependency edges.
3. Check whether **depends_on** is declared redundantly or creates a cycle.
4. See whether operations can be split into separate steps or resources to eliminate the cycle.
5. If the API supports creating first with a temporary value and updating later, redesign the configuration according to the provider's capabilities.

Do not delete references or add arbitrary conditions to make the cycle error disappear. Preserve correct data relationships and ensure resources remain validly configured.

## 9. Observing the Graph with terraform graph

You can use the **terraform graph** command to export the dependency graph in DOT format:

~~~bash
terraform graph
~~~

To view the graph of a plan:

~~~bash
terraform graph -type=plan
~~~

The output is DOT text. You can use Graphviz to convert it into an image:

~~~bash
terraform graph -type=plan | dot -Tsvg -o dependency-graph.svg
~~~

The image helps inspect the nodes Terraform puts into the graph and their ordering relationships. For large modules, the graph may contain many internal nodes and be hard to read; focus on the resource addresses or modules related to the change under review.

You can combine it with verification commands:

~~~bash
terraform validate
terraform plan
terraform graph -type=plan
~~~

Validate checks configuration; plan shows proposed changes; graph helps observe the dependency relationships Terraform constructs. These three tools answer different questions and complement one another.

## 10. Common Mistakes When Designing Dependencies

### Relying on Block Order in Files

Terraform does not guarantee that blocks declared earlier will execute first. Use attribute references or **depends_on** when there is a real ordering relationship.

### Adding depends_on Despite Existing References

If a resource already uses **aws_vpc.main.id**, the dependency on the VPC has already been inferred. Adding **depends_on = [aws_vpc.main]** usually brings no benefit and can add noise to the configuration.

### Using Overly Broad Module-Level depends_on

A module dependency can affect every resource and data source inside the calling module. If only one output is needed, pass the output through an input so Terraform infers a more accurate relationship.

### Assuming Data Sources Are Always Read Before Apply

A data source can be deferred if its arguments depend on a resource not yet created or have an explicit dependency on a pending change. Read the messages in the plan to know when a data source is read.

### Confusing a Module with a Resource

A module is a scope for organizing configuration. The resources inside the module represent infrastructure objects. Module dependencies are typically expressed through inputs/outputs or **depends_on** on the module block.

### Creating Dependency Cycles Between Resources or Modules

Bidirectional references or crossed explicit dependencies can create a cycle. Redesign the data flow and separate operations if necessary.

### Using Dependencies as a Substitute for Application Readiness Checks

Terraform dependencies primarily coordinate the order of infrastructure management operations. That a resource has been created does not always mean the service inside it is ready to serve requests. If readiness checks are needed, use health checks, provisioners only when truly appropriate, or dedicated deployment/testing mechanisms.

## 11. Principles for Designing Understandable Graphs

- Express dependencies with attribute references whenever actual data is passed.
- Use outputs as the interface between modules; avoid directly referencing internal details of child modules.
- Only use **depends_on** when an ordering relationship cannot be expressed with data.
- Keep dependency scopes narrow so independent operations can still run in parallel.
- Inspect data sources deferred to apply and identify the cause.
- Avoid circular dependencies; split resources or configuration phases if required by the API.
- Read the plan before apply and check creation, replacement, and deletion order.
- Use **terraform graph** when inspecting complex relationships.
- Distinguish resource creation order from readiness of services running inside resources.

## 12. Takeaways

Resources referencing other resources create implicit dependencies through attributes and determine lifecycle management order. Data sources are read operations; they can be read during plan when input data is known, or deferred to apply when waiting on resources or other dependencies. Modules group configuration components; outputs passing data between modules usually create precise dependency relationships, whereas **depends_on** on a module block creates a broader dependency.

When analyzing a graph, ask which component supplies data, which component needs that data, whether the data is known at plan time or only after apply, and whether the dependency scope is broader than necessary. Answering these questions keeps Terraform configurations clear in execution order, predictable in plans, and free of redundant dependencies.
