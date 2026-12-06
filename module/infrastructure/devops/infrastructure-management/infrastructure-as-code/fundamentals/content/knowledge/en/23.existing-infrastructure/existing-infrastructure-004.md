# Importing Resource Identity Does Not Mean Configuration Is Complete

When bringing an existing system under Infrastructure as Code (IaC) management, teams often start by importing existing resources into the tool. This operation helps the tool recognize an existing resource and link it to a management address in state. However, importing does not automatically generate all the code describing how the resource should be configured, operated, and changed in the future.

For example, a VPC may have been created manually beforehand. After importing, Terraform may know the VPC ID, CIDR, and some attributes readable by the provider. Yet the IaC code still needs to express subnets, route tables, security groups, tags, flow logs, policies, dependency relationships, and configuration decisions the team wants to maintain. If you merely import the ID and consider the work done, the next plan may propose unintended changes or omit critical parts of the system.

This lesson explains the difference between resource identity in state and desired configuration in code; it also presents the workflow for adopting existing infrastructure, completing configuration, reconciling plans, and handing over ownership safely.

## 1. What Problem Does Import Solve?

An existing cloud resource has its own identifier, such as a VPC ID, instance ID, database identifier, or ARN. When a resource is created outside Terraform, Terraform's state does not yet know the relationship between that resource and a resource address in configuration.

Importing establishes that link:

- **Actual resource:** the object already existing on the platform.
- **Resource address:** the logical address in Terraform configuration, for example `aws_vpc.legacy`.
- **Import ID:** the identifier the provider uses to locate the exact real-world object.
- **State:** data recording which object the resource address maps to and the attributes read by the provider.
- **Configuration:** HCL code describing the attributes and behaviors the team wants to manage.

This can be visualized as:

~~~mermaid
flowchart LR
    A["Resource already exists in cloud"] --> B["Provider reads via import ID"]
    B --> C["Terraform state"]
    D["Resource address in HCL"] --> C
    D --> E["Desired configuration"]
    C --> F["Plan compares state and configuration"]
    E --> F
    F --> G["Review update / replace / destroy"]
~~~

Importing is not creating a new resource. Nor does it automatically prove the configuration in code is complete or matches actual state. It only establishes a management relationship so Terraform can continue reading, planning, and managing the resource via the chosen address.

## 2. Resource Identity and Resource Configuration Are Two Different Things

Identity answers the question: "Which object on the platform is managed at this address?"

Configuration answers the question: "What attributes and behaviors should that object have?"

For example, a VPC may have ID `vpc-0abc123`, CIDR `10.20.0.0/16`, and belong to a specific AWS account in a specific region. Importing links that ID to a Terraform address. However, a complete configuration may also need to describe:

- CIDR blocks and IPv4/IPv6 behavior.
- DNS support and DNS hostnames.
- Instance tenancy.
- Tags and owner.
- Flow logs and log destinations.
- Route tables, subnets, and associations.
- Security groups and access rules.
- Endpoints, peering, or transit gateway attachments.
- Security policies and observability requirements.

Some attributes read by the provider may be computed values or defaults. They appear in state without needing to be declared directly in HCL. Conversely, an important attribute may need to be declared explicitly to avoid depending on defaults that vary across providers or environments.

| Component | Question | Example |
|---|---|---|
| Import ID | Which exact resource to locate? | VPC ID |
| Resource address | At which logical position does Terraform manage it? | `aws_vpc.legacy` |
| State attributes | Which information did the provider read? | CIDR, ID, DNS flags |
| HCL configuration | Which state does the team want to maintain? | CIDR, DNS behavior, tags |
| Dependencies | Which components does this resource connect to? | Subnets, route tables, security groups |
| Policies | Which constraints must always hold true? | Flow logs enabled, mandatory tags |

## 3. Why Can Importing Still Produce a Plan with Large Changes?

After importing, Terraform compares the current configuration with state information and the state observed by the provider. If HCL does not yet accurately describe the resource, the plan may propose updating, replacing, or removing attributes.

