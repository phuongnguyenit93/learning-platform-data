# Referencing Attributes and Combining Expressions in Configuration

Terraform HCL allows a configuration to retrieve data from input variables, local values, resources, data sources, and modules, and then combine them into new configuration values. These references and expressions connect infrastructure components together, reduce value duplication, and let Terraform automatically determine dependency order.

This lesson guides you through reading attribute references, combining multiple expressions, using built-in functions, and applying them to an AWS network configuration. The focus is on understanding where data comes from, the data type of the result, and the impact of references on the dependency graph.

## 1. What Is an Expression in HCL?

An expression is a part of a configuration that Terraform evaluates to produce a value. That value can be a string, number, boolean, list, set, map, object, or a special value such as **null**.

~~~hcl
variable "environment" {
  type    = string
  default = "dev"
}

locals {
  instance_count = 2
  is_production  = var.environment == "prod"
  name_prefix    = format("demo-%s", var.environment)
}
~~~

In this example:

- **var.environment** is a reference to an input variable.
- **2** is a constant expression of type number.
- **var.environment == "prod"** is a comparison expression returning a boolean.
- **format("demo-%s", var.environment)** is a function call creating a string from a format string and the variable's value.

Expressions can be placed anywhere HCL accepts a value, such as resource arguments, variable values, outputs, conditions, module attributes, or locals blocks. Terraform evaluates expressions within the context of the configuration and the data known at plan or apply time.

## 2. Attribute Reference Syntax

A reference points to a value declared elsewhere in the configuration. The general form usually consists of the object name, attribute name, and optionally an index or key:

~~~hcl
<OBJECT>.<ATTRIBUTE>
<OBJECT>.<ATTRIBUTE>[<INDEX>]
<OBJECT>.<ATTRIBUTE>["<KEY>"]
~~~

For example, **aws_vpc.main.id** references the **id** attribute of the resource with type **aws_vpc** and local name **main**. Terraform uses the name and attribute to identify the value to read.

### 2.1. Referencing Input Variables

Input variables are referenced using the **var** prefix:

~~~hcl
variable "aws_region" {
  type    = string
  default = "ap-southeast-1"
}

provider "aws" {
  region = var.aws_region
}
~~~

**var.aws_region** retrieves the value of the **aws_region** variable. The value can come from a default, a variable file, command-line arguments, environment variables following Terraform conventions, or inputs from an automation system.

When an input value changes, expressions depending on that variable are re-evaluated. For example, changing the region can cause the provider to operate in a different AWS region; you should review the plan and confirm the correct account and region before applying.

### 2.2. Referencing Local Values

Local values are declared in a **locals** block and referenced using the **local** prefix:

~~~hcl
locals {
  project_name = "inventory"
  environment  = "dev"
  name_prefix  = format("%s-%s", local.project_name, local.environment)
}

resource "aws_s3_bucket" "logs" {
  bucket = format("%s-logs", local.name_prefix)
}
~~~

Local values let you assign a name to an expression that is used multiple times. You can declare multiple locals within one or more **locals** blocks. A local is not an input variable; users cannot pass local values from the outside the way they pass **var** variables.

You should use locals for values derived from inputs or other references, such as standardized names, common tags, transformed maps, or filtered lists. This avoids duplicating the same expression across multiple resources.

### 2.3. Referencing Resources

Resources are referenced in the form:

~~~hcl
<RESOURCE_TYPE>.<LOCAL_NAME>.<ATTRIBUTE>
~~~

Example:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.40.0.0/16"
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.40.1.0/24"
}
~~~

The subnet's **vpc_id** attribute retrieves the ID from **aws_vpc.main**. Because the subnet needs the VPC's ID, Terraform understands that the subnet depends on the VPC and can create the VPC before the subnet.

Resource references can retrieve many attributes exposed by the provider, such as **id**, **arn**, **name**, **private_ip**, or **bucket**. Valid attribute names depend on the resource type's schema provided by the provider.

A reference to a resource with multiple instances needs to specify the corresponding instance. With **count**, use an index:

~~~hcl
aws_instance.web[0].id
~~~

With **for_each**, use a key:

