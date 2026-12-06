# Avoiding exposing entire resource objects when only specific attributes are needed

## 1. Why shouldn't you export an entire resource object?

In Terraform, referencing a resource such as `aws_instance.web` represents a resource object with many attributes, including configured values, provider-computed values, and potentially sensitive information. Using the entire object directly as an output can cause a module to inadvertently expose far more data than consumers actually need.

For example, a module that provisions a server may only need to supply the ID and private IP address to the root module. If it outputs the entire `aws_instance.web` object, consumers become coupled to a broader set of attributes, including fields that may change across provider versions or contain data that should not be shared.

Good output design should clearly answer:

- What information do consumers need to proceed?
- Which attributes are stable and meaningful to module users?
- Are any attributes sensitive or strictly internal?
- If the resource or provider schema changes, will the output contract be affected?

The practical principle is to expose a small, clearly named interface containing only the required attributes. This reduces coupling, limits data crossing module boundaries, and keeps module upgrades easier to control.

## 2. A resource reference is an object with many attributes

A resource block:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.small"
  subnet_id     = var.subnet_id
}
```

Can be referenced in expressions using the address `aws_instance.web`. This value is an object with attributes defined by the provider and resource schema, such as `id`, `arn`, `private_ip`, `public_ip`, `instance_type`, and many other fields.

Not all attributes have values during the plan phase. Some values are returned by the provider after creating the resource and are only known after apply. Some attributes can also be nested objects or collections.

When you write:

```hcl
output "web_instance" {
  value = aws_instance.web
}
```

the output receives the entire object provided by the resource reference. Consumers may start referencing fields the module never intended to support as part of its public API. When the resource schema changes, a broad output object can also alter the downstream interface.

## 3. Export only the required attributes

If consumers only need the ID and private IP address, select exactly those two attributes:

```hcl
output "web_instance_id" {
  description = "ID of the web server"
  value       = aws_instance.web.id
}

output "web_private_ip" {
  description = "Private IP address of the web server"
  value       = aws_instance.web.private_ip
}
```

These two outputs clearly describe the information provided. Consumers do not depend on the full `aws_instance` schema and do not receive unrelated fields.

If a group of related attributes is needed, return a curated object:

```hcl
output "web_connection_info" {
  description = "Non-sensitive details needed for the next configuration step"
  value = {
    instance_id = aws_instance.web.id
    private_ip  = aws_instance.web.private_ip
    subnet_id   = aws_instance.web.subnet_id
  }
}
```

This object is still an output, but it contains only the fields the module actively supports. When adding or removing attributes, evaluate the impact on consumers as an API change.

## 4. Distinguishing locals and outputs

`locals` is used to name expressions or intermediate values inside a module. Outputs are used to expose a value outside the module or display it in the root module.

```hcl
locals {
  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "Terraform"
  }

  web_summary = {
    id         = aws_instance.web.id
    private_ip = aws_instance.web.private_ip
  }
}

resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
  tags          = local.common_tags
}

output "web_summary" {
  value = local.web_summary
}
```

`local.web_summary` is only an internal name within the module. Consumers cannot reference `local.web_summary` directly from another root module. Consumers can only access values exposed via `module.<name>.<output_name>`.

You do not need to create an output for every local. Create an output only when a consumer genuinely needs to use that value. If a value only serves internal expressions, keep it in `locals` to avoid expanding the public interface.

## 5. Designing outputs as a module contract

Outputs are part of a module's public API. When the root module calls a child module, it should rely only on documented outputs.

Example child module usage:

```hcl
module "network" {
  source = "./modules/network"
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = module.network.application_subnet_id
}
```

The root module consumes the `application_subnet_id` output without needing to know what the network module names its internal resources, how many subnets it uses, or what new attributes the provider schema adds.

A strong output contract typically has:

- Names that describe business meaning rather than repeating internal resource names.
- Clear, stable data types.
- Descriptions explaining content, units, and availability conditions.
- Only fields needed by consumers.
- No secrets in outputs when references can be passed or workloads can fetch secrets at runtime.
- Verification via root modules/examples to catch breaking compatibility changes.

## 6. Avoiding output objects tightly coupled to provider schemas

Providers may add, rename, or remove attributes across versions. If a module exports an entire resource object, consumers may start relying on arbitrary fields that happen to be present.

Example to avoid as a public contract:

```hcl
output "database" {
  value = aws_db_instance.main
}
```

Consumers might then reference `module.database.database.endpoint`, `module.database.database.password`, `module.database.database.tags_all`, or another provider-specific field. The module has accidentally turned an internal schema into a public API.

Instead, select attributes that are meaningful to users:

```hcl
output "database_endpoint" {
  description = "Database hostname endpoint"
  value       = aws_db_instance.main.address
}

