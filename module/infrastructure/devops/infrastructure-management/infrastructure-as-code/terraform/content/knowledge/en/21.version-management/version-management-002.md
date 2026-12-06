# Selecting provider and module version constraints based on compatibility

## 1. Why manage dependency versions?

A Terraform configuration depends on more than just HCL files. It also depends on the Terraform CLI version, provider plugins, and called modules. These dependencies directly affect how Terraform parses configuration, reads schemas, calls APIs, and plans infrastructure changes.

Without version constraints, two deployments from the same repository might download different dependencies. A new provider could change schemas, remove old attributes, or adjust resource behavior. A new module could change defaults, inputs/outputs, or how resources are created. These differences can alter plans or render a configuration incompatible.

Version constraints define the set of versions allowed for use. Terraform selects a version satisfying the constraints and, for providers, records the specific choice in a lock file. For modules, callers declare a version constraint for Registry modules or pin Git sources using an appropriate ref.

The goal is not always to use the latest version. The goal is to select a tested version that is compatible with the configuration and reproducible across environments.

This lesson focuses on how to:

- Distinguish Terraform CLI, provider, and module versions.
- Read and write version constraint operators.
- Combine constraints from root modules and child modules.
- Understand the role of `.terraform.lock.hcl`.
- Select module versions from a Registry or Git.
- Evaluate compatibility and perform controlled upgrades.
- Avoid overly broad or overly restrictive configurations.

## 2. Three version layers to manage

A Terraform project typically has at least three independent version layers:

| Component | Where it is declared or managed | Purpose |
|---|---|---|
| Terraform CLI | `terraform.required_version` | Restricts CLI versions that can run the configuration |
| Provider | `terraform.required_providers` and `.terraform.lock.hcl` | Selects plugins that communicate with platform APIs |
| Module | `module` block with `source` and `version` or Git `ref` | Selects reusable HCL code loaded into the root module |

Example of a root module:

~~~hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.40.0, < 6.0.0"
    }
  }
}

module "network" {
  source  = "app.terraform.io/acme/network/aws"
  version = "~> 1.4"
}
~~~

In this example:

- The Terraform CLI must be within the declared range.
- The AWS provider must satisfy the provider constraint.
- The Registry module must have a version within `~> 1.4`.
- The specifically selected provider version is recorded in the lock file.
- The module version is selected from the Registry according to the version constraint and stored in Terraform's module installation metadata.

Do not confuse `required_version` with provider versions. A configuration can require Terraform CLI 1.6 or later while still using AWS provider 5.x. The two constraints address two different layers of compatibility.

## 3. How to read version constraints

Terraform uses version constraint syntax to describe valid version sets. Versions typically follow major, minor, and patch format:

~~~text
MAJOR.MINOR.PATCH
5.42.0
1.6.3
2.0.0
~~~

Common operators:

| Operator | Meaning | Example |
|---|---|---|
| `=` | Accepts only a version equal to the specified value | `= 5.42.0` |
| `!=` | Excludes a specific version | `!= 5.41.0` |
| `>` | Greater than the specified version | `> 5.40.0` |
| `>=` | Greater than or equal to | `>= 5.40.0` |
| `<` | Less than | `< 6.0.0` |
| `<=` | Less than or equal to | `<= 5.99.0` |
| `~>` | Pessimistic constraint, limiting upgrades to the stated version segment | `~> 5.40` |

Multiple conditions can be combined with commas. A version is valid only when it satisfies all conditions.

Example:

~~~hcl
version = ">= 5.40.0, < 6.0.0"
~~~

This constraint allows versions from 5.40.0 upward but does not accept 6.0.0 or newer.

The constraint:

~~~hcl
version = ">= 5.40.0, != 5.42.1, < 6.0.0"
~~~

allows versions within the range, excluding version 5.42.1 specifically.

The broader the constraint, the more versions can be selected. The narrower the constraint, the higher the level of control, though it may make modules harder to reuse or prevent receiving necessary bug fixes.

## 4. Understanding the pessimistic operator ~> accurately

The `~>` operator often causes confusion because the upper bound depends on the number of version components written.

| Constraint | Equivalent version range |
|---|---|
| `~> 5.0` | `>= 5.0.0, < 6.0.0` |
| `~> 5.0.0` | `>= 5.0.0, < 5.1.0` |
| `~> 5.2.3` | `>= 5.2.3, < 5.3.0` |
| `~> 1.4` | `>= 1.4.0, < 2.0.0` |
| `~> 1.4.2` | `>= 1.4.2, < 1.5.0` |

