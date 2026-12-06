# Roles of Terraform Core, Providers, Resources, Data Sources, and Modules

Terraform is an Infrastructure as Code (IaC) tool. Instead of manually creating each server, network, or resource, operators describe the desired state using HCL (HashiCorp Configuration Language). Terraform reads the configuration, determines the changes required, and calls target systems to bring infrastructure to that state.

To understand a Terraform configuration, you need to distinguish five components that commonly appear together:

- **Terraform Core** orchestrates configuration parsing, plan generation, state management, and change execution.
- **Provider** connects Terraform to the API of a platform or service.
- **Resource** describes an object that Terraform is responsible for creating and managing throughout its lifecycle.
- **Data source** queries information from an existing object or system.
- **Module** groups related configurations into a reusable unit.

These components have distinct responsibilities yet collaborate within the same workflow. Clearly understanding the boundaries between them helps design readable configurations, predict plan impacts, and reduce risks when changing infrastructure.

## 1. The Big Picture

A Terraform project typically consists of a **root module** and may call multiple **child modules**. Inside the modules are resource declarations, data sources, and provider configurations. Terraform Core processes all of that configuration; providers carry out platform-specific operations on target platforms.

~~~mermaid
flowchart TD
    A["HCL in root module"] --> B["Child modules"]
    A --> C["Terraform Core"]
    B --> C
    C <--> D["State and backend"]
    C --> E["Provider plugin"]
    E <--> F["Cloud / platform / service API"]
    G["Resources and data sources"] --> C
~~~

The flow of responsibilities can be visualized as follows:

1. Configuration authors describe required resources, data to look up, and how modules are composed.
2. Terraform Core reads the configuration, loads modules and providers, validates references, and builds the dependency graph.
3. Core coordinates with providers to read current state and compute differences between current state and desired configuration.
4. Once an operator approves the plan, Core instructs providers to execute the required actions.
5. Results are recorded into state through the configured backend.

Resources and data sources are declarative blocks in HCL. Providers supply the concrete understanding and operations for each resource or data source type. Modules organize those declarations; Terraform Core orchestrates them.

## 2. Terraform Core: The Orchestration Engine

Terraform Core is the core engine responsible for orchestrating the lifecycle of a Terraform run. Core understands Terraform's configuration language and execution model, but does not itself implement specific APIs for AWS, Azure, Kubernetes, or other services.

Core's primary responsibilities include:

- **Reading and evaluating configuration:** loads HCL files, input variables, expressions, outputs, and module structure; catches syntax errors or invalid references.
- **Loading modules and providers:** identifies where modules are sourced from, which providers are needed, and compatible versions per configuration.
- **Building the dependency graph:** determines required ordering between operations. For example, a subnet requires a VPC first; a virtual machine needs a subnet and security group before creation.
- **Generating the execution plan:** compares desired configuration against state and information read from target systems to determine create, update, replace, or delete actions.
- **Orchestrating apply:** sends requests to providers following the dependency graph, processes results, and updates state.
- **Working with state and backends:** reads and writes state, and coordinates with backends for storage and state locking if the backend supports locking.

When working with the Terraform CLI, common commands include:

| Command | Role |
|---|---|
| **terraform init** | Initializes the working directory, downloads required providers and modules, and configures the backend |
| **terraform fmt** | Standardizes HCL file formatting |
| **terraform validate** | Checks static configuration validity |
| **terraform plan** | Generates a change plan for preview |
| **terraform apply** | Executes the plan and updates state |
| **terraform destroy** | Plans and executes deletion of resources managed by the configuration |

Core does not directly call the AWS API to create a virtual machine. When creating an AWS resource, Core relies on the schema and operations provided by the AWS provider, and orchestrates the provider to perform the action.

## 3. Provider: The Integration Layer with Target Platforms

A provider is a plugin that extends Terraform to work with a specific platform, service, or API. For example, the AWS provider manages AWS resources; the AzureRM provider works with Azure Resource Manager; the Kubernetes provider interacts with the Kubernetes API.

A provider typically provides:

- **Schema:** defines supported resource and data source types, required arguments, optional arguments, and attributes returned by the system.
- **Connection configuration:** accepts details such as region, endpoint, tenant, or authentication method.
- **API operations:** reads information, creates, updates, and deletes objects based on the capabilities of each resource type.
- **Data translation:** converts data between Terraform's model and the platform's API model.

