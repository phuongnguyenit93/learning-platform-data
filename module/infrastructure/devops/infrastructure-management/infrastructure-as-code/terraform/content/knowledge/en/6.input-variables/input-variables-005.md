# Designing Object and Map Variables for Multi-Resource Configurations

When a Terraform project manages multiple resources with similar structures, creating a separate variable for each resource makes the configuration long, hard to scale, and prone to inconsistency. **object** and **map** variables allow grouping related values into a structure that can be type-checked, passed into modules, and iterated with **for_each**.

This lesson focuses on choosing between object and map, designing nested types such as **map(object(...))**, declaring optional attributes, validating input data, and using those structures to manage multiple resources. The running example uses a deployment object containing environment details and a map of services to create.

## 1. Why Are object and map Needed?

Suppose a system needs to create multiple virtual machines. Each machine has a name, instance type, subnet, and some individual tags. Declaring separate variables for each machine causes the configuration to grow rapidly:

~~~hcl
variable "api_instance_type" {
  type = string
}

variable "api_subnet_id" {
  type = string
}

variable "worker_instance_type" {
  type = string
}

variable "worker_subnet_id" {
  type = string
}
~~~

This approach forces authors to add multiple variables whenever a new resource is added. Values describing the same entity are also split apart, complicating passing data into modules and iterating over resources.

Instead, you can group the attributes of one machine into an object, then use a map to store multiple machines by name:

~~~hcl
variable "instances" {
  type = map(object({
    instance_type = string
    subnet_id     = string
  }))
}
~~~

A single input value can contain multiple instances:

~~~hcl
instances = {
  api = {
    instance_type = "t3.small"
    subnet_id     = "subnet-0123456789abcdef0"
  }

  worker = {
    instance_type = "t3.medium"
    subnet_id     = "subnet-0abcdef0123456789"
  }
}
~~~

The map provides keys to identify each instance; the object provides a uniform attribute structure for each element. Terraform can iterate over the map to create one resource per key.

## 2. Distinguishing map and object

Both map and object store data in key–value pairs, but they serve two different purposes.

| Criterion | map | object |
|---|---|---|
| Keys | String keys that can vary with input data | Attribute names defined in the type |
| Structure | Every value in the map must share the same element type | Each attribute can have its own type |
| Number of attributes | Can have as many keys as the data provides | Has a predefined set of declared attributes |
| Purpose | Store a collection of similar elements identified by key | Describe a data structure with an explicit schema |
| Example | Service names mapped to service configurations | Deployment configuration with region, environment, and tags |

### 2.1. map(T): A Collection of Keys with Values of the Same Type

General type syntax:

~~~hcl
map(TYPE)
~~~

Example of a map of strings:

~~~hcl
variable "subnet_ids" {
  description = "Subnet IDs by zone name"
  type        = map(string)

  default = {
    public_a  = "subnet-0123456789abcdef0"
    private_a = "subnet-0abcdef0123456789"
  }
}
~~~

The configuration can access a value by key:

~~~hcl
locals {
  public_subnet_id = var.subnet_ids["public_a"]
}
~~~

Values in **map(string)** must all be convertible to string. A map is not suitable if each key needs to hold a structure containing multiple attributes with different types.

### 2.2. object({...}): A Structure with Predefined Attributes

Syntax:

~~~hcl
object({
  ATTRIBUTE_NAME = TYPE
  ...
})
~~~

Example:

~~~hcl
variable "deployment" {
  type = object({
    region      = string
    environment = string
    replica     = number
    enabled     = bool
  })
}
~~~

A matching object value:

~~~hcl
deployment = {
  region      = "ap-southeast-1"
  environment = "dev"
  replica     = 2
  enabled     = true
}
~~~

Each attribute has its own type. This structure fits when a module needs a stable input contract, such as environment details, connection settings, or deployment parameters.

Attribute names and data types must be declared in the type constraint. When Terraform converts input data into an object with a specific type, attributes not present in the target schema may be discarded. Therefore, declare all attributes that the module actually uses and do not rely on keys outside the schema.

### 2.3. map(object({...})): Multiple Elements Sharing One Structure

This type is very useful when creating multiple resources of the same kind:

~~~hcl
variable "services" {
  type = map(object({
    instance_type = string
    subnet_id     = string
    port          = number
  }))
}
~~~

