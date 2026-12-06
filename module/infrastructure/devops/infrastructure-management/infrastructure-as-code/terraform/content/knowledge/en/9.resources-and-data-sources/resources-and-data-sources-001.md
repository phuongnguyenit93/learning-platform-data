# Declaring Resources and Identifying Terraform-Managed Resources

A resource is the central declaration that Terraform uses to create and manage the lifecycle of an infrastructure object. A resource can represent a virtual machine, network, subnet, storage bucket, DNS record, database, or a service component supported by a provider. When reading a configuration, you need to identify which resource represents the actual object, what its Terraform address is, and which object the state associates with that address.

This lesson covers resource declaration syntax, provider selection, how Terraform identifies managed resources, creating multiple instances, the dependency model, and lifecycle rules. It also presents how to adopt existing resources using import and how to read a plan to detect drift between configuration and actual infrastructure.

## 1. Resources in the Terraform model

Terraform describes infrastructure using declarative configuration. The author specifies the desired state; Terraform compares the configuration against the state and the state read from the platform, then plans the changes.

A resource has three basic components:

- **Resource type:** the object type defined by the provider, such as `aws_vpc` or `aws_instance`.
- **Local name:** the local name chosen by the author to reference the resource within the module.
- **Arguments:** input properties used to configure the object.

General syntax:

~~~hcl
resource "RESOURCE_TYPE" "LOCAL_NAME" {
  argument = value
}
~~~

Example declaring a VPC:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.60.0.0/16"

  tags = {
    Name        = "learning-vpc"
    Environment = "dev"
    ManagedBy   = "terraform"
  }
}
~~~

In this example:

- **aws_vpc** is the resource type provided by the AWS provider.
- **main** is the local name in the current module.
- **cidr_block** and **tags** are the arguments.
- The resource address in the configuration is **aws_vpc.main**.

The resource type and local name combine to form an address that must be unique within the module. The local name does not have to match the object's name on the cloud. For example, a resource with the local name **main** can create a VPC with the Name tag **learning-vpc**.

### 1.1. How do resources and data sources differ?

A resource block declares an object whose lifecycle Terraform manages: creating, reading, updating, replacing, or deleting according to the provider's capabilities. A data source block is used to query information from an existing object or system; declaring a data source itself does not instruct Terraform to create or delete the queried object.

Example creating a bucket with a resource:

~~~hcl
resource "aws_s3_bucket" "logs" {
  bucket = "company-app-logs"
}
~~~

Example looking up an existing AMI with a data source:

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

In the second example, Terraform reads the AMI via the data source and uses that ID to configure the EC2 instance. The queried AMI does not become a resource created and managed by this configuration. Data source results can still be recorded in state for Terraform to use in subsequent runs; the difference lies in lifecycle responsibility.

## 2. Providers define supported resource types

Terraform Core orchestrates reading configuration, planning, and applying. The provider supplies the schema and API operations for a specific platform. Therefore, a resource type is always tied to a provider.

Before declaring resources, a module needs to specify the required provider and version:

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
  region = "ap-southeast-1"
}
~~~

The **required_providers** block specifies the plugin source and version constraint. The **provider "aws"** block configures an instance of the provider, in this case the AWS region.

When running **terraform init**, Terraform downloads the provider according to the constraint and records the selected version in **.terraform.lock.hcl**. You should commit the lock file so all environments install the same provider selection.

A resource can select a specific provider configuration using the **provider** meta-argument:

~~~hcl
provider "aws" {
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "secondary"
  region = "ap-southeast-2"
}

resource "aws_s3_bucket" "archive" {
  provider = aws.secondary
  bucket   = "example-archive-bucket"
}
~~~

In this example, the archive resource uses the provider instance with the alias **secondary**. Selecting the right provider is important when a configuration manages multiple regions or accounts.

Credentials should be supplied through profiles, environment variables, roles, or an appropriate identity mechanism. Do not write access keys, secret keys, or tokens directly inside resources or configuration files managed by Git.

## 3. Resource arguments and attributes

In a resource, an **argument** is a configuration value passed in by the author; an **attribute** is a value published by the provider so other configurations can read it. Some properties can serve both as an input and be normalized or returned by the provider after creation.

Example:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.60.0.0/16"
}
~~~

Here, **cidr_block** is a configuration argument. After creation, the provider also publishes attributes such as **id**, **arn**, and other information according to the resource schema.

