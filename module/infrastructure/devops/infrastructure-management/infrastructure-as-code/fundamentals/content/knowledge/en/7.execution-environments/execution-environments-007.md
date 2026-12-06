# Managing Tool Versions, Providers, and Dependency Lock Files

An Infrastructure as Code (IaC) project does not depend solely on source code. Deployment outcomes also depend on the versions of the execution binary, providers, modules, and the components they rely on. If developer machines, CI runners, and production environments run different versions, the exact same configuration may be parsed, planned, or applied differently.

Version management helps teams know precisely which tool generated a plan, which provider translated configuration into API calls, and which dependencies were used. A dependency lock file records the specific version selections for certain dependencies so project initializations are reproducible. This is an essential part of organizing IaC code, reviewing changes, and building safe CI/CD pipelines in the DEVOPS_IAC_FUNDAMENTALS module.

## 1. Components Requiring Version Management

An IaC project typically has multiple versioning layers. Distinguish them carefully because each layer has its own declaration and locking mechanism.

| Component | Role | Common control mechanism |
| --- | --- | --- |
| IaC tool | Parses configuration, generates plans, manages state, and orchestrates operations | Version constraint in code; installing a specific version on machines or CI containers |
| Provider | Connects the resource model to platform APIs | Declaring source and version constraint; recording selected version in the lock file |
| Module | Packages reusable configuration and logic | Pinning registry module version or Git ref; controlling local source code |
| Plugins and supporting components | Extends or supports the execution workflow | Version pinning per tool or build environment mechanism |
| Target service/API | Platform receiving requests to create and update resources | Recording API versions where possible; testing changes and verifying actual behavior |

Not all components are managed by a single lock file. For example, in Terraform, `.terraform.lock.hcl` locks provider version selections and provider package checksums. It does not lock the Terraform CLI version, nor is it a module version lock file. Those parts must be managed by separate mechanisms.

## 2. Managing IaC Tool Versions

The IaC tool determines how syntax is parsed, expressions are evaluated, state is processed, plans are computed, and workflows run. A new version can add features, fix bugs, alter behavior, or deprecate older configurations.

With Terraform, you can declare the supported CLI version range using `required_version`:

~~~hcl
terraform {
  required_version = ">= 1.8.0, < 2.0.0"
}
~~~

This constraint rejects versions outside the compatible range. It does not automatically install a specific version, nor does it record the exact version actually used. The pipeline must still explicitly select a Terraform version—for instance via a pinned container image, a version manager, or a verified installation step.

In workflows requiring strict reproducibility, record the exact CLI version used for each plan and apply. When using containers, pin images by specific version tag and preferably by immutable digest. When using version managers, ensure both developer machines and CI read the same version configuration.

Do not simply rely on whatever latest version happens to be installed on a machine. A run with a newer version may produce a different plan, detect state schema changes, or require configuration upgrades. Treat tool upgrades as controlled changes: read release notes, check provider and module compatibility, run validation, generate a plan in a test environment, and save review results.

## 3. Declaring and Constraining Provider Versions

Providers implement communication between IaC and platform APIs. A provider defines resources, data sources, attributes, conversion rules, and how live state is read. Consequently, changing a provider version can directly affect plans and infrastructure operations.

In Terraform, providers are typically declared inside the `required_providers` block:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.region
}
~~~

The `source` attribute specifies the provider's source address, typically consisting of a namespace and provider name. The `version` attribute defines the accepted set of versions. The tool selects a version matching the constraint and related dependencies.

### 3.1. Understanding Version Constraints

Version constraints define the set of versions a project permits. Common forms include:

| Constraint | General meaning |
| --- | --- |
| >= 5.20.0 | Accepts version 5.20.0 or higher |
| < 6.0.0 | Accepts versions lower than 6.0.0 |
| >= 5.20.0, < 6.0.0 | Restricts within the 5.x compatibility branch starting at 5.20.0 |
| ~> 5.20.0 | Accepts from 5.20.0 up to before 5.21.0 |
| ~> 5.20 | Accepts from 5.20.0 up to before 6.0.0 |
| = 5.20.1 | Accepts only exact version 5.20.1 |

Broad constraints make it easier for a project to pick up bug fixes, yet widen the range of versions that could be selected during dependency initialization. Narrow constraints limit unexpected changes, but can cause the project to miss patches or require more frequent updates.

A common approach is to use deliberate compatibility constraints in source code, then rely on the lock file to record the exact selected version. When updates are desired, the team performs an intentional upgrade, tests it, and reviews the lock file diff.

### 3.2. Providers Can Affect State

Providers do not merely create resources—they also read back their state. A new version may change schemas, attribute normalization, or how a value is represented in state. Some changes may require Terraform to upgrade state data or propose resource replacement.

Before upgrading a provider, read the release notes and check any state upgrade instructions. Back up state per backend procedures, test on a representative environment, and inspect create, update, replace, or destroy changes in the plan.

## 4. Terraform's Dependency Lock File