### 3.1. Declaring Required Providers

The **required_providers** block lives inside the **terraform** block. It tells Terraform the local identifier name, plugin source address, and version constraints to install.

~~~hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
~~~

In this example:

- **aws** is the provider local name used within the configuration.
- **hashicorp/aws** is the provider source address on the Terraform Registry.
- **~> 5.0** allows compatible releases within the 5.x branch under Terraform's version constraint rules.

When running **terraform init**, Terraform downloads the matching provider and records the version selection in **.terraform.lock.hcl**. Commit this lock file to version control so all environments achieve consistent initialization results.

### 3.2. Configuring a Provider

The **provider** block configures an instance of a declared plugin:

~~~hcl
provider "aws" {
  region = "ap-southeast-1"
}
~~~

Distinguish these two concepts:

- **required_providers** specifies which plugin and version to install.
- **provider "aws"** specifies how to configure an instance of that plugin, such as region or endpoint.

Credentials should be supplied through environment variables, profiles, workload identity, or an appropriate secret management system. Never put access keys, secret keys, or tokens directly into HCL files or commit them to version control.

### 3.3. Multiple Configurations for the Same Provider

A module may need to connect to multiple regions or multiple accounts. In that case, you can declare a default provider and an aliased provider:

~~~hcl
provider "aws" {
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "secondary"
  region = "ap-southeast-2"
}
~~~

A resource can select the corresponding configuration using the **provider** meta-argument:

~~~hcl
resource "aws_s3_bucket" "logs" {
  provider = aws.secondary
  bucket   = "example-logs-bucket"
}
~~~

Child modules usually inherit the default provider configuration from their calling module. If a child module requires an aliased provider, the module must declare accepted aliases in **configuration_aliases**, while the calling module passes the matching configuration via the **providers** meta-argument on the **module** block. Explicit provider passing helps avoid confusion when deploying across multiple regions or accounts.

For example, if a child module directly references the **aws.secondary** configuration, it must declare that alias in **required_providers**:

~~~hcl
terraform {
  required_providers {
    aws = {
      source                = "hashicorp/aws"
      configuration_aliases = [aws.secondary]
    }
  }
}
~~~

The calling module then passes both the default configuration and the aliased configuration via **providers**. If you only map an aliased provider in the calling module to the default provider name in the child module, as in the **network_secondary** example below, the child module does not need to reference a separate alias.

## 4. Resource: Objects Managed by Terraform

A resource declares an object whose lifecycle Terraform is responsible for managing. That object can be a virtual machine, network, subnet, storage bucket, DNS record, Kubernetes namespace, or another service component supported by a provider.

General syntax:

~~~hcl
resource "<RESOURCE_TYPE>" "<LOCAL_NAME>" {
  argument = value
}
~~~

Example:

~~~hcl
resource "aws_s3_bucket" "application_logs" {
  bucket = "example-application-logs"

  tags = {
    Environment = "dev"
    ManagedBy   = "terraform"
  }
}
~~~

In the declaration above:

- **aws_s3_bucket** is the resource type defined by the AWS provider.
- **application_logs** is the local name used to reference the resource in the configuration.
- **bucket** and **tags** are configuration arguments.
- The Terraform address of the resource is **aws_s3_bucket.application_logs**.

The local name does not have to match the object's name on the platform. Terraform uses the resource address to identify the object in configuration and link it to its corresponding entry in state.

### 4.1. Resource Lifecycle

A resource typically goes through the following operations:

1. **Create:** the provider creates the object when the resource does not yet exist in state and needs to be provisioned.
2. **Read:** the provider reads the current details of the object to refresh state and support planning.
3. **Update:** the provider updates the object when supported in-place changes occur.
4. **Delete:** the provider deletes the object when configuration removes the resource or when replacement is needed.

Not all attributes can be updated in place. A change may force Terraform to replace the resource by creating a new object and deleting the old one, or in another order depending on the plan and lifecycle rules. The exact outcome is shown in **terraform plan**.

Resources can include common meta-arguments such as:

- **count:** creates multiple instances based on a numeric count.
- **for_each:** creates instances based on a set or map with stable keys.
- **depends_on:** declares an explicit dependency when the dependency cannot be expressed through attribute references.
- **lifecycle:** customizes lifecycle rules, such as **create_before_destroy**, **prevent_destroy**, or **ignore_changes**.

Prefer letting Terraform infer dependencies from references. Only use **depends_on** when there is a real dependency that cannot be represented via a data reference.

### 4.2. Resources and State

State stores the mapping linking resource addresses in configuration to real objects on the platform, along with data Terraform needs for subsequent runs. For example, after creating a bucket, state records the corresponding ID or identifier so Terraform knows which resource is being managed.

State is not a complete copy of the entire configuration or entire infrastructure. Configuration describes desired state; state records mappings and management metadata; providers read actual state from target systems.

If an object already exists but is not yet managed by Terraform, an appropriate import process may be needed to bring the object into state before continuing management. Do not declare the same real-world object under multiple independent resource addresses, as that can cause conflicting plans or unintended operations.

## 5. Data Source: Querying Existing Information

A data source allows a configuration to read information from an object or system whose lifecycle Terraform does not directly manage through that declaration. Data sources are commonly used to look up IDs, attributes, or details needed by another resource.

Syntax:

~~~hcl
data "<DATA_SOURCE_TYPE>" "<LOCAL_NAME>" {
  argument = value
}
~~~

Example: looking up an existing Ubuntu AMI on AWS:

~~~hcl
data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"]

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd/ubuntu-jammy-22.04-amd64-server-*"]
  }

  filter {
    name   = "virtualization-type"
    values = ["hvm"]
  }
}
~~~

Then use the query result as input for a resource:

~~~hcl
resource "aws_instance" "web" {
  ami           = data.aws_ami.ubuntu.id
  instance_type = "t3.micro"

  tags = {
    Name = "web-server"
  }
}
~~~

The reference address has the form **data.<TYPE>.<NAME>.<ATTRIBUTE>**; in this example, **data.aws_ami.ubuntu.id**.

### 5.1. How Does a Data Source Differ from a Resource?

| Criterion | Resource | Data Source |
|---|---|---|
| Purpose | Declares an object to be managed | Queries information to be used |
| Syntax | **resource** | **data** |
| Lifecycle via declaration | Has create, read, update, delete per provider capabilities | Primarily reads data |
| Typical impact | May create, update, replace, or delete objects | Does not request creation or deletion of the queried object |
| Example | Creating an EC2 instance | Finding an AMI to launch an EC2 instance |

A data source does not mean data never appears in state. Terraform can record read results and related metadata in state to support planning. The difference lies in lifecycle responsibility: declaring a data source does not turn the queried object into an object created and managed by that configuration.

### 5.2. When Data Sources Are Read

Terraform can read a data source during the plan phase if all input values are already known. If the query depends on a value only known after apply, Terraform may defer reading until the apply phase. In that case, the data source result is unknown at planning time and attributes depending on it may be marked as unknown.

Make data source filters specific enough that results are stable and predictable. For example, looking up an AMI by owner, name, architecture, and proper state is safer than an overly broad query that might return multiple unexpected results.

## 6. Module: Unit for Organizing and Reusing Configuration

A module is a collection of Terraform files in the same directory. A module can contain resources, data sources, input variables, outputs, provider configurations, and other child modules.

Every running Terraform configuration belongs to a module:

- **Root module:** the module in the current working directory where the operator runs Terraform commands.
- **Child module:** a module called by the root module or another module through a **module** block.

Modules help group infrastructure components by function, standardize how resources are provisioned, and reuse configurations across multiple environments or projects.

### 6.1. Calling a Child Module

Example of a root module calling a network module stored in a local directory:

~~~hcl
module "network" {
  source   = "./modules/network"
  vpc_cidr = "10.20.0.0/16"
}
~~~

Where:

- **network** is the local name of this module call.
- **source** specifies where to fetch the module code.
- **vpc_cidr** is the value passed to the input variable declared by the child module.

Beyond local paths, modules can be fetched from the Terraform Registry, Git, or other remote sources supported by Terraform. For modules from a Registry, you can use the **version** argument to constrain versions. After changing a module's source or version, run **terraform init** to update the installed module.

### 6.2. Communicating via Inputs and Outputs

A child module receives data through input variables and exposes needed values through outputs.

