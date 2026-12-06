# Designing stable output contracts for module consumers

Outputs are the interface a Terraform module exposes to the configuration that calls it. A module may provision networks, subnets, virtual machines, or services, yet callers usually need only specific details such as a network ID, subnet list, endpoint address, or resource name. Good output design lets consumers get the exact data they need without depending on the module's internal implementation.

When a module is shared across multiple projects or teams, output names, data types, and semantics become a contract. Changing an output can invalidate callers' configurations even when internal resources inside the module still work. This lesson explains how to design minimal, understandable, safe output contracts that can evolve across versions.

## 1. Learning objectives

After this lesson, learners can:

- Explain the role of outputs in root modules and child modules.
- Declare outputs with names, descriptions, and values suited to caller needs.
- Design meaningful output names and structures while avoiding unnecessary internal implementation details.
- Distinguish scalar, list, map, and object outputs.
- Re-export child module outputs through the root module.
- Protect sensitive data with `sensitive` and understand the limits of that attribute.
- Use output preconditions and `depends_on` when genuinely required.
- Assess compatibility impacts when adding, renaming, changing types of, or removing outputs.
- Verify outputs with the Terraform CLI and integrate checks into module release workflows.

## 2. Outputs are a module's public interface

### 2.1. Outputs expose results

An `output` block names a value that a module provides to its consumers. An output always has a `value` and should have a `description` explaining its meaning:

```hcl
output "network_id" {
  description = "ID of the network created by the module"
  value       = aws_vpc.this.id
}
```

In this example, `network_id` is the output name. `value` references the ID of the `aws_vpc.this` resource. Module consumers can use this output without knowing that the resource is internally named `this`.

Outputs do not create infrastructure resources. They expose a value computed from configuration, data sources, or resources. Adding an output usually does not create or modify resources, though output values are written to state and can be consumed by other configurations.

### 2.2. Outputs in root modules and child modules

In the root module, outputs are displayed after apply and can be inspected with `terraform output`. In a child module, outputs are how the calling module accesses values exposed by the child module.

Example of a root module calling a network module:

```hcl
module "network" {
  source = "./modules/network"

  name     = var.network_name
  vpc_cidr = var.vpc_cidr
}

output "network_id" {
  description = "Network ID created by the network module"
  value       = module.network.network_id
}
```

The expression `module.network.network_id` reads the `network_id` output from the module labeled `network`. The root module can re-export this output under its own name or combine it with other data before exposing it.

Child module outputs do not automatically appear as root module outputs. If users of an upper layer need to read that value, the root module must declare a corresponding output.

### 2.3. Consumers should depend on outputs

Module callers should reference outputs via `module.<module_label>.<output_name>`. They should not rely on internal resource addresses inside a child module, file names, or internal local values. Those details may change when the author refactors the module.

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = module.network.private_subnet_ids[0]
}
```

Here, the application configuration depends solely on the `private_subnet_ids` output. The network module can change how subnets are created, split resources into sub-modules, or rename internal resources without forcing callers to change their configuration, as long as the output contract holds.

## 3. Structure of an output block

A basic output block has the form:

```hcl
output "output_name" {
  description = "Meaning of the exposed value"
  value       = local.computed_value
  sensitive   = false
}
```

`value` is a required expression. Terraform infers the output's data type from the expression value; an `output` block does not have a `type` attribute like an input variable. `description` is text explaining meaning, units, scope, or usage conditions. `sensitive` marks values that should be masked in certain CLI outputs.

`output` blocks also support `depends_on` and `precondition` for advanced cases. Add them only when needed to express relationships or conditions not already captured by `value`.

### 3.1. Choosing output names

Output names are part of the module's API. Choose short, meaningful names that convey the data type or role:

| Output name | Meaning |
|---|---|
| `vpc_id` | ID of the VPC network |
| `private_subnet_ids` | List of private subnet IDs |
| `service_endpoint` | Endpoint accessible by applications |
| `database_address` | Database server address |
| `load_balancer_dns_name` | DNS name of the load balancer |
| `security_group_ids` | List of security group IDs |

Avoid overly generic names like `value`, `result`, `data`, or implementation-coupled names like `aws_vpc_this_id`. Callers should understand an output's meaning without reading the module's internal source code.

### 3.2. Writing useful descriptions

Descriptions should answer questions that the output name alone cannot convey:

- Which object does the value identify?
- Is it an ID, ARN, hostname, URL, or list?
- Which environment or region does the value belong to?
- Are there preconditions that must be satisfied before use?
- Can the value be empty or unknown in certain configurations?

```hcl
output "private_subnet_ids" {
  description = "Private subnet IDs ordered lexicographically by keys in the input subnet configuration"
  value       = [for subnet in aws_subnet.private : subnet.id]
}
```

This description explains that the output is a list of IDs and clarifies its ordering rule. If ordering is not guaranteed or has no meaning, do not promise an ordering rule that the module does not actually enforce.

## 4. Choosing output data types and shapes

### 4.1. Scalar outputs

When a caller only needs a single value, export a scalar such as string, number, or boolean:

```hcl
output "vpc_id" {
  description = "ID of the VPC"
  value       = aws_vpc.this.id
}

