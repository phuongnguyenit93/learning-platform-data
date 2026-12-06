# Importing Existing Resources into Tool Management Scope

In many organizations, infrastructure already existed before the team adopted Infrastructure as Code (IaC). Servers, networks, databases, buckets, IAM roles, or load balancers may have been created manually, by another tool, or by a different operations team. When wanting to manage those resources with Terraform, you should not declare the resources and run apply as if they did not exist: Terraform may attempt to create additional resources, causing naming conflicts, service duplication, or system outages.

The proper workflow is **importing existing resources into management scope (import)**. Importing links an object already existing on the platform to a resource address in Terraform state. Afterward, the team writes or adjusts configuration to accurately describe the resource, runs a plan to inspect discrepancies, and applies only reviewed changes.

Importing does not create a duplicate resource, does not automatically transfer operational ownership, and does not guarantee the post-import configuration is accurate. It is the step of recognizing and bringing a resource into state. Standardizing code, resolving drift, managing dependencies, and defining responsibilities remain ongoing tasks.

In the `DEVOPS_IAC_FUNDAMENTALS` module, importing existing resources extends IaC management from greenfield infrastructure to live operating systems while preserving traceability, review, and reproducibility of the desired state.

## 1. What Problem Does Import Solve?

Terraform manages resources through a resource address in configuration and its corresponding record in state. When a resource is declared without a mapping in state, Terraform typically treats it as a resource to be created.

Suppose an organization already has a storage bucket named **team-assets**. The team writes the configuration:

~~~hcl
resource "example_bucket" "assets" {
  name = "team-assets"
}
~~~

If the bucket already exists but is not yet managed in state, the plan may propose creating a new bucket. The API may reject it because the name is already taken, or a different resource type may be duplicated.

Importing informs Terraform that the resource address `example_bucket.assets` represents the existing bucket with the corresponding ID. After importing, Terraform can read attributes from the provider and store the mapping in state.

### 1.1. Three Actions to Distinguish

| Action | Purpose | Modifies Remote Resources? |
| --- | --- | --- |
| Declare resource | Describe resource type and desired state | Not yet; configuration alone does not create resources |
| Import | Link existing resource to a resource address in state | Creates no new resources; primarily updates state |
| Apply regular plan | Bring actual infrastructure to desired configuration | Can create, update, replace, or delete |

Importing is the resource recognition step. After importing, a plan may still propose changes if the configuration does not match actual state.

### 1.2. Importing Does Not Equal Ownership Handover

A resource may currently be operated by another team or managed by another tool. Bringing it into Terraform state does not automatically resolve ownership conflicts.

Before importing, determine:

- Who are the business and technical owners?
- Which tool currently manages the resource?
- Is another pipeline modifying the same resource?
- Which attributes are managed by Terraform, and which are controlled by another system?
- Does the adopting team hold responsibility for backups, security, operations, and recovery?

If a resource already resides in the state of another Terraform workspace, do not casually import the same resource into a new state. Two states managing one object can produce conflicting operations and corrupt state.

## 2. Surveying and Inventorying Before Import

Safe importing starts with clearly understanding existing resources. Never choose a resource ID based solely on a display name or an approximate search result.

### 2.1. Collecting Resource Information

For each resource planned for adoption, record:

- Resource type and unique identifier issued by the platform.
- Name, account/project/subscription, and region.
- Current operational status.
- Key configuration attributes.
- Networking, IAM, encryption, and dependencies.
- Stored data and backup/retention policies.
- Owner, environment, and consuming applications.
- Tool or state currently managing the resource.

You can use APIs, read-only CLIs, inventory services, consoles, or platform reports. Prefer stable IDs over names that can duplicate or change.

### 2.2. Defining Import Boundaries

You do not need to import every resource visible in an account. Choose a scope with clear operational relationships and accountable owners.

For example, when adopting management of an application, the scope might include:

