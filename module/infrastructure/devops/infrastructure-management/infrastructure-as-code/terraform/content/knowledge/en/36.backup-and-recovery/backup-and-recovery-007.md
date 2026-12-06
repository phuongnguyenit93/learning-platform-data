# Reconciling Resources and Re-Importing When State Cannot Be Fully Restored

Terraform state stores the mapping between resource addresses in configuration and real objects on the platform. When state is lost, corrupted, or only partially intact, cloud resources may still be running normally, yet Terraform no longer knows it manages them. Running `terraform apply` immediately may cause Terraform to propose recreating existing resources or modifying live objects.

State recovery must begin by verifying the right backend, workspace, and resource scope. If a trustworthy backup exists, evaluate restoring it. When full restoration is not possible, reconcile configuration against provider inventory and import each resource needing management into its exact Terraform address. Import restores the link in state; it does not automatically generate the desired configuration, nor does it prove current configuration matches real resources.

## 1. Distinguishing Lost State, Wrong Workspace, and Drift

A resource appearing in the console but missing from `terraform state list` can have several causes. State may be lost, the selected backend or workspace may be wrong, the resource may be managed by another state, or the resource was created manually outside Terraform.

| Symptom | Possibilities to check | Evidence to collect |
|---|---|---|
| Multiple resources vanish together from `terraform state list` | Wrong backend, workspace, key, or lost state | Backend config, current workspace, state path/key, and backend history |
| Only some resources are missing from state | Incomplete state write, `state rm`, unfinished import, or resource belongs to another state | State change history, latest pipeline, resource addresses, and resource owners |
| Resource is in state but attributes differ from cloud | Drift or outdated state data | `terraform state show`, refresh-only plan, and data read directly from APIs |
| Plan proposes creating an already-existing resource | Terraform lacks a binding for that address or uses the wrong ID/scope | Address in plan, account/project, region, workspace, and remote inventory |
| Plan proposes replacing unusually many resources | Configuration, provider alias, workspace, or state mismatches environment | Provider/version, input variables, module sources, state lineage, and detailed plan |

Before concluding state is lost, confirm Terraform is using the right backend configuration, workspace, and authentication credentials. For backends with multiple keys or prefixes, inspect the exact state storage location. An empty state in a new workspace does not mean the production environment's state was deleted.

Read-only commands useful in initial steps:

```bash
terraform workspace show
terraform state list
terraform state pull > state-before-reconcile.json
```

`terraform state pull` exports current state contents, including sensitive attributes stored by providers. The resulting file must be protected like a secret: stored in an access-restricted location, encrypted per policy, and never committed to Git or attached to public issues. With a remote state backend, this command downloads the state of the selected backend/workspace; it does not search other workspaces for you.

## 2. Freezing Changes and Preserving Evidence

When incomplete state is detected, pause pipelines capable of writing to the same state and agree on a maintenance window with environment owners. Keep backend state locking enabled; never disable locking to let multiple people edit simultaneously during reconciliation. Other teams may still manage resources with separate states, so establish ownership boundaries before importing.

Record at least the following before making edits:

- Module, configuration commit, and Terraform CLI version in use.
- Provider versions in the lock file and relevant provider aliases.
- Backend, workspace, key/prefix, account/project/subscription, and region.
- Incident discovery time, last apply run, and any state operations already performed.
- Copy of current state, backend historical snapshots/versions, and related pipeline logs.
- Resource inventory from API or console, including IDs, names, tags, regions, and current status.

With a remote backend, check the state storage service's own versioning or snapshot history. If a copy exists, verify it belongs to the right workspace and environment, note which changes occurred before or after it, and check whether it contains active managed resources. Never restore a snapshot simply because it is the closest one: an older snapshot may not know about newer resources created afterward.

If restoring from a backup, follow the backend's official restore workflow and ensure only one process can write state. Compare state content and metadata before replacing the active copy. `terraform state push` can overwrite remote state and has its own safety checks; never use `-force` to bypass lineage or serial warnings in routine incident response. When a snapshot cannot be proven suitable, keep the current copy and proceed to controlled reconciliation/import.

## 3. Building an Inventory and Determining Ownership

When state cannot be fully restored, build a list of real resources from provider APIs. The inventory must reflect the environment's exact account/project and region. Depending on the service, use APIs, cloud CLIs, consoles, or organizational asset inventory tools.

For each object, record:

