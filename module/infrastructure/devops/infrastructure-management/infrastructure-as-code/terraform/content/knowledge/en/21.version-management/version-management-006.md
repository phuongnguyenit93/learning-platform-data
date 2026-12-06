# Performing controlled dependency updates with terraform init -upgrade

## 1. Why control dependency upgrades?

A Terraform root module can depend on many providers and modules. Providers supply resources/data sources to work with cloud platforms; modules package reusable configuration. When dependencies are upgraded, schemas, defaults, validation, or how a provider calls APIs can change. An upgrade can therefore alter plans, causing resources to be updated, replaced, or deleted.

`terraform init -upgrade` helps select newer versions for providers and modules within declared version constraints. This command is useful when a team intentionally updates dependencies, but should not be run unconditionally before every apply. Identify the target version, review dependency changes, test the plan, and deploy only after evaluating impact.

A controlled upgrade workflow should answer:

- Which dependency is being updated and why?
- Is the new version within the supported range of the root module and child modules?
- How does the provider lock file change?
- Which version/ref is selected for Registry modules or Git sources?
- Does the plan alter resource addresses, replacements, destroys, or access permissions?
- Have lower environments been tested before production?
- At which stage can you revert to the previous version and what evidence must be kept?

## 2. Distinguishing version types

Not all dependencies are managed the same way:

| Component | How version is determined | Primary place of control |
| --- | --- | --- |
| Terraform CLI | `required_version` and CLI installer | Execution environment / CI image / toolchain |
| Provider | `required_providers` and version constraint | Root module's `.terraform.lock.hcl` |
| Registry module | `version` in `module` block | Version constraint in HCL; no module selection in provider lock file |
| Git module | `ref` in source URL | Tag or commit ref in `module` block |
| Local module | `source` path | Repository contents at that path |
| Backend | `backend` block or backend configuration | Backend configuration and separate `terraform init` workflow |

Key point to remember: `.terraform.lock.hcl` locks provider selections, not module versions. Registry modules must be pinned using `version` constraints; Git modules must use appropriate refs. The Terraform CLI is also managed separately and is not upgraded merely by running `terraform init -upgrade`.

## 3. How do terraform init and terraform init -upgrade differ?

Standard command:

```bash
terraform init
```

`terraform init` initializes the working directory, installs providers, and downloads required modules. For providers, if the root module already has `.terraform.lock.hcl`, Terraform uses the locked version selection as long as it still satisfies current constraints. This makes subsequent initializations more consistent.

When intentionally updating dependencies:

```bash
terraform init -upgrade
```

`-upgrade` instructs Terraform to consider newer versions satisfying version constraints for providers and modules. For providers, Terraform may choose a newer version instead of the selection recorded in the lock file and update `.terraform.lock.hcl`. For modules, Terraform downloads newer matching versions according to declared sources/version constraints.

This command does not edit version constraints in HCL. If constraints limit a provider below `6.0`, `-upgrade` will not move the provider to `6.x` on its own. To expand the range, modify constraints intentionally, review, and test separately.

The command also does not apply resources. It updates dependencies installed in the working directory and may update the lock file; infrastructure changes only happen during `apply`. Still, new dependency versions can alter plans, so review before deploying.

## 4. Declaring provider version constraints

Provider version constraints are declared in `required_providers`:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.40, < 6.0"
    }
  }
}
```

This example allows Terraform to select AWS provider versions from `5.40.0` upward but less than `6.0.0`, depending on constraint interpretation and available releases. `required_version` constrains the Terraform CLI, while `required_providers` constrains providers.

Common operators:

| Constraint | Meaning |
| --- | --- |
| `= 5.42.0` | Accepts only version 5.42.0 |
| `>= 5.40.0` | Accepts versions from 5.40.0 upward |
| `< 6.0.0` | Accepts versions less than 6.0.0 |
| `~> 5.40` | Accepts from 5.40.0 up to before 6.0.0 |
| `~> 5.40.0` | Accepts from 5.40.0 up to before 5.41.0 |

The `~>` operator is a pessimistic constraint. The number of version components written affects the upper bound, so write the exact breadth you intend.

Do not set overly broad constraints without testing, nor lock every provider strictly to a patch version unless specifically required. Constraints with a clear major bound typically allow receiving patches and compatible updates while requiring separate review for major releases.

## 5. Role of .terraform.lock.hcl

A root module can have `.terraform.lock.hcl` to record specific provider selections and checksums verifying provider packages. Abbreviated example:

```hcl
provider "registry.terraform.io/hashicorp/aws" {
  version     = "5.42.0"
  constraints = ">= 5.40, < 6.0"
  hashes = [
    "h1:...",
    "zh:...",
  ]
}
```

This is an illustrative example; do not write or edit checksums manually. Terraform generates and updates the lock file when initializing dependencies. Commit this file with the root module so team members and CI use the same provider selection.

The lock file ensures provider package consistency and verifies checksums. It does not prove a configuration is safe, does not lock Registry modules, and does not replace pinning the Terraform CLI version.

When running `terraform init -upgrade`, inspect the diff of `.terraform.lock.hcl` to see which providers changed versions and which checksums were updated. If the lock file changed unexpectedly, find out why before committing.

## 6. Module versions are not locked in the provider lock file

Registry modules declare sources and version constraints right inside the `module` block:

```hcl
module "network" {
  source  = "example/network/aws"
  version = "~> 2.3"