output "database_port" {
  description = "Database connection port"
  value       = aws_db_instance.main.port
}

output "database_resource_id" {
  description = "Cloud resource identifier of the database"
  value       = aws_db_instance.main.id
}
```

Specific attributes depend on the resource and provider version. Confirm names and types in the documentation of the provider in use. Public outputs should preserve stable semantics even if the internal implementation changes.

## 7. Do not export secrets just because the resource has those attributes

A resource may contain passwords, tokens, connection strings, or credentials. Do not export the entire object merely so consumers can read a non-sensitive field.

For example, instead of:

```hcl
output "database" {
  value = aws_database_instance.main
}
```

export only the endpoint and port if that is what consumers need:

```hcl
output "database_connection_target" {
  value = {
    host = aws_database_instance.main.address
    port = aws_database_instance.main.port
  }
}
```

If a sensitive value truly must be exported, mark the output as sensitive:

```hcl
output "database_password" {
  description = "Database password; accessible only to authorized consumers"
  value       = aws_database_instance.main.password
  sensitive   = true
}
```

`sensitive = true` masks the value in certain CLI displays, but it does not encrypt state or remove the value from state. Anyone with permission to read state or run `terraform output -json`/`-raw` can access the value. It is better not to pass passwords through outputs; instead, export an ARN or secret reference and let the application retrieve the secret directly from a secrets manager using workload identity.

## 8. Choosing output structure for a single resource

For a single resource, you can export separate scalars or an object with a well-defined schema. Choose based on how consumers use the values.

Separate outputs:

```hcl
output "load_balancer_dns_name" {
  value = aws_lb.app.dns_name
}

output "load_balancer_zone_id" {
  value = aws_lb.app.zone_id
}
```

Curated object:

```hcl
output "load_balancer_info" {
  value = {
    dns_name = aws_lb.app.dns_name
    zone_id  = aws_lb.app.zone_id
  }
}
```

Separate outputs fit when consumers use each value independently. An object fits when the fields form a shared conceptual contract and are typically consumed together. Avoid output objects that are simply copies of an entire resource.

## 9. Selecting attributes from resources using count

Resources using `count` create a list-like collection. A splat expression can extract one attribute from every instance:

```hcl
resource "aws_instance" "worker" {
  count         = var.worker_count
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_ids[count.index]
}

output "worker_instance_ids" {
  description = "List of worker server IDs"
  value       = aws_instance.worker[*].id
}

output "worker_private_ips" {
  description = "List of private IPs ordered by count index"
  value       = aws_instance.worker[*].private_ip
}
```

The outputs return lists of scalars, not the full object of each instance. Consumers must still understand that list order corresponds to `count` indices; if stable identifiers by business key are needed, consider `for_each`.

## 10. Selecting attributes from resources using for_each

Resources using `for_each` create a map of instances by key. A `for` expression can construct an output map containing only the required fields:

```hcl
resource "aws_instance" "app" {
  for_each      = var.applications
  ami           = var.ami_id
  instance_type = each.value.instance_type
  subnet_id     = each.value.subnet_id
}

output "application_instance_ids" {
  description = "Map of IDs by application key"
  value = {
    for name, instance in aws_instance.app :
    name => instance.id
  }
}

