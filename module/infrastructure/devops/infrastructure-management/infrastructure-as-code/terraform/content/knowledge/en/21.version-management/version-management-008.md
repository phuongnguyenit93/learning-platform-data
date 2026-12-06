# Reading Terraform upgrade guides and provider schema changes

Upgrading Terraform or a provider can change how configurations are parsed, how providers read state, and what actions Terraform proposes in plans. A seemingly minor version bump can introduce removed attributes, new data types, different defaults, resources requiring replacement, or state conversion requirements. Therefore, read the upgrade guide for the exact versions involved, check the scope of changes, and test plans before applying to shared environments.

In managing infrastructure with Terraform and HCL, distinguish the Terraform CLI version from provider versions. The Terraform CLI provides the language, planning engine, and state format; providers supply schemas and API-calling logic for each platform. The two components have separate release schedules and compatibility requirements, so they must be managed and upgraded intentionally.

## 1. Distinguishing Terraform CLI and provider versions

The Terraform CLI is the executable running commands such as `init`, `plan`, `apply`, and `state`. Providers are plugins such as the AWS, AzureRM, Google, or Kubernetes providers, responsible for interpreting resources/data sources and communicating with their corresponding APIs.

| Component | Version declaration | Role | Examples of changes on upgrade |
|---|---|---|---|
| Terraform CLI | `required_version` in `terraform` block | HCL language, plan engine, state handling, and CLI behavior | Changes in supported syntax, plan behavior, minimum version requirements |
| Provider | `required_providers` in `terraform` block | Resource schemas, data sources, and API integration | Deprecated/removed attributes, changed data types, new resources, or state migrations |
| Module | `source` and `version` for registry modules | Packaging Terraform configuration | Changed inputs/outputs, resource addresses, or provider requirements |

Do not use a single version constraint to control both Terraform CLI and providers. `required_version` restricts the Terraform CLI; `version` inside `required_providers` restricts providers. Registry modules have their own versioning rules, while module sources from Git can be pinned with tags or commits.

## 2. Declaring Terraform version constraints

The `terraform` block can specify the CLI version range supported by the configuration:

~~~hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"
}
~~~

The example above allows Terraform from 1.6.0 upward while not yet accepting major version 2.x. This is an illustrative constraint; projects should set the minimum based on features actually used and tested versions.

Version constraints do not install the Terraform CLI and do not auto-upgrade runners. If a runner uses a version outside the range, Terraform reports an error so the operator selects an appropriate binary.

Align CLI versions across development machines, CI, and operational environments. If each runner uses a different version, `validate`/`plan` outcomes can differ due to language or behavioral changes between releases.

## 3. Declaring provider version constraints

Providers are declared inside `required_providers`:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
~~~

The `~> 5.0` constraint allows compatible releases within the 5.x branch per pessimistic constraint rules. A narrower constraint like `~> 5.2.0` restricts to the 5.2.x patch branch. You can use ranges like `>= 5.0.0, < 6.0.0` or pin an exact release when the project needs strict control.

| Syntax | Meaning |
|---|---|
| `= 5.2.1` | Accepts only version 5.2.1 |
| `>= 5.0.0` | Accepts 5.0.0 upward if no other limits apply |
| `>= 5.0.0, < 6.0.0` | Accepts within major version 5 |
| `~> 5.0` | Accepts 5.x versions matching pessimistic constraint rules |
| `~> 5.2.0` | Accepts patches belonging to the 5.2.x branch |

Avoid overly wide constraints without an upgrade testing and review process. Overly narrow constraints can also prevent the project from receiving security patches or bug fixes. Pick a range balancing update flexibility and required stability.

## 4. Role of .terraform.lock.hcl

Terraform creates `.terraform.lock.hcl` to record selected provider versions and checksums of provider packages. This file ensures subsequent `init` runs install the chosen provider and verify downloaded packages.

Partial lock file example:

~~~hcl
provider "registry.terraform.io/hashicorp/aws" {
  version     = "5.40.0"
  constraints = "~> 5.0"
  hashes = [
    "h1:example-checksum-value",
  ]
}
~~~

Checksums in the example are illustrative, not valid values to use. Real lock files are generated or updated by Terraform via `init` and `providers lock`.

Commit `.terraform.lock.hcl` to version control alongside root module configuration. When other team members or CI run `terraform init`, Terraform installs the locked provider version instead of picking the newest version matching constraints on its own.

