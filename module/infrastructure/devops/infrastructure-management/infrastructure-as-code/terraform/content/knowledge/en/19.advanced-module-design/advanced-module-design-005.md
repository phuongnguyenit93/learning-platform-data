# Designing Stable Outputs and Limiting Dependencies on Internal Details

A Terraform module is a configuration unit with an input and output interface. A calling module should only need to know values that serve its work, such as a network ID, subnet IDs, an endpoint, or an identity ARN. When a module exports entire resource objects or lets consumers rely on internal structures, a small implementation change can force many other modules to update.

Designing stable outputs lets a module change its internal implementation without breaking consumers. A good interface uses domain-meaningful names, defines clear data types, exports only necessary information, and ensures the dependency graph follows actual data flows. This is the foundation for reusing modules, upgrading versions, and organizing multiple Terraform stacks without tightly coupling implementation details.

After this lesson, learners will be able to:

- Identify inputs/outputs as the public contract of a Terraform module.
- Design outputs with stable names, types, and meanings tailored to consumer needs.
- Limit exported data, avoiding coupling other modules to resource objects or internal attributes.
- Organize inputs into clear data types and enforce contracts with validations.
- Understand how referencing module outputs creates dependencies in the Terraform graph.
- Evaluate output changes by compatibility impact and versioning strategy.
- Refactor internal resources while keeping module interfaces and state mappings controlled.
- Test module interfaces using consumer examples and appropriate Terraform checks.

## 1. Modules have a public interface

A Terraform module may contain many resources, data sources, local values, and child modules. Consumers interact with the module through its declared input variables and outputs. File layout, resource names, and internal organization belong to the module's implementation, unless the module explicitly exposes part of that information via outputs.

Example root module calling a network module:

```hcl
module "network" {
  source = "./modules/network"

  vpc_cidr = "10.40.0.0/16"
}

module "application" {
  source = "./modules/application"

  network_id = module.network.network_id
  subnet_ids = module.network.private_subnet_ids
}
```

The `application` module only needs the network ID and subnet ID list. It does not need to know whether the `network` module uses resources named `aws_vpc.this`, `aws_subnet.private`, or a child module to create them.

```mermaid
flowchart LR
    subgraph NetworkModule[Network module]
        VPC[aws_vpc.this]
        SUB[aws_subnet.private]
        O1[output network_id]
        O2[output private_subnet_ids]
        VPC --> O1
        VPC --> SUB
        SUB --> O2
    end
    O1 --> I1[Input network_id]
    O2 --> I2[Input subnet_ids]
    subgraph AppModule[Application module]
        I1 --> SG[Security group]
        I2 --> EC2[Application instances]
        SG --> EC2
    end
```

The public interface acts as a boundary between the two modules. The consumer depends on the meaning of the outputs; the module owns the right to change how internal resources are created as long as it continues to satisfy that contract.

## 2. Designing outputs by meaning, not internal structure

Output names should describe the values consumers need, for example:

- `network_id`: identifier of the network the workload joins.
- `private_subnet_ids`: private subnets keyed by stable identifiers.
- `service_endpoint`: connection address for the service.
- `service_identity_arn`: role or identity identifier for the workload.
- `database_connection_secret_arn`: secret identifier in a secret manager, rather than a raw password.

These names convey the contract and intended use. They do not require consumers to know internal resource names or how many resources the module creates.

### Stable output example

In `modules/network/outputs.tf`:

```hcl
output "network_id" {
  description = "ID of the network available for workloads"
  value       = aws_vpc.this.id
}

output "private_subnet_ids" {
  description = "Private subnets mapped by stable logical key"
  value = {
    for key, subnet in aws_subnet.private : key => subnet.id
  }
}
```

The consumer only uses the values it needs:

```hcl
module "application" {
  source = "./modules/application"

  network_id = module.network.network_id
  subnet_ids = module.network.private_subnet_ids
}
```

If the `network` module replaces `aws_vpc.this` with another implementation while still outputting the same network ID, consumers require no changes. Similarly, subnets could be created with a different resource or provided from an existing source, provided the module continues fulfilling the output's meaning.

