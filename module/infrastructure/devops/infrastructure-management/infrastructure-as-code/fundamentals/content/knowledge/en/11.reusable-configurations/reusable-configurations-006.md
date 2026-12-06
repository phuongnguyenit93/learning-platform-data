# Managing Module Versions, Sources, and Compatibility

Modules help package a piece of infrastructure into a reusable unit. A team might build a shared network module for multiple applications, a database module adhering to the organization's security standards, or a service deployment module with default monitoring configurations. When multiple projects share a module, changing that module can affect many environments and operational teams.

For safe reuse, three aspects must be controlled: **module source** (where the code comes from and whether it is trustworthy), **module version** (which exact release is used and how it is updated), and **compatibility** (whether a new release preserves the contract callers rely on). These three aspects must be managed alongside Terraform versions, providers, inputs, outputs, and state.

This article uses Terraform as an example. Other IaC tools have their own packaging, distribution, and compatibility mechanisms; apply source and version management principles according to the documentation of each tool.

## Why Must a Module Be Managed Like a Dependency?

When a configuration calls a module, the deployment outcome depends on the module contents fetched. If a module source points to a changing Git branch, two runs of the same configuration may download different contents. If a newer module changes a variable type, output name, or how resources are created, the calling configuration may fail or produce a massive change plan.

For example, multiple teams use a network module to create VPCs. An update might fix a tag bug, add a subnet output, or change resource naming. Those changes may be helpful, yet they can also affect resource addresses in state, permissions, costs, and downstream modules.

Therefore, a module must be treated like a software dependency: specify the source, pin versions, read changes, test compatibility, and roll out upgrades under control.

## Module Sources in Terraform

Terraform supports multiple ways to fetch modules. Each suits a different usage scope and level of control.

### Modules from the Terraform Registry

A Registry is a structured module distribution source providing a namespace, module name, provider, and published versions. Example:

```hcl
module "network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "~> 5.0"

  name = "catalog-prod"
  cidr = "10.40.0.0/16"
}
```

`source` identifies the module in the Registry; `version` constrains which module versions may be selected. In this example, `~> 5.0` permits compatible versions within the 5.x branch per Terraform's version constraint rules. The variables `name` and `cidr` are module-specific inputs and must match the interface published by that version.

Organizations can use the public Registry or a private Registry to distribute internal modules. A private Registry centralizes publishing permissions, discovery, and version management; however, Registry access permissions and infrastructure apply permissions remain two separate concerns.

### Modules from Git

Modules can be fetched directly from a Git repository. You can specify a subdirectory with `//` and select a tag, branch, or commit with the `ref` parameter:

```hcl
module "network" {
  source = "git::https://github.com/acme/terraform-modules.git//modules/network?ref=v2.4.1"

  environment = var.environment
  region      = var.region
}
```

In this example, Terraform fetches the module in the `modules/network` directory at ref `v2.4.1`. With Git sources, you do not declare a `version` attribute as with Registry modules; version selection is done via `ref`.

Different ref types offer varying stability:

- **Branches** such as `main` or `develop` change as new commits land. Two initializations at different times may download different content.
- **Release tags** such as `v2.4.1` are readable and align with release conventions. The repository should protect tags to prevent moving or overwriting published tags.
- **Commit SHAs** pinpoint an exact commit and are appropriate when an immutable source is required. Updating a commit should be reviewed like a dependency upgrade.

For critical environments, use protected tags or verified commit SHAs. Avoid having production pipelines pull modules from an actively changing development branch.

### Modules from Local Paths

Local paths fit well when the module lives in the same repository or is developed concurrently with the calling configuration:

```hcl
module "network" {
  source = "../../modules/network"

  environment = var.environment
  region      = var.region
}
```

Local sources are convenient for developing and refactoring multiple modules in a single change. However, local paths have no `version` attribute; contents are read from the working tree at runtime. For reproducibility, manage the whole repository with Git, run against a specific commit, and review changes to the module together with calling configurations.

### Archive or Packaged Module Sources

Terraform can also retrieve modules from other supported sources, such as archive packages over a URL or supported storage backends. When using archive sources, verify the URL, package version, access controls, and how to ensure contents are not altered unexpectedly. Do not use a download URL that always returns the latest build for workflows requiring reproducibility.