output "vpc_cidr_block" {
  description = "IPv4 CIDR range of the VPC"
  value       = aws_vpc.this.cidr_block
}

output "internet_gateway_enabled" {
  description = "Whether the module provisions an Internet Gateway"
  value       = var.create_internet_gateway
}
```

Scalars work best when callers need a single stable attribute. Avoid exporting multiple scalars with overlapping meaning or values easily derived from another output, unless doing so makes the API clearer.

### 4.2. List or set outputs

When there are multiple values of the same kind, export a collection instead of creating separate outputs for each element:

```hcl
output "private_subnet_ids" {
  description = "List of private subnet IDs"
  value       = [for subnet in aws_subnet.private : subnet.id]
}

output "availability_zones" {
  description = "Availability zones used by the module"
  value       = [for subnet in aws_subnet.private : subnet.availability_zone]
}
```

Lists preserve element order. If order is determined from a map or `for_each`, clearly document the sorting rule if callers rely on it. If order does not matter, a set may be appropriate, though note that many APIs or resource arguments expect a list.

Do not create `private_subnet_1_id`, `private_subnet_2_id`, `private_subnet_3_id` if the number of subnets can vary. A collection output adapts cleanly to configurations with 0, 1, or many elements.

### 4.3. Map outputs

Maps are suitable when each element has a stable key that callers can use for lookups:

```hcl
output "private_subnet_ids_by_name" {
  description = "Map of subnet name to corresponding private subnet ID"
  value = {
    for name, subnet in aws_subnet.private : name => subnet.id
  }
}
```

Callers can access `module.network.private_subnet_ids_by_name["private-a"]`. This avoids depending on list index positions. Keys should be documented and kept stable because callers may store or reference those keys directly.

### 4.4. Object outputs

Objects expose a group of related values under a single name:

```hcl
output "network_details" {
  description = "Core connectivity details of the network"
  value = {
    id                 = aws_vpc.this.id
    cidr_block         = aws_vpc.this.cidr_block
    private_subnet_ids = [for subnet in aws_subnet.private : subnet.id]
  }
}
```

Callers reference `module.network.network_details.id` or `module.network.network_details.private_subnet_ids`. Objects group conceptually related data, but every exposed attribute becomes part of the contract. Only add attributes when they have stable meaning and are needed by consumers.

### 4.5. Avoid exporting entire resource objects

Do not export an entire resource object by default just so callers can access any attribute:

```hcl
# Avoid if callers only need a few fields
output "vpc" {
  value = aws_vpc.this
}
```

Resource objects can contain many provider-specific attributes, including fields added or changed across provider versions. Exporting the whole object makes callers likely to depend on details the module never intended to support.

Export specific fields such as `vpc_id`, `vpc_cidr_block`, or `private_subnet_ids`. If an object is needed, construct it explicitly with selected attributes and document its structure clearly.

## 5. Designing outputs around caller needs

### 5.1. Export values useful for the next step

Outputs should serve a downstream action of the module consumer, such as:

- Attaching workloads to subnets created by the network module.
- Pointing DNS records to a load balancer.
- Connecting an application to a database endpoint.
- Granting permissions to a service account or role.
- Providing an ID or ARN to another module.

For example, a load balancer module can export DNS name and zone ID for a DNS module to use:

```hcl
output "load_balancer_dns_name" {
  description = "DNS name of the load balancer for configuring DNS records"
  value       = aws_lb.application.dns_name
}

