# Configuration Outputs and Exchange Contracts Between Infrastructure Components

An IaC system is typically divided into multiple modules or deployment units. A network module creates the VPC and subnets; a data module creates databases; an application module deploys services using that network and data. For these parts to work together, they must exchange values such as network IDs, subnet lists, service endpoints, or resource names.

In Terraform, an **output** is the mechanism for exposing values from a module. Outputs let a calling module consume a child module's results, let operators inspect post-deployment information, and form an exchange interface between infrastructure units. When teams depend on these values, an output becomes part of a **contract**: it needs an agreed-upon name, data type, meaning, scope, security rules, and change process.

A well-designed output contract reduces coupling between modules' internal details. Teams can change how resources are created inside a module while keeping the interface stable for consumers.

## What is an output in Terraform?

An output block declares a value that a module wants to expose. This value is typically derived from a resource attribute, local value, input variable, or expression result.

```hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}

output "vpc_id" {
  description = "ID of the created VPC network"
  value       = aws_vpc.main.id
}
```

In this example, `vpc_id` is the output name and `aws_vpc.main.id` is the exposed value. Terraform does not create extra resources when declaring an output; outputs simply provide information about the configuration's results.

An output can hold a string, number, boolean, list, map, or object. When multiple related attributes need to be exchanged, you can expose a structured object rather than many separate values.

```hcl
output "network_summary" {
  description = "Network connection information for workloads"
  value = {
    network_id = aws_vpc.main.id
    region     = var.region
    cidr_block = aws_vpc.main.cidr_block
  }
}
```

An output may be unknown during the `plan` stage if it depends on a resource not yet created. After a successful apply, Terraform stores the final value in state so it can be displayed or supplied to calling modules.

## Child module outputs and root module outputs

Terraform distinguishes between a child module and a root module based on how the configuration is invoked.

### Child module outputs

A child module exposes values for its caller to use. For example, a `network` module can create a VPC and subnets, then expose their IDs:

```hcl
# modules/network/outputs.tf
output "vpc_id" {
  description = "ID of the VPC"
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "List of private subnet IDs"
  value       = aws_subnet.private[*].id
}
```

The expression `aws_subnet.private[*].id` assumes the subnets are declared using `count`. If the resource uses `for_each`, the list can be obtained with `values(aws_subnet.private)[*].id` or a `for` expression suited to the data structure.

The calling module accesses outputs through the module name and output name:

```hcl
module "network" {
  source      = "./modules/network"
  environment = var.environment
  region      = var.region
}

module "application" {
  source             = "./modules/application"
  vpc_id             = module.network.vpc_id
  private_subnet_ids = module.network.private_subnet_ids
}
```

`module.network.vpc_id` and `module.network.private_subnet_ids` are references to child module outputs. These references both pass data to the application module and allow Terraform to recognize the dependency relationship between the two modules.

### Root module outputs

The root module is the entry point of a Terraform configuration. Root module outputs can be viewed after apply via the CLI, used in subsequent operational steps, or read by an external system through authorized mechanisms.

```hcl
output "application_endpoint" {
  description = "Access address of the application service"
  value       = module.application.service_endpoint
}

output "network_id" {
  description = "Network ID supporting the deployment"
  value       = module.network.vpc_id
}
```

Child module outputs do not automatically appear as root-level outputs. If operators or external systems need to read them through the root module, you must declare outputs at the root to forward the values to expose.

## Outputs as an exchange contract

When a module is only used by its author, output names may only need to be clear within a small scope. Once multiple modules, repositories, or teams consume those values, outputs become an interface that must be managed like a contract.

An output contract should specify at least:

| Element | What to define | Example |
| --- | --- | --- |
| Name | Stable, meaningful name | `private_subnet_ids` |
| Data type | Value type and structure | `list(string)` |
| Meaning | What the value represents | IDs of subnets without public IP assignment |
| Scope | Which environment, region, or account it belongs to | Subnets in `staging`, region `ap-southeast-1` |
| Lifecycle | When the value is created, changed, or invalidated | Changes when subnets are replaced |
| Optionality | Whether it can be empty or absent | List may be empty if the environment creates no private subnets |
| Security | Whether it contains sensitive data | Public endpoint; contains no passwords |
| Version | How structural changes are identified | `schema_version = 1` |
| Owner | Team responsible for maintaining the interface | Platform team |