You can use a resource's attributes as inputs to another resource:

~~~hcl
resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.60.1.0/24"
}
~~~

**aws_vpc.main.id** is a reference to the VPC's ID attribute. This value is returned by the provider after creating or reading the VPC.

Not every argument can be changed in place. The provider defines which properties can be updated, which require replacing the resource, and which are read-only. Read the resource type's schema documentation and check the plan before applying.

## 4. Resource addresses and how Terraform identifies resources

Terraform uses addresses to distinguish each managed object. The basic address of a resource has the form:

~~~text
RESOURCE_TYPE.LOCAL_NAME
~~~

Examples:

~~~text
aws_vpc.main
aws_subnet.application
aws_instance.web
~~~

If a resource is inside a child module, the address includes the module prefix:

~~~text
module.network.aws_vpc.main
module.compute.aws_instance.web
~~~

If a resource uses **count**, each instance's address includes an index:

~~~text
aws_instance.web[0]
aws_instance.web[1]
~~~

If a resource uses **for_each**, the address includes a key:

~~~text
aws_instance.service["api"]
aws_instance.service["worker"]
~~~

The full address is the identifier Terraform uses in state, state commands, imports, and refactoring. When you rename a local name or move a resource into another module, the address changes; Terraform may interpret this as deleting the old resource and creating a new one unless you declare the address move.

### 4.1. Local name vs. actual platform name

The following two names have different meanings:

~~~hcl
resource "aws_s3_bucket" "application_logs" {
  bucket = "company-app-logs-2026"
}
~~~

- **aws_s3_bucket.application_logs** is the Terraform address.
- **company-app-logs-2026** is the actual bucket name on AWS.

Changing the local name can change the address in state without necessarily changing the bucket name. Changing the **bucket** argument can change the object identifier and may force the provider to replace the resource, depending on the schema.

Do not confuse the name in state with the display name or actual name on the platform.

## 5. State determines which resources Terraform manages

State is the data Terraform uses to bind a resource address in the configuration to a real object on the platform. State also stores attributes and metadata needed for subsequent plan/apply runs.

For example, after applying a resource:

~~~hcl
resource "aws_s3_bucket" "logs" {
  bucket = "company-app-logs-2026"
}
~~~

The state will contain a corresponding address **aws_s3_bucket.logs** and the bucket identification details returned by the provider.

You can list the addresses currently being managed:

~~~bash
terraform state list
~~~

Inspect the details of a resource:

~~~bash
terraform state show aws_s3_bucket.logs
~~~

State tells Terraform which resources fall within the management scope of the current root module and backend. If an object exists on the cloud but has no binding in state, Terraform does not automatically know that the object belongs to a newly declared resource block.

### 5.1. Configuration, state, and remote infrastructure

These three components have distinct roles:

| Component | Contents | Role |
|---|---|---|
| Configuration | Resource blocks and desired values | Describes the desired infrastructure |
| State | Terraform addresses and binding info to real objects | Tracks the objects Terraform is managing |
| Remote infrastructure | Objects currently existing on the platform | Actual state of the system |

When running a plan, Terraform uses the configuration and state, while the provider reads the state from the target system through the refresh process. From this, Terraform identifies differences and proposes actions.

For an existing object, Terraform tracks it as a managed resource when the resource address in the configuration is bound to that object in state. A new resource block can also describe an object that has not been created yet; the plan will propose creating it, and state begins tracking it after a successful apply. Simply seeing a resource in the cloud console is not enough to conclude that Terraform manages it.

### 5.2. One object should be managed by one address

Do not bind the same real object to multiple independent resource addresses. If two resource addresses represent the same bucket or virtual machine, plan/apply runs can conflict, causing unexpected updates or accidental deletion of the object.

If you want to transfer management from one address to another, use the appropriate address refactoring workflow or state move instead of declaring duplicate objects.

## 6. Creating multiple resources with count and for_each

When you need multiple objects of the same type, Terraform supports two meta-arguments: **count** and **for_each**.

### 6.1. Using count when instances can be identified by index

~~~hcl
variable "web_instance_count" {
  type    = number
  default = 2
}

resource "aws_instance" "web" {
  count         = var.web_instance_count
  ami           = var.ami_id
  instance_type = "t3.micro"

  tags = {
    Name = format("web-%02d", count.index + 1)
  }
}
~~~

