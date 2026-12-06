# Calling Modules from Local Paths, Git Repositories, or a Registry

Terraform modules package resources, data sources, input variables, and outputs into a reusable unit. A root module can call a child module from a local directory, fetch source code from a Git repository, or pull a published version from a Terraform Registry. How you choose the source affects reusability, release workflows, authentication, reproducibility, and how infrastructure gets updated.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, building modules must go hand in hand with clear version and source management workflows. This lesson covers `source` syntax, choosing between local paths, Git, and Registry, version pinning, private source authentication, and the role of `terraform init` when downloading modules.

## Objectives

After this lesson, learners can:

- Declare modules from relative or local paths.
- Call modules from Git repositories using a URL, subdirectory, and `ref`.
- Call modules from a public or private Terraform Registry using version constraints.
- Distinguish version pinning between Registry and Git sources.
- Configure secure authentication for private registries and private Git repositories.
- Explain the role of `terraform init`, `-upgrade`, and the module cache.
- Review module sources to ensure reproducibility and supply-chain security.

## 1. The Module Block and the source Attribute

A module is called using a `module` block in the root module or inside another module. The `source` attribute tells Terraform where to fetch the module source code; remaining attributes typically pass input variables to the child module.

Example structure:

```hcl
module "network" {
  source = "./modules/network"

  name       = var.network_name
  cidr_block = var.network_cidr
}
```

In this example:

- `network` is the local name of the module instance in the configuration.
- `source` points to the directory containing the child module.
- `name` and `cidr_block` are input variables declared by the child module.

The local name `network` forms part of the Terraform address, e.g. `module.network`. When a module is called multiple times using `for_each` or `count`, each instance has its own address by key or index.

`source` must be a static string declared directly in the configuration. You cannot construct `source` from input variables, outputs, or runtime expressions. Terraform needs to know module sources during initialization before evaluating the resource graph.

## 2. Calling Modules from a Local Path

A local path fits well when the module lives in the same repository or is developed alongside the root module. The path is usually written relative to the calling module's directory.

Example directory structure:

```text
terraform-project/
├── main.tf
├── variables.tf
└── modules/
    └── network/
        ├── main.tf
        ├── variables.tf
        └── outputs.tf
```

The root module calls the child module:

```hcl
module "network" {
  source = "./modules/network"

  network_name = "orders-dev"
  cidr_block   = "10.20.0.0/16"
}
```

Common path forms:

| Source | Meaning |
| --- | --- |
| `./modules/network` | Subdirectory `modules/network` alongside the root module. |
| `../shared/network` | Module directory at a parent level, relative to the calling module. |
| `./components/database` | Another local module within the same repository. |

Local paths have several characteristics:

- No network download required.
- Changes in the module source take effect directly on the next plan.
- Do not use the `version` attribute with local paths.
- When changing the `source` value itself, re-run `terraform init` so Terraform updates module installation metadata.
- The root module and child modules are typically reviewed, tested, and released in the same repository.

Local paths are convenient during development, but evaluate repository structure and reuse boundaries. If a module needs to be consumed independently by multiple repositories or teams, a Registry or Git source may fit better.

## 3. Calling Modules from a Git Repository

Terraform can download modules from a Git repository using a source URL prefixed with `git::`. You can target either the repository root or a subdirectory inside the repository.

Example fetching a module from a repository:

```hcl
module "network" {
  source = "git::https://github.com/example-org/terraform-modules.git//modules/network?ref=v1.4.0"

  network_name = "orders-dev"
  cidr_block   = "10.20.0.0/16"
}
```

Parts of the source:

- `git::` tells Terraform to use the Git download mechanism.
- `https://github.com/example-org/terraform-modules.git` is the repository address.
- `//modules/network` specifies the subdirectory containing the module inside the repository.
- `?ref=v1.4.0` selects the Git ref, in this example tag `v1.4.0`.

The double slash `//` separates the repository root from the subdirectory path. If the module sits at the repository root, omit the `//subdirectory` portion.

### Choosing a Git ref

Git sources can use a branch, tag, or commit SHA:

```hcl
# Using a release tag
source = "git::https://github.com/example-org/terraform-modules.git//modules/network?ref=v1.4.0"

# Using a branch (may change over time)
source = "git::https://github.com/example-org/terraform-modules.git//modules/network?ref=main"

# Using a specific commit SHA
source = "git::https://github.com/example-org/terraform-modules.git//modules/network?ref=0123456789abcdef0123456789abcdef01234567"
```

A branch such as `main` can point to new commits as the repository changes. This causes module installation results to differ between two `init` runs. For production environments, use immutable release tags per repository policy or reviewed commit SHAs.

Tags can also be moved if the repository allows modifying tags. When high reproducibility is required, a commit SHA pins the exact source content. Teams still need to verify provenance and protect tag/branch write permissions.