Common causes:

- The resource block declares only a few attributes while the actual resource has many important settings.
- Provider default values differ from the existing configuration.
- Newer provider versions change how attributes are read or normalized.
- Tags or attributes managed by other tools are omitted.
- Configuration references the wrong account, region, or provider alias.
- Wrong resource ID or wrong resource address was imported.
- A resource is managed by multiple tools simultaneously.
- Dependent resources have not yet been imported or described.

For example, a VPC has DNS support enabled, but the resource block does not express the team's intent explicitly. If the provider or schema has a different default, the plan may propose updating the attribute. For high-impact resources, do not apply simply to make the plan clean before understanding the reason.

## 4. Distinguishing Import, Refresh, Data Source, and Resource Creation

These mechanisms serve different goals.

| Mechanism | Purpose | Brings Resource into Managed State? |
|---|---|---|
| Import | Adopt an existing resource | Yes |
| Refresh / plan refresh | Re-read attributes of resources already managed by state | Updates state info when applying refresh-only |
| Data source | Read info about an external object or data for use in configuration | Does not create a resource management mapping |
| Resource creation | Create a new resource from configuration | Yes, after successful apply |
| State move | Change the management address of a resource already in state | Yes, preserves resource mapping at the new address |

If you only need to look up a VPC ID to configure a module, a data source may fit. If the team wants Terraform to be responsible for changes and the lifecycle of the existing VPC, the resource must be imported into state.

If a resource is already managed by Terraform but its address in code changes, a `moved` block or supported state move operation is typically required. Importing is not the default way to handle address changes, as it can lead to one object being managed at two addresses.

## 5. Preparing Before Importing Existing Infrastructure

Importing modifies state and ownership. Before executing it, clearly define the scope.

### Building a Resource Inventory

Record the following details:

- Resource ID and resource type.
- Account, project, subscription, and region.
- Current owner and responsible team.
- Actual state and observation timestamp.
- Related resources and dependencies.
- Tool currently managing the resource.
- Associated data, secrets, or sensitive information.
- Ongoing changes or maintenance windows.

The inventory should be sufficient to distinguish resources of the same type across different environments. Avoid using display names as unique identifiers if the platform provides stable IDs.

### Establishing Ownership

Before importing, verify that no other state is managing the same resource. If another Terraform stack or IaC tool owns it, importing into a new state can create two control sources for the same object.

Align on:

- Which state will become the primary source of management?
- Who holds apply permissions?
- When will the legacy tool stop managing it?
- Does state or resource mapping need to be handed over?
- Is there a change freeze during adoption?

### Backing Up State and Protecting Data

Before importing or migrating state, verify the backend has appropriate versioning/backups and active state locking. State can contain secrets or sensitive attributes, so backups must be encrypted and access-restricted.

Never place state in repositories or public logs. Do not manually edit state JSON to bypass tool-supported import/move workflows.

### Pinning Provider and Module Versions

Use tested provider versions, lock dependencies, and verify provider aliases point to the right account/region. Changing provider versions concurrently with importing makes it hard to distinguish differences caused by the actual resource from those caused by provider schema changes.

## 6. Importing Workflow Using `import` Blocks

Terraform supports `import` blocks in configuration. For example, an existing VPC needs to be managed at `aws_vpc.legacy`:

~~~hcl
resource "aws_vpc" "legacy" {
  cidr_block           = "10.20.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name        = "shared-network"
    Environment = "production"
    ManagedBy   = "terraform"
  }
}

import {
  to = aws_vpc.legacy
  id = "vpc-0abc123456789def0"
}
~~~

This is an illustrative example; attributes must be confirmed against the actual resource and provider schema in use. Do not copy assumed values into real environments.

General workflow:

1. Write the resource block with the intended logical address.
2. Declare the `import` block with the target address and actual ID.
3. Initialize providers and modules with locked dependencies.
4. Run `plan` to inspect the import action and related differences.
5. Review the address, ID, account, region, and attributes.
6. Apply the approved import plan.
7. Read state back to confirm the resource is linked accurately.
8. Continue completing HCL and checking plans until the desired state is fully described.

