# Combining Multiple Resources to Describe an Infrastructure Component

Terraform describes infrastructure using declarative blocks. A real-world infrastructure component usually consists of multiple interrelated resources: a server needs a subnet and security group; a subnet belongs to a VPC; outbound Internet access needs an internet gateway, route table, and association. When resources are combined into a unified configuration, Terraform can build a dependency graph, determine the order to create and update resources, and present changes in a deployment plan.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, a resource is the unit for declaring and managing resources on the target platform. This lesson belongs to the **Resources and Data Sources** chapter and focuses on combining multiple resources to describe a complete infrastructure component, expressing relationships between them, and inspecting the plan before applying.

## 1. From individual resources to an infrastructure component

A resource block describes one object that a provider can create, read, update, or delete. For example, on AWS, `aws_vpc` describes a virtual network, `aws_subnet` describes a subnet, `aws_security_group` describes a group of network rules, and `aws_instance` describes an EC2 virtual machine.

An application server may require the following components:

| Component | Illustrative resource | Role |
|---|---|---|
| Virtual network | `aws_vpc` | Creates a private network scope |
| Subnet | `aws_subnet` | Places resources in an address range and Availability Zone |
| Internet gateway | `aws_internet_gateway` | Connects the VPC to the Internet |
| Route table | `aws_route_table`, `aws_route` | Defines network traffic paths |
| Route association | `aws_route_table_association` | Attaches the route table to a subnet |
| Security group | `aws_security_group` and rules | Controls inbound and outbound traffic |
| Server | `aws_instance` | Runs the application workload |

These resources can be declared across multiple `.tf` files within the same module. Terraform merges them into a single configuration; filenames such as `network.tf`, `compute.tf`, or `security.tf` simply organize the source code.

A well-described infrastructure component should clearly express:

- Which resources belong to that component.
- Which resources each resource depends on.
- How identifier values such as VPC ID, subnet ID, and security group ID are passed along.
- Which parameters the user must supply.
- Which results need to be published to other modules or operators.

## 2. Resource blocks and resource addresses

Basic syntax of a resource:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.40.0.0/16"

  tags = {
    Name = "sample-main-vpc"
  }
}
```

Where:

- `resource` declares a resource managed by Terraform.
- `aws_vpc` is the resource type provided by the AWS provider.
- `main` is the local identifier name in the module.
- The block body contains the resource's configuration attributes.

The resource address in the root module is `aws_vpc.main`. If the resource is inside a child module, the full address may look like `module.network.aws_vpc.main`. This address enables Terraform to identify the object in state and in change plans.

Local identifier names should describe their role, such as `main`, `public`, `web`, or `logs`. Avoid cryptic names or duplicates within the same module. Resource types depend on the provider; the same infrastructure concept can be declared differently across AWS, Azure, Google Cloud, and other platforms.

## 3. Relationships between resources form a dependency graph

Terraform analyzes references in the configuration to build a dependency graph. When one resource uses an attribute of another resource, Terraform understands that the referenced resource must be ready before completing the dependent operation.

Example:

```hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "public" {
  vpc_id     = aws_vpc.main.id
  cidr_block = var.public_subnet_cidr
}
```

`aws_subnet.public` references `aws_vpc.main.id`, so Terraform knows the subnet depends on the VPC. You do not need to manually specify creation order using file numbering or block ordering in code.

The dependency graph of the sample network component can be visualized as follows:

```mermaid
flowchart TD
    VPC["aws_vpc.main"]
    SUBNET["aws_subnet.public"]
    IGW["aws_internet_gateway.main"]
    RT["aws_route_table.public"]
    ROUTE["aws_route.default"]
    ASSOC["aws_route_table_association.public"]
    SG["aws_security_group.web"]
    RULE["Ingress / egress rules"]
    EC2["aws_instance.web"]

    VPC --> SUBNET
    VPC --> IGW
    VPC --> RT
    IGW --> ROUTE
    RT --> ROUTE
    SUBNET --> ASSOC
    RT --> ASSOC
    VPC --> SG
    SG --> RULE
    SUBNET --> EC2
    SG --> EC2
    ROUTE -. "additional operational dependency" .-> EC2
    ASSOC -. "additional operational dependency" .-> EC2
