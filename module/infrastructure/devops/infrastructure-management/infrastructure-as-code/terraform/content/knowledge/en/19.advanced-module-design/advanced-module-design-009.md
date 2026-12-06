# Testing Compatibility and Preparing Upgrade Guides for Users

## 1. Why do modules need compatibility testing?

Terraform modules are often consumed by multiple root modules and multiple teams. A minor change to inputs, outputs, provider constraints, or resource addresses can affect environments deployed long ago. A module may pass `terraform validate` in the author's repository yet fail when called from another root module, executed with a different provider version, or upgrading existing state.

Compatibility testing verifies that the module works within its published version range and honors the contract users depend on. Upgrade guides help users understand what changed, which configurations need adjustment, whether state requires migration, and what to check before applying.

Both activities must go hand in hand:

- **Compatibility testing** provides technical evidence that the module works across supported Terraform/provider versions and calling patterns.
- **Upgrade guidance** translates technical changes into concrete steps users follow to upgrade safely.

A release featuring only a brief changelog without noting impacts on state or resource lifecycles is rarely sufficient for modules managing critical infrastructure.

## 2. Identifying compatibility dimensions

Compatibility should not be reduced to whether configurations parse cleanly. A module carries multiple contracts that require verification:

| Compatibility dimension | What to confirm | Risk example |
| --- | --- | --- |
| Terraform CLI | Minimum CLI version and supported versions | Using syntax or features only available in newer CLIs |
| Provider | Source address and provider version range | Resource attributes renamed or behavior altered |
| Module interface | Names, types, defaults, and validations of inputs/outputs | Making an input required causes old root modules to fail validation |
| Resource address | Resource/module addresses in state | Renaming a resource prompts Terraform to propose destroy/create |
| Infrastructure behavior | Create, update, replace, and delete outcomes | Changing a default forces server replacement |
| Examples | How users call the module | Examples no longer work with the new interface |
| Platform/API | Services, regions, or provider features used | API changed or feature unavailable in a region |
| Operations | Backup, migration, rollback, and deprecation | Users cannot safely revert to the previous version |

Before designing tests, explicitly write down which Terraform and provider versions the module supports, which public inputs/outputs are committed, and which changes can affect existing resources.

## 3. Publishing supported version ranges

Modules declare Terraform and provider versions inside the `terraform` block:

```hcl
terraform {
  required_version = ">= 1.5.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 7.0"
    }
  }
}
```

The constraints above are illustrative examples. Actual version ranges must be grounded in the lowest tested version and the provider versions the module genuinely supports. Do not declare an overly broad range simply because the current configuration happens to validate.

`required_version` describes the range of Terraform CLI versions that can run the module. `required_providers` describes provider sources and accepted provider versions. Consuming root modules must satisfy both their own constraints and those of all child modules simultaneously.

For reusable modules, avoid overly narrow constraints without technical justification. Overly broad constraints, conversely, can allow untested versions. Select evidence-backed ranges, document them in the README, and expand them only after adding tests.

## 4. Building a compatibility matrix

A matrix helps teams determine which version combinations to test. You do not need to run every conceivable combination; prioritize boundary points and versions explicitly committed to users.

Example matrix for an AWS module:

| Terraform CLI | AWS provider | Purpose |
| --- | --- | --- |
| Minimum published version | Lowest version in range | Verify module runs on the minimum supported setup |
| Minimum published version | Latest supported version | Check provider changes while keeping CLI at lower bound |
| Team's current stable CLI version | Lowest version | Catch differences between older and newer CLIs |
| Team's current stable CLI version | Latest supported version | Test the common target combination |
| New CLI version under evaluation | Upcoming provider version | Detect changes early before widening constraints |

The matrix should indicate which combinations are mandatory versus pre-release experimental checks. If a major provider version is not yet supported, do not let users assume compatibility merely because version constraints allow installing it.