The lock file does not replace version constraints. Constraints define the set of allowed versions; the lock file records the specific version chosen from that set. The lock file also does not lock the Terraform CLI version and is not a lock file for module sources.

## 5. When does the lock file change?

When running normal `terraform init`, Terraform tries to keep the locked provider version as long as it still satisfies constraints. When changing version constraints or needing to select newer releases, you can run:

~~~bash
terraform init -upgrade
~~~

The `-upgrade` option tells Terraform to consider the newest versions satisfying constraints for providers and module dependencies. For providers, new selections are written to `.terraform.lock.hcl`. Therefore, treat the lock file diff as part of the pull request, not as generated boilerplate to ignore.

If you only want to add checksums for different runner platforms, use:

~~~bash
terraform providers lock -platform=linux_amd64 -platform=darwin_arm64
~~~

This command queries checksums for the specified platforms and updates the lock file. Only declare platforms the team actually needs to support. Inspect the diff before committing.

## 6. Reading the right provider upgrade guide

When upgrading a provider, open that provider's official release notes and upgrade guide. Choose the exact upgrade path from your current version to the target version. An upgrade guide may be organized by major version—for example from 4.x to 5.x—or by specific changes across releases.

When reading, focus on:

1. Source and target versions the guide applies to.
2. Minimum Terraform CLI version requirements.
3. Breaking changes and removed attributes.
4. Changes to names, types, or structures of arguments and nested blocks.
5. Changes to defaults, computed attributes, and resource behavior.
6. New, deprecated, or removed resources/data sources.
7. State migration, import, or resource address change requirements.
8. Known issues, API limits, and preparation steps before applying.

Do not read only the latest release note. When upgrading across multiple major versions, read the guides for each relevant major version or confirm whether the provider supports a direct upgrade path. Intermediate conversion steps may be mandatory.

## 7. Distinguishing breaking changes from compatible changes

Not every provider change forces HCL edits. A release may add new resources or fix bugs without affecting existing configurations. Breaking changes can render old configurations invalid or change behavior on `apply`.

| Change type | Example | Required action |
|---|---|---|
| Added resource/data source | Provider introduces a new resource type | Adopt when needed; verify CLI requirements and API permissions |
| Deprecated attribute | Old attribute still works with a warning | Switch to the replacement attribute per guidance |
| Removed attribute/resource | New schema no longer accepts the old name | Update HCL and check all modules using it |
| Changed data type | A string value becomes an object/list | Convert input structures and check module interfaces |
| Changed nested block | Old block becomes an argument or new block | Update HCL to match the new schema |
| Changed default or computed behavior | Provider applies a different default value | Inspect plan to determine if resources change |
| State schema migration | Provider changes how attributes are stored in state | Check migration guidance, back up, and test on a state copy |
| Provider bug fix | New release fixes API reads or updates | Plan may surface new diffs; review actual changes |

A deprecated attribute does not mean it was removed immediately. Read the removal timeline and version specified in the guide. Do not guess deprecation deadlines solely from plan warnings.

## 8. How provider schemas affect HCL

A schema describes the resource types, data sources, arguments, nested blocks, and attributes a provider supports. Schemas also specify data types, required/optional/computed properties, and traits such as `sensitive`.

For example, a resource may be declared as:

~~~hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  root_block_device {
    volume_size = 40
    volume_type = "gp3"
  }
}
~~~

If a new provider version alters nested block structure or argument names, the old configuration may fail validation. If the schema stays the same but the provider changes defaults or API logic, HCL may remain valid while `plan` shows diffs.

You can inspect installed provider schemas with:

~~~bash
terraform providers schema -json
~~~

JSON output is helpful for automated checks inspecting the current provider's schema. It does not replace upgrade guides, does not document every breaking change in release notes, and does not prove a configuration can upgrade safely.

## 9. Schema changes and state migration

State holds resource data in the way providers and Terraform use it to identify, refresh, and plan resources. When a provider changes its state storage schema, the provider may supply a mechanism to convert from the old state schema to the new schema.

This process is typically executed by the provider when Terraform reads state or refreshes resources with the new provider version, depending on implementation and version. Some providers include state upgraders to convert old data; some changes may require the operator to follow manual steps in the upgrade guide. If a provider cannot read the old state, `plan` can fail before producing actions.

Distinguish two types of changes:

- **Configuration schema:** the HCL structure Terraform accepts, including arguments, nested blocks, and data types.
- **State schema:** the stored data structure for resource instances, including schema version and how the provider interprets attributes.

