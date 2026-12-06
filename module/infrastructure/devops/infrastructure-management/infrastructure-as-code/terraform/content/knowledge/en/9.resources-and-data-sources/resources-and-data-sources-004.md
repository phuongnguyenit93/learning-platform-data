# Using Data Sources to Look Up Existing Data

**Chapter: Resources and Data Sources**

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, learners practice managing infrastructure with Terraform and HCL, from providers, resources, and modules to the plan/apply workflow and the dependency graph. When deploying a new component, configurations often need information about objects that already exist: a shared VPC, subnets, virtual machine images, availability zones, the currently connected account, or information from another module. Terraform provides **data sources** to read this data and use it as input to configuration.

Data sources allow a configuration to reference existing infrastructure without declaring that Terraform owns the lifecycle of those objects. This lesson covers data block syntax, selecting and filtering data, referencing results, when Terraform executes queries, dependency relationships, provider aliases, and considerations when using results in plan/apply.

## 1. What is a data source?

A data source is a mechanism for reading information from external systems through a provider. It allows Terraform to query an existing object or dataset provided by a platform API.

For example, a configuration might need to:

- Read a VPC created earlier by the networking team to deploy subnets or security groups.
- Look up private subnets belonging to a VPC.
- Find a suitable AMI to launch a virtual machine.
- Retrieve a list of active availability zones in a region.
- Read the account ID or region of the current connection session.
- Retrieve outputs published by another Terraform state when data needs to be shared across stacks.

A data source performs a read operation according to the provider's schema. It does not create, update, or delete the queried object. Returned attributes can be referenced in other resources, modules, locals, or outputs.

## 2. Distinguishing resources and data sources

Both resources and data sources are declared in Terraform configurations, but they serve different roles:

| Criterion | Resource | Data source |
|---|---|---|
| Syntax | **resource** block | **data** block |
| Purpose | Create and manage an object's lifecycle | Read information about existing objects or data |
| Primary operations | Create, read, update, delete per provider capabilities | Read/query |
| Relationship to object | Terraform tracks the resource-managed object in state | Terraform records query results for use in configuration and state |
| Configuration changes | Can result in creating, updating, replacing, or deleting the object | Typically triggers re-querying and changes to dependent values |
| Example | Creating a new VPC | Looking up an existing VPC |

Example showing the same VPC type used in both ways:

~~~hcl
resource "aws_vpc" "application" {
  cidr_block = "10.40.0.0/16"
}

data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}
~~~

The resource declares a VPC that this configuration needs to create and manage. The data source looks up an existing VPC by the provided ID. Do not use a data source expecting Terraform to create the object if it is not found; a query with no results normally causes plan or apply to fail depending on provider behavior.

An object may be managed by another Terraform stack while being read by the current stack using a data source. In that setup, each stack has clear ownership boundaries: the stack creating the resource owns its lifecycle, while the reading stack only consumes data permitted by the API.

## 3. Structure of a data block

General syntax:

~~~hcl
data "<DATA_SOURCE_TYPE>" "<LOCAL_NAME>" {
  # Query arguments defined by the provider
}
~~~

Where:

- **DATA_SOURCE_TYPE** is the data source name provided by the provider, such as `aws_vpc`, `aws_ami`, or `aws_availability_zones`.
- **LOCAL_NAME** is the local name chosen by the configuration author to reference results within the module.
- Arguments inside the block specify the object or dataset to query. Argument names and types depend on the specific data source schema.

Results are referenced in the form:

~~~hcl
data.<DATA_SOURCE_TYPE>.<LOCAL_NAME>.<ATTRIBUTE>
~~~

For example, if you declare:

~~~hcl
data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}
~~~

you can reference:

- **data.aws_vpc.shared.id** to retrieve the VPC ID.
- **data.aws_vpc.shared.cidr_block** to retrieve the CIDR block.
- **data.aws_vpc.shared.tags** to retrieve tags returned by the provider.

Only attributes published by the data source's schema can be referenced. Check the provider documentation for the exact version locked in the configuration; do not guess attribute names from the API or from a resource of the same type.