output "load_balancer_zone_id" {
  description = "Hosted zone ID of the load balancer used when creating alias records"
  value       = aws_lb.application.zone_id
}
```

Callers do not need to know the resource name `aws_lb.application`; they only need the documented output contract.

### 5.2. Do not export information without a consumer

Every output increases the API surface area the module must maintain. Before adding an output, identify who will consume it and for what purpose. Do not export every attribute simply because it exists on the resource.

In particular, do not expose internal values such as debug strings, temporary data, IDs meaningless to callers, or unnecessary sensitive data. If a value only serves internal logic, keep it in a local value.

### 5.3. Maintain consistent semantics

Outputs should maintain consistent meaning across environments and versions. For example, `service_endpoint` should not return a URL in one environment and a scheme-less hostname in another. If a value can be absent, define clearly in the contract whether it is represented by `null`, an empty string, an empty list, or a separate output.

Do not use sentinel strings like `"none"`, `"unknown"`, or `"not-created"` to represent missing values if callers could mistake them for real data. Choose a representation appropriate to the data type and document that behavior.

## 6. Outputs and module boundaries

### 6.1. Child modules expose, root modules re-export

Suppose the network module has two outputs:

```hcl
# modules/network/outputs.tf
output "vpc_id" {
  description = "ID of the VPC"
  value       = aws_vpc.this.id
}

output "private_subnet_ids" {
  description = "List of private subnet IDs"
  value       = [for subnet in aws_subnet.private : subnet.id]
}
```

The root module can re-export the necessary values:

```hcl
# root/outputs.tf
output "network_id" {
  description = "Shared network ID for workloads"
  value       = module.network.vpc_id
}

output "application_subnet_ids" {
  description = "List of subnets reserved for applications"
  value       = module.network.private_subnet_ids
}
```

The root module can rename outputs to fit the context of the broader system. Re-exporting is also the right place to restrict what higher-level configurations are allowed to depend on.

### 6.2. Resources inside child modules cannot be referenced directly

Resource addresses belong to the scope of the module that contains them. External configurations must not attempt to reference `aws_vpc.this.id` inside a child module directly. Instead, the child module exports `vpc_id`, and the calling module reads `module.network.vpc_id`.

This rule enforces a clear boundary: the child module handles implementation, while the parent module composes components through published interfaces.

### 6.3. Passing outputs to other modules

Outputs from one module can serve as inputs to another module:

```hcl
module "network" {
  source = "./modules/network"
  # network inputs
}

module "application" {
  source = "./modules/application"

