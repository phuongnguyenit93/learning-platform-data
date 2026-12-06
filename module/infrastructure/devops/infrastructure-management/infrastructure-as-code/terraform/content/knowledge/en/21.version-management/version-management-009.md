# Testing upgrades on a small scope before critical environments

## Why test upgrades in stages?

A Terraform upgrade can involve multiple components: the Terraform CLI, providers, shared modules, and internal modules. Each component has its own version management method and impact scope. A new provider version can change schemas, default values, or attribute handling; a new module can change resource addresses, inputs/outputs, or dependency order; a new Terraform CLI can change configuration validation and planning behavior.

If you upgrade directly in production, a seemingly minor change can trigger replacements, destroys, unexpected updates, or state reading errors. A safer approach is testing the upgrade on a small scope with separate state, representative data, and restricted permissions, then expanding through dev, staging, and finally critical environments.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, upgrade testing is part of controlled version management. The goal is not merely confirming `terraform init` succeeds, but also evaluating plans, state compatibility, provider behavior, outputs, the dependency graph, and post-apply results before rolling out changes broadly.

## Distinguishing version layers to manage

A Terraform configuration has multiple independent version layers. Identify which layer is being upgraded to pick the right controls.

| Component | How it is declared/controlled | Impact to evaluate |
|---|---|---|
| Terraform CLI | `required_version` and toolchain version on machines/CI | Syntax, `plan`/`apply` behavior, state readability, and provider compatibility |
| Provider | `required_providers`, version constraints, and `.terraform.lock.hcl` | Resource/data source schemas, API behavior, computed attributes, and state migration |
| Registry module | `source` and `version` in `module` block | Inputs/outputs, resource addresses, defaults, dependencies, and breaking changes |
| Git module | `source` with `ref` or revision | Module contents at the selected commit/tag |
| Internal module | Repository version/revision convention and release workflow | Interface compatibility, resource address migrations, and deployment behavior |

Do not bundle all changes into a single upgrade without a clear reason. Separating layers makes it easier to pinpoint causes when plans change and clarifies rollback paths.

## Managing the Terraform CLI version

The Terraform CLI is the tool executing the configuration. The root module can restrict supported CLI versions with `required_version`:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

`required_version` checks the Terraform CLI version; it does not install or auto-upgrade Terraform. Developer machines and pipelines still need to select a specific version via toolchain management tools or controlled images.

Before upgrading the CLI, record the version in use:

```bash
terraform version
```

Then select the target version, read release notes, and check compatibility requirements. Test on a dedicated branch or test runner using the exact configuration and test state. Do not upgrade the CLI simultaneously with multiple provider/module changes if the goal is determining precisely what altered plans.

`required_version` is an accepted version range, not a single-version lock. If an organization needs consistent CI results, pin the Terraform CLI version in runner configs or version managers and align across pipelines.

## Provider version constraints

Providers are declared in `required_providers`. Version constraints specify which provider versions the configuration accepts:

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

Common patterns:

| Constraint | Accepted range |
|---|---|
| `"= 5.31.0"` | Only version `5.31.0` |
| `">= 5.20.0, < 6.0.0"` | From `5.20.0` up to before `6.0.0` |
| `"~> 5.0"` | From `5.0.0` up to before `6.0.0` |
| `"~> 5.31.0"` | From `5.31.0` up to before `5.32.0` |

The `~>` operator allows updates within a compatibility scope determined by the number of version components. Read constraints carefully: `~> 5.0` is broader than `~> 5.31.0`.

Constraints do not record the installed version themselves; they only describe the valid version set. Terraform uses the lock file to record the specific provider selection and package checksums.

## Role of .terraform.lock.hcl

`.terraform.lock.hcl` is a dependency lock file created by Terraform to record selected provider versions and checksums verifying packages. This file ensures subsequent `terraform init` runs across different machines or runners use the same provider selection, as long as constraints still allow it and packages match the platform.

Abbreviated example:

```hcl
provider "registry.terraform.io/hashicorp/aws" {
  version     = "5.31.0"
  constraints = "~> 5.0"
  hashes = [
    "h1:example-checksum-placeholder"
  ]
}
```