## 4. Looking up an existing resource by ID

When an object's identifier is known, querying by ID is straightforward and unambiguous. The following example reads an existing VPC:

~~~hcl
variable "shared_vpc_id" {
  description = "ID of the shared VPC created by the network team"
  type        = string
}

data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}

output "shared_vpc_cidr" {
  value = data.aws_vpc.shared.cidr_block
}
~~~

The data source uses the AWS provider configuration active in the module. Once Terraform reads the VPC, its CIDR attribute can be used in an output or as input for another resource.

Example creating a security group inside the looked-up VPC:

~~~hcl
resource "aws_security_group" "application" {
  name        = "application-access"
  description = "Access rules for the application"
  vpc_id      = data.aws_vpc.shared.id
}
~~~

Referencing **data.aws_vpc.shared.id** creates an implicit dependency: Terraform needs the data source result before determining the VPC ID value for the security group. Looking it up does not transfer VPC ownership to the current module.

## 5. Looking up by filter

A configuration does not always know an object's ID ahead of time. Some data sources allow searching by attributes or filters, such as tags, names, status, resource types, or relationships with other objects.

Example finding private subnets in a VPC:

~~~hcl
variable "shared_vpc_id" {
  type = string
}

data "aws_subnets" "private" {
  filter {
    name   = "vpc-id"
    values = [var.shared_vpc_id]
  }

  filter {
    name   = "tag:Tier"
    values = ["private"]
  }
}

output "private_subnet_ids" {
  value = data.aws_subnets.private.ids
}
~~~

These filters instruct the provider to find subnets belonging to the specified VPC that have the `Tier` tag set to `private`. Exact filter names and syntax depend on the API and data source; verify against the documentation of the provider in use.

When using filters, consider:

- **Specificity:** filter on enough attributes to narrow down to the exact set of objects.
- **Uniqueness:** if the data source expects a single object, conditions must identify exactly one result.
- **Empty results:** validate conditions before accessing attributes or the first element of a list.
- **Read permissions:** the provider identity must have permission to call the lookup API.
- **Stability:** avoid relying on names or tags that might change if a more stable identifier is available.

Do not use a broad filter and assume the first result is the intended object. If an API returns multiple results, use a list-returning data source or add clearer filter criteria.

## 6. Looking up an AMI to launch a virtual machine

A common scenario is finding a suitable image before launching an EC2 instance. The `aws_ami` data source can filter images by owner, name, and other attributes.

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

  filter {
    name   = "root-device-type"
    values = ["ebs"]
  }
}

resource "aws_instance" "application" {
  ami           = data.aws_ami.ubuntu.id
  instance_type = "t3.small"
}
~~~

The data source filters AMIs owned by the specified owner that match the Ubuntu 22.04 naming pattern and desired image attributes. With **most_recent = true**, the provider selects the newest image from the matching set.

Selecting the newest image has the advantage of keeping images updated over time, but results can change between plan runs when the publisher releases a new image. This affects deployment reproducibility. If strict version control is needed, identify an approved image ID and pass it via an input variable or a separate approval mechanism. Do not rely solely on a generic name if multiple images could match the pattern.

Before applying, review the actual AMI ID in the plan and confirm the owner, CPU architecture, operating system, release date, and patching policy are appropriate.

## 7. Looking up provider environment information

Some data sources do not require a specific ID and instead return details about the current connection context. Example:

~~~hcl
data "aws_caller_identity" "current" {}

data "aws_region" "current" {}

data "aws_availability_zones" "available" {
  state = "available"
}

output "deployment_context" {
  value = {
    account_id = data.aws_caller_identity.current.account_id
    region     = data.aws_region.current.name
    zones      = data.aws_availability_zones.available.names
  }
}
~~~

These data sources let a configuration read the account ID, region, and list of available availability zones from the provider context. They can be used for tagging, validating the deployment environment, or building regional resources.

For instance, picking a subset of zones to create subnets must be designed carefully: zone lists can vary by account, region, and over time. If the configuration requires subnets in specific zones, pass an approved list of zones rather than blindly taking the first two elements.

