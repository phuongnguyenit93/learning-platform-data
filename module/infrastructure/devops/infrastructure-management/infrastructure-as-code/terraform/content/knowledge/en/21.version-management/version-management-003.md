# Understanding how .terraform.lock.hcl records provider selections and checksums

A Terraform configuration declares which providers are used and which versions are allowed to be installed. However, a version range can include many different releases. If every developer machine or CI run independently picks the latest version in that range, the same HCL configuration can execute using different sets of providers.

Terraform solves this problem with a dependency lock file named `.terraform.lock.hcl`. The file records the specific provider version selected for the root module and the checksums used to verify provider packages during installation. When the file is stored alongside source code, team members and pipelines can use the same provider selection, making plans and applies much more reproducible.

This lesson explains the relationship between version constraints, locked versions, and checksums; how Terraform creates and updates the lock file; how to prepare checksums for multiple platforms; and how to integrate provider version management into review and CI/CD workflows.

## 1. Why does Terraform need a dependency lock file?

In `required_providers`, a module declares a source address and a version constraint. A constraint describes a set of accepted versions, not necessarily a single version.

Example:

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

The constraint `~> 5.0` allows versions from 5.0.0 upward but below 6.0.0. On the first initialization, Terraform finds a version matching the constraint and writes that selection to the lock file.

Suppose Terraform initially selects AWS provider 5.70.0. If a newer 5.x version is released later, subsequent initializations can still keep 5.70.0 thanks to the lock file. The team upgrades proactively when ready to inspect changes.

Without a committed lock file, different machines may pick different latest versions within the same constraint range. This increases the likelihood of differences in schemas, validation, provider behavior, or infrastructure change plans.

## 2. Distinguishing version constraints and locked versions

These two concepts complement each other:

| Concept | Where declared | Meaning |
| --- | --- | --- |
| Version constraint | `required_providers` block in HCL | Which provider versions are allowed to be used |
| Locked version | `version` attribute in `.terraform.lock.hcl` | The specific version Terraform has selected |
| Checksum | `hashes` list in the lock file | Verification digests used to validate provider packages |

For example, the constraint may allow the entire 5.x line, while the lock file locks version 5.70.0. Terraform uses the locked selection as long as it still satisfies current constraints.

If a constraint is changed to exclude the locked version, Terraform requires re-resolving the selection. If the constraint is only widened and the old version remains valid, a normal `init` command usually continues using the locked version. Use `terraform init -upgrade` when the team wants Terraform to consider newer versions within the allowed range.

The constraint remains the module's contract and must be reviewed in HCL. The lock file does not replace constraints, nor is it a place to relax version bounds.

## 3. What does the lock file record?

`.terraform.lock.hcl` is an HCL file managed by Terraform. Each `provider` block is identified by its full source address, typically in the form `hostname/namespace/type`.

Illustrative structural example:

```hcl
provider "registry.terraform.io/hashicorp/aws" {
  version     = "5.70.0"
  constraints = "~> 5.0"
  hashes = [
    "h1:<directory-content-hash>",
    "zh:<provider-package-zip-hash>",
  ]
}
```

The hash strings in the example are placeholders to explain the structure, not valid checksums to copy into a project.

A provider entry typically records:

- The provider's source address, for example `registry.terraform.io/hashicorp/aws`.
- The specific version Terraform selected.
- The constraint recorded when the version was selected.
- One or more checksums Terraform accepts for packages of that version.

The lock file does not store access keys, secrets, tokens, regions, provider configuration, resource addresses, or Terraform state contents. It also does not lock the running Terraform CLI version.

Aliases of the same provider source, such as `aws` and `aws.security`, share a single provider package version in the root module. Aliases are different provider configurations, not independent provider packages needing separate lock entries.

## 4. Source addresses identify which provider is locked

A provider's local name in configuration can be short, but the lock file uses the source address to identify the publisher and provider type.

Example:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }

    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}