Terraform creates the number of instances specified by the **web_instance_count** variable. Each instance is accessed via **count.index**, starting from 0.

The resource addresses will take the form:

~~~text
aws_instance.web[0]
aws_instance.web[1]
~~~

Count is suitable when instances are relatively uniform and numeric indices are an acceptable form of identification. When reducing the count, Terraform may remove instances at the end of the index list; if an input list changes order, indexed addresses may become associated with different configurations.

### 6.2. Using for_each when each instance has a stable key

~~~hcl
variable "services" {
  type = map(object({
    instance_type = string
    ami_id        = string
  }))
}

resource "aws_instance" "service" {
  for_each = var.services

  ami           = each.value.ami_id
  instance_type = each.value.instance_type

  tags = {
    Name = each.key
  }
}
~~~

Input data:

~~~hcl
services = {
  api = {
    instance_type = "t3.small"
    ami_id        = "ami-0123456789abcdef0"
  }

  worker = {
    instance_type = "t3.medium"
    ami_id        = "ami-0abcdef0123456789"
  }
}
~~~

Terraform creates two instances with addresses:

~~~text
aws_instance.service["api"]
aws_instance.service["worker"]
~~~

**for_each** is suitable when each object has a stable name or key. Adding a key creates a new instance; removing a key from the map causes Terraform to plan destroying the corresponding instance.

The keys for **for_each** must be known at plan time. Do not use values unknown until apply as keys. The key collection also must not be sensitive because Terraform needs them to identify instance addresses and may display them in the plan.

### 6.3. Choosing between count and for_each

| Criterion | count | for_each |
|---|---|---|
| Instance identification | Numeric index 0, 1, 2... | Map key or set element |
| Best suited for | Multiple nearly identical instances | Instances with distinct names or configurations |
| Adding an instance | Change the count | Add a key |
| Risk when removing from the middle | Indices can shift logical identities | Remaining keys stay more stable |
| Referencing | `resource.name[index]` | `resource.name["key"]` |

Prefer **for_each** when each resource has a stable business identifier. Use **count** when quantity is the primary attribute and instances can be managed by index.

## 7. Resource dependency graph

Terraform builds a dependency graph from references in the configuration. If resource B needs an attribute of resource A, Terraform understands that A must be processed before B.

Example:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.60.0.0/16"
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.60.1.0/24"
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

Inferred dependency flow:

~~~mermaid
flowchart TD
    VPC["aws_vpc.main"] --> SUBNET["aws_subnet.application"]
    VPC --> SG["aws_security_group.application"]
    SUBNET --> EC2["aws_instance.application"]
    SG --> EC2
~~~

Terraform can create the subnet and security group after the VPC. The EC2 instance is only created once both the subnet and security group have IDs. Resources that do not depend on each other can be processed in parallel up to Terraform's parallelism limit.

### 7.1. Implicit dependencies and depends_on

Attribute references create an implicit dependency. This is the preferred approach because it expresses the actual data relationship:

~~~hcl
vpc_id = aws_vpc.main.id
~~~

In some cases, an ordering relationship exists even though one resource does not read an attribute of the other. In those situations, you can declare an explicit dependency with **depends_on**. The example below assumes the module has already declared the referenced attachment resource:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.micro"

  depends_on = [
    aws_iam_role_policy_attachment.application
  ]
}
~~~

Only use **depends_on** when necessary. Declaring too many explicit dependencies forces Terraform to wait on unnecessary operations and can cause many values to only be known during apply rather than plan.

## 8. Adjusting resource lifecycle with lifecycle

The **lifecycle** block contains rules that affect how Terraform creates, updates, replaces, or deletes a resource. These rules do not replace reviewing the plan.

### 8.1. create_before_destroy

By default, if a change forces replacing a resource, the order may be destroying the old resource and then creating the new one. **create_before_destroy = true** tells Terraform to try creating the new resource before destroying the old one:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.micro"

  lifecycle {
    create_before_destroy = true
  }
}
~~~

This can reduce downtime, but it only works if the platform allows two objects to coexist during replacement. For instance, unique resource names or quota limits can cause creating the replacement first to fail.

### 8.2. prevent_destroy

**prevent_destroy = true** causes Terraform to error when a plan attempts to destroy or replace the resource while this declaration is present:

~~~hcl
resource "aws_db_instance" "production" {
  identifier = "production-db"

  lifecycle {
    prevent_destroy = true
  }
}
~~~

This is an extra safeguard for critical resources. It does not replace backups, IAM permissions, change approvals, or plan reviews. When the resource block is removed completely from the configuration, the lifecycle rule is no longer present to protect the resource in that plan; therefore, **prevent_destroy** should not be treated as an absolute deletion lock.

### 8.3. ignore_changes

**ignore_changes** instructs Terraform to ignore certain attributes when comparing changes during updates:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.micro"

  tags = {
    Name = "application"
  }

  lifecycle {
    ignore_changes = [
      tags["LastScanned"]
    ]
  }
}
~~~

This example allows another system to update the **LastScanned** tag without Terraform trying to revert that tag back to the configuration value when updating the resource.

Only ignore attributes intentionally. If you use **ignore_changes = all**, Terraform will not propose updates to any resource attributes after creation, which can mask drift. Document which system is responsible for the ignored attribute and how its value is controlled.

### 8.4. precondition and postcondition

A lifecycle block can contain validation checks before and after operations. **precondition** verifies an assumption that must hold before Terraform performs an operation; **postcondition** verifies the result after the provider reads or creates the resource.

~~~hcl
resource "aws_s3_bucket" "logs" {
  bucket = var.bucket_name

  lifecycle {
    precondition {
      condition     = length(var.bucket_name) >= 3
      error_message = "Bucket name must be at least 3 characters long."
    }

    postcondition {
      condition     = self.bucket == var.bucket_name
      error_message = "Bucket name returned by the provider does not match the configuration."
    }
  }
}
~~~

**self** in a postcondition references the attributes of the resource being declared. Conditions help turn assumptions into checks with clear error messages, though they do not replace comprehensive checks for naming rules or platform policies.

## 9. Importing existing resources into Terraform

In real-world environments, resources may have been created manually or by another system. To have Terraform take over management of such a resource, you must bind the existing object to a resource address in state through import.

Before importing:

1. Identify the exact object and the identifier the provider uses for importing.
2. Write a resource block describing the desired configuration.
3. Confirm that the resource is not already bound to another address in state.
4. Check the provider's import documentation because each resource type can use a different ID format.
5. Back up the state and review changes before executing.

### 9.1. Using an import block

Starting in Terraform 1.5, you can declare an import block in the configuration:

~~~hcl
resource "aws_s3_bucket" "existing_logs" {
  bucket = "company-existing-logs"
}

import {
  to = aws_s3_bucket.existing_logs
  id = "company-existing-logs"
}
~~~

When running **terraform plan**, Terraform displays the planned import. After review, **terraform apply** performs the import and writes the binding into state. The resource block must describe the desired configuration; after import, the plan may propose changes if the configuration does not yet match the existing object.

Import blocks are useful when you want to keep the resource adoption process in the repository and review it as a configuration change.

### 9.2. Using the terraform import command

You can use the CLI command:

~~~bash
terraform import aws_s3_bucket.existing_logs company-existing-logs
~~~

This command binds the existing object to the **aws_s3_bucket.existing_logs** address in state. The CLI import command does not automatically generate a complete resource block; the operator still needs to write the corresponding configuration.

After importing, run:

~~~bash
terraform plan
~~~

Carefully review every change Terraform proposes. If the configuration differs from the actual state, Terraform may propose updating or replacing the resource. Do not apply until you understand and accept the plan.

### 9.3. One object is imported to only one address

Do not import the same real object into multiple different resource addresses. Doing so creates two independent management bindings for the same object and can lead to conflicts.

If you need to change a resource's address after importing, use an appropriate state refactoring mechanism, such as a **moved block** or the **terraform state mv** command, and review the plan after the change.

## 10. Refactoring resource addresses with moved blocks

When renaming a local name or moving a resource into a module, its Terraform address changes. Without telling Terraform that this is the same resource, the plan may propose destroying the old address and creating the new address.

Initial example:

~~~hcl
resource "aws_s3_bucket" "logs" {
  bucket = "company-app-logs"
}
~~~

Later, the resource is moved into the **storage** module. You can use a moved block in the root module:

~~~hcl
moved {
  from = aws_s3_bucket.logs
  to   = module.storage.aws_s3_bucket.logs
}
~~~