For example, `~> 5.0` allows Terraform to select compatible 5.x releases per the constraint, including 5.1, 5.2, or 5.9 if available. Meanwhile, `~> 5.0.0` limits selection to the 5.0.x branch.

Choose the number of components matching the level of upgrades you want to allow:

- Use `~> 5.0` if minor releases within major 5 are acceptable.
- Use `~> 5.0.0` if you want to stay on minor 5.0 and only accept patch releases.
- Use `= 5.0.2` if you need one specific version, usually for investigating or reproducing a controlled environment.

Do not pick `~>` based on an assumption that it means "patch-only upgrades." Read the exact upper bound before putting it into configuration.

## 5. Terraform CLI version constraints

The Terraform CLI version is declared with `required_version` inside the `terraform` block:

~~~hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"
}
~~~

This constraint is checked when Terraform runs the configuration. If the current CLI does not satisfy it, Terraform reports an error and requires using an appropriate version.

A tighter constraint can be used:

~~~hcl
terraform {
  required_version = "~> 1.6.0"
}
~~~

This constraint restricts the CLI to the 1.6.x branch. This may fit when an organization only tests modules on a specific minor release, though it makes it harder for users to use newer minor versions.

For reusable modules, set the minimum version based on the Terraform features actually used. An organization's root modules or pipelines can set a narrower range to control deployment environments.

For example, if a module uses a feature introduced in a specific Terraform version, the constraint should reflect that minimum. Do not set the minimum too low so users hit syntax errors, nor set it arbitrarily high and reduce reusability.

`required_version` does not install the Terraform CLI and does not automatically upgrade the binary. A CLI version manager or pipeline must ensure the runner actually uses a version within the range.

## 6. Declaring provider source and version

Providers are declared in `required_providers` inside the `terraform` block:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.40.0, < 6.0.0"
    }
  }
}
~~~

Here:

- `aws` is the local name used by the HCL configuration.
- `source` specifies the provider address, including namespace and provider name.
- `version` specifies the accepted versions.

Declare `source` explicitly to avoid confusing providers that share a local name from different namespaces. For community or internal providers, the source address is even more important because short names are not enough to identify the publisher.

The `provider` block configures region, endpoint, profile, or runtime settings. It is not the place to declare version constraints.

Example:

~~~hcl
provider "aws" {
  region = "ap-southeast-1"
}
~~~

Do not put `version` inside the `provider` block using legacy syntax. Version constraints belong in `required_providers`.

## 7. Combining provider constraints across multiple modules

A root module can call multiple child modules. Each module can declare its own provider requirements in `required_providers`.

Terraform combines constraints for providers sharing the same source address to find a version satisfying all requirements.

Example:

Root module:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.40.0, < 6.0.0"
    }
  }
}
~~~

Child module A:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.30.0"
    }
  }
}
~~~

Child module B:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.50.0, < 6.0.0"
    }
  }
}
~~~

The valid version set must satisfy all three constraints. In this example, the intersection of the conditions is:

~~~text
>= 5.50.0, < 6.0.0
~~~

If one module requires `< 5.0.0` while another requires `>= 5.40.0`, no version satisfies both simultaneously. `terraform init` will fail with a dependency resolution error.

This is why reusable modules should avoid overly strict provider constraints unless there is a specific compatibility reason. Modules typically declare the minimum required version; the root module controls upper bounds further according to environment policy.

## 8. Provider lock file .terraform.lock.hcl

When running `terraform init`, Terraform selects provider versions satisfying the constraints and records the selection in `.terraform.lock.hcl`.

The lock file typically contains:

- Provider source address.
- Selected provider version.
- Package checksums used to verify integrity.
- Checksum information for platforms known to the lock file.

Abbreviated example:

~~~hcl
provider "registry.terraform.io/hashicorp/aws" {
  version     = "5.42.0"
  constraints = ">= 5.40.0, < 6.0.0"
  hashes = [
    "h1:example-checksum"
  ]
}
~~~

This is an illustrative structural example, not a valid checksum to use in a project.

The lock file ensures subsequent `init` runs use the same selected provider version, provided that version still satisfies constraints. Checksums help Terraform verify that downloaded provider packages match the recorded contents.

Commit the root module's `.terraform.lock.hcl` to version control so team members and CI/CD share the same provider selection. Do not edit checksums manually.

### The lock file does not replace version constraints

The two mechanisms serve different roles:

- Version constraints define the set of allowed versions.
- The lock file records the specific version selected in the project.