```

Terraform normalizes addresses from the public Registry to their full form, such as `registry.terraform.io/hashicorp/aws` and `registry.terraform.io/hashicorp/random`. Two providers with different source addresses are two separate dependencies, even if their local names in HCL happen to match across different modules.

When switching a provider to a different namespace or hostname, Terraform treats the new source address as a different dependency. Review the new lock entry and confirm the new provider is genuinely one the organization intends to trust.

Child modules can also declare provider requirements. Terraform aggregates compatible requirements across the module tree to choose one version for each provider source in the root module. If constraints have no intersection, initialization fails rather than picking a version that violates a requirement.

## 5. Checksums verify provider packages

Providers are distributed as installation packages per OS and CPU architecture. The same provider version can have different archives for Linux, Windows, macOS, or other architectures. The lock file stores checksums so Terraform can verify whether a received package matches a trusted one.

Two common checksum prefixes are:

| Prefix | Meaning |
| --- | --- |
| `h1:` | Normalized hash of the extracted package directory contents |
| `zh:` | SHA-256 hash of the provider distribution ZIP file |

`h1` is computed over package contents using the directory hash algorithm; `zh` checks the ZIP archive. The two forms have different representations, but both help verify packages. Terraform accepts a package if its checksum matches an appropriate value already present in the lock file.

A checksum is not a version number and does not prove a provider is securely designed. It detects whether a package differs from a recorded package. Initial trust in a provider still depends on the distribution source, signature verification processes, and organizational security policies.

When installing a provider from the official Terraform Registry, Terraform can verify checksum and signature information published by the registry before recording trusted values. With a private registry or mirror, the team needs a trusted distribution source and lock file generation workflow; never accept an unfamiliar checksum simply because `init` managed to download an archive.

## 6. Why does a lock file have multiple checksums?

A single provider version can be published for many platforms, for example:

- `linux_amd64`
- `linux_arm64`
- `darwin_amd64`
- `darwin_arm64`
- `windows_amd64`

Platform-specific archives have different contents and checksums. Therefore, the lock entry for one version can contain multiple hashes. This is normal behavior and does not mean Terraform is locking multiple provider versions.

If a lock file only has checksums prepared from a Linux machine, macOS or Windows machines may not find a matching checksum for their platform's package. Preparing hashes for all platforms the team actually uses prevents installation failures when running on other machines or runners.

Not every provider publishes packages for all operating systems and architectures. Adding a platform to the lock command does not create a binary that the publisher has not released.

## 7. When does Terraform create the lock file?

Normally, `terraform init` initializes the working directory, downloads required providers/modules, and creates or updates `.terraform.lock.hcl` when needed.

First initialization:

```bash
terraform init
```

Terraform reads `required_providers` blocks, resolves matching versions, downloads packages, verifies checksums, and writes selections to the lock file. If a lock file already exists and the selection still satisfies constraints, Terraform typically reuses the locked version.

After `init`, check the diff:

```bash
git status --short
git diff -- .terraform.lock.hcl
```

The lock file is part of the project configuration and usually should be committed alongside HCL changes. The `.terraform/` directory holds local working data, does not replace the lock file, and is usually excluded from version control.

## 8. When does Terraform update locked selections?

Terraform can update the lock file when a new dependency must be resolved, a constraint changes such that the old selection is no longer valid, or the team requests an upgrade.

Common upgrade command:

```bash
terraform init -upgrade
```

The `-upgrade` option tells Terraform to consider the newest versions satisfying provider and module constraints. For providers, the selected version and corresponding checksums are written to the lock file. For modules, Terraform can re-download versions according to constraints/sources, though module versions are not locked in `.terraform.lock.hcl`.

Because `-upgrade` can affect multiple dependencies at once, run it on a dedicated upgrade branch and inspect the lock file diff and plan before merging. If you want to upgrade a specific provider, you can temporarily adjust its constraint or use a controlled upgrade workflow for the root module; avoid manually editing versions in the lock file.

## 9. Preparing checksums for multiple platforms

The `terraform providers lock` command creates or updates checksums in the lock file for the providers required by the current configuration. You can specify target platforms using `-platform`.

Example preparing for Linux AMD64 runners, macOS ARM64 developer machines, and Windows AMD64:

```bash
terraform providers lock \
  -platform=linux_amd64 \
  -platform=darwin_arm64 \
  -platform=windows_amd64