output "application_endpoints" {
  description = "Map of private addresses by application key"
  value = {
    for name, instance in aws_instance.app :
    name => instance.private_ip
  }
}
```

Consumers receive a map with stable keys and selected values. When applications are added or removed, the map reflects the current set of instances without forcing consumers to understand the full resource object.

## 11. Standardizing outputs with local values

When building multiple related outputs, use `locals` to standardize expressions:

```hcl
locals {
  application_summary = {
    for name, instance in aws_instance.app :
    name => {
      id         = instance.id
      private_ip = instance.private_ip
      subnet_id  = instance.subnet_id
    }
  }
}

output "application_summary" {
  description = "Selected details for the applications"
  value       = local.application_summary
}
```

The `application_summary` local collects exactly the three required fields. If multiple outputs share expressions, locals avoid repeating logic. Do not include fields meant only for debugging or internal use in a published local.

## 12. Using outputs to create dependencies between modules

Outputs allow other modules to receive needed data without accessing internal resources directly.

```hcl
module "network" {
  source = "./modules/network"
}

module "application" {
  source = "./modules/application"

  subnet_id = module.network.application_subnet_id
}
```

Referencing `module.network.application_subnet_id` creates an implicit dependency graph edge between the application module and the network module's output. Terraform can determine the required ordering without adding `depends_on` when the dependency is already expressed via an expression.

Do not export the entire `aws_subnet.application` resource just so another module can grab `id`. A scalar `application_subnet_id` output is enough to establish the dependency and reduce coupling to the resource schema.

## 13. Outputs are not data access control

Exporting only selected attributes shrinks the API surface area, but it does not remove the remaining attributes from Terraform state. Terraform still needs to store resource data to manage lifecycles, perform refreshes, and build plans.

Therefore:

- Minimal outputs ensure consumers only see values exposed by the module.
- The state backend can still hold more attributes than outputs expose.
- Anyone with permission to read state can see data not exported through outputs.
- `sensitive` does not replace encryption, backend access control, or a secrets manager.
- Do not use outputs as an authorization mechanism between teams.

If the requirement is to prevent a group from reading sensitive attributes in state, separate state/backends and access permissions along appropriate boundaries, or redesign the architecture so secrets do not pass through Terraform state. Narrowing outputs alone does not solve state read access.

## 14. Keeping the output contract stable during refactors

When changing internal resource structure inside a module, strive to preserve public output names and semantics. For example, a module might switch from a single resource to `for_each` while still maintaining `application_instance_ids` as a map keyed by stable identifiers.

Before changing an output:

1. Locate consumers in root modules and other modules.
2. Check the names, types, and structures consumers reference.
3. Determine whether the change is breaking.
4. If a rename is needed, consider retaining the old output during a transition period.
5. Update examples, README, and upgrade guide.
6. Run validate/test/plan across representative consumers.

Removing an output or changing its type from string to object can cause downstream configurations to fail validation. Changing list ordering or map keys can also cause consumers to misbehave even when Terraform still runs successfully.

## 15. Testing outputs with Terraform tests

Terraform tests can verify outputs to ensure a module returns only the selected data. Example:

```hcl
run "exposes_only_required_instance_fields" {
  command = apply

  variables {
    ami_id        = "ami-0123456789abcdef0"
    instance_type = "t3.small"
    subnet_id     = "subnet-0123456789abcdef0"
  }

  assert {
    condition     = output.web_instance_id != null
    error_message = "Module must expose the web server ID."
  }
}
```

This is an integration test example; the resource and output must exist in the actual module. Because the assertion checks a provider-assigned ID, the test uses `command = apply` so the value is resolved after creating the resource. Run such tests only in sandbox accounts/projects with limited permissions and verified cleanup. With mock providers, you can test output expressions and shapes without calling cloud APIs; when using `command = plan`, assert values known at plan time rather than requiring a computed ID to exist before apply.

In addition to Terraform tests, maintain an example root module that references public outputs. If an output changes name or type, the example helps catch impacted consumers.

## 16. Outputs for optional data and null

Some resources are created only when a condition holds. Outputs must handle the zero-instance case to avoid referencing non-existent indices.

Example:

```hcl
resource "aws_eip" "optional" {
  count  = var.create_eip ? 1 : 0
  domain = "vpc"
}