```

The arrows show the required relationships in the example. Some dependencies are expressed via attribute references; some operational dependencies may not appear directly in expressions and must be considered separately.

### 3.1. Implicit dependencies via references

This is the preferred way to express relationships. For example, a subnet needs a VPC ID:

```hcl
resource "aws_subnet" "public" {
  vpc_id            = aws_vpc.main.id
  cidr_block        = var.public_subnet_cidr
  availability_zone = data.aws_availability_zones.available.names[0]
}
```

Referencing `aws_vpc.main.id` creates a dependency edge from the VPC to the subnet. Terraform can create the VPC first, retrieve its ID, and use that ID when creating the subnet.

References also make configurations flexible. If the VPC is replaced or its ID changes, Terraform re-evaluates resources using that ID and plans accordingly.

### 3.2. Explicit dependencies with depends_on

There are cases where two resources have an operational relationship, yet the dependent resource does not directly reference an attribute of the other. In those situations, you can use `depends_on` to declare an explicit dependency.

For instance, the server references the subnet and security group directly, but does not directly reference the route table association. If the deployment goal requires the association to complete before creating the server, you can declare:

```hcl
resource "aws_instance" "web" {
  ami                         = data.aws_ami.ubuntu.id
  instance_type               = var.instance_type
  subnet_id                   = aws_subnet.public.id
  vpc_security_group_ids      = [aws_security_group.web.id]
  associate_public_ip_address = true

  depends_on = [
    aws_route.default,
    aws_route_table_association.public,
  ]
}
```

`depends_on` instructs Terraform to complete the route and association before executing the instance resource. These are operational conditions of the network path that are not represented by direct attributes on the instance. Only add explicit dependencies when a genuine relationship exists that Terraform cannot infer from references. Overusing `depends_on` can make the graph harder to understand and limit parallel execution.

## 4. Distinguishing resources and data sources when composing components

A resource manages the lifecycle of an infrastructure object. A data source reads information from an existing object or service that the configuration needs to consult.

For example, a module might create a new VPC while reading the list of available Availability Zones from AWS:

```hcl
data "aws_availability_zones" "available" {
  state = "available"
}
```

And then use the result to select an Availability Zone for the subnet:

```hcl
resource "aws_subnet" "public" {
  vpc_id            = aws_vpc.main.id
  cidr_block        = var.public_subnet_cidr
  availability_zone = data.aws_availability_zones.available.names[0]
}
```

The syntax for referencing a data source is `data.<data_source_type>.<name>.<attribute>`. A data source does not create or own the read object; it queries the information needed to configure resources.

Another example is looking up an existing AMI by filter instead of hard-coding the image ID:

```hcl
data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"]

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*"]
  }

  filter {
    name   = "architecture"
    values = ["x86_64"]
  }

  filter {
    name   = "virtualization-type"
    values = ["hvm"]
  }
}
```

The server resource can use the AMI ID returned by the data source:

```hcl
resource "aws_instance" "web" {
  ami           = data.aws_ami.ubuntu.id
  instance_type = var.instance_type
}
```

The filters above illustrate finding an Ubuntu 24.04 x86_64 image published by the official image owner. Results depend on the region, query time, and image availability. When repeatable deployments with immutable images are required, pass an approved AMI ID via an input variable or control lookup results through your team's workflow.

Data sources are typically read during the plan phase if query parameters are known. If a query depends on values only available after apply, Terraform can defer reading until the apply phase. Read data is recorded in state for Terraform to use during evaluation.

## 5. Comprehensive example: public network and application server

The example below combines multiple resources into an infrastructure component consisting of a VPC, public subnet, Internet Gateway, route table, security group, and EC2 instance. Data sources supply the Availability Zone and AMI. The example uses the AWS provider; valid AWS credentials and permissions to create the corresponding resources are required.

### 5.1. File structure

You can organize the module as follows:

```text
terraform-web/
├── versions.tf
├── providers.tf
├── variables.tf
├── data-sources.tf
├── locals.tf
├── network.tf
├── security.tf
├── compute.tf
└── outputs.tf
```

Terraform reads all `.tf` files in the same module as a single unified configuration. Splitting files by function helps readers find sections easily, without creating separate execution boundaries.

### 5.2. Declaring Terraform and provider

File `versions.tf`:

```hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 7.0"
    }
  }
}
```

File `providers.tf`:

```hcl
provider "aws" {
  region = var.region
}
```

Provider constraints help teams control compatible version ranges. The `.terraform.lock.hcl` file generated by `terraform init` should be committed to record the verified provider selection and checksums.

### 5.3. Declaring input variables

File `variables.tf`:

```hcl
variable "region" {
  type        = string
  description = "AWS region used by this example"
  default     = "ap-southeast-1"
}