This is only a structural example; do not write placeholder checksums into a real lock file. Terraform generates and verifies real hashes when initializing providers.

The lock file applies to provider dependencies. It does not lock the Terraform CLI version and does not act as a version lock for registry modules. For registry modules, declare `version` in the `module` block; for Git modules, pin an appropriate `ref` or revision.

Commit `.terraform.lock.hcl` to version control so teams and CI share the same provider selection. When upgrading providers, review the lock file diff as part of source code changes. Do not delete the lock file merely to fix `init` errors; doing so can cause Terraform to pick a different version within constraints.

## Intentional provider upgrades

Normally, `terraform init` keeps the provider selection in the lock file if it still satisfies constraints. To ask Terraform to find the newest version matching current constraints, use:

```bash
terraform init -upgrade
```

This command can update provider selections in the lock file and can also upgrade module dependencies per declared source/version rules. Therefore, before using it in a provider-only upgrade, confirm module sources are explicitly pinned and review the full diff after `init`.

Controlled workflow:

1. Create a dedicated upgrade branch.
2. Confirm version constraints and current provider versions in the lock file.
3. Choose the target version and read release notes, deprecations, and breaking changes.
4. Adjust constraints if needed to bound the upgrade scope.
5. Run `terraform init -upgrade` in the test working directory.
6. Review `.terraform.lock.hcl` to see which providers changed and which versions were picked.
7. Run `terraform validate` and generate a plan against test state.
8. Inspect replacements, destroys, changed computed attributes, and unknown values.

In CI, ensure the lock file is used exactly as reviewed. Use read-only lock file mode during `init`:

```bash
terraform init -lockfile=readonly
```

This mode causes the pipeline to fail if lock file modifications are needed rather than silently writing dependency selections. Only enable it after the lock file has been generated and committed for the runner platforms.

## Upgrading modules

Modules from the Terraform Registry can declare version constraints directly inside the `module` block:

```hcl
module "network" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "5.8.1"

  name = "production"
  cidr = "10.60.0.0/16"
}
```

With Git modules, pin tags or commit revisions:

```hcl
module "application" {
  source = "git::https://example.com/platform/application.git?ref=v2.4.0"
}
```

Do not use continuously changing branches like `main` for reproducible deployments unless the pipeline has a mechanism to lock resolved, fully reviewed revisions. Module sources/versions should clearly reflect the exact version of content in use.

Module upgrades can change:

- Names, types, or required status of input variables.
- Output names or returned data structures.
- Resource types, resource addresses, and `for_each` keys.
- Defaults, tags, encryption, or security configurations.
- Dependency graphs, lifecycle meta-arguments, and replacement behavior.
- Provider version constraints and Terraform CLI requirements.

Read the module's changelog and migration guide before upgrading. If a module changes resource addresses, inspect `moved` blocks or migration guidance so Terraform does not mistake a rename for destroying old resources and creating new ones.

## Creating a small, isolated test scope

A valuable upgrade test uses a representative configuration with a low blast radius. Pick a test root configuration or isolated dev environment using a separate backend key/state and an account/project with restricted permissions.

The test scope should:

- Use the exact module and provider versions intended for broader rollout.
- Include key resource types and features used in production.
- Have similar input data without containing sensitive production data.
- Use separate state, separate backend, or workspaces only when permission boundaries and lifecycles fit.
- Avoid using credentials with permission to alter production if the test does not need them.
- Support creating and tearing down resources within bounded cost, quotas, and time.

CLI workspaces only separate state; they do not automatically create accounts, credentials, or security boundaries. When testing must guarantee no production impact, use separate accounts/projects, deployment identities, backends/policies, and least-privilege pipelines. Never treat a workspace named `test` as sufficient isolation.

A small test does not have to contain only a single resource. It needs to be representative enough to exercise schemas and dependencies at risk, while staying limited to a recoverable and observable scope.

## Upgrade workflow from small to large

A staged rollout catches problems before they affect critical environments.