### Comparing Sources

| Source | Content selection | Best fit | What to control |
| --- | --- | --- | --- |
| Public/Private Registry | `version` attribute | Versioned modules with clear interfaces and docs | Namespace, access permissions, version constraints, and release history |
| Git | `ref` as tag, branch, or commit | Internal modules, repo-based workflows, or pinning specific commits | Repository permissions, ref immutability, transitive dependencies, and commit reviews |
| Local path | Contents at path in working tree | Monorepos or developing modules alongside callers | Repository commit, paths, uncommitted changes, and reproducibility |
| Archive/package | Package version or URL | Distributing packaged modules | Download source, integrity, access permissions, and release workflow |

## Selecting and Pinning Module Versions

### Semantic Versioning

Modules commonly use Semantic Versioning (SemVer) in the form `MAJOR.MINOR.PATCH`, such as `2.4.1`:

- **MAJOR** increments on breaking changes incompatible with the previous contract.
- **MINOR** increments when adding backward-compatible functionality.
- **PATCH** increments for bug fixes or improvements that do not break contract compatibility.

SemVer communicates the intent of a release. It is trustworthy only when the team enforces rules consistently and tests changes. A release that increments PATCH yet renames an output or unexpectedly replaces resources is still a breaking change, regardless of the version number.

### Version Constraints for Registry Modules

Terraform supports version constraints to restrict which Registry versions can be selected:

```hcl
module "network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "= 5.8.1"
}
```

The constraint `= 5.8.1` requires that exact version. Common constraints include:

| Constraint | General meaning |
| --- | --- |
| `= 2.4.1` | Accepts only exact version 2.4.1 |
| `>= 2.4.0` | Accepts 2.4.0 or newer if other constraints are satisfied |
| `~> 2.4` | Accepts versions from 2.4.0 up to before 3.0.0 |
| `~> 2.4.1` | Accepts versions from 2.4.1 up to before 2.5.0 |

The broader the constraint, the more choices Terraform has when initializing or upgrading. For production environments, pick a deliberate range to avoid pulling in a new major release merely because a constraint was too permissive.

### Pinning Git with Immutable Refs

For Git, you can pin a commit:

```hcl
module "network" {
  source = "git::https://github.com/acme/terraform-modules.git//modules/network?ref=8f3b2a1c9d4e6f7081a2b3c4d5e6f7081a2b3c4d"
}
```

A commit SHA identifies exact contents more reliably than a branch. Release tags are recognizable and convenient in communication, provided the repository protects tags so published tags cannot be moved.

Do not use a default branch as the sole source for critical environments. If you need to track a branch during development, separate experimental configurations from production deployment configurations and record the exact commit tested.

### Upgrading Modules Deliberately

`terraform init` initializes the working directory and downloads modules according to configured sources and constraints. When looking for newer versions within constraints, you can run:

```bash
terraform init -upgrade
```

This command can update modules and providers within allowed ranges. Therefore, inspect dependency changes afterward, check configuration diffs or installation metadata, and generate a plan to understand the impact before applying. Do not run `init -upgrade` in production pipelines without a dependency review step.

One common point of confusion: `.terraform.lock.hcl` locks provider version selections and provider package checksums; it is not a lockfile for Registry or Git module versions. Module versions must be controlled via the `version` attribute for Registry modules, `ref` for Git, or the repository commit for local sources.

## Managing Terraform and Provider Versions Alongside Modules

Modules do not operate independently of Terraform CLI and providers. A module may use syntax available only in newer Terraform versions or require a provider attribute absent in older provider releases.

### Terraform Version Constraints

A module can declare the minimum Terraform version it requires:

```hcl
terraform {
  required_version = ">= 1.6.0"
}
```

Both the root module and child modules can declare `required_version`. Constraints must be compatible with one another; the actual Terraform CLI must satisfy every constraint across the loaded configuration.

### Provider Constraints

A module should declare provider source addresses and version constraints appropriate for the features it uses:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.30.0"
    }
  }
}
```

Child modules should state the minimum versions they need. The root module is typically responsible for selecting a specific provider version compatible with all called modules, while managing `.terraform.lock.hcl` to pin the verified selection.

Example of a root module constraining a provider within a compatible range:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.30"
    }
  }
}
```

