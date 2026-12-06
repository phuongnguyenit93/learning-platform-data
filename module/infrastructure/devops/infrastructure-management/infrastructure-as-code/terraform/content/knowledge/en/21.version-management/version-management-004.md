# Distinguishing provider locking from module version pinning

Terraform uses both providers and modules to build infrastructure, but these two dependency types are versioned through different mechanisms. A provider is a plugin that communicates with the target platform; Terraform records the selected provider version and package checksums in `.terraform.lock.hcl`. A module is a reusable set of configuration; module versions from a Registry are constrained via the `version` attribute in the `module` block, while modules fetched from Git are typically pinned using a ref or commit.

The key point is that `.terraform.lock.hcl` locks provider selections, not module versions. A configuration can keep the same provider lock file while still downloading a newer module version if the module version constraint allows it. Conversely, pinning a module to a single version does not mean providers are locked. For reproducible deployments, both dependency layers must be managed separately.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, version management directly affects plan reproducibility, resource schema compatibility, and upgrade safety. This lesson belongs to the **Version Management** chapter and covers distinguishing provider locking from module pinning, choosing appropriate constraints, and controlling dependency updates across teams and CI/CD.

## 1. Providers and modules are two different types of dependencies

Providers and modules serve distinct roles:

| Component | Role | Example |
|---|---|---|
| Terraform CLI | Parses HCL, builds the dependency graph, creates plans, and executes changes | Terraform 1.x |
| Provider | Provides resources, data sources, and platform API communication | `hashicorp/aws`, `hashicorp/azurerm` |
| Module | Packages resources, inputs, outputs, and configuration logic for reuse | VPC module, database module, web service module |

Providers determine how Terraform understands resource schemas and communicates with cloud provider APIs. A new provider version can add attributes, change validation, fix bugs, or alter behavior for certain resources.

Modules supply Terraform configuration called from a root module. Upgrading a module can change resource blocks, default inputs, output contracts, provider constraints, or internal module dependencies.

Therefore, when reviewing dependencies, two separate questions must be answered:

- Which provider was selected, which version is in use, and do the packages have valid checksums?
- Which module is called, where is its source, and which version or revision is used?

A single mechanism cannot answer both questions.

## 2. Locking provider versions with required_providers and .terraform.lock.hcl

### 2.1. Declaring provider source and version constraints

A root module declares required providers in the `terraform.required_providers` block:

```hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0.0, < 6.0.0"
    }
  }
}
```

In this example:

- `aws` is the local name the configuration uses to reference the provider.
- `hashicorp/aws` is the source address on the Terraform Registry.
- `version` is the constraint defining the accepted version range.
- `required_version` restricts which Terraform CLI versions can run the configuration.

Provider source address and version constraint have different meanings. The source address specifies which provider to download; the constraint restricts compatible versions Terraform is allowed to select.

Child modules should also declare `required_providers` for the providers they use. Constraints across the root module and child modules are combined so Terraform picks one version satisfying all requirements. Consequently, a module requiring a newer provider than the root module allows can cause initialization to fail.

### 2.2. Version constraints define the allowed range

Common constraint forms:

| Constraint | Meaning |
|---|---|
| `>= 5.0.0` | Allows versions from 5.0.0 upward |
| `< 6.0.0` | Disallows versions 6.0.0 and above |
| `>= 5.0.0, < 6.0.0` | Allows versions from 5.0.0 up to before 6.0.0 |
| `= 5.8.1` | Allows only version 5.8.1 |
| `~> 5.8` | Allows from 5.8.0 up to before 6.0.0 |
| `~> 5.8.1` | Allows from 5.8.1 up to before 5.9.0 |

The pessimistic constraint operator `~>` allows updates within a defined scope. The number of version components affects the upper bound: `~> 5.8` is broader than `~> 5.8.1`.

For providers used in production, constraints should be tight enough to prevent unexpected upgrades while still leaving a path for patches and compatible updates. Avoid defaulting to overly wide constraints if the team does not have an upgrade testing workflow.

### 2.3. Role of .terraform.lock.hcl

After running `terraform init`, Terraform selects provider versions matching constraints and records those selections in `.terraform.lock.hcl` at the root module.

