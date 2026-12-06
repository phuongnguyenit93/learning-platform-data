# Extracting Inputs, Outputs, and Reusable Components from an Initial Configuration

When starting to manage infrastructure with Infrastructure as Code (IaC), teams often place resources in a single configuration to deploy quickly and see relationships between them. That organization works for a small experiment, but as the system grows, code accumulates hardcoded values, duplication across environments, and ambiguity over which parts are reusable. Even a minor networking, application, or security tweak can force readers to inspect the entire configuration to understand its impact.

Refactoring an initial configuration into inputs, outputs, and reusable components separates what is passed from the outside, what is computed internally, and what needs to be shared between components. With Terraform, variables form the input interface, outputs publish results, locals name derived values, and modules encapsulate groups of resources with clear responsibilities.

The goal is not to turn every resource into its own module. A good structure draws boundaries just right for reuse, testing, and independent change, while keeping dependencies and state easy to reason about. Within the `DEVOPS_IAC_FUNDAMENTALS` module, this is the foundational step to turn an initial deployment configuration into scalable, reviewable, and consistently operable IaC code.

## 1. Recognizing When an Initial Configuration Is Hard to Maintain

An initial configuration often groups networks, subnets, security groups, servers, databases, and environment settings into the same set of files. Values such as project names, CIDRs, machine types, replica counts, or regions may be written directly inside resources.

Simple example:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.20.0.0/16"

  tags = {
    Name        = "payments-prod"
    Environment = "prod"
  }
}

resource "aws_subnet" "private" {
  vpc_id            = aws_vpc.main.id
  cidr_block        = "10.20.10.0/24"
  availability_zone = "ap-southeast-1a"
}

resource "aws_instance" "api" {
  ami           = "ami-0123456789abcdef0"
  instance_type = "t3.small"
  subnet_id     = aws_subnet.private.id

  tags = {
    Name = "payments-api-prod"
  }
}
~~~

The snippet shows direct dependencies, yet several values are tied to one specific environment. To deploy staging or another application, a team might copy the entire block and edit names and values. Such copying easily introduces unintended discrepancies between configuration variants.

### 1.1. Signs It Is Time to Refactor

- The same CIDR, tag, or naming rule appears across many resources.
- Every environment has a near-identical copy of the same configuration.
- Changing one value requires editing multiple places.
- Dependent resources express relationships only via hardcoded ID strings.
- A reusable group of resources is tightly coupled to a specific application.
- Reviewers struggle to see which inputs change which resources.
- Configuration holds excessive environment conditionals or inconsistent variable names.
- Testing a single component requires deploying the entire system.

Not every small configuration needs modularization. If there are only a few resources and a single environment, adding layers of modules can make code harder to read. Refactor when clear responsibility boundaries or genuine reuse needs exist.

## 2. Four Components to Distinguish

In Terraform, variables, outputs, locals, and modules solve different problems.

| Component | Role | Examples |
| --- | --- | --- |
| Input variables | Receive values from caller or deployment environment | `project_name`, `cidr_block`, `instance_type` |
| Outputs | Publish results for root module or other callers | `vpc_id`, `subnet_ids`, `service_endpoint` |
| Locals | Name values derived from inputs or internal expressions | `common_tags`, `resource_name` |
| Modules | Package resources, variables, outputs, and logic into reusable units | network module, application module |

Visualizing the flow:

~~~mermaid
flowchart LR
    A["Input variables"] --> B["Module"]
    B --> C["Resources and locals"]
    C --> D["Output values"]
    D --> E["Root module or another module"]
    F["Environment tfvars"] --> A
~~~

Inputs and outputs form the interface across scopes. Locals organize internal logic. Modules group parts sharing a single responsibility and expose the required interface.

## 3. Extracting Hardcoded Values into Input Variables

Input variables allow the same configuration to accept different values per environment or deployment run. Instead of hardcoding names, CIDRs, or machine types in resources, declare clearly named variables and pass values from the root module or variable files.

### 3.1. Declaring Typed Variables

Example:

~~~hcl
variable "project_name" {
  description = "Project name used for resource naming"
  type        = string
}

variable "environment" {
  description = "Deployment environment"
  type        = string
}

variable "vpc_cidr" {
  description = "CIDR block of the virtual network"
  type        = string
}