variable "project_name" {
  type        = string
  description = "Short identifier used in resource names"
  default     = "sample-web"
}

variable "environment" {
  type        = string
  description = "Deployment environment"
  default     = "development"
}

variable "vpc_cidr" {
  type        = string
  description = "IPv4 CIDR block for the VPC"
  default     = "10.40.0.0/16"
}

variable "public_subnet_cidr" {
  type        = string
  description = "IPv4 CIDR block for the public subnet"
  default     = "10.40.1.0/24"
}

variable "http_ingress_cidr" {
  type        = string
  description = "IPv4 CIDR range allowed to reach the web server over HTTP"

  validation {
    condition     = can(cidrnetmask(var.http_ingress_cidr))
    error_message = "http_ingress_cidr must be a valid IPv4 CIDR block."
  }
}

variable "instance_type" {
  type        = string
  description = "EC2 instance type"
  default     = "t3.micro"
}
```

`http_ingress_cidr` has no default so the deployer must specify the allowed network range. In real environments, choose a CIDR matching your access policy; do not open administrative ports to the entire Internet.

### 5.4. Reading platform data and standardizing names and tags

File `data-sources.tf`:

```hcl
data "aws_availability_zones" "available" {
  state = "available"
}

data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"]

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*"]
  }

  filter {
    name   = "architecture"
    values = ["x86_64"]
  }

  filter {
    name   = "virtualization-type"
    values = ["hvm"]
  }
}
```

File `locals.tf`:

```hcl
locals {
  name_prefix = format(
    "%s-%s",
    var.project_name,
    var.environment
  )

  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}
```

Data sources read existing platform information. Local values standardize names and tags shared across resources. Together, these two parts avoid repeating expressions and reduce discrepancies between resources in the same infrastructure component.

### 5.5. Creating the VPC, subnet, and Internet route

File `network.tf`:

```hcl
resource "aws_vpc" "main" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = merge(local.common_tags, {
    Name = format("%s-vpc", local.name_prefix)
  })
}

resource "aws_subnet" "public" {
  vpc_id                  = aws_vpc.main.id
  cidr_block              = var.public_subnet_cidr
  availability_zone       = data.aws_availability_zones.available.names[0]
  map_public_ip_on_launch = true

  tags = merge(local.common_tags, {
    Name = format("%s-public-subnet", local.name_prefix)
  })
}

resource "aws_internet_gateway" "main" {
  vpc_id = aws_vpc.main.id

  tags = merge(local.common_tags, {
    Name = format("%s-igw", local.name_prefix)
  })
}

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.main.id

  tags = merge(local.common_tags, {
    Name = format("%s-public-rt", local.name_prefix)
  })
}

resource "aws_route" "default" {
  route_table_id         = aws_route_table.public.id
  destination_cidr_block = "0.0.0.0/0"
  gateway_id             = aws_internet_gateway.main.id
}

resource "aws_route_table_association" "public" {
  subnet_id      = aws_subnet.public.id
  route_table_id = aws_route_table.public.id
}
```

Relationships are expressed through references:

- The subnet, Internet Gateway, and route table all reference `aws_vpc.main.id`, so they depend on the VPC.
- The route references the route table ID and internet gateway ID, so it depends on both.
- The association references the subnet ID and route table ID, so Terraform creates the subnet and route table before attaching the association.

The `0.0.0.0/0` route sends IPv4 traffic that does not match a more specific route through the Internet Gateway. A subnet with this route is commonly called a public subnet; public IP assignment for instances and security group rules still must be configured separately.

### 5.6. Creating the security group and traffic rules

File `security.tf`:

```hcl
resource "aws_security_group" "web" {
  name        = format("%s-web", local.name_prefix)
  description = "Allow approved HTTP ingress to the web instance"
  vpc_id      = aws_vpc.main.id

  tags = merge(local.common_tags, {
    Name = format("%s-web-sg", local.name_prefix)
  })
}

resource "aws_vpc_security_group_ingress_rule" "http" {
  security_group_id = aws_security_group.web.id
  description       = "HTTP from the approved IPv4 range"
  cidr_ipv4         = var.http_ingress_cidr
  from_port         = 80
  to_port           = 80
  ip_protocol       = "tcp"
}