The map allows adding or removing services by changing input data. Each element must still conform to the declared object schema.

Example:

~~~hcl
services = {
  api = {
    instance_type = "t3.small"
    subnet_id     = "subnet-0123456789abcdef0"
    port          = 8080
  }

  worker = {
    instance_type = "t3.medium"
    subnet_id     = "subnet-0abcdef0123456789"
    port          = 9090
  }
}
~~~

The **map(object(...))** type combines two traits: flexible map keys to identify multiple elements, while the object schema keeps each element's structure consistent.

### 2.4. An object Containing a Nested map

You can use an object for the top-level structure and a map for a resource group with a variable count:

~~~hcl
variable "deployment" {
  type = object({
    region      = string
    environment = string
    tags        = map(string)
    services    = map(object({
      instance_type = string
      subnet_id     = string
    }))
  })
}
~~~

In this example, **region**, **environment**, and **tags** are fixed attributes of a deployment. **services** is a map that can contain varying numbers of services.

This is a common design pattern: the outer object defines the module's configuration contract; the inner map represents the set of resources to iterate over.

## 3. Declaring Optional Attributes with optional()

Not every element needs to supply all attributes. Terraform supports **optional()** in object type constraints to declare attributes that can be omitted.

Syntax:

~~~hcl
optional(TYPE)
optional(TYPE, DEFAULT)
~~~

- **optional(TYPE)** allows omitting the attribute; if no value is given, the attribute receives **null**.
- **optional(TYPE, DEFAULT)** allows omitting the attribute and uses the declared default value. The default value is also used when the attribute receives **null**.

Optional object attributes have been available since Terraform 1.3.0. Projects using this syntax should set the corresponding Terraform version constraint.

Example:

~~~hcl
variable "service" {
  type = object({
    name        = string
    instance_type = optional(string, "t3.micro")
    enabled     = optional(bool, true)
    description = optional(string)
  })
}
~~~

When the user only passes:

~~~hcl
service = {
  name = "api"
}
~~~

Terraform applies default values for **instance_type** and **enabled**. The **description** attribute has no default, so it receives **null**.

Optional values can be used in expressions:

~~~hcl
locals {
  description = var.service.description == null ? "No description" : var.service.description
}
~~~

If possible, declare the default directly in **optional()** so downstream expressions are simpler:

~~~hcl
variable "service" {
  type = object({
    name        = string
    description = optional(string, "No description")
  })
}
~~~

### 3.1. Nested Optional Attributes

An object can contain an optional map, or a map can have object elements with optional attributes:

~~~hcl
variable "services" {
  type = map(object({
    instance_type = string
    subnet_id     = string
    enabled       = optional(bool, true)
    tags          = optional(map(string), {})
  }))

  default = {}
}
~~~

Each service must declare **instance_type** and **subnet_id**. If **enabled** is omitted, Terraform treats the service as enabled. If **tags** is omitted, Terraform uses an empty map.

By setting defaults on optional attributes, resources can reference **each.value.enabled** and **each.value.tags** directly without handling null cases separately.

## 4. Validating Input Data with validation

Type constraints check the shape and data types. However, a value with the right type may still be invalid under business rules. For example, an environment name can be any string, yet the system only allows **dev**, **staging**, and **prod**.

A **validation** block in an input variable checks those rules and returns clear messages.

### 4.1. Validating Object Attributes

~~~hcl
variable "deployment" {
  type = object({
    environment = string
    region      = string
  })

  validation {
    condition = contains(
      ["dev", "staging", "prod"],
      var.deployment.environment
    )
    error_message = "environment must be dev, staging, or prod."
  }

  validation {
    condition     = length(trimspace(var.deployment.region)) > 0
    error_message = "region cannot be empty."
  }
}
~~~

**contains(list, value)** checks whether a value is in a list. **trimspace()** strips leading and trailing whitespace from a string before checking its length.

### 4.2. Validating Every Element in a map(object)

You can use a **for** expression to iterate over each element, then use **alltrue()** to confirm all conditions hold:

~~~hcl
variable "services" {
  type = map(object({
    instance_type = string
    subnet_id     = string
  }))

  default = {}

  validation {
    condition = alltrue([
      for name, service in var.services :
      length(trimspace(name)) > 0 &&
      try(length(trimspace(service.instance_type)) > 0, false) &&
      try(length(trimspace(service.subnet_id)) > 0, false)
    ])

    error_message = "Each service must have a valid name, instance_type, and subnet_id."
  }
}
~~~