~~~hcl
aws_subnet.private["app_a"].id
~~~

### 2.4. Referencing Data Sources

Data sources use the **data** prefix:

~~~hcl
data.<DATA_SOURCE_TYPE>.<LOCAL_NAME>.<ATTRIBUTE>
~~~

Example:

~~~hcl
data "aws_availability_zones" "available" {
  state = "available"
}

locals {
  first_available_zone = data.aws_availability_zones.available.names[0]
}
~~~

**data.aws_availability_zones.available.names** is the list of Availability Zone names returned by the data source; **[0]** gets the first element. This is data queried from AWS, not a resource created by this configuration.

Data sources can be read during the plan phase when the query arguments are known. If an argument only has a value after apply, Terraform may defer reading the data source until apply. In that case, the resulting attribute may appear as unknown in the plan.

### 2.5. Referencing Module Outputs

A module can expose data to the calling module using outputs. From the root module or calling module, the reference takes the form:

~~~hcl
module.<MODULE_CALL_NAME>.<OUTPUT_NAME>
~~~

Example:

~~~hcl
module "network" {
  source = "./modules/network"
}

resource "aws_instance" "web" {
  subnet_id = module.network.public_subnet_id
}
~~~

**module.network.public_subnet_id** retrieves the **public_subnet_id** output from the module call named **network**. The EC2 resource can use that output without needing to know the details of how the child module creates the subnet.

Outputs serve as the data interface between modules. You should expose the values the calling module actually needs, use clear names, and avoid outputting sensitive information unnecessarily.

### 2.6. Special Reference Objects

Terraform provides several objects that can be used in expressions:

| Reference | Meaning |
|---|---|
| **path.module** | Filesystem path of the current module |
| **path.root** | Filesystem path of the root module |
| **path.cwd** | Current working directory of the Terraform process |
| **terraform.workspace** | Name of the current workspace |
| **count.index** | Index of the instance in a resource or module using count |
| **each.key** | Key of the instance currently being processed by for_each |
| **each.value** | Value corresponding to the key in for_each |

**count.index** only exists in the context of a declaration using **count**. **each.key** and **each.value** only exist in the context of a resource or module using **for_each**. These objects cannot be used arbitrarily everywhere in the configuration.

## 3. Combining Expressions

An expression can nest multiple operations, references, and function calls. Terraform evaluates the components according to HCL rules and their data types.

### 3.1. Combining Strings with Template Interpolation

When you need to interpolate expression values into a string, use the **${...}** syntax:

~~~hcl
locals {
  service_name  = "orders"
  environment   = "staging"
  resource_name = "${local.service_name}-${local.environment}-api"
}
~~~

The result of **local.resource_name** is **orders-staging-api**.

A template string can contain multiple expressions:

~~~hcl
locals {
  description = "Service ${var.service_name} in ${var.aws_region}"
}
~~~

If the entire value is a single expression, write that expression directly instead of wrapping it in template interpolation:

~~~hcl
locals {
  normalized_name = lower(trimspace(var.project_name))
}
~~~

Writing it directly makes the type and structure of the expression clear.

### 3.2. Arithmetic, Comparison, and Logical Operators

Operators allow combining values into new expressions.

| Group | Operators | Meaning |
|---|---|---|
| Arithmetic | `+`, `-`, `*`, `/`, `%` | Addition, subtraction, multiplication, division, modulo |
| Comparison | `==`, `!=`, `<`, `<=`, `>`, `>=` | Compare two values |
| Logical | `&&`, `||`, `!` | AND, OR, NOT |
| Conditional | `? :` | Choose one of two values based on a condition |

Example:

~~~hcl
locals {
  total_nodes    = var.web_nodes + var.worker_nodes
  is_production  = var.environment == "prod"
  allow_deletion = var.environment != "prod" && var.allow_destroy
}
~~~

The result of comparison and logical expressions is a boolean. You can use that result as the condition in a conditional expression or a boolean resource argument.

### 3.3. Conditional Expressions

Syntax:

~~~hcl
condition ? true_value : false_value
~~~

Example:

