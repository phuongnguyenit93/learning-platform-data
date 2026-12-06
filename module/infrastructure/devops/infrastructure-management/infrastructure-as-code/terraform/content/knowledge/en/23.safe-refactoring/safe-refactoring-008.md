# Handling Provider Address Changes and the state replace-provider Command

A provider source address identifies the plugin source Terraform uses to manage resources. Over a project's lifecycle, a team may need to switch from an official provider to an internal fork, change namespaces, move registries, or switch plugin distributors. When doing so, both HCL configuration and state must reference the new provider. Updating only the source address in configuration without handling state can cause Terraform to report the old provider is missing or fail to read already-managed resources.

The **terraform state replace-provider** command helps replace the provider source address recorded in state. This is a state metadata migration operation, not a cloud resource replacement operation. The command does not automatically edit HCL, install the new provider, rename resource types, or prove the new provider is compatible with the old state.

This lesson explains provider address structure, the scope of `replace-provider`, preparing configuration and the lock file, per-state migration workflow, result verification, and situations requiring different migration approaches.

## 1. What Is a Provider Source Address?

Terraform uses provider plugins to communicate with external platforms or services. Each provider is identified by a source address, typically formatted as:

~~~text
[hostname/]namespace/type
~~~

Where:

- **hostname** is the registry distributing the provider.
- **namespace** is the organization or publisher owning the provider.
- **type** is the provider name.

Examples:

~~~text
registry.terraform.io/hashicorp/aws
registry.terraform.io/hashicorp/random
registry.terraform.io/acme/aws
registry.example.com/platform/aws
~~~

If the hostname is omitted, Terraform defaults to the registry `registry.terraform.io`. Inside state, provider source addresses are usually represented in full with the hostname.

### 1.1. Distinguishing local name and source address

In Terraform configuration, the name before the equals sign inside `required_providers` is the **local name**. It is the name the module uses to reference the provider. The `source` value is the provider source address.

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
~~~

In the example:

- **aws** is the local name inside the module.
- **hashicorp/aws** is the declared source address.
- **>= 5.0, < 6.0** is the provider version constraint.

The local name is not the registry namespace. Different modules can assign different local names, but each module must declare a source address so Terraform knows which plugin to download.

### 1.2. Why changing namespace does not necessarily require changing local name

Suppose an organization switches from an official provider to an internal fork with matching resource types and compatible schema. You can keep the local name **aws** and only change `source`:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "acme/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
~~~

Resource blocks can remain unchanged:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.90.0.0/16"
}
~~~

This keeps local names and resource type prefixes stable, reducing the scope of HCL changes when the goal is purely switching the provider source.

This only works if the new provider actually provides compatible resource types, data sources, and schemas. Having two providers share the type name `aws` does not automatically guarantee they can share state.

### 1.3. Provider address vs. provider configuration address

A module can declare multiple provider configurations using aliases:

~~~hcl
provider "aws" {
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "dr"
  region = "ap-southeast-2"
}
~~~

Resources can use the default provider or an alias via module configuration. The provider source address identifies the plugin; the provider configuration and alias specify the particular configuration used, such as region or account.

The `replace-provider` command replaces the source address bound to the provider in state. It is not a command to rename aliases, change regions, switch accounts, or alter mappings inside a module's `providers` block.

## 2. Situations Requiring Provider Source Address Changes

Common scenarios:

- Switching from a public registry provider to an organization-maintained fork.
- Changing namespace after a provider is transferred to another publisher.
- Moving providers to a private registry.
- Changing source addresses per plugin governance policies.
- Consolidating provider repositories after restructuring.
- Switching to a provider built, signed, and distributed internally.

Do not use `replace-provider` simply to rename a resource or change a provider alias. First identify exactly which element is changing: source address, local name, alias, resource type, or schema.

### 2.1. Example switching to a provider fork

Before migration, the root module uses:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
~~~