The contract should help consumers understand how to use the value and the impact when it changes. Listing only an output name without explaining its scope or lifecycle can lead callers to use an ID from the wrong environment or hold onto an expired endpoint.

### Exposing the necessary values

A module should expose the information consumers actually need. An application module may need the network ID and subnet list, without needing every internal attribute of every network resource.

```hcl
output "network_contract" {
  description = "Network interface for workloads"
  value = {
    schema_version     = 1
    network_id         = aws_vpc.main.id
    private_subnet_ids = aws_subnet.private[*].id
    region             = var.region
  }
}
```

The object above bundles related values into a structure that can be passed as a single input. `schema_version` lets consumers verify which structure version they are using. When there are only one or two simple values, separate outputs may still be easier to read; do not wrap values in an object if it only adds complexity.

### Consuming the contract in a downstream module

The application module can declare an input variable with a matching object type:

```hcl
variable "network" {
  description = "Network information exposed by the platform module"
  type = object({
    schema_version     = number
    network_id         = string
    private_subnet_ids = list(string)
    region             = string
  })

  validation {
    condition     = var.network.schema_version == 1
    error_message = "Application module only supports network contract version 1."
  }
}
```

The root module connects the two parts:

```hcl
module "network" {
  source      = "./modules/network"
  environment = var.environment
  region      = var.region
}

module "application" {
  source  = "./modules/application"
  network = module.network.network_contract
}
```

When the input contract is declared with an object type, Terraform can verify structure and data types. Validation adds a check for the schema version supported by the consuming module. If the provider introduces an incompatible structural change, the error surfaces earlier instead of failing deep inside a resource attribute during deployment.

## Outputs create dependency relationships between components

When one module consumes another module's output, Terraform builds the dependency graph from those references. For example, the application module receives `network_id` created by the network module. Terraform knows network details must be ready before configuring application resources that depend on them.

```text
module.network
   |
   | network_id, private_subnet_ids
   v
module.application
   |
   | service_endpoint
   v
root output / operational system
```

Output references are usually sufficient for Terraform to infer data dependencies. Do not add `depends_on` solely to repeat a relationship already expressed via input values. Only declare explicit dependencies when there is a real operational dependency that Terraform cannot infer from references.

An output can be part of an interface consumed by many modules. If an output is removed or renamed, every place referencing it may fail during validate or plan. Therefore, locate and update consumers before removing a published output.

## Reading outputs after deployment

The Terraform CLI provides the `terraform output` command to inspect root module outputs in the current state.

```bash
# List root module outputs
terraform output

# Retrieve a single string output
terraform output -raw application_endpoint

# Export output structure as JSON
terraform output -json
```

`-raw` suits simple values such as strings. `-json` is useful when scripts or other tools need structured output data. Systems consuming JSON must check types and handle cases where an output does not exist or has not been created yet.

`terraform output` reads data from the current state. If the configuration recently changed without being applied, outputs in state may still reflect the previous deployment. Therefore, do not treat stale outputs as proof that a new plan has been applied successfully.

Outputs are stored in state. Anyone with read access to state can access those values according to the backend's controls. Protect state and its copies, especially when outputs contain internal information or sensitive data.

## Exchanging data between independent root modules or systems

References such as `module.network.vpc_id` work within the same Terraform configuration where the caller knows the child module. When two deployment units are independent root modules, they cannot directly reference each other's modules. An explicitly published exchange channel is needed.

### Using `terraform_remote_state`

A root module can read outputs from another state via the `terraform_remote_state` data source:

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "company-iac-state"
    key    = "platform/network/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