~~~hcl
locals {
  instance_type = var.environment == "prod" ? "t3.large" : "t3.micro"
}
~~~

If **var.environment** is **prod**, the local selects **t3.large**; other environments select **t3.micro**.

Both result branches need compatible data types so Terraform can determine the expression's type. Use conditionals for value selections with clear rules; if an expression becomes too long, extract it into a local with a descriptive name.

### 3.4. For Expressions

A **for** expression transforms a list, tuple, set, map, or object into another collection.

Create a new list:

~~~hcl
locals {
  upper_names = [for name in var.service_names : upper(name)]
}
~~~

Create a new map from an input map:

~~~hcl
locals {
  service_ports = {
    for name, port in var.services : name => port
  }
}
~~~

You can add a filter condition:

~~~hcl
locals {
  production_services = {
    for name, service in var.services :
    name => service
    if service.enabled && service.environment == "prod"
  }
}
~~~

**for** expressions normalize data before passing it to resources or modules. When creating a map, the part before **=>** is the result key, and the part after is the result value. Map keys must be unique; if multiple elements produce the same key, Terraform reports an error unless appropriate grouping syntax is used.

### 3.5. Accessing Collection Elements

Elements can be accessed by index or key:

~~~hcl
locals {
  first_service = var.service_names[0]
  api_port      = var.services["api"]
}
~~~

The **keys**, **values**, and **length** functions help process collections:

~~~hcl
locals {
  service_names = keys(var.services)
  service_ports = values(var.services)
  service_count = length(var.services)
}
~~~

For lists, indices start at **0**. For maps, use keys. If an element does not exist, the access expression may raise an error; check the input structure or use **lookup** and **try** when an intentional fallback value is needed.

## 4. Using Built-in Functions in Expressions

Terraform has built-in functions for working with strings, numbers, collections, encoding, paths, and network data. Functions are called in the form:

~~~hcl
function_name(argument1, argument2, ...)
~~~

A function takes arguments, returns a value, and can be nested with references or other functions.

### 4.1. String Functions

| Function | Purpose | Example |
|---|---|---|
| **lower(string)** | Convert to lowercase | **lower("DEV")** → **"dev"** |
| **upper(string)** | Convert to uppercase | **upper("api")** → **"API"** |
| **trimspace(string)** | Remove leading and trailing whitespace | **trimspace(" api ")** → **"api"** |
| **replace(string, search, replace)** | Replace substring | **replace("a_b", "_", "-")** → **"a-b"** |
| **format(format, args...)** | Format a string | **format("%s-%s", "app", "dev")** → **"app-dev"** |
| **join(separator, list)** | Join list into a string | **join(",", ["a", "b"])** → **"a,b"** |
| **split(separator, string)** | Split string into a list | **split(",", "a,b")** → **["a", "b"]** |

Combined example:

~~~hcl
locals {
  project_slug  = replace(lower(trimspace(var.project_name)), " ", "-")
  resource_name = format("%s-%s-%s", local.project_slug, var.environment, var.component)
}
~~~

Normalizing strings keeps resource names consistent. However, each platform has its own rules for length, valid characters, and uniqueness; string functions do not automatically guarantee that the generated name meets every rule of the target service.

### 4.2. Collection Functions

| Function | Purpose |
|---|---|
| **length(value)** | Count elements or string length |
| **keys(map)** | Return a list of map keys |
| **values(map)** | Return a list of map values |
| **merge(map1, map2, ...)** | Combine multiple maps or objects |
| **lookup(map, key, default)** | Retrieve value by key; return default if absent |
| **concat(list1, list2, ...)** | Concatenate multiple lists |
| **distinct(list)** | Remove duplicate elements |
| **flatten(list)** | Flatten nested lists |
| **toset(value)** | Convert a compatible collection to a set |
| **tolist(value)** | Convert a compatible collection to a list |

Example using **merge** to combine common tags with specific tags:

~~~hcl
locals {
  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "terraform"
  }

  network_tags = merge(local.common_tags, {
    Component = "network"
  })
}
~~~

If two maps share the same key, the value in the map that appears later overrides the earlier value. Thus, in the example, **Component** is added to the common tags map, while any duplicate keys take their values from the last map.

