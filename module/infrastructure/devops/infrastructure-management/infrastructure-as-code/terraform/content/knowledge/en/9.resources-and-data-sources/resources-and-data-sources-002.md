# Distinguishing Configuration Arguments from Provider-Computed Attributes

When declaring a resource or data source in Terraform, HCL can contain values that the configuration author must provide and values that are only returned by the provider after reading or creating the resource. Distinguishing between these two groups helps avoid accidentally assigning read-only attributes, understand execution plan output accurately, and know when a value can only be used after apply.

In managing infrastructure with Terraform and HCL, a resource describes an object whose lifecycle Terraform manages, whereas a data source queries information from an existing object or service. The provider defines a schema for each resource and data source. The schema specifies which fields must be configured, which fields can be omitted, and which fields are computed by the provider.

## 1. Configuration arguments and output attributes

A resource block has the form:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

The expressions `ami` and `instance_type` are configuration arguments supplied by the author for the resource. Terraform passes these values to the provider to create or modify the virtual machine. After the provider interacts with the platform's API, it can return details such as ID, ARN, IP address, or current status.

You can read the values returned by the provider by referencing the resource:

```hcl
output "instance_id" {
  description = "ID of the managed virtual machine"
  value       = aws_instance.web.id
}

output "instance_public_ip" {
  description = "Public IPv4 address of the virtual machine"
  value       = aws_instance.web.public_ip
}
```

`aws_instance.web.id` and `aws_instance.web.public_ip` are output attributes read from state after the provider supplies the values. The configuration author does not manually set the ID or IP address assigned by AWS to the virtual machine. Terraform uses those attributes to pass data between resources, generate outputs, and build the dependency graph.

In Terraform documentation, *argument* generally refers to a configuration value passed into a block by the user; *attribute* generally refers to a value readable from a resource or data source. In HCL syntax, both appear as `name = expression`, but their writability and meaning are governed by the provider schema.

## 2. Provider schema: Required, Optional, and Computed

The provider defines a schema for each resource and data source. For resources, common schema states are:

| Schema state | Meaning | Usage |
|---|---|---|
| Required | Configuration author must supply a value | Omitting the field makes the configuration invalid |
| Optional | Configuration author may supply or omit it | Provider handles it per schema and API when omitted |
| Computed | Provider determines and returns the value | Read-only from the resource or data source; do not assign in config |
| Optional + Computed | Value can be configured; if omitted, the provider can determine it automatically | Used when a field can be set by the user or populated by the provider/API |

The labels `Required`, `Optional`, and `Computed` are properties of the provider schema, not keywords that users add to an HCL block. Whether a specific field is required or computed depends on the resource type, data source, and provider version in use. Read the documentation for the exact version before writing configuration.

Illustrative example with `aws_instance`:

- `ami` and `instance_type` are arguments that must be configured to define the virtual machine.
- `id` and `arn` are attributes returned by AWS/the provider.
- `public_ip` may only have a value after the virtual machine is created and assigned a public IP address.

Do not assume that fields with the same name across different providers share the same schema state. Always check the specific resource documentation.

## 3. Required arguments: mandatory configuration values

A Required argument must be declared with a type-compatible value. The value can be a literal, input variable, local value, or reference to another resource.

```hcl
variable "ami_id" {
  type        = string
  description = "AMI ID used to create the server"
}

variable "instance_type" {
  type        = string
  description = "EC2 instance type"
  default     = "t3.micro"
}

resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

In this example, `ami` receives its value through `var.ami_id`; the module caller must provide this variable because it has no default. `instance_type` is also assigned to the resource, but the module provides a default for the input variable so the caller can omit it.

A Required argument does not necessarily have to have a value known at plan time. If the value depends on a resource yet to be created, Terraform can mark the value as unknown in the plan and resolve it after apply. The important conditions are that Terraform can infer the dependency and the provider accepts the value at the corresponding execution stage.

## 4. Optional arguments: can be omitted or explicitly set

Optional arguments allow a configuration to omit a field. When omitted, the provider may let the API apply a default, read the current value, or follow specific behavior described in the provider documentation. Not every Optional argument has a fixed default value.

For example, a resource may allow omitting tags:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

If you want to set tags explicitly, you can provide a map:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Name        = "web-server"
    Environment = "development"
    ManagedBy   = "Terraform"
  }
}
```

When distinguishing between omitting a field and setting an empty value, read the provider documentation. For some properties, omitting versus assigning `[]`, `{}`, or `null` can produce different behavior. Especially for properties affecting networking, encryption, backups, or access permissions, set values deliberately and inspect the plan before applying.

## 5. Computed attributes: provider-returned, user read-only

Computed attributes are determined by the provider based on API data, resource creation results, or current state. Users can reference these attributes in expressions, but cannot assign an arbitrary value in the resource block.

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
}

