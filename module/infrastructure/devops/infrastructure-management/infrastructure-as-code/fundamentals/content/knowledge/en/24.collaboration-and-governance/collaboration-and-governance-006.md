# Upgrade Schedules for Tools, Providers, and Shared Components

An Infrastructure as Code (IaC) system depends on multiple components with independent release lifecycles: Terraform CLI, providers, shared modules, policies, plugins, and pipeline verification tools. If each team upgrades at different times, the same code can produce different results between local machines and CI/CD. Conversely, keeping every component on old versions for too long can cause the organization to miss security patches, bug fixes, and new compatibility capabilities.

A governed upgrade schedule helps an organization know which versions are in use, which components are approaching end-of-support, who is responsible for evaluation, and when changes are deployed. This schedule must balance stability with the need for updates, while providing clear testing, approval, and recovery workflows.

In module `DEVOPS_IAC_FUNDAMENTALS`, version governance helps teams maintain reproducible configurations, reduce cross-environment drift, and coordinate changes to shared modules/providers. This article focuses on building an inventory, pinning versions, establishing an upgrade schedule, and rolling out upgrades in stages.

## 1. Components Requiring Version Management

An IaC repository can rely on several types of dependencies. Each type has different declaration mechanisms, version locking, and upgrade risks.

| Component | Examples | Common Version Management Approach |
|---|---|---|
| IaC CLI | Terraform CLI or OpenTofu CLI | Pin version in tool config, runner image, or version manager |
| Provider | AWS, Azure, Google Cloud providers | `required_providers`, version constraints, and dependency lock file |
| Module | Network, IAM, database, logging modules | Registry version or explicit Git tag/commit |
| Policy | OPA/Rego, Sentinel, policy bundles | Version control, testing, and separate release versions |
| Verification tools | TFLint, Checkov, Trivy | Pin binary, container image, or action version |
| Pipeline/runtime | Runner images, actions, plugins, scripts | Pin images/actions and manage changes per release |
| Shared component | Foundational modules, templates, or wrappers | Owner, versioning, changelog, and compatibility policy |

Do not assume all of these components are locked by a single file. For example, `.terraform.lock.hcl` locks provider selections and corresponding checksums; it does not lock the Terraform CLI version or the versions of remote modules.

## 2. Why Is a Governed Upgrade Schedule Necessary?

Upgrades can bring:

- security patches for the CLI, providers, and supporting tools;
- provider/API bug fixes, improved stability, and better performance;
- support for new cloud platform services, attributes, or features;
- improved schemas, diagnostics, and developer experience;
- removal of unsupported or incompatible dependencies;
- standardized runtime environments between developer machines and CI/CD.

However, uncontrolled upgrades can cause:

- schema or default changes that produce unexpected plan diffs;
- providers altering how state is read, written, or migrated;
- new modules changing inputs/outputs or resource behavior;
- pipelines running a CLI version different from the one used during review;
- a shared module change simultaneously impacting multiple services;
- difficult rollbacks if state or resources were already updated to a new version.

An upgrade schedule turns update activity into a predictable process: with an inventory, an owner, a review deadline, and test evidence prior to release.

## 3. Building a Version Inventory and Assigning Owners

An organization cannot manage dependencies it does not know it is using. The first step is cataloging components by repository, root module, environment, and owning team.

Inventory details should include:

- component name, type, and distribution source;
- current version and declared constraint;
- latest version permitted or recommended by the organization;
- repositories, root modules, and environments using it;
- owner responsible for evaluation and upgrades;
- last updated date and planned upgrade cycle;
- support status, deprecations, and related security advisories;
- other affected dependencies or modules;
- test results and deployment status by environment.

Example inventory table:

| Component | Current Version | Target Version | Owner | Scope | Status |
|---|---|---|---|---|---|
| Terraform CLI | 1.6.x | 1.8.x | Platform | Root modules | Evaluating |
| AWS provider | 5.x | 5.y | Cloud foundation | Network, compute | Tested in staging |
| Network module | 2.3.0 | 2.4.0 | Network team | Dev, staging, prod | Pending rollout |
| TFLint | 0.x | 0.y | Developer platform | CI pipelines | Scheduled |