### Avoid exporting entire resource objects

An output like the following can create an overly broad interface:

```hcl
# Example not recommended as a default interface
output "vpc" {
  value = aws_vpc.this
}
```

Consumers might start referencing multiple provider-specific attributes:

```hcl
module "application" {
  source = "./modules/application"

  network_id  = module.network.vpc.id
  dns_support = module.network.vpc.enable_dns_support
  owner_id    = module.network.vpc.owner_id
}
```

When consumers rely on multiple object attributes, the `network` module struggles to change providers, resource types, or configuration approaches without breaking consumers. An attribute could be removed, change type, or change meaning during a provider upgrade.

Export attributes intentionally:

```hcl
output "network_id" {
  value = aws_vpc.this.id
}

output "network_owner_id" {
  value = aws_vpc.this.owner_id
}
```

Only add `network_owner_id` if consumers genuinely need it. Do not create outputs for every attribute simply because the provider supplies them.

## 3. Choosing suitable output data types

Output types affect how consumers use a module. Simple values such as `string`, `number`, or `bool` work well when a module only needs to publish a single attribute. Collections or objects fit when values are related and need to be passed together.

| Output shape | Example | When appropriate |
| --- | --- | --- |
| Scalar | `network_id = "vpc-..."` | A single identifier or value. |
| List | `private_subnet_ids = ["subnet-a", "subnet-b"]` | Ordered list where consumers do not need logical names per element. |
| Map | `{ app_a = "subnet-a", app_b = "subnet-b" }` | Consumers need stable keys to select elements. |
| Object | `{ id = "...", private_subnet_ids = {...} }` | A group of related values forming a shared contract. |

### Maps with stable logical keys

When creating resources with `for_each`, use meaningful keys such as `app_a`, `app_b`, or `private_data`. Map outputs preserve those keys so consumers do not depend on element position.

```hcl
resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id            = aws_vpc.this.id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.availability_zone
}

output "private_subnet_ids" {
  value = {
    for key, subnet in aws_subnet.private : key => subnet.id
  }
}
```

Consumers can pick a subnet by key:

```hcl
subnet_id = module.network.private_subnet_ids["app_a"]
```

Map keys become part of the public contract. Renaming `app_a` to `application_a` can break consumers referencing the old key. Choose keys based on stable roles rather than internal resource names or indices that could shift unexpectedly.

### Objects for grouping related data

When consumers need multiple values describing a single capability, you can output an object:

```hcl
output "network_contract" {
  description = "Network details required for workloads"
  value = {
    id = aws_vpc.this.id
    private_subnet_ids = {
      for key, subnet in aws_subnet.private : key => subnet.id
    }
  }
}
```

The `application` module declares an input with the matching type:

```hcl
variable "network" {
  description = "Network and subnets for the workload"
  type = object({
    id                 = string
    private_subnet_ids = map(string)
  })
}
```

The root module passes the contract:

```hcl
module "application" {
  source = "./modules/application"

  network = module.network.network_contract
}
```

Objects bundle related values and let consumer inputs clearly express their required structure. Do not pack all unrelated outputs into one giant object; objects are also public contracts and must be kept stable.

## 4. Designing inputs to limit reverse dependencies

A module should not ask consumers to pass an entire resource object exported by another module if it only needs a few attributes. Inputs should precisely describe the data the module needs to perform its responsibility.

For example, the `application` module needs a network ID and subnet IDs:

```hcl
variable "network_id" {
  description = "Network ID the application will use"
  type        = string
}

variable "subnet_ids" {
  description = "Subnets allowed for workload deployment"
  type        = map(string)
}
```

Avoid requiring a provider-specific object like `aws_vpc` just to access `.id`, `.owner_id`, and `.enable_dns_support`. `string` inputs or small objects enable the module to work with multiple network sources.

### Using validations for input contracts

Validations catch invalid data close to the module declaration:

```hcl
variable "subnet_ids" {
  description = "Map of subnet IDs by logical key"
  type        = map(string)

  validation {
    condition     = length(var.subnet_ids) > 0
    error_message = "At least one subnet ID must be provided."
  }
}
```

If the module requires specific keys, you can validate the input key set:

```hcl
variable "subnet_ids" {
  type = map(string)

  validation {
    condition = alltrue([
      contains(keys(var.subnet_ids), "app_a"),
      contains(keys(var.subnet_ids), "app_b")
    ])
    error_message = "Subnets for app_a and app_b are required."
  }
}
```

Validations should verify conditions belonging to the module contract, not duplicate every provider rule. If the provider is the authority on whether an ID actually exists, let the provider/API perform that check.

## 5. Limiting dependencies to values consumers actually use

When a consumer references a module's output, Terraform infers dependencies from the expressions. Example:

```hcl
module "application" {
  source = "./modules/application"

  network_id = module.network.network_id
  subnet_ids = module.network.private_subnet_ids
}
```

These values establish a dependency from the `application` module to the `network` module. Terraform knows `application` needs outputs from `network` and orders operations accordingly.

Avoid adding explicit dependencies solely to repeat data relationships:

```hcl
module "application" {
  source = "./modules/application"

  network_id = module.network.network_id
  subnet_ids = module.network.private_subnet_ids

  # Usually redundant because inputs already reference network outputs
  depends_on = [module.network]
}
```

Redundant module-scoped dependencies can force Terraform to wait on broader operations than needed, delay data source reads, or turn more values into unknown during plan. Use data references to express real relationships.

### When are explicit dependencies needed?

Only use `depends_on` when a genuine ordering requirement exists that cannot be expressed through data. For example, an application module must wait for an IAM baseline to finish even though it receives no output from that module:

```hcl
module "application" {
  source = "./modules/application"

  network_id = module.network.network_id
  subnet_ids = module.network.private_subnet_ids

  depends_on = [module.identity_baseline]
}
```

Hidden relationships need a clear operational reason and should be commented. If a dependency applies only to a single resource or data source, scope it to that specific object rather than blocking the entire module.

### Outputs should not create unintended broad dependencies

Outputs can include `depends_on` when the published value must wait for an operation not represented by data. However, adding dependencies to an output affects consumers using that output. Only use this when readiness is part of the public contract.

```hcl
output "service_role_name" {
  description = "Role name with configuration-read policy attached"
  value       = aws_iam_role.application.name

  depends_on = [aws_iam_role_policy_attachment.read_config]
}
```

The output above asserts more than "the role was created": it promises that the related policy attachment has completed in Terraform ordering. If the module only needs to export the role name and consumers do not need to wait on the policy, do not add this dependency.

## 6. Keeping consumers independent of internal resource names

Resource names such as `aws_vpc.this` or `aws_subnet.private` are internal implementation details of the module. Consumers should not need to know those names. When consumers only use `module.network.network_id`, the `network` module can rename resources without altering its public interface.

Internal refactoring example:

```hcl
# Before refactoring
resource "aws_vpc" "this" {
  cidr_block = var.vpc_cidr
}

# After refactoring
resource "aws_vpc" "primary" {
  cidr_block = var.vpc_cidr
}

moved {
  from = aws_vpc.this
  to   = aws_vpc.primary
}

output "network_id" {
  value = aws_vpc.primary.id
}
```

The `moved` block declares a state address change from `aws_vpc.this` to `aws_vpc.primary`, telling Terraform it is the same resource under a new address rather than defaulting to destroy and recreate. Verify that the move suits the resource type and Terraform version, and review the plan after refactoring.

Consumers continue referencing `module.network.network_id`; they do not need to update for the new resource name. If a change alters the resource type or modifies the remote object, a separate migration workflow is needed; `moved` does not make every implementation change a safe rename.

### Do not turn outputs into copies of the state structure

State is internal data used by Terraform to manage resources. Do not export raw state or a huge object holding every resource just so consumers can pick attributes themselves. Doing so couples consumers to provider schemas, resource addresses, and details subject to change.