  name       = "catalog-staging"
  cidr_block = "10.70.0.0/16"
}
```

With `version = "~> 2.3"`, Terraform can pick compatible releases in the `2.x` branch per the constraint; `init -upgrade` can download the newest release matching the constraint. To lock one exact Registry release, use a specific version such as `2.3.4`.

Git modules use `ref` in the source URL:

```hcl
module "network" {
  source = "git::https://github.com/example/terraform-network.git?ref=v2.3.4"
}
```

Release tags are easy to read and manage, provided there is a policy against moving tags after release. For strict reproducibility, pin an immutable commit SHA. If using a branch like `ref=main`, contents can change over time and a later `init -upgrade` can fetch different code.

Local module sources such as `../../modules/network` read contents from the repository at that path and have no `version` field. When local contents change, review the source diff and plan like any other module change.

## 7. Scoping upgrades before running commands

Before using `-upgrade`, define a clear goal:

- Upgrade only patch/minor versions of one provider within the supported major version.
- Upgrade a Registry module to a new release within the same major version.
- Upgrade providers and modules together in a scheduled dependency maintenance batch.
- Evaluate a new major provider version in a test branch.
- Update a Git ref to a new tag or commit.

Do not bundle too many unrelated changes into a single PR. If both a major provider and a major module change together, it becomes very difficult to identify which dependency caused a plan difference or test failure.

A well-controlled approach is upgrading one dependency group at a time, running tests and reviewing results, then moving to the next group. For modules with many providers or child modules, split into multiple PRs to shrink risk scope.

## 8. Controlled provider upgrade workflow

Suggested workflow for providers:

1. Create a separate branch for the dependency update.
2. Inspect `required_providers` and current versions in `.terraform.lock.hcl`.
3. Read provider changelogs between the current version and target version.
4. Confirm the new version stays within the compatibility range of the Terraform CLI and child modules.
5. Run `terraform init -upgrade` in the root module being updated.
6. Review the `.terraform.lock.hcl` diff and confirm only expected providers changed.
7. Run `terraform validate`, module tests, and a plan in an appropriate environment.
8. Check for resource replacements, destroys, changed attribute defaults, and provider behavior.
9. Commit the lock file alongside intentional changes.
10. Merge after CI and reviews meet requirements.

Example:

```bash
terraform init -upgrade
terraform providers
terraform validate
terraform plan -out=tfplan
terraform show tfplan
```

`terraform providers` shows the provider dependency tree in the configuration. This command helps pinpoint which module requires which provider when version constraint conflicts occur.

Do not apply solely because `terraform init -upgrade` succeeded. `init` only proves dependencies can be resolved and installed; `plan` reveals the impact on state and resources.

## 9. Controlled module upgrade workflow

For Registry or Git modules:

1. Identify the module source and current version/ref in use.
2. Read the module's changelog, release notes, and upgrade guide.
3. Check changes to inputs/outputs, defaults, provider requirements, and resource addresses.
4. Update the version constraint or Git ref in the `module` block.
5. Run `terraform init -upgrade` to download the module at the new source/version.
6. Inspect downloaded modules and the root module's HCL diff.
7. Run `validate`, examples/tests, and `plan`.
8. Check for `moved` blocks, state address changes, replacements, and destroys.
9. Test in dev/staging before production.
10. Document old/new versions and any required migration steps.

Note: `.terraform.lock.hcl` does not record module version selections. To know exactly which module is used, control sources/versions in HCL and record dependency info in build/release workflows if needed.

If a module uses a Git branch instead of a tag/commit, recognize that contents can change even when the source URL does not. For production deployments, prefer immutable refs and review module source changes.

## 10. When should -upgrade NOT be used?

Do not run `terraform init -upgrade` habitually in every production plan/apply pipeline. If the goal is reproducing a reviewed environment, the pipeline should use the committed lock file and run normal `terraform init`.

Situations where automatic upgrades should not run:

- Only re-initializing a workspace with locked providers.
- Running a production apply from an approved commit.
- Changelogs or impacts of new versions have not been reviewed yet.
- New providers/modules lack test coverage.
- CI could pick the newest version in a constraint and unexpectedly alter plans.
- Lock file changes occur outside a PR or without an assigned reviewer.

In CI, read-only lock file mode can be used:

```bash
terraform init -lockfile=readonly
```

This mode prevents Terraform from writing changes to the lock file during `init` and catches cases where dependency selections need updating. Upgrades should run separately in a dependency update PR, updating, reviewing, and committing the lock file before deployment pipelines run in read-only mode.

## 11. Assessing impact after upgrading

Once dependencies are updated, do not just check whether `init` succeeded. Evaluate across these layers:

| Layer | What to check |
| --- | --- |
| Configuration | Do `terraform validate` and module validations pass? |
| Provider schema | Were resource/data source attributes renamed, removed, or retyped? |
| Defaults | Do new default values alter existing infrastructure? |
| Resource lifecycle | Are any resources replaced or destroyed? |
| State | Are there resource address changes or migration requirements? |
| API behavior | Did the new provider change API calls or error handling? |
| Outputs | Did outputs change names, types, or values? |
| Security | Did IAM permissions, encryption, networking, or secrets change? |
| Cost | Are new resources added or capacity/billing affected? |

In particular, a new provider may clarify or change how it reads an attribute from the API, causing `plan` to detect drift. Determine whether that is an actual cloud change, a change in how the provider represents data, or an intended configuration change.

## 12. Verifying checksums for multiple platforms

The provider lock file contains checksums to verify provider packages. If the team runs Terraform across multiple OSes/architectures, ensure the lock file has checksums matching those platforms.

You can use `terraform providers lock` to add checksums for target platforms:

```bash
terraform providers lock \
  -platform=linux_amd64 \
  -platform=darwin_arm64 \
  -platform=windows_amd64