The lock file stores details such as:

- Provider source address.
- Selected provider version.
- Version constraints applied during selection.
- Verified hashes/checksums of provider packages.

For example, a configuration may declare a range `>= 5.0.0, < 6.0.0`, while the lock file records one specific version Terraform picked. When someone else runs `init` with the same lock file, Terraform uses the locked version if it still satisfies constraints and the package has a matching checksum.

The lock file does not replace version constraints. Constraints describe accepted versions; the lock file records the specific version chosen in the current configuration.

### 2.4. Committing the lock file to Git

`.terraform.lock.hcl` should be committed alongside the root module source code so development machines and pipelines share provider selections.

Do not:

- Delete the lock file on every CI run.
- Manually edit versions or hashes.
- Omit the lock file from the repository just because Terraform can regenerate it.
- Reuse a lock file from another project without reviewing sources and constraints.
- Treat the lock file as a place to store credentials or provider configuration.

When the lock file is deleted, Terraform can pick a different provider version within the constraint range on the next `init`. This can make plan results differ between local machines and pipelines.

The lock file does not contain cloud passwords, access keys, or state contents. It contains dependency metadata and checksums to verify provider package integrity.

## 3. What do hashes in the provider lock file protect against?

Providers are downloaded as OS- and architecture-specific packages. Terraform stores verified checksums to ensure installed packages match accepted packages.

Hashes detect when a downloaded package does not match the recorded contents. This is an integrity protection layer for dependencies, not a signature replacing the entire release-source control process.

Key points to understand:

- A provider can have multiple packages for different platforms.
- The lock file can contain multiple checksums corresponding to packages/platforms.
- When a team uses multiple operating systems or architectures across development and CI, prepare checksums for those platforms.
- Do not fabricate or guess hashes; let Terraform fetch and verify checksums from trusted sources.
- Do not edit hashes to make an unknown package pass.

Checksums for multiple platforms can be prepared with:

```shell
terraform providers lock \
  -platform=linux_amd64 \
  -platform=darwin_arm64 \
  -platform=windows_amd64
```

This command updates the lock file with checksum info for the requested platforms. Review the lock file diff and commit changes intentionally.

## 4. Controlled provider upgrades

### 4.1. Normal init

When running:

```shell
terraform init
```

Terraform reads the lock file and constraints, then installs the locked provider version if still valid. If no lock file exists yet, Terraform picks a version matching the constraint and creates a new lock file.

This is the standard initialization on development machines and pipelines. If the repository already has a lock file, there is no need to ask Terraform to look for newer versions on every run.

### 4.2. Using -upgrade for intentional updates

When you want to update providers to newer versions that still satisfy constraints, use:

```shell
terraform init -upgrade
```

The `-upgrade` option tells Terraform to ignore locked provider selections when looking for the newest version matching current constraints. It can update the lock file and can also update module dependencies according to declared constraints/sources.

Therefore, do not use `-upgrade` as a default step in every deployment pipeline. Run it in a dedicated dependency upgrade branch, review the lock file diff, inspect module changes, and generate a plan to evaluate impact.

If you want to upgrade a provider to a new version that current constraints do not allow, update the constraint intentionally. Do not widen constraints merely to make `init` succeed without checking compatibility.

### 4.3. Using lockfile readonly in CI

Pipelines that only deploy reviewed dependencies can run:

```shell
terraform init -lockfile=readonly
```

The `-lockfile=readonly` option instructs Terraform not to write changes to the dependency lock file. If the lock file is missing or does not match declared dependencies, `init` fails instead of silently updating selections.

This helps catch repositories that forgot to update their lock file before running `plan`/`apply`. Teams should prepare the lock file for CI platforms and maintain a separate pull request workflow for lock file updates.

## 5. Pinning module versions from the Terraform Registry

Modules from the Terraform Registry can declare versions in the `module` block via the `version` attribute.

Example:

```hcl
module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "5.8.1"

  name = "production"
  cidr = "10.40.0.0/16"
}
```

In this example, the module is fetched from the Registry and constraint `5.8.1` selects the matching version per Terraform Registry version constraint syntax. To accept strictly one version, you can write explicitly:

```hcl
module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "= 5.8.1"

  name = "production"
  cidr = "10.40.0.0/16"
}
```

With Registry modules, ranges can be used such as:

```hcl
module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "~> 5.8"

  name = "production"
  cidr = "10.40.0.0/16"
}
```

This range allows compatible releases within the defined bounds. During `init`, Terraform picks a version matching the constraint. If the team wants stable deployment results across `init` runs, pin the exact tested module version.

### 5.1. Module versions are not stored in the provider lock file

This is a core distinction:

- `.terraform.lock.hcl` records provider selections and provider checksums.
- The `version` attribute in the `module` block constrains Registry module versions.
- Terraform does not write Registry module versions into `.terraform.lock.hcl` the way it locks providers.

Thus, committing the lock file does not mean all modules are pinned. If a module uses a broad constraint such as `~> 5.0`, running `init` with `-upgrade` can select a newer module version that still falls inside the allowed range.

For stable module management, set explicit version constraints in `module` blocks and review sources/versions whenever they change.

### 5.2. Updating Registry modules

When you want to upgrade a module, change the version constraint in the `module` block to the target version, for example:

```hcl
module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "= 5.9.0"

  name = "production"
  cidr = "10.40.0.0/16"
}
```

Then run `init` to download the selected module version:

```shell
terraform init
```

Read the module's changelog and documentation between the old and new versions. Check whether inputs were renamed or removed, whether outputs changed, whether resources are replaced, or whether provider requirements increased.

Do not upgrade a module based solely on version numbers. A new release can contain breaking changes, changed defaults, or different provider version requirements.

## 6. Pinning modules from Git and other sources

Not all modules come from a Registry. Terraform supports module sources from Git, HTTP archives, object storage, and local paths. How versions are pinned depends on the source type.

### 6.1. Git tags or commit refs

Git module example:

```hcl
module "network" {
  source = "git::https://github.com/example-org/terraform-modules.git//modules/network?ref=v2.4.1"

  name = "production-network"
}
```

The `ref` query parameter selects the branch, tag, or commit that the Git source will check out. Version-named tags are readable and convenient for release management, though tags can be moved if the repository permits modifying tags.

To pin contents as precisely as possible, use a commit SHA:

```hcl
module "network" {
  source = "git::https://github.com/example-org/terraform-modules.git//modules/network?ref=8f3c2d1a4b5e6f708192a3b4c5d6e7f8091a2b3c"

  name = "production-network"
}
```

A commit SHA identifies one specific repository revision. When strict reproducibility is required, this is clearer than a branch that can continue changing.

### 6.2. Branches are not stable pins

Example:

```hcl
module "network" {
  source = "git::https://github.com/example-org/terraform-modules.git//modules/network?ref=main"
}
```

The `main` branch can point to different commits over time. Two `init` runs at different times can download different module contents even though the root module code did not change.

Branches suit active tracking of continuous changes, such as internal development. For production deployments, use managed release tags or reviewed commit SHAs.

### 6.3. Local module sources

Local modules are usually called via a path:

```hcl
module "network" {
  source = "./modules/network"
}
```

Local paths do not use the `version` attribute. Module contents come from the source tree at the current checkout. Therefore, the module version is tied to the commit or revision of the repository holding both the root module and local module.

For reproducibility, track commits across the whole repository and changes inside local module directories. You cannot pin a local module by adding a `version` attribute to the `module` block.

## 7. Comparing provider locking and module version pinning

| Criterion | Provider | Registry Module | Git Module |
|---|---|---|---|
| Dependency source | Provider source address | Module source address | Git URL and subdirectory |
| Version scope declaration | `required_providers.version` | `module.version` | `ref` query parameter |
| Selection recording mechanism | `.terraform.lock.hcl` | Version constraint in config and module download metadata | `ref` in source URL |
| Package checksum verification | Yes, in provider lock file | Not locked by provider lock file | Not locked by provider lock file |
| Strict pinning approach | Constraints and lock file | Exact version constraint | Commit SHA or immutable release tag by policy |
| Upgrade | `terraform init -upgrade` and lock file review | Update module version constraint and `init` | Update `ref`/commit |
| Common risks | Provider changes schema or behavior | Module changes resources/defaults/inputs/outputs | Branch or tag moves to different contents |

