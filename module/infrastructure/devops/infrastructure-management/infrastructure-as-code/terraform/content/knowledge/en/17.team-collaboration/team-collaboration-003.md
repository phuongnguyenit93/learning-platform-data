# Synchronizing Terraform, Provider, and Lock File Versions Across Team Members

When multiple people develop the same Terraform repository, they need to run compatible tool and dependency versions. If a personal machine uses one Terraform CLI version, CI uses another, or each person picks the latest provider version, the same configuration can produce different format, validate, and plan results.

Terraform has multiple version layers to manage separately: the Terraform CLI version, provider versions, and called module versions. `.terraform.lock.hcl` helps synchronize provider selections, but it does not lock the Terraform CLI version or module versions. To achieve reproducible results, teams need clear conventions for all three layers, store the lock file in Git, and use the same `init` workflow on both developer workstations and CI.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish Terraform CLI, provider, and module versions.
- Use `required_version` and version management tools to synchronize the Terraform CLI.
- Declare `required_providers` and understand version constraints.
- Explain what `.terraform.lock.hcl` stores and what it does not store.
- Use `terraform init` to install dependencies according to the current lock file.
- Use `terraform init -upgrade` in a controlled upgrade change.
- Use `-lockfile=readonly` in CI to prevent unexpected lock file modifications.
- Prepare checksums for multiple platforms using `terraform providers lock`.
- Resolve lock file conflicts and dependency changes in pull requests.
- Synchronize workflows across developer workstations, CI, and deployment environments.

## 2. Three Version Layers to Synchronize

### 2.1. Terraform CLI

The Terraform CLI is the program that executes `init`, `fmt`, `validate`, `plan`, `apply`, and state management commands. The CLI version affects supported syntax, planning behavior, formatter output, and how Terraform interacts with providers.

A root module can declare CLI constraints inside the `terraform` block:

```hcl
terraform {
  required_version = ">= 1.8.0, < 2.0.0"
}
```

`required_version` checks whether the running CLI version satisfies the constraint. It does not automatically install or switch Terraform versions. Team members and CI still need to install the right version per repository conventions.

### 2.2. Providers

Providers are plugins that communicate with platforms such as AWS, Azure, Google Cloud, or SaaS systems. The provider version determines resource/data source schemas, how data is read, planning behavior, and API calls.

Declare provider dependencies in `required_providers`:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

The constraint above permits compatible versions within the 5.x branch following pessimistic constraint rules. The actual selected provider version is recorded in the root module's `.terraform.lock.hcl`.

### 2.3. Modules

Modules package Terraform configurations for reuse. Registry modules can declare version constraints in the `module` block; Git modules are typically selected by tag or commit reference.

```hcl
module "network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "5.8.1"

  name = "application"
  cidr = "10.40.0.0/16"
}
```

Module versions are not locked in `.terraform.lock.hcl`. To synchronize modules, teams must declare explicit versions for registry modules or stable refs for Git sources.

### 2.4. Comparison Table

| Component | Control mechanism | Where selection is recorded |
|---|---|---|
| Terraform CLI | `required_version` and tool/version manager or CI image | Team tool config file, CI workflow, or image tag/digest |
| Provider | `required_providers` version constraint | Root module's `.terraform.lock.hcl` |
| Registry module | `version` in the `module` block | `module` block in HCL |
| Git module | Tag or commit in the `source` reference | `module` block in HCL |

Do not rely on one mechanism to cover everything. The provider lock file does not guarantee all team members run the same Terraform CLI or the same module revision.

## 3. Synchronizing the Terraform CLI Version

### 3.1. A Constraint Is Not an Installer

Example:

```hcl
terraform {
  required_version = "~> 1.9.0"
}
```

This constraint permits a range of Terraform 1.9 versions following the `~>` rule. If a team member runs a CLI outside this range, Terraform reports an error requesting a compatible version.

The team should agree on:

- Minimum supported version.
- Exact version used in CI.
- How team members install and switch versions on personal machines.
- Process for upgrading the CLI and re-checking formatter, validate, and plan.

### 3.2. Using Version Managers or Tool Config Files

You can choose a version manager such as `tfenv`, `asdf`, or `mise`, depending on team standards. For example, with a repository using `tfenv`, `.terraform-version` can specify the desired CLI version:

```text
1.9.8
```

Other tools may use files like `.tool-versions` or `mise.toml`. These are conventions of the tool manager, not files read directly by the Terraform CLI. Document the supported tool in the README and provide corresponding installation instructions.