```

This command updates the lock file in the working directory. Inspect the diff to confirm new checksums belong to the intended provider and version.

If the organization uses other platforms, add each corresponding `OS_ARCH` value. You can check which platforms a provider publishes on its registry page or provider metadata.

Run the command inside the right root module. A repository with multiple independent root modules can have multiple lock files; running it in one directory does not automatically update lock files for other root modules.

## 10. Tracking the lock file in Git and pull requests

`.terraform.lock.hcl` should generally be committed to version control. When the file changes, reviewers can see:

- Which providers were added or removed.
- Which new version was selected.
- Whether recorded constraints changed.
- Which checksums were added for new platforms.

A diff that only adds checksums for Windows means something very different from a diff that changes a provider from 5.70.0 to 5.90.0. Reviewers should identify the reason for the change, platform scope, and corresponding test results.

Do not delete the lock file just to force Terraform to re-select versions. Doing so erases reviewed selections and can cause multiple dependencies to change at once.

Example `.gitignore` that excludes local data while keeping the lock file:

```gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
```

Do not add `.terraform.lock.hcl` to `.gitignore`. Plan files and state can contain sensitive data and must be managed under separate organizational policies.

## 11. Using the lock file in CI/CD

Deployment pipelines should use the committed lock file to ensure provider selections match what was reviewed in pull requests. An init step can use read-only mode:

```bash
terraform init -lockfile=readonly
terraform validate
terraform plan -out=tfplan
```

The `-lockfile=readonly` option prevents Terraform from modifying the lock file during `init`. If the lock file is missing or needs updating to satisfy the current configuration/platform, `init` fails. This signals the team to update the lock file in a reviewed source change.

Do not run `terraform init -upgrade` automatically in routine apply jobs. If a pipeline upgrades dependencies on its own, the same commit can use different provider versions across different runs.

CI workflows should separate:

1. Intentional dependency update jobs, generating a lock file diff.
2. Pull request reviews of versions and checksums.
3. CI configuration checks using the lock file in read-only mode.
4. Deployment pipelines using the exact approved commit.

## 12. The lock file does not lock Terraform CLI or module versions

The name "dependency lock file" can lead learners to think every dependency is locked. In Terraform, `.terraform.lock.hcl` tracks provider dependencies; it is not a universal lock file for all components.

| Component | Does the lock file record the specific selection? | How it is managed |
| --- | --- | --- |
| Provider plugin | Yes | `.terraform.lock.hcl` |
| Terraform CLI | No | Managed separately via `required_version` and installer/version manager |
| Registry module | No | Declare `version` constraint in `module` block and manage upgrade workflow |
| Git module source | No | Use explicit `ref`, preferring immutable commit SHA for reproducible deployments |
| Provider configuration | No | Managed in HCL and appropriate variables/environments |
| Terraform state | No | Managed by backend and state locking mechanisms |

Registry module example:

```hcl
module "network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "~> 5.0"
}
```

Module constraints limit accepted versions, but module selections are not recorded in the provider lock file. For modules fetched from Git, branch-based refs can change over time; pinning a commit SHA keeps the source stable.

The `.terraform/modules/modules.json` file is working-directory metadata about downloaded modules, not a dependency lock file designed to be committed like `.terraform.lock.hcl`.

## 13. How does the lock file differ from state locking?

The two mechanisms have similar names but solve two different problems:

| Mechanism | What does it protect? | When does it operate? |
| --- | --- | --- |
| `.terraform.lock.hcl` | Provider version selection and package integrity | When Terraform initializes/installs dependencies |
| State locking | Prevents multiple processes from writing the same state concurrently | When the backend supports locking and Terraform performs operations requiring a lock |

The lock file is stored in the repository so machines share the same dependency selection. State locks are managed by the backend during state operations; they are not provider lock files.

Committing a lock file does not prevent two pipelines from running `apply` concurrently. Enabling state locking does not ensure two machines install the same provider version if the lock file is not shared and used properly. Both mechanisms must be configured separately.

## 14. Private registries, provider mirrors, and restricted-network environments

An organization may use a private registry or provider mirror to control package sources, reduce reliance on public networks, or distribute approved providers.

In such environments, align on:

- Provider source addresses in `required_providers`.
- Which registry or mirror is the official distribution source.
- How checksums and signatures are verified when pulling packages from the original source.
- How the lock file is generated on a machine with access to trusted sources.
- Which platforms need checksums so developers and CI can install providers.
- The workflow for updating mirrors and lock files during upgrades.

You can prepare checksums for multiple platforms using `terraform providers lock -platform=...` before moving packages into network-restricted build environments. When using a mirror, Terraform's provider installation configuration must point to the mirror according to organizational policy.

Do not generate checksums from an untrusted package and treat them as valid. Checksums are only useful when expected values come through a trusted chain and are reviewed.

## 15. Troubleshooting checksum or provider package mismatches

When Terraform reports a package does not match checksums in the lock file, do not delete hashes or skip verification to proceed. Investigate in order:

1. Confirm the provider source address and version in the lock file.
2. Confirm the machine is in the right working directory/root module.
3. Check the OS/architecture platform and whether its checksum is in the lock file.
4. Confirm the provider mirror or registry is serving the right package.
5. Check local caches and provider installation configuration if using a mirror/proxy.
6. Compare the package against checksums from a trusted registry source.
7. If a checksum for a valid platform needs to be added, use `terraform providers lock` and review the diff.
8. If there are signs the package or distribution source was tampered with, halt deployment and handle per security procedures.

Do not manually edit checksum strings to make errors disappear. If a checksum changes unexpectedly, understand why before updating the lock file.

## 16. Controlled provider upgrades

Upgrading a provider can fix bugs, add features, change schemas, or adjust behavior. Therefore, updating a version should not just be downloading a new package.

An upgrade workflow may include:

1. Review provider release notes from the current version to the target version.
2. Check constraints of the root module and child modules.
3. Create a dedicated upgrade branch.
4. Adjust constraints if the team wants to change the allowed version range.
5. Run `terraform init -upgrade` to resolve the new version.
6. Review the diff in `.terraform.lock.hcl`, confirming source address, version, and checksums.
7. Run `terraform validate` and appropriate module tests.
8. Generate a plan in a test environment and inspect resource changes carefully.
9. Evaluate schema changes, deprecations, and state migrations performed by the provider.
10. Merge and deploy following environment approval workflows.

Example commands:

```bash
terraform init -upgrade
terraform providers
terraform validate
terraform plan -out=provider-upgrade.tfplan
terraform show provider-upgrade.tfplan
```

The `terraform providers` command helps inspect provider requirements used in the configuration. Plans must be reviewed to determine whether the provider upgrade causes resource changes.

## 17. Rolling back when a provider upgrade causes issues

If an upgrade causes errors, you may need to restore the lock file and constraints to a previously verified selection. However, rolling back a provider is not always as simple as changing the version and running `init`.

Some providers convert data representations in state when reading or writing state with a new version. Before rolling back:

- Keep a state copy according to backend backup procedures.
- Read release notes to identify state schema changes or migrations.
- Confirm the older version is still compatible with the current state.
- Restore HCL constraints and the lock file from a known good commit.
- Run `init` and `plan` in a test environment before redeploying.

Do not mechanically restore an old lock file if state has already been written by a newer provider with incompatible format changes. If state recovery is required, follow tested backend and recovery procedures.

## 18. Multiple root modules and workspaces

A lock file belongs to a root module's working directory, not to an individual Terraform workspace. Workspaces using the same root module typically share `.terraform.lock.hcl`, even though each workspace has its own state.

If a repository has independent root modules:

```text
infrastructure/
  network/
    main.tf
    .terraform.lock.hcl
  application/
    main.tf
    .terraform.lock.hcl
  observability/
    main.tf
    .terraform.lock.hcl