output "optional_eip_public_ip" {
  description = "Public IP address if the EIP is created"
  value       = one(aws_eip.optional[*].public_ip)
}
```

`one` returns the single element if the collection has one item and returns `null` if the collection is empty; if there is more than one item, the expression raises an error. Use it only when logic guarantees a count of zero or one.

With `for_each`, an empty map output is a valid result when there are no instances. Document when an output can be `null`, an empty list, or an empty map so consumers handle it properly.

## 17. Naming and describing outputs clearly

Output names should describe the exposed value and usage context. For example:

| Recommended name | Unclear name |
| --- | --- |
| `application_subnet_id` | `subnet` |
| `database_endpoint` | `db` |
| `worker_instance_ids` | `instances` |
| `load_balancer_dns_name` | `lb_value` |
| `private_zone_name_servers` | `result` |

Descriptions should clearly state:

- What the value represents.
- Units or format if applicable.
- Under what conditions the value can be null/empty.
- Whether it is sensitive or restricted to certain consumers.
- Whether it is a stable identifier for cross-module references.

There is no need to copy every provider detail into the description. Describe the contract consumers need to know and link to module documentation for longer usage guides.

## 18. Common mistakes

| Mistake | Consequence | How to fix |
| --- | --- | --- |
| `value = aws_instance.web` | Exposes entire resource object and widens coupling | Select `id`, `private_ip`, or a minimal-schema object |
| Exporting resource objects with sensitive attributes | Consumers can access unintended data | Do not export secrets; use secret references or runtime retrieval |
| Thinking minimal outputs shrink state | State still stores resource data needed for management | Protect backend/state independently |
| Creating an output for every local | Public interface bloats and becomes hard to maintain | Export only values consumers actually need |
| Using unstable list indices | Consumers may bind wrong values when order changes | Use a map with stable `for_each` keys when appropriate |
| Changing output name/type without checking consumers | Downstream root modules fail validation or misbehave | Check consumers, follow SemVer, and provide an upgrade guide |
| Exporting secrets just because the provider has the attribute | Expands secret exposure across state/plans/outputs | Use a secrets manager and workload identity |
| Using outputs as an authorization mechanism | Anyone reading state can still see the data | Enforce backend/state permissions and separate security boundaries |

## 19. Minimal output design checklist

- [ ] Every output has a clear consumer and purpose.
- [ ] Entire resource objects are not used as default outputs.
- [ ] Only necessary attributes with stable semantics are selected.
- [ ] Purpose-built objects/maps are used when grouping multiple values.
- [ ] `count`/`for_each` resources are transformed into lists/maps of required attributes.
- [ ] Optional outputs clearly handle `null`, empty lists, or empty maps.
- [ ] Secrets are not exposed if consumers can fetch them directly from a secrets manager.
- [ ] Sensitive outputs are marked `sensitive` when genuinely needed, while state remains protected separately.
- [ ] Locals hold only internal logic; outputs form a documented public contract.
- [ ] Consumers are checked before renaming, retyping, or restructuring outputs.
- [ ] Examples and Terraform tests verify the output contract.
- [ ] Backend/state access control does not rely on outputs to protect data.

## 20. Conclusion

A resource reference such as `aws_instance.web` is an object with many attributes. Passing that object directly into an output can expose more data than consumers need and tightly couple the public API to the provider schema. Select specific attributes such as IDs, endpoints, or private IPs; when grouping values, build an object or map with a minimal, stable schema.

Locals are suited for internal expressions, while outputs form the public contract between a module and its consumers. Minimal outputs reduce coupling and data propagation, but they do not strip other attributes from state. Therefore, you must still protect backends/state and avoid putting secrets in outputs. Testing the output contract through examples and Terraform tests helps catch breaking compatibility changes before releasing a module.