Version numbers in the table illustrate recording format only, not current version recommendations. Actual inventories must be generated from lock files, module configs, pipelines, and the organization's dependency management systems.

### Defining the Source of Truth

Agree on where the inventory or dependency dashboard lives so teams do not maintain conflicting lists. Repositories remain the source of truth for constraints and lock files of each root module; a central inventory aggregates scope, owners, and progress.

Do not automatically treat the latest version on a registry as approved for use. The organization may require a version that has been tested, certified, or verified for compatibility with other components.

## 4. Pinning the Terraform CLI Version

Terraform CLI controls how configurations are parsed, dependencies are initialized, plans are generated, and state is manipulated. If local machines and CI use different versions, check results or behavior may diverge.

CLI version constraints can be declared in the `terraform` block:

```hcl
terraform {
  required_version = ">= 1.6.0, < 2.0.0"
}
```

The constraint above is an illustrative example. Projects must select a compatible version range supported by the organization. `required_version` makes Terraform reject a CLI that violates the constraint, but it does not automatically install the right version.

To ensure every environment uses the same version, you can:

- pin the version in a tool version manager such as `tfenv`, `tenv`, or internal tooling;
- pin the CLI version in the runner container image;
- specify the exact version in the pipeline setup action/task;
- log `terraform version` in build output;
- update developer machines and CI on the same schedule.

Avoid floating container tags like `latest` for production pipelines. Use explicit versions or verified image digests so execution environments remain reproducible.

## 5. Managing Provider Versions and the Dependency Lock File

Providers handle communication with platform APIs. Provider changes can affect schemas, defaults, validations, refresh behavior, and state management.

Declare provider sources and constraints in `required_providers`:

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

The constraint `~> 5.0` allows compatible versions within the 5.x branch under Terraform's pessimistic constraint rules. Read constraint semantics carefully instead of assuming it pins one exact version.

### Role of `.terraform.lock.hcl`

After initialization, Terraform writes exact provider selections and checksums to `.terraform.lock.hcl`. Commit this file alongside the root module so subsequent `terraform init` runs use the exact verified selections.

In CI, you can run:

```shell
terraform init -lockfile=readonly
```

This option forbids automatically updating the dependency lock file. If constraints or provider selections need changing, the pipeline fails to prompt the team to update them intentionally in a pull request.

### When to Use `terraform init -upgrade`

```shell
terraform init -upgrade
```

This command tells Terraform to find newer provider and module versions matching declared constraints and update dependency selections as needed. It does not upgrade the Terraform CLI. Running `-upgrade` can alter `.terraform.lock.hcl` and module selections, so perform it on a dedicated upgrade branch, inspect diffs, and test before merging.

Never run `terraform init -upgrade` as a default step in every deployment pipeline. If dependencies silently change based on run timing, the same commit can yield different results across two deployments.

### The Lock File Does Not Lock Every Dependency

`.terraform.lock.hcl` applies to providers. Module versions must be managed via module source declarations, version constraints, or Git refs. Terraform CLI must also be pinned separately. Each dependency layer must be controlled to make the entire toolchain reproducible.

## 6. Managing Shared Module Versions

Shared modules can affect multiple repositories and services. Thus, modules need owners, release rules, changelogs, tests, and compatibility policies.

For modules from a Terraform Registry, declare a version:

```hcl
module "network" {
  source  = "example-org/network/cloud"
  version = "2.4.1"

  environment = var.environment
  cidr_block  = var.network_cidr
}
```

For Git sources, reference an explicit tag or commit:

```hcl
module "network" {
  source = "git::https://example.com/platform/iac-modules.git//network?ref=v2.4.1"
}
```

For critical deployments, avoid referencing moving branches like `main` or `develop`. Release tags should be protected so they cannot be moved; if stronger determinism is required, use a verified commit SHA.

### Semantic Versioning for Modules

If a module follows Semantic Versioning (SemVer), version increments typically mean:

- **Patch:** backward-compatible bug fixes without intentional interface changes.
- **Minor:** backward-compatible new features.
- **Major:** breaking changes requiring consumers to adjust.

For example, `2.4.1` may increment to `2.4.2` for a bug fix or `2.5.0` for a backward-compatible feature. Changing required inputs, altering output types, or changing resource behavior may warrant a major release. SemVer is useful only if teams adhere to it and test compatibility commitments.

### Module Interfaces Are Contracts

Components to treat as the module's API:

- input variables: names, types, defaults, and validations;
- outputs: names, types, and semantics;
- resource behavior: naming, lifecycle, and attributes that trigger replacement;
- provider requirements and aliases;
- assumptions about networking, identity, regions, and environments.

Interface changes require changelogs, migration notes, and update examples for consumers. Do not rename outputs or remove inputs without checking which repositories use the module.

## 7. Building an Upgrade Schedule

An upgrade schedule needs both a regular cadence and an emergency handling mechanism. No single frequency fits all components; cadence depends on criticality, upstream release velocity, security requirements, and testing capacity.

A reference model:

| Cadence | Activity | Expected Outcome |
|---|---|---|
| Weekly | Monitor security advisories, critical bugs, and deprecation notices | List of urgent issues requiring action |
| Monthly | Review CLI/provider/module versions and overdue dependencies | Prioritized upgrade backlog with owners |
| Quarterly | Execute planned upgrade batches, tests, and environment rollouts | Dependencies aligned to new baseline |
| Before end-of-support | Plan migrations and test compatibility | Zero reliance on unsupported versions |
| Upon critical vulnerability | Assess impact and release out-of-band patches | Reduced risk exposure window |

This is a sample schedule. Organizations must adapt it to security policies, operational needs, and each service's release calendar.

### Prioritizing Upgrades

Rank upgrades by:

1. Severity of vulnerabilities or bugs affecting production.
2. End-of-support or deprecation dates for the current version.
3. Impact on state, resource schemas, and APIs.
4. Number of repositories/modules using the component.
5. Testing capability and recovery options.
6. Operational benefits or needed features.

Do not prioritize solely because a new version has a higher number. A minor security patch can matter far more than a feature-packed major release with high migration risk.

## 8. Step-by-Step Upgrade Workflow

An upgrade should follow repeatable steps:

1. **Inventory:** identify the component, current version, constraints, lock files, and consumers.
2. **Impact analysis:** read release notes, deprecations, breaking changes, and minimum version requirements.
3. **Compatibility check:** verify compatibility across CLI, providers, modules, and pipelines.
4. **Upgrade branch:** implement changes in a separate branch or pull request.
5. **Dependency update:** update constraints/refs and intentionally refresh lock files.
6. **Static checks:** run formatting, validation, linting, policies, and unit/module tests.
7. **Plan review:** generate plans in representative environments; check create/update/replace/destroy.
8. **Canary rollout:** test in development or a low-risk scope.
9. **Staged promotion:** expand to test, staging, then production per approvals.
10. **Post-upgrade verification:** verify state, resources, monitoring, and pipelines.
11. **Inventory update:** record new versions, owners, results, and next review date.

If a step reveals unexpected changes, halt the upgrade for that scope and investigate. Do not bundle multiple independent major upgrades into one large change without clear justification and isolation capability.

## 9. Pre-Rollout Compatibility Testing

CLI, provider, or module upgrades require tests matching the type of change.

### Tool and Configuration Checks

- verify actual CLI version locally and in CI;
- run `terraform fmt -check`;
- initialize dependencies against the intended lock file;
- run `terraform validate`;
- run linters, policy checks, and security scans;
- check affected root modules and consumer modules.

### Plan Inspection

Post-upgrade plans may differ due to provider schemas, defaults, or refresh behavior. Classify diffs:

- expected diffs from intentional config changes;
- diffs from providers reading attributes differently;
- replacements due to ForceNew attributes or schema shifts;
- unintended destroy/create operations;
- changes to permissions, networking, encryption, or retention;
- changes to module outputs or inputs.

Never apply simply because validate passed. Plans must be reviewed against the target environment and state.

### Testing Shared Modules

For modules shared across teams, test:

- valid and invalid inputs;
- default behavior and major configuration branches;
- outputs and consumer contracts;
- resource creation and updates;
- lifecycle behavior, replacement, and destruction;
- policy/security baselines;
- usage examples from at least one representative consumer.

Fixtures or dedicated test root modules can validate compatibility without touching production. If tests must provision cloud resources, use sandbox accounts, restricted permissions, and controlled cleanup.

## 10. Rollout Across Environments

Do not upgrade every environment simultaneously if the component can affect resource schemas or state. A common sequence is:

1. **Development:** verify toolchain, modules, and providers function properly.
2. **Test:** run integration, policy, security, and regression tests.
3. **Staging:** rehearse plan/apply and verify release workflows close to production.
4. **Production canary:** deploy to a small scope or representative service if architecture allows.
5. **Production rollout:** expand on schedule, monitor, and halt if anomalies arise.

Each environment requires its own plan because state, variables, permissions, and actual resources differ. Never use a development plan to apply to production. The same dependency version can be promoted across environments, but plans must be generated from each environment's exact state and inputs.

### Choosing an Appropriate Canary

A canary should represent the resource types and behaviors under test while limiting blast radius. When upgrading a provider managing shared networking, testing first on an environment with similar network topology but fewer consumers helps surface errors before production changes.

Not every upgrade modifies resources. You can upgrade CLI/provider versions, run validate and plan to prove zero unexpected changes before deciding to roll out apply.

## 11. Governing Shared Module Changes

A shared module can be used by many teams simultaneously. A new release can affect multiple services even if only one team maintains the module.

For sound governance:

- assign maintainers and technical owners;
- use immutable version tags or registry releases;
- maintain changelogs and migration guides;
- test modules prior to release;
- identify consumers and versions currently in use;
- announce deprecations before removing inputs/outputs;
- provide a time-bounded transition period;
- track adoption and consumers still on older versions.

### Deprecation Policy

When replacing an input or output, follow these steps:

1. Mark the old component as deprecated and announce the replacement.
2. Maintain compatibility across one or more releases where feasible.
3. Provide migration examples and support deadlines.
4. Notify relevant consumers and owners.
5. Monitor usage of old versions.
6. Remove only in a major release per published policy.

Never silently change defaults or remove required inputs in a patch release. If a change could cause replacements or alter permissions, state it explicitly in release notes and test using a representative consumer's plan.

## 12. Handling Failed Upgrades and Recovery Plans

Not every upgrade can be rolled back simply by reverting a version number. A new provider may have written state under a new schema, a new module may have altered resources, or migrations may have changed data.

Before high-risk upgrades:

- back up state and verify backend versioning/restore;
- record the pre-upgrade commit, lock file, and toolchain versions;
- archive plan artifacts and test results;
- identify resources or schemas that could undergo replacement;
- prepare dedicated roll-forward or rollback plans;
- designate who has authority to halt the rollout.

### Rollback Is Not Always a Downgrade

Module code or pipelines can be rolled back if state and resources have not changed incompatibly. However, once a provider or Terraform writes an updated state, older versions may fail to read or understand the new schema. Never blindly downgrade a provider/CLI and run apply immediately.

When errors occur:

1. Halt rollout to subsequent environments.
2. Preserve logs, current state, backups, and artifacts for investigation.
3. Identify whether the failure lies in the CLI, provider, module, policy, or platform API.
4. Assess how far state and resources have changed.
5. Choose roll-forward with a fix or rollback following compatibility guidance.
6. Run a new plan and review all impacts before applying.
7. Resume rollout only after canary and tests pass.

If an upgrade involves data changes or resource replacements, recovery plans must include data and service backups, not just IaC state.

## 13. Integrating the Upgrade Schedule into CI/CD

CI/CD can automatically detect outdated dependencies, open upgrade pull requests, and run checks. However, automated pull request creation does not mean automated merging or production applies.

An upgrade pipeline can include:

```mermaid
flowchart TD
    A[Inventory and review schedule] --> B[Detect updates or advisories]
    B --> C[Evaluate release notes and compatibility]
    C --> D[Upgrade Pull Request]
    D --> E[Format, Validate, Lint, and Security Scan]
    E --> F[Module Tests and Plan Review]
    F --> G{Tests and approvals pass?}
    G -- No --> H[Investigate or defer upgrade]
    G -- Yes --> I[Development/Test Rollout]
    I --> J[Staging and Canary]
    J --> K[Production per change window]
    K --> L[Verification and Inventory Update]
```

### Appropriate Automation

- dependency update tools open pull requests with new versions;
- CI runs format, init against lock file, validate, lint, and policy checks;
- module and integration tests run on fixtures or sandboxes;
- plans are archived as access-controlled artifacts;
- CODEOWNERS or reviewer rules require maintainers to review dependency changes;
- approval gates and concurrency controls protect production;
- dashboards aggregate versions, upgrade status, and dependencies nearing end-of-support.

Do not let bots automatically update constraints, merge, and apply to production without safeguards, especially for major releases or providers managing critical resources.

## 14. Cross-Team Responsibilities and Coordination

An upgrade schedule must define who maintains components, who assesses impact, and who authorizes rollouts.

| Role | Responsibility |
|---|---|
| Platform/tooling owner | Maintain baseline CLI, runner images, and verification tools |
| Provider/module maintainer | Evaluate release notes, compatibility, migrations, and publish versions |
| Service owner | Confirm impact on workloads, data, and deployment schedules |
| Security team | Evaluate advisories, policies, and risk exceptions |
| Reviewer | Inspect diffs, lock files, plans, and test evidence |
| Release approver | Approve rollout timing and scope per environment |
| CI/CD owner | Maintain automation, artifacts, identities, and audit trails |

Shared components need change announcement channels, release calendars, and a central place for migration guides. Consumer teams need to know upgrade deadlines and how to request support when encountering compatibility issues.

## 15. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Using floating CLI versions | Local and CI may behave differently | Pin CLI version and log it in pipelines |
| Not committing `.terraform.lock.hcl` | Provider selection may drift across init runs | Commit lock file for root modules and enforce readonly in CI |
| Assuming lock file locks modules and CLI | Other dependencies can still drift | Manage CLI, providers, and modules separately |
| Running `init -upgrade` in every pipeline | Dependencies can change outside pull requests | Upgrade only in reviewed upgrade branches |
| Pointing module source at a branch | Module content can change without consumer config edits | Pin registry versions, tags, or commit SHAs |
| Bundling multiple major upgrades in one PR | Hard to isolate cause when tests/plans change | Split by component or risk |
| Rolling straight to production | Errors caught too late with wide blast radius | Use canary and promote across environments |
| Downgrading provider immediately after error | State may already use a newer schema | Check state compatibility and recovery plan first |
| No deprecation policy | Consumers surprised by module changes | Publish deadlines, migration guides, and major releases |
| Not tracking owners/consumers | Legacy dependencies persist without accountability | Maintain inventory and adoption dashboards |

## 16. Recommended Practice Workflow

When organizing an upgrade schedule for an IaC module:

1. Inventory Terraform CLI, providers, modules, policies, and pipeline tools.
2. Assign owners and identify affected root modules/consumers.
3. Pin CLI, provider, and module versions per policy.
4. Monitor advisories, deprecations, and release notes on schedule.
5. Prioritize security patches and dependencies nearing end-of-support.
6. Create dedicated upgrade pull requests, updating lock files intentionally.
7. Run format, validate, lint, security scan, module tests, and plan.
8. Roll out through development, test, staging, and canary before production.
9. Monitor state, resources, pipeline errors, and service health post-upgrade.
10. Update inventory, changelogs, migration guides, and the next review date.

## 17. Self-Check

An organization uses multiple versions of Terraform CLI, the AWS provider, and a network module across different repositories. Answer:

- Which fields must the inventory record to identify owners and consumers?
- Why does `required_version` not automatically install the right Terraform CLI on runners?
- Which components does `.terraform.lock.hcl` lock, and which does it not lock?
- When should `terraform init -upgrade` be used, and why should it not run on every deployment?
- How should shared modules apply SemVer and a deprecation policy?
- What tests must run before upgrading a provider managing production networking?
- Why is a separate plan required for each environment after an upgrade?
- Once a new provider updates state, why can downgrading be unsafe?
- Who approves rollouts and who is responsible for updating the inventory?

Governing upgrade schedules helps organizations keep dependencies supported, reproducible, and tested prior to deployment. When every component has an owner, versions are pinned, changes are released in stages, and consumers are clearly notified, teams can upgrade regularly while preserving infrastructure stability.