How this check works:

1. The **for** expression iterates over each key and object pair in the map.
2. Each element produces a boolean result.
3. **alltrue()** returns true when all results are true.
4. If an element fails the condition, Terraform reports **error_message**.

**alltrue([])** returns true. Therefore, an empty map is accepted in this example. If the module requires at least one service, add the condition **length(var.services) > 0**.

### 4.3. Combining Multiple Validations

A variable can have multiple **validation** blocks, each checking a group of rules. Separate independent conditions so error messages pinpoint the issue rather than combining everything into one hard-to-read expression.

You can validate:

- Values belong to an allowed list.
- Strings are non-empty after trimming whitespace.
- Element counts fall within limits.
- Each element in a map has required attributes.
- CIDRs or data formats meet requirements.

Validation checks input data inside Terraform. It does not replace checking permissions, subnet existence, or whether an instance type is supported in the target region.

## 5. Using map(object) to Create Multiple Resources with for_each

When a map has stable keys, **for_each** can create one resource instance per element. Each instance is accessed through **each.key** and **each.value**.

Variable declaration example:

~~~hcl
variable "services" {
  type = map(object({
    instance_type = string
    subnet_id     = string
    enabled       = optional(bool, true)
    tags          = optional(map(string), {})
  }))

  default = {}
}

variable "ami_id" {
  description = "AMI ID used for EC2 instances"
  type        = string
}

variable "common_tags" {
  description = "Tags applied to all services"
  type        = map(string)
  default     = {}
}
~~~

Using **for_each** to create instances:

~~~hcl
resource "aws_instance" "service" {
  for_each = {
    for name, service in var.services :
    name => service
    if service.enabled
  }

  ami           = var.ami_id
  instance_type = each.value.instance_type
  subnet_id     = each.value.subnet_id

  tags = merge(var.common_tags, each.value.tags, {
    Name = each.key
  })
}
~~~

In the resource:

- **for_each** receives a map containing only services with **enabled = true**.
- **each.key** is the service name, such as **api** or **worker**.
- **each.value.instance_type** retrieves the EC2 instance type.
- **each.value.subnet_id** selects the subnet for the instance.
- **merge()** combines common tags, specific tags, and the **Name** tag from the map key.

The result is stored in state at addresses like **aws_instance.service["api"]**. Map keys become part of the resource address, so key names should be stable and carry business meaning. Changing a key may cause Terraform to treat the old instance as removed and create a new instance, unless an appropriate state address move workflow is performed.

The keys of **for_each** must be known at plan time. Do not use IDs that only exist after apply as map keys; use names or pre-known identifiers so Terraform can determine the set of instances to create.

### 5.1. Returning Results as a Map Output

You can expose the IDs of all instances via an output:

~~~hcl
output "service_instance_ids" {
  description = "EC2 instance IDs by service name"
  value = {
    for name, instance in aws_instance.service :
    name => instance.id
  }
}
~~~

The output returns a map with the same service keys and the corresponding instance IDs as values. Calling modules can use this output to connect with other components.

### 5.2. Combining Maps with merge and for Expressions

Besides creating resources, **for** expressions can transform data before passing it into a module:

~~~hcl
locals {
  service_names = keys(var.services)

  enabled_services = {
    for name, service in var.services :
    name => service
    if service.enabled
  }

  service_tags = {
    for name, service in var.services :
    name => merge(var.common_tags, service.tags, {
      Name = name
    })
  }
}
~~~

**keys()** gets the list of keys; **for** filters elements or builds a new map; **merge()** combines tag maps. Use clearly named locals to express each transformation step and reuse results.

## 6. Complete Example: Multi-Service Deployment Configuration

This example uses a top-level object containing the region, environment, common tags, and a map of services. Each service has its own EC2 configuration and can be enabled or disabled.

### 6.1. Variable Declarations

File **variables.tf**:

~~~hcl
variable "ami_id" {
  description = "Valid AMI ID in the selected AWS region"
  type        = string
}