### 4.3. Functions for Validation and Handling Optional Values

Three functions commonly used when handling uncertain inputs:

- **lookup(map, key, default)** returns the key's value if it exists, otherwise returns the default value.
- **try(expression, fallback, ...)** evaluates expressions in order and returns the result of the first expression that does not produce an error.
- **can(expression)** returns true if the expression can be evaluated without error; commonly used in validation.

Example:

~~~hcl
variable "settings" {
  type    = map(string)
  default = {}
}

locals {
  instance_type = lookup(var.settings, "instance_type", "t3.micro")
}
~~~

Example using **try** when a key might not exist in an input map:

~~~hcl
variable "service" {
  type    = map(string)
  default = {}
}

locals {
  description = try(var.service["description"], "No description provided")
}
~~~

**try** is useful when input data has a flexible structure, but it should not be used to hide configuration errors that the author needs to fix. Only provide a fallback when that is the intended behavior.

Example using **can** in variable validation:

~~~hcl
variable "vpc_cidr" {
  type    = string
  default = "10.50.0.0/16"

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr must be a valid IPv4 CIDR range."
  }
}
~~~

Here, **cidrnetmask** validates and calculates the IPv4 subnet mask from a CIDR range. **can** converts the evaluation result into a boolean so validation can report a clear error when the input is invalid.

### 4.4. CIDR Calculation Functions

When configuring networking, CIDR functions help divide an address range into subnets:

- **cidrhost(prefix, hostnum)** calculates a host address within a CIDR range.
- **cidrnetmask(prefix)** returns the IPv4 subnet mask.
- **cidrsubnet(prefix, newbits, netnum)** creates a smaller subnet from an initial CIDR range.
- **cidrsubnets(prefix, newbits...)** creates multiple consecutive subnets according to additional prefix lengths.

Example:

~~~hcl
locals {
  vpc_cidr         = "10.50.0.0/16"
  application_cidr = cidrsubnet(local.vpc_cidr, 8, 1)
  database_cidr    = cidrsubnet(local.vpc_cidr, 8, 2)
}
~~~

With the **10.50.0.0/16** range, adding 8 prefix bits creates **/24** subnets. **netnum** specifies the subnet sequence number within the new bits; the example above creates **10.50.1.0/24** and **10.50.2.0/24** respectively.

You must choose **newbits** and **netnum** so that subnets do not overlap and stay within the parent CIDR range. Terraform can compute addresses, but it does not automatically verify whether the network design fits the system architecture.

## 5. Combining References and Functions in a Real-World Configuration

The following example creates a VPC and multiple application subnets. The configuration combines input variables, a data source, local values, a for expression, CIDR functions, the merge function, and resource attribute references.

### 5.1. Declaring Variables and Data Sources

~~~hcl
variable "project_name" {
  description = "Project name"
  type        = string
  default     = "orders platform"
}

variable "environment" {
  description = "Deployment environment"
  type        = string
  default     = "dev"
}

variable "vpc_cidr" {
  description = "VPC CIDR range"
  type        = string
  default     = "10.50.0.0/16"

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr must be a valid IPv4 CIDR range."
  }
}

variable "subnets" {
  description = "Subnet configuration by name, newbits, netnum, and AZ index"
  type = map(object({
    newbits  = number
    netnum   = number
    az_index = number
  }))

  default = {
    app_a = {
      newbits  = 8
      netnum   = 1
      az_index = 0
    }
    app_b = {
      newbits  = 8
      netnum   = 2
      az_index = 1
    }
  }
}

data "aws_availability_zones" "available" {
  state = "available"
}
~~~

The **subnets** variable is a map of objects. Each key (**app_a**, **app_b**) identifies a subnet name; the accompanying object provides the number of bits used to split the CIDR, the subnet sequence number, and the Availability Zone index.

The data source queries the list of available Availability Zones in the provider's region. The configuration assumes the region has at least two available zones because the two sample subnets use indices 0 and 1 respectively. In another environment, you must choose an appropriate region and indices.

### 5.2. Computing Values with Locals

