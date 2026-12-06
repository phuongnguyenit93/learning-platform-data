# Initializing the Working Directory and Downloading Dependencies with terraform init

## Objectives

Before Terraform can plan or manage infrastructure, the configuration directory must be prepared. Terraform must know which providers the root module uses, which child modules need to be downloaded, and which backend will store the state. The `terraform init` command performs this initialization step so the working directory is ready for subsequent commands.

This lesson belongs to the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM` module. The module guides hands-on infrastructure management with Terraform and HCL, from providers, resources, and modules to the `plan`/`apply` workflow and the dependency graph; it also helps you protect state, use backends and locking, detect drift, test changes, and integrate CI/CD for controlled infrastructure deployment. Within that workflow, `terraform init` is the repeatable dependency and backend preparation step that keeps team members and pipelines working on the same configuration.

After completing this lesson, you will be able to:

- Identify the root module and the Terraform components that require initialization.
- Explain the roles of providers, child modules, backends, and the lock file.
- Run `terraform init` and recognize the files and directories it creates.
- Understand when re-initialization is needed after changing providers, modules, or the backend.
- Distinguish between `-upgrade`, `-reconfigure`, `-migrate-state`, and `-backend=false`.
- Properly manage `.terraform.lock.hcl` and the `.terraform/` directory in Git.
- Troubleshoot common errors when downloading providers, modules, or connecting to a backend.

## What Does `terraform init` Do?

`terraform init` initializes a Terraform working directory. This command prepares the components required by the root module before running `validate`, `plan`, or `apply`:

1. Reads the Terraform configuration in the current directory and determines provider requirements.
2. Installs provider plugins matching the declared sources and version constraints.
3. Downloads or updates child modules referenced in the configuration.
4. Initializes the backend so Terraform knows where to read and write state.
5. Creates or updates the provider lock file to record version selections and checksums.

Overview diagram:

~~~mermaid
flowchart TD
    A[Root module directory] --> B[Read Terraform configuration]
    B --> C[Determine provider requirements]
    B --> D[Find module sources]
    B --> E[Read backend configuration]
    C --> F[Download providers and update lock file]
    D --> G[Download child modules]
    E --> H[Initialize backend]
    F --> I[Directory ready]
    G --> I
    H --> I
~~~

`terraform init` does not create or update infrastructure resources. It only prepares the working environment and dependencies. Resource changes are reviewed with `terraform plan` and applied with `terraform apply` after review.

## Preparing the Root Module

Terraform treats the current directory containing `.tf` files as the root module for the run. All `.tf` files in the same directory are merged into a single logical configuration; filenames such as `main.tf`, `variables.tf`, or `outputs.tf` are only organizational conventions.

Example initial structure:

~~~text
terraform-project/
├── main.tf
├── variables.tf
├── outputs.tf
└── modules/
    └── network/
        ├── main.tf
        ├── variables.tf
        └── outputs.tf
~~~

In `main.tf`, declare the Terraform version and required providers:

~~~hcl
terraform {
  required_version = ">= 1.10.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = "ap-southeast-1"
}

module "network" {
  source = "./modules/network"
}
~~~

Component explanation:

- `required_version` restricts the Terraform CLI versions supported by the configuration. This is a CLI version constraint, not a provider version constraint.
- `required_providers` declares the providers to install. `source` specifies the provider address, and `version` restricts the acceptable versions.
- The `provider` block configures how the provider connects to the target platform, here an AWS region.
- The `module` block calls a child module from the relative path `./modules/network`.

Terraform reads provider requirements from both the root module and child modules to determine which plugins are needed. Modules can declare their own provider requirements; the root module is typically responsible for configuring providers and passing provider configurations to child modules when needed.

## Checking the Terraform CLI Before Running init

Open a terminal in the project directory and check the CLI:

~~~shell
terraform version
~~~

The command displays the installed Terraform version. If the terminal does not recognize the command, check the installation and the `PATH` environment variable, then open a new terminal.

If the configuration includes `required_version`, the current CLI version must satisfy that constraint. The example in this lesson requires Terraform `>= 1.10.0`, matching the S3 backend example that uses native state locking via `use_lockfile`. In CI/CD, pin the Terraform CLI version using an organization-approved image or version manager so runs behave consistently.

Change into the root module directory:

~~~shell
cd terraform-project
~~~

Run `terraform init` from the correct root directory. If you run it in a subdirectory that is not a standalone module, Terraform may not find the intended configuration or may initialize a different module.

## Running terraform init for the First Time

In the root module, run:

~~~shell
terraform init
~~~

If the configuration uses a local child module and a provider from the Terraform Registry, Terraform downloads the corresponding module and provider. When successful, the terminal typically displays an initialization complete message and suggests running `terraform plan`.

In the project directory, you will see artifacts such as:

| Path | Contents | Common Management Practice |
|---|---|---|
| `.terraform/` | Provider plugins, downloaded modules, and internal working data | Keep local; typically added to `.gitignore` |
| `.terraform.lock.hcl` | Selected provider versions and checksums to verify installed packages | Commit to Git so the team uses consistent provider selections |
| `terraform.tfstate` | Local state if using the default backend | Do not commit; must be protected as it may contain sensitive data |

Not every project creates `terraform.tfstate` immediately after init. With a remote backend, state is stored in the backend; for a directory where resources have not yet been applied, local state may not appear yet.

## How Are Providers Downloaded and Version-Locked?

A provider is a plugin that allows Terraform to communicate with a platform or API. For example, `hashicorp/aws` provides resources and data sources to manage and read AWS information. `required_providers` specifies the required providers and the allowed version ranges.

During init, Terraform finds a version that satisfies the constraints. If no lock file exists yet, Terraform selects a matching version and records the selection along with its checksums in `.terraform.lock.hcl`. Subsequent runs of init use the locked version as long as it still satisfies the constraints.

An example lock file may contain a block similar to:

~~~hcl
provider "registry.terraform.io/hashicorp/aws" {
  version     = "5.x.y"
  constraints = "~> 5.0"
  hashes = [
    "h1:...",
    "zh:...",
  ]
}
~~~

This is an illustrative example of the structure; actual contents are generated by Terraform and contain specific versions and checksums. Do not edit the lock file manually.

Commit `.terraform.lock.hcl` alongside your configuration so other team members' machines and pipelines install the same provider versions. The lock file ensures reproducibility of provider selection; it does not lock the Terraform CLI version and does not replace module version constraints.

When deploying across multiple operating systems or architectures, the lock file can contain checksums for multiple platforms. Checksums for required platforms can be added using the `terraform providers lock` command following your team's standard workflow. Only do this when necessary and review lock file changes as dependency updates.

## Downloading Child Modules

Modules let you package resources, variables, and outputs for reuse. The root module can call modules from a local path, the Terraform Registry, or a Git source.

Example using a local module:

~~~hcl
module "network" {
  source = "./modules/network"
}
~~~

Example declaring a module from the Terraform Registry:

~~~hcl
module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "~> 5.0"
}
~~~

Example declaring a module from Git with a specific tag:

~~~hcl
module "network" {
  source = "git::https://example.com/platform/terraform-network.git?ref=v1.2.0"
}
~~~

The Git URL above is an illustrative address. In real projects, use an approved repository and select an appropriate tag or commit. For Registry modules, `version` specifies the module version range; for Git modules, `ref` specifies the branch, tag, or commit to fetch.

Terraform downloads modules into the `.terraform/modules` working directory. When a source or version constraint changes, re-run `terraform init` so Terraform fetches the updated module configuration. For Git sources, pinning a tag or commit prevents a changing branch from pulling different content between runs.

The provider lock file and module source versioning are two distinct mechanisms. `.terraform.lock.hcl` locks provider selections; Registry module versions are declared in the module block, while Git modules require an appropriate `ref` to pinpoint the source version.

## Initializing the Backend

The backend determines where Terraform stores state and how Terraform accesses that state. If no backend is declared, Terraform uses the local backend and stores state in the working directory. For shared team workflows, a remote backend can provide centralized storage, access control, and locking depending on the backend.

Example S3 backend declaration:

~~~hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "network/prod/terraform.tfstate"
    region       = "ap-southeast-1"
    use_lockfile = true
    encrypt      = true
  }
}
~~~

This is an example configuration; the bucket must already exist and the runner needs appropriate permissions. The `use_lockfile` attribute enables native S3 state locking, supported starting in Terraform 1.10.0; the IAM policy must allow operations on the lock file object as required by the backend. Do not put access keys or secrets in the backend block. Use roles, environment variables, or the platform's authentication mechanism.

When running `terraform init`, Terraform initializes the declared backend and stores backend configuration metadata locally in `.terraform/`. With a remote backend, subsequent commands read and write state through that backend. Backend access permissions are often more sensitive than read access to HCL configuration, because state can contain sensitive information.

Values in the backend block must be static configuration; do not reference `var.*`, `local.*`, or resource outputs because the backend is initialized before Terraform evaluates the resource graph. If you need to vary a few backend values per environment, you can pass a backend configuration file using `-backend-config`:

~~~shell
terraform init -backend-config="backend-prod.hcl"
~~~

Backend configuration files should not contain long-lived credentials. Control read permissions, do not commit secrets, and protect backend identifiers to avoid accidentally initializing state for another environment.

## When Do You Need to Re-run terraform init?

`terraform init` is designed to be run repeatedly. Re-run it when:

- Starting work on a fresh checkout or an uninitialized working directory.
- Adding, removing, or changing provider requirements in `required_providers`.
- Changing the source or version of a child module.
- Adding a backend or changing the backend configuration.
- Switching to a working directory or configuration that requires downloading new dependencies.
- CI/CD creates a clean working environment before each plan/apply run.

If dependencies have not changed, re-running `terraform init` typically preserves locked selections and confirms the working directory is ready. This is why pipelines can run init at the start of every job.

## Important Options

### `-upgrade`

~~~shell
terraform init -upgrade
~~~

This option tells Terraform to consider newer versions of providers and modules within the allowed constraints, rather than keeping the previously locked selections. For providers, the lock file may be updated. Use this when intentionally upgrading dependencies, then review the `.terraform.lock.hcl` diff, inspect module changes, and run validate/plan before deploying.

Do not add `-upgrade` unconditionally to every pipeline if your goal is reproducible builds with the same dependencies. Upgrades should be intentional and reviewed changes.

### `-reconfigure`

~~~shell
terraform init -reconfigure
~~~

Use this when you want to reconfigure the backend according to the current configuration without asking Terraform to migrate state from the old backend. Terraform ignores the old backend metadata in the working directory and re-initializes with the new configuration. This option does not automatically copy old state to the new backend.

Only use this once you have verified the target backend and understand where the state will come from. If the new backend needs to receive the existing state, look into the migration option instead of using `-reconfigure`.

### `-migrate-state`

~~~shell
terraform init -migrate-state
~~~

Use this when changing the backend and you want Terraform to attempt to migrate the existing state to the new backend. Terraform may prompt for confirmation and perform the state copy. This operation affects where state is stored; back up your state, verify access permissions, check both source and target backends, and follow your team's change procedure.

Do not run a migration just to experiment on production state. After migrating, verify that the new state contains the expected resources and that the old backend is no longer used by any pipeline.

### `-backend=false`

~~~shell
terraform init -backend=false
~~~

This option skips the backend initialization step. It can be useful when you need to download providers/modules or validate configuration in an environment that cannot access the backend. This command does not configure shared state storage and does not prove that the backend configuration works.

## Initialization Workflow in a New Project

A basic workflow from the root module directory:

~~~shell
terraform version
terraform init
terraform fmt -recursive
terraform validate
terraform plan
~~~

Role of each command:

| Command | Purpose |
|---|---|
| `terraform version` | Check the current CLI version |
| `terraform init` | Install providers/modules and initialize the backend |
| `terraform fmt -recursive` | Format Terraform files in the directory and child modules |
| `terraform validate` | Check internal validity of the configuration after init |
| `terraform plan` | Read state and display planned infrastructure changes |

Read the plan carefully before applying. `init`, `fmt`, and `validate` do not create resources; `plan` only previews expected changes. Actual infrastructure changes occur during the `terraform apply` step.

## Using terraform init in CI/CD

Pipelines usually run in a clean environment, so dependencies must be initialized before validate and plan. A shell example:

~~~shell
terraform init -input=false
terraform validate
terraform plan -input=false -out=tfplan
~~~

`-input=false` prevents Terraform from waiting for interactive input. If the backend or a module requires input that the pipeline has not supplied, the command fails instead of hanging for user input. The pipeline must provide credentials and backend configuration before the init step.

To keep dependencies reproducible, commit `.terraform.lock.hcl`, pin the Terraform CLI version in the execution environment, set version constraints for providers and modules, and avoid `-upgrade` unless the pipeline is running an intentional upgrade job. The `tfplan` artifact can contain sensitive data; store and pass it between jobs with appropriate access controls and retention limits.

## Protecting Files After init

A basic `.gitignore` might include:

~~~gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
crash.log
crash.*.log
~~~

Do not ignore `.terraform.lock.hcl`; commit this file so the team uses consistent provider selections. State and plan files can contain sensitive data, so do not commit them to the repository or make artifacts public. With a remote backend, restrict access and enable encryption, auditing, and locking as supported by the backend.

If a state or plan file has already been tracked by Git, adding it to `.gitignore` does not automatically remove it from the repository. Clean up tracking and history according to your team's security procedures; if any secret was exposed, revoke or rotate the affected credentials.

## Common Errors During init

| Symptom | Common Cause | Resolution |
|---|---|---|
| `terraform` is not recognized | CLI is not installed or not in `PATH` | Verify installation and `PATH`, then open a new terminal |
| Provider not found | Incorrect `source` or provider does not exist in Registry/mirror | Check `required_providers`, source address, and mirror configuration |
| Failed to download provider | Network, proxy, DNS, or registry is blocked | Check connectivity, proxy settings, and registry access permissions |
| Failed to download child module | Wrong source, tag/ref, or lacking read permission on Git repository | Verify module source, version/ref, and runtime credentials |
| Provider version does not match constraint | Constraint is too strict or lock file holds an incompatible version | Check constraints; only use `-upgrade` when upgrades are authorized |
| Backend access denied | Missing read/write state permissions or wrong authentication | Check role, policy, bucket/key, and auth mechanism; never hardcode secrets in HCL |
| Backend configuration changed | Cached backend metadata differs from new configuration | Determine whether state migration or reconfiguration is needed before choosing a flag |
| Init succeeds but validate fails | Invalid HCL syntax or missing required attributes | Read the error location, fix the configuration, and re-run validate |

When diagnosing errors, identify which layer failed: Terraform CLI, provider registry, module source, or backend. Do not arbitrarily delete `.terraform/` or the lock file to fix every error; first read the error message and identify what data needs to be preserved.

## Self-Check Questions

1. What working directory components does `terraform init` prepare?
2. Why should `.terraform.lock.hcl` be committed while `.terraform/` is usually not committed?
3. Does the lock file lock the Terraform CLI version or Git modules?
4. When changing backends and needing to move state, should you look into `-migrate-state` or `-reconfigure`? How do the two options differ?
5. How does `-upgrade` change dependency selection, and why should it not be used unconditionally in pipelines?
6. Why does a successful `terraform init` not mean infrastructure resources have been created?

You have completed this lesson when you can initialize a root module, explain provider/module/backend sources, identify the generated files, and choose the right init option when dependencies or backends change.

In the Terraform workflow, treat `terraform init` as a repeatable preparation step that should be version-controlled. Keep the lock file in Git, pin module sources, protect backend state, and review every dependency change before moving to `plan` and `apply`.