variable "deployment" {
  description = "Deployment configuration and list of services"
  nullable    = false

  type = object({
    region      = string
    environment = string
    common_tags = optional(map(string), {})

    services = map(object({
      instance_type = string
      subnet_id     = string
      enabled       = optional(bool, true)
      tags          = optional(map(string), {})
    }))
  })

  validation {
    condition = contains(
      ["dev", "staging", "prod"],
      var.deployment.environment
    )
    error_message = "environment must be dev, staging, or prod."
  }

  validation {
    condition     = length(trimspace(var.deployment.region)) > 0
    error_message = "region cannot be empty."
  }

  validation {
    condition = alltrue([
      for name, service in var.deployment.services :
      length(trimspace(name)) > 0 &&
      try(length(trimspace(service.instance_type)) > 0, false) &&
      try(length(trimspace(service.subnet_id)) > 0, false)
    ])

    error_message = "Each service must have a valid name, instance_type, and subnet_id."
  }
}
~~~

**nullable = false** requires the entire **deployment** variable to have a value. The **common_tags**, **enabled**, and **tags** attributes have defaults so callers can omit them.

### 6.2. Provider and Resource Configuration

File **main.tf**:

~~~hcl
terraform {
  required_version = ">= 1.3.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.deployment.region
}

locals {
  enabled_services = {
    for name, service in var.deployment.services :
    name => service
    if service.enabled
  }
}

resource "aws_instance" "service" {
  for_each = local.enabled_services

  ami           = var.ami_id
  instance_type = each.value.instance_type
  subnet_id     = each.value.subnet_id

  tags = merge(var.deployment.common_tags, each.value.tags, {
    Name        = each.key
    Environment = var.deployment.environment
    ManagedBy   = "terraform"
  })
}

output "instance_ids" {
  description = "Instance IDs by enabled service name"
  value = {
    for name, instance in aws_instance.service :
    name => instance.id
  }
}
~~~

The **aws_instance.service** resource only creates instances for elements with **enabled = true**. When modifying the map configuration, Terraform can add, update, or remove the corresponding instances in the plan.

### 6.3. Providing Data in terraform.tfvars

File **terraform.tfvars**:

~~~hcl
ami_id = "ami-0123456789abcdef0"

deployment = {
  region      = "ap-southeast-1"
  environment = "dev"

  common_tags = {
    Project = "commerce"
    Owner   = "platform-team"
  }

  services = {
    api = {
      instance_type = "t3.small"
      subnet_id     = "subnet-0123456789abcdef0"

      tags = {
        Component = "api"
      }
    }

    worker = {
      instance_type = "t3.medium"
      subnet_id     = "subnet-0abcdef0123456789"
      enabled       = false
    }
  }
}
~~~

The IDs in the example are illustrative values. When practicing, replace the AMI ID and subnet IDs with values that actually exist in your active account and region. Terraform needs AWS credentials with appropriate permissions. The **terraform plan** command previews which instances will be created; only apply after confirming the account, region, cost, and planned changes.

With the sample data, **api** is enabled and therefore appears in the filtered resource map. **worker** has **enabled = false**, so it is not created. If the **enabled** attribute is omitted from **api**, the default value **true** is used.

## 7. Passing object and map into a Child Module

Modules package infrastructure logic and enable reuse across multiple root modules. Object and map variables form a clear input interface for a module.

Example of a root module passing the deployment configuration to a **compute** module:

~~~hcl
module "compute" {
  source = "./modules/compute"

  ami_id     = var.ami_id
  deployment = var.deployment
}
~~~

The child module declares a variable with the required structure:

~~~hcl
variable "deployment" {
  type = object({
    region      = string
    environment = string
    common_tags = optional(map(string), {})

    services = map(object({
      instance_type = string
      subnet_id     = string
      enabled       = optional(bool, true)
      tags          = optional(map(string), {})
    }))
  })
}
~~~

Passing the entire object gives the child module a consistent configuration. If the child module only needs part of the data, design a smaller input to reduce coupling to the external structure. Avoid copying too many unused attributes into the module interface.

## 8. Choosing the Right Data Structure

You can use the following rules to choose types:

| Need | Suitable Type | Example |
|---|---|---|
| A set of keys with values of the same type | **map(string)** or **map(number)** | Map of subnet IDs, ports, CIDRs |
| An object with fixed attributes of different types | **object({...})** | Region, environment, replica |
| Multiple resources with the same schema | **map(object({...}))** | Multiple EC2 instances or services |
| A top-level configuration containing multiple data groups | **object({...})** with nested maps | Deployment with services and common_tags |
| An ordered list that may contain duplicate values | **list(TYPE)** | List of CIDRs or AZ names |
| An unordered collection without duplicates | **set(TYPE)** | Set of unique group names or IDs |