If another stack needs data, publish minimal outputs at the root module or use appropriate data sources. When using `terraform_remote_state`, keep in mind that read access to outputs via a backend generally equals read access to the corresponding state snapshot; do not treat it as a public sharing mechanism for parties unauthorized to read state.

## 7. Keeping output meaning stable across upgrades

An output is a public contract. When a module is used by multiple stacks, output changes can affect many consumers even when internal resources do not change.

Common changes:

| Output change | Typical compatibility impact | Handling approach |
| --- | --- | --- |
| Adding a new output | Compatible if existing outputs remain unchanged. | Can be released in a minor version per module conventions. |
| Adding fields to an object output | May be compatible for consumers reading only old fields, though types and usage must be checked. | Check consumers and documentation before release. |
| Renaming an output | Breaking change for consumers referencing the old name. | Keep the old output during a deprecation period and add the new output. |
| Removing an output | Breaking change. | Announce ahead of time, migrate consumers, and remove only in a major version. |
| Changing type `string` to `object` | Usually a breaking change. | Add a new output or release a major version. |
| Keeping type but changing meaning | Can cause hard-to-detect logic bugs. | Never silently change semantics; define a new contract. |
| Changing list element order | Can cause consumers to pick the wrong element. | Use a map with logical keys if order is not meaningful. |

### Adding a new output instead of mutating one in use

Suppose an older module has:

```hcl
output "subnet_ids" {
  value = [for subnet in aws_subnet.private : subnet.id]
}
```

The team wants to switch to a map so consumers select subnets by key. A new output can be added:

```hcl
output "private_subnet_ids" {
  description = "Subnet IDs by logical key"
  value = {
    for key, subnet in aws_subnet.private : key => subnet.id
  }
}
```

Retain `subnet_ids` during the transition period, migrate consumers to `private_subnet_ids`, verify all usages, and only then plan to remove the old output in the next major version. Do not change the type of an existing output in place while consumers have not migrated.

### Module versioning

For Registry modules or Git repositories, use clear versions/tags and document interface changes in release notes. Consumers should set intentional version constraints rather than always tracking a continuously changing branch.

Example:

```hcl
module "network" {
  source  = "app.terraform.io/company/network/aws"
  version = "~> 2.4"

  vpc_cidr = var.vpc_cidr
}
```

The constraint above limits upgrades to a minor/patch range consistent with the published module's semantic versioning rules. Review release notes and plans when upgrading; version constraints do not replace compatibility testing.

## 8. Sensitive outputs and minimal data

Modules should only export secrets when consumers genuinely need those values. In many cases, outputting a secret identifier in a secret manager is better than outputting a raw password.

Example:

```hcl
output "database_secret_arn" {
  description = "ARN of the secret containing database connection details"
  value       = aws_secretsmanager_secret.database.arn
}
```

Consumers use the ARN to grant read permissions or configure the application to fetch the secret at runtime. The module does not need to export the password directly.

If exporting a sensitive value is unavoidable:

```hcl
output "bootstrap_token" {
  description = "Temporary bootstrap token"
  value       = var.bootstrap_token
  sensitive   = true
}
```

`sensitive = true` instructs Terraform to mask the value in supported outputs; it does not remove the value from state or saved plans. Backends, plan artifacts, and output read permissions must still be protected. Only export data consumers need, and prefer secret managers or ephemeral/write-only mechanisms where supported by your Terraform and provider versions.

## 9. Avoiding dependencies on unstable outputs

An output can be syntactically valid yet semantically unstable. For example:

- A `first_subnet_id` output computed as `values(aws_subnet.private)[0].id` where map order is not a contract consumers should rely upon.
- An output returning resource names assembled from `count.index`, causing count or order changes to alter meanings.
- An output exposing an internal resource's ARN when the consumer only needs a capability like "role for the application".
- An output containing a list of all child resources, forcing consumers to pick elements using deployment rules.

Prefer maps with stable keys, outputs with clear meanings, and minimal data. If a consumer needs to select a capability, expose that exact capability rather than forcing the consumer to replicate internal logic.