variable "instance_type" {
  description = "Application server instance type"
  type        = string
  default     = "t3.small"
}
~~~

Declaring `type` lets Terraform validate input types. `description` helps module consumers understand each variable's purpose. Use `default` only when a sensible, safe default exists; environment-mandatory values like CIDRs or accounts should not be defaulted arbitrarily.

### 3.2. Using Validation to Constrain Value Domains

A correctly typed variable can still carry an invalid value. Validation catches improper inputs before resources are created.

~~~hcl
variable "environment" {
  description = "Deployment environment"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging, or prod."
  }
}

variable "instance_count" {
  description = "Number of application instances"
  type        = number
  default     = 1

  validation {
    condition     = var.instance_count >= 1 && var.instance_count <= 10
    error_message = "instance_count must be between 1 and 10."
  }
}
~~~

Validation should reflect agreed business rules or constraints. Avoid arbitrary restrictions that prevent the module from working in other valid environments.

### 3.3. Using Objects to Group Related Inputs

When a module receives multiple values describing a single component, an `object` type creates a structured interface.

~~~hcl
variable "network_config" {
  description = "Network configuration for the application"
  type = object({
    cidr_block = string
    private_subnets = map(object({
      cidr = string
      zone = string
    }))
  })
}
~~~

Object types show callers the exact structure required and let the module validate attributes. Use objects for closely related values; avoid giant objects holding the entire system's configuration, which makes interfaces hard to understand and evolve.

### 3.4. Choosing Defaults Intentionally

Defaults fit low-risk, general-purpose values such as a logging flag or a baseline test size. Sensitive or environment-dependent values should be required from the caller.

A reusable module should never assume:

- Target account or subscription.
- Production region.
- Potentially conflicting CIDRs.
- Globally unique resource names.
- Broad IAM permissions.
- Default passwords or tokens.

## 4. Organizing Inputs by Environment

A root module can use the same set of variables while receiving different values from per-environment variable files.

Example structure:

~~~text
infrastructure/
  modules/
    network/
    application/
  environments/
    dev/
      main.tf
      variables.tf
      dev.tfvars
    staging/
      main.tf
      variables.tf
      staging.tfvars
    prod/
      main.tf
      variables.tf
      prod.tfvars
~~~

Example `dev.tfvars`:

~~~hcl
project_name   = "payments"
environment    = "dev"
vpc_cidr       = "10.30.0.0/16"
instance_type  = "t3.small"
instance_count = 1
~~~

`prod.tfvars` can supply production-grade CIDRs and sizing. Shared module code does not care which file values come from; the root module receives variables and passes them down to child modules.

Run plan with the corresponding variable file:

~~~bash
terraform plan -var-file="dev.tfvars"
~~~

Never commit plaintext secrets into `tfvars`. Variable files can live in the repository if they contain only non-sensitive settings and undergo review. Secrets should come from a secret manager or CI credential injection, while protecting state and logs because sensitive values can appear in state.

### 4.1. Separating Shared Code from Environment Data

Shared code describes how resources are built and related. Variable files describe values that differ across environments. If you find yourself copying entire resource blocks per environment, the boundary between logic and configuration data is still unclear.

You can use a dedicated root module per environment or a single root module accepting different variable files. The choice must account for state, deployment permissions, lifecycle, and isolation requirements between environments.

### 4.2. Separating State by Environment

Sharing modules does not mean sharing state. Each environment needs its own state and access controls. Use distinct backend keys or an organizational backend/workspace convention.

Do not rely on swapping `tfvars` to turn dev state into prod state. State must map accurately to its own resource set and environment scope.

## 5. Using Locals for Derived Values

Locals assign names to expressions or values computed from inputs, data sources, or other internal module values. Locals are not public inputs and do not create separate resources.

Example:

~~~hcl
locals {
  name_prefix = format("%s-%s", var.project_name, var.environment)

  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}
~~~

Resources can reuse them:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
  tags       = merge(local.common_tags, {
    Name = format("%s-network", local.name_prefix)
  })
}
~~~

### 5.1. When to Use Variables vs. Locals