Do not choose **map(any)** simply to accept any structure. In a type constraint, **any** is a placeholder for Terraform to find a matching type for the values; it does not turn a map into an arbitrary container of unrelated types. When the structure is known, declare specific types so input errors are caught early and the module interface stays clear.

## 9. Common Mistakes When Designing object and map

### Elements in a map Do Not Share the Same Structure

If **map(object({...}))** is declared, each element must satisfy the object schema. A service missing a required attribute or having a wrong type causes Terraform to reject the input value. Use **optional()** for attributes that can genuinely be omitted and set intentional defaults.

### Using map When a Fixed-Schema Structure Is Needed

If the configuration always has **region**, **environment**, and **services** attributes, a top-level object expresses the contract more clearly than a map that cannot describe per-field types.

### Using object for a List of Frequently Changing Keys

If each key is a new resource added or removed by users, a map is usually more suitable. An object fits a fixed set of attributes.

### Forgetting to Handle optional Attributes Receiving null

With **optional(TYPE)** without a default, an omitted attribute receives **null**. If a resource needs a specific value, use **optional(TYPE, DEFAULT)** or handle null using conditional expressions or appropriate functions.

### Using Unstable Map Keys for for_each

Map keys become part of the resource address in state. If a key changes based on an ID created after apply or volatile data, Terraform may treat it as a different resource. Prefer stable keys with business meaning such as **api**, **worker**, **database**.

### Not Validating Data Before Creating Resources

The string type does not guarantee a subnet ID exists or an instance type is supported in a region. Use validation to check rules verifiable from inputs; use plan and providers to catch platform-level issues.

### Merging Tag Maps in the Wrong Order

In **merge(map1, map2, ...)**, values in later maps override matching keys in earlier maps. Order them intentionally to determine which tag takes precedence. For example, a module-generated **Name** tag can be placed last to ensure consistency.

## 10. Protecting Input Data and State

Objects and maps can hold many kinds of data, including sensitive information. If a variable contains secrets, you can mark **sensitive = true** so Terraform masks values in certain CLI outputs:

~~~hcl
variable "service_secrets" {
  description = "Secret information provided to services"
  type        = map(string)
  sensitive   = true
}
~~~

The **sensitive** label only controls how Terraform displays values in supported outputs. Values may still be stored in state or plan files. Therefore, protect the backend, plan artifacts, and repository access permissions.

Do not mark an entire map used as **for_each** keys as sensitive if Terraform needs to display or determine resource keys from that map. Separate secrets into a dedicated variable, pass them only into the specific attributes that need them, and restrict state read permissions.

For non-secret data, constrain schemas, validate inputs, and avoid storing unnecessary fields. A clear object structure tells callers exactly what data the module accepts.

## 11. Workflow for Designing Variables for a Multi-Resource Module

When designing an input interface, you can follow this sequence:

1. Identify attributes shared across the entire deployment, such as region, environment, and common tags.
2. Identify resource groups that can scale up or down in count, and model them as maps.
3. Describe the structure of each element using an object with explicit type constraints.
4. Choose required and optional attributes; only set defaults when reasonable default values exist.
5. Write validations for business rules that can be checked before calling providers.
6. Use **for_each** with stable keys to create resources.
7. Use **merge**, **for**, and local values to normalize shared and resource-specific data.
8. Expose outputs as maps so calling modules can reference items by key.
9. Run **terraform fmt**, **terraform validate**, and **terraform plan** to verify the configuration and expected impact.

A good interface lets callers add a new element simply by updating input data while keeping the resource and module structure unchanged.

## 12. Key Takeaways

**object** describes a structure with predefined attributes and data types. **map(T)** describes a flexible collection of keys with values of the same type. **map(object({...}))** combines both ideas: each key identifies a resource, while the object defines the attributes that resource needs.

When designing multi-resource configurations, use objects for configuration contracts, maps for variable-count element sets, **optional()** for omissible attributes, and validation for input rules. Combined with **for_each**, these structures make Terraform modules easy to extend while keeping data types, resource addresses, and configuration flow clear.