output "instance_arn" {
  value       = aws_instance.web.arn
  description = "ARN assigned by AWS for the EC2 instance"
}
```

`arn` is a value returned by the provider. If you try to write `arn = "arn:aws:ec2:..."` inside the `aws_instance` block, Terraform reports an unsupported argument or invalid configuration because that attribute is not a configurable input.

Computed attributes can contain:

- Platform-assigned identifiers, such as ID or ARN.
- Network addresses assigned after creation.
- Endpoints, hostnames, or connection details returned by a service.
- Status or metadata read by the provider from the API.

These values are typically stored in state after the provider reads or creates the object. Configurations can use them to wire resources together, such as passing a subnet ID into another resource or publishing an endpoint via an output.

## 6. Optional and Computed attributes

Some fields can both be configured by the user and determined by the provider when omitted. The schema marks these as Optional and Computed. This state is commonly used when a service can pick a value automatically while still allowing the user to override it.

General example:

```hcl
resource "example_service" "app" {
  name = "catalog-api"
  # service_class can be determined by the provider or service
  # if the configuration does not supply a value.
}
```

`example_service` is an illustrative resource name, not a specific provider's resource. If the provider documentation confirms that `service_class` is Optional and Computed, the user can omit it to let the provider/API select a value, or set a value explicitly when control is needed.

Do not assume an Optional attribute is Optional + Computed. If the schema marks it only as Optional, omitting it may behave differently than a field the provider actively computes. Provider documentation and plan output are the authoritative sources for actual behavior.

## 7. Data sources: query arguments and result attributes

A data source uses a `data` block to read information from an existing object or service. It does not create or manage the object's lifecycle like a resource. A data source schema also separates the input values needed for querying from the result attributes returned by the provider.

Example finding a suitable AMI on AWS:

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
  instance_type = "t3.micro"
}
```

In the data source:

- `most_recent`, `owners`, and the conditions in `filter` are query inputs.
- `data.aws_ami.ubuntu.id` is the result value returned by the provider after finding a matching AMI.
- The EC2 resource uses the ID returned by the data source as its `ami` argument.

This illustrates combining queried data with a managed resource. The configuration author specifies search criteria; the provider executes the query and supplies the result. If multiple AMIs match, `most_recent = true` selects the newest one according to the provider's definition.

## 8. Unknown values in an execution plan

When Terraform cannot know a value until the provider performs the operation, the plan displays that value as `(known after apply)`. This is an unknown state, distinct from `null` or an omitted attribute.

Example:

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

`aws_vpc.main.id` is only assigned by AWS after the VPC is created. Therefore, when planning an initial creation, the subnet's `vpc_id` value may appear as `(known after apply)`. Terraform still knows the subnet depends on the VPC through the direct reference, so it can order creation properly.

Unknown values typically appear when:

- A new resource has not been created yet, so its ID or ARN does not exist.
- An attribute depends on the result of an apply operation.
- A data source can only be read after a dependent resource is created or updated.
- A provider only determines a field when querying or updating the object.

Do not replace unknown values with empty strings or dummy values just to make the plan look complete. Keep the data reference so Terraform can build the dependency graph and receive the real value from the provider.

## 9. When Terraform reads a data source

Terraform attempts to read a data source during the plan phase if all query arguments are known. If an argument depends on a value only available after apply, reading can be deferred to the apply phase; in that case, result attributes may also be unknown in the plan.

General example:

```hcl
resource "example_network" "main" {
  name = "application-network"
}

data "example_network_details" "main" {
  network_id = example_network.main.id
}
```

The two resource and data source blocks above are schema illustrations. Because `network_id` depends on the ID of the new network, Terraform may not be able to read the data source during plan. After the network is created, the provider can execute the query and return the result attributes.

When reading a plan, distinguish between a data source already read with results available during plan and a data source marked to be read during apply. If the resulting data is used in another resource, unknown values can propagate to dependent arguments; this is normal behavior when dependencies have not completed yet.

Do not mechanically add `depends_on` to every data source. A direct reference to a resource's output is usually enough for Terraform to infer the dependency. Only use explicit dependencies when a real relationship exists that expressions cannot express, and understand that doing so can cause the data source to be read later.

## 10. Inspecting schemas and checking provider documentation

When it is unclear whether a field is a configuration argument or a computed attribute, look up the documentation for the exact resource or data source and exact provider version. Documentation typically divides content into:

- **Argument Reference:** arguments the user can or must configure.
- **Attribute Reference:** attributes readable from the object after the provider queries or creates the resource.

You can inspect the schema of providers Terraform has installed using:

```bash
terraform providers schema -json
```