In the child module:

~~~hcl
variable "vpc_cidr" {
  description = "CIDR range of the VPC"
  type        = string
}

resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}

output "vpc_id" {
  description = "ID of the created VPC"
  value       = aws_vpc.main.id
}
~~~

In the root module, you can pass variables and use outputs:

~~~hcl
module "network" {
  source   = "./modules/network"
  vpc_cidr = "10.20.0.0/16"
}

output "network_vpc_id" {
  value = module.network.vpc_id
}
~~~

The reference **module.network.vpc_id** allows the root module to use the value exposed by the child module. Resources inside the child module are still managed in state using an address with a module prefix, such as **module.network.aws_vpc.main**.

### 6.3. Provider Scope in Modules

Child modules typically use provider configurations inherited from the calling module. Therefore, a common pattern is to configure authentication and region in the root module and pass appropriate providers down to child modules.

If multiple provider configurations are needed, the calling module can explicitly pass configurations into the module:

~~~hcl
module "network_secondary" {
  source = "./modules/network"

  providers = {
    aws = aws.secondary
  }

  vpc_cidr = "10.30.0.0/16"
}
~~~

Child modules must be designed to accept the corresponding provider configurations. Avoid placing separate authentication configurations inside multiple child modules, as that makes managing environments and changing connection details harder.

### 6.4. Designing Reusable Modules

A good module has a clear interface and a well-defined scope of responsibility:

- Name variables and outputs based on business/domain meaning, without tying them to a single environment.
- Declare explicit types, descriptions, and intentional default values for inputs.
- Expose only outputs that calling modules actually need.
- Keep related resources together in the same module, but avoid lumping unrelated components into an overly large module.
- Avoid hardcoding environment names, regions, CIDRs, or machine sizes; turn values that need to vary into inputs.
- Constrain module and provider versions so upgrades can be reviewed, tested, and rolled out in a controlled manner.

A module is a unit of code organization and configuration scope. The **module** block itself is not an independent server or cloud resource; the actual provisioned objects are the resources inside the module.

## 7. Example Combining the Components

The example below demonstrates a root module using the AWS provider, calling a network module, looking up an AMI with a data source, and creating an EC2 instance with a resource. The files are simplified to highlight the relationships among components.

### 7.1. Configuration in the Root Module

File **main.tf**:

~~~hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"]

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd/ubuntu-jammy-22.04-amd64-server-*"]
  }

  filter {
    name   = "virtualization-type"
    values = ["hvm"]
  }
}

module "network" {
  source   = "./modules/network"
  vpc_cidr = var.vpc_cidr
}

resource "aws_instance" "web" {
  ami                    = data.aws_ami.ubuntu.id
  instance_type          = var.instance_type
  subnet_id              = module.network.public_subnet_id
  vpc_security_group_ids = [module.network.web_security_group_id]

  tags = {
    Name        = "demo-web"
    Environment = "dev"
  }
}

output "instance_id" {
  value = aws_instance.web.id
}

output "vpc_id" {
  value = module.network.vpc_id
}
~~~

File **variables.tf**:

~~~hcl
variable "aws_region" {
  type    = string
  default = "ap-southeast-1"
}

variable "vpc_cidr" {
  type    = string
  default = "10.20.0.0/16"
}

variable "instance_type" {
  type    = string
  default = "t3.micro"
}
~~~

### 7.2. Configuration in the Network Child Module

File **modules/network/main.tf**:

~~~hcl
variable "vpc_cidr" {
  description = "CIDR range of the VPC"
  type        = string
}

resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr

  tags = {
    Name = "demo-vpc"
  }
}

resource "aws_subnet" "public" {
  vpc_id                  = aws_vpc.main.id
  cidr_block              = cidrsubnet(var.vpc_cidr, 8, 1)
  map_public_ip_on_launch = true

  tags = {
    Name = "demo-public-subnet"
  }
}