### Stage 1: Prepare and evaluate changes

- Record current Terraform CLI, provider, and module versions.
- Identify target versions, upgrade rationale, and support timelines.
- Read release notes, deprecations, and breaking changes.
- Review affected resource types, data sources, and module interfaces.
- Identify which state will be tested first and who is responsible for review.

### Stage 2: Test in dev or sandbox

Create a dedicated branch, update constraints or module versions, run `init` as planned, and review the lock file. Then run:

```bash
terraform fmt -check
terraform init
terraform validate
terraform plan -out=upgrade-dev.tfplan
```

Review the entire plan, especially replace/destroy actions, `count`/`for_each` changes, unknown values, and outputs. If the plan looks right, approve and apply the saved plan to test state. After `apply`, verify live resources, health checks, and logs.

### Stage 3: Test in staging

Apply the exact same version set tested in dev. Do not run `init -upgrade` independently so staging picks a different newer version; use the reviewed lock file and module sources/revisions. Generate a new plan against staging state, since staging state and environment data may differ from dev.

Check integrations, service connectivity, permissions, outputs, logging, metrics, and operational procedures. If issues arise, halt rollout and fix them on the upgrade branch before retrying.

### Stage 4: Controlled rollout to production

Expand to production only after dev and staging succeed. Back up state per policy, verify backend/workspace, generate a new plan against production state, and require independent review. Apply the approved saved plan, monitor `apply`, and run post-deployment checks.

Never use a saved plan from dev or staging to apply to production. Saved plans are bound to the exact state and data of that plan run; each environment must have its own plan.

## Reading plans during upgrades

Provider or module upgrades can produce broader diffs than routine input changes. Read both the summary and every resource:

| Signal in plan | What to inspect |
|---|---|
| `~` update in-place | Which attributes change; whether the API causes downtime or side effects |
| `-/+` destroy then create | Why replacement is needed; whether data is lost or dependents are disrupted |
| `+/-` create then destroy | Whether the platform permits coexistence; whether quotas or names conflict |
| `known after apply` | Which values are unknown; whether `for_each` keys or `count` lengths are affected |
| Resource addresses disappearing/appearing | Whether module paths, `for_each` keys, or resource names changed; whether `moved` blocks are needed |
| Many resources changing at once | Whether caused by new provider defaults/schemas, module refactoring, or pre-existing drift |

Do not judge success solely by a plan running error-free. A plan can be syntactically valid while still proposing unwanted replacements or security changes. Compare actions against upgrade goals and operational requirements.

Do not use `-target` as a default canary strategy to apply only part of the graph. Targeted plans can miss related changes and leave deployments in confusing states. To test a small slice, build an explicitly designed test root configuration or state with proper resource boundaries.

## Backing up state and preparing rollback

Before the first `apply` with new versions, ensure a state copy and backend recovery capability are in place. You can export the currently selected state:

```bash
terraform state pull > state-before-upgrade.json
```

State files can contain sensitive data; store them in a protected location and never commit them to Git. For remote backends supporting versioning, verify version history and restoration procedures. When using multiple workspaces, back up and record each workspace individually.

Distinguish rollback paths by change type:

- If only code/constraints changed and `apply` has not run, you can usually revert to the prior commit and old lock file.
- If new providers/modules already ran `apply`, state may have been updated or schema-migrated; older versions might fail to read the new state.
- If resources were replaced or destroyed, reverting code does not automatically recover lost data or resources.
- If a module changed resource addresses, inspect `moved` blocks and bindings before reverting.

Never assume downgrading a provider is always safe. Some providers introduce new state schemas unsupported by older versions. Before upgrading production, check provider docs on state compatibility and prepare a tested recovery method. Restore state backups only when you fully understand operations that occurred after the backup; overwriting newer state with an older snapshot can lose bindings and updates.

## Example provider upgrade workflow

Suppose a project uses AWS provider `5.31.0` and wants to test an update within the same major version. Initial configuration:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.31.0"
    }
  }
}
```

After reading release notes and picking an appropriate version, the team can update the constraint on an upgrade branch, for example:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.32.0"
    }
  }
}
```