- Dedicated virtual networks and subnets.
- Application-owned security groups or firewall rules.
- Compute instances or instance groups.
- Load balancers and target groups.
- DNS records owned by the application team.
- Storage or databases used by the application.

Shared resources such as core networking, organization-wide IAM roles, or company-wide DNS zones may belong to separate states and workflows. Define boundaries upfront to avoid over-importing.

### 2.3. Discovering Dependencies

Resources can depend on other resources, yet not every dependency is directly represented by the provider in state. Diagramming relationships helps determine adoption order and required references.

For example:

~~~mermaid
flowchart TD
    A["Existing virtual network"] --> B["Existing subnet"]
    B --> C["Security group"]
    B --> D["Instance"]
    C --> D
    D --> E["Target group"]
    E --> F["Load balancer"]
    F --> G["DNS record"]
~~~

In the diagram, the team must know whether each resource belongs to the same management scope or is owned by another module/state. Actual dependencies should be reflected through configuration references or appropriate integration mechanisms.

## 3. Preparing State and Environment Before Import

Importing modifies state, so you must verify the correct backend and prevent concurrent operations.

### 3.1. Verifying Backend and Workspace

Before running commands:

- Confirm the backend points to the right environment and state key.
- Confirm the selected workspace.
- Confirm the provider uses the right account, project, and region.
- Verify the identity has permissions to read resources and write state.
- Check that no other pipeline is applying to the same state.

Importing into the wrong workspace can place a resource under the wrong environment or create conflicts with another state.

### 3.2. Backing Up and Protecting State

State may contain IDs, configurations, and sensitive values. Before high-impact import operations, ensure the backend has appropriate versioning/backup mechanisms or save a copy via a controlled process.

You can read the current state using:

~~~bash
terraform state pull
~~~

The output may contain secrets. Do not print or store state in public artifacts. Use restricted access permissions, encryption, and appropriate retention periods.

### 3.3. Maintaining State Locks

Backends that support locking prevent multiple processes from writing to state simultaneously. Never bypass locks or run `force-unlock` without verifying that the process holding the lock has terminated.

If an import runs while another pipeline applies, state updates can occur in unpredictable order. Coordinate change windows and ensure only one process has write access to state at a time.

## 4. Preparing Resource Blocks Before Import

The target address of an import must exist in the Terraform configuration. The resource block should use the exact provider type and address the team intends to maintain long-term.

For example:

~~~hcl
resource "example_instance" "legacy_api" {
  name = "legacy-api-prod"
}
~~~

The Terraform resource name (`legacy_api`) is the logical address in code; `name` is an attribute of the remote resource. These two names can differ.

### 4.1. Choosing Stable Resource Addresses

Use names describing role and environment, avoiding temporary names or names dependent on discovery order.

For example:

- `example_instance.api_prod`
- `example_bucket.audit_archive`
- `example_network.shared_services`

For resources inside modules, the address includes the module path. For resources using `for_each` or `count`, the address also includes the key or index. Determine the exact address before importing.

### 4.2. Declaring Sufficient Initial Configuration

A resource block must include attributes required by the provider schema. Avoid guessing dozens of optional attributes and applying immediately. You can start with a minimal valid configuration, import the resource, and then use state and provider documentation to complete it.

For example:

~~~hcl
resource "example_bucket" "assets" {
  name = "team-assets"
}
~~~

After importing, the provider may read additional attributes such as versioning, encryption, lifecycle policies, or public access. The team must decide which attributes must be explicitly declared in code to maintain the desired state.

### 4.3. Checking Provider Schema and Version

Resource types and import IDs depend on the provider. Before importing:

- Pin an appropriate provider version.
- Read the import documentation for the resource type.
- Check required and computed attributes.
- Determine the ID format, which may be a single ID or a composite of multiple parts.
- Check whether the resource supports import.

Do not assume every resource is imported by name or identical ID format. Some providers require an ARN, URL, path, `project/name`, or a concatenated multi-ID string.

## 5. Importing with the `terraform import` Command