After migration, the root module switches to:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "acme/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
~~~

The old state may still record the provider source address as:

~~~text
registry.terraform.io/hashicorp/aws
~~~

State must be updated to:

~~~text
registry.terraform.io/acme/aws
~~~

The `replace-provider` command performs the source address replacement in state. It does not verify all behavior of the fork and does not edit modules declaring the old source.

### 2.2. Changing provider source does not mean replacing resources

If the new provider is compatible with the old state, existing resources remain the same objects on the platform. The goal is letting Terraform continue managing them with the new provider source.

If the new provider changes resource types, schemas, or how state is interpreted, a more complex migration workflow may be required. Do not treat `replace-provider` as a general-purpose schema conversion tool.

## 3. Scope and Impact of terraform state replace-provider

General syntax:

~~~bash
terraform state replace-provider FROM_PROVIDER_FQN TO_PROVIDER_FQN
~~~

Where:

- **FROM_PROVIDER_FQN** is the provider source address currently recorded in state.
- **TO_PROVIDER_FQN** is the new provider source address.

Example:

~~~bash
terraform state replace-provider registry.terraform.io/hashicorp/aws registry.terraform.io/acme/aws
~~~

Terraform prompts for confirmation before writing state. Upon confirmation, the command replaces the provider source address for resources in state referencing the old source.

### 3.1. The command affects the entire current state

The command does not accept a resource address to change a single resource. It replaces the provider source address across the currently selected state, applying to resources linked to the source provider.

Therefore, before running, verify:

- Current root module.
- Selected backend and workspace.
- Actual state location.
- Old and new provider sources.
- Which resources in state currently use the old provider.
- Whether any resource needs to continue using a different provider.

If one state contains resources across multiple modules sharing the old provider source, the command can update those references within that same state. If scope must be separated by state, run the migration within each corresponding root module/state.

### 3.2. What does the command change?

The command updates the provider source address recorded in state so Terraform associates resources with the new provider source.

It does not automatically:

- Edit `required_providers` blocks in HCL.
- Update provider sources in child modules.
- Install or download the new provider.
- Update version constraints.
- Update provider configurations, aliases, regions, or credentials.
- Rename resource types or resource addresses.
- Move resources to another state.
- Modify actual resources in the cloud.
- Guarantee schema or state data compatibility.

This is why migration requires configuration updates, provider installation, state updates, and plan review.

### 3.3. Distinguishing from other state commands

| Command | Purpose |
|---|---|
| **terraform state replace-provider** | Replaces the provider source address referenced in state |
| **terraform state mv** | Moves resource/module addresses within state |
| **terraform state rm** | Removes resource links from state without deleting actual objects |
| **terraform import** | Records an existing object at a resource address in state |
| **terraform state list** | Lists resource addresses in state |
| **terraform state show** | Displays details of a resource in state |

Do not use `state mv` to change a provider source address. Do not use `state rm` followed by re-importing solely because a provider namespace changed if `replace-provider` and a compatible new provider meet the need.

## 4. Prerequisites Before Migration

Changing a provider source can affect every resource in state. Prepare beforehand to avoid disrupting infrastructure management workflows.

### 4.1. Verify the target provider

First, know what the new provider is and where it is distributed from:

- Full source address.
- Owning publisher/namespace.
- Registry or mirror in use.
- Supported provider versions.
- Release origin and checksum/signature verification process per policy.
- Compatible resource types and data sources.
- Migration documentation or breaking changes.

If the target provider lives in a private registry, confirm runners and developer machines can authenticate and download the right binary.

### 4.2. Verify state compatibility

Compare old and new providers:

- Do resource types share the same names and semantics?
- Are attribute schemas compatible?
- Can the new provider read state written by the old provider?
- Are state migrations or intermediate versions required?
- Do data sources change behavior or data types?
- Are there breaking changes in the target provider version?
- Do critical resources require special handling?

