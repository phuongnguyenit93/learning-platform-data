# Organizing examples, modules, tests, and Usage Documentation

A maintainable Terraform project must make it clear to readers where the main configuration lives, how logic is reused, how examples are run, how changes are tested, and where documentation is located. Clear directory structure helps operators review plans with the right scope, helps teams use modules consistently, and helps CI verify key components before deployment.

In a Terraform module, the `examples/`, `modules/`, `tests/`, and `docs/` directories typically serve distinct roles. Terraform does not automatically merge every subdirectory into a single configuration. Each directory containing `.tf` files can be a separate module; to use a module in another directory, the configuration must call it via a `module` block with an appropriate `source`.

## 1. Goals and organizational principles

This lesson focuses on organizing a reusable Terraform module. Upon completion, learners will be able to:

- Distinguish between root modules, child modules, standalone examples, and test suites.
- Choose sensible locations for configuration files, variables, outputs, examples, tests, and documentation.
- Create a minimal example so users can try out the module without copying internal configurations.
- Extract child modules when functional boundaries and reuse needs are clear.
- Write appropriate tests for the module and integrate verification steps into CI.
- Keep usage documentation, version requirements, and upgrade guides aligned with the code.

Several principles should be applied consistently:

1. **Each configuration directory has a single clear purpose.** The module's root directory contains the module's own configuration; examples and deployment environments have their own root modules.
2. **Keep the structure right-sized.** Start with one root module and split out child modules only when justified by reuse, responsibility boundaries, or testability.
3. **Declare a public interface.** Input variables and outputs form the contract between the module and callers; names, types, validation, and descriptions must be clear.
4. **Keep environment configuration in the environment's root module.** Provider configuration and backends belong to the deployment configuration calling the module; reusable modules should receive providers from callers.
5. **Document usage and verification steps.** Users must know how to run examples, tests, and the review process before applying.

## 2. Understanding modules and directories accurately

### 2.1. Root module and child module

Terraform treats the current working directory as the root module. All `.tf` and `.tf.json` files directly in that directory are read as a single configuration. Filenames like `main.tf`, `variables.tf`, or `outputs.tf` are conventions to help humans find content; Terraform assigns no special meaning to these names and does not use filename order to decide resource creation order.

A subdirectory does not automatically belong to its parent directory's configuration. When a directory contains Terraform files and is called via `module` with `source`, that directory becomes a child module in the run of the calling root module.

```hcl
module "network" {
  source   = "./modules/network"
  name     = var.name
  vpc_cidr = var.vpc_cidr
}
```

In this example, `./modules/network` is an independent module. Terraform reads the `.tf` files inside that directory when evaluating the `module.network` call. Simply creating the `modules/network` directory without a corresponding call will not make its resources appear in the root module.

### 2.2. Reusable modules and deployment configurations

A reusable module describes a group of resources with a stable input and output interface. A deployment configuration (also called a root configuration or live configuration) decides which modules to call, at which versions, with which variable values, using which providers, and storing state in which backend.

Distinguishing these two types prevents placing environment-specific details inside shared modules. For example, a network module can accept `vpc_cidr` and `environment` via input variables. The `environments/dev` configuration picks the development environment's CIDR, provider region, and backend key dedicated to that environment's state.

Provider configuration is typically declared in the deployment root module. Child modules should declare `required_providers` to state the providers and version constraints they use, while normally receiving provider configurations passed from the root module. Do not place `backend` blocks in child modules; the backend is configured in the root module of the Terraform run.

## 3. Reference directory structure

For a reusable infrastructure module, you can start from the following structure:

```text
terraform-network-module/
  main.tf
  variables.tf
  outputs.tf
  versions.tf
  locals.tf
  README.md
  CHANGELOG.md
  LICENSE
  .gitignore
  examples/
    minimal/
      main.tf
      outputs.tf
    complete/
      main.tf
      variables.tf
      outputs.tf
  modules/
    subnet/
      main.tf
      variables.tf
      outputs.tf
      versions.tf
  tests/
    network.tftest.hcl
  docs/
    architecture.md
    operations.md
  .github/
    workflows/
      validate.yml
```

This is a reference layout, not a mandatory checklist. A small module may only need `main.tf`, `variables.tf`, `outputs.tf`, `versions.tf`, and `README.md`. Add `modules/`, `examples/`, `tests/`, or `docs/` only when they genuinely contain content to manage.