This command outputs the schema as JSON, including resource, data source, and attribute details. This is machine-readable output useful for verification tools or automated lookups. Do not infer writability from attribute names alone; check schema flags and provider documentation.

A workflow for checking a specific field:

1. Determine whether the field belongs to a resource or a data source.
2. Open the documentation for the exact provider and locked version.
3. Locate the field under Argument Reference or Attribute Reference.
4. Identify whether the field is Required, Optional, Computed, or Optional + Computed.
5. Write appropriate HCL, run `terraform validate`, and generate a plan to observe the result.

## 11. Impact on state and cross-resource references

The provider reads and writes an object's values into state. State holds the mapping between Terraform addresses and actual objects, along with attributes the provider needs to continue management. Computed attributes are an essential part of this data.

For example, one resource can supply a subnet ID to another resource:

```hcl
resource "aws_subnet" "app" {
  vpc_id            = aws_vpc.main.id
  cidr_block        = "10.20.1.0/24"
  availability_zone = "ap-southeast-1a"
}

resource "aws_security_group" "app" {
  name   = "application-sg"
  vpc_id = aws_subnet.app.vpc_id
}
```

In this case, `aws_subnet.app.vpc_id` is a readable attribute on the subnet resource. Terraform recognizes the dependency via the reference and uses the data recorded by the provider in state.

State can contain sensitive information even when a value is marked `sensitive`. Therefore, protect the backend, access permissions, encryption, and state backups. Do not edit state directly to alter computed values; if infrastructure needs to change, update the appropriate configuration arguments and review the plan.

## 12. Common errors when confusing arguments and computed attributes

| Error or situation | Common cause | Resolution |
|---|---|---|
| `Unsupported argument` | Assigning a computed attribute or a name missing from the schema in a resource | Check Argument Reference and remove unsupported assignment |
| Missing required argument | Failing to supply an argument required by the schema | Provide a value directly or via an input variable |
| Value shows `(known after apply)` | Provider only returns the value after creating or reading the object | Keep the reference and let Terraform resolve it after apply |
| Data source read during apply | Query argument depends on a value unknown at plan time | Verify dependencies and allow reading after the resource is ready |
| Plan proposes unexpected changes | Explicitly setting an optional field with different default behavior, or provider/API returns a different value | Read per-attribute diff and provider documentation before applying |
| Computed value does not update as expected | Provider has not refreshed or the object changed outside Terraform | Run plan/refresh per workflow and verify actual state |

Do not use `ignore_changes` to hide every difference between configuration and provider-computed attributes. This lifecycle rule is only appropriate when there is a specific operational reason and it is clear which attribute is managed by another system. Misuse can cause Terraform to overlook drift that needs attention.

## 13. Comprehensive example: querying an AMI and creating an EC2 instance

The example below clearly shows data source query inputs, computed values from the query result, and resource configuration arguments:

```hcl
variable "instance_type" {
  type        = string
  description = "EC2 instance type"
  default     = "t3.micro"
}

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
  instance_type = var.instance_type

  tags = {
    Name = "web-server"
  }
}

output "selected_ami_id" {
  value       = data.aws_ami.ubuntu.id
  description = "AMI ID found by the data source"
}

output "created_instance_id" {
  value       = aws_instance.web.id
  description = "EC2 instance ID assigned by AWS after creation"
}
```

Data flow:

1. The data source receives query criteria `most_recent`, `owners`, and `filter`.
2. The provider queries AWS and returns the `id` attribute of the matching AMI.
3. The EC2 resource takes `data.aws_ami.ubuntu.id` as the `ami` configuration argument.
4. AWS creates the virtual machine and the provider returns `aws_instance.web.id`.
5. Outputs publish provider-returned values for users or other configurations to reference.

On the initial plan, the data source can usually be read immediately because the query criteria are already known. The AMI ID appears in the plan once the query completes. The ID of the new EC2 instance is usually known only after apply. Reviewers need to distinguish which values are known inputs and which are results supplied by the provider.

## 14. Best practices

When working with resources and data sources:

1. Read the schema and provider documentation before adding a field to HCL.
2. Supply all Required arguments and only set Optional fields deliberately.
3. Reference Computed attributes rather than trying to assign values to them.
4. Use data sources to query required objects or metadata; use resources to manage object lifecycles.
5. Keep direct references between resources so Terraform builds the dependency graph.
6. Understand that unknown in a plan is normally the result of values only known after apply.
7. Review plan changes and protect state because state can contain sensitive attributes.

Properly distinguishing configuration arguments from provider-computed attributes ensures HCL accurately reflects the provider interface. Operators know which values must be entered, which values the provider will return, and when data becomes available. This makes the dependency graph, execution plan, and state easier to understand, while reducing errors from attempting to write read-only attributes or assuming data exists before the provider completes its operations.