  subnet_ids = module.network.private_subnet_ids
}
```

Terraform infers dependencies from output reference expressions. Therefore, the application module depends on the values exposed by the network module, allowing Terraform to order operations appropriately in the dependency graph.

## 7. Protecting sensitive outputs

### 7.1. Using `sensitive = true`

When an output contains passwords, tokens, or data that should not appear in standard display output, mark the output as sensitive:

```hcl
output "database_password" {
  description = "Database password generated by the module"
  value       = random_password.database.result
  sensitive   = true
}
```

Terraform masks sensitive values in certain standard CLI outputs. If a sensitive output is forwarded through a module, the calling module's output must also be marked `sensitive = true` when re-exporting that value.

```hcl
output "application_database_password" {
  description = "Database password for the application"
  value       = module.database.database_password
  sensitive   = true
}
```

### 7.2. Sensitive is not encryption

`sensitive = true` does not remove values from state and does not encrypt data. Sensitive values can be stored in state, plan files, or displayed when authorized users explicitly request the raw value.

For instance, `terraform output -json` can return sensitive values in plaintext alongside output metadata. `terraform output -raw` can also print a sensitive output's value when explicitly requested. Grant state and output read permissions only to identities that genuinely require them.

Protective measures should work together:

- Use a remote backend with encryption and state access controls.
- Protect plan files and CI artifacts because they can contain sensitive values.
- Never write secrets to logs, debug outputs, or repository documentation.
- Restrict which users and pipelines can run commands that read outputs or state.
- Prefer delivering secrets directly from a secrets manager to consumers when architecture allows.

### 7.3. Do not use outputs to distribute secrets arbitrarily

Sensitive outputs remain part of state and the module interface. If a caller only needs a secret to configure a downstream resource, consider passing the value through module inputs within the same configuration rather than adding extra outputs across unnecessary layers.

Do not mark every output as sensitive just to hide all data. Doing so reduces observability and is no substitute for accurately identifying which data actually needs protection.

## 8. Output conditions and dependencies

### 8.1. Output preconditions

Since Terraform 1.2, outputs can include a `precondition` block to verify a condition before Terraform exposes the value. This protects the contract when an output is valid only if a certain condition is met. If a module supports older Terraform versions, check `required_version` and choose compatible checks:

```hcl
output "service_endpoint" {
  description = "Endpoint of the configured service"
  value       = aws_lb.application.dns_name

  precondition {
    condition     = length(aws_lb.application.dns_name) > 0
    error_message = "Load balancer does not yet have a valid DNS name."
  }
}
```

Conditions should express a requirement meaningful to output consumers. Do not add preconditions merely to repeat what data types or resources already guarantee. When a condition fails, Terraform reports an error with `error_message` to help operators understand the cause.

### 8.2. When is `depends_on` needed?

Normally, the `value` expression already conveys dependencies. If an output references `aws_lb.application.dns_name`, Terraform knows the output needs the load balancer's value.

`depends_on` should be used only when there is a real dependency not expressed through the output expression. For example, an endpoint might be considered ready only after a permission or policy resource finishes:

```hcl
output "application_endpoint" {
  description = "Application endpoint after the listener is created"
  value       = aws_lb.application.dns_name
  depends_on  = [aws_lb_listener.application]
}
```

This illustrates a hidden dependency; add `depends_on` only if that resource genuinely affects the correctness or readiness of the exposed value. Unnecessary dependencies complicate the graph and can force Terraform to run more operations sequentially.

## 9. Managing output contract compatibility

### 9.1. Adding outputs

Adding a new output is normally a backwards-compatible expansion because existing consumers are not forced to reference it. However, the new output still needs a consistent name, description, and data type. Do not alter old outputs solely for naming alignment if renaming would break calling configurations.

### 9.2. Renaming outputs

Renaming an output is a breaking change for callers referencing the old name. Terraform does not automatically create aliases between two outputs.

For example, if an existing configuration uses:

```hcl
module.network.vpc_id
```

To migrate to `network_id`, you can add the new output and keep the old output during a transition period:

```hcl
output "network_id" {
  description = "ID of the network created by the module"
  value       = aws_vpc.this.id
}