## 8. Using data source results in resources, locals, and modules

Data source results can be referenced in multiple places within the same module:

~~~hcl
locals {
  network_name = data.aws_vpc.shared.tags["Name"]
  network_cidr = data.aws_vpc.shared.cidr_block
}

resource "aws_subnet" "application" {
  vpc_id            = data.aws_vpc.shared.id
  cidr_block        = var.application_subnet_cidr
  availability_zone = var.availability_zone

  tags = {
    Name    = local.network_name
    Network = local.network_cidr
  }
}

module "application_security" {
  source = "./modules/security"

  vpc_id = data.aws_vpc.shared.id
}
~~~

In this example, the data source is used to read the VPC's tag, CIDR, and ID. Values are centralized in locals or passed to child modules through input variables. This avoids repeating queries and keeps child modules receiving data through a clear input interface.

If an attribute being read might not exist, such as an optional tag, handle the missing case rather than accessing it directly and assuming a value is always present. You can use the **lookup** function with a default value:

~~~hcl
locals {
  network_name = lookup(data.aws_vpc.shared.tags, "Name", "unnamed-network")
}
~~~

The default value should reflect how the system behaves when metadata is missing. If the network name is a mandatory requirement, it is better to validate and fail with a clear error rather than silently falling back to a placeholder name.

## 9. When is a data source read?

Terraform normally reads a data source during the plan phase if its query arguments are known and there are no dependencies waiting for changes during apply. This allows data source results to participate in planning resource changes.

There are cases where Terraform cannot read a data source during plan and defers the query to apply, such as:

- One or more query arguments depend on attributes of a resource not yet created or updated.
- The data source has an explicit dependency on a resource undergoing changes.
- A value required for the query is undetermined at plan time.

When a query is deferred, data source attributes can appear as unknown in the plan. Resources or expressions depending on them may also lack final values until apply.

Example:

~~~hcl
resource "aws_vpc" "application" {
  cidr_block = "10.50.0.0/16"
}

data "aws_subnets" "application" {
  filter {
    name   = "vpc-id"
    values = [aws_vpc.application.id]
  }
}
~~~

The ID of the new VPC cannot be known before the provider creates the VPC. Therefore, Terraform may defer reading subnets until apply. In this example, no subnets have been created by any resource yet, so the query result depends on whether the API returns matching subnets after the VPC is created.

Do not confuse unknown with null. Unknown means Terraform cannot determine the value yet; null represents the absence of a value. When reading a plan, distinguish these two cases to understand why Terraform cannot evaluate downstream attributes yet.

## 10. Dependencies and depends_on

Terraform automatically infers dependencies when an expression references an attribute of another resource or data source. This is the preferred method because dependencies are expressed directly in the configuration.

In some situations, a data source needs to wait for another change even without directly referencing an attribute of that resource. You can declare **depends_on** to express a behavioral dependency:

~~~hcl
resource "aws_ssm_parameter" "application_config" {
  name  = "/application/config"
  type  = "String"
  value = "version-2"
}

data "aws_ssm_parameter" "application_config" {
  name = "/application/config"

  depends_on = [aws_ssm_parameter.application_config]
}
~~~

In this example, the data source reads the parameter after the resource creates or updates that parameter. Because the `name` argument is a fixed string, Terraform cannot infer the dependency from an attribute reference; `depends_on` expresses the requirement to read after writing. This is an illustrative example, not a recommendation to create and re-read the same parameter in every configuration. Adding `depends_on` too broadly can force Terraform to defer data sources to apply, producing plans with many unknown values and reducing visibility before changes happen.

Prefer direct references when the dependency is a data relationship. Use `depends_on` when there is a behavioral dependency that Terraform cannot infer from expressions.

## 11. Using data sources with provider aliases

A data source can also specify a particular provider configuration using the **provider** meta-argument. This is useful when reading data from a different account or region than the default configuration.

Root module:

~~~hcl
provider "aws" {
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "audit"
  region = "ap-northeast-1"
}

data "aws_caller_identity" "primary" {}