Then run `terraform init -upgrade`, review `.terraform.lock.hcl`, validate, and plan against test state. If the selected version is unsuitable or the lock file has unexpected changes, stop and adjust constraints before applying.

Once testing passes, commit the reviewed configuration and lock file. Staging and production use that same commit/revision, though each environment generates its own plan and goes through its own approval workflow.

## Controlling upgrades in CI/CD

Pipelines should separate dependency update steps from routine deployment steps:

1. Dependency update job runs on a separate branch, updating constraints, module versions, and lock files.
2. CI checks formatting, validation, and appropriate module tests.
3. Reviewers inspect changelogs, lock file diffs, and test environment plans.
4. Pipeline deploys to dev, then staging, using the exact same locked dependency set.
5. Production requires its own plan, an approval gate, and restricted apply permissions.
6. After `apply`, the pipeline or operations system checks health, metrics, and logs.

In normal deployment pipelines, avoid running `terraform init -upgrade` every time because it can pick newer dependencies within constraints and alter results without a matching lock file commit. Use `terraform init` with the reviewed lock file; to prevent pipelines from modifying the file, use `-lockfile=readonly`.

Plan artifacts can contain sensitive information and computed actions. Restrict read access, keep plan or state files out of public artifacts, and apply only plans generated for the exact backend/workspace/environment.

## Common mistakes and troubleshooting

**Upgrading multiple components simultaneously.** When plans change, it is hard to identify the cause. Separate CLI, provider, and module changes into clearly scoped changes unless compatibility mandates upgrading together.

**Deleting `.terraform.lock.hcl` to force updates.** This discards controlled provider selections. Run `terraform init -upgrade` in an upgrade branch and review diffs instead of deleting the lock file.

**Assuming the lock file locks modules and the CLI.** The lock file records provider selections. Pin Terraform CLI in the toolchain and pin modules via `version` or Git revisions.

**Running `init -upgrade` in every pipeline.** Runners can select different providers over time. Use the committed lock file and update dependencies only through a separate review workflow.

**Using workspaces as a security boundary for testing.** Workspaces only separate state. Use separate accounts/projects, credentials, backends, and policies when isolation from production is needed.

**Applying despite a plan showing many replacements just because validate passed.** `validate` checks configuration syntax/structure; it does not confirm runtime actions are safe. Review every replacement, data impact, and dependency before `apply`.

**Assuming rollback is just downgrading versions.** State schemas may have been migrated by the new provider; resources may have been replaced or deleted. Prepare state backups, backend versioning, and recovery plans beforehand.

**Using `-target` to upgrade individual resources in production.** Targeted apply is not a general rollout strategy and can skip dependencies. Design test scopes with separate state/root configurations.

## Checklist before expanding an upgrade

| Item | Pass criteria |
|---|---|
| Upgrade scope | Clearly identified which CLI, provider, or module changed |
| Compatibility | Read release notes, deprecations, and migration guides |
| Versions | Constraints and toolchain pinned per policy |
| Lock file | `.terraform.lock.hcl` reviewed and committed |
| Module sources | Registry versions or Git revisions pinned |
| Test environment | Separate state, restricted permissions, and representative data |
| Plan | No unintended create/replace/destroy; all diffs explained |
| Test apply | Succeeded and verified via health/logs/metrics |
| Rollback | State backups, backend versioning, and schema compatibility plan ready |
| Staging | Verified on exact dependency revisions intended for production |
| Production | Separate plan, approval gate, and accountable owner |

## Conclusion

Testing upgrades on a small scope catches CLI, provider, module, and state issues before they affect critical environments. Manage version constraints, Terraform CLI, provider lock files, and module sources separately; set up test state with appropriate permission boundaries; read release notes, review lock files and plans; then roll out sequentially through dev, staging, and production. Back up state and prepare rollback plans before the first `apply`, as provider downgrades are not always compatible with upgraded state. Expand rollout only after resource behavior, dependencies, data, and applications are verified within the small scope.