| Component | Role | Who typically uses it? |
|---|---|---|
| `.tf` files at root | Declares resources, variables, local values, outputs, and provider requirements of the module | Module developers and module callers |
| `examples/` | Small, runnable root configurations demonstrating how to call the module | Module users and reviewers |
| `modules/` | Child modules explicitly called by the root module or other modules | Module developers |
| `tests/` | Test scenarios verifying module behavior and conditions | Developers and CI |
| `docs/` | Architecture, operations, design decision, and troubleshooting documentation | Developers and operators |
| `README.md` | Primary guide and entry point for users | All module users |
| `CHANGELOG.md` | History of user-impacting changes | Maintainers and upgraders |
| `.github/workflows/` | Automated checks on pull requests or branch changes | CI and reviewers |

## 4. Organizing files in the root module

Files in the root module should be split by responsibility so readers can find information easily. Terraform still loads all `.tf` files in the same directory as one unified configuration.

| Common file | Recommended contents |
|---|---|
| `main.tf` | Main resources and child module calls |
| `variables.tf` | Input variables, data types, descriptions, default values, and validation |
| `outputs.tf` | Values exposed by the module to callers |
| `versions.tf` | `required_version` and `required_providers` |
| `providers.tf` | Provider configuration if this is a deployment root module; reusable modules usually do not need this file |
| `locals.tf` | Local values for naming, normalization, or internal calculations |
| `data.tf` | Data sources if the team prefers separating data queries |

You do not need to create all of these files upfront. When a module is small, fewer files are fine. When a file grows too long, split it by responsibility or resource group while keeping variables and outputs in easy-to-find locations.

### 4.1. Declaring versions and providers

A module's `versions.tf` should declare the minimum Terraform version and required providers. Version constraints should reflect the features actually used in code and the tested compatibility range.

```hcl
terraform {
  required_version = ">= 1.6.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 7.0"
    }
  }
}
```

The numbers above only illustrate the declaration syntax; projects must choose version ranges suited to their provider and testing matrix. Modules should avoid overly tight constraints unless necessary, while also not claiming support for untested versions.

Provider lock files are normally managed in the root module of the configuration running Terraform to pin selected provider versions. In a module repository, each example or test configuration can be its own root module with its own locking needs. Callers of the module still manage provider choices for their deployment configurations using their own lock files.

### 4.2. Input variables and outputs

Input variables define what a module needs to receive. Declare types, descriptions, and validations for constrained inputs. Outputs should only expose information callers genuinely need, such as network IDs, ARNs, or subnet IDs.

```hcl
variable "name" {
  type        = string
  description = "Identifier name for the created network"

  validation {
    condition     = length(trimspace(var.name)) > 0
    error_message = "name must be a non-empty string."
  }
}

variable "vpc_cidr" {
  type        = string
  description = "IPv4 CIDR block for the network"

  validation {
    condition     = can(cidrnetmask(var.vpc_cidr))
    error_message = "vpc_cidr must be a valid IPv4 CIDR block."
  }
}

output "network_id" {
  description = "ID of the created network"
  value       = aws_vpc.this.id
}
```

The example assumes resource `aws_vpc.this` is declared in the module. If an output contains sensitive data, consider `sensitive = true`; this flag only affects display in certain contexts and does not remove data from state.

## 5. Organizing `examples/`

### 5.1. Each example is an independent root module

The `examples/` directory should contain small configurations showing how users call the module. Each example can have its own provider configuration, input variables, and outputs because it is an independent root module. Users can change into an example directory and run `terraform init`, `terraform validate`, and `terraform plan` following the instructions.

A minimal example should demonstrate the shortest path from inputs to outputs. A complete example can showcase common options such as multiple subnets, tags, logging, or combining the module with data sources.

```text
examples/
  minimal/
    main.tf
    outputs.tf
  complete/
    main.tf
    variables.tf
    outputs.tf
```

### 5.2. Example calling the module from the repository

When developing a module in the same repository, examples can reference the root module using a relative path. From `examples/minimal/`, the path `../..` points to the module directory at the repository root.

```hcl
terraform {
  required_version = ">= 1.6.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 7.0"
    }
  }
}

provider "aws" {
  region = "ap-southeast-1"
}

module "network" {
  source   = "../.."
  name     = "demo-network"
  vpc_cidr = "10.40.0.0/16"
}

output "network_id" {
  value = module.network.network_id
}
```