A fork created from the old provider may be compatible, but you still must check specific versions and changes. Two providers sharing resource names does not guarantee every field in state is interpreted identically.

### 4.3. Confirm ownership and permissions

Identify who is responsible for:

- Root modules and states.
- The new provider source.
- Credentials/roles used to access the cloud.
- Private registry or mirror.
- Migration review and approval.
- State recovery if issues arise.

Do not let one person unilaterally change provider source and production state if procedures require independent review.

### 4.4. Identify all affected root modules

An organization may have multiple root modules using the same provider source. Each root module may have its own state.

List every root module requiring migration. Do not assume running `replace-provider` in one directory updates all states in the repository or across the organization.

Example:

| Root module | State | Current provider source | Migrate |
|---|---|---|---|
| network-prod | network production state | hashicorp/aws | Yes |
| app-prod | application production state | hashicorp/aws | Yes |
| audit-tools | audit state | hashicorp/aws | Yes |
| legacy-test | test state | hashicorp/aws | Evaluate separately |

This list serves as a coordination plan; each state must have its backend/workspace verified before operating.

## 5. Backing Up and Locking State Before Making Changes

State is critical data and may contain sensitive information. Before migrating, confirm you can restore state to its pre-operation condition.

### 5.1. State backup

For remote backends, prefer service versioning/snapshots or built-in backup mechanisms. Current state can be retrieved via:

~~~bash
terraform state pull
~~~

This outputs state contents to standard output. If saved to a file, store it in a protected location, restrict read access, and never put it into Git or public CI logs.

State backups should be tagged with:

- Root module.
- Backend and workspace.
- Backup timestamp.
- Old provider source.
- Operator.
- Change request or migration ID.

Do not share state dumps in tickets or routine chat channels.

### 5.2. Prevent competing operations

During the migration window:

- Notify teams using the state.
- Pause plan/apply pipelines that could write state per procedure.
- Confirm no apply or state operation is currently running.
- Keep backend locking enabled normally.
- Choose a migration window suited to the environment.
- Designate a single operator to coordinate the operation.

State locking protects operations while Terraform holds the lock. It does not replace coordinating pipelines and people across the full migration window.

### 5.3. Verify backend and workspace

Before running commands:

~~~bash
terraform workspace show
terraform state list
terraform providers
~~~

These commands confirm the workspace, existing resources, and provider requirements inferred from configuration. Cross-check against the change request and state inventory.

If backend, workspace, or account is wrong, stop before running `replace-provider`. Do not guess which state is selected based on directory names.

## 6. Updating Provider Source in Configuration

Before replacing provider references in state, locate every place declaring the old provider source.

### 6.1. Updating the root module

Example before:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
~~~

Example after:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "acme/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
~~~

The local name **aws** is preserved. Provider configurations can still use `provider "aws"` blocks and resource types keep the `aws_` prefix if the new provider provides matching types.

### 6.2. Updating child modules

Each module has its own `required_providers`. If a child module declares the old source, update that module or upgrade to a module version that supports the new provider source.

Example in a child module:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "acme/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}
~~~

If a module comes from an external registry and cannot be edited directly, typical options are:

- Upgrade to a module version that already supports the new provider.
- Use a forked module with reviewed source address changes.
- Move the source to an internal repository.
- Postpone migration if the module is not yet compatible.

Do not edit downloaded files inside the `.terraform` directory to change sources. That is working data generated by Terraform; changes must reside in managed module sources.

### 6.3. Keep local name stable when only changing source

If the goal is only changing namespace/source, keeping the local name usually shrinks migration scope:

~~~hcl
terraform {
  required_providers {
    aws = {
      source = "acme/aws"
    }
  }
}

provider "aws" {
  region = "ap-southeast-1"
}
~~~

If also changing the local name, such as from `aws` to `cloud`, that is a separate change involving HCL reference names, provider mappings, and resource type naming. The `replace-provider` command does not perform local name renames. Do not combine both refactors without separate planning and testing.