Valid HCL does not guarantee old state converts automatically. Conversely, state may be upgraded by the provider while HCL still needs updates because an argument was removed. Handle both layers per official guidance.

## 10. Checking current versions and dependencies

Before upgrading, record the Terraform CLI, provider, and module versions currently used by the root module:

~~~bash
terraform version
terraform providers
~~~

`terraform version` shows the CLI and installed provider versions in the working directory. `terraform providers` shows provider requirements and dependency sources across the module tree, helping identify which module requires which provider.

You can also inspect selected versions in `.terraform.lock.hcl` and constraints in `required_providers` blocks. For registry modules, check `version` declared in `module` blocks; for Git modules, check pinned refs/tags/commits.

Do not upgrade a provider in an isolated child module without checking requirements of the root module and remaining modules. Terraform resolves provider versions at the root configuration level; multiple modules may require different constraints with no single version satisfying all.

## 11. Step-by-step upgrade workflow

A safe workflow can proceed as follows:

1. Identify current Terraform CLI, provider, and module versions.
2. Select target version based on feature, bug-fix, or security needs.
3. Read upgrade guides and release notes from the current version to the target version.
4. Check minimum Terraform CLI requirements and adjust `required_version` if needed.
5. Create a dedicated change branch, preserving current HCL and lock file state.
6. Back up state per backend procedures and verify recoverability.
7. Update version constraints in `required_providers`.
8. Run `terraform init -upgrade` to select the new provider and update the lock file.
9. Update HCL to match the new schema and migration guidance.
10. Run `fmt`, `validate`, and appropriate module checks.
11. Generate a plan and carefully inspect diffs, replacements, destroys, and computed/default changes.
12. Test in non-production environments before deploying to production.
13. Review the lock file, plan artifact, and obtain approval before `apply`.
14. After `apply`, verify state, actual resources, and critical operational flows.

If upgrading both Terraform CLI and providers, split them into separately reviewable changes whenever possible. Changing multiple components simultaneously makes it harder to isolate the cause when `validate` or `plan` fails.

## 12. Backing up state before upgrading

Before an upgrade that can modify state, use a backup mechanism suited to your backend. For state accessible via CLI, you can export a copy:

~~~bash
terraform state pull > state-before-provider-upgrade.json
~~~

Backup files can contain passwords, tokens, connection strings, and sensitive metadata. Store them in an encrypted location, restrict read access, and never commit them to Git or print them in pipeline logs. For remote backends, enable versioning or snapshots supported by the service and test the restore procedure.

Backups must match the exact backend, workspace, account, and timestamp. An old state file from a different workspace cannot substitute for a production backup. Before migrating, clarify how recovery works and who has permission to execute it.

## 13. Reading the plan after changing providers

After initializing with the new provider and updating HCL, run:

~~~bash
terraform plan -out=provider-upgrade.tfplan
terraform show provider-upgrade.tfplan
~~~

When reviewing, categorize every change:

- In-place update due to changed configuration values.
- Replacement due to a new attribute or schema requiring resource recreation.
- Destroy/create due to resource type or address changes.
- Diff due to changed default/computed behavior in the provider.
- Unknown values appearing because dependencies or data sources are evaluated later.
- Drift from live infrastructure detected during refresh.

Do not assume every diff appearing after an upgrade is a breaking change. A new provider might fix a bug in reading data or return more accurate values, causing `plan` to surface previously undetected drift. Cross-reference release notes, live cloud state, and desired configuration to determine the cause.

Plan artifacts can contain sensitive data. Protect access permissions and apply the exact reviewed plan file; if state or configuration changes invalidate the plan, generate and review a new plan.

## 14. Handling renamed or removed resources

When a provider changes a resource type or module structure is refactored, distinguish Terraform address changes from changes to the actual underlying object.

If only changing the address within the same state while keeping the same resource type and object, use a `moved` block so Terraform knows the mapping from old to new address:

~~~hcl
moved {
  from = aws_instance.web
  to   = aws_instance.application
}
~~~

`moved` blocks are not tools for converting resources across incompatible provider types or replacing state schemas. If the provider upgrade guide requires `import`, state moves, or dedicated migration steps, follow the provider's exact procedure.

When a resource type is removed, do not delete the HCL block before understanding state impact. Deleting the block can cause Terraform to propose destroying the resource. If the resource must be replaced with a new type, plan data migration, imports, or cutover properly and review plans on both sides.

## 15. Upgrading providers across major versions