### Using SSH for Private Repositories

For private Git repositories, you can use an SSH URL:

```hcl
module "network" {
  source = "git::ssh://git@github.com/example-org/terraform-modules.git//modules/network?ref=v1.4.0"
}
```

The machine running Terraform needs an SSH key or agent with read access to the repository. In CI/CD, use a deploy key or machine identity with least privilege. Never embed private keys, passwords, or access tokens directly in the `source` URL because URLs can appear in configurations, logs, or metadata.

## 4. Calling Modules from the Terraform Registry

The Terraform Registry addresses modules by namespace, module name, and provider. When using a Registry, you can specify a version constraint via the `version` attribute.

Example:

```hcl
module "network" {
  source  = "example-org/network/aws"
  version = "~> 2.3"

  name       = "orders-dev"
  cidr_block = "10.20.0.0/16"
}
```

The address `example-org/network/aws` consists of:

- `example-org`: namespace or publisher.
- `network`: module name.
- `aws`: target provider for the module.

`version = "~> 2.3"` is a version constraint. Terraform selects a Registry version matching the constraint during `init`. In this example, the constraint allows patches in the `2.x` branch starting from `2.3`, without automatically upgrading to `3.0`.

### Common Version Constraints

| Constraint | General Meaning |
| --- | --- |
| `"2.3.1"` | Selects exact version `2.3.1`. |
| `"~> 2.3"` | Allows updates within the compatible `2.x` branch, from `2.3` upward but below `3.0`. |
| `">= 2.3, < 3.0"` | Declares an explicit version range. |
| `">= 2.3"` | Sets only a lower bound; newer versions may be selected. |

For production modules, set intentional constraints and review version changes. Broad constraints can cause `terraform init -upgrade` to pick a newer version with behavioral or interface changes.

## 5. Calling Modules from a Private Registry

Organizations can publish modules to a private registry, such as HCP Terraform/Terraform Enterprise or a compatible registry. With a private registry, `source` typically includes the hostname:

```hcl
module "network" {
  source  = "app.terraform.io/example-org/network/aws"
  version = "~> 2.3"

  name       = "orders-prod"
  cidr_block = "10.40.0.0/16"
}
```

The hostname `app.terraform.io` identifies the registry; the namespace, module name, and provider identify the module to fetch. For other private registries, use the hostname and address format specified by that service.

A private registry requires authentication before `terraform init` can download modules. On a personal workstation, you can run:

```bash
terraform login app.terraform.io
```

This command helps save a token into the CLI credentials configuration. In CI/CD, supply tokens via a secret store or environment variables supported by Terraform, such as:

```text
TF_TOKEN_app_terraform_io
```

Never write tokens into `.tf` files, commit CLI credentials files, or print tokens to logs. Use least-privilege tokens, scope them to workspaces/organizations where supported, and rotate them as needed.

## 6. Comparing the Three Module Sources

| Criterion | Local Path | Git Repository | Terraform Registry |
| --- | --- | --- | --- |
| Source | Directory on the filesystem | Git repository | Public/private Registry |
| Version pinning | By commit of the repo containing root/module | `ref` as tag, branch, or commit | `version` constraint |
| Authentication | Filesystem permissions | SSH key, credential helper, or Git auth | Registry token/credentials |
| Updating source | Direct edits in the directory | Select a new ref or update the active ref | Select a new version within constraint |
| Best suited for | Co-development in same repo, small internal modules | Sharing source and Git review workflows | Publishing versioned modules with a clear catalog |
| Limitations | Coupled to directory/repo layout | Requires ref and repo permission management | Requires publishing and version management workflow |

No single source fits every scenario. Local paths optimize for close co-development; Git is convenient when teams want repository-based source control; Registry suits publishing and consuming versioned modules.

## 7. Source Must Be Static and Cannot Use Variables

Terraform must resolve module sources during the `init` phase. Therefore, `source` must be a literal string inside the `module` block.

Invalid example:

```hcl
variable "module_source" {
  type = string
}

module "network" {
  source = var.module_source
}
```

You cannot replace `source` with `var`, `local`, outputs, or string concatenation. If you need to choose between two module implementations, declare separate `module` blocks with static sources and control how outputs are used via configuration design, or organize separate root modules for each variant.

Similarly, you cannot construct a Git source by interpolating a branch/ref from an input variable. Declare the exact `ref` in `source` so reviewers see the exact code being downloaded.

## 8. Module Source and for_each

A `module` block can use `count` or `for_each` to create multiple instances from the same source:

```hcl
variable "environments" {
  type = map(object({
    cidr_block = string
  }))
}

module "network" {
  for_each = var.environments
  source   = "./modules/network"

  name       = each.key
  cidr_block = each.value.cidr_block
}
```

Each instance uses the same source while receiving its own inputs. Terraform does not allow elements within the same `module` block to pick different sources using `each.value`; `source` remains a static string.