### 6.4. Checking provider mappings and aliases

If the root module has multiple provider configurations:

~~~hcl
provider "aws" {
  region = "ap-southeast-1"
}

provider "aws" {
  alias  = "dr"
  region = "ap-southeast-2"
}

module "replica" {
  source = "./modules/replica"

  providers = {
    aws = aws.dr
  }
}
~~~

After changing source, confirm provider requirements and mappings remain valid. Alias **dr** remains a local configuration name; `replace-provider` does not change aliases or regions.

## 7. Initializing the New Provider and Lock File

After updating the source address in configuration, run init so Terraform downloads the provider from the new source and updates the dependency lock file.

~~~bash
terraform init
~~~

If the project uses a private registry, confirm authentication, hostname, credentials, and provider installation mirrors are properly configured.

### 7.1. Role of .terraform.lock.hcl

The lock file records the selected provider version and checksums for a provider source address. When the source address changes, the lock file must reflect the new provider.

Do not manually edit the lock file to change namespaces. Use `terraform init` so Terraform updates it from configuration, then review the lock file diff.

A change may include:

- Removing the old provider source entry if no longer required.
- Adding an entry for the new provider source.
- Recording the selected version.
- Recording checksums corresponding to provider packages.

Exact changes depend on configuration and current lock file state.

### 7.2. When to use -upgrade?

**terraform init -upgrade** allows Terraform to upgrade providers and modules within constraints. If the goal is solely changing source addresses, do not arbitrarily add `-upgrade` since it may update extra dependencies outside migration scope.

Run regular `init` first. Only use `-upgrade` when intentionally upgrading versions and after reviewing impact scope.

### 7.3. Checking selected source and version

After init, inspect:

~~~bash
terraform providers
terraform version
~~~

Compare source addresses in output against the target provider. Review the lock file in the pull request and confirm selected versions comply with policy.

Do not use **-lockfile=readonly** during the step that needs to update the lock file. That option forbids modifying the lock file and can make init fail if the new source is not yet recorded.

## 8. Running terraform state replace-provider

Once configuration points to the new provider and the provider is installed, update provider references in state.

Example switching from the HashiCorp AWS provider to an internal fork:

~~~bash
terraform state replace-provider registry.terraform.io/hashicorp/aws registry.terraform.io/acme/aws
~~~

Terraform prompts to confirm replacing the provider source in state. Read the details carefully, verify the right FROM and TO addresses, and confirm per the approved change workflow.

### 8.1. Running in the right root module

The command uses the backend/state context of the current root module. Therefore:

1. Change into the right root module directory.
2. Initialize the right backend configuration.
3. Select the right workspace.
4. Verify `state list` and provider requirements.
5. Run `replace-provider` with verified old and new sources.
6. Record the result and operation timestamp.

If the root module uses a remote backend, Terraform operates on the state in that backend per current configuration. Do not run the command from a different root module just because they sit in the same repository.

### 8.2. Running separately for each state

If there are three root modules with three separate states, migrate each state according to plan:

~~~text
network-prod state:
  hashicorp/aws -> acme/aws

application-prod state:
  hashicorp/aws -> acme/aws

audit state:
  hashicorp/aws -> acme/aws
~~~

Each time, re-verify backend, workspace, old source, and state backup. Do not assume one command updates all states in the repository.

### 8.3. Confirming before accepting

Before confirming the prompt, check:

- Does the old source match the source in state?
- Does the new source have the right hostname, namespace, and type?
- Is the current state for the right environment?
- Does any resource in state need to keep the old provider?
- Has the new provider been installed and checked?
- Is there a recoverable state backup?
- Have reviewers approved the full scope of changes?

If anything is unclear, stop and verify instead of confirming the command.

## 9. Post-replace-provider Verification

After the command finishes, verify state and plan. Do not treat the command's success message as the end of migration.