`import` blocks allow recording import operations in configuration and reviewing them via plans. After importing succeeds, the `import` block can be removed if the team does not wish to keep import history in permanent configuration; the resource block and state mapping remain the primary management components.

## 7. Importing with Traditional CLI Commands

Terraform also supports the CLI command:

~~~bash
terraform import aws_vpc.legacy vpc-0abc123456789def0
~~~

This command links an existing resource to an address in state. The corresponding resource block must exist in configuration and appropriately describe the imported object. The CLI command does not auto-generate the entire HCL configuration.

CLI import can be convenient in interactive workflows or controlled scripts. However, `import` blocks generally allow operations to be reviewed in pull requests and fit better with structured GitOps/CI workflows.

Regardless of method, ensure the correct backend, workspace, provider alias, account, and region. Importing into the wrong state can give another environment control over resources outside its scope.

## 8. Generating Initial Configuration Does Not Mean Correct Configuration

Some Terraform versions support generating suggested configuration for imported resources when using `import` blocks alongside a config-generation flag. For example:

~~~bash
terraform plan -generate-config-out=generated.tf
~~~

Exact capabilities and syntax depend on the Terraform version. Generated configuration provides a quick starting point, yet still requires review.

Auto-generated configuration may:

- Include more attributes than necessary.
- Hardcode current values as literals instead of variables or module inputs.
- Contain default values that do not need to be declared.
- Fail to reflect organizational intent and policies.
- Lack dependencies or related resources.
- Lack a reusable pattern across development, staging, and production.
- Mishandle secrets or sensitive data.

Never treat a generated file as finished configuration. Use it as a draft, then standardize naming, variables, modules, tags, lifecycles, policies, and outputs according to the approved design.

## 9. Reading State After Import

After importing succeeds, verify the address and ID are recorded.

List resources in state:

~~~bash
terraform state list
~~~

Inspect attributes of a specific resource:

~~~bash
terraform state show aws_vpc.legacy
~~~

Read overall state:

~~~bash
terraform show
~~~

Results confirm Terraform recognized the right resource and show which attributes the provider read. However, `state show` is not a complete configuration report. It can display computed attributes, defaults, or fields that should not be declared directly.

Cross-check each operationally significant attribute against HCL and policies. For instance, VPC ID and CIDR are basic identity/configuration details; flow logs, subnets, routes, security rules, and network attachments may be separate resources requiring their own imports or declarations.

## 10. Completing Configuration to Match Desired State

After importing, determine what the team wants to continue managing.

### Declaring Important Attributes

Attributes affecting security, networking, data, availability, or cost should be considered for explicit declaration. Copying every computed attribute from state into HCL is unnecessary.

### Using Variables for Environment Differences

If the same module manages multiple environments, turn values that intentionally vary into inputs. For instance, CIDRs, environment tags, or DNS settings can be passed from the root module.

### Splitting Modules by Responsibility

A VPC may relate to subnets, routes, security groups, endpoints, and flow logs. Choose module boundaries based on ownership and lifecycle. Do not lump every resource into one module merely because they were imported together.

### Declaring Dependencies

Dependent resources should be linked via explicit input/output references. Importing a VPC does not automatically import subnets or route tables; each resource must be brought into state separately if Terraform will manage it.

### Adding Policies and Lifecycle Rules

Review mandatory tags, encryption, logging, retention, deletion protection, and lifecycle guards. Do not add `prevent_destroy` or `ignore_changes` mechanically; each rule should reflect an ownership and lifecycle decision.

## 11. One Large Resource May Encompass Many Smaller Resources

A console provisioning action sometimes creates multiple related objects. For example, a network service might consist of a VPC, subnets, route tables, route associations, an internet gateway, a NAT gateway, elastic IPs, and security groups.

Importing the VPC does not automatically bring all these resources into state. Evaluate each object:

- Does Terraform need to manage it?
- Is it managed separately by another module or tool?
- Should any resource only be referenced via a data source?
- Are any resources created and managed automatically by the platform?
- Must any dependencies be imported first to configure subsequent resources?

For some services, a single object visible in the console may be modeled by the provider as multiple resources. Conversely, one IaC resource might manage a group of attributes on a platform object. Read provider documentation to pick the right resource types and import IDs.

## 12. Importing Resources in Modules, `for_each`, and `count`

When a resource resides in a module, the resource address must point to the exact location in the module tree.

Example module address:

~~~hcl
import {
  to = module.network.aws_vpc.this
  id = "vpc-0abc123456789def0"
}
~~~

For resources managed with `for_each`, the target address needs the corresponding key:

~~~hcl
import {
  to = aws_subnet.app["private-a"]
  id = "subnet-0123456789abcdef0"
}
~~~

With `count`, the address typically includes the instance index. Address characters and syntax must match configuration exactly. If the key or index is wrong, the import may bind the resource to an unintended address.

Before importing multiple instances:

- Define meaningful, stable keys rather than relying on fragile ordering.
- Verify no other address already manages the same ID.
- Verify the mapping between key/index and resource ID.
- Review the post-import plan for each instance.
- Avoid restructuring `for_each`/`count` simultaneously with initial adoption unless necessary.

## 13. Handling Drift After Import

Importing records the resource state read by the provider at the time of the operation. It does not automatically make configuration match the resource.

After importing, run a normal plan to inspect differences. A plan may indicate:

- No changes: current configuration matches the state observed by the provider.
- Update in-place: attributes need modification without replacing the resource.
- Replace: changes require creating a new resource and retiring the old one.
- Destroy: configuration no longer requires the resource or the address is incorrect.
- Unknown: values cannot be determined until apply time.

If a plan proposes replace or destroy on a production resource, stop and verify before applying. Check the ID, import address, provider, account, region, HCL, defaults, and `ForceNew` attributes in the provider schema.

You can use a `refresh-only` plan to see state updates based on actual state. However, `refresh-only` does not complete HCL and does not modify cloud resources. After updating state, a normal plan is still needed to see what changes the configuration still requires.

## 14. Do Not Use `ignore_changes` to Mask Incomplete Configuration

A misleading workaround is adding `ignore_changes` to many attributes so the plan stops proposing updates.

This lifecycle rule can be valid when an attribute is intentionally managed by another system. However, using it to hide uninvestigated differences costs the team its ability to detect important drift.

Before using `ignore_changes`, answer:

- Who is the actual owner of the attribute?
- Which tool is permitted to modify it?
- Which value is the authoritative source?
- How will out-of-policy values be detected?
- Which changes still require review or alerting?
- Can the attribute be split into another resource/module to clarify ownership?

If an autoscaler or controller owns a runtime field, design a clear interface between the controller and IaC. Do not ignore an entire block of attributes simply because one field changes dynamically.

## 15. Transferring Ownership from Another Tool

Existing infrastructure may be managed by scripts, consoles, CloudFormation, ARM/Bicep, Pulumi, or another Terraform state.

Transferring ownership requires planning to prevent two tools from writing to the same resource.

A handover workflow:

1. Inventory resources and identify the currently owning tool.
2. Select a change freeze or restriction window.
3. Back up the legacy tool's current state and configuration.
4. Determine how the legacy tool stops managing the resource without deleting it.
5. Write the new configuration and import the resource into the new state.
6. Review the plan to ensure no unexpected destructive changes.
7. Switch pipelines and apply permissions to the new tool.
8. Monitor drift and operations after handover.
9. Archive ownership transfer records and the rollback plan.

Never allow old and new tools to apply changes to one resource concurrently. If a transition period is required, clearly partition attributes or management windows; avoid competing control sources.

## 16. Common Mistakes When Importing