A single configuration can simultaneously have:

- The AWS provider locked to a specific version in `.terraform.lock.hcl`.
- A VPC module from the Registry pinned to a specific version in its `module` block.
- An internal module from Git pinned with a commit SHA.

All three dependencies must be reviewed separately, even though they participate together in a single `terraform plan`.

## 8. Combining version constraints and lock files in a repository

A Terraform repository should manage dependencies using a consistent convention.

Example:

```text
terraform-project/
├── versions.tf
├── providers.tf
├── main.tf
├── outputs.tf
├── .terraform.lock.hcl
└── modules/
    └── network/
```

`versions.tf` declares Terraform version and provider constraints. `module` blocks in `main.tf` declare sources and versions for Registry modules or refs for Git sources. The lock file is generated by Terraform and committed to the repository.

Example declaration:

```hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0.0, < 6.0.0"
    }
  }
}

module "network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "= 5.8.1"

  name = "application"
  cidr = "10.60.0.0/16"
}
```

In this example, the provider constraint allows a range of versions; the lock file decides the specific version currently in use. The Registry module is pinned strictly via the `version` attribute. Both mechanisms work together for dependency reproducibility without replacing each other.

### 8.1. Do not delete the lock file when changing module sources

If you only change a module source or version, do not delete `.terraform.lock.hcl`. Keep the provider lock file and review module changes independently.

If a new module requires different provider constraints, Terraform combines the new constraint with existing requirements. When no provider version satisfies all constraints, `init` reports a conflict. At that point, evaluate compatibility between the module and provider and update constraints intentionally.

### 8.2. Do not confuse .terraform with .terraform.lock.hcl

These two paths have different meanings:

| Path | Contents | Git management |
|---|---|---|
| `.terraform/` | Provider packages, downloaded modules, and local working metadata | Usually not committed |
| `.terraform.lock.hcl` | Locked provider selections and checksums | Should be committed |
| `terraform.tfstate` | Local backend state | Do not commit to shared repositories |
| `*.tfplan` | Saved plans that may contain sensitive data | Do not commit |

Do not delete `.terraform.lock.hcl` when cleaning the working directory. If you need to refresh providers or modules, run `init` with appropriate flags rather than deleting metadata and lock files indiscriminately.

## 9. Controlled dependency upgrade workflow

Upgrading providers and modules should be a reviewable change, not a side effect of every deployment.

Reference workflow:

1. **Define the goal:** whether fixing a provider bug, updating a module feature, or meeting a compatibility/security requirement.
2. **Record current versions:** inspect providers in the lock file and module versions/refs in configuration.
3. **Read release notes:** check breaking changes, deprecated inputs, resource behavior, and version requirements.
4. **Update constraints or refs:** only change the dependencies being upgraded.
5. **Run init intentionally:** use `-upgrade` when updating providers or modules within constraints; if only changing an exact module pin, a normal `init` usually suffices.
6. **Review dependency diffs:** inspect `.terraform.lock.hcl`, module sources/versions, and provider requirements.
7. **Validate and plan:** check configuration and create/update/delete/replace actions.
8. **Test in an appropriate environment:** try the new module/provider in development or staging before deploying to production.
9. **Approve changes:** tie the review to the corresponding commit and plan artifact.
10. **Deploy and monitor:** inspect outputs, logs, and resource behavior after `apply`.

Avoid upgrading multiple major providers and modules at once if unnecessary. When an error occurs after an upgrade, small, isolated changes make it clear which dependency caused the difference.

### 9.1. What to review in an upgrade pull request?

A dependency pull request should show:

- Old and new provider sources and version constraints.
- Old and new provider versions in the lock file.
- Old and new module sources and versions/refs.
- Reason for upgrading and relevant release notes.
- Input/output contract changes.
- Resource schema, default, or lifecycle changes.
- Validation, plan, and required test results.
- Impact on state, replacements, downtime, or migrations if any.

In particular, check whether the plan proposes replacing resources holding data or critical assets. A module upgrade can alter many resources even when the root module only changes a single version line.

## 10. CI/CD and dependency reproducibility