output "vpc_id" {
  description = "DEPRECATED: use network_id in new configurations"
  value       = aws_vpc.this.id
}
```

Terraform has no dedicated `deprecated` attribute for `output` blocks; notes in descriptions and changelogs help communicate the transition clearly. After the transition period and in line with the module's versioning policy, the old output can be removed in a major release.

### 9.3. Changing output type or semantics

Changing from string to list, list to map, changing map keys, or altering an output's meaning can break callers or cause them to receive wrong data. This is a contract change even when the output name remains unchanged.

For example, if `private_subnet_ids` was previously `list(string)` and is changed to `map(string)`, a caller's expression `module.network.private_subnet_ids[0]` will no longer work. Create a new output with a name reflecting the new structure, update documentation, and retain the old output if a transition period is needed.

### 9.4. Removing outputs

Remove an output only after confirming consumers no longer depend on it or after providing an upgrade path. Before releasing, search for references in module-consuming configurations, examples, tests, and relevant repository documentation within the project's review scope.

Do not confuse output changes with resource address changes. `moved` blocks help migrate resource or module addresses in state; they do not automatically rename old outputs to new ones.

### 9.5. Versioning output changes

When a module is published via a registry or Git, consumers should pin reviewed versions or revisions. Release notes should clearly list new outputs, structurally changed outputs, and removed outputs.

Compatibility guidelines can be applied:

| Change | Typical impact | Release approach to consider |
|---|---|---|
| Adding a new output | Expands API | Minor version under SemVer |
| Clarifying a description | No change to value or meaning | Patch or minor per team policy |
| Renaming an output | Callers referencing the old name break | Transition period, then major version |
| Changing output type or structure | Caller expressions may error or misbehave | New output and migration plan; major when removing old |
| Removing an output | Configurations depending on it fail | Major version after deprecation notice and migration |

SemVer is a release management convention; what matters is documenting changes clearly and testing consumer examples before releasing.

## 10. Documenting outputs

A module's README should maintain an output table alongside the code:

| Output | Expected data type | Description | Sensitive? |
|---|---|---|---|
| `vpc_id` | `string` | Created VPC ID | No |
| `private_subnet_ids` | `list(string)` | Private subnet IDs | No |
| `private_subnet_ids_by_name` | `map(string)` | Map of subnet name to ID | No |
| `database_password` | `string` | Database password | Yes |

Types in the table are expected types inferred from the `value` expression; Terraform does not require declaring a `type` attribute in `output` blocks. If an output is an object, documentation should describe each attribute and its type.

For each output, documentation should cover:

- Name and intended purpose.
- Data shape and how to access it.
- Conditions under which the value exists or is meaningful.
- Ordering or key rules for collections.
- Sensitivity status and state storage caveats.
- Compatibility notes if the output is changed or removed.

Usage example in README:

```hcl
module "network" {
  source  = "example/network/aws"
  version = "1.2.0"

  name     = "payments"
  vpc_cidr = "10.50.0.0/16"
}

module "application" {
  source = "./modules/application"

