# Using Splat Expressions and Understanding Result Shapes

## Objectives

A splat expression is a shorthand syntax in HCL for retrieving the same attribute or nested element from multiple elements of a collection. Instead of writing a separate loop for each attribute, you can use the [*] operator to project data from a list, tuple, or set into a resulting tuple.

This lesson belongs to the DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM module. The module guides hands-on infrastructure management with Terraform and HCL, from providers, resources, and modules to the plan/apply workflow and dependency graph; it also helps you understand how to protect state, use backends and locking, detect drift, test changes, and integrate CI/CD for controlled infrastructure deployment. In this module, splat expressions help read outputs from multiple resources, handle resources created with count, and standardize output data so other modules or pipelines can consume it.

After completing this lesson, you will be able to:

- Recognize the full splat expression syntax and how it projects attributes from each element.
- Predict the result shape when splatting a list, tuple, set, single object, or null.
- Distinguish modern splat expressions [*] from the legacy attribute-only splat syntax .*.
- Choose for expressions when data is a map or when you need to construct a list/object with an explicit shape.
- Use splat to output attributes from resources or modules created with count.
- Inspect expressions and result types using terraform console.

## What Problem Does a Splat Expression Solve?

Suppose a configuration has multiple virtual machines and you need to retrieve the IP addresses of all machines. If you use a for expression, you can write:

~~~hcl
[for instance in aws_instance.web : instance.private_ip]
~~~

With a splat expression, the shorter form is:

~~~hcl
aws_instance.web[*].private_ip
~~~

Both expressions iterate over each element of the collection and retrieve the private_ip attribute. Splat is especially convenient when projecting a simple attribute from a list of resources created with count.

A modern splat expression has the general form:

~~~hcl
collection[*].attribute
collection[*].nested.attribute
collection[*].map_key
collection[*][index]
~~~

The part after [*] is applied to each element in the collection. The result is a tuple containing the extracted values in the order of the input collection. If the collection has three elements, the result usually has three corresponding elements.

## Example Configuration with a List of Objects

Consider a list of servers described by an input variable:

~~~hcl
variable "servers" {
  description = "List of application servers."
  type = list(object({
    name       = string
    private_ip = string
    role       = string
  }))

  default = [
    {
      name       = "api-01"
      private_ip = "10.0.1.10"
      role       = "api"
    },
    {
      name       = "api-02"
      private_ip = "10.0.1.11"
      role       = "api"
    },
    {
      name       = "worker-01"
      private_ip = "10.0.2.20"
      role       = "worker"
    }
  ]
}
~~~

You can extract names and IP addresses using locals:

~~~hcl
locals {
  server_names = var.servers[*].name
  private_ips  = var.servers[*].private_ip
  server_roles = var.servers[*].role
}
~~~

The expressions return respectively:

~~~hcl
server_names = ["api-01", "api-02", "worker-01"]
private_ips  = ["10.0.1.10", "10.0.1.11", "10.0.2.20"]
server_roles = ["api", "api", "worker"]
~~~

Each position in the result corresponds to the same position in the input collection. For example, the second element of private_ips belongs to the second element of servers, namely api-02. Splat does not sort or group data; it preserves the order of the source list or tuple.

You can also access deeper attributes inside objects. Suppose each server also has a tags map; the expression var.servers[*].tags["owner"] retrieves the owner value for each server. If any element does not contain the owner key, key access can cause an error; ensure input data is complete or use appropriate checking expressions.

## Result Shape by Input Type

A splat expression applies directly to lists, tuples, and sets. It produces a tuple consisting of the results projected from each element.

| Input Value | How Splat Processes It | Result Shape |
|---|---|---|
| List | Iterates over each element in list order | Tuple, preserving element order |
| Tuple | Iterates over each element in tuple order | Tuple |
| Set | Iterates over set elements | Tuple; order is not guaranteed |
| Single object | Treats the object as a single-element collection | Single-element tuple |
| null | Treats it as having no elements | Empty tuple |