resource "aws_security_group" "web" {
  name        = "demo-web"
  description = "Security group for the demo instance"
  vpc_id      = aws_vpc.main.id

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
~~~

File **modules/network/outputs.tf**:

~~~hcl
output "vpc_id" {
  value = aws_vpc.main.id
}

output "public_subnet_id" {
  value = aws_subnet.public.id
}

output "web_security_group_id" {
  value = aws_security_group.web.id
}
~~~

This example shows that:

- **Terraform Core** reads the root module and child module, evaluates expressions, builds the dependency graph, and orchestrates plan/apply steps.
- **AWS provider** provides schemas and API operations for types such as **aws_vpc**, **aws_subnet**, **aws_security_group**, **aws_ami**, and **aws_instance**.
- **Data source** **aws_ami.ubuntu** queries a matching AMI; the resulting **id** is used as the **ami** attribute of the EC2 instance.
- **Module** **network** encapsulates the VPC, subnet, and security group; the module exposes IDs through outputs for the root module to use.
- **Resources** in both the root module and child module describe the objects managed by Terraform.

The references create implicit dependencies. The VPC must be created before the subnet and security group because those resources use **aws_vpc.main.id**. The EC2 instance depends on the subnet and security group through module outputs, as well as on the AMI lookup result. Terraform Core uses these relationships to determine execution order.

The security group in the example only declares outbound traffic and does not open inbound access ports to the instance. In real deployments, add ingress rules according to application requirements and restrict allowed sources appropriately. The subnet also lacks an internet gateway or route table, so enabling automatic public IP assignment alone is not enough to establish Internet routing. The example assumes AWS credentials are supplied through an environment or profile with necessary permissions.

## 8. Common Misconceptions

**Confusing required_providers with the provider block:** the former declares which plugin and version to install; the provider block configures an instance to connect to the platform.

**Confusing resources with data sources:** a resource is an object whose lifecycle Terraform manages; a data source reads information for the configuration to use. An object queried through a data source does not automatically become a resource managed by Terraform.

**Assuming Core knows every API:** Core orchestrates the workflow and dependency graph. Providers are the components that implement platform-specific API operations.

**Assuming a module creates a new resource type:** a module is a unit for packaging configuration. The resources inside the module represent the concrete infrastructure objects.

**Assuming every resource change updates in place:** update capability depends on the provider's schema and API. Some changes force Terraform to replace the resource; carefully inspect symbols and details in the plan before applying.

**Assuming data sources are always read as soon as planning starts:** if a query's inputs are unknown until apply, Terraform may defer reading the data source.

**Using depends_on for every relationship:** attribute references are usually enough for Core to infer dependencies. Explicit dependency declarations are only needed when a real relationship exists that cannot be expressed through data references.

## 9. Workflow and Safe Practices

When building or modifying configurations, you can apply the following workflow:

1. **Identify platform and provider:** select the appropriate provider, declare its source, and specify version constraints.
2. **Design modules:** divide configuration by function and define clear inputs and outputs.
3. **Declare resources and data sources:** use resources for objects to manage; use data sources for information to look up.
4. **Initialize and validate:** run **terraform init**, **terraform fmt -check**, and **terraform validate**.
5. **Inspect the plan:** run **terraform plan**, checking which resources will be created, updated, replaced, or deleted.
6. **Execute with control:** run **terraform apply** only after the plan has been reviewed and aligns with the change objective.
7. **Protect state:** use a backend suited to shared environments; enable state locking if supported by the backend to avoid concurrent apply runs.
8. **Monitor for drift:** periodically review plans to recognize drift among configuration, state, and real infrastructure.

Key principles to maintain:

- Commit **.terraform.lock.hcl** to pin provider selections across machines and pipelines.
- Manage state remotely for teams; restrict state read/write permissions because state can contain sensitive data.
- Never place credentials in HCL, default variables, or repositories.
- Inspect plans in CI before approving apply; separate planning permissions from infrastructure modification permissions when required by policy.
- Upgrade providers and modules incrementally, read release notes, and verify plans before deploying.
- Expose outputs selectively; mark sensitive outputs with **sensitive = true** where appropriate while still controlling state access.

## 10. Key Takeaways

Terraform Core orchestrates configuration and execution; providers connect to APIs and define management capabilities for each platform; resources represent objects to manage; data sources query existing information; modules organize components into units with reusable interfaces.

When reading an HCL snippet, ask yourself: which objects is the configuration asking Terraform to **manage**, what information is it **reading**, which **provider** is it using to act, and which **module** packages those declarations? Answering those four questions will help you understand the structure and execution flow of most Terraform projects.