This example assumes the module at the repository root accepts inputs `name` and `vpc_cidr` and exposes output `network_id`. Provider configuration and credentials belong to the environment running the example. Never write access keys or tokens into files; use profiles, environment variables, or short-lived platform identities.

Once the module is published, you can add examples using a source from the Terraform Registry or Git with a pinned version/revision. During development, local paths help verify unpublished changes. Examples should not depend on local files or secrets that only exist on the author's machine.

### 5.3. Criteria for a good example

- Has a specific purpose and a directory name describing the scenario.
- Runs standalone from the example's directory, with complete provider and variable declarations.
- Uses safe illustrative values without credentials or production data.
- Demonstrates key inputs and useful outputs of the module.
- Includes instructions for `init`, `validate`, `plan`, and cleaning up resources after testing.
- Is tested periodically to prevent examples from breaking as the module or providers evolve.

Do not turn `examples/` into a place to store full duplicates of the module. Examples should only show how to invoke the module; shared infrastructure logic belongs in the main module or explicitly called child modules.

## 6. Organizing `modules/`

### 6.1. When to extract a child module?

Child modules are useful when a group of resources has clear functional boundaries, needs to be reused across multiple parts of a configuration, or has a sufficiently stable interface of its own. For example, a platform module may call `modules/subnet` to create subnets following consistent naming and tagging rules.

Avoid creating a child module just to move a single resource into another directory. Every new module adds interfaces, variables, outputs, provider constraints, and maintenance overhead. If a group of resources is used only once and needs no separate boundary, keeping it in the root module may be easier to read.

### 6.2. Structure and calling a child module

```text
modules/
  subnet/
    main.tf
    variables.tf
    outputs.tf
    versions.tf
```

The root module calls the child module with a relative source:

```hcl
module "private_subnet" {
  source      = "./modules/subnet"
  name        = "private-a"
  cidr_block  = var.private_subnet_cidr
  vpc_id      = aws_vpc.this.id
  environment = var.environment
}
```

The child module declares required inputs and meaningful outputs. Child modules should not implicitly read environment variables or rely on profile names on the operator's machine; needed data should be passed via inputs or providers.

### 6.3. Providers in child modules

A reusable module usually does not declare its own provider configuration. It declares `required_providers` and uses the provider inherited from the root module. When a provider alias is needed, the root module passes the provider explicitly via the `providers` attribute in the module call, and the child module declares the required aliases per Terraform conventions.

```hcl
module "network_secondary_region" {
  source = "./modules/network"

  providers = {
    aws = aws.secondary
  }

  name     = "secondary-network"
  vpc_cidr = var.secondary_vpc_cidr
}
```

This provider-passing approach clarifies which configuration the module uses and allows the root module to control accounts, regions, assume-role settings, or endpoints. The backend remains in the root module of the run; child modules should not manage separate state with `backend` blocks.

## 7. Organizing `tests/`

### 7.1. What should be tested?

Module tests should verify the contract and behaviors users rely on, such as:

- Valid inputs are accepted and invalid inputs are rejected with clear error messages.
- Default values, local values, and outputs produce expected results.
- Resources are configured with required security attributes, tags, and dependency relationships.
- Optional configuration branches behave properly when enabled and disabled.
- Interface changes do not silently break examples or calling modules.

Formatting checks and `terraform validate` catch basic structural errors; they do not replace behavioral testing. Reviewing `terraform plan` evaluates infrastructure changes, while automated tests catch regressions repeatably.

### 7.2. Terraform native tests

Starting with Terraform 1.6, you can use `terraform test` with `.tftest.hcl` or `.tftest.json` files. Placing these files in `tests/` separates test scenarios from module configuration. A test file contains `run` blocks, each executing a scenario using `plan` or `apply` and optionally containing assertions.

The conceptual example below tests validation on the `vpc_cidr` variable; variable addresses and error conditions must match the actual module:

```hcl
run "rejects_invalid_cidr" {
  command = plan

  variables {
    vpc_cidr = "not-a-cidr"
  }

  expect_failures = [
    var.vpc_cidr,
  ]
}
```

For modules depending on external providers, you can use mock providers if supported by your Terraform version and appropriate for the module's design. When tests must call real APIs or create resources, use a sandbox account, restrict permissions, control costs, and define resource cleanup. Tests using `command = apply` can provision real infrastructure and must be treated like a deployment.