Major versions generally carry a higher likelihood of breaking changes, though you should not assume every major version has identical impact. Read the corresponding upgrade guide and upgrade along the path supported by the provider.

For example, if a project is on provider 4.x and wants to move to 6.x, you may need to address 5.x changes before moving to 6.x. Even if the guide allows a direct jump, verify migration preconditions and documented intermediate steps.

Do not simply change a constraint from `~> 4.0` to `~> 6.0` and apply immediately. First update HCL for breaking changes, run `init -upgrade` on a separate branch, and review the lock file and plan in a test environment. If a major version requires a newer Terraform CLI version, upgrade the CLI along a compatible path first.

## 16. Testing and controls in CI/CD

Upgrade pipelines should be reproducible and use reviewed dependency selections:

~~~bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
~~~

These commands check syntax and schemas without initializing a backend. To generate plans against real state, use an authorized job or working directory and initialize the proper backend:

~~~bash
terraform init
terraform plan -out=upgrade.tfplan
~~~

Do not treat `init -backend=false` as a substitute for checking backends or production plans. If the same working directory switches from backendless validation to planning with a real backend, reinitialize the backend per project procedures and verify the right workspace/state before planning.

Checks should include:

- Terraform CLI version satisfies `required_version`.
- Provider versions are locked in `.terraform.lock.hcl`.
- Provider/module requirements do not conflict.
- HCL is formatted and validated.
- Plan shows no unexpected destroys/replacements.
- Integration or acceptance tests for critical resources.
- Verification of IAM permissions, endpoints, connectivity, and health checks post-deployment.
- Plan artifacts tied to commits and protected.

When CI runs across multiple OSes or architectures, the lock file needs checksums for all supported platforms. Use `terraform providers lock` with an explicit platform list rather than letting individual runners edit the lock file outside review.

## 17. Rollback strategy when an upgrade fails

Provider rollback is not simply changing the version constraint back to the old version. State may have been converted to a new schema version by the new provider, or resources may have changed on the cloud. The old provider may fail to read the new state or interpret data differently.

Before upgrading production, identify:

1. Previous provider version and corresponding lock file.
2. Restorable state backup or backend version.
3. Whether the old provider can read state after migration.
4. Whether resources were replaced or had data altered.
5. Whether snapshot restoration, imports, or state moves are required.
6. Who has authority to execute rollback and how recovery is verified.

If `apply` has not run yet and only `init`/`plan` failed, you can usually revert to the previously reviewed constraints/lock file. If `apply` already ran and the new provider changed state or infrastructure, evaluate live state and resources before restoring. Never overwrite state with an old backup when live infrastructure has already changed without a reconciliation plan.

## 18. Common upgrade errors

| Situation | Common cause | Resolution |
|---|---|---|
| Terraform CLI fails `required_version` | Runner uses a binary too old or too new for the constraint | Pick a matching CLI version and align local/CI |
| No provider version satisfies constraints | Root module and child module constraints conflict | Inspect `terraform providers` and adjust constraints intentionally |
| Lock file reports checksum mismatch | Package hash differs, mirror mismatch, or platform missing | Verify package source, registry/mirror, and run `providers lock` for right platforms |
| Unsupported argument after upgrade | Argument was renamed or removed from schema | Read upgrade guide and update HCL |
| State unreadable after upgrade | Provider does not support upgrading old state schema or migration required | Check state migration docs and test on a state copy |
| Plan proposes mass replacements | Default/computed behavior or ForceNew attribute changed | Analyze each resource, compare release notes, and test in an isolated environment |
| `init` changes many dependencies | Used `-upgrade` across the whole module/provider tree | Review each lock file and module selection change |
| Provider rollback fails | State schema was upgraded or resources changed | Verify state compatibility; use planned backup/restore |

## 19. Best practices

Treat Terraform and provider upgrades as planned infrastructure changes. Record current versions, read the upgrade guide from the exact source version, identify breaking changes, back up state, and upgrade in a separate branch. Keep the lock file in version control, inspect new schemas, and read plans before applying.

Separate CLI, provider, and module upgrades into independently reviewable steps whenever possible. Test in lower-risk environments first, inspect replacements/destroys, and prepare rollback plans grounded in state compatibility. Never assume reverting a version constraint automatically restores state or resources.

Controlled version management keeps Terraform configurations consistent between developer machines and CI/CD while helping teams understand schema impact. When upgrade guides, lock files, state backups, and plan reviews are handled together, provider upgrades become auditable, explainable, and recoverable by process.