### Do not make consumers infer values from names

Avoid asking consumers to construct ARNs, URLs, or resource names from prefixes, account IDs, and regions when the owning module can output the exact value. String concatenation in consumers exposes internal structure and breaks if the provider changes naming rules.

Instead, export the required value:

```hcl
output "service_endpoint" {
  description = "Connection endpoint for the service"
  value       = aws_lb.application.dns_name
}
```

Consumers treat the endpoint as a contract value without needing to know the load balancer's resource name or how the provider generates DNS names.

## 10. Testing module contracts

A module should include a consumer example demonstrating supported usage of its outputs and inputs. During internal refactoring, run checks to ensure the public interface has not changed unexpectedly.

### Configuration and type checking

```bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
```

`init -backend=false` works well for configuration checks that do not need a state backend connection; providers and modules still need to be initialized as required. In real pipelines, use an init workflow matching the project's lock file and module sources.

### Using a consumer fixture module

Create a small root module that calls the module under test:

```hcl
module "network_under_test" {
  source = "../modules/network"

  vpc_cidr = "10.60.0.0/16"
}

output "consumer_network_id" {
  value = module.network_under_test.network_id
}

output "consumer_private_subnets" {
  value = module.network_under_test.private_subnet_ids
}
```

Fixtures catch renames or removals of outputs in use by consumers. You can combine `terraform test` (Terraform 1.6 and later) for module testing and mock providers where appropriate, though tests must validate contract behavior rather than merely repeating the output expression.

### Testing upgrade compatibility

For modules used by multiple stacks, maintain a list of consumers or representative examples. When changing outputs:

1. Find consumers using old outputs.
2. Determine whether the change is additive or breaking.
3. Add new outputs if a gradual transition is needed.
4. Run validate/tests for the module and consumer fixtures.
5. Generate plans for representative consumers.
6. Document release notes and migration guides.

You cannot test only inside the module and conclude all consumers remain compatible. A contract is only truly stable when tested from the module user's perspective.

## 11. End-to-end example: a network module free to change implementation

Suppose a team has a `network` module providing a VPC and private subnets. Consumers only need the network ID and subnet IDs.

**modules/network/main.tf**

```hcl
variable "vpc_cidr" {
  description = "CIDR block of the network"
  type        = string
}

variable "private_subnets" {
  description = "Private subnets by logical key"
  type = map(object({
    cidr_block        = string
    availability_zone = string
  }))
  default = {}
}

resource "aws_vpc" "this" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id            = aws_vpc.this.id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.availability_zone
}
```

**modules/network/outputs.tf**

```hcl
output "network_id" {
  description = "Network ID for workloads"
  value       = aws_vpc.this.id
}

output "private_subnet_ids" {
  description = "Subnet IDs by logical key"
  value = {
    for key, subnet in aws_subnet.private : key => subnet.id
  }
}
```

**modules/application/variables.tf**

```hcl
variable "network_id" {
  type = string
}

variable "subnet_ids" {
  type = map(string)
}
```

**root/main.tf**

```hcl
module "network" {
  source = "./modules/network"

  vpc_cidr = "10.60.0.0/16"

  private_subnets = {
    app_a = {
      cidr_block        = "10.60.1.0/24"
      availability_zone = "ap-southeast-1a"
    }
    app_b = {
      cidr_block        = "10.60.2.0/24"
      availability_zone = "ap-southeast-1b"
    }
  }
}

module "application" {
  source = "./modules/application"

  network_id = module.network.network_id
  subnet_ids = module.network.private_subnet_ids
}
```

If the `network` module renames `aws_vpc.this` to `aws_vpc.primary`, only the output inside the module needs updating along with an appropriate `moved` block for state. The root module and application module continue using `network_id` and `private_subnet_ids` unchanged.

If the team switches the implementation to an existing VPC queried via a data source, the module can still keep the `network_id` and `private_subnet_ids` outputs. Consumers do not need to know whether the IDs come from a module-created resource or a data source lookup. The module must validate corresponding input conditions and access permissions.