### 7.3. Distinguishing module tests and integration tests

Module tests focus on a module's behavior within its defined scope. Integration tests verify multiple modules or services working together in a complete configuration. Integration tests often take longer and may require cloud environments; run them on a pipeline or schedule aligned with cost and risk.

Never allow tests to depend on production state or automatically delete resources outside the test environment. Every test must have well-defined resource scope, identity, and cleanup rules.

## 8. Writing usage documentation

### 8.1. README as the starting point

`README.md` should help someone unfamiliar with the repository understand what the module does and how to use it. Documentation should open concisely and then provide enough detail for safe integration.

A useful README typically includes:

1. **Purpose and scope:** which components the module creates or manages; what is out of scope.
2. **Architecture overview:** diagram or description of main resources and relationships between them.
3. **Requirements:** Terraform version, providers, required permissions, and platform prerequisites.
4. **Quick start:** minimal module call example and initialization/verification commands.
5. **Inputs:** variable names, types, defaults, whether required, descriptions, and validations.
6. **Outputs:** output names, types or meanings, and use cases.
7. **Examples:** links to minimal and complete examples.
8. **Testing:** how to run `terraform fmt`, `validate`, `test`, and integration tests if present.
9. **Operations and security:** IAM requirements, state handling, backups, logging, and data considerations.
10. **Upgrading and compatibility:** potential breaking changes, migration steps, and supported versions.

The README must not contain tokens, passwords, state, plan files, or sensitive resource IDs from real environments. Example values must be mock data or intentionally public data.

### 8.2. Using `docs/` for in-depth documentation

When the README grows too long or content serves a specific audience, move detailed documentation into `docs/`. For example:

- `architecture.md`: component diagrams, data flows, and module boundaries.
- `operations.md`: plan/apply workflows, approvals, rollback, or recovery.
- `troubleshooting.md`: common errors and investigation steps.
- `decisions/`: important design decisions along with rationale and consequences.

The README should still link to these documents. Avoid creating duplicate documentation where one guide gets updated while another becomes stale.

### 8.3. CHANGELOG and upgrade guides

`CHANGELOG.md` records changes by version, especially renamed inputs/outputs, changed defaults, changed resource addresses, provider requirements, or behaviors that can trigger large plan diffs. For breaking changes, state affected versions, migration steps, and before/after configuration examples.

When resource addresses change due to module refactoring, evaluate whether users need `moved` blocks or state migration procedures. Upgrade instructions should be tested alongside examples so users do not have to guess the impact.

## 9. Organizing configurations by environment

A shared module repository and a deployment configuration repository can be organized differently. When a team manages multiple environments, a common layout is:

```text
infrastructure-live/
  environments/
    dev/
      main.tf
      providers.tf
      backend.tf
      terraform.tfvars.example
    staging/
      main.tf
      providers.tf
      backend.tf
      terraform.tfvars.example
    prod/
      main.tf
      providers.tf
      backend.tf
      terraform.tfvars.example
  modules/
    network/
      main.tf
      variables.tf
      outputs.tf
```

Each environment directory is a root module with its own state and backend key. Root modules can call shared modules via local paths, Git revisions, or the Terraform Registry. Separating environments with dedicated accounts, permissions, and backends limits the blast radius when mistakes happen. Do not put secrets in `terraform.tfvars.example`; actual files containing secrets must be managed outside Git.

Workspaces can be suitable when you need multiple instances of the same configuration with the same permission model and backend. However, workspaces do not inherently create a security boundary between development and production. If two environments have different permissions, lifecycles, or risk levels, consider separate root configurations and states.

## 10. Verifying structure in CI

CI should validate module configurations, examples, and tests on every pull request. A basic check sequence might include:

```bash
# Check formatting across the entire repository
terraform fmt -check -recursive

# Validate the root module without initializing a real backend
terraform init -backend=false
terraform validate

# Run native tests in the repository
terraform test

# Validate the minimal example as an independent root module
terraform -chdir=examples/minimal init -backend=false
terraform -chdir=examples/minimal validate
```

With multiple examples, CI should repeat `init` and `validate` for each example directory containing configuration. If an example requires credentials or reads live resources, separate it into an integration test with a controlled environment rather than making standard validation steps depend on production accounts.

In addition to the commands above, teams can add HCL linting, security scanning, and policy as code. Plan results should be reviewed according to the target environment's process. CI should not automatically apply simply because syntax checks passed.