| Question | Use variable when | Use local when |
| --- | --- | --- |
| Where does the value come from? | Caller, tfvars, environment, or pipeline provides it | Module computes it from other values |
| Is it part of the public interface? | Yes | No |
| Does the caller need to change it directly? | Yes | Usually no |
| Examples | CIDR, instance type, environment | Standardized names, common tags, combined expressions |

Do not create a variable solely to pass an internal expression the caller does not control. Conversely, do not make an important environment-specific setting a local if callers need to choose it.

### 5.2. Avoid Locals Depending on Continuously Changing Values

Locals only name expressions; they do not make values stable. If a local calls `timestamp` or generates a random value on each evaluation, resources using it will still produce recurring diffs.

Values needing stability should be passed from a source with an explicit lifecycle or persisted appropriately. Test the subsequent plan run to verify configuration converges.

## 6. Designing Meaningful Outputs

Outputs publish results a module wants callers to use. For example, a network module can expose VPC ID, subnet IDs, and route table IDs; an application module can expose an endpoint or service name.

Example:

~~~hcl
output "vpc_id" {
  description = "ID of the VPC created or managed by the module"
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "List of IDs of the private subnets"
  value       = [for subnet in aws_subnet.private : subnet.id]
}
~~~

Callers access outputs via the module address:

~~~hcl
module "network" {
  source = "../../modules/network"
}

module "application" {
  source = "../../modules/application"

  subnet_ids = module.network.private_subnet_ids
}
~~~

Passing the `network` module's output into the `application` module's input creates an explicit dependency. Terraform constructs the dependency graph from that reference.

### 6.1. Outputs Are the Module's Contract

Outputs should:

- Have names conveying meaning and units.
- Include a description explaining the value.
- Publish only information callers genuinely need.
- Maintain stable data types.
- Avoid depending on unnecessary internal details.
- Never expose secrets without clear justification and safeguards.

If a module changes its internal implementation while keeping its output contract intact, callers may not need any edits. That is a key benefit of component encapsulation.

### 6.2. Sensitive Outputs

Terraform supports marking outputs as sensitive:

~~~hcl
output "service_password" {
  value     = random_password.service.result
  sensitive = true
}
~~~

`sensitive` instructs Terraform to mask the value in certain display outputs, though it is not encryption and does not remove data from state. Anyone with state read access can still view the value. Publish secrets only when callers genuinely require them, and secure backends, artifacts, logs, and access permissions accordingly.

### 6.3. Avoid Exporting Entire Resource Objects Unnecessarily

Exporting whole objects can couple callers to numerous internal attributes. When a provider schema or resource implementation changes, callers can break even if they only needed a single ID.

Prefer small, stable outputs like subnet IDs, endpoints, or ARNs. Only export complex structures when callers truly need them and the schema is maintained as a formal interface.

## 7. Packaging Reusable Components as Modules

In Terraform, every configuration directory is a module. The directory where Terraform commands run is the root module; modules invoked from root are child modules.

A reusable module typically groups resources sharing one responsibility and provides clean inputs/outputs.

For example, a network module might manage:

- Virtual network.
- Subnets.
- Route tables.
- Associations and related networking pieces.

An application module might manage:

- Application-specific security groups.
- Compute instances or workloads.
- Dedicated load balancers or target groups.
- Related tags and application configuration.

Do not bundle unrelated resources into one module solely because they are created during the same apply.

### 7.1. Module Directory Structure

~~~text
modules/
  network/
    main.tf
    variables.tf
    outputs.tf
    versions.tf
  application/
    main.tf
    variables.tf
    outputs.tf
    versions.tf
~~~

Filenames do not dictate how Terraform behaves; Terraform loads all `.tf` files in a directory as a single module. Separating `main`, `variables`, `outputs`, and `versions` helps readers locate corresponding declarations.

### 7.2. Child Module Interface

A child module receives inputs from its caller:

~~~hcl
variable "name" {
  description = "Network name"
  type        = string
}

variable "cidr_block" {
  description = "Address block of the network"
  type        = string
}
~~~

Internal resources consume the variables:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = var.cidr_block

  tags = {
    Name = var.name
  }
}
~~~

Outputs publish the ID:

~~~hcl
output "vpc_id" {
  description = "ID of the network"
  value       = aws_vpc.main.id
}
~~~

The root module invokes the child module:

~~~hcl
module "network" {
  source     = "../../modules/network"
  name       = format("%s-%s", var.project_name, var.environment)
  cidr_block = var.vpc_cidr
}
~~~

The root module only needs to know the `network` module's interface. It does not need direct access to `aws_vpc.main` inside the child module.

### 7.3. Modules Should Encapsulate One Clear Responsibility

Module boundaries can be based on:

- Relatively cohesive resource lifecycles.
- An infrastructure capability explainable independently.
- A group of resources typically created and modified together.
- An input/output interface small enough for callers to grasp.
- Clear operational ownership and accountability.

Do not create a module for every single resource. Tiny modules multiply files, variables, and outputs; huge modules recreate monolith problems. Pick boundaries based on how your team deploys and operates systems.

## 8. Connecting Modules via Inputs and Outputs

Modules should exchange data through outputs/inputs rather than hardcoding IDs or looking up resources managed by another module.

Root module example:

~~~hcl
module "network" {
  source = "../../modules/network"

  name       = format("%s-%s", var.project_name, var.environment)
  cidr_block = var.vpc_cidr
}

module "application" {
  source = "../../modules/application"

  name          = format("%s-%s-api", var.project_name, var.environment)
  subnet_ids    = module.network.private_subnet_ids
  vpc_id        = module.network.vpc_id
}
~~~

Referencing `module.network.private_subnet_ids` establishes an implicit dependency. Terraform knows the `application` module needs results from the `network` module before completing dependent operations.

### 8.1. Prefer Dependencies Expressed Through Data

If module B needs a subnet ID created by module A, pass A's output into B's input. This is a meaningful relationship and ensures the dependency graph reflects real data flow.

Only use `depends_on` when an actual dependency exists that cannot be represented via data references—such as a behavioral relationship or side effect with no matching output. Avoid using `depends_on` broadly as a substitute for clean input/output design.

### 8.2. Do Not Hardcode IDs Across Modules

Do not write subnet IDs or security group IDs directly inside the application module if those values are produced by the network module. Hardcoding makes modules non-reusable across environments and risks pointing to the wrong account or region.

Pass IDs via outputs/inputs, or use data sources when a resource is owned by another system and only needs referencing.

### 8.3. Distinguish Resource Outputs from Data Sources

If the current module owns the resource lifecycle, a resource output is the right interface. If the resource is owned by another team or state, a data source or an output shared via a controlled interface may fit better.

Never pull a shared resource into multiple states merely to obtain its ID. That can cause management ownership conflicts.

## 9. Passing Providers into Modules Properly

Provider configuration usually belongs in the root module, where credentials, regions, and aliases are defined. Child modules declare the providers they require and can receive provider configurations from callers.

Example child module declaring provider requirements:

~~~hcl
terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
    }
  }
}
~~~

Root module configuring the provider:

~~~hcl
provider "aws" {
  region = var.region
}
~~~

For default providers, child modules usually inherit configuration from root. When provider aliases are needed, root can pass them explicitly:

~~~hcl
provider "aws" {
  alias  = "secondary"
  region = var.secondary_region
}

module "secondary_network" {
  source = "../../modules/network"

  providers = {
    aws = aws.secondary
  }
}
~~~

Never place static credentials inside reusable modules. Provider configurations and identities should be managed at the deployment layer using workload identity or secure environment authentication.

Child modules should declare required provider sources. The root module manages overall version constraints aligned with organizational dependency rules and commits the lock file.

## 10. Organizing Modules for Cross-Environment Reuse

A module can be called multiple times with different inputs:

~~~hcl
module "network_dev" {
  source = "../../modules/network"

  name       = "payments-dev"
  cidr_block = "10.30.0.0/16"
}

module "network_staging" {
  source = "../../modules/network"

  name       = "payments-staging"
  cidr_block = "10.40.0.0/16"
}
~~~

In practice, consider separating root modules and state per environment so permissions, lifecycles, and blast radii stay controlled. The snippet above merely illustrates one module taking multiple input sets.

### 10.1. Local Modules vs. Shared Modules

Local modules use relative source paths, fitting cases where modules live in the same repository and evolve alongside root modules.

~~~hcl
module "network" {
  source = "../../modules/network"
}
~~~

Shared modules can come from a Terraform Registry or Git. For critical environments, pin immutable versions or refs rather than tracking a continuously changing branch.