~~~hcl
locals {
  project_slug = replace(lower(trimspace(var.project_name)), " ", "-")
  name_prefix  = format("%s-%s", local.project_slug, var.environment)

  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "terraform"
  }

  subnet_cidrs = {
    for name, subnet in var.subnets :
    name => cidrsubnet(var.vpc_cidr, subnet.newbits, subnet.netnum)
  }
}
~~~

The locals here perform three transformations:

1. **project_slug** trims leading and trailing whitespace, converts to lowercase, and replaces spaces with hyphens.
2. **name_prefix** uses **format** to combine the project name with the environment.
3. **subnet_cidrs** uses a for expression to iterate over the **var.subnets** map, calls **cidrsubnet** for each object, and creates a new map with the same keys.

With default inputs, **local.project_slug** evaluates to **orders-platform**, **local.name_prefix** evaluates to **orders-platform-dev**, and **local.subnet_cidrs** contains the two ranges **10.50.1.0/24** and **10.50.2.0/24**.

### 5.3. Using References to Create Resources

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr

  tags = merge(local.common_tags, {
    Name = local.name_prefix
  })
}

resource "aws_subnet" "application" {
  for_each = var.subnets

  vpc_id            = aws_vpc.main.id
  cidr_block        = local.subnet_cidrs[each.key]
  availability_zone = data.aws_availability_zones.available.names[each.value.az_index]

  tags = merge(local.common_tags, {
    Name = format("%s-%s", local.name_prefix, each.key)
  })
}

output "subnet_ids" {
  description = "Application subnet IDs by name"
  value = {
    for name, subnet in aws_subnet.application :
    name => subnet.id
  }
}
~~~

The configuration uses several types of references:

- **var.vpc_cidr** retrieves the input CIDR range.
- **local.common_tags** and **local.name_prefix** retrieve values computed in the locals block.
- **aws_vpc.main.id** retrieves the VPC ID to attach the subnets to the right network.
- **data.aws_availability_zones.available.names** retrieves the list of AZs from the data source.
- **each.key** and **each.value** access the key and object of the current instance created by **for_each**.
- **local.subnet_cidrs[each.key]** retrieves the computed CIDR range for the subnet by key.
- **aws_subnet.application** in the output represents the map of resource instances; the for expression converts that map into a map of IDs by subnet name.

During plan, Terraform sees the **aws_vpc.main.id** reference in the subnet resource and knows the VPC must be created before the subnets. The data source and local references also form a data chain for Terraform to compute configuration values. You do not need to add **depends_on** for the VPC-subnet relationship because the dependency is already expressed through the **vpc_id** attribute.

This example only creates a VPC and subnets; it does not create an internet gateway, route tables, NAT gateway, or security rules. Subnet names and CIDR ranges must be checked against actual network planning before deployment. For the purpose of learning expressions, the remaining network components are omitted.

## 6. Understanding Dependencies Inferred from References

Terraform does not just retrieve values from references; Core also uses references to build the dependency graph. If resource B uses an attribute of resource A, Terraform understands that A must be ready before B performs operations needing that value.

~~~mermaid
flowchart TD
    A["var.vpc_cidr"] --> B["aws_vpc.main"]
    B -->|"aws_vpc.main.id"| C["aws_subnet.application"]
    D["data.aws_availability_zones.available.names"] --> C
    E["var.subnets"] --> F["local.subnet_cidrs"]
    F --> C
    C --> G["output subnet_ids"]
~~~

In the diagram:

- Input variables provide initial values.
- Local values transform input data.
- Data sources provide data read from the platform.
- The VPC resource produces an ID used by the subnets.
- The output exposes subnet IDs after the resources are managed.

### 6.1. When Is depends_on Needed?

Usually, attribute references are enough for Terraform to infer dependencies. Only use **depends_on** when there is a relationship requiring an execution order that cannot be expressed through data references.

For example, an operation might require an external configuration or condition already set up by another resource, even without using an output attribute from that resource. In such situations, **depends_on** can declare the dependency explicitly.

Do not use **depends_on** merely to force Terraform to run in an author-preferred order when there is no actual dependency relationship. Overly broad dependencies make plans harder to understand and can force Terraform to defer many values until apply.