The module development workflow can be visualized as follows:

```mermaid
flowchart TD
  A[Edit root module or child module] --> B[Update examples and tests]
  B --> C[Update README and CHANGELOG]
  C --> D[fmt and validate]
  D --> E[terraform test]
  E --> F[Verify examples and review plan]
  F --> G{Review passed?}
  G -- Not passed --> A
  G -- Passed --> H[Release module version]
  H --> I[Deployment configuration pins new version]
```

## 11. Common organizational mistakes

| Mistake | Why it causes trouble | How to improve |
|---|---|---|
| Putting `.tf` files in a subdirectory and assuming Terraform auto-loads them | Subdirectories are separate modules and do not automatically belong to the root module | Call child modules explicitly using `module` and `source` |
| Creating too many tiny child modules | Increases the number of interfaces and maintenance cost | Split only when there is a functional boundary or clear reuse need |
| Placing provider config in a reusable module | Makes it hard for callers to control accounts and provider aliases | Let the root module configure providers and pass them down to child modules |
| Placing backend in a child module | Backends belong to the root module of a Terraform run | Configure the backend in the deployment root module |
| Using examples to hold primary logic | Multiple copies of configuration easily drift apart | Keep logic in the module; examples should only show how to call it |
| Skipping tests | Input/output changes can break existing consumers | Write tests for the contract and important branches |
| README out of sync with code | Users pass wrong variables or use outdated versions | Review docs alongside code and validate examples in CI |
| Leaving secrets in examples or docs | Leaks credentials and environment data | Use mock values, secret managers, and inspect contents before committing |
| Using workspaces as a security boundary | Permissions and state can still be shared | Separate root configurations, accounts, and backends when isolation is required |

## 12. Practice roadmap

You can build a sample module in the following stages:

| Stage | Tasks | Verification target |
|---|---|---|
| 1. Create root module | Split `main.tf`, `variables.tf`, `outputs.tf`, `versions.tf` | `terraform fmt` and `terraform validate` pass |
| 2. Write minimal example | Create `examples/minimal` calling the module via local source | Others can read it and run plan following the README |
| 3. Add complete example | Demonstrate key options and outputs | Example contains no secrets and matches the module interface |
| 4. Extract child module | Move a resource group with clear boundaries into `modules/` | Root module passes required inputs and receives needed outputs |
| 5. Write tests | Test input validation, outputs, and configuration branches | `terraform test` runs repeatably |
| 6. Finalize docs | Write README, changelog, and operations guide | Newcomers can use it without asking the author |
| 7. Integrate CI | Run fmt, init, validate, test, and verify examples | Pull requests show clear check results |

Once complete, try changing an input or output that affects callers. Update tests, examples, README, and changelog; then review the diff to confirm the structure remains easy to understand and causes no unexpected infrastructure changes.

## 13. Terraform repository review checklist

Before considering a module ready for others to use, check:

- [ ] Root module has an easy-to-navigate file layout and clearly declares `required_version` and `required_providers`.
- [ ] Input variables have appropriate types, descriptions, and validations; outputs expose only needed data.
- [ ] Child modules have sensible boundaries and are called with explicit `source` paths.
- [ ] Provider configurations and backends reside in the appropriate root module.
- [ ] Each example is an independent root module, contains no secrets, and includes usage instructions.
- [ ] Tests verify critical contracts and do not accidentally affect real environments.
- [ ] README covers purpose, requirements, inputs, outputs, examples, tests, and operational notes.
- [ ] CHANGELOG and upgrade guides reflect user-impacting changes.
- [ ] CI checks formatting, validation, tests, and required examples.
- [ ] State, plan files, `.terraform/` directory, and variable files containing secrets are not committed.

## 14. Self-assessment questions

1. Why does Terraform not automatically load `.tf` files inside a subdirectory of the root module?
2. How do `examples/` and `modules/` differ in purpose and how they are invoked?
3. Why are provider configuration and backend usually placed in the deployment root module?
4. When should a group of resources be extracted into a child module?
5. What kinds of behavior can a native test in `tests/` verify? Why do tests using `apply` need a dedicated environment?
6. What information should a README include so newcomers can use the module safely?
7. When changing an input or output, which parts of the repository should be reviewed together?

Learners are ready for the next step when they can explain the role of each directory, create a standalone runnable example, write a test for the module interface, and identify where usage documentation and verification steps belong.