  subnet_ids = module.network.private_subnet_ids
}
```

Readers can understand how to wire modules via outputs without looking up internal resource names inside the network module.

## 11. Verifying outputs

### 11.1. Using the Terraform CLI

After applying the root module, you can inspect all outputs:

```bash
terraform output
```

Inspect a specific output:

```bash
terraform output network_id
```

Retrieve a simple string value for scripts:

```bash
terraform output -raw network_id
```

Retrieve structured data:

```bash
terraform output -json
```

`-raw` works for scalar values that the CLI can represent as strings; for lists or objects, use JSON. JSON output includes metadata such as type and sensitive status alongside the value. Treat JSON output as data that may contain secrets and avoid writing it to public logs.

### 11.2. Verifying after apply

When reviewing outputs, verify:

- Does the value match the intended resource or service?
- Do the name, type, and structure match documentation?
- Do collections have the promised count, keys, and ordering?
- Are empty or null values handled as specified by the contract?
- Are sensitive outputs marked and protected?
- Can calling modules consume outputs without accessing internal resources?

Outputs reflect module data at the time state was last updated. If infrastructure is modified outside Terraform, outputs in state may not immediately match reality until a refresh or subsequent run updates state.

### 11.3. Testing outputs in a module

With Terraform 1.6 and later, native Terraform tests can validate outputs using assertions inside `run` blocks. Conceptual example:

```hcl
run "network_outputs_are_exposed" {
  command = plan

  assert {
    condition     = output.vpc_id != ""
    error_message = "vpc_id must be a non-empty string."
  }
}
```

For this test to run, the module and provider configuration must support `plan` in the test environment, and the output must be known during planning. If values are only known after apply, use an appropriate test strategy and sandbox environment. Tests with `command = apply` can provision real resources; control permissions, cost, and cleanup.

### 11.4. Verifying compatibility of user examples

Examples in `examples/` are an important part of the contract. When changing outputs, run validate/plan on examples and check `module.<name>.<output>` references. If an output changes type, an outdated example can catch the error even when the module itself still validates.

## 12. Common design mistakes

| Mistake | Consequence | How to improve |
|---|---|---|
| Exporting entire resource objects | Callers couple to provider details and internal structure | Export only required attributes or a purposefully designed object |
| Generic output names | Consumers struggle to understand what the value represents | Use meaningful names such as `vpc_id`, `service_endpoint` |
| Missing descriptions | Callers do not know units, scope, or usage conditions | Write descriptions for every public output |
| Using lists when stable keys are needed | Callers depend on indices and ordering | Use a map with meaningful keys |
| Renaming outputs without notice | Calling module configurations break | Add the new output and retain the old one during a transition period |
| Changing type while keeping the name | Caller expressions may fail or receive different data | Create a new output and release under compatibility policy |
| Forgetting sensitive when re-exporting | Secret values may leak in the CLI | Mark sensitive on every re-exporting output |
| Thinking sensitive encrypts state | Secrets remain in state or plans | Encrypt backends, restrict permissions, and protect artifacts |
| Overusing `depends_on` | Complex dependency graph and reduced parallelism | Rely on value references; declare only hidden dependencies |
| Outputting all internal data | API bloats and becomes hard to maintain | Expose only values with a clear consumer |

## 13. Workflow for designing and releasing outputs

You can follow this sequence when building or modifying a module:

1. Identify what information module consumers need to connect the next step.
2. Choose the smallest value shape that meets the need: scalar, list, map, or object.
3. Name outputs by public meaning, not internal resource names.
4. Write descriptions stating content, type, units, and usage conditions.
5. Mark `sensitive` if the value should not appear in standard CLI display.
6. Re-export outputs through the root module if upper-level configurations need them.
7. Check dependencies and preconditions; add `depends_on` only for real hidden relationships.
8. Update README, examples, tests, and changelog.
9. Assess whether changes are compatible with consumers of previous versions.
10. Run fmt, validate, test, and plan in an appropriate environment before releasing.

## 14. Output contract review checklist

- [ ] Every output has a clear name reflecting the meaning needed by module consumers.
- [ ] Every public output has a complete description.
- [ ] `value` exposes only necessary attributes, avoiding full resource objects without reason.
- [ ] Data types and collection/object structures are clearly documented.
- [ ] Key rules, ordering, empty values, and null behavior are defined.
- [ ] Child module outputs are re-exported through the root module when callers need them.
- [ ] Sensitive outputs are marked `sensitive = true` across publishing layers.
- [ ] State, plans, JSON output, and logs are appropriately protected.
- [ ] `precondition` expresses a meaningful condition where needed.
- [ ] `depends_on` is used only for hidden dependencies not expressed by `value`.
- [ ] Changes to output names, types, or semantics have been evaluated for compatibility.
- [ ] README, examples, tests, and changelog reflect the current contract.

## 15. Self-assessment questions

1. What syntax does a parent module use to access a child module's output?
2. Why must the root module re-export an output if upper-level users need to read a value from a child module?
3. When should you choose a list, map, or object for an output?
4. Why should you avoid exporting an entire resource object?
5. How does `sensitive = true` protect an output, and what does it not protect?
6. When are output preconditions or `depends_on` needed?
7. Why can renaming an output be a breaking change?
8. How can consumers be migrated from an old output to a new output?
9. What should be checked when an output changes structure?

Learners are ready to design module interfaces when they can select minimal yet sufficient outputs, document types and semantics accurately, protect sensitive data, and plan changes without surprising module consumers.