### 3.3. Specifying the Version in CI

CI should install the exact agreed version rather than always using `latest`. GitHub Actions example:

```yaml
- name: Setup Terraform
  uses: hashicorp/setup-terraform@v3
  with:
    terraform_version: 1.9.8
```

Version `1.9.8` is only an example. In a real repository, pick a tested version aligned with the version manager file and `required_version`. For strict software supply chain requirements, also pin actions by commit SHA or use a controlled runner/container image.

### 3.4. Verifying the Running Version

```bash
terraform version
```

This command displays the Terraform CLI version and platform information. Run it on developer machines and in CI when investigating issues that appear only in one environment.

Do not trust version info in the README if the actual workflow installs a different version. CI logs should clearly show the installed version so reviewers can cross-check it.

## 4. Declaring Provider Version Constraints

### 4.1. `required_providers`

Provider dependencies are declared in the `terraform` block, commonly in `versions.tf` or an equivalent file:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.20.0, < 6.0.0"
    }

    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}
```

`source` specifies the provider address in the registry. `version` specifies allowed versions. Terraform aggregates constraints from the root module and child modules; if no version satisfies all constraints, `init` fails with a dependency resolution error.

### 4.2. Understanding Constraint Operators

| Constraint | General meaning |
|---|---|
| `= 5.20.0` | Accepts only exact version 5.20.0 |
| `>= 5.20.0` | Accepts 5.20.0 and above |
| `> 5.20.0` | Accepts versions greater than 5.20.0 |
| `< 6.0.0` | Accepts only versions lower than 6.0.0 |
| `~> 5.0` | Accepts compatible versions within the 5.x branch |
| `~> 5.20.0` | Accepts versions from 5.20.0 up to below 5.21.0 |

Constraints that are too broad may permit newer versions with altered behavior. Constraints that are too tight can make patch updates difficult. Choose ranges based on compatibility, update policies, and the team's testing capacity.

### 4.3. How Constraints and the Lock File Work Together

Constraints describe the set of permitted versions. The lock file records the specific provider version chosen from that set along with checksums.

For example, constraint `~> 5.0` allows many 5.x provider versions; the lock file may pin the current selection at `5.31.0`. When another team member runs `terraform init` with the committed lock file, Terraform uses the locked version as long as it still satisfies the constraint.

If constraints change and the locked version no longer satisfies them, Terraform must re-resolve dependencies and update the lock file via the `init` process. Do not manually edit versions in the lock file to force dependencies.

## 5. Understanding `.terraform.lock.hcl`

### 5.1. What Information Does the Lock File Store?

Abbreviated example:

```hcl
provider "registry.terraform.io/hashicorp/aws" {
  version     = "5.31.0"
  constraints = ">= 5.20.0, < 6.0.0"
  hashes = [
    "h1:example-checksum-value",
    "zh:example-package-checksum-value",
  ]
}
```

This is an illustrative structural example; actual checksums are generated and verified by Terraform. The lock file records the provider source, selected version, constraints applied at selection time, and hashes used to verify packages.

When `terraform init` installs providers, Terraform verifies downloaded packages against the locked checksums. This helps detect packages that do not match the team-approved dependency.

### 5.2. What Does the Lock File Not Store?

`.terraform.lock.hcl` is not a snapshot of the entire environment. It does not lock:

- Terraform CLI version.
- Registry or Git module versions.
- Input variables, tfvars, or environment values.
- State, backend configuration, or workspace.
- Credentials and cloud access permissions.
- OS or CI tool versions.

Teams must control these factors using dedicated conventions and tools.

### 5.3. Lock Files Belong to Root Modules

Lock files are generated and used within a root module. If a repository has multiple independent root modules, each directory can have its own `.terraform.lock.hcl` because provider dependencies and version selections may differ.

Child modules called by a root module do not use their own lock files to dictate provider selection for the root's `init`. The root module manages the provider selection used in the deployed configuration.

### 5.4. Should You Commit the Lock File?

For deployed root modules, `.terraform.lock.hcl` should normally be committed. This ensures team members, CI, and deployment environments use the same reviewed provider selections.

When adding a new provider or upgrading a provider, lock file changes are part of the pull request. Reviewers should inspect both the new version, checksums, and the resulting plan.

## 6. Initializing from the Current Lock File

### 6.1. Default `terraform init`

In a root module that already has a lock file:

```bash
terraform init
```

Terraform downloads required providers and modules. For providers already recorded in the lock file that still satisfy constraints, Terraform uses the locked version rather than automatically picking a newer one.

If a new unlocked provider is present, Terraform selects a version satisfying constraints and updates the lock file. Therefore, adding a provider for the first time creates a `.terraform.lock.hcl` diff that must be reviewed and committed.

### 6.2. Using `-lockfile=readonly`

In CI or environments permitted only to install already-committed dependencies, use:

```bash
terraform init -lockfile=readonly
```

This option instructs Terraform not to write modifications to the dependency lock file. If provider selections need to be added or updated while the lock file is read-only, `init` fails instead of silently editing the file.

This is a useful way to catch pull requests that forgot to commit the lock file after adding a provider or changing constraints. Do not use `-lockfile=readonly` during intentional dependency upgrade steps.

### 6.3. Initializing Without a Remote Backend

For jobs that only validate configurations, you can initialize providers/modules without configuring the remote backend:

```bash
terraform init -backend=false -lockfile=readonly
```

This command still downloads dependencies. It does not check plans against production state and does not replace regular `init` in deployment pipelines.

## 7. Controlled Provider Upgrades

### 7.1. When Is `terraform init -upgrade` Needed?

`terraform init -upgrade` tells Terraform to disregard existing provider/module selections in the lock/cache within the upgrade scope and select the latest versions matching current constraints. The lock file may be updated.

```bash
terraform init -upgrade
```

Do not run this command automatically in every CI run. If every pipeline auto-upgrades dependencies, two runs on the same commit at different times could use different provider versions within the constraint bounds.

### 7.2. Provider Upgrade Workflow

1. Create a separate branch for the dependency change.
2. Confirm constraints in `required_providers` and `required_version`.
3. Read provider release notes, breaking changes, and migration guides.
4. Run `terraform init -upgrade` in each relevant root module.
5. Review the `.terraform.lock.hcl` diff and confirm version/checksum changes are intentional.
6. Run `terraform fmt -check`, `terraform validate`, and module checks.
7. Generate a plan in the appropriate environment and read all updates/replacements/destroys.
8. Update documentation, examples, and upgrade notes if behavior changes.
9. Commit the lock file together with constraint changes and related HCL code.

### 7.3. Upgrading One or Multiple Providers?

`terraform init -upgrade` can update multiple providers within the root module's constraints as well as module sources according to upgrade rules. If you want smaller, easier-to-review changes, consider adjusting constraints or batching upgrades by dependency, while still verifying the entire dependency graph.

Do not hand-edit the lock file to change a single version without running `init` and verifying packages. Terraform needs to verify checksums and compatibility with existing constraints.

### 7.4. Downgrading a Provider

If a new version causes issues, the team can revert to an earlier provider version by adjusting constraints appropriately and running `init` to re-select the version. Afterward, review the lock file and plan.

Do not merely revert the lock file while ignoring accompanying constraints or HCL changes. Newer providers may have required new schemas or syntax; confirm the configuration remains compatible with the selected provider.

## 8. Synchronizing Checksums Across Platforms

### 8.1. Why Are Multiple Platform Hashes Needed?

Provider packages are distributed by operating system and CPU architecture—for example, Linux AMD64, Windows AMD64, or macOS ARM64. A lock file generated on one machine may lack checksums for the platform used by CI or another colleague.

When someone runs `init` on a platform without a recorded hash, Terraform may need to update the lock file or fail to verify packages from certain distribution sources. This easily creates lock file diffs that appear only on a single team member's machine.

### 8.2. Generating Checksums for Target Platforms

Use `terraform providers lock` to retrieve and record checksums for the platforms that need support:

```bash
terraform providers lock \
  -platform=linux_amd64 \
  -platform=windows_amd64 \
  -platform=darwin_arm64