Git module example:

~~~hcl
module "network" {
  source = "git::https://example.com/platform/iac-modules.git//network?ref=v1.4.0"
}
~~~

Module sources must be reviewed, versioned explicitly, and tested before production use. Provider lock files do not replace pinning and managing module versions.

### 10.2. Avoid Coupling Modules to Caller Repository Layouts

Reusable modules should not assume specific caller variable files, folder layouts, or resource names. Their interface should be restricted to variables, outputs, and provider mappings.

If a module needs a template file, bundle it with the module or pass needed data as inputs. Avoid arbitrary external path references that force the module to run only under one specific repository layout.

## 11. Step-by-Step Migration from Monolith to Modules

Refactoring a configuration managing live infrastructure requires careful attention to Terraform state. Moving a resource block from the root module into a child module changes the resource's address in state.

Before refactoring:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}
~~~

After refactoring, the resource sits inside a child module:

~~~hcl
module "network" {
  source     = "../../modules/network"
  cidr_block = var.vpc_cidr
}
~~~

The address shifts from `aws_vpc.main` to `module.network.aws_vpc.main`. Without declaring this move, Terraform may treat the old address as removed and the new address as needing creation, resulting in a destroy/create plan.

### 11.1. Using `moved` Blocks to Preserve Mappings

In the root module, you can declare:

~~~hcl
moved {
  from = aws_vpc.main
  to   = module.network.aws_vpc.main
}
~~~

A `moved` block informs Terraform that the old and new addresses represent the same managed object. When planning, verify Terraform recognizes a move operation rather than destroy/create.

### 11.2. Using `terraform state mv` When Appropriate

Another approach is moving the address directly in state:

~~~bash
terraform state mv aws_vpc.main module.network.aws_vpc.main
~~~

This is a state-only operation and does not alter remote resources. Verify the right backend/workspace, back up state, and pause any pipelines writing to that state before executing.

### 11.3. Safe Refactoring Workflow

1. Create a change branch and save the current clean plan as a baseline.
2. Identify which resources move into which modules.
3. Design the new modules' inputs, outputs, and dependencies.
4. Move resource blocks into child modules.
5. Add `moved` blocks or execute `state mv` per procedure.
6. Run `fmt`, `validate`, and `plan`.
7. Verify the plan contains only moves or anticipated edits.
8. Stop if the plan proposes unintended destroy/create actions.
9. Review and apply per standard workflow.
10. Run a follow-up plan to confirm state stability.

Never remove old resources from configuration and apply before establishing new address mappings. Code refactoring must not inadvertently change resource lifecycles.

## 12. Complete Example: Splitting Network and Application into Two Modules

Suppose an initial configuration manages a VPC, private subnets, and a group of API instances. The team wants to reuse the network module across dev and staging, while the application module consumes subnet IDs from the network module.

### 12.1. Directory Structure

~~~text
infrastructure/
  modules/
    network/
      main.tf
      variables.tf
      outputs.tf
    application/
      main.tf
      variables.tf
      outputs.tf
  environments/
    dev/
      main.tf
      variables.tf
      dev.tfvars
    staging/
      main.tf
      variables.tf
      staging.tfvars
~~~

### 12.2. Network Module

`variables.tf`:

~~~hcl
variable "name" {
  description = "Network name"
  type        = string
}

variable "cidr_block" {
  description = "VPC CIDR block"
  type        = string
}

variable "private_subnets" {
  description = "CIDRs keyed by subnet name"
  type        = map(string)
}
~~~

`main.tf`:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = var.cidr_block

  tags = {
    Name = var.name
  }
}

resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id     = aws_vpc.main.id
  cidr_block = each.value

  tags = {
    Name = format("%s-%s", var.name, each.key)
  }
}
~~~

`outputs.tf`:

~~~hcl
output "vpc_id" {
  description = "VPC ID"
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "Private subnet IDs keyed by name"
  value       = { for key, subnet in aws_subnet.private : key => subnet.id }
}
~~~

### 12.3. Application Module

`variables.tf`:

~~~hcl
variable "name" {
  description = "Application name"
  type        = string
}

variable "subnet_ids" {
  description = "Subnets used to deploy the application"
  type        = map(string)
}