### 9.1. Checking provider requirements

~~~bash
terraform providers
~~~

Output should reflect the new source address across relevant modules. If the old source still appears, find which module has not updated `required_providers` or which module source is being loaded.

### 9.2. Checking state

~~~bash
terraform state list
terraform state show aws_vpc.main
~~~

Resource addresses should remain unchanged if the migration only changed provider source. Verify critical resources remain in state and essential attributes can be read.

The `state show` command only displays state data; it does not prove all schemas or new provider behaviors are compatible. Continue to plan.

### 9.3. Generating a new plan

~~~bash
terraform plan
~~~

Read the plan to confirm:

- Terraform does not propose recreating all resources.
- No unexpected destroys or replacements appear.
- Attributes do not change outside migration goals.
- Data sources remain readable.
- The new provider can refresh resources.
- No schema errors or state read errors occur.
- Every diff is explained and reviewed.

If the new provider has different defaults or normalization, the plan may show updates. Do not apply just to make the plan clean; understand the cause and assess impact.

### 9.4. No changes does not replace testing

A plan reporting `No changes` is a good sign that configuration and observed state match. However, still test critical resources, data sources, pipelines, and operational workflows in an appropriate environment.

For forked or private providers, test read operations, plans, and appropriate tests in a non-critical environment before moving to production.

## 10. Provider Schema and State Compatibility

State holds data written by the provider when managing resources. The new provider must understand that data or include an appropriate state upgrade mechanism.

### 10.1. Preserving the resource type is not enough

Two providers may both offer the resource type **aws_instance**, yet differ in schemas and attribute interpretation.

Check:

- Attribute data types.
- Required/optional/computed flags.
- Defaults and normalization.
- Sensitive attributes.
- Nested block and collection semantics.
- State upgraders or migration logic.
- Changes that might force replacement.

If the new provider cannot read the old state, `replace-provider` only changes the source address and may cause refresh/plan failures. In that case, you need a dedicated migration path from the provider owner.

### 10.2. Checking documentation and release notes

Read release notes of the new provider, especially:

- Breaking changes.
- Renamed or removed resource types.
- Attribute type changes.
- State migration requirements.
- Import identity changes.
- Default or API behavior changes.
- Minimum Terraform CLI requirements.

Do not assume every version is compatible simply because the new provider was forked from the old provider.

### 10.3. When resource types differ

If the new provider uses different resource types, `replace-provider` does not rename resource types in HCL or state. Determine a separate approach, which may include `moved` blocks, `state mv`, importing into new addresses, or a provider-supplied conversion process.

Each approach has different impacts. Do not combine changing provider source and changing resource addresses in the same step without a clear testing plan.

## 11. Changing Provider Source in Shared Modules

A provider source may be declared across many modules. If only the root module switches source while a child module still requires the old source, Terraform may load both provider sources in the same configuration.

### 11.1. Auditing all modules

Inspect every called module:

- Root module.
- Local child modules.
- Registry modules.
- Git modules.
- Internal modules shared across repositories.

Every module declaring `required_providers` must be evaluated. Provider local names might match while source addresses differ.

### 11.2. Updating registry or Git module sources

If an external module does not yet support the new provider, upgrade or switch to a tested module version/fork. Do not edit module cache directly inside `.terraform`.

Record selected module sources/versions and review compatibility changes before running init.

### 11.3. Checking provider requirements after loading modules

After init, run:

~~~bash
terraform providers
~~~

Output helps identify which module requires which provider source. If the old source still appears, configuration migration is incomplete. Do not run `replace-provider` and assume configuration updated automatically.

## 12. Handling Migration Failures

If commands or verification steps fail, stop applying and preserve state for investigation.

### 12.1. New provider source not found

Possible causes:

- Wrong source address.
- Unauthenticated private registry.
- Provider not yet published.
- Runner lacks access to registry/mirror.
- Version constraint has no matching version.
- Provider installation configuration blocks the new source.