If constraints change and the locked version is no longer valid, Terraform must select another version during `init`. If you only want to keep the locked provider version, do not use `-upgrade` unnecessarily.

## 9. Controlled provider upgrades

The command:

~~~bash
terraform init -upgrade
~~~

instructs Terraform to consider newer versions satisfying constraints for providers and update dependency selections accordingly. This command can modify `.terraform.lock.hcl` and downloaded modules when matching module sources exist.

A safe provider upgrade workflow:

1. Read the provider release notes.
2. Determine whether the new version is within constraints.
3. Create a dedicated branch or change for the upgrade.
4. Run `terraform init -upgrade`.
5. Review changes in `.terraform.lock.hcl`.
6. Run `terraform validate`.
7. Run `terraform plan` in an appropriate environment.
8. Check for resource replacements, deprecated attributes, and behavior changes.
9. Run tests and policy checks.
10. Merge after review and approval are complete.

Avoid upgrading providers alongside unrelated infrastructure changes if you want to easily pinpoint the cause when plans change. Isolating dependency upgrades into a clearly scoped change improves reviewability.

You can inspect which providers are used with:

~~~bash
terraform providers
~~~

This command displays provider requirements across the module tree. It is useful when you need to find which module introduces a conflicting provider constraint.

## 10. Locking checksums for multiple platforms

A team may run Terraform on Windows, Linux, and macOS. Provider packages can differ by OS and CPU architecture, so the lock file needs matching checksums for the platforms the team uses.

You can generate or add checksums with:

~~~bash
terraform providers lock -platform=linux_amd64 -platform=windows_amd64 -platform=darwin_arm64
~~~

Select platforms based on actual runners and development machines. You do not need to add every platform if the organization does not use them, but avoid situations where a developer's machine works while a CI runner cannot verify the provider package.

This command updates the lock file and can fetch checksums from the configured registry or verification source. Review the diff afterward and ensure the lock file is committed with the change.

Checksums verify provider package integrity. They do not replace checking the publisher source, mirror policies, or registry access permissions.

## 11. Choosing provider version constraints for reusable modules

Reusable modules generally should not force callers onto a specific patch release unless there is a special requirement.

For example, if a module requires AWS provider 5.40 or newer:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.40.0"
    }
  }
}
~~~

The root module can set an upper bound:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.40.0, < 6.0.0"
    }
  }
}
~~~

This approach expresses that:

- The child module declares the minimum version needed to operate.
- The root module decides the tested provider range for the specific deployment.
- The root module's lock file records the chosen version.

If a module is genuinely incompatible with a provider branch, write an explicit constraint and explain it in documentation. Do not set an arbitrary upper bound just to freeze the version the maintainer happened to use.

For modules with many consumers, loosening constraints should go hand in hand with compatibility testing. A broad constraint does not by itself prove the module works with every version in the range.

## 12. Version constraints for Registry modules

Registry modules can declare `version` inside the `module` block:

~~~hcl
module "network" {
  source  = "app.terraform.io/acme/network/aws"
  version = ">= 1.4.0, < 2.0.0"

  name     = "application"
  vpc_cidr = "10.200.0.0/16"
}
~~~

This constraint allows versions from 1.4.0 upward while rejecting major version 2.0.0.

A pessimistic constraint can be used:

~~~hcl
module "network" {
  source  = "app.terraform.io/acme/network/aws"
  version = "~> 1.4"
}
~~~

The constraint `~> 1.4` allows versions from 1.4.0 upward and less than 2.0.0. To accept only 1.4.x releases, use:

~~~hcl
version = "~> 1.4.0"
~~~

Registry module constraints are used to pick the module version when Terraform initializes or upgrades modules. If `version` is omitted for a Registry module, Terraform may fetch the latest available version per the source's rules; for reproducible deployments, set an explicit constraint.

Registry module versions are not recorded in `.terraform.lock.hcl` like provider versions. Therefore, managing module versions must be handled in the `module` block and a dedicated source control workflow.

## 13. Git module sources use ref, not version

For modules from Git, the source address can specify a tag, branch, or commit using the `ref` query parameter:

~~~hcl
module "network" {
  source = "git::https://git.example.internal/platform/terraform-modules.git//network?ref=v1.4.2"
}
~~~

With Git sources, do not declare the `version` argument as with Registry modules. Instead, the `ref` in the source URL determines which revision is downloaded.

Options:

| Ref | Characteristics | Recommendation |
|---|---|---|
| Branch such as `main` | Contents can change | Use for development; avoid in production |
| Tag such as `v1.4.2` | Readable and tied to a release | Protect tags so they cannot be moved |
| Commit SHA | Points to one specific revision | Appropriate when exact pinning is required |