The `terraform import` CLI command accepts a resource address in configuration and the ID of an existing resource.

For example:

~~~bash
terraform import example_instance.legacy_api i-0123456789abcdef0
~~~

This command instructs the provider to read the resource with the specified ID and add the mapping into state at `example_instance.legacy_api`. It does not create a new instance.

### 5.1. Importing into Resources Inside Modules

If a resource is declared inside a module, provide the full address:

~~~bash
terraform import module.application.example_instance.api i-0123456789abcdef0
~~~

The actual address must exactly match the module structure. If the resource resides in a module called multiple times using `for_each`, the address also requires the corresponding key.

Example address with key:

~~~bash
terraform import 'module.application["prod"].example_instance.api' i-0123456789abcdef0
~~~

When running in a shell, quote addresses containing brackets or special characters according to your shell's rules. An incorrect address can cause the import to fail or target a different instance address.

### 5.2. Importing with `count` or `for_each`

If a resource uses `count`, the address takes the form `example_instance.app[0]`. If it uses `for_each`, the address contains a key like `example_instance.app["api"]`.

For example:

~~~bash
terraform import 'example_instance.app["api"]' i-0123456789abcdef0
~~~

Keys must match the configuration. Before importing multiple elements, establish a mapping between platform IDs and logical keys in code.

### 5.3. CLI Import Does Not Automatically Write Complete Configuration

The CLI import command updates state. It does not automatically generate a complete resource block or determine desired state. After importing, if the configuration is incomplete or differs from reality, a plan may propose changes.

Some Terraform versions support configuration generation in specific scenarios, but generated results must be reviewed and standardized. Do not treat auto-generated configuration as finished production code.

## 6. Importing with `import` Blocks in Configuration

Terraform supports `import` blocks to describe resource adoption directly in code. This allows reviewing the import operation alongside other configuration changes in a plan.

For example:

~~~hcl
import {
  to = example_instance.legacy_api
  id = "i-0123456789abcdef0"
}

resource "example_instance" "legacy_api" {
  name = "legacy-api-prod"
}
~~~

Then run:

~~~bash
terraform plan
~~~

The plan displays the planned import operation along with related changes. Once reviewed and approved:

~~~bash
terraform apply
~~~

Apply executes the import into state and any other changes in the plan if present. Therefore, carefully read the plan to confirm the import is not accompanied by unexpected updates, replacements, or destructions.

### 6.1. Advantages of `import` Blocks

- Import operations are expressed in code and reviewable via pull requests.
- Can combine imports with resource configuration.
- Supports managing imports through CI/CD and approval workflows.
- Can use `for_each` where appropriate to declare multiple imports.
- The `import` block can be removed from configuration once adoption is complete, while the resource block continues managing the resource.

### 6.2. When to Choose CLI Import vs. `import` Block?

| Criterion | CLI Import | `import` Block |
| --- | --- | --- |
| Execution method | Direct command updating state | Declared in config, planned, then applied |
| Review before writing state | Requires separate command and state review workflow | Operations can be reviewed directly in the plan |
| Automating multiple resources | Requires scripts or command orchestration | Can use config constructs and `for_each` where suitable |
| Change traceability | Command logs and state audits | Reviewable through version control |
| Best suited for | Single imports or controlled operational tasks | Repeatable adoption workflows with review and CI |

The choice depends on Terraform version, provider, scale, and the organization's change-control process.

## 7. Completing Configuration After Import

After importing, state contains the mapping, but configuration may not yet reflect all current attributes or desired state.

### 7.1. Reading Back the Resource in State

~~~bash
terraform state list
terraform state show example_instance.legacy_api
~~~

Confirm the resource address maps to the right ID. Reconcile critical attributes such as region, size, subnet, tags, encryption, and policies.

### 7.2. Running Plan and Analyzing Drift

~~~bash
terraform plan
~~~

The plan helps determine:

- Whether the resource was imported correctly.
- Which attributes are missing from configuration.
- Which attributes are computed or normalized by the provider.
- Whether any in-place updates are proposed.
- Whether any replace or destroy operations appear.
- Whether any dependencies are undeclared.

Do not apply solely to eliminate diffs in the plan. First decide which configuration represents the desired state and understand the impact of every change.

### 7.3. Distinguishing Computed, Optional, and Required

Provider schemas typically distinguish:

- **Required:** the user must declare a value.
- **Optional:** the user may declare a value or let the provider apply a default.
- **Computed:** the provider reads the value from the platform; users do not typically set it directly.

A computed attribute may appear in state without needing to be declared in code. An optional attribute with a default may produce a diff if the API returns a different representation. Read the schema and provider documentation before adding or removing attributes.

### 7.4. Explicitly Declaring Desired State

For attributes important to security, data, and cost, consider declaring them explicitly rather than relying on unstable defaults.

For example, if a bucket must have versioning and encryption enabled, the configuration should explicitly describe these attributes according to the provider schema. Afterward, the plan should show no unintended changes.

## 8. Handling Drift Discovered After Import

Existing resources may have accumulated manual changes over years. Importing records the state read by the provider, without deciding which changes should be kept.

There are three approaches:

1. **Accept current state:** update the configuration to reflect approved attributes.
2. **Restore desired state:** keep the standard configuration and apply changes after review.
3. **Split ownership:** leave some attributes to another controller or system, while documenting boundaries and using mechanisms such as `ignore_changes` when justified.

Do not use `ignore_changes` to hide every diff after importing. If an attribute affects security or data, establish a clear owner and control criteria.

### 8.1. Avoiding Unintended Resource Replacement

A post-import plan may propose replacement if an immutable attribute does not match configuration. Replacing a running database, bucket, or load balancer can cause downtime or data loss.

Before applying:

- Read the replacement reason.
- Check which attributes the provider marks as requiring replacement.
- Confirm desired configuration and actual state.
- Assess backups, migrations, endpoints, and dependencies.
- Use a test environment or additional plan review if risk is high.

If the goal is solely to adopt an existing resource, avoid accidentally replacing it on the first post-import apply.

## 9. Controlled Bulk Importing

When adopting a large system, the number of resources can reach hundreds or thousands. Bulk importing requires a clear mapping between resource addresses and remote IDs.

### 9.1. Creating a Mapping Table

| Resource Address | Remote ID | Environment | Owner | Status |
| --- | --- | --- | --- | --- |
| `example_network.main` | `net-001` | production | Network team | Verified |
| `example_subnet.private["a"]` | `subnet-101` | production | Platform team | Verified |
| `example_instance.api` | `i-0123` | production | API team | Pending check |
| `example_bucket.logs` | `bucket-logs-prod` | production | Security team | Verified |

This table is illustrative. In practice, mappings must be stored in a controlled location without credentials and linked to owners and state scopes.

### 9.2. Importing by Dependency Groups

A suitable order may be:

1. Foundational resources like networks, subnets, and routes.
2. Security groups, firewalls, and IAM policies.
3. Compute, databases, and storage.
4. Load balancers, target groups, and DNS.
5. Monitoring, backups, and auxiliary resources.

The actual order depends on dependencies and modules. Importing does not strictly have to follow the original creation order, though the final configuration must reference resources properly and avoid address conflicts.

### 9.3. Batching and Verifying After Each Batch

Do not import an entire environment with one massive script lacking checkpoints. Split by module, functional group, or owner:

- Import a small batch.
- Read back state and verify IDs.
- Run a plan to check diffs.
- Save evidence and update the mapping.
- Proceed to the next batch only after results are clear.

If a batch fails, stop at that batch and investigate. Do not continue bulk importing while state or mapping is uncertain.

### 9.4. Using `for_each` When Keys Are Stable

`import` blocks can use `for_each` where suitable to adopt multiple resources from a map of IDs:

~~~hcl
locals {
  existing_instances = {
    api    = "i-0123"
    worker = "i-0456"
  }
}