locals {
  network_id = data.terraform_remote_state.network.outputs.network_id
}
```

This example assumes the network state is stored in S3. The consumer must configure the right backend and have permission to access the state. Bucket name, key, and region must match the provider's actual configuration.

`terraform_remote_state` offers a convenient interface to read root outputs, but backend access often grants permission to read the entire state snapshot rather than only the referenced outputs. Because state can hold sensitive data, do not treat remote state as a public sharing channel or grant broad read access to teams that do not need it.

### Using a configuration store or shared service

Across independent teams or differing security boundaries, required values can be published via Parameter Store, a secret manager, DNS, a service registry, an internal API, or a controlled configuration store. Consumers receive only the permitted values instead of read access to the entire provisioning system's state.

For example, the platform team can publish the network ID under a standardized configuration path such as `/platform/prod/network/vpc-id`; the application team is granted read permission for that specific path. Service endpoints can be published via DNS or service discovery so callers do not depend on the deploying team's state layout.

The exchange channel should define its owner, read/write permissions, validity period, update rules, and how missing values are handled. Do not use a shared configuration store where every team has write access, as that undermines trust in the contract.

## Securing outputs and sensitive data

Outputs can contain internal endpoints, network addresses, ARNs, account names, or operational details. Some values may be considered sensitive, such as passwords or tokens. Evaluate data before exposing it.

### Marking sensitive outputs

Terraform allows marking an output with `sensitive = true`:

```hcl
output "database_password" {
  description = "Database connection password"
  value       = var.database_password
  sensitive   = true
}
```

This marking instructs Terraform to redact the value in certain standard displays, but it does not encrypt the output in state or replace backend protection. Export modes such as `terraform output -json` or `terraform output -raw` can reveal sensitive values in plain text; use them only in protected environments and do not print the output to public logs.

### Limiting exposure of secrets

Prefer exposing references to secrets or identifiers in a secret manager rather than the secret values themselves. For example, a module can expose the ARN or name of a secret; the application fetches the secret value directly from the secret manager using its runtime identity.

```hcl
output "database_secret_arn" {
  description = "ARN of the secret containing database credentials"
  value       = aws_secretsmanager_secret.database.arn
}
```

An ARN or secret name is not a password, though it can still reveal system structure and requires appropriate access controls. Applications should only be granted permission to read the secrets they need at runtime. Do not put passwords in outputs merely because another module needs to connect to a database.

### Controlling outputs in CI/CD

Do not print the entire `terraform output -json` to pipeline logs unless you are certain of all data it contains. When passing outputs to a subsequent step, select only the needed fields, filter the data, restrict artifact permissions, and set appropriate retention periods. Do not pass secrets via command-line arguments if the operating system or CI platform may record them in process lists or logs.

## Change management and contract compatibility

An output already used by other modules is part of a public interface. Changing it can affect multiple repositories or pipelines.

### Compatible vs. breaking changes

Different changes carry different compatibility risks:

| Change | Potential impact | How to manage |
| --- | --- | --- |
| Adding a new output | Existing consumers are usually unaffected | Publish description and update contract documentation |
| Adding an optional field to an object | Flexible consumers keep working; strict schema validators may need updates | Clearly define defaults and handling for the new field |
| Renaming an output | Existing references fail | Introduce the new name alongside the old one, migrate consumers, then remove the old name |
| Changing data type | Consumers may become invalid | Treat as a breaking change and release a new contract version |
| Changing value meaning while keeping the name | Can cause subtle bugs because configs remain valid | Never reuse a name for a different meaning; announce semantic changes clearly |
| Changing resource lifecycle | IDs or endpoints may change, requiring consumer updates | Communicate impact, support migration, and check deployment ordering |

Data type alone does not determine compatibility. An output that remains a `string` but switches from an internal URL to a public URL has changed its meaning and security profile. Contracts must specify semantics and scope, not just types.

### Versioning contracts

For interfaces consumed by multiple teams, you can include a `schema_version` field or use module versioning to signal changes. Compatible additions can be made within the same contract version if consumers are designed to ignore unknown fields. Breaking changes should introduce a new version and a migration plan.

Example versioned output object:

```hcl
output "network_contract" {
  value = {
    schema_version = 2
    network_id     = aws_vpc.main.id
    region         = var.region
    dns_zone_id    = aws_route53_zone.internal.zone_id
  }
}
```

If a consumer only supports version `1`, validation should reject version `2` until the consuming team upgrades. During the transition period, the provider can maintain both old and new outputs in parallel if operational overhead allows.

### Output change workflow

When modifying a contract, teams can follow this sequence:

1. Locate all modules, root modules, and pipelines consuming the output.
2. Determine whether the change is a compatible addition or a breaking change.
3. Update descriptions, data types, examples, and contract version.
4. Add new outputs in parallel if a transition period is needed.
5. Update and test consumers in an appropriate environment.
6. Deploy the provider changes, then migrate consumers according to plan.
7. Remove the old output only after confirming no consumers remain.

Planning should account for both apply timing and resource lifecycles. If an output changes because a resource is replaced, consumers may need to be updated in the same rollout or in an agreed sequence.

## Testing outputs and exchange contracts

Testing goes beyond checking that an output has a value. It must verify that the value has the right type, intended meaning, correct environment, and does not leak unauthorized data.

Checks to include in the workflow:

- **Type checks:** does the output match the string, number, list, or object specified in the contract?
- **Structure checks:** does the object have all required fields and a supported `schema_version`?
- **Scope checks:** do IDs, endpoints, or ARNs belong to the expected account, project, region, and environment?
- **Dependency checks:** does the consuming module receive the right output and does Terraform construct a valid deployment order?
- **Security checks:** does the output contain passwords, tokens, or unnecessary sensitive data?
- **Compatibility checks:** do existing consumers still work when the provider adds or modifies outputs?
- **Post-apply checks:** do values read from state match actual resources and is the service ready?

Example basic checks for a Terraform module:

```bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
terraform plan
```

`validate` checks configuration and expressions in an initialized module/provider context; `plan` verifies references and dependent values given appropriate inputs and access permissions. To test integration contracts, create a test root module that calls both the provider module and consuming module, then verify that outputs are passed correctly.

In CI/CD, you can automate checks for `schema_version`, required fields, and expected account/region. If outputs are published via Parameter Store or an API, test read/write permissions and how new versions are handled when released.

## End-to-end example: network exposing data to an application

Suppose the platform team owns the network module and the application team uses that network. The network module exposes a contract containing the network ID, private subnets, and deployment region. The application module consumes this contract to configure workloads.

```hcl
# modules/network/outputs.tf
output "network_contract" {
  description = "Connectivity contract for workloads"
  value = {
    schema_version     = 1
    network_id         = aws_vpc.main.id
    private_subnet_ids = aws_subnet.private[*].id
    region             = var.region
  }
}
```

```hcl
# modules/application/variables.tf
variable "network" {
  type = object({
    schema_version     = number
    network_id         = string
    private_subnet_ids = list(string)
    region             = string
  })

  validation {
    condition     = var.network.schema_version == 1
    error_message = "Network contract must have schema_version equal to 1."
  }
}
```

```hcl
# Root module
module "network" {
  source      = "./modules/network"
  environment = var.environment
  region      = var.region
}