## 12. Common design errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Consumers read whole resource objects | Outputs expose an overly broad provider schema. | Export only required attributes with meaningful names. |
| Renaming an internal resource breaks consumers | Consumers rely on implementation details or the module lacks stable outputs. | Define an output contract and use state migration when refactoring addresses. |
| Output list order changes | Consumers rely on indices rather than logical keys. | Use maps with stable keys. |
| Deleting an output breaks multiple stacks | An output already part of the public API was removed abruptly. | Deprecate, add a new output, migrate consumers, and release breaking changes deliberately. |
| Output type changed without migration | Incompatible contract change. | Add a new output or release a major version. |
| Output keeps name while meaning changes | Semantic contract was not clearly documented. | Preserve old semantics or publish a new contract. |
| Root module has many `depends_on` declarations | Data relationships are not expressed via inputs/outputs or dependencies are overly broad. | Pass required data and keep only justified hidden dependencies. |
| Consumers construct ARNs/endpoints themselves | Module failed to export the needed capability. | Export the value determined by the module. |
| Outputs contain raw secrets | Interface exposes more data than consumers need. | Prefer secret ARNs/references; if sensitive values are required, mark `sensitive` and protect state/plans. |
| Refactoring causes resource destroy/create | State addresses changed without appropriate migration. | Use `moved` blocks or a reviewed state migration procedure. |

## 13. Module design and upgrade process

1. **Identify consumers:** who will call the module and which capabilities must it provide?
2. **List minimal inputs:** accept only data needed to fulfill the module's responsibility.
3. **Design semantic outputs:** name by purpose, enforce clear types, and provide stable values.
4. **Hide implementation:** avoid exporting whole resource objects, locals, or state structures unless consumers need them.
5. **Define dependencies:** use output/input references so Terraform infers data relationships.
6. **Limit hidden dependencies:** use `depends_on` only for ordering requirements that cannot be expressed via data.
7. **Classify data:** mark `sensitive`, avoid exporting secrets, and protect state/plans.
8. **Define compatibility:** determine which changes are additive, deprecated, or breaking.
9. **Test consumers:** run fixtures, tests, and plans for representative scenarios.
10. **Migrate state:** when refactoring resource addresses, prepare `moved` blocks or an appropriate migration procedure.
11. **Publish with documentation:** document versions, release notes, examples, and upgrade instructions.
12. **Track consumers:** monitor upgrades and retire old outputs per the announced schedule.

## 14. Module interface review checklist

**Inputs**

- Do inputs clearly describe the data the module needs?
- Are data types simple and stable?
- Are validations present for contract conditions?
- Do consumers avoid having to pass an entire resource object just to supply one attribute?

**Outputs**

- Do output names describe public meanings?
- Do outputs contain only the data consumers actually need?
- Have full resource objects and state exports been avoided?
- Do maps use stable logical keys when consumers need to identify elements?
- Are secrets minimized and marked `sensitive` when required?

**Dependencies**

- Do consumers receive values through clear output/input wiring?
- Are module-level `depends_on` declarations free of redundancy?
- Do hidden dependencies have a valid operational reason and narrow scope?
- Are outputs delayed no more broadly than necessary?

**Compatibility and refactoring**

- Will output changes break current consumers?
- Can new outputs be added before removing old ones?
- Do version numbers and release notes reflect breaking impact?
- Do refactored resource addresses have `moved` blocks or an appropriate migration plan?
- Have consumer fixtures and representative plans been tested?

## Conclusion

Stable outputs form the public contract that lets a Terraform module evolve its implementation without forcing consumers to change alongside it. Export meaningful values with clear data types and minimal scope; keep resource names, state structures, and provider-specific attributes internal to the module. Output/input references convey needed dependencies to Terraform, while `depends_on` is reserved for hidden ordering relationships. During upgrades, evaluate compatibility, versioning, state migration, and testing from the consumer's perspective to keep modules reusable and safe to refactor.
