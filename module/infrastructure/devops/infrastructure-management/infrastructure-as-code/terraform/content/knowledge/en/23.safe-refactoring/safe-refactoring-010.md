# Maintaining Move History and Upgrade Guides for Module Consumers

Terraform modules are often consumed by multiple root modules across multiple environments and versions. When a module renames a resource, moves a resource into a child module, converts `count` to `for_each`, or changes deployment structure, Terraform may treat the new address as a different resource. Without preserving move history, plans may propose creating new resources and destroying running infrastructure even though the goal was merely restructuring code.

A well-maintained module publishes state address change history, upgrade guides, and compatibility requirements. `moved` blocks describe address transitions in configuration so Terraform updates state mappings without altering remote objects. Release notes and migration guides help consumers understand upgrade prerequisites, required actions, expected plan results, and troubleshooting steps if errors occur.

After this lesson, learners can:

- Explain why resource address refactoring can make Terraform propose create/destroy.
- Use `moved` blocks to store resource and module address change history.
- Move resources from root modules into child modules and convert `count` to `for_each` safely.
- Distinguish `moved`, `terraform state mv`, `removed`, and `import`.
- Decide when manual migration is required versus declarative migration.
- Maintain move history across multiple module versions.
- Write release notes and migration guides containing examples, prerequisites, expected plans, and recovery options.
- Test upgrades across multiple consumers, workspaces, and states before releasing.

## 1. Why Keep Move History?

Terraform identifies resources via resource addresses in state. Addresses typically include resource type, resource name, module path, and instance key/index. For example:

```text
aws_instance.web
aws_instance.worker[0]
aws_instance.worker["api"]
module.network.aws_vpc.main
module.application.aws_instance.web
```

When renaming a resource or moving it to another module, the new address can differ from the address recorded in state. If Terraform has no instruction that the two addresses represent the same object, the plan may consider the old address for deletion and the new address for creation.

Initial example:

```hcl
resource "aws_security_group" "application" {
  name   = "application"
  vpc_id = var.vpc_id
}
```

After refactoring, the team renames the resource:

```hcl
resource "aws_security_group" "app" {
  name   = "application"
  vpc_id = var.vpc_id
}
```

The remote security group remains an existing object, yet Terraform sees the old address `aws_security_group.application` and the new address `aws_security_group.app`. Without declaring a migration, Terraform may plan to create a new resource and destroy the old resource.

Move history explains the relationship between old and new addresses. It lets Terraform update state mappings, while module consumers can upgrade version by version without having to guess how to manipulate state.

## 2. `moved` Blocks Are Declarative Move History

`moved` blocks have been supported since Terraform 1.1. They declare an old resource address or module address moved to a new address within the same state.

Example renaming a resource:

```hcl
resource "aws_security_group" "app" {
  name   = "application"
  vpc_id = var.vpc_id
}

moved {
  from = aws_security_group.application
  to   = aws_security_group.app
}
```

When Terraform reads the new configuration and state still contains the old address, it applies the move directive before comparing state. The plan will show the resource moved from the old address to the new address. Moving the address does not trigger creating or deleting the remote security group solely due to renaming in HCL.

### What `moved` blocks do and do not do

`moved` blocks:

- Record relationships between old and new state addresses in configuration.
- Help Terraform move mappings in state when users upgrade modules.
- Support renaming resources, changing module paths, and certain instance address changes.
- Enable migrations to be reviewed via Git and Terraform plans.

`moved` blocks do not:

- Modify attributes or configuration of remote resources.
- Move resources between two independent state backends.
- Automatically convert arbitrary resource types to different resource types across all providers.
- Replace plan inspection, state backups, or remote ID verification.
- Resolve conflicts when the same remote object is managed by multiple states.

Certain resource type changes are supported by providers only through corresponding state move mechanisms. Do not assume changing `from` and `to` between any two resource types is sufficient; verify provider compatibility.

## 3. Renaming a Resource Without Changing Infrastructure