```

Each root module can have a different set of provider requirements and therefore its own lock file. Running `init` in `network` does not lock providers for `application` or `observability`.

In a monorepo, explicitly specify the working directory in CI so the pipeline uses the right lock file. A common mistake is running `init` at the repository root when the actual configuration lives in a subdirectory, causing a lock file to be created or updated in the wrong location.

## 19. Lock file changes reviewers should watch for

When reviewing a pull request, do not merely confirm the file is present. Read the diff and ask:

- Which providers were added or removed? Are source address changes intentional?
- Is the new version within constraints and compatible with child modules?
- Were changes caused by `-upgrade` broader than intended?
- Which platforms were new hashes added for?
- Were any hashes removed, and why?
- Were checksums generated from a trusted registry/mirror?
- Does the pipeline run `init` in read-only mode after committing?
- Do plans and tests reflect the new version?

A pull request that only adds checksums for `darwin_arm64` may simply be adding support for ARM Macs. A pull request changing provider versions, source addresses, and many hashes at once requires closer review because the scope of change is larger.

## 20. Common misconceptions

**"Version constraints already lock the exact provider version."** False. Constraints define the range of allowed versions; the lock file records the specific selected version.

**"The lock file only stores versions, not package details."** False. It stores checksums to verify provider packages.

**"A provider version only has one checksum."** False. Packages per OS/architecture can have different checksums; a lock entry can contain multiple hashes.

**"h1 and zh are two different provider versions."** False. They are two checksum formats for packages.

**"Running init always upgrades providers to the latest version."** False. Normal `init` typically keeps the locked version if it still satisfies constraints; use `-upgrade` to intentionally consider upgrades.

**"The lock file also locks module versions and Terraform CLI."** False. This file tracks provider dependencies. Modules and the Terraform CLI require separate version management mechanisms.

**"State locks and dependency lock files are the same mechanism."** False. One locks provider selections; the other coordinates concurrent state writes.

**"You can manually edit checksums when init fails."** You should not. Verify the package source and generate checksums from a trusted chain.

**"There is no need to commit the lock file because other machines can run init themselves."** Doing so lets different machines pick different dependencies and reduces deployment reproducibility.

## 21. Practice workflow

Suppose a root module uses the AWS provider with constraint `~> 5.0`. The team wants to lock the current selection, add checksums for supported platforms, and ensure CI does not alter the lock file.

Run on a working branch:

```bash
# Initialize dependencies and create/update the lock file.
terraform init