As provider or version counts grow, test boundaries: minimum version, recommended version, and latest version in the supported range. Combinations with a history of bugs or major API changes should be added explicitly.

## 5. Checking lock files and provider version selection

Consuming root modules usually have a `.terraform.lock.hcl` recording specific provider versions and checksums. This file keeps provider selections consistent across initializations within that root module.

During compatibility testing:

- Use `terraform init` to test combinations pinned in the lock file.
- Run `terraform init -upgrade` in a separate test job or branch to evaluate newer versions within constraints.
- Review lock file changes instead of blindly committing every upgrade.
- Check provider source addresses, not just local names like `aws`.
- Do not share a root module's lock file as if it locked Registry module versions; providers and module sources use different version-selection mechanisms.

Registry modules accept `version` in the `module` block; Git modules are typically pinned via tags or commit refs. Provider versions are resolved via `required_providers` and the consuming root module's lock file.

## 6. Testing module configuration and interfaces

Static checks form the first layer:

```bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
```

`terraform fmt -check -recursive` checks Terraform file formatting across the directory tree. `terraform init -backend=false` initializes providers/modules without connecting to a live state backend. `terraform validate` validates syntax and internal configuration correctness.

These commands do not prove cloud resources will succeed in creation, validate all real-world inputs, or replace `plan` or integration tests. Combine them with deeper checks.

### 6.1. Checking the input contract

For each input, verify:

- Do the name and data type match the README?
- Do required variables have appropriate validations?
- Are defaults safe and predictable?
- Do maps/lists handle empty, single-element, and multi-element cases properly?
- Are identifier keys unique and stable?
- Do error messages help users fix bad inputs?

For example, CIDR variables should reject invalid strings or values outside the module's supported scope. Complex rules can be verified using Terraform tests or an external test harness.

### 6.2. Checking the output contract

Verify outputs carry the names and types published in documentation. If users reference `module.network.vpc_id`, renaming that output can break validation for downstream configurations. Sensitive outputs must be marked `sensitive`, and documentation must note that state still stores data requiring protection.

If an output is a map keyed by `for_each`, keep key semantics consistent across versions. Switching between list and map can break contracts even if the output name remains identical.

## 7. Testing examples as user root modules

Each example should be tested from inside its own directory, since that mirrors how users invoke the module:

```text
examples/
  basic/
    main.tf
    variables.tf
    outputs.tf
  existing-network/
    main.tf
    variables.tf
    outputs.tf
```

For each example, verify:

1. Are source paths or Registry/Git refs valid?
2. Are provider requirements and version constraints complete?
3. Can inputs be supplied via variables or safe defaults?
4. Are outputs referenced with the right names and types?
5. Does the example depend on undocumented credentials or local files?
6. Does the plan create the resource scope described?
7. Do destroy instructions explain impacts and data to preserve?

Examples should not be unrunnable HCL snippets inside a README. Standalone root modules allow the team to test the public interface accurately and catch module changes that break legacy examples.

## 8. Using terraform test to verify behavior

Terraform provides the `terraform test` framework using `.tftest.hcl` or `.tftest.json` files. Introduced in Terraform 1.6.0, tests can run `plan` or `apply` and verify conditions with `assert` blocks.

Example `tests/network.tftest.hcl`:

```hcl
run "validates_network_configuration" {
  command = plan

  variables {
    name       = "test-network"
    cidr_block = "10.60.0.0/16"
    tags = {
      Environment = "test"
    }
  }

  assert {
    condition     = aws_vpc.main.cidr_block == "10.60.0.0/16"
    error_message = "VPC must use the exact input CIDR."
  }
}
```

This illustrative test assumes the module defines `name`, `cidr_block`, `tags` variables and an `aws_vpc.main` resource. Adjust addresses and variables to match your actual module.

Run tests with:

```bash
terraform test
```