Check hostname, namespace, type, credentials, and registry/mirror. Do not switch state to a source address that cannot yet be installed.

### 12.2. State still references the old provider

The command may have run against the wrong backend/workspace or migration was incomplete. Verify state context and re-run the workflow after understanding the current state.

Do not blindly re-run commands. Record the current source address in state and confirm whether the previous operation completed.

### 12.3. New provider cannot read state

If refresh or plan reports schema/state errors:

1. Stop apply.
2. Save error logs with secrets redacted.
3. Identify the failing resource type and provider version.
4. Cross-check the new provider's migration documentation.
5. Consult with the provider owner.
6. Select a compatible version or supported state conversion workflow.
7. Restore backups only under a reviewed plan.

Do not manually edit state JSON to alter schemas or delete failing attributes without a supported procedure.

### 12.4. Plan shows replacements or destroys

Stop before applying. Check provider schema, defaults, state migration, resource identity, and HCL configuration. If diffs come from behavior changes in the new provider, assess them independently before deciding to accept.

### 12.5. Restoring state

If reverting to the old source is necessary, you may need to restore a state backup or run `replace-provider` in reverse, depending on state and provider status. Proceed only after confirming the old provider remains available and current state is compatible.

Restoring an old state can lose state updates that occurred after the backup. Before restoring, audit operation history and actual infrastructure status. Do not treat restore as a simple undo.

## 13. Phased Migration Plan

A controlled migration process can be divided into phases:

### Phase 1 — Discovery

- List root modules and states using the old provider.
- Identify module sources and versions.
- Record current provider sources.
- Identify target provider and compatibility.
- Assign owners and reviewers.

### Phase 2 — Prepare

- Prepare registry/mirror and access permissions.
- Back up state.
- Lock in the change window.
- Update `required_providers` in modules.
- Update provider module versions if needed.
- Run `init` and review lock file.

### Phase 3 — State migration

- Confirm right backend/workspace.
- Run `state replace-provider` for each state.
- Confirm results and save audit records.
- Do not run apply if plan has not been reviewed.

### Phase 4 — Validation

- Check `terraform providers`.
- Check `state list` and critical resources.
- Run plan.
- Evaluate diffs, refresh, and data sources.
- Test in lower environments.

### Phase 5 — Rollout

- Migrate staging before production.
- Monitor provider and pipeline errors.
- Confirm owners take responsibility for the new provider.
- Update README, runbooks, and incident guides.
- Close change request after verification finishes.

~~~mermaid
flowchart TD
    A["Discovery: modules, states, owners"] --> B["Prepare: target provider, backup, HCL"]
    B --> C["terraform init and lock file review"]
    C --> D["state replace-provider per state"]
    D --> E["Check state and terraform providers"]
    E --> F["Plan and review diffs"]
    F --> G{"Compatible and safe plan?"}
    G -->|"No"| H["Stop, investigate, or recover"]
    G -->|"Yes"| I["Roll out staging then production"]
    I --> J["Update runbook and audit"]
~~~

## 14. Practical Examples

### Scenario 1: Switching from public provider to internal fork

An organization maintains an AWS provider fork for custom patches. The fork preserves the `aws` local name, resource types, and compatible state schema with the version in use.

Workflow:

1. Confirm fork source address and version.
2. Update `required_providers` in root and child modules.
3. Run `init` to download the fork and update the lock file.
4. Back up state.
5. Run `replace-provider` for each state.
6. Run `providers`, `state list`, and `plan`.
7. Test in staging before moving to production.

### Scenario 2: Changing registry hostname

The provider moves from the default registry to a private registry. Resource types and schemas stay compatible, while the source address changes hostname.

Update `source` across all modules and ensure runners have access to the private registry. Then run `replace-provider` from the old FQN to the new FQN in each state.