CI/CD should use the same reviewed source revision, provider lock file, and module pinning. A deployment pipeline may run:

```shell
terraform init -lockfile=readonly
terraform validate
terraform plan -out=tfplan
```

During the `init` step:

- Terraform uses locked provider versions.
- Registry modules are downloaded per version constraints in `module` blocks.
- Git modules are fetched per declared `ref`.
- The lock file is not silently modified because of the `readonly` option.

If the lock file lacks checksums for the CI runner platform, update the lock file beforehand in a pull request using the appropriate command, such as `terraform providers lock` with the relevant platforms. Do not work around it by removing the lock file from the repository.

The `apply` step should use the reviewed plan artifact per the team's deployment process. Locking dependencies makes plan results more stable, though it does not by itself guarantee all external factors are immutable. Data sources can return different data over time; cloud APIs, remote state, credentials, environment variables, and backend configurations can also affect outcomes.

Therefore, to reproduce a deployment, record the commit, lock file, module refs, input variables, Terraform CLI version, backend/workspace, and plan artifact under appropriate security policies.

## 11. Common errors in version management

| Symptom | Common cause | Resolution |
|---|---|---|
| Provider upgraded unexpectedly | Lock file was deleted or `init` ran with `-upgrade` | Restore the reviewed lock file and control upgrades |
| `init` reports no matching provider version | Constraints from root and child modules conflict | Inspect all `required_providers` and pick a compatible range |
| Registry module changes after `init` | Module uses a broad constraint and lacks an equivalent lock file | Pin exact version or narrow the constraint |
| Git module changes even though source did not change | Source uses a branch or movable tag | Pin a commit SHA or an immutable tag per release process |
| CI reports lock file needs updating | Lock file lacks platform checksums or mismatches dependencies | Update the lock file intentionally and commit |
| CI is not allowed to write lock file | `-lockfile=readonly` is used before the file was prepared | Update the lock file in a dependency pull request |
| Provider upgrade causes large plan changes | Provider schema or behavior changed | Read release notes, isolate the upgrade, and review each resource diff |
| Module upgrade causes resource replacement | Module changed resource arguments, defaults, or structure | Check changelog, `moved` blocks, and migration plan |
| Thinking the lock file pins modules | Misunderstanding the scope of `.terraform.lock.hcl` | Pin modules using version constraints or Git refs |
| Local module has no version | Local sources do not support the `version` attribute | Manage local modules via repository commits/revisions |

## Checklist

- [ ] Provider source addresses and version constraints are declared in `required_providers`.
- [ ] Root and child modules have compatible provider constraints.
- [ ] `.terraform.lock.hcl` is committed to the repository.
- [ ] The lock file is generated and updated by Terraform, without manually editing hashes.
- [ ] Checksums are prepared for all CI/developer platforms that must be supported.
- [ ] Provider lock files are distinguished from module version constraints.
- [ ] Registry modules have explicit sources and version constraints.
- [ ] Git modules use reviewed refs; production prefers commit SHAs or immutable tags.
- [ ] Local modules are managed via repository commits/revisions.
- [ ] `.terraform/` is not relied on as a shared dependency lock file.
- [ ] `terraform init -upgrade` is only used in intentional upgrade workflows.
- [ ] CI uses read-only lock file mode where appropriate.
- [ ] Release notes, input/output contracts, and provider compatibility have been reviewed.
- [ ] Plans have been inspected to catch unexpected replacements or changes.
- [ ] Commits, Terraform version, provider lock, and module refs are recorded for deployments.

## References

- [Terraform Dependency Lock File](https://developer.hashicorp.com/terraform/language/files/dependency-lock)
- [Terraform CLI: init](https://developer.hashicorp.com/terraform/cli/commands/init)
- [Terraform CLI: providers lock](https://developer.hashicorp.com/terraform/cli/commands/providers/lock)
- [Terraform Language: Provider Requirements](https://developer.hashicorp.com/terraform/language/providers/requirements)
- [Terraform Language: Module Blocks](https://developer.hashicorp.com/terraform/language/modules/syntax)
- [Terraform Module Sources](https://developer.hashicorp.com/terraform/language/modules/sources)