Tests can run against real providers, so some configurations require credentials or service connectivity. From Terraform 1.7 onward, the framework supports mock providers to test scenarios without calling live cloud APIs:

```hcl
mock_provider "aws" {}

run "plans_network_without_cloud_credentials" {
  command = plan

  variables {
    name       = "test-network"
    cidr_block = "10.60.0.0/16"
  }

  assert {
    condition     = aws_vpc.main.cidr_block == "10.60.0.0/16"
    error_message = "VPC CIDR must match the input."
  }
}
```

Mock providers fit testing configuration and plan logic; they do not prove real APIs accept every attribute or that services can create resources. Keep real-provider integration tests in controlled environments.

### 8.1. Distinguishing plan tests and apply tests

Tests using `command = plan` check planning output without deploying real resources. Tests using `command = apply` can create live resources unless mocked or run in an isolated test environment.

`terraform test` manages dedicated state per test run and cleans up resources created by apply tests. Even so, never assume cleanup always succeeds during API failures or environmental issues. Inspect tests carefully before running, use dedicated accounts/projects, and monitor leftover resources afterward.

Never run apply tests against production. Test resources must carry identifiable names/tags, scoped permissions, and clear cleanup policies.

## 9. Integration testing with real providers

Some behaviors can only be verified against live APIs: IAM permissions, networking rules, service-accepted attributes, imports, in-place updates, and replacements. Integration tests should run in sandbox accounts or projects.

A typical workflow includes:

1. Provisioning a test identity with least-privilege permissions.
2. Initializing a dedicated test backend/state or using isolated test mechanisms.
3. Running `plan` and reviewing resource creation scope.
4. Applying in the sandbox environment.
5. Verifying outputs, resource attributes, and API/service health.
6. Modifying key inputs to test update/replacement behavior.
7. Testing `destroy` and confirming test resources are cleaned up.
8. Recording logs, provider version, Terraform version, and outcomes.

Never use production state for integration testing. Test data, cloud permissions, and resources must be isolated so test failures cannot affect live services.

## 10. Testing state and resource address compatibility

A module may evolve its internal structure while users already hold resource instances in state. Therefore, compatibility testing must check upgrades from old configurations to new configurations, not just fresh deployments.

Changes requiring attention:

- Renaming resources or data sources.
- Moving resources into or out of child modules.
- Changing `for_each` keys or `count` usage.
- Changing input/output types.
- Changing defaults that trigger resource replacement.
- Changing provider sources or requiring newer provider versions.
- Changing how an existing resource is created or managed.

When renaming resource addresses while keeping existing objects, use `moved` blocks:

```hcl
moved {
  from = aws_subnet.private
  to   = aws_subnet.application
}
```

For published modules, retain `moved` blocks across the versions users must traverse so Terraform can migrate state addresses. When multiple structural steps exist, provide versioned upgrade paths and test `plan` from legacy states.

Avoid making `terraform state mv` a routine step for every upgrade when `moved` blocks can handle it. If manual state manipulation is unavoidable, instructions must require backups, exact backend/workspace verification, locking, and post-migration plan review.

## 11. Classifying changes by compatibility level

Semantic Versioning (SemVer) provides a convention helping users gauge module change scope:

| Version type | Common changes | Example |
| --- | --- | --- |
| Patch `x.y.Z` | Bug fixes without altering the public contract | Fixing descriptions, validation conditions, or logic without breaking committed behavior |
| Minor `x.Y.0` | Backward-compatible feature additions | Adding optional inputs, new outputs, or new examples |
| Major `X.0.0` | Breaking changes | Removing/renaming inputs or outputs, changing types, changing defaults with major impact |

Terraform modules can introduce state or infrastructure breaking changes even when input/output names stay untouched. For example, changing resource addresses without migration causes Terraform to propose destroy/create; altering immutable attributes replaces resources; changing defaults can impact every consumer.