When running `terraform init`, Terraform resolves provider constraints, selects matching versions, and writes those selections into `.terraform.lock.hcl`. The lock file stores the provider address, selected version, and checksums used to verify downloaded provider packages.

Abbreviated structural example:

~~~hcl
provider "registry.terraform.io/hashicorp/aws" {
  version     = "5.20.1"
  constraints = "~> 5.0"
  hashes = [
    "h1:...",
    "zh:..."
  ]
}
~~~

The checksum strings in this example only illustrate structure; real values are generated and verified by Terraform. Never write or edit checksums manually.

### 4.1. Why Commit the Lock File?

If a project has only version constraints without a lock file, two `terraform init` runs at different times can select two different provider versions as long as both satisfy the constraints. Once the lock file is committed, team members and pipelines use the exact same recorded provider selection.

Therefore, for shared Terraform projects, `.terraform.lock.hcl` should normally be committed to version control alongside source code. During pull request review, changes to the lock file signal that provider selections changed and require inspection.

The lock file also stores checksums so Terraform can verify downloaded provider packages match recorded contents. This mechanism detects packages that fail to match locked checksums. It does not replace verifying provider sources, securing code repositories, or managing access permissions.

### 4.2. What the Lock File Does Not Lock

In Terraform, `.terraform.lock.hcl` focuses on providers. It does not lock:

- The running Terraform CLI version.
- Versions of modules fetched from the Terraform Registry or Git.
- Target service versions or server-side API behavior changes made by the cloud vendor.
- Input values, environment variables, secrets, or any runtime deployment data.

Modules must be controlled separately. For registry modules, declare a specific version or a range matching your upgrade policy. For Git modules, reference a specific tag or commit rather than a mutable branch. For local modules, manage versions through repository history and release processes.

The `.terraform` directory holds downloaded dependencies and local working data. Normally do not commit this directory; commit the lock file to share provider selections, and use dedicated CI caching mechanisms if you want to speed up dependency downloads.

## 5. Initializing Dependencies and Updating the Lock File

Common Terraform commands:

~~~bash
# Initialize backend and download providers/modules per current configuration
terraform init

# Validate configuration
terraform validate

# Upgrade dependency selections only within version constraints
terraform init -upgrade

# Generate or add checksums for specific platforms
terraform providers lock -platform=linux_amd64 -platform=windows_amd64

# Initialize in CI and reject lock file changes
terraform init -lockfile=readonly
~~~

Meaning and usage:

- `terraform init` prepares the working directory, initializes the backend, and installs dependencies. If a valid lock file exists, Terraform uses the locked provider versions.
- `terraform init -upgrade` instructs Terraform to update provider selections in the lock file and upgrade modules according to declared sources and version constraints. Module versions are not recorded in `.terraform.lock.hcl`. This is an upgrade operation, so run it on a dedicated change branch and review diffs to the lock file and downloaded dependencies.
- `terraform providers lock` can add checksums for target platforms, which is helpful when teams develop across different OSes or pipelines run across multiple architectures.
- `terraform init -lockfile=readonly` requires initialization without modifying the lock file. If current dependencies conflict with the lock file or require an update, init errors out so the team handles changes intentionally.

Never run `-upgrade` automatically in every deployment pipeline. If CI updates providers on every run, the same commit can use different dependencies depending on when it runs. Dependency updates should be created, tested, and reviewed before reaching the apply pipeline.

## 6. Controlled Version Upgrade Workflow

Upgrading a tool or provider can alter how configuration, state, and APIs are handled. A controlled workflow typically includes:

1. **Identify the reason for upgrading.** For example, needing a security patch, provider bug fix, new attribute support, or tool version compatibility.
2. **Read release notes.** Look for breaking changes, schema updates, deprecated attributes, default value changes, and state upgrade requirements.
3. **Check constraints.** Determine whether current version constraints permit the target version or need updating.
4. **Create a dedicated dependency change.** Update the tool version in environment configs; run `init -upgrade` to update the provider lock file when appropriate.
5. **Inspect the diff.** Check which providers changed, old vs. new versions, checksums, and related configuration edits.
6. **Run static checks.** Execute formatting, validation, linting, and required policy checks.
7. **Generate a plan on a test environment.** Review updates, replacements, or deletions; evaluate impact on data and dependent services.
8. **Test behavior.** Apply in a representative environment and verify connectivity, permissions, encryption, backups, and application health.
9. **Approve and release.** Merge the lock file alongside configuration changes once checks pass.
10. **Monitor post-upgrade.** Watch for provider errors, alerts, drift, and service behavior after apply.

Upgrading the Terraform CLI and providers simultaneously makes root-causing errors harder. Whenever possible, separate major upgrades so impacts are easier to isolate. For urgent security upgrades, still document the rationale, verify compatibility, and keep a rollback plan ready.

## 7. Integrating Version Management into CI/CD

CI must use the exact same tool versions and dependencies reviewed in source control. A pull request check pipeline might run:

~~~bash
# Example check sequence in a root module directory
terraform version
terraform init -lockfile=readonly
terraform fmt -check -recursive
terraform validate
terraform plan
~~~

Deployment pipelines must use the same vetted tool version and lock file. Plans should be stored alongside the commit, environment, non-sensitive inputs, and version metadata. Before apply, verify the plan remains valid against current state and conditions per team policy.

Key principles:

- **Reproducible tool installation:** pin the CLI version or use a container image with a fixed version/digest.
- **Use the committed lock file:** CI must not pick new providers outside reviewed changes.
- **Do not expose secrets:** never write secrets into logs, plan artifacts, or pipeline metadata; protect plan files and state with proper permissions.
- **Separate checks from apply:** pull requests generate plans for review; apply runs only in protected environments after meeting approval requirements.
- **Keep dependencies identical across steps:** avoid planning with one version set and applying with another.
- **Retain evidence:** record CLI, provider, module versions, source commit, and check results for traceability.

The lock file does not replace pinning the CLI. If the lock file specifies provider version 5.20.1 while CI runs a different Terraform version than developer machines, tool behavior can still diverge. Pipelines must manage both layers.

## 8. Multiple Operating Systems and Deployment Architectures

Providers are usually distributed as separate packages per operating system and CPU architecture. A team may develop on Windows x86_64 while running CI on Linux x86_64, or deploy from ARM64 runners.

The lock file records checksums for verified provider packages. When a project needs to run across multiple platforms, checksums for each supported platform can be prepared using the `providers lock` command with platform flags. This lets users on different platforms verify provider packages using the committed lock file.

Do not assume every provider exists for every architecture or OS. Verify platform support for your providers, test `init` on representative runners, and align tool versions across environments.

## 9. Distinguishing Lock File, Cache, and State

These three concepts are frequently confused:

| Component | Purpose | Should it be shared/committed? |
| --- | --- | --- |
| Lock file | Records provider version selections and checksums | Usually committed to source control |
| Dependency cache | Stores downloaded packages to reduce install time | Can be cached in CI; does not replace the lock file |
| State | Records mappings and attributes of IaC-managed resources | Stored in an appropriate backend with protected access; do not commit arbitrarily to repo |
| `.terraform` working directory | Stores installed dependencies and local working metadata | Normally not committed |

Caching only speeds up downloads. Deleting a cache does not lose version selections if the lock file remains intact; conversely, a cache may hold stale or untrusted packages, so checksums and verification remain mandatory.

State reflects resources managed by the tool and can contain sensitive data. It requires backups, locking, and proper access control. The lock file contains no state and cannot substitute for a state backend.

## 10. Common Version Management Mistakes

**Declaring version constraints without committing the lock file.** Separate `init` runs can select different provider versions within the same range. Commit the lock file and enforce readonly mode in deployment CI.

**Assuming the lock file locks both Terraform CLI and modules.** Terraform's lock file primarily locks providers. Pin the CLI and manage module versions via dedicated mechanisms.

**Manually editing the lock file or checksums.** This can corrupt verification data. Let Terraform generate and update the lock file via appropriate commands.

**Running `init -upgrade` on every deploy.** Pipelines can pull in unreviewed versions automatically. Create a separate upgrade change, test it, and commit the updated lock file.

**Using overly broad provider constraints without an upgrade workflow.** Projects may receive unexpected changes on the next `init`. Choose deliberate compatibility ranges and control updates.

**Using a Git branch instead of a fixed ref for modules.** Module contents can change even when caller code stays unchanged. Reference specific tags or commits.

**Planning and applying with two different version sets.** Apply results may no longer match the reviewed plan. Keep tooling and dependencies identical between both steps.

**Checking only the lock file without reading the plan.** Identical dependency versions do not guarantee safe infrastructure changes. Review resource impacts and verify after upgrading.

## 11. Checklist Before Releasing Dependency Changes

- Is the IaC tool version explicitly defined, and does CI use the exact tested version?
- Do providers have appropriate source addresses and version constraints?
- Has the lock file been generated, reviewed, and committed?
- Are registry modules or Git dependencies pinned to fixed versions or refs?
- Do supported CI platforms and developer machines have matching provider checksums?
- Have release notes and compatibility changes been reviewed?
- Does the plan introduce unexpected replace, destroy, or permission/network/data changes?
- Was state backed up per procedure prior to any upgrade affecting schemas?
- Does the pipeline use a readonly lock file and avoid auto-upgrading dependencies on deploy?
- Are post-upgrade tests and version evidence retained for traceability?

## Conclusion

IaC version management must cover execution tools, providers, modules, and the runtime environment. Each layer has its own mechanism: version constraints define compatibility boundaries; the lock file records specific provider selections and checksums; pipelines pin the CLI version; and modules are pinned via explicit versions or fixed Git refs.

When lock files are committed, CI enforces controlled dependency usage, and upgrades go through review, planning, and testing, teams achieve higher reproducibility and detect dependency-driven changes early. This keeps IaC deployments consistent, traceable, and safer.