```

The example above prepares checksums for Linux AMD64, Windows AMD64, and macOS ARM64. Choose the list based on the team's actual developer machines and CI runners.

The command updates `.terraform.lock.hcl`; review and commit the changes. It does not install the Terraform CLI for those platforms and does not lock module versions.

### 8.3. Platforms and Provider Sources

Checksums can be verified against metadata provided by the registry or configured mirrors. For private providers or internal mirrors, ensure the package distribution process has trustworthy provenance and checksums.

Do not insert fake hashes or copy hashes from an unverified package. If a provider does not supply checksums for a target platform, follow the organization's signing/verification and mirror procedures.

## 9. Synchronizing Module Versions

### 9.1. Registry Modules

When calling a module from a registry, declare `version` to specify the version range:

```hcl
module "network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "~> 5.8.0"
}
```

Terraform selects a module version satisfying the constraint during `init`. Module versions are not recorded in `.terraform.lock.hcl`, so source code must explicitly state the desired constraint.

### 9.2. Git Modules

For Git sources, use a stable ref:

```hcl
module "network" {
  source = "git::https://example.com/platform/terraform-network.git?ref=v2.4.1"
}
```

You can use immutable tags per repository policy or commit SHAs. Avoid using branches such as `main` for production deployments if the branch can change without creating an explicit revision.

### 9.3. Upgrading Modules

When upgrading a module, review its changelog, input/output contract, moved blocks, provider constraints, and examples. After changing the version/ref, run `init` to download the new module, then validate and plan.

Do not assume the provider lock file freezes modules. Module sources/versions must be reviewed directly in HCL.

## 10. Resolving Lock File Conflicts in Git

### 10.1. Why Do Conflicts Occur?

Conflicts can happen when two branches add providers, upgrade the same provider to different versions, or introduce incompatible constraints. Because the lock file is auto-generated, arbitrarily picking one side can discard the other branch's dependency selections.

### 10.2. Resolution Workflow

1. Identify the HCL changes in both branches: provider sources, version constraints, and module dependencies.
2. Agree on the final constraints and provider versions to support.
3. Do not leave conflict markers or merge checksums by guessing.
4. In the root module with source conflicts resolved, run `terraform init -upgrade` so Terraform recalculates provider selections per the agreed constraints.
5. If platform hashes are needed, run `terraform providers lock` for all target platforms.
6. Review the new lock file and verify it contains only the required providers.
7. Run readonly `init`, `validate`, and `plan` after committing the lock file.

If the goal is to preserve already-locked versions rather than upgrading dependencies, resolve source conflicts according to the reviewed choices and run regular `init` to verify. Do not blindly upgrade every provider just to make conflicts go away.

### 10.3. Never Commit Lock Files with Conflict Markers

Markers such as `<<<<<<<`, `=======`, and `>>>>>>>` render the HCL file invalid. Before committing, confirm the lock file parses via `terraform init` and contains no remaining conflict markers.

## 11. Plugin Cache and Working Directory

### 11.1. Provider Plugin Cache

Terraform can use a plugin cache to avoid re-downloading provider packages on the same machine or runner. For example, configure the `TF_PLUGIN_CACHE_DIR` environment variable to point to a cache directory:

```bash
# Example on a Unix environment
export TF_PLUGIN_CACHE_DIR="$HOME/.terraform.d/plugin-cache"
```

The cache only reuses downloaded packages. It does not replace `required_providers`, `.terraform.lock.hcl`, or checksum verification. Two machines with different caches still need the same constraints and lock file to select the same provider version.

### 11.2. Do Not Commit `.terraform/`

The `.terraform/` directory contains working data such as installed providers, downloaded modules, and backend metadata. This is local data and should not be committed to Git.

Do not confuse `.terraform/` with `.terraform.lock.hcl`: the working directory is typically ignored, while the lock file is typically version-controlled.

### 11.3. Cache Is Not the Source of Truth

If a cache becomes corrupted or holds an unwanted package, you can clear the cache per tool guidance and re-run `init`. Do not delete the lock file just to fix a cache error; first determine whether the issue lies in the package, checksum, registry, access permissions, or constraints.

## 12. Team Synchronization Workflow

A unified workflow may include:

1. Clone the repository and install the Terraform CLI version documented in the README/tool version file.
2. Confirm `terraform version` satisfies `required_version`.
3. Run `terraform init` to install providers/modules according to the committed lock file.
4. Do not run `-upgrade` unless performing a dependency upgrade change.
5. Run fmt and validate before committing.
6. If adding a provider or changing constraints, review the updated lock file.
7. Open a pull request containing HCL, lock file, and notes on version changes.
8. CI installs the same Terraform CLI and runs `terraform init -lockfile=readonly` for routine checks.
9. CI jobs check independent root modules using their respective lock files.
10. When upgrading, generate a plan and review provider impacts before merging.

## 13. Example CI Pipeline

GitHub Actions example for one root module:

```yaml
name: Terraform validation