Thus, when selecting SemVer levels, assess HCL APIs, state addresses, resource behavior, and operational requirements together. Never use a patch release for changes that risk data loss or force users to rewrite configurations.

## 12. Preparing changelogs for each release

Changelogs should describe changes in terms of consumer impact rather than just listing modified files. Sections can include:

- **Added:** new inputs/outputs or capabilities.
- **Changed:** adjusted behaviors, defaults, provider constraints, or resource creation methods.
- **Deprecated:** old interfaces still present that will be removed in a future release.
- **Fixed:** resolved bugs and fix impacts.
- **Removed:** dropped components and their replacements.
- **Migration:** mandatory steps to transition state or configuration.

Example changelog entry:

```markdown
## 3.0.0 - 2026-11-30

### Changed
- Changed input `subnet_cidrs` from `list(string)` to `map(object(...))` to preserve stable keys.

### Migration
- Convert input configuration to a map keyed by subnet name.
- Instance addresses are mapped via `moved` blocks inside the module.
- Run `plan` in a test environment and confirm zero unintended destroys.

### Compatibility
- Terraform >= 1.5.0
- AWS provider >= 5.0, < 7.0
```

Dates, versions, and details here are examples. Actual changelogs must accurately reflect the released artifact.

## 13. Writing upgrade guides per upgrade path

Upgrade guides should tell users their starting point, target version, required edits, and how to verify success. Never write merely "bump the version in the module block and run init".

An upgrade guide should cover:

1. **Scope:** which source versions are supported and which target version is covered.
2. **Prerequisites:** Terraform CLI, providers, permissions, backups, and backend/workspace state.
3. **Interface changes:** renamed, retyped, added, or removed inputs/outputs.
4. **Resource changes:** resource addresses, `count`/`for_each`, provider mappings, and lifecycles.
5. **State migration:** `moved` blocks, required state commands, or changes that cannot migrate automatically.
6. **Execution steps:** HCL edits, `init`, `validate`, `plan`, and review.
7. **Post-upgrade checks:** outputs, resource IDs, health checks, and drift.
8. **Failure handling:** where to stop, which artifacts to keep, and whom to contact.
9. **Rollback limits:** when reverting to the previous version is safe vs. when forward-fixing is required.

When supporting upgrades across multiple old major versions, write separate upgrade paths or a migration path table. For instance, `1.x -> 2.x -> 3.x` may require two distinct migration steps; never assume users can jump directly from any old release to the newest one.

## 14. Sample user upgrade guide

Sample template for upgrading a module from `2.x` to `3.0.0`:

```markdown
# Upgrade guide: 2.x to 3.0.0

## Before you begin
- Confirm Terraform >= 1.5.0.
- Create a state backup following backend procedures.
- Record the workspace and environment being upgraded.
- Read the 3.0.0 changelog and identify inputs currently in use.

## Breaking changes
- `subnet_cidrs` (`list(string)`) is replaced by `subnets` (`map(object(...))`).
- Output `subnet_ids` is now a map keyed by subnet key.

## Update configuration
1. Convert the CIDR list into a map with stable keys.
2. Update output references in the root module.
3. Bump the module version to `3.0.0`.

## Migrate and review
1. Run `terraform init -upgrade`.
2. Run `terraform validate`.
3. Run `terraform plan -out=tfplan`.
4. Verify `moved` blocks and confirm zero unintended destroys.
5. Review/approve the plan per environment workflow.
6. Apply the approved saved plan.

## Verify
- Check VPC/subnet IDs and route table associations.
- Run health checks for dependent workloads.
- Confirm no unexpected drift remains.
```

The example above is a template; migration steps must be filled in with the actual inputs/outputs, resource addresses, and conditions of your module. Never instruct users to run `apply` before clearly identifying destroy/replacement actions.

## 15. Designing a deprecation roadmap

When retiring inputs or outputs, provide a deprecation window whenever possible:

1. Announce the new interface and how to replace the old one.
2. Mark old elements as deprecated in the README and changelog.
3. Maintain backward compatibility across one or more minor releases if design allows.
4. Add warnings or suitable validations if users still pass legacy configurations.
5. State the target removal version and transition timeline.
6. Remove them in a major release accompanied by a migration guide.

Not every change can support two interfaces side by side. When compatibility cannot be preserved, explain why, clarify impact scope, and document the migration path.

Deprecation does not apply only to inputs and outputs. It can also apply to provider aliases, resource types, module sources, output shapes, state layouts, or retiring cloud features.

## 16. Rollback and upgrade limitations

Rolling back a module is not always as simple as reverting the version constraint. After applying a new version, state may have moved addresses, resources may have been replaced, or infrastructure attributes may have changed. Older module versions may not understand newer state or may plan unintended reverse changes.

Before releasing, determine:

- Can users revert to the old version before applying?
- After applying, are there any one-way state migrations?
- Must new `moved` blocks stay in place so consumers upgrading from older versions can migrate?
- Can recovery be achieved via a forward-fix instead of downgrading?
- Which state backups and data snapshots are required prior to deployment?
- Do resource replacements risk data loss or endpoint changes?

Once a migration is applied, the guide should explicitly state whether downgrading is supported. When safe rollback is impossible, describe forward-fix options, backup restoration, or controlled state recovery. Never promise that reverting a module version automatically reverses cloud changes.

## 17. Automating compatibility checks in CI

CI can tier checks for fast feedback and cost control:

| Tier | Checks | When to run |
| --- | --- | --- |
| Fast | Format, validate, structural and documentation checks | Every pull request |
| Module tests | `terraform test` with `plan` and mock providers where fitting | Every pull request |
| Example tests | Init/validate/plan standalone examples | Every pull request or pre-release |
| Version matrix | Minimum and recommended CLI/provider versions | Major pull requests and scheduled runs |
| Integration | Real provider in sandbox, apply/verify/destroy | Pre-release or high-risk changes |
| Upgrade test | Upgrading state/config from older version to new version | Before major releases or migrations |

Pipelines should archive the Terraform version, provider version, lock file, test results, and logs per job. If a version combination loses support, update the matrix and README in the same change.

Do not run every integration test on every commit if cost or runtime is prohibitive. Run fast checks frequently and schedule real-provider tests periodically, prior to releases, or when modifying critical resources.

## 18. Pre-release checklist

- [ ] Supported Terraform CLI and provider version ranges are clearly published.
- [ ] Compatibility matrix tested key boundary versions.
- [ ] Format, init, and validate all pass.
- [ ] Input/output contracts have matching tests and documentation.
- [ ] Standalone examples initialize and plan successfully.
- [ ] Terraform tests cover core logic and important failure cases.
- [ ] Integration tests ran for changes requiring live providers.
- [ ] Resource addresses and state migrations have been assessed.
- [ ] `moved` blocks are provided and retained as required.
- [ ] SemVer accurately reflects breaking-change severity.
- [ ] Changelog explains consumer impact.
- [ ] Upgrade guide includes pre/post steps, migration, and verification.
- [ ] Deprecations and removal timelines are announced.
- [ ] Rollback/forward-fix options and backup requirements are explained.
- [ ] Artifacts, logs, and test evidence are retained per policy.

## 19. Conclusion

Compatibility testing must cover Terraform CLI, providers, input/output contracts, resource addresses, infrastructure behavior, examples, and state migrations. A version matrix defines minimum and recommended combinations; `terraform validate`, `terraform test`, example checks, and integration tests supply evidence across levels.

Upgrade guides must clearly state source/target versions, breaking changes, input/output updates, state migrations, plan/review/apply procedures, post-deployment checks, and rollback limits. Combining SemVer, changelogs, deprecation policies, and CI compatibility checks helps users upgrade modules predictably, preserve existing resources, and reduce the risk of unintended changes.