variable "instance_type" {
  description = "Instance type"
  type        = string
}

variable "ami_id" {
  description = "Approved image ID"
  type        = string
}
~~~

`main.tf` creates compute resources in the passed subnets. Abbreviated example:

~~~hcl
resource "aws_instance" "api" {
  for_each      = var.subnet_ids
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = each.value

  tags = {
    Name = format("%s-%s", var.name, each.key)
  }
}
~~~

`outputs.tf`:

~~~hcl
output "instance_ids" {
  description = "Application instance IDs"
  value       = { for key, instance in aws_instance.api : key => instance.id }
}
~~~

### 12.4. Root Module Connecting Both Modules

~~~hcl
module "network" {
  source = "../../modules/network"

  name            = format("%s-%s", var.project_name, var.environment)
  cidr_block      = var.vpc_cidr
  private_subnets = var.private_subnets
}

module "application" {
  source = "../../modules/application"

  name          = format("%s-%s-api", var.project_name, var.environment)
  subnet_ids    = module.network.private_subnet_ids
  instance_type = var.instance_type
  ami_id        = var.ami_id
}
~~~

The root module wires components together and passes inputs. The network module owns networking and publishes subnet IDs. The application module uses those IDs without looking them up or hardcoding them.

### 12.5. Environment Inputs

`dev.tfvars`:

~~~hcl
project_name = "payments"
environment  = "dev"
vpc_cidr     = "10.30.0.0/16"

private_subnets = {
  app_a = "10.30.10.0/24"
  app_b = "10.30.11.0/24"
}

instance_type = "t3.small"
ami_id        = "ami-0123456789abcdef0"
~~~

Staging can pass a different CIDR, instance type, and image using the exact same module source. State and deployment permissions across environments must remain separated per policy.

## 13. Designing Long-Lived Maintainable Module Interfaces

A module is a contract between its internals and its callers. Changing inputs/outputs can impact every consumer using the module.

### 13.1. Keep Inputs Minimal and Meaningful

Include only values callers genuinely need to control. Do not expose every attribute of every resource if it forces callers to understand implementation internals.

For example, an application module may accept subnet IDs, instance type, and image ID. Internal details like security group naming, policy construction, or standard tagging can be handled internally if external customization is unnecessary.

### 13.2. Keep Outputs Stable

Outputs should represent meaningful results like network IDs, subnet IDs, or endpoints. If a caller only needs an ID, do not force it to depend on an entire internal resource structure.

Treat renaming or changing an output's type as a breaking interface change. You can maintain old outputs through a deprecation period if multiple callers rely on them.

### 13.3. Protect Interfaces with Types and Validation

Object, map, or list variable types clarify input structures. Validation catches invalid data before resource creation.

For complex configurations, document required properties, defaults, allowed ranges, and field meanings clearly. Callers should not have to read the entire implementation to know how to call the module.

### 13.4. Avoid Excessive Boolean Flags

A module with many variables like `enable_a`, `enable_b`, `enable_c`, `use_mode_x` becomes confusing when combinations are invalid. If options produce different architectures, consider splitting into separate modules or using a single `mode` variable with clear validation.

Avoid creating one massive module attempting to support every deployment style. Modules should have one primary purpose and sensible options within that scope.

## 14. Testing After Extracting Modules

Refactoring should be verified across syntax, interfaces, plans, and state.

### 14.1. Static Checks

~~~bash
terraform fmt -check -recursive
terraform init -lockfile=readonly
terraform validate
~~~

These steps detect formatting, dependency, and structural configuration errors. They do not replace API, permission, quota, or plan checks.

### 14.2. Plan Inspection

~~~bash
terraform plan -var-file="dev.tfvars" -out=dev.tfplan
terraform show -no-color dev.tfplan
~~~

Review:

- Do resources preserve their addresses or have valid `moved` mappings?
- Are there any unexpected destroy/create operations?
- Are inputs passed accurately between root and child modules?
- Do outputs have expected types and values?
- Does the dependency graph reflect actual relationships?
- Are the environment and backend correct?

### 14.3. Subsequent Run Verification

After an approved apply in a test environment, run plan again with identical inputs. A stable configuration should propose no unexpected changes.

If diffs persist, investigate dynamic values, provider normalization, data ordering, or external actors before adding `ignore_changes`.