| Error | Common Cause | Resolution |
|---|---|---|
| Resource ID not found | Wrong ID, account, region, or provider alias | Verify identifier and provider configuration |
| Resource already managed | ID already in another state or another address | Identify owner; do not double-import |
| Import succeeds but plan wants to replace | HCL or provider schema mismatch | Review attributes, `ForceNew`, and provider version |
| Plan wants to delete resource | Address or configuration no longer requires resource | Check resource block and module composition |
| Many attributes missing in HCL | Only minimal configuration declared | Add operationally meaningful attributes |
| Dependencies missing from state | Only root resource imported | Import or reference dependencies per ownership |
| Imported into wrong state/workspace | Wrong backend or environment chosen | Halt apply, evaluate mapping, and fix via state workflow |
| Two tools managing simultaneously | Ownership not yet transferred from legacy tool | Align on single owner and handover workflow |

If you import into the wrong address or state, do not proceed with apply to see what happens. Halt changes, back up state per policy, and determine the appropriate state operation. Any remove/move operation must account for whether the real-world resource still exists.

## 17. Comprehensive Example: Adopting an Existing Production VPC

An organization has a manually created production VPC. The team wants to bring the VPC into Terraform to standardize DNS, tags, and logging.

**Step 1 — Inventory:** identify VPC ID, account, region, CIDR, DNS flags, subnets, route tables, gateways, and current owner.

**Step 2 — Ownership:** confirm no other Terraform state or tool is applying changes to the VPC. Select the appropriate production state and back it up per policy.

**Step 3 — Resource block:** create a logical address and declare the important attributes the team wants to maintain.

**Step 4 — Import:** use an `import` block or CLI with the exact VPC ID. Review the import plan before executing.

**Step 5 — State check:** verify the resource address and ID in state. Confirm the provider reads the right VPC.

**Step 6 — Dependencies:** identify which subnets, routes, security groups, gateways, and flow logs need Terraform management. Import each resource according to agreed ownership.

**Step 7 — Configuration reconciliation:** complete HCL, variables, modules, tags, logging, and policies. Do not use `ignore_changes` to hide uninvestigated differences.

**Step 8 — Plan review:** generate a normal plan. Check updates, replacements, and destructions; specifically verify no actions disrupt networking or delete production resources.

**Step 9 — Controlled apply:** apply only changes reviewed and approved per environment procedures.

**Step 10 — Operations:** monitor drift, audit logs, and periodic plans; update ownership documentation.

The ultimate goal is for Terraform to manage the VPC according to the team-approved configuration. Simply importing the VPC ID into state does not finish the adoption process.

## 18. Pre- and Post-Import Checklist

### Before Import

- Does the resource exist and sit in the right account/project/region?
- Is the import ID accurate according to provider documentation?
- Which tool or state currently manages the resource?
- Has the target Terraform address been selected?
- Are provider version and alias pinned accurately?
- Is the state backend backed up and protected?
- Does the resource block describe important attributes?
- Is there a plan to import related dependencies?

### After Import

- Does state map the exact resource address and ID?
- Which attributes did the provider read?
- Does HCL express the desired state and required policies?
- Does the plan have unexpected updates, replacements, or destructions?
- Are related resources imported or referenced properly?
- Are two states or tools managing the same resource?
- Are secrets and sensitive attributes protected in state/plans?
- Were tests, reviews, and approvals completed before applying?
- Have owners and operational procedures been updated?

### When the Plan Is Not Yet Stable

- Verify provider, account, region, and workspace.
- Carefully inspect differing attributes and reasons the provider requires replacement.
- Check defaults, computed values, and schema versions.
- Compare actual state against state.
- Identify other controllers or tools managing attributes.
- Supplement configuration or adjust ownership boundaries.
- Generate a new plan and re-review before applying.

Importing is the step of recognizing and bringing existing resources into managed state. A complete configuration also needs to express intent, critical attributes, dependencies, policies, lifecycle, and ownership. With clear inventory, accurate address imports, complete HCL, and careful plan reviews, teams can adopt existing infrastructure without mistaking identity registration for having fully described how to manage the resource.