resource "aws_vpc_security_group_egress_rule" "outbound" {
  security_group_id = aws_security_group.web.id
  description       = "Outbound IPv4 traffic"
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "-1"
}
```

The security group belongs to the VPC and the rules reference the security group ID. The ingress rule allows HTTP on port 80 only from the provided CIDR. The egress rule in the example allows outbound IPv4 traffic; real environments can restrict destinations and protocols as needed.

Separating each rule into its own resource allows managing each rule independently and avoids mixing multiple rule management mechanisms on the same security group. Do not declare equivalent rules simultaneously using multiple mechanisms if they can conflict over ownership.

### 5.7. Creating the server and expressing operational dependencies

File `compute.tf`:

```hcl
resource "aws_instance" "web" {
  ami                         = data.aws_ami.ubuntu.id
  instance_type               = var.instance_type
  subnet_id                   = aws_subnet.public.id
  vpc_security_group_ids      = [aws_security_group.web.id]
  associate_public_ip_address = true

  tags = merge(local.common_tags, {
    Name = format("%s-web", local.name_prefix)
  })

  depends_on = [
    aws_route_table_association.public
  ]
}
```

The instance references the AMI data source, subnet, and security group, so Terraform infers those dependencies. `depends_on` adds a requirement to wait for the default route and route table association to finish before creating the instance, since those network conditions are not represented by direct attributes on the instance.

The example does not yet install an application or configure a web server inside the machine. You can add user data, a custom image, or another deployment resource depending on your practice goals. Do not equate creating an EC2 instance with the application being ready to serve traffic.

### 5.8. Publishing necessary information

File `outputs.tf`:

```hcl
output "vpc_id" {
  description = "ID of the VPC created by this module"
  value       = aws_vpc.main.id
}

output "public_subnet_id" {
  description = "ID of the public subnet"
  value       = aws_subnet.public.id
}

output "web_instance_id" {
  description = "ID of the web EC2 instance"
  value       = aws_instance.web.id
}

output "web_public_ip" {
  description = "Public IPv4 address assigned to the web instance"
  value       = aws_instance.web.public_ip
}
```

Outputs publish identifiers and results needed after deployment. If this module is called from a parent module, the parent module can reference outputs via `module.<module_name>.<output_name>`. You do not need to publish every attribute of every resource; only expose the output interface required for integration.

## 6. Validating configuration and reading the dependency graph

After creating the files, run these commands from the root module directory:

```shell
terraform fmt -recursive
terraform init
terraform validate
terraform plan -var="http_ingress_cidr=203.0.113.10/32"
```

The CIDR `203.0.113.10/32` in the command is an address reserved for documentation and illustration; replace it with the address or network range permitted in your actual environment. Do not use this example address as a real traffic source.

Each command has a distinct purpose:

| Command | Purpose |
|---|---|
| `terraform fmt -recursive` | Standardize formatting of configuration files |
| `terraform init` | Initialize the working directory and download providers/modules |
| `terraform validate` | Check configuration structure and validity |
| `terraform plan` | Compute and display proposed changes |

You can export the dependency graph with:

```shell
terraform graph
```

The command returns a graph representation in DOT format. You can save the output to a file and use a DOT-capable tool to visualize it. When reading the graph, focus on key relationships: VPC before subnet, gateway, and route table; route table and gateway before route; subnet and route table before association; subnet and security group before instance.

A good plan should be reviewed to verify:

- Which resources will be created, modified in place, or replaced.
- Which resources might be deleted.
- Whether CIDRs, routes, network ports, and access permissions match expectations.
- Whether data sources selected the right Availability Zone and AMI.
- Whether output values meet integration needs.
- That there are no changes outside the scope of the component being deployed.

Only run `terraform apply` after reviewing the plan and having authorization to make changes. For important environments, save the plan, review it per team process, and apply the exact approved plan.

## 7. Managing multiple resources in a controlled way

### 7.1. Using count or for_each for multiple resources of the same type

If you need to create multiple resources with similar structure, use `for_each` or `count` rather than duplicating blocks. `for_each` fits when each object has a stable identifier key; `count` fits when quantity is an index and element position makes sense.

Example:

```hcl
variable "subnet_definitions" {
  type = map(object({
    cidr_block        = string
    availability_zone = string
  }))

  description = "Subnet definitions keyed by a stable subnet name"
}