1. Resource type and the unique identifier used by the provider for import.
2. ID, name, region, project/account, status, and key attributes.
3. Tags/labels identifying environment, module, owning team, or creating system.
4. Relationships with other resources such as networks, subnets, security groups, roles, policies, disks, or databases.
5. Intended Terraform resource address to manage that object.
6. Which state/workspace currently manages the object, if any.

Do not import everything visible in the account. A resource may belong to another workspace, be managed by another team, or be created and managed by a specialized service. Never bind the same remote object simultaneously to two resource addresses within the same or different states. Two states managing one ID can cause independent applies to update or delete each other's resources.

A reconciliation table can use this structure:

| Resource type | Provider ID | Intended Terraform address | Owner/state | Result |
|---|---|---|---|---|
| VM | `i-0abc1234` | `aws_instance.app` | `terraform-prod` | Verified, pending import |
| Security group | `sg-0123abcd` | `aws_security_group.app` | `terraform-prod` | Verified, pending import |
| Database | `db-prod-01` | `aws_db_instance.app` | Data team | Do not import into this state |

The IDs in the table illustrate format only. Use real IDs obtained from inventory and the exact provider's import documentation; never infer IDs from display names or HCL resource names.

## 4. Preparing Configuration Matching Existing Resources

Before importing, the Terraform configuration must contain a resource block corresponding to the real object. The configuration block defines resource type, provider, address, and desired state. Import only establishes the binding in state; it does not auto-generate full HCL and does not adjust variables, modules, or provider aliases for the environment.

For example, if inventory confirms an EC2 instance exists, the configuration must declare a resource at the address that will manage it:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  tags = {
    Name        = "app-prod"
    Environment = "production"
  }
}
```

Configuration values must reflect the system's desired state and the object's actual attributes. Check provider aliases if the resource resides in another region or account:

```hcl
provider "aws" {
  region = var.primary_region
}

provider "aws" {
  alias  = "secondary"
  region = var.secondary_region
}

resource "aws_instance" "secondary_app" {
  provider      = aws.secondary
  ami           = var.secondary_ami_id
  instance_type = var.instance_type
  subnet_id     = var.secondary_subnet_id
}
```

The import address must point to the exact resource block and provider configuration. Importing with the wrong account, region, or alias may prevent Terraform from finding the object or cause it to read a different object sharing an ID format in another scope.

For resources inside modules, specify the full address, such as `module.compute.aws_instance.app`. If using `count` or `for_each`, the address must include the corresponding index or key. Do not alter module structure just to shorten import commands; keep addresses reflecting actual configuration design.

## 5. Re-Importing Resources into State

Terraform supports two common ways to import an existing resource:

- The `terraform import ADDRESS ID` command imports into the active state. Resource configuration must exist first; the command does not generate matching HCL.
- An `import` block in configuration (Terraform 1.5 and later) specifies the target address and ID. Terraform includes the import operation in the plan for review prior to apply.

### Importing via CLI

Example importing a verified instance into `aws_instance.app`:

```bash
terraform import aws_instance.app i-0abc1234
```

For resources using `for_each`, addresses containing keys must be quoted so the shell does not interpret brackets:

```bash
terraform import 'aws_instance.app["worker-a"]' i-0abc1234
```

For resources inside child modules:

```bash
terraform import 'module.compute.aws_instance.app' i-0abc1234
```

The ID at the end of the command is the import identifier specified by the provider. Some resources use a single ID, some use a composite string such as project/region/name, and some types have custom rules. Consult the import documentation for the exact resource and provider version before executing. After each import, run `terraform state show ADDRESS` to inspect the binding and attributes read by the provider.

### Importing via Configuration Block

An `import` block puts the operation into the plan and preserves import intent alongside configuration:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}

import {
  to = aws_instance.app
  id = "i-0abc1234"
}
```

Run `terraform plan` to see which address the resource will be imported into and any remaining proposed changes. If the plan is reasonable, `terraform apply` performs the import and updates state. If the plan shows replacing or deleting live resources, stop to reconcile configuration, provider, ID, and input values before proceeding.

Import blocks do not bypass the requirement that the resource block must exist and the provider must support importing that resource type. When importing multiple resources, multiple import blocks can be declared, but each ID/address mapping and the resulting plan must still be verified. Never use one ID or one address for multiple distinct objects.

## 6. Post-Import Reconciliation and Handling Differences

After importing, Terraform knows which remote object binds to which resource address. Next, verify data in state and compare with configuration:

```bash
terraform state list
terraform state show aws_instance.app
terraform plan -refresh-only
terraform plan
```