Module instance addresses take forms such as `module.network["dev"]` or `module.network["prod"]`. The `for_each` key becomes part of the identity in state, so keep keys stable if you want to avoid Terraform treating a key change as destroying the old instance and creating a new one.

## 9. Role of terraform init When Downloading Modules

`terraform init` initializes the working directory, installs providers, and downloads required modules according to `source` values in the configuration. This step must run before `plan`/`apply` in a new working directory or after changes to module sources.

Example:

```bash
terraform init
```

Terraform stores installed modules in `.terraform/modules` and related metadata in `.terraform/modules/modules.json`. This is local working-directory data; it is not an authoritative configuration source for reviewing modules.

When changing a source—for example, from a local path to Git or changing a Registry address—re-run `terraform init` to download or update the module installation. When only editing files inside a local module, Terraform reads the updated content on the next plan; you normally do not need to re-run `init` solely because file contents changed.

### Updating Modules with -upgrade

When you want Terraform to look for newer module versions matching version constraints, use:

```bash
terraform init -upgrade
```

`-upgrade` instructs Terraform to update upgradable dependencies, including both providers and modules within declared constraints. Consequently, after running this command, review both provider selection changes and module selection changes.

With a Registry, Terraform may select a newer module version that still satisfies the constraint. With a Git source, the configured `ref` determines which commit is fetched; a branch ref may point to new content after an upgrade. With a commit SHA, content remains pinned to that exact commit.

Do not use `-upgrade` blindly on every production deployment. Perform upgrades in dedicated changes, review the selected source/version, and run module tests before deploying.

## 10. Distinguishing Module Versions from the Provider Lock File

`.terraform.lock.hcl` records provider selections and provider package checksums. It is not a lockfile managing Terraform module versions.

For modules:

- Registry modules use the `version` attribute and version constraints in the `module` block.
- Git modules use `ref` in the source URL.
- Local modules depend on contents at the declared path and the version of the repository holding them.
- `.terraform/modules/modules.json` stores local installation metadata; it does not replace pinning sources/versions in configuration.

Therefore, when reviewing a pull request that upgrades a module, inspect changes to `version` or Git `ref` in `.tf` files. Never look only at `.terraform.lock.hcl` and assume modules did not change.

## 11. Secure Authentication for Private Sources

Private modules may reside in a private Git repository or private Registry. Authentication must be supplied to the Terraform execution environment, not embedded into source addresses or configuration files.

### For Private Git

- Use SSH deploy keys or a credential helper managed by CI/CD.
- Grant only the minimum required repository read permissions.
- Prefer host key verification to avoid connecting to spoofed servers.
- Never embed tokens or passwords in the `source` URL.
- Check `init` logs to ensure credentials are not printed.

### For Private Registries

- Use `terraform login` on personal workstations or a credentials helper/CLI config per the service's instructions.
- In CI, supply tokens via a secret store and environment variables supported by Terraform.
- Use short-lived or narrowly scoped tokens whenever possible.
- Never commit credentials files or pass tokens via command-line flags likely to be logged.

If `terraform init` reports authentication errors, check the hostname, token scope, token expiration, namespace access permissions, and network settings before modifying `source`.

## 12. Designing Modules for Reusability

The module source only solves fetching the code. For long-term reuse, the module interface must be clear:

- Input variables have explicit names and data types.
- Validations check critical values such as CIDRs, names, sizes, or environments.
- Outputs expose information callers actually need.
- Provider requirements are declared in the module; provider configurations are usually managed in the root module and passed to child modules.
- No hardcoded credentials or dependencies on another root module's state.
- A README or release documentation describes inputs, outputs, provider requirements, and usage examples.

Example of the root module passing a provider alias to a child module:

```hcl
provider "aws" {
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "secondary"
  region = "ap-northeast-1"
}

module "network_secondary" {
  source = "./modules/network"

  providers = {
    aws = aws.secondary
  }

  name       = "orders-secondary"
  cidr_block = "10.50.0.0/16"
}
```

The child module must declare the corresponding provider requirements. Passing provider configurations via the `providers` map lets the root module control the credentials, region, and alias used by the child module.

## 13. Reviewing Module Sources Before Use

A module is Terraform code executed during `plan`/`apply`. Thus, module sources are part of the software supply chain and should be reviewed like regular source code.

Before using a public or private module, verify:

1. Is the publisher/namespace trustworthy and from the expected organization?
2. Does the repository or Registry have a clear release history and documentation?
3. Is the version/ref pinned to prevent unexpected changes?
4. Does the module create unexpected resources, IAM policies, network rules, or access permissions?
5. Does the module declare appropriate provider requirements and version constraints?
6. Does it use external data sources, provisioners, or scripts with side effects outside Terraform?
7. Do inputs/outputs leak secrets or sensitive data?
8. Has the module been tested in an appropriate environment before upgrading production?