If module A requires `>= 5.30.0` and module B requires `>= 5.50.0`, the root module must choose a version satisfying both alongside its own constraint. If no overlapping version exists, `terraform init` reports a conflict; do not resolve this by arbitrarily deleting constraints.

### Provider Configurations Passed from the Root

Child modules typically declare provider requirements, whereas provider configurations such as region, credentials, and roles should be set in the root module and passed down. This keeps the root module in control of target accounts and regions while enabling child modules to be reused across environments.

```hcl
provider "aws" {
  region = var.region
}

module "network" {
  source = "./modules/network"

  providers = {
    aws = aws
  }
}
```

For provider aliases, the child module must declare `configuration_aliases` inside `required_providers` if it expects alias configurations from the caller. Child modules should never hardcode static credentials or assume a fixed target account in source code.

## Compatibility of Module Interfaces

A reusable module has two primary interface surfaces: inputs supplied by callers and outputs exposed by the module. Changing either can affect every consumer.

### Input Changes

Different input changes carry different compatibility impacts:

| Change | Compatibility | Rationale |
| --- | --- | --- |
| Adding an optional variable with a sensible default | Usually backward-compatible | Existing callers continue running without passing the new variable |
| Adding a required variable without a default | Breaking | Existing callers are missing an input value |
| Renaming a variable | Breaking | Calling configurations still pass the old name and fail |
| Changing a variable type | Potentially breaking | Old values may not convert or may change meaning |
| Narrowing validation | Potentially breaking | Previously valid values are rejected |
| Changing a default | Can alter behavior | Callers omitting the variable receive a different configuration |

In particular, changing a default value can sometimes trigger infrastructure changes even though the calling code did not change. Thus, defaults are part of the module's public behavior and must be reviewed like contract changes.

### Output Changes

Renaming an output or changing its type can break consuming modules during validate or plan. Changing its semantics while keeping the name and type is even riskier, because the configuration remains valid yet receives unexpected data.

When changing an output, expose the new output in parallel, update consumers, run integration tests, and only then remove the old output in a major release. Output descriptions should clarify which environment, region, or account the value belongs to and its lifecycle.

### Internal Resource and State Address Changes

Module refactors can change Terraform resource addresses even when inputs and outputs stay identical. For instance, moving `aws_subnet.private` into a child module or renaming a resource block can cause Terraform to think an old resource is destroyed and a new one is created.

When managed addresses change, evaluate `moved` blocks or an appropriate `terraform state mv` workflow to preserve the link between old and new addresses. Using `moved` blocks must be tested on a test state and verified carefully in the plan; never assume every refactor automatically preserves existing resources.

## Safe Module Upgrade Workflow

Upgrading a module is an IaC change that can affect running infrastructure. The workflow should cover source verification, compatibility checks, and change planning.

1. **Identify the reason for upgrading:** bug fix, security patch, new feature, or support for newer Terraform/provider versions.
2. **Read release notes and diffs:** identify changes to inputs/outputs, resources, defaults, provider requirements, and default behavior.
3. **Verify source and version:** confirm a trusted Registry/repository, exact tag or commit, and version constraint scope.
4. **Update the dependency in a dedicated branch:** change `version` or `ref` without mixing unrelated component changes in the same review.
5. **Re-initialize under control:** run `terraform init` or `terraform init -upgrade` as intended and inspect selected dependencies.
6. **Run static checks:** `terraform fmt`, `terraform validate`, and project policy checks.
7. **Generate a plan:** inspect which resources are created, updated, replaced, or destroyed; watch defaults and state addresses.
8. **Test in lower environments:** apply in dev or staging and verify outputs and service behavior.
9. **Deploy with approval:** apply to production using a reviewed plan in the proper execution context.
10. **Verify after upgrade:** check actual resources, outputs, logs, drift, and a subsequent plan.

Do not check only that `terraform init` and `terraform validate` succeed. Those two steps do not prove the new module preserves infrastructure behavior or avoids replacing resources. Generating a plan and testing in an appropriate environment reveal the operational impact.

## Testing Modules Before Release

Shared modules should have repeatable tests. Common testing layers include:

### Structure and Syntax Checks

```bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
```

These steps catch formatting, syntax, type, and certain configuration errors. They do not replace deployment testing against a real provider or integration environment.

### Testing Usage Examples