resource "example_instance" "existing" {
  for_each = local.existing_instances
  name     = each.key
}

import {
  for_each = local.existing_instances
  to       = example_instance.existing[each.key]
  id       = each.value
}
~~~

This is a conceptual example; resource arguments and import IDs must follow the actual provider. Keys must be stable and unique. Never use indices tied to API list ordering if that order can change.

## 10. Non-Trivial Import Scenarios

Not every resource can be imported the same way. Some cases require special handling.

### 10.1. Resource Types Not Supporting Import

If the provider does not support importing a resource type, normal import commands cannot adopt it. You may need to:

- Use a data source if you only need to read and reference the resource.
- Choose another resource type or provider with appropriate support.
- Write a custom provider/integration if the organization can maintain it.
- Continue managing with the current tool and define coordination boundaries.

Never create a resource block and assume Terraform will automatically recognize the existing resource merely because the name matches.

### 10.2. Resources Created by Another Module or Workspace

If a resource is already managed in another state, decide whether to transfer management. Handover typically involves:

1. Halting the old state's pipeline.
2. Backing up relevant states.
3. Identifying exact addresses and IDs.
4. Choosing a controlled state transfer or unmanagement workflow.
5. Importing into the new state if needed.
6. Verifying the old state no longer manages the same resource.
7. Running plans in both scopes to confirm no unexpected destructive actions.

Never allow two states to apply to the same resource without an explicit coordination mechanism.

### 10.3. Resources with Multiple IDs or Composite IDs

Some providers require multi-part import IDs—for example, project, region, and resource name combined. The exact format must come from the import documentation for that resource type and provider version.

Never guess composite IDs from display names. An incorrect format can cause the import to fail or point to a different object.

### 10.4. Resources Containing Sensitive Data

Databases, secret stores, key management services, or storage may hold sensitive data. Importing only adopts resource management; it does not replace checking backups, encryption, access policies, and retention.

Before bringing into state, understand which attributes the provider stores and which values may appear in state. Protect backends, logs, and plans according to data sensitivity.

## 11. Import vs. Data Source: Choosing the Right Model

If a team only needs to reference a resource managed by another team, importing it as a resource is unnecessary.

| Goal | Appropriate Model |
| --- | --- |
| Team is responsible for managing resource lifecycle | Resource block and import into state |
| Only need to read attributes to create dependent resources | Data source |
| Resource is owned by another state/module | Outputs or controlled shared interfaces |
| Only need to look up platform information | API or inventory service |

For example, an application team may need the ID of a shared virtual network. If the network is owned by the platform team, using a data source or output from the shared module/state is more appropriate than importing the network into the application's state.

Importing should only be done when the team truly assumes management responsibility and has authority over the resource's lifecycle.

## 12. End-to-End Workflow for Importing Existing Resources

A workflow can be broken into stages:

~~~mermaid
flowchart TD
    A["Select existing resource"] --> B["Inventory and verify owner/ID"]
    B --> C["Define state and management boundaries"]
    C --> D["Back up state, lock concurrent changes"]
    D --> E["Write resource block and dependencies"]
    E --> F["Import via CLI or import block"]
    F --> G["Read state back and verify ID"]
    G --> H["Complete configuration"]
    H --> I["Generate plan and review drift"]
    I --> J{"Plan safe and aligned with goal?"}
    J -->|No| K["Adjust configuration or stop"]
    K --> H
    J -->|Yes| L["Apply if approved changes exist"]
    L --> M["Verify resource and subsequent plan"]
~~~

Detailed steps:

1. **Inventory:** list resources, IDs, regions, owners, dependencies, and currently managing tools.
2. **Define scope:** decide which resources belong to the new state/module and which only need referencing.
3. **Check permissions:** confirm permissions to read resources, write state, and assume operational responsibility.
4. **Prepare state:** verify backend/workspace, backups, and state locks.
5. **Write configuration:** declare stable resource addresses, providers, and dependencies.
6. **Import:** use CLI or `import` block following the provider's ID format.
7. **Verify:** read state and cross-check IDs and attributes against the platform.
8. **Complete code:** declare desired state, validations, tags, and policies.
9. **Plan:** analyze updates, replacements, destructions, and drift.
10. **Review:** owners and reviewers approve impactful changes.
11. **Apply:** apply only the approved plan.
12. **Monitor:** check resources, services, and post-deployment plans.

## 13. Example: Adopting a Production Server

Suppose an API server was previously created manually. The team wants to bring it into Terraform without creating a new server.

**Survey:** use platform APIs to determine instance ID, region, subnet, image, machine type, security group, IAM role, and tags. Check whether the server is already managed by another state.

**Prepare:** confirm the production backend, workspace, and state write permissions. Back up state according to procedure. Pause other pipelines that could modify the same resource.

**Declare:** create a resource block with a stable address:

~~~hcl
resource "example_instance" "api_prod" {
  name = "api-prod-01"
}
~~~

**Import:** run the command using the provider ID:

~~~bash
terraform import example_instance.api_prod i-0123456789abcdef0
~~~

**Verify:** read state to confirm `example_instance.api_prod` maps to the exact ID. Cross-check region, subnet, and critical attributes against the API.

**Complete configuration:** add attributes to manage such as instance type, image, network, security group, tags, and monitoring per the provider schema. Run `plan` to inspect proposed changes.

**Review:** if the plan proposes replacing the production server, stop and investigate why. Do not apply until the impact, dependencies, backups, and cutover plan are fully understood.

**Finish:** once configuration matches desired state, subsequent plans should show no unexpected changes. The team records the owner and operational workflow in the change management system.

## 14. Common Mistakes When Importing

- Importing resources by name without verifying ID and account.
- Importing into the wrong workspace or state key.
- Importing resources already managed by another state.
- Assuming import automatically generates complete desired configuration.
- Applying immediately after importing without reading the plan.
- Ignoring replace or destroy operations in the plan.
- Importing shared resources even though the team does not own their lifecycle.
- Using an incorrect ID format or resource address.
- Bulk importing without mappings and checkpoints.
- Using `ignore_changes` to hide every diff.
- Failing to protect state, plans, and logs containing sensitive data.
- Failing to pause other pipelines modifying the same resources.

## 15. Pre- and Post-Import Checklist

**Before Import**

- Does the resource exist and has it been verified by ID?
- Are the account, project, region, and environment correct?
- Have the owner and lifecycle management authority been agreed upon?
- Is the resource currently managed by another state or tool?
- Have the resource address and provider type been determined?
- Have the provider version and import ID format been verified?
- Are the backend, workspace, and state lock configured properly?
- Has state been backed up and protected?
- Have dependencies and import scope been defined?

**After Import**

- Does state contain the right resource address and remote ID?
- Do key attributes match the API?
- Does configuration accurately describe the desired state?
- Does the plan propose any unexpected replace or destroy actions?
- Has drift been categorized and assigned an owner for resolution?
- Are shared resources referenced through the appropriate interfaces?
- Was the plan reviewed before applying?
- Is the subsequent plan stable?
- Are backends, state, logs, and artifacts protected?
- Have operational and change responsibilities been recorded?

## Conclusion

Importing existing resources into Terraform is the process of binding an object already existing on the platform to a resource address in state. Before importing, survey the inventory, verify IDs and owners, define management boundaries, and check dependencies, backends, and access permissions. You can use the `terraform import` command or `import` blocks to perform adoption.

After importing, teams must read state back, complete resource blocks, and run plans to detect drift. Importing does not automatically fix infrastructure, generate full configuration, or transfer operational ownership. Apply only when proposed changes—especially replace or destroy operations on production resources—are understood. Once code, state, and infrastructure are reconciled, teams can continue managing existing resources through an IaC workflow with reviews, traceability, and lifecycle control.