resource "aws_subnet" "private" {
  for_each = var.subnet_definitions

  vpc_id            = aws_vpc.main.id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.availability_zone

  tags = merge(local.common_tags, {
    Name = each.key
  })
}
```

Each map entry creates a resource instance with an address like `aws_subnet.private["app-a"]`. Using stable keys helps Terraform recognize the right resource when adding or removing an entry. If you change a key, Terraform may treat it as a different instance and propose replacing the corresponding resource address.

### 7.2. Avoiding conflicts between resources managing the same object

Each real-world resource should have one clear management address in state. Do not declare two independent resources attempting to manage the same remote object, because state and update operations will conflict.

With AWS security groups, choose a consistent way to manage rules. This example uses standalone rule resources `aws_vpc_security_group_ingress_rule` and `aws_vpc_security_group_egress_rule`; do not add the same rules using inline `ingress` or `egress` blocks inside `aws_security_group`.

When you need to bring an existing resource into Terraform, use the proper import workflow instead of creating a new resource block and expecting Terraform to recognize that resource automatically. Importing binds the remote object to a resource address in state; afterward, adjust the configuration to reflect the desired state.

### 7.3. Structural changes can cause resource replacement

Not every attribute can be updated in place. Some changes cause the provider to require resource replacement. In that case, the plan usually displays destroy/create or create/destroy actions depending on rules and lifecycle settings.

Before applying, check:

- Which resource address is being replaced.
- Which attribute triggers the replacement.
- Which dependent resources may also be affected.
- Potential data loss or service disruption.
- Data protection measures and recovery options.

Do not apply `create_before_destroy` mechanically. This lifecycle rule can reduce downtime in some scenarios, but not every resource allows two objects with the same name or identifier to exist simultaneously.

## 8. Common errors when combining multiple resources

| Symptom | Common cause | Resolution |
|---|---|---|
| Resource cannot find referenced attribute | Wrong resource type, identifier name, or attribute | Check provider schema and resource address |
| Subnet creation fails | CIDR not within VPC, overlapping, or invalid Availability Zone | Check network ranges, availability zones, and region |
| Route cannot be created | Gateway or route table not in the same VPC, or wrong ID referenced | Check relationships between VPC, gateway, and route table |
| Instance lacks expected connectivity | Missing route, public IP, proper rule, or association | Inspect the entire network path and security group |
| Terraform reports a dependency cycle | Resources reference each other forming a circular dependency | Split configuration and eliminate circular references |
| Data source returns no results | Filter mismatch or data absent in region | Verify filters, owner, region, and read permissions |
| Plan proposes replacing many resources | Immutable attribute changed or resource address changed | Read the replacement reason and assess cascading impact |
| Multiple blocks manage the same rule | Mixing inline rules and standalone rules | Choose one consistent management mechanism |

When an error occurs, read the first error message and trace the dependency graph. One failing resource can prevent multiple dependent resources from continuing, though the root cause usually lies in a foundational resource or earlier input value.

## 9. Principles for designing an infrastructure component

- Organize resources by infrastructure role, such as network, security, and compute.
- Use attribute references to express direct dependencies; only use `depends_on` for genuinely necessary hidden relationships.
- Use data sources to look up existing data, and resources to manage object lifecycles.
- Use local values to standardize names, tags, and shared expressions.
- Use input variables for decisions the deployer needs to control.
- Use output values to publish identifiers or results needed for integration.
- Keep state management consistent; never let multiple resources own the same remote object.
- Review plans to catch unexpected replacements, deletions, or broadened access permissions.
- Validate configurations with `terraform fmt`, `terraform validate`, `terraform plan`, and inspect the graph when analyzing dependencies.

## Checklist

- [ ] Identified the infrastructure component and listed required resources.
- [ ] Each resource has a meaningful, unique identifier name within the module.
- [ ] Relationships between resources are expressed via attribute references.
- [ ] `depends_on` is only used for hidden dependencies with a specific reason.
- [ ] Data sources are used to read existing data, not confused with creating new resources.
- [ ] CIDRs, routes, subnets, and security group rules match the network design.
- [ ] No two resources manage the same object or rule.
- [ ] Outputs only publish information needed by parent modules or operators.
- [ ] Dependency graph contains no dependency cycles.
- [ ] Plan has been reviewed before apply.

## References

- [Terraform Language: Resources](https://developer.hashicorp.com/terraform/language/resources)
- [Terraform Language: Data Sources](https://developer.hashicorp.com/terraform/language/data-sources)
- [Terraform Language: Meta-Arguments — depends_on](https://developer.hashicorp.com/terraform/language/meta-arguments/depends_on)
- [Terraform CLI: graph](https://developer.hashicorp.com/terraform/cli/commands/graph)
- [AWS Provider: VPC](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/vpc)
- [AWS Provider: EC2 Instance](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/instance)