data "aws_caller_identity" "audit" {
  provider = aws.audit
}
~~~

The **primary** data source uses the default provider; the **audit** data source uses the aliased configuration. Both results can be compared or used to verify the right account and region before deploying.

If a data source is inside a child module, the child module must declare the required provider and alias using **configuration_aliases**, and the root module passes the corresponding configuration via the module's **providers** argument. This follows the same rules as resources; a data source does not automatically locate a provider alias merely from a region name in a variable.

## 12. Data sources and Terraform state

A data source is a read operation, yet queried values are recorded by Terraform in state for comparison, referencing, and planning. Therefore, do not assume data sources have nothing to do with state.

Points to keep in mind:

- State can contain IDs, names, tags, network addresses, or attributes returned by the data source.
- If the provider returns a sensitive attribute and marks it `sensitive`, Terraform may mask it in display output; state still needs to be protected.
- External changes to the object can alter query results in the next plan run.
- A data source does not transfer resource ownership to the reading module.
- When reading data from Terraform remote state, read permissions on the source state may be broader than the outputs the module actually needs.

With the **terraform_remote_state** data source, use it only when sharing outputs across stacks is necessary and backend access permissions have been evaluated. Anyone with permission to read remote state may gain access to the entire state snapshot depending on the backend and authorization model, not just the published outputs. Avoid using remote state as a secrets store or channel for exchanging sensitive data.

## 13. Common mistakes when using data sources

| Mistake | Cause | Resolution |
|---|---|---|
| Object not found | Wrong ID, unmatched filter, or provider pointing to wrong account/region | Check inputs, provider configuration, and read permissions |
| Filter returns multiple results | Search criteria too broad | Add criteria or use a list-returning data source |
| Accessing first element of an empty list | Not checking result count | Check length and handle missing data cases |
| Using a data source instead of a resource | Expecting Terraform to create a nonexistent object | Declare a resource if the module is responsible for creating and managing the object |
| Plan shows many unknown values | Query depends on an unresolved resource or overly broad `depends_on` | Review dependencies and split stages when needed |
| Reading data from wrong account or region | Data source unintentionally uses default provider | Specify a provider alias and verify account/region |
| Results change between plan runs | Using dynamic filters or `most_recent` | Pin an approved ID or review new results before apply |
| Missing API permissions | Credentials lack read permission for the object | Grant least-privilege read access for the required APIs |
| Assuming data sources write nothing to state | Confusing read-only with not persisting query results | Protect state and inspect attributes returned by the provider |
| Using remote state to share secrets | Underestimating read scope of the source state | Use a secrets manager and share only minimum necessary data |

## 14. Workflow for checking data sources before apply

Before using queried results to create or modify resources, follow these steps:

1. Identify the object or dataset to read and its authoritative data source.
2. Check the provider source, version, and provider configuration in use.
3. Read the data source schema to verify filter arguments and result attributes.
4. Narrow filters and define behavior for zero or multiple results.
5. Verify required API read permissions and confirm the right account, project, subscription, or region.
6. Run **terraform init**, **terraform validate**, and **terraform plan** with the right environment inputs.
7. Review queried values and dependent resources; pay close attention to unknown values or unexpected changes.
8. Only apply after confirming lookup results match the deployment goal.

Example check commands:

~~~bash
terraform init
terraform fmt -check
terraform validate
terraform plan
~~~

A plan does more than show which resources Terraform will create or update; it also reveals when queried data alters resource input attributes. If a data source selects a new AMI, a different VPC, or different subnets than expected, stop and verify the query conditions before applying.

## 15. Conclusion

Data sources allow Terraform to read existing infrastructure data and use the results in configurations without taking over lifecycle ownership of those objects. Data block syntax, filters, and provider configurations determine what data is queried; attribute references build dependencies with resources, modules, and outputs.

Choose the right data source for the provider API, use IDs or sufficiently specific filters, handle empty or multi-result cases, and understand whether queries run during plan or apply. Combining provider aliases, clear dependencies, and plan reviews lets you leverage shared infrastructure while keeping changes controlled and reproducible.