# Add checksums for the team's platforms.
terraform providers lock \
  -platform=linux_amd64 \
  -platform=darwin_arm64 \
  -platform=windows_amd64

# Inspect required providers and the lock file diff.
terraform providers
git diff -- .terraform.lock.hcl
```

After reviewing and committing the lock file, the CI pipeline can run:

```bash
terraform init -lockfile=readonly
terraform validate
terraform plan -out=tfplan
```

If CI reports the lock file needs updating, the team inspects why, runs the generate/update command on an appropriate branch, reviews the diff, and commits the result. Do not let deployment jobs upgrade dependencies on their own.

## 22. Provider lock file management checklist

- [ ] Each root module has a lock file generated from its actual configuration.
- [ ] `.terraform.lock.hcl` is committed to version control.
- [ ] `.terraform/` and local state are not accidentally committed.
- [ ] Provider source addresses and version constraints are explicit.
- [ ] Locked versions satisfy all constraints across the module tree.
- [ ] Checksums are obtained from trusted distribution sources.
- [ ] The lock file includes checksums for the platforms developers/CI need.
- [ ] Provider upgrades are done in separate changes with review.
- [ ] CI uses `terraform init -lockfile=readonly` during deployments.
- [ ] Module versions and Terraform CLI are managed with separate mechanisms.
- [ ] There is a rollback procedure that considers state compatibility.
- [ ] Lock file diffs are inspected before merging.

## 23. Self-check questions

1. How do version constraints and versions in `.terraform.lock.hcl` differ?
2. Why does the lock file store checksums alongside versions?
3. Distinguish between `h1:` and `zh:` checksums.
4. Why can a single provider version have multiple checksums?
5. How do `terraform init` and `terraform init -upgrade` differ?
6. What problem does `terraform providers lock -platform=...` solve?
7. Why should the lock file be committed to Git?
8. What does `-lockfile=readonly` help guarantee in CI?
9. Why does the lock file not lock module versions or the Terraform CLI?
10. What must be checked before rolling back a provider after state has been written by a newer version?

Once you can answer these questions, you can read lock files, explain provider selections and checksums, prepare multi-platform environments, review dependency upgrades, and organize CI/CD to use approved provider versions.