For Git sources, verify the commit/tag and review the diff. For Registry sources, read release notes and compare versions. For local paths, review changes in the same repository and confirm the module does not rely on files outside controlled boundaries.

## 14. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `Module not found` or invalid source | Wrong path, Registry address, or Git syntax | Check `source`, hostname, namespace, and `//subdirectory`. |
| Module source changed but Terraform uses old code | `init` was not run after changing source | Run `terraform init` in the correct root module. |
| Failed to download private Git | SSH key/token lacks permissions or invalid host key | Check credential helper, deploy key, and repo read access. |
| Private Registry returns unauthorized | Token lacks scope, expired, or wrong hostname | Issue a properly scoped token and verify credentials config. |
| Registry version not found | Version constraint matches no published release | Check available releases and adjust constraint after review. |
| Git branch yields different code across `init` runs | Branch ref moved to a new commit | Pin a protected release tag or commit SHA. |
| `version` rejected for Git/local source | `version` is for Registry module sources | Use `ref` for Git or omit `version` for local paths. |
| `terraform init -upgrade` changes providers | Upgrade updates provider dependencies within constraints | Review `.terraform.lock.hcl`, test, and isolate upgrade changes. |
| Assuming `.terraform.lock.hcl` locks modules | Lockfile manages provider packages | Pin Registry `version` or Git `ref` in the `module` block. |
| Module source uses a variable | Terraform needs static sources during `init` | Declare literal sources and use separate module blocks per source. |

## 15. Workflow for Adding or Upgrading a Module

When adding a new module:

1. Decide whether the module lives locally, in Git, or in a Registry based on reuse and release goals.
2. Specify the exact source address; for Git, determine repository, subdirectory, and `ref`.
3. For a Registry, choose an appropriate version constraint and verify releases.
4. Provide private source authentication through secure workstation or CI/CD mechanisms.
5. Declare the `module` block and pass required input variables.
6. Run `terraform init` to install the module.
7. Run `terraform validate` and `terraform plan` to check the interface and impact.
8. Review resource/module addresses, provider mappings, permissions, and state changes.
9. Commit the source/version in Git so environments use the same definition.

When upgrading a module:

1. Read release notes or the Git diff of the new version.
2. Update the Registry `version` or Git `ref` in a reviewed change.
3. Run `terraform init -upgrade` when selecting a newer version.
4. Check provider selection changes and `.terraform.lock.hcl` if affected.
5. Run `plan` and analyze replacements, destroys, new permissions, or output changes.
6. Test in lower environments before deploying to production.

## 16. Hands-on Exercise

Create a root module and a local child module to observe how Terraform calls modules. No cloud account is required.

Directory structure:

```text
module-lab/
├── main.tf
└── modules/
    └── service-info/
        ├── main.tf
        ├── variables.tf
        └── outputs.tf
```

In `modules/service-info/variables.tf`:

```hcl
variable "service_name" {
  type = string
}

variable "service_port" {
  type = number
}
```

In `modules/service-info/main.tf`:

```hcl
resource "terraform_data" "service" {
  input = {
    name = var.service_name
    port = var.service_port
  }
}
```

In `modules/service-info/outputs.tf`:

```hcl
output "service_info" {
  value = terraform_data.service.output
}
```

In root `main.tf`:

```hcl
module "api" {
  source = "./modules/service-info"

  service_name = "orders-api"
  service_port = 8080
}

output "api_info" {
  value = module.api.service_info
}
```

Steps:

1. Run `terraform init`, `terraform validate`, and `terraform plan`.
2. Identify the resource address inside the module using `terraform state list` after applying in the lab directory.
3. Change module inputs and observe the plan.
4. Create a test Git repository containing the same module, switch `source` to the Git URL with `ref` pointing to a created tag or commit.
5. Try a source with a subdirectory using the `//modules/service-info` syntax.
6. Describe how to declare a module from a private Registry and how to supply tokens securely in CI.
7. Explain the differences between Registry `version`, Git `ref`, and local path.
8. Run `terraform destroy` in the lab directory to clean up test resources.

You do not need to publish a module to a real Registry to complete the exercise. You can describe a Registry configuration with an example and explain the init/authentication workflow.

## Self-Check

- What is the role of `source` in a `module` block?
- Relative to which directory is `./modules/network` resolved?
- What are the parts of `git::...//modules/network?ref=v1.4.0`?
- When should you pin a Git source using a commit SHA?
- What components make up a Registry module address?
- How does `version` differ from `ref`, and which source types use each?
- Why must `source` be a static string?
- When do you need to run `terraform init`, and when do you use `-upgrade`?
- Does `.terraform.lock.hcl` lock module versions?
- How should credentials be protected when downloading from private Git or a private Registry?