A key point to remember is that splat does not preserve the input collection type. Its result is a tuple. For lists, tuples, and sets, each output element is the result of the expression applied to the corresponding element.

With a set, do not rely on the position of an element in the result because sets do not guarantee a stable order like lists. If deterministic ordering is needed, convert the data into an ordered form and sort by an explicit attribute before using it.

## Splat with Resources Using count

When a resource has the count meta-argument, Terraform creates indexed resource instances. A count-based resource can be referenced as a collection; a splat expression is a common way to retrieve an attribute from all instances.

The following example illustrates an AWS EC2 configuration. An AWS provider and appropriate network variables are needed in a real project:

~~~hcl
variable "worker_count" {
  description = "Number of worker instances."
  type        = number
  default     = 2
}

resource "aws_instance" "worker" {
  count         = var.worker_count
  ami           = var.ami_id
  instance_type = "t3.micro"
  subnet_id     = var.subnet_id
}

output "worker_ids" {
  description = "IDs of all worker instances."
  value       = aws_instance.worker[*].id
}

output "worker_private_ips" {
  description = "Private IP addresses of all worker instances."
  value       = aws_instance.worker[*].private_ip
}
~~~

When worker_count is 2, worker_ids has two IDs and worker_private_ips has two IP addresses. When worker_count is 0, the resource collection is empty and both corresponding outputs are empty tuples. If the count increases or decreases, the result shape changes with the actual number of instances.

In this illustrative example, ami_id and subnet_id are inputs that must be declared in a complete configuration. Do not copy the example into a real environment without defining the required AMI, subnet, deployment region, IAM permissions, cost limits, and security attributes.

## Splat with a Single Object and null

A useful behavior of splat is how it handles a non-collection value. If the expression on the left is a single object, Terraform treats it as a collection with exactly one element. If the value is null, Terraform treats it as an empty collection.

This is helpful when an input can be an optional object:

~~~hcl
variable "primary_server" {
  description = "Optional primary server."
  type = object({
    id   = string
    name = string
  })
  default = null
}

output "primary_server_ids" {
  value = var.primary_server[*].id
}
~~~

If primary_server is null, the output is an empty tuple. If primary_server contains an object, the output is a tuple with one ID. As a result, a single expression can handle both the case with no object and the case with one object without writing separate conditionals just to build a collection.

Example input value:

~~~hcl
primary_server = {
  id   = "i-0123456789abcdef0"
  name = "primary"
}
~~~

The result of the expression var.primary_server[*].id is a single-element tuple containing the ID. If no value is passed and the default null is used, the result is an empty tuple.

Distinguish this handling from accessing var.primary_server.id directly. Direct attribute access is invalid when the value is null; splat converts an optional object into a collection with zero or one element.

## When Should You Use a for Expression?

Splat only applies to lists, tuples, and sets. It does not directly iterate over maps or objects by key-value pairs. When the data source is a map, or when you need complex value transformations, use a for expression.

For example, a module receives a map of servers by name:

~~~hcl
variable "servers_by_name" {
  type = map(object({
    id         = string
    private_ip = string
  }))
}

locals {
  server_ids = [
    for name, server in var.servers_by_name : server.id
  ]

  server_ip_by_name = {
    for name, server in var.servers_by_name :
    name => server.private_ip
  }
}
~~~

The first expression produces a tuple of IDs. The second expression creates a new object where the keys remain the server names and the values are the IP addresses. A for expression gives you control over both values and output shape.

Use splat when the goal is simply to extract the same attribute from each element of a list, tuple, or set. Use a for expression when you need to:

- Iterate over a map or object by key and value.
- Filter elements with an if condition.
- Construct an object with keys of your choice.
- Compute multiple attributes or combine multiple fields from each element.
- Explicitly define whether the output needs to be a tuple or an object.

Example filtering only API servers:

~~~hcl
locals {
  api_server_names = [
    for server in var.servers : server.name
    if server.role == "api"
  ]
}
~~~

The corresponding splat var.servers[*].name gets the names of all servers without filtering by role. This is an important difference: splat is an attribute projection, whereas a for expression can combine projection, transformation, and filtering.