Example pinning a commit:

~~~hcl
module "network" {
  source = "git::https://git.example.internal/platform/terraform-modules.git//network?ref=0123456789abcdef0123456789abcdef01234567"
}
~~~

Pinning a commit makes the source more accurately reproducible. However, the repository and that commit must remain accessible for as long as the deployment is maintained.

When changing `ref`, run `terraform init -upgrade` or the appropriate init workflow so Terraform downloads the new source. Then review the module code and plan.

## 14. Module versions and provider versions have different policies

Providers are plugins with schemas and API communication logic. Modules are HCL code combining resources, data sources, variables, outputs, and child modules. Therefore, their version management differs.

| Aspect | Provider | Registry Module | Git Module |
|---|---|---|---|
| Source | Provider Registry or mirror | Module Registry | Git repository |
| Version declaration | `required_providers.version` | `module.version` | `?ref=` in source |
| Lock file | `.terraform.lock.hcl` | Does not use provider lock file | Does not use provider lock file |
| Package verification | Checksums in lock file | Per registry/source mechanism | Per Git ref and repository controls |
| Upgrade | `terraform init -upgrade` | Init/upgrade module | Change `ref` then init/upgrade |
| Compatibility | Provider schema/API behavior | Module interface and resource behavior | Module source revision |

Do not apply a single version policy to all dependencies. Providers need a lock file and checksums. Registry modules need version constraints. Git modules need reproducible refs and protections against changing tags/commits.

## 15. Building a compatibility matrix

A module can be used with multiple Terraform CLI and provider versions. Maintainers should clearly state which combinations have been tested.

Example reference matrix:

| Terraform CLI | AWS provider | Status |
|---|---|---|
| 1.6.x | 5.40.x | Tested |
| 1.7.x | 5.50.x | Tested |
| 1.8.x | 5.70.x | Under evaluation |
| 1.8.x | 6.x | Not yet supported |

This is only a policy example. Actual status should be based on CI/tests and the module's release notes.

A compatibility matrix should include:

- Minimum and maximum tested Terraform CLI versions.
- Provider sources and version ranges.
- Module dependency versions.
- CI execution platforms if differences exist.
- Terraform/provider features in use.
- End-of-support versions.
- Date or release confirming the matrix.

You do not need to test every possible combination. You can pick representative versions for the minimum, recommended, and latest versions within the supported range. For major upgrades, run a separate test pass before widening constraints.

## 16. Evaluating breaking changes

A new version can satisfy constraints yet still introduce significant changes. Read the release notes and check how provider/module behavior changes.

### Provider breaking changes

Examples:

- A resource or data source is removed.
- An argument is renamed or changes type.
- Default values change.
- The provider changes how an attribute is read or updated.
- A change that previously updated in place now requires replacement.
- Authentication methods or API endpoints change.

### Module breaking changes

Examples:

- Removing an input variable or output.
- Renaming an input or changing its type.
- Changing defaults in a way that triggers resource replacement.
- Changing internal resource addresses without migration.
- Changing module sources or provider requirements.
- Changing input semantics even when name and type stay the same.

For modules using Semantic Versioning, major releases are normally reserved for interface-breaking changes. However, even patch/minor releases warrant reviewing the plan because a bug fix can alter actual resource behavior.

## 17. Dependency upgrade workflow in a repository

An upgrade workflow can be carried out as follows:

1. Identify the dependency to upgrade: Terraform CLI, provider, or module.
2. Read changelogs, release notes, and migration guides.
3. Check current constraints and requirements from child modules.
4. Create a separate change branch.
5. Update constraints if needed.
6. Run `terraform init -upgrade` to update dependencies allowed to upgrade.
7. Review `.terraform.lock.hcl` and downloaded module sources/versions.
8. Run `terraform fmt -check` and `terraform validate`.
9. Generate `terraform plan` in an appropriate environment.
10. Review resource changes, especially replace/delete and sensitive attributes.
11. Run tests and policy checks.
12. Merge and apply following environment procedures.

If only upgrading a provider, avoid changing module versions at the same time unless there is a necessary technical relationship. If upgrading a module, keep providers pinned via the current lock file to make it easy to identify the source of any plan differences.

After upgrading in a test environment, use the same lock file and module source revisions for subsequent environments to reduce differences between dev, staging, and production.

## 18. Handling constraint conflicts

When modules require non-intersecting version ranges, `terraform init` cannot pick a compatible provider.

Example:

Root module:

~~~hcl
version = ">= 5.0.0, < 6.0.0"
~~~

Child module A:

~~~hcl
version = ">= 5.40.0"
~~~

Child module B:

~~~hcl
version = "< 5.30.0"
~~~

No version is simultaneously `>= 5.40.0` and `< 5.30.0`.

Resolution workflow:

1. Run `terraform providers` to see which modules require the provider.
2. Read the error message from `terraform init`.
3. Identify specific constraints of the root module and child modules.
4. Check whether the module actually needs that restriction or if the constraint is overly tight.
5. Upgrade or choose a module version with compatible requirements.
6. If upgrading is not possible, split the root module or deployment boundary if architecture permits.
7. Run `init` and `validate` again after adjusting.

Do not edit the lock file to force Terraform to use a provider version outside the constraints. The lock file cannot resolve logical conflicts between modules.

## 19. Common anti-patterns

| Anti-pattern | Issue | Improvement |
|---|---|---|
| No provider constraints | Can select versions outside tested scope | Declare suitable minimum and upper bounds |
| Using `= x.y.z` in every child module | Makes modules hard to compose with others | Declare the minimum needed; let the root module control further |
| Using `~> 5.0.0` when wanting all 5.x | Accidentally restricts to the 5.0.x branch | Use `~> 5.0` if that is the goal |
| Not committing the lock file | Runners can pick different providers | Commit the root module's `.terraform.lock.hcl` |
| Using a Git branch for production | Source can change without changing HCL | Pin an immutable tag or commit SHA |
| Confusing the provider lock file with modules | Module sources are not locked by this lock file | Pin Registry module version or Git ref |
| Running `init -upgrade` casually | Many dependencies can change at once | Scope upgrades and review the diff |
| Broad constraints without testing | Syntactically valid versions are unverified | Publish a compatibility matrix |
| Keeping old constraints after a module supports newer versions | Users are blocked from upgrading unnecessarily | Update constraints alongside testing |
| Skipping plan review after upgrade | Unexpected replace/delete actions may be missed | Review plan in an appropriate environment |

## 20. Constraint selection checklist

Before publishing a module or changing dependencies, check:

**Terraform CLI**

- Does the minimum version reflect the features the module uses?
- Do runners and development machines use a CLI within the supported range?
- Is testing performed when upgrading CLI minor/major versions?

**Provider**

- Is the source address clear with its namespace?
- Does the minimum version cover the schema the module needs?
- Does any upper bound have a specific compatibility reason?
- Do root and child modules have intersecting constraints?
- Has the lock file been committed and updated intentionally?
- Do checksums support the platforms CI and developers need?

**Module**

- Do Registry modules declare version constraints?
- Do Git sources pin immutable refs?
- Are breaking changes published in the changelog?
- Do consumers know how to upgrade and migrate?
- Are tests run against versions in the support matrix?

**Upgrades**

- Has the changelog been read?
- Has the lock file diff been reviewed?
- Does the plan show any replace/delete changes?
- Do policies and tests pass?
- Have dev/staging been checked before production?

## 21. Complete version configuration example

Example root module using Terraform CLI 1.6 or later, AWS provider in major 5, and a network module in major 1:

~~~hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.40.0, < 6.0.0"
    }
  }
}

provider "aws" {
  region = "ap-southeast-1"
}

module "network" {
  source  = "app.terraform.io/acme/network/aws"
  version = ">= 1.4.0, < 2.0.0"

  name     = "application"
  vpc_cidr = "10.210.0.0/16"
}
~~~

Another child module might require AWS provider 5.50.0 or later. In that case, the root module must adjust its lower bound to at least 5.50.0 so the constraint intersection still exists.

After running `terraform init`, the lock file records the specific selected provider version. When upgrading the module, module constraints are resolved against the Registry; when upgrading the provider, the provider lock file is updated according to constraints.

This is a structural example. Versions and registry addresses should be replaced with versions tested and published by your organization.

## 22. Takeaways

Version constraints define the set of allowed versions, while the provider lock file records the specific selected version and checksums for package verification. `required_version` controls the Terraform CLI; `required_providers.version` controls providers; `module.version` applies to Registry modules; Git modules use `ref` in the source URL.

Understand the `~>` operator accurately, combine constraints from root and child modules, avoid unnecessarily pinning patch versions in reusable modules, and commit the root module's lock file. For Registry modules, pin version constraints; for Git sources, use immutable tags or commit SHAs. For every upgrade, read release notes, update dependencies intentionally, review the lock file, run validation/tests, and inspect the plan before deploying.