### 14.4. Reusability Testing

Invoke the same module with two different input sets in a test environment to confirm:

- The module does not depend on names or paths hardcoded to one environment.
- Resource addresses have stable keys.
- Outputs accurately reflect created resources.
- No sensitive values are leaked externally.
- Input changes take effect within the expected scope.

## 15. Common Refactoring Mistakes

- Exposing every value as a variable even when callers do not need control.
- Using locals for environment values that should be passed externally.
- Hardcoding IDs or regions inside a module.
- Exporting too many internal attributes, coupling callers to implementation.
- Creating overly tiny modules or giant modules with too many responsibilities.
- Using `depends_on` to replace input/output references.
- Placing static credentials inside modules.
- Sharing one state across multiple environments just because a module is shared.
- Sourcing modules from a moving Git branch in production.
- Moving resources into child modules without migrating state addresses.
- Applying after refactoring when the plan still proposes unexpected destroy/create.
- Treating `sensitive` as if it encrypts secrets in state.
- Failing to test a module with multiple valid input sets.

## 16. Workflow for Refactoring Initial Configurations

A practical workflow can follow these steps:

1. **Read current configuration:** list resources, hardcoded values, and dependencies.
2. **Group by responsibility:** identify network, security, compute, storage, or application components.
3. **Identify environment-specific values:** extract into input variables.
4. **Identify derived values:** consolidate repeated expressions into locals.
5. **Design outputs:** publish IDs and results needed by other components.
6. **Choose module boundaries:** package resources sharing lifecycles and responsibilities.
7. **Create child modules:** write variables, resources, and outputs with minimal interfaces.
8. **Connect from root:** pass inputs and reference outputs to establish dependencies.
9. **Separate variable files:** supply distinct value sets per environment.
10. **Preserve state:** add `moved` blocks or run `state mv` when resource addresses change.
11. **Check:** `fmt`, `init`, `validate`, `plan`, and review state migrations.
12. **Apply controlledly:** test in a suitable environment, verify resources, and run the next plan.

~~~mermaid
flowchart TD
    A["Initial IaC configuration"] --> B["Inventory resources and dependencies"]
    B --> C["Extract input variables"]
    C --> D["Create locals for derived values"]
    D --> E["Design outputs"]
    E --> F["Group resources into modules"]
    F --> G["Root module passes inputs and connects outputs"]
    G --> H["Move state addresses if needed"]
    H --> I["Validate and review plan"]
    I --> J{"Plan matches goal?"}
    J -->|No| K["Adjust module or state mapping"]
    K --> I
    J -->|Yes| L["Apply per workflow"]
    L --> M["Verify subsequent plan"]
~~~

## 17. Post-Refactor Structure Checklist

- Are environment-dependent values extracted into inputs?
- Do variables have proper types, descriptions, and validations?
- Are defaults sensible and incapable of leaking or picking the wrong environment?
- Are derived values placed in locals for readability?
- Do outputs have stable names, types, and meanings?
- Are secrets protected across inputs, outputs, state, and logs?
- Does each module have one clear responsibility and a compact interface?
- Does the root module coordinate wiring modules together?
- Are dependencies expressed via outputs/inputs rather than hardcoding?
- Are providers and aliases passed into modules cleanly?
- Are module sources and provider versions managed?
- Are state addresses preserved when moving resources into modules?
- Does the plan avoid unintended destroy/create actions?
- Have modules been tested with multiple input sets?
- Do environments have properly isolated state and access controls?
- Is the subsequent plan stable after apply?

## Conclusion

Extracting inputs, outputs, and reusable components makes IaC configuration easier to read, test, and adapt across environments. Variables receive values from callers, locals name internal expressions, outputs publish shared results, and modules package resources with shared responsibilities. The root module wires components via inputs and outputs so the dependency graph mirrors real relationships.

When refactoring configurations managing live infrastructure, watch resource addresses in state. Moving resources into child modules alters addresses, requiring `moved` blocks or proper `state mv` procedures and careful plan review before applying. A solid reusable module features a small interface, clear data types, properly passed providers, transparent dependencies, and stable outputs. After refactoring, test multiple input sets and confirm the subsequent plan shows no unexpected changes to ensure configuration convergence.