A module should have an examples directory demonstrating typical calls. At a minimum, test the default case, a minimal configuration, and a customized configuration. Keep examples maintained alongside the module so documentation and the actual interface do not drift apart.

### Compatibility Testing

When releasing a new version, run representative consumer configurations that use the previous version. Verify:

- Old inputs remain valid.
- Old outputs keep the same names, types, and semantics.
- Supported Terraform/provider versions work as expected.
- Resource addresses and state mappings remain intact.
- Plans do not trigger unexpected replacements or deletions.

### Infrastructure Behavior Testing

For critical modules, deploy into a test account or project and verify resources, permissions, networking, logs, backups, and destroy behavior. Maintain a post-test cleanup procedure and verify test resources are decommissioned.

### Security and Supply-Chain Checks

Inspect the source repository, who holds release permissions, transitive dependencies called by the module, accidentally committed secrets, and permissions requested by the module. A module should not silently create overly permissive roles, open network ports, or expose secrets without documentation and review.

## Releasing and Distributing Internal Modules

When an organization has multiple teams, a centrally managed private Registry or module repository helps standardize shared sources. A release pipeline might look like:

```text
Pull Request modifying module
          |
          v
Format / Validate / Policy checks
          |
          v
Test examples and integration
          |
          v
Review input/output and state changes
          |
          v
Merge and create version tag
          |
          v
Publish to internal Registry
          |
          v
Announce release notes and upgrade guide
```

Release tags should only be created after all checks pass. Publish permissions should be restricted to authorized individuals or pipelines. Release notes should detail compatibility changes, Terraform/provider version requirements, migration steps, and any actions that could replace resources.

For modules consumed via Git, protect the main branch, require reviews, sign or verify tags per organizational process, and pin commits on the consumer side. For an internal Registry, manage namespaces, publish permissions, download permissions, and version retention policies.

## Example: Calling a Registry Module with Controlled Version and Provider

The root module example below illustrates selecting a network module from the Registry, constraining its version, and configuring the provider at the caller level:

```hcl
terraform {
  required_version = ">= 1.6.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.30"
    }
  }
}

provider "aws" {
  region = var.region
}

module "network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "~> 5.0"

  name = "${var.project_name}-${var.environment}"
  cidr = var.vpc_cidr

  azs             = var.availability_zones
  private_subnets = var.private_subnet_cidrs
  public_subnets  = var.public_subnet_cidrs
}

output "vpc_id" {
  description = "VPC ID exposed by the network module"
  value       = module.network.vpc_id
}
```

This example assumes the chosen module version supports the inputs and output shown above; in real usage, verify documentation for the exact pinned Registry version. The root module is responsible for provider configuration and provider version selection. `.terraform.lock.hcl` is committed to retain tested provider choices; the module's version constraint remains managed in the `module` block.

When upgrading the module within the 5.x range, the team can run `terraform init -upgrade` in an upgrade branch, inspect the downloaded changes, and generate a plan. If the module releases version 6.x with breaking changes, the `~> 5.0` constraint will not automatically jump to the new major version; the team must proactively update the constraint, read the migration guide, and re-test.

## Checklist for Managing Reusable Modules

Before adopting or upgrading a module, check:

- Is the module source trustworthy, clearly owned, and properly access-controlled?
- Are you using a Registry, Git, local path, or archive; is the version selection method appropriate?
- Is a Registry version or stable Git tag/commit pinned?
- Are continuously changing branches avoided for critical environments?
- Does SemVer accurately reflect the compatibility level of the changes?
- Are `required_version` and provider constraints compatible with the root module?
- Is `.terraform.lock.hcl` managed for providers, and is it clear that it does not lock modules?
- Do inputs, outputs, defaults, validation, and contract semantics remain compatible?
- Does refactoring alter resource addresses in state; are `moved` blocks or migration needed?
- Are release notes, examples, and upgrade guides updated?
- Has the module passed formatting, validation, integration testing, and security checks?
- Does the plan create, replace, or destroy any unexpected resources?
- Are production upgrades reviewed, approved, and verified after apply?

Managing sources, versions, and compatibility turns modules into reliable dependencies. When every module has a clear source, pinned version, preserved contract, and tested upgrades, teams can reuse configurations while maintaining control over state, resources, and CI/CD workflows.