Suppose the old module declares:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = var.bucket_name
}
```

The team wants the resource name to express its role more clearly:

```hcl
resource "aws_s3_bucket" "application_logs" {
  bucket = var.bucket_name
}

moved {
  from = aws_s3_bucket.logs
  to   = aws_s3_bucket.application_logs
}
```

Users upgrading the module will see Terraform move `aws_s3_bucket.logs` to `aws_s3_bucket.application_logs`. If no other attributes changed, the plan should not propose creating or destroying the bucket merely because of the rename.

### Verifying after renaming

Before applying:

1. Confirm current state contains the old address.
2. Confirm the new address exists in configuration.
3. Confirm `from` and `to` match the right resource type, module path, and instance.
4. Run plan and read the address move notices.
5. Check there are no unintended create/destroy actions.
6. Apply the reviewed plan.
7. Inspect `terraform state list` and the subsequent plan.

If the plan shows replacement, investigate other attribute changes, provider schemas, or simultaneous configuration edits. Do not assume every replacement is caused by the `moved` block.

## 4. Moving a Resource From the Root Module Into a Child Module

A common refactor is moving a resource from the root module into a reusable module. For example, previously the root module created the security group directly:

```hcl
resource "aws_security_group" "application" {
  name   = "application"
  vpc_id = var.vpc_id
}
```

Then the team creates a child module:

```hcl
module "network_security" {
  source = "../../modules/network-security"