The purpose of a moved block is to tell Terraform that the old and new addresses represent the same managed object. The target resource configuration must exist and be compatible. During plan, Terraform shows an address move instead of creating a new object or destroying an existing one purely due to code reorganization.

Retain moved blocks for as long as needed to support upgrades from older configuration versions. For shared module projects, keeping move history helps module consumers upgrade more safely.

## 11. Detecting drift and reading change plans

Drift is a discrepancy between Terraform configuration, state, and the actual state on the platform. Drift can occur when someone makes manual edits, another automated system modifies a resource, or an operation outside Terraform updates an attribute.

Run a normal plan:

~~~bash
terraform plan
~~~

Terraform refreshes information from the provider through the refresh step and compares it against the configuration to generate a plan. Common plan actions:

| Symbol | Meaning |
|---|---|
| **+** | Create resource |
| **~** | Update resource in-place |
| **-** | Destroy resource |
| **-/+** | Replace resource |
| **<=** | Read data source |

When drift is detected, determine the root cause before applying:

- If the external change is valid and should be kept, update the configuration or adjust attribute ownership.
- If the external change is unauthorized, review the plan to bring the infrastructure back to the desired state.
- If the resource was deleted outside Terraform, the plan may propose recreating it.
- If an attribute was changed and can be updated in place, the plan may propose an update operation.

You can use refresh-only mode to inspect and update state to match actual state without asking Terraform to change infrastructure to match configuration:

~~~bash
terraform plan -refresh-only
terraform apply -refresh-only
~~~

Refresh-only is helpful when you want to record approved external changes into state. It does not automatically fix configuration and does not resolve the cause of drift. Afterward, run a normal plan to see where the configuration still differs from the actual infrastructure.

## 12. Safe workflow for working with resources

A controlled workflow should include:

1. Declare providers and version constraints.
2. Write resource blocks with required arguments and clear local names.
3. Use attribute references to express dependencies between resources.
4. Choose **count** or **for_each** based on how instances are identified.
5. Use lifecycle meta-arguments when specific operational requirements apply.
6. Run **terraform fmt** and **terraform validate**.
7. Run **terraform plan**, checking the target account, region, addresses, and proposed actions.
8. Review create, update, replace, and destroy changes; apply only when the impact is understood.
9. Protect state, use a remote backend, and enable state locking when multiple people collaborate.
10. Monitor drift and run periodic plans.

For critical resources such as databases, networks, or buckets storing data, supplement this with backups, least-privilege permissions, approval workflows, and recovery controls. Lifecycle meta-arguments are only one part of the protection model.

## 13. Common mistakes

### Confusing local name with actual object name

The local name only forms the address in Terraform. The actual name usually lives in a resource argument. Changing one does not automatically change the other.

### Assuming declaring a resource automatically adopts an existing object

If state does not bind the resource address to the actual object yet, Terraform may plan to create a new object. Use import to adopt existing resources.

### Importing the same object multiple times

Each object needs a single management address. Check state before importing and use a moved block or state move when refactoring.

### Using count for resources with distinct identities

When instances have stable business names, **for_each** usually keeps addresses clearer and reduces risk from list reordering.

### Using depends_on for every relationship

Prefer attribute references so Terraform infers dependencies. Only add **depends_on** when an ordering relationship cannot be expressed through data.

### Enabling prevent_destroy and assuming the resource is completely protected

**prevent_destroy** only applies while the resource block with the lifecycle rule remains in the configuration. Combine it with backups, platform permissions, plan reviews, and approval processes.

### Masking drift with overly broad ignore_changes

Only ignore attributes updated by another responsible system. Ignoring all changes can prevent the configuration from accurately reflecting infrastructure.

### Applying without checking replace or destroy actions

A plan can include operations that affect data or cause downtime. Verify the cause, impact, and recovery plan before executing.

## 14. Key takeaways

A resource block describes an infrastructure object that Terraform manages. The provider defines resource types and API operations; the local name and resource type form the address; state binds that address to the actual object. Attribute references create implicit dependencies, while **count** and **for_each** manage multiple instances by index or stable key.

When encountering a resource in a configuration, identify its provider, address, real object, state ownership, dependencies, and lifecycle. Before every apply, read the plan to see which resources Terraform intends to create, update, replace, or destroy. For existing resources, import them to the proper address and maintain a single management binding so Terraform can take over in a controlled manner.