on:
  pull_request:
  push:
    branches: [main]

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Setup Terraform
        uses: hashicorp/setup-terraform@v3
        with:
          terraform_version: 1.9.8

      - name: Show Terraform version
        run: terraform version

      - name: Check formatting
        run: terraform fmt -check -diff -recursive

      - name: Initialize with committed lock file
        run: terraform init -backend=false -lockfile=readonly

      - name: Validate
        run: terraform validate
```

Action and Terraform versions in the example should be replaced according to repository policy. With multiple root modules, add jobs or a matrix to init/validate each directory. Each root module has its own lock file and must be checked in the right working directory.

### 13.1. CI for Provider Upgrade Pull Requests

An upgrade pull request can have a dedicated step running `terraform init -upgrade` in an upgrade environment, then saving the lock file diff for review. Once the lock file is updated and committed, regular validation pipelines switch back to `-lockfile=readonly`.

Do not allow routine validation jobs to both validate and auto-upgrade providers, as doing so allows CI to alter dependencies outside the commit under review.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking the lock file locks the Terraform CLI | Local machines and CI can still run different CLIs | Use `required_version` and pin CLI in tool manager/CI |
| Not committing `.terraform.lock.hcl` | Team members may select different provider versions | Commit the lock file for each root module |
| Ignoring the lock file | Each `init` may resolve different dependencies | Remove the ignore pattern and add the lock file to Git |
| Running `init -upgrade` in all CI runs | Dependencies vary depending on run time | Only upgrade in a separate PR |
| Editing the lock file manually | Versions/hashes may mismatch packages | Use `terraform init` and `providers lock` to regenerate |
| Using overly broad constraints | Newer providers may alter behavior | Choose constraints based on compatibility and release policy |
| Using mutable Git module branches | Same HCL commit can download different module sources | Pin tags or stable commits |
| Keeping hashes only for a personal machine | CI platforms may lack checksums | Use `terraform providers lock -platform` for target platforms |
| Confusing plugin cache with lock file | Different caches cause dependency confusion | Treat the lock file as the selection source; cache only speeds up downloads |
| Using different CLI versions across environments | Formatter, validate, or plan may differ | Synchronize local and CI CLIs |
| Using `-lockfile=readonly` during an upgrade step | `init` cannot write new selections | Use writable mode in upgrade PRs; readonly for routine checks |

## 15. Overall Version Upgrade Workflow

When upgrading the Terraform CLI or providers, follow this order:

1. Identify the component to upgrade: CLI, provider, or module.
2. Read release notes and check compatibility requirements.
3. Update tool version, `required_version`, provider constraints, or module version/ref accordingly.
4. Create a separate branch and clearly state the upgrade scope.
5. Install the target CLI; verify with `terraform version`.
6. Run the appropriate `init`: regular to keep current locks, or `-upgrade` when intentionally upgrading providers/modules.
7. Generate platform hashes if the repository needs to support additional OSes/architectures.
8. Review the lock file, source references, and HCL diff.
9. Run fmt, validate, tests, and plan.
10. Evaluate replacements, updates, destroys, API behavior, and costs.
11. Merge after reviewer approval and after CI succeeds using readonly lock file mode.
12. Announce the new version and instruct team members to sync their environments.

## 16. Review Checklist

- [ ] Terraform CLI version is documented and consistent between local and CI.
- [ ] `required_version` reflects the tested range.
- [ ] `required_providers` declares exact sources and constraints.
- [ ] `.terraform.lock.hcl` for each root module is committed.
- [ ] Lock files contain no conflict markers or manual checksum edits.
- [ ] CI uses the pinned CLI version and `init -lockfile=readonly` in routine checks.
- [ ] Provider upgrades are performed in dedicated changes with lock diff review.
- [ ] Registry modules have version constraints; Git modules have stable refs.
- [ ] Lock files include checksums for supported platforms.
- [ ] Plugin cache is not used as a substitute for lock files.
- [ ] Independent root modules are initialized and validated in their own directories.
- [ ] Post-upgrade plans are reviewed, especially replacements and destroys.
- [ ] README guides team members on installing the right CLI and syncing dependencies.

## 17. Self-Assessment Questions

1. How do Terraform CLI, provider, and module versions differ?
2. Does `required_version` automatically install the Terraform version?
3. How do `required_providers` constraints and `.terraform.lock.hcl` work together?
4. What information does the lock file record, and which components does it not lock?
5. Why should each root module's lock file be committed?
6. How does default `terraform init` differ from `terraform init -upgrade`?
7. What issue does `-lockfile=readonly` help CI detect?
8. When should `terraform providers lock -platform` be used?
9. Why does the plugin cache not replace the dependency lock file?
10. How do you resolve a lock file conflict without merging checksums by guessing?

You are ready to collaborate on Terraform when you can properly specify CLI, provider, and module versions, synchronize provider selections through committed lock files, and perform tested upgrades across both developer workstations and CI.