```

This command fetches or verifies checksum info from appropriate provider sources and updates the lock file. Review the diff before committing. Do not manually add unverified hashes or pull checksums from untrusted sources.

Adding platform checksums does not necessarily upgrade provider versions. It lets machines/runners on the listed platforms install the same locked provider version.

## 13. Resolving version constraint conflicts

A root module can call multiple child modules, each requesting different provider ranges. Terraform must find one version satisfying all constraints. If there is no common version, `terraform init` reports an error.

Example:

```hcl
# Root module
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
```

If a child module requires `>= 6.0`, no AWS provider version satisfies both ranges simultaneously. `-upgrade` cannot resolve this logical conflict on its own.

Resolution workflow:

1. Run `terraform providers` to see which module introduces the constraint.
2. Read the child module's compatibility requirements.
3. Determine whether to upgrade the child module, keep the older provider, or change the root constraint.
4. Check other modules and provider support ranges.
5. Open a PR intentionally updating constraints/module versions.
6. Re-run `init`, tests, and `plan` to confirm the fix.

Do not delete the lock file to "retry" when constraints are conflicting. The lock file records version selections; it does not create constraint conflicts between modules.

## 14. Backend migration is not a dependency upgrade

`terraform init -upgrade` focuses on upgrading providers and modules. It is not the way to change backends or migrate state.

When backend configuration changes, Terraform may require `-reconfigure` or `-migrate-state` depending on intent:

- `terraform init -reconfigure` reinitializes the backend with the new configuration without migrating state from the old backend.
- `terraform init -migrate-state` instructs Terraform to migrate state to the new backend following the migration workflow.

These are operations affecting state storage locations, access permissions, and locking. Do not bundle backend migrations into a provider/module upgrade PR unless necessary. Take backups, verify source/destination, check workspaces, and inspect `plan` after migration.

## 15. Rolling back when a dependency upgrade causes issues

If an issue is caught before `apply`:

1. Stop the deployment pipeline.
2. Preserve logs, plan output, and lock file diffs for investigation.
3. Restore version constraints/module refs and `.terraform.lock.hcl` to a known-good version in a fix branch.
4. Run `terraform init` to reinstall dependencies per the restored lock file/constraints.
5. Run `validate`, tests, and `plan` to confirm no unexpected changes remain.
6. Re-review before resuming deployment.

If the new dependencies were already applied to infrastructure, reverting to older versions does not automatically reverse resource or state changes. Older providers may not understand newer state/attributes or may plan reverse changes. Evaluate plans, changelogs, and compatibility before downgrading; sometimes a forward-fix is safer than a rollback.

Retain the pre-upgrade lock file and module refs, approved plans, apply logs, and state backups per policy. Do not manually edit state just to make an older version work again.

## 16. Organizing dependency updates in CI/CD

A pipeline can be split into two flows:

**Standard deployment flow:**

```bash
terraform init -lockfile=readonly
terraform validate
terraform plan -out=tfplan
```

This flow uses committed and reviewed dependency selections. The plan is then approved and the exact saved plan is applied per environment procedures.

**Dependency update flow:**

```bash
terraform init -upgrade
terraform providers
terraform validate
terraform plan -out=tfplan
```

This flow runs in a dedicated branch/PR. Reviewers inspect `.terraform.lock.hcl`, module versions/refs, changelogs, test results, and the plan. Merge only after changes are approved.

Automation can open periodic PRs proposing dependency updates, but should not auto-merge or auto-apply every upgrade without assessing risk. New providers/modules can change resource lifecycles or API behavior.

## 17. Practical example of a controlled provider upgrade

Suppose a root module uses AWS provider `5.42.0` with constraint `>= 5.40, < 6.0`. The team wants to adopt newer updates within major `5.x`.

Practice workflow:

1. Create branch `chore/upgrade-aws-provider`.
2. Record the current version in `.terraform.lock.hcl`.
3. Read release notes from `5.42.0` to the target new version.
4. Run `terraform init -upgrade`.
5. Inspect the lock file diff to confirm the AWS provider changed within the expected range.
6. Run `terraform providers` and `terraform validate`.
7. Run module/example tests and generate a plan in the dev environment.
8. Check replacements, destroys, IAM, networking, encryption, and outputs.
9. Commit relevant HCL/lock files to the PR and request review.
10. After merging, the standard deployment pipeline runs `terraform init -lockfile=readonly` and applies the approved saved plan.

Versions and branch names in this example are illustrative. Substitute actual versions supported by your organization. To upgrade to major `6.x`, perform a separate constraint, changelog, and compatibility evaluation—do not simply remove `< 6.0` and run `init`.

## 18. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Running `init -upgrade` before every apply | Dependencies can change outside reviewed PRs | Use normal `init` and committed lock files for deployments |
| Assuming lock files lock modules | Registry modules can update within constraints | Pin modules with `version` or immutable Git refs |
| Deleting `.terraform.lock.hcl` to update | Loses reviewed provider selections | Use `terraform init -upgrade` and review lock file diffs |
| Overly broad constraints | Can pull untested versions | Publish justified support ranges and check compatibility matrix |
| Overly narrow constraints | Misses patches or conflicts with child modules | Adjust constraints based on compatibility evidence |
| Bundling multiple major upgrades in one PR | Hard to identify what changed plans/tests | Separate provider, module, and major upgrades into distinct steps |
| Skipping changelogs | Misses breaking changes or new behavior | Read release notes and migration guides before upgrading |
| Only checking that `init` succeeded | Misses replacements/destroys in plan | Run tests and review the full plan |
| Using a Git branch instead of an immutable ref | Same source URL can download different contents next time | Pin release tags under immutability policies or commit SHAs |
| Confusing backend migration with upgrades | Can alter the wrong state location | Separate `-reconfigure`/`-migrate-state` workflows and take backups |

## 19. Checklist before merging a dependency upgrade

- [ ] Upgrade goal and scope are stated in the PR.
- [ ] Terraform CLI version is managed separately and still satisfies `required_version`.
- [ ] Provider constraints are reviewed alongside child module requirements.
- [ ] Registry module versions or Git refs are explicitly pinned.
- [ ] Changelogs/release notes for upgraded dependencies have been read.
- [ ] `terraform init -upgrade` ran on a dedicated update branch.
- [ ] `.terraform.lock.hcl` diff contains only expected provider selections/checksums.
- [ ] Module sources/versions were checked since modules are not recorded in the provider lock file.
- [ ] Format, validate, module tests, and examples pass.
- [ ] Plan was reviewed for replacements, destroys, security, and cost.
- [ ] Lower environments were tested before production.
- [ ] Rollback/forward-fix plan and backups are in place.
- [ ] Standard deployment pipelines use the committed lock file without auto-upgrading.

## 20. Conclusion

`terraform init -upgrade` is a tool for intentionally choosing newer versions of providers and modules within version constraints. For providers, the command can update selections and checksums in `.terraform.lock.hcl`; for modules, versions are selected according to Registry `version` constraints or Git refs. The provider lock file does not lock modules, and this command does not upgrade the Terraform CLI.

Perform upgrades in separate branches/PRs, read changelogs, check constraints and lock files, run validate/tests/plan, and evaluate replacements, destroys, security, and cost. In standard deployment pipelines, use the committed lock file with `terraform init -lockfile=readonly` to keep dependency selections stable. By upgrading step-by-step with reviews and evidence, teams can adopt patches and new features while keeping infrastructure impact under control.