`terraform state show` helps inspect a specific binding. A refresh-only plan instructs the provider to re-read resources already in state and displays observed changes; state is updated with those results only when refresh-only is applied. Refresh-only does not detect a resource completely absent from state, so it does not replace inventory and import.

Read the normal plan after import to classify differences:

| Plan result | Possible meaning | Action |
|---|---|---|
| No changes | Configuration and observed state match | Record reconciliation complete and resume normal management workflow |
| In-place update | One or more configured attributes differ from current status | Determine whether current status is desired or HCL/input variables need fixing |
| Replace | An attribute cannot be updated in place or provider detects a change requiring replacement | Carefully inspect impact, data, and downtime; do not auto-apply |
| Create for an existing resource | Imported wrong address/ID, wrong provider scope, or binding not saved | Check state, account, region, and ID before retrying |
| Unexpected delete | Configuration lacks the resource or state mapped the wrong object | Stop and verify ownership, module address, and configuration |

The goal is for configuration to reflect desired state and state to reflect real objects. If the existing resource is considered the standard, adjust HCL and input variables accordingly after review. If configuration is the standard and the resource must change, treat the plan as a normal infrastructure change, assess impact, and seek approval via the team's deployment process.

## 7. Handling Wrong Addresses, Duplicate Bindings, and Non-Importable Resources

Import applies when a real object already exists without being bound to the target resource address. If the object is already in state under an old address and only needs relocating in module structure, consider a `moved` block or `terraform state mv` following refactoring procedures. Do not re-import to solve an address change when the old binding is still valid.

If you discover the same remote object is bound to two addresses, stop related applies and determine which address/state is the owner. Moving a binding or removing the old binding must be planned, preceded by a state backup, and verified with `plan` afterward. `terraform state rm` only removes the binding from state; it does not delete the real resource and is not a general recovery action. Use it only when intentionally stopping management of that binding or preparing an ownership handoff under a clear procedure.

Not all resource types support import. Import support, ID format, and attributes read into state depend on the provider/resource. If a resource does not support import, evaluate vendor- and provider-supported options such as ownership transfer, planned replacement, or managing via a more suitable mechanism. Never create a new resource with the same name while the old object exists if doing so could cause conflicts or outages.

Some services have child resources or separately managed associations. Importing a parent resource does not mean every child resource automatically becomes an independent binding in state. Read provider documentation to know exact import scope and inventory components requiring independent management.

## 8. Controlled Recovery Workflow

When state cannot be fully restored, apply this sequence per workspace:

1. Stop pipelines capable of writing to state and verify backend, workspace, account/project, region, and provider version.
2. Back up current state and save logs; inspect historical snapshots before deciding whether restoration is viable.
3. Collect inventory from APIs and classify resources by owner, ID, region, and dependency relationships.
4. Match each resource against current configuration and intended Terraform address; exclude objects managed by other states or teams.
5. Add or adjust resource blocks, provider aliases, and input variables to accurately describe objects needing management.
6. Import in small batches or individually; inspect `terraform state show` and save evidence after each import.
7. Run a refresh-only plan if existing bindings need updating, then run a normal plan to see all remaining changes.
8. Resolve any unexpected create, delete, or replace proposals; apply only reviewed and approved changes.
9. Run a final plan, confirm no resources within ownership scope were missed, and update operational documentation.
10. Re-enable pipelines after state, configuration, and ownership are verified.

When importing in large numbers, group into independently verifiable batches—such as networking first, compute next, then databases or dependent services. This order helps operators cross-reference dependencies and catch errors early; providers still govern read and import behavior per each resource's schema.

## 9. Scenario Example

A production backend loses part of its state after a storage incident. VMs and security groups continue running in the cloud. The latest snapshot was taken before last week's deployment, while several new instances were added afterward. The operations team has HCL configurations in Git but is unsure whether all resources are still managed by state.

Build a response plan and explain:

1. What information must be confirmed before selecting a workspace and backend to inspect?
2. Why should the old snapshot not be restored immediately without comparing inventory?
3. Which fields should be collected to distinguish resources belonging to production state from those of other teams?
4. For an instance lacking a binding in state, how should HCL be prepared and the import ID verified?
5. After import, `plan` proposes replacing the instance because `subnet_id` in configuration differs from the actual value. What should you check before deciding?
6. If an instance is already in state under an old address after module refactoring, why might a `moved` block be more suitable than `import`?

A sound recovery process must prove every binding attaches to exactly one object, every object has a clear owner, and the final plan contains no unexpected actions. When these cannot be proved, keep the environment in maintenance mode and gather further evidence before allowing apply.