## 7. Null, Unknown, and Sensitive Values

These three concepts affect how expressions and plan results are read.

### 7.1. Null Values

**null** represents the absence of a value. For some optional attributes, passing **null** means the same as omitting that attribute; the provider may use a default value or handle it according to the schema.

~~~hcl
variable "description" {
  type    = string
  default = null
}
~~~

Not every attribute accepts **null**. If an attribute is required or its data type does not allow it, Terraform will report an error when evaluating the configuration or validating.

### 7.2. Unknown Values in Plan

Some values only exist after a resource is created. For example, **aws_vpc.main.id** does not exist during the first plan. Terraform can still plan and displays that value as **(known after apply)**.

An unknown value does not mean an error. Terraform preserves the dependency relationship and evaluates the value when apply receives the result from the provider. If an unknown value prevents a calculation or condition from being decided during plan, dependent parts may also remain unknown until apply.

### 7.3. Sensitive Values

When a variable or output is marked **sensitive**, Terraform attempts to mask that value in CLI messages and certain displayed outputs. The sensitive label is not encryption and does not replace access control for state or plan files.

When combining expressions with sensitive data, you must protect every place where the result is stored. Do not put secrets into resource names, tags, logs, or public outputs.

## 8. Common Errors When Referencing and Combining Expressions

### Wrong Name or Prefix in Reference

**var.region**, **local.region**, **data.aws_region.current.name**, and **module.network.region** are different paths. Check where the value is declared and use the correct prefix. Terraform distinguishes local names from input variable names.

### Accessing a Non-Existent Element

The expression **var.subnets["app_c"]** will fail if the map does not contain the **app_c** key. You can use **lookup(var.subnets, "app_c", default_value)** if you want a valid default value, or fix the input key if the missing key is a configuration error.

### Using count.index or each.value in the Wrong Context

**count.index** only exists inside a resource or module using **count**; **each.key** and **each.value** only exist inside a resource or module using **for_each**. If you need to use the value outside that block, put the data into an appropriate variable or local.

### Combining Incompatible Data Types

An attribute might require a string while the expression returns a number, or branches of a conditional expression might have incompatible types. Check the types of variables, outputs, and function return values; use explicit type conversions when needed.

### Using Fallback Functions to Mask Errors

**try** and **lookup** can allow a configuration to continue running with default values. If overused, they can hide incorrect or missing input data. Only use fallbacks when that is the intended behavior and clearly documented.

### Overly Long and Hard-to-Read Expressions

An expression with many nested functions can be hard to inspect. Split steps into local values with meaningful names, such as **project_slug**, **name_prefix**, and **subnet_cidrs**. This makes planning, reviewing, and maintaining easier.

### Hidden Dependencies

If two resources have an ordering relationship without a data reference connecting them, Terraform may not infer the dependency. Express the relationship using outputs or attribute references if appropriate; only add **depends_on** when necessary.

## 9. Principles for Writing Maintainable Expressions

- Use variable, local, and output names that describe business meaning.
- Split complex transformations into multiple locals with clear names.
- Choose specific data types for input variables, especially with maps and objects.
- Prefer direct references so Terraform automatically builds the dependency graph.
- Use built-in functions for common transformations instead of repeating string or CIDR logic in multiple places.
- Check keys, indices, and potentially missing input data before accessing them.
- Only use **try**, **can**, and default values intentionally.
- Review **terraform plan** to verify inferred values, resource actions, and unknown values.
- Do not include credentials or secret data in expressions that construct names, tags, or logs.

## 10. Key Takeaways

Attribute references allow one part of a configuration to retrieve data from variables, locals, resources, data sources, or module outputs. Expressions combine that data using template strings, operators, conditional expressions, for expressions, and built-in functions. When a resource references an attribute of another resource, Terraform usually infers the dependency relationship and orders execution accordingly.

When reading or writing an expression, identify the data source, data type, whether the value might be unknown at plan time, and whether the reference creates the necessary dependency. Those questions keep HCL configurations clear, reviewable, and safer to change.