### Scenario 3: Only one module still requires the old source

The root module switched to the new provider, but a registry child module still declares the old source. Terraform may treat these as two distinct provider sources.

The fix is upgrading the child module or using an updated version. Then run `init` and check `terraform providers` to ensure the entire configuration uses the desired source.

### Scenario 4: New provider changes resource schema

After migration, the plan reports many changed attributes or requests replacements. Do not apply immediately. Check release notes, schemas, and state upgraders. If the new provider is incompatible, revert to a supported version or execute a guided separate migration.

### Scenario 5: Repository with multiple states

A repository has network, application, and observability root modules, each using a separate backend. Running `replace-provider` in the network root only updates network state. Repeat the reviewed workflow for each remaining state.

## 15. Wrong Approaches to Avoid

### Only editing required_providers and applying

State may still reference the old provider source. Complete state migration and verify before applying.

### Only running replace-provider without editing HCL

Configuration still requires the old provider; Terraform may re-download the old source or report mismatched provider requirements. Update all modules before concluding migration.

### Thinking the command updates every state in the repository

The command only touches the state selected by the current root module/backend/workspace. List and process each state.

### Confusing source address with local name

Changing namespace/source does not require changing local name. Keep local name stable when only moving provider source to reduce change scope.

### Ignoring the lock file

The lock file must reflect the selected provider source and version. Run init, review the diff, and commit the lock file per policy.

### Using init -upgrade unnecessarily

Upgrade can pick new versions for many dependencies. When only changing source, run regular `init` first and review any upgrades separately.

### Running on production without a backup

State operations can impact every resource using the old provider in state. Confirm backup, locking, approval, and recovery plan.

### Assuming No changes proves the new provider is completely safe

A plan with no diffs is a positive signal, but does not replace testing critical resources, data sources, pipelines, and operational behavior.

### Directly editing state JSON

Do not manually edit state to change source addresses. Use supported Terraform commands and keep recoverable backups.

## 16. Pre- and Post-Migration Checklist

### Before migration

- [ ] Identified full old and new provider sources.
- [ ] Preserved local name if the goal is only changing source.
- [ ] Verified target provider and compatible version.
- [ ] Checked resource types, schemas, and state migrations.
- [ ] Audited `required_providers` in root and child modules.
- [ ] Identified registry/Git modules needing upgrades.
- [ ] Confirmed private registry or mirror is reachable.
- [ ] Confirmed right root module, backend, and workspace.
- [ ] Backed up state and verified recovery procedure.
- [ ] Paused competing operations and obtained approval.

### After migration

- [ ] `terraform state replace-provider` completed in the right state.
- [ ] `terraform providers` displays the desired source.
- [ ] `state list` still contains expected resources.
- [ ] Critical resources are readable by the new provider.
- [ ] Plan has no unexpected create/destroy/replacement.
- [ ] Lock file reflects the new provider source/version.
- [ ] Child modules do not retain unintended old sources.
- [ ] CI/CD pipelines run with the right provider and credentials.
- [ ] Staging verified before production.
- [ ] Runbooks, ownership, and audit records updated.

## 17. Key Takeaways

A provider source address identifies a plugin by hostname, namespace, and type. The local name in `required_providers` is the name a module uses to reference the provider. When only changing source, keep local names and resource addresses stable.

**terraform state replace-provider FROM_PROVIDER_FQN TO_PROVIDER_FQN** changes the provider source address in the selected state. The command does not edit HCL, install providers, update lock files, change resource types, or automatically convert all states in a repository. Update `required_providers` in root and child modules, run `init` to install the new provider and update the lock file, and then perform state migration in the right backend/workspace.

Before running, confirm the new provider is compatible with resource types and old state, back up state, prevent competing operations, and get approval. After migration, verify provider requirements, state, critical resources, and plan. If unexplained replacements, destroys, or schema errors appear, stop apply and handle via a reviewed migration or recovery process.