## Distinguishing Full Splat [*] and Legacy Splat .*

Terraform still accepts the legacy splat syntax using .*:

~~~hcl
var.servers.*.name
~~~

For simple attribute access like the above, the result is equivalent to:

~~~hcl
var.servers[*].name
~~~

However, the two syntaxes differ when the expression continues to access nested attributes or indices. Full splat applies the entire trailing access chain to each element. Legacy attribute-only splat only iterates on the attribute step immediately following .*; subsequent accesses are applied to the resulting collection already produced.

For example, suppose each server has a network_interfaces list:

~~~hcl
var.servers[*].network_interfaces[0].private_ip
~~~

Full splat retrieves network_interfaces[0].private_ip from each server. This is usually the intended behavior when accessing the first element of the network interface list on each server.

With the legacy syntax:

~~~hcl
var.servers.*.network_interfaces[0].private_ip
~~~

The [0] index is applied to the network_interfaces collection projected across the servers, rather than being applied independently to each server. The result can therefore differ from full splat.

In new configurations, prefer [*] because its interpretation is clearer and more consistent. When encountering .* in legacy code, read the entire trailing expression carefully before replacing it automatically with [*]; verify whether trailing indices and nested attributes rely on the legacy semantics.

## Checking Results with terraform console

terraform console lets you evaluate Terraform expressions without applying resources. With the servers variable declared earlier, run:

~~~shell
terraform init
terraform console
~~~

Try the following expressions:

~~~text
> var.servers[*].name
[
  "api-01",
  "api-02",
  "worker-01",
]

> var.servers[*].private_ip
[
  "10.0.1.10",
  "10.0.1.11",
  "10.0.2.20",
]

> length(var.servers[*].name)
3

> type(var.servers[*].name)
tuple([
  string,
  string,
  string,
])
~~~

The console may display a tuple like a list visually, but type(...) shows that it is a tuple. If tested on a single object, splat produces a single-element tuple; if tested on null, the result is an empty tuple.

You can compare splat with a for expression:

~~~text
> var.servers[*].name
> [for server in var.servers : server.name]
~~~

Both expressions produce the same result for this simple projection over a list. A for expression is more useful when you need to add filter conditions or change the result shape.

## Common Errors and How to Handle Them

| Symptom | Common Cause | How to Handle |
|---|---|---|
| Splat does not work on a map | Splat only supports lists, tuples, and sets | Use a for expression to iterate over map keys and values |
| Result is an empty tuple | Source collection is empty or input value is null | Check count, input variables, and actual values |
| Result has only one element | Input is a single object | Check input type; splat converts an object into a single-element tuple |
| Element order changes | Source is a set, which does not guarantee order | Do not rely on index; sort data if deterministic order is needed |
| Unexpected result when using .* | Legacy splat applies indices and nested attributes differently from full splat | Analyze each access step; consider switching to [*] after verification |
| Error accessing attribute | An element lacks the requested attribute or key | Check object schema and data; use a for expression with conditional logic if missing fields must be handled |

When reading a splat expression, identify the type of the left-hand value, which elements are iterated over, and the full access chain applied to each element. Then determine the type and element count of the resulting tuple. Reading step by step makes it easier to find errors when expressions have multiple attribute levels.

## Self-Check Exercises

1. What does the expression var.servers[*].private_ip return when servers has three objects?
2. Why does a splat expression return a tuple even when the input is a list?
3. What happens when splatting a single object or null?
4. Why is splat not the right choice for iterating over a map?
5. How does full splat [*] differ from legacy splat .* when followed by an index?
6. When is a for expression more suitable than a splat expression?

You have completed the lesson when you can read a splat expression and predict the count, order, and types of the output elements; explain the behavior with a single object and null; and choose correctly between splat and for expressions.

In Terraform modules, splat expressions often appear when exposing outputs from resources using count or when a module needs to aggregate attributes across multiple resources. Check the data shape before passing outputs to another module or a CI/CD pipeline, because distinguishing tuples, lists, and maps prevents type errors and keeps module interfaces clear.