  name   = "application"
  vpc_id = var.vpc_id
}
```

Inside the child module, the resource has address `module.network_security.aws_security_group.this`. The root module declares the migration:

```hcl
moved {
  from = aws_security_group.application
  to   = module.network_security.aws_security_group.this
}
```

The `moved` block is placed in the root module that sees both the old address and the target address in the post-refactor configuration. For resources moved inside a published module, corresponding move history is usually placed inside that module so consumers receive the directive upon upgrading.

### Keeping module interfaces stable

When moving a resource into a child module, root module outputs should keep the same names and meanings if consumers rely on them:

```hcl
output "application_security_group_id" {
  description = "Security group ID for the application"
  value       = module.network_security.security_group_id
}
```

This prevents consumers from having to change output references just because the implementation moved into a child module. These are two distinct types of changes: internal state address migration inside the producer and changing the module's public interface. Manage both intentionally.

## 5. Converting From `count` to `for_each`

Resources using `count` have numeric index addresses:

```hcl
resource "aws_instance" "worker" {
  count         = 2
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

State may contain:

```text
aws_instance.worker[0]
aws_instance.worker[1]
```

When converting to `for_each`, addresses use meaningful keys:

```hcl
resource "aws_instance" "worker" {
  for_each = {
    api    = "subnet-0123456789abcdef0"
    worker = "subnet-0abcdef0123456789"
  }

  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = each.value
}
```

Terraform needs to know which old instance corresponds to which new key. Declare each mapping:

```hcl
moved {
  from = aws_instance.worker[0]
  to   = aws_instance.worker["api"]
}

moved {
  from = aws_instance.worker[1]
  to   = aws_instance.worker["worker"]
}
```

Do not map based on arbitrary ordering. Before writing the migration, cross-reference each instance index with its remote ID, name, tags, subnet, and actual role. If `worker[0]` is actually API yet gets moved to key `worker`, Terraform may preserve the wrong object mapping even if the plan does not recreate resources.

### When the instance list changes

If both converting `count` to `for_each` and adding or removing instances, separate the two goals when possible:

1. Move addresses of existing instances.
2. Verify state mappings and confirm the plan has no replacements.
3. Then add/remove instances in a separate reviewed change.

Splitting changes helps reviewers confirm the exact impact of migration and avoids mixing address refactoring with infrastructure scaling changes.

## 6. Renaming a Module Call or Module Path

Module calls also have addresses in state. For example, the root module originally calls:

```hcl
module "network" {
  source = "./modules/network"
}
```

After renaming the call to `vpc`:

```hcl
module "vpc" {
  source = "./modules/network"
}

moved {
  from = module.network
  to   = module.vpc
}
```

Child resources managed under the old module path are moved along with the module address. This lets Terraform preserve mappings for the entire module instance when refactoring module call names.

If a module is called with `for_each` or `count`, the address includes an instance key/index. Verify full module addresses and specific cases before migrating. Do not use a broad directive if only one instance moves or instances have different ownership.

## 7. Maintaining Move History Across Multiple Versions

A module used by many teams may be upgraded in different steps. Production consumers might skip multiple intermediate versions due to deployment schedules, change windows, or testing policies.

Suppose a module has history:

| Version | Resource Address |
| --- | --- |
| `1.0.0` | `aws_security_group.application` |
| `1.5.0` | `aws_security_group.app` |
| `2.0.0` | `module.network_security.aws_security_group.this` |

If module version `2.0.0` only contains the migration from `1.5.0` to `2.0.0`, users upgrading directly from `1.0.0` may lack a directive moving from the oldest address. Therefore, move history should cover all upgrade paths the module commits to supporting.

Example retaining transition steps:

```hcl
moved {
  from = aws_security_group.application
  to   = aws_security_group.app
}

moved {
  from = aws_security_group.app
  to   = module.network_security.aws_security_group.this
}
```

Terraform can chain migrations so state progresses from the old address to the current address. Test upgrade paths from all supported source versions, not only from the immediately preceding version.

### How long to keep `moved` blocks?

For shared modules, keeping historical `moved` blocks for a long time helps users upgrade directly from older releases. Only remove them when:

- Support policy has explicitly announced the minimum supported source version.
- Consumers have had sufficient time and instructions to migrate.
- Supported upgrade paths no longer require the old mappings.
- Removing the blocks has been tested against representative consumers.

Removing `moved` blocks too early can cause users skipping an intermediate version to hit create/destroy plans. If removal is necessary, treat it as an announced breaking change with specific manual migration instructions.

## 8. `moved` Block, `terraform state mv`, `removed`, and Import

These tools serve different purposes:

| Mechanism | Purpose | Changes remote object? | Review Approach |
| --- | --- | --- | --- |
| `moved` block | Declares address move within the same state. | No, only changes mapping. | Reviewable via Git and plan. |
| `terraform state mv` | Moves state address via CLI command. | No, only changes mapping. | Requires operational runbook, backup, and separate evidence. |
| `removed` block with `destroy = false` | Drops resource from state without destroying remote object. | Does not destroy remote object. | Reviewed via plan/apply. |
| Import/import block | Attaches existing remote object to a state address. | Does not create resource solely from import. | Import blocks reviewable via plan; CLI import writes state directly. |
| Deleting resource block and normal apply | Terraform may destroy managed resource. | Potentially yes, depending on plan and lifecycle. | Review plan before apply. |

### When to use `terraform state mv`?

`terraform state mv` is useful when direct migration is required—for example, a Terraform version not yet supporting `moved` blocks or special state scenarios unexpressible in configuration. Example command:

```bash
terraform state mv \
  'aws_instance.worker[0]' \
  'aws_instance.worker["api"]'
```

This command operates on the state selected by the current working directory/backend. Before running, verify exact state, backup, lock, source/destination addresses, and ensure no other process is applying. Afterward, run plan to confirm HCL and state match.

Prefer declarative migration when a module has multiple consumers because `moved` blocks keep history in source code. CLI commands may need to be run separately per state and are easily missed across other environments.

### Using `removed` blocks when stopping management while keeping resources

Terraform 1.7 and newer support `removed` blocks. Example dropping a bucket from state without asking Terraform to destroy the bucket:

```hcl
removed {
  from = aws_s3_bucket.legacy

  lifecycle {
    destroy = false
  }
}
```

After applying, Terraform stops managing that resource in state; the remote bucket still exists. Transfer ownership to another system or state per plan. `removed` is not a way to rename addresses; if the resource remains inside the module and only its address changes, use `moved`.

## 9. Cross-State Migration Is a Separate Process

`moved` blocks only move mappings within the same state. When splitting a resource to a different backend or state, you cannot just add a `moved` block in one of the two root modules and expect Terraform to move resources across backends.

Cross-state migration requires:

1. Identifying source state and destination state.
2. Ensuring the remote resource has exactly one owner throughout the process.
3. Pausing pipelines that could modify the resource in either state.
4. Backing up both states and recording lineage/serial or backend versions.
5. Selecting a mapping transfer method suited to the backend and Terraform version.
6. Verifying the resource is no longer managed simultaneously in both states.
7. Running plan in both destination and source states.
8. Re-enabling pipelines only once ownership and mappings are verified.

Do not run `terraform state rm` in the source state and `import` into the destination state in an uncontrolled window. If interrupted mid-way, the resource could become unmanaged or double-managed. Use an ordered runbook with backups and designated owners.

## 10. Designing Versioning for Modules

Modules published via a Registry or Git should have clear versions. Semantic versioning is a useful convention:

- **Patch:** bug fixes or compatible changes without altering the public contract.
- **Minor:** adding features or optional inputs/outputs compatibly.
- **Major:** breaking changes such as removing/renaming inputs-outputs, changing types, or dropping published migration paths.

A `moved` block often helps users upgrade safely across a structural change. However, if a module drops migration history, alters required inputs, or changes output semantics, the release can still be a breaking change.

Example root module pinning a version:

```hcl
module "network" {
  source  = "app.terraform.io/company/network/aws"
  version = "~> 2.4"

  vpc_cidr = var.vpc_cidr
}
```

Users should upgrade modules release by release in a controlled manner, read changelogs, and generate plans for each state. Version constraints do not replace migration guides or compatibility testing.

### Provider and Terraform CLI constraints

A module must publish its minimum Terraform version if it uses features like `moved` or `removed` blocks. For example:

```hcl
terraform {
  required_version = ">= 1.1.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

If a module uses `removed` blocks, set an appropriate minimum Terraform version such as `>= 1.7.0`. Do not set a version lower than what the configuration features actually require. Root module provider version constraints and `.terraform.lock.hcl` must also be managed, reviewed, and tested during upgrades.

## 11. Writing Release Notes for Each Version

Release notes tell users what changed and whether action is needed. Good notes do more than list commits; they explain impacts on configuration, state, and upgrade steps.

Recommended sections:

- Version and release date.
- Change summary.
- New features and bug fixes.
- Input/output and provider constraint changes.
- Resource address or state migration changes.
- Breaking changes and affected source versions.
- Upgrade instructions and expected plan output.
- Minimum Terraform/provider versions.
- Manual actions or prerequisites.
- Links to migration guides and examples.

### Example release note

```markdown
## 2.0.0 — 2026-11-30

### Changed
- Moved application security group into the `network_security` child module.
- Changed resource address from `aws_security_group.app` to
  `module.network_security.aws_security_group.this`.

### Migration
- Added `moved` block to support state from version 1.x.
- Users must run plan before applying and confirm no unexpected
  create/destroy actions.

### Requirements
- Terraform >= 1.1.0.
- AWS provider within the version range published by the module.

### Compatibility
- Public inputs and outputs remain unchanged.
- Direct upgrades from 1.x versions are supported.
```

This is an illustrative example. Only claim direct upgrades from all 1.x versions if the module has thoroughly tested all those migration paths.

## 12. Writing Migration Guides for Module Consumers

A migration guide should answer four questions: who is affected, what needs preparation, which steps must be taken, and what results prove the upgrade succeeded.

Suggested outline:

1. Supported source and target versions.
2. Summary of reason and impact of the change.
3. Terraform/provider version requirements.
4. Backend, state, and backup prerequisites.
5. Mapping table from old to new addresses.
6. Required HCL changes.
7. Plan commands and how to read expected results.
8. How to apply and verify state.
9. Troubleshooting if the plan differs from expectations.
10. Recovery or rollback instructions based on actual state.
11. Notes for multiple workspaces/environments.
12. Support channels and deprecation timelines if any.

### Address mapping table

| Old Version | New Version | Reason | Action |
| --- | --- | --- | --- |
| `aws_security_group.app` | `module.network_security.aws_security_group.this` | Moved resource into child module. | Use `moved` block. |
| `aws_instance.worker[0]` | `aws_instance.worker["api"]` | Converted `count` to `for_each`. | Verify instance identity then map index to key. |
| `module.network` | `module.vpc` | Renamed module call. | Use module-level `moved` block. |

### Example migration guide

```markdown
# Upgrading network module from 1.x to 2.0

## Scope
- Upgrade from supported 1.x versions to 2.0.
- Security group resource moved into child module.
- Public inputs/outputs remain unchanged.

## Prerequisites
- Terraform >= 1.1.0.
- Read/write access to the right backend state.
- Back up state or confirm backend versioning.
- No other applies running against the same state.

## Steps
1. Update module version to 2.0.
2. Run terraform init.
3. Run terraform plan and check moved notices.
4. Confirm no unexpected create/destroy actions.
5. Apply the reviewed saved plan.
6. Check terraform state list and re-run plan.

## Expected Results
- Old address moved to the new module path.
- Remote security group retains the same ID.
- Subsequent plan proposes no unexpected changes.
```

Never instruct users to ignore replacements or pass `-lock=false` to force plans through. If results differ from expectations, stop and investigate before applying.

## 13. Upgrade Guides Must Describe the Expected Plan

The plan is the primary evidence for users to confirm whether a migration is valid. A migration guide should explain how to recognize moved resources and which changes are out of scope.

When using `moved` blocks, the plan typically shows output similar to:

```text
# aws_security_group.app has moved to
# module.network_security.aws_security_group.this
```

Exact messages depend on the Terraform version and migration type. Users need to check:

- Are source and destination addresses right?
- Is the remote ID preserved?
- Are there unexpected create/destroy or replacement actions?
- Are there other attribute changes from provider/module upgrades?
- Was any resource omitted from the migration map?
- Does the plan target the right backend, workspace, account, and provider identity?

If a migration simultaneously upgrades a provider or modifies resource configurations, split them into multiple changes where possible. Splitting clarifies whether diffs come from address moves or provider behavior changes.

## 14. Testing Migration History

A module must not only test new configurations; it must test upgrade paths from old state. A good migration test includes state fixtures or test environments representing source versions.

### Cases to test

- Upgrading from the immediately preceding version.
- Upgrading directly from the oldest still-supported version.
- Renaming a single resource.
- Moving a resource into/out of a child module.
- Renaming a module call.
- Converting `count` to `for_each` with specific instance mappings.
- Upgrading multiple independent workspaces/states.
- Existing consumers with state and fresh consumers without state.
- Consumers skipping one or more module versions.
- Published minimum Terraform version.

### Pass criteria

- Plan accurately recognizes moved addresses.
- Remote IDs do not change unintentionally.
- No unexpected create/destroy/replacement.
- Public outputs/inputs stay compatible as promised.
- New state holds exact expected addresses after apply.
- Subsequent plan is stable.
- Migration guide matches actual behavior.

### Using fixture states safely

You can create an isolated test root module and backend to simulate old state, then run plan using the new module version. Never use production state or production credentials for migration tests. When fixture state is needed, protect it as sensitive data and never commit raw state into repositories.

## 15. Upgrading Across Multiple Environments and Workspaces

A module may be used in dev, staging, and production with independent states. `moved` blocks inside the module are read by each root module during upgrade, yet each state still needs its own plan/apply run.

Promotion workflow:

1. Upgrade dev to the new module version.
2. Review plan, verify migration, and apply.
3. Test services and outputs post-deployment.
4. Upgrade staging with the same module revision.
5. Compare plans and verify state mappings.
6. Wait for production approval.
7. Generate a separate production plan, review, and apply.
8. Record the upgraded version in each environment.

Do not use a saved plan from dev to apply staging or production. Every state has its own lineage, data, and provider context. Plans must be generated separately in the right root module, backend, and workspace.

### Multiple workspaces in the same root module

If a root module uses CLI workspaces, each workspace has its own state. Verify all supported workspaces have been tested for migration. Applying in the `default` workspace does not prove other workspaces have migrated.

Pipelines may iterate through workspaces under controlled procedures, taking care to avoid targeting the wrong workspace and saving migration results separately per state.

## 16. Rollback and Recovery When Migration Fails

Rollback in Terraform is not as simple as checking out an old commit and applying. Once a migration has updated state, old configuration may no longer match current addresses. If remote resources were modified, rolling back code does not automatically restore remote attributes.

### Before apply

If the plan contains unexpected create/destroy:

- Do not apply.
- Check `from`/`to`, module paths, and instance keys.
- Verify state and provider identity.
- Fix migration or HCL, and generate a new plan.

### After applying migration

If state was already moved and an issue is discovered:

- Preserve logs, plan artifacts, and state versions.
- Determine whether remote objects changed or only addresses changed.
- Do not automatically restore an old backup if state has received other valid changes.
- Plan reverse address moves or adjust configuration to match current state.
- Generate a new plan, review, and record recovery.

### If restoring a state backup is needed

Backup restoration must only happen per backend procedures after evaluating changes since the backup. Old state may not reflect current remote infrastructure. Do not use `terraform state push -force` or edit state JSON manually as a default solution.

### What should a rollback guide include?

- Rollback trigger conditions.
- Involved configuration versions and state versions.
- Actions executed and whether remote resources changed.
- Reverse mapping steps if applicable.
- Conditions forbidding automatic rollback.
- Approver and operator roles.
- How to verify plan/state after recovery.

## 17. Deprecation and Breaking Changes

When a module wants to change inputs/outputs or drop a resource, provide a deprecation period when possible. Consumers need time to migrate to the new contract before the old interface is removed.

Example adding a new output while retaining the old output:

```hcl
output "private_subnet_ids" {
  description = "Subnet IDs by logical key"
  value       = module.network.private_subnet_ids
}

output "subnet_ids" {
  description = "Deprecated: use private_subnet_ids"
  value       = module.network.private_subnet_ids
}
```

The old output can be kept for one or more releases per support policy. Release notes should state the planned removal version and how consumers should migrate.

For inputs, you can add a new variable with a compatible default, read the old variable during a transition period, or release a major version if compatibility cannot be maintained. Never silently alter the meaning of a variable actively used by consumers.

## 18. Organizing Migration History in a Repository

Each module release should contain enough information to reproduce the upgrade process. Documentation can be organized as follows:

```text
modules/network/
├── main.tf
├── variables.tf
├── outputs.tf
├── moved.tf
├── README.md
└── CHANGELOG.md

docs/
└── migrations/
    ├── 1.x-to-2.0.md
    ├── 2.0-to-2.1.md
    └── upgrade-matrix.md
```

This is an example documentation layout. Filenames matter less than ensuring migration history is versioned, owned, and tested alongside the module.

### Upgrade matrix

| Source Version | Target Version | Minimum Terraform | Has moved Path | Guide |
| --- | --- | --- | --- | --- |
| `1.0.x` | `2.0.x` | `1.1.0` | Yes | `1.x-to-2.0.md` |
| `2.0.x` | `2.1.x` | `1.1.0` | Yes/No depending on release | `2.0-to-2.1.md` |
| `2.1.x` | `3.0.x` | Per release | May include breaking changes | `2.x-to-3.0.md` |

Only mark `Yes` if the upgrade path has been tested. If users must upgrade through an intermediate version, explicitly state that in the matrix and release notes.

## 19. Workflow for Releasing a Module With Migrations

1. **Identify changes:** list old resource addresses, new addresses, and affected consumers.
2. **Classify compatibility:** determine whether the change is patch, minor, or major.
3. **Write migration:** add `moved` blocks or an appropriate state migration runbook.
4. **Preserve contract:** verify inputs/outputs did not change unintentionally.
5. **Write docs:** update changelog, release notes, migration guide, and upgrade matrix.
6. **Build fixtures:** simulate state from supported source versions.
7. **Check plan:** confirm moved mappings and zero unexpected create/destroy.
8. **Test consumers:** run against representative root modules and independent workspaces/states.
9. **Review:** have reviewers inspect migration paths and documentation.
10. **Release:** tag an immutable version and publish Terraform/provider requirements.
11. **Track adoption:** monitor consumers that upgraded and older versions still under support.
12. **Prune history carefully:** only remove old migrations when support policy allows and replacement guidance exists.

## 20. Common Errors and How to Handle Them

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Plan creates and destroys resource after rename | Missing `moved` block or wrong mapping. | Declare exact old/new addresses and re-plan. |
| Resource moved to wrong `for_each` key | Index mapped by order rather than remote identity. | Match each instance by ID/tag/role before mapping. |
| Users upgrading across multiple versions lose migration | New release kept only the latest move step. | Retain `moved` block chains for supported upgrade paths. |
| Renaming module call recreates all resources | Missing module-level move. | Add `moved` block from old module address to new. |
| `moved` block fails to handle state transfer | Moving between two independent backends/states. | Perform separate state migration with backups and ownership controls. |
| `terraform state mv` run in wrong environment | Wrong working directory, backend, or workspace. | Stop, verify state identity, and recover per runbook if needed. |
| Removing resource block causes Terraform to destroy resource | Did not use `removed` block with `destroy = false` when stopping management. | Choose appropriate `removed` mechanism and review plan. |
| Migration guide doesn't match actual plan | Tested only against fresh state or immediate prior version. | Test from state fixtures and supported source versions. |
| User applies old plan after state changed | Saved plan is stale. | Generate a new plan, review, and re-approve. |
| Code rolled back while state already moved | Confused code rollback with state rollback. | Assess current state/addresses and plan a controlled reverse migration. |

## 21. Checklist for Reviewing Move History and Upgrade Docs

**Migration**

- Are old and new addresses recorded accurately?
- Are `moved` blocks placed in the appropriate module/root module?
- Are upgrade paths supported from committed source versions?
- Does `count` to `for_each` map according to remote identity?
- Is there any accidental transfer between two independent states?
- Are state backups, locks, and ownership verified?

**Plan and Testing**

- Does the plan display moved addresses accurately?
- Are remote IDs preserved?
- Are there any unexpected create/destroy/replacement actions?
- Was upgrading tested from the oldest supported version?
- Was upgrading tested across multiple workspaces and environments?
- Does the subsequent plan remain stable after migration?

**Release Notes and Migration Guide**

- Are source/target versions and Terraform/provider requirements clear?
- Are breaking changes and deprecations stated clearly?
- Is the old/new mapping table complete?
- Are prerequisites, backups, and backend permissions described?
- Are plan/apply commands and expected results accurate?
- Are troubleshooting steps included if the plan differs from expectations?
- Does rollback/recovery distinguish code from state?
- Does the upgrade matrix reflect tested upgrade paths?

## Conclusion

Move history and upgrade guides are part of a Terraform module's operational contract. `moved` blocks help Terraform understand that old and new resource addresses represent the same object within the same state; `terraform state mv` handles controlled direct migrations, while `removed` stops management while keeping remote objects. For users to upgrade safely, modules must preserve supported migration paths, publish versions and breaking changes, describe expected plans, provide backup/rollback runbooks, and test against state from multiple versions. Strong documentation lets internal refactors proceed without turning a name or structure change into an infrastructure incident.