module "application" {
  source  = "./modules/application"
  network = module.network.network_contract
}

output "application_endpoint" {
  description = "Post-deployment application endpoint"
  value       = module.application.service_endpoint
}
```

The application module can use `var.network.network_id`, `var.network.private_subnet_ids`, and `var.network.region` to configure its resources. The root module exposes the post-deployment endpoint for operators or downstream systems to use.

With this contract, the platform team can change how the VPC or subnets are built inside their module without forcing the application team to know internal resource details. As long as the output maintains its committed name, type, meaning, and lifecycle, consumers need no changes. If the contract must change, both teams have a clear basis for versioning and coordinating rollouts.

## Output design checklist

Before exposing an output for other modules or teams to use, review:

- Is this value truly needed by consumers?
- Is the output name descriptive and stable?
- Are the data type and structure clearly defined?
- Which environment, account, project, and region does the value belong to?
- Which resource lifecycle is the value tied to, and when does it change?
- Can consumers handle empty, null, or not-yet-available values?
- Does the output contain secrets or internal data requiring access restrictions?
- If used across root modules, does the exchange channel enforce proper access limits?
- Are contract changes versioned with a migration plan?
- Are there tests confirming the output matches actual resources after apply?

Outputs serve as the interface through which infrastructure components exchange data. When teams expose only what is necessary, document contracts clearly, protect data, and manage changes with versioning, modules can collaborate without deep coupling to each other's internals. This lays the groundwork for organizing IaC into independent, reusable units operated consistently through CI/CD pipelines.
