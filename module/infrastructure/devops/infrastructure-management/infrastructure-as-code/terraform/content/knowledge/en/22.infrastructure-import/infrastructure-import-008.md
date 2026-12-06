# Adjusting Configuration So the Post-Import Plan Makes No Unintended Changes

**Chapter: Infrastructure Import**

In module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, learners practice managing infrastructure with Terraform and HCL, from providers, resources, and modules to plan/apply workflows and the dependency graph. When bringing an existing resource into Terraform, the import operation only establishes the binding between the resource address in configuration and the actual object. It does not automatically produce a complete HCL configuration, nor does it guarantee the next plan will propose no changes.

After importing, Terraform compares the desired configuration against attributes read from the provider and data recorded in state. If HCL omits an attribute whose actual value differs from the provider's default, declares a wrong value, uses the wrong provider configuration, or binds the object to the wrong resource address, the plan may propose unintended updates or replacements.

The goal of this lesson is to help operators adjust HCL after import to accurately describe the infrastructure to manage, recognize changes proposed by the plan, and apply only when the impact is clearly understood.

## 1. Import only creates a binding; it does not auto-sync configuration

Terraform manages a resource through three components:

- **Configuration:** HCL describing the desired state.
- **State:** records the binding between a resource address and an actual object, along with attributes Terraform knows.
- **Remote object:** the real resource on the cloud platform or target system.

Import binds an existing remote object to a resource address in state. Afterward, plan reads the state from the provider and compares it against HCL.

~~~text
Existing resource
        |
        v
Import to resource address
        |
        v
Terraform State records binding
        |
        v
Provider refreshes actual attributes
        |
        v
Compare HCL with actual state
        |
        v
Plan: no-op, update, or replacement
~~~

Therefore, a successful import does not mean the configuration is accurate. A resource may already be in state while the plan still proposes multiple changes. This is a normal step when bringing existing infrastructure under management, and must be addressed before applying.

## 2. Distinguishing CLI import and import blocks

Terraform supports two common ways to import resources.

### 2.1. The terraform import command

The CLI command imports an object into an address declared in the configuration:

~~~bash
terraform import aws_vpc.main vpc-0123456789abcdef0
~~~

The resource block must exist in configuration and the provider must be able to find the object by import ID. The CLI `import` command updates state; it does not create resources on the cloud and does not automatically generate complete HCL for every attribute.

After importing, inspect state and run plan:

~~~bash
terraform state show aws_vpc.main
terraform plan
~~~

### 2.2. Import block

With Terraform versions supporting import blocks, you can declare import intent in HCL:

~~~hcl
import {
  to = aws_vpc.main
  id = "vpc-0123456789abcdef0"
}
~~~

Import blocks let Terraform include the import operation in the execution plan. When reviewing the plan, the operator can see which resource will be imported and which configuration changes are still proposed. Applying the reviewed plan executes the import and updates state.

Import blocks are supported starting in Terraform 1.5.0. Additional capabilities, such as import with `for_each`, depend on specific Terraform versions; check the documentation for the version you are using.

Regardless of the method used, the post-import goal remains the same: each remote object is bound to exactly one resource instance in state, and HCL accurately describes the state the team wants to manage.

## 3. Surveying the resource before writing HCL

Do not guess configuration solely from the resource name or a few attributes visible in the console. Before importing, gather the necessary details from APIs, console, platform CLI, or an inventory system.

Information to survey:

- Resource ID and resource type.
- Account, project, subscription, or tenant owning the resource.
- Region, zone, or endpoint.
- Manageable configuration attributes.
- Tags, labels, policies, and metadata.
- Relationships with subnets, security groups, networks, disks, or other resources.
- Service-generated or read-only attributes.
- Ongoing changes happening outside Terraform.
- Permissions of the provider identity used for import and refresh.

For example, when importing a VPC, you need the exact CIDR, DNS support, DNS hostnames, tenancy, tags, and account/region. Knowing only the VPC ID is not enough to write the desired configuration.

Distinguish the current state from the target state. If the team wants to keep the resource as-is, HCL must reflect current attributes of management significance. If the team intentionally wants to change an attribute after import, the plan must show that exact planned and approved change.

## 4. Choosing the right resource address before import

Import must bind the remote object to the exact Terraform address. The address can be in the root module, inside a child module, or be a keyed instance.

Address examples:

| Case | Resource address |
|---|---|
| Resource in root module | **aws_vpc.main** |
| Resource in module | **module.network.aws_vpc.main** |
| Resource using count | **aws_instance.worker[0]** |
| Resource using for_each | **aws_subnet.private["app_a"]** |
| Resource in keyed module | **module.region["ap-southeast-1"].aws_vpc.main** |

If the resource uses `for_each`, keys should be stable and reflect logical identity. Changing a key after import can cause Terraform to treat the old instance as gone and propose creating a new instance.

Example importing into a module instance:

~~~hcl
import {
  to = module.network.aws_vpc.main
  id = "vpc-0123456789abcdef0"
}
~~~

The target address must match an actual resource block. If you import into the wrong address, Terraform may fail to find the configuration or later propose creating another resource at a different address.

Do not import the same remote object into multiple resource addresses or multiple independent states. An object should have one clear Terraform owner.

## 5. Writing resource blocks reflecting actual attributes

After determining the address, write the resource block with the inputs the provider needs to manage the resource. Not every attribute shown in state has to be declared in HCL.

Example of an existing VPC:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block           = "10.140.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name        = "platform-production"
    Environment = "production"
    ManagedBy   = "Terraform"
  }
}

import {
  to = aws_vpc.main
  id = "vpc-0123456789abcdef0"
}
~~~

Values in the example are illustrative data. When applying to a real VPC, replace them with the CIDR, DNS settings, and tags surveyed from that specific object or with an approved target state.

If the actual VPC has DNS support disabled, yet HCL declares `true`, the plan may propose enabling DNS support. If the configured CIDR differs from the actual CIDR, the provider may propose replacement because a VPC's CIDR cannot be modified via a normal in-place update. Therefore, verify every high-impact attribute before applying.

## 6. Distinguishing configurable attributes from computed attributes

State may contain more attributes than an operator needs to declare. Provider schemas typically have these attribute groups:

- **Required:** must be configured to create the resource.
- **Optional:** users can declare it or let the provider apply default behavior.
- **Computed:** returned by the provider or service; users do not set the value directly.
- **Optional + Computed:** can accept a value from configuration or be determined by the provider if left unset, depending on the schema.

For example, a resource may have an ID, ARN, creation timestamp, DNS name, or service-generated status. These are usually computed attributes. Do not attempt to assign these values in HCL if the provider does not allow it.

Conversely, attributes such as CIDR, size, encryption settings, policies, or tags may be meaningful management inputs. If an important input is omitted, the provider may apply a default that differs from the value on the remote object.

Read the resource documentation for the exact pinned provider version. Do not assume computed attributes in state can be copied verbatim into HCL configuration.

## 7. Being careful with provider and service defaults

A common cause of unintended plans is leaving attributes unset in configuration when actual values differ from the defaults used by the provider.

Examples:

- The existing resource has encryption enabled, while HCL omits the encryption attribute and the provider defaults differently.
- The resource has DNS support disabled, while the provider or service defaults to enabled.
- A timeout, retention, or deletion protection attribute has a current value differing from the default.
- Existing tags are partially managed by provider-level default tags.

After importing, compare actual values with the defaults of the exact provider version. For attributes impacting security, cost, or availability, declare them explicitly if they are part of the desired state.

Do not mechanically declare every attribute explicitly. Include in HCL only the attributes needed to express the management contract and avoid relying on defaults that change between provider versions.

## 8. Handling tags and provider default_tags

Tags are a frequent source of small, recurring changes after import. Providers may support default tags in the provider configuration while resources can declare their own tags.

Example:

~~~hcl
provider "aws" {
  region = "ap-southeast-1"

  default_tags {
    tags = {
      ManagedBy = "Terraform"
      Team      = "platform"
    }
  }
}

resource "aws_vpc" "main" {
  cidr_block = "10.140.0.0/16"

  tags = {
    Name        = "platform-production"
    Environment = "production"
  }
}
~~~

Effective tag values can be the combined result of provider default tags and resource tags per the provider's rules. When importing, compare actual tags, tags declared on the resource, and default tags on the provider.

Do not use aggregated or computed attributes like **tags_all** to replace the **tags** input if the provider schema specifies otherwise. Refer to the current provider version documentation to know which attribute is configurable and which merely reflects the merged result.

If another system is responsible for managing a set of tags, define ownership clearly. Avoid having Terraform and another tool continuously overwrite each other's tags.

## 9. Reading the plan after import

The plan shows what Terraform expects to do when the configuration is applied. After importing, carefully inspect every resource and every changed attribute.

Common symbols in plan output:

| Symbol | Meaning |
|---|---|
| **+** | Create resource |
| **~** | Update in-place |
| **-** | Destroy resource |
| **-/+** | Destroy and then recreate resource |
| **+/-** | Create new first and then destroy old resource when lifecycle permits |
| **<=** | Read data source |

When importing an existing resource that you intend to keep unchanged, the goal is usually a plan proposing no unintended changes. If the plan shows an import action alongside an update or replacement, understand every change before applying.

For example, the plan may show:

~~~text
  # aws_vpc.main will be imported
    id = "vpc-0123456789abcdef0"

  # aws_vpc.main will be updated in-place
  ~ enable_dns_hostnames = false -> true
~~~

This indicates Terraform expects to import the VPC and then enable DNS hostnames. If the goal is to preserve the current state, edit HCL to reflect `false`. If changing to `true` is intentional, assess the impact and approve it separately.

Do not treat a plan with mostly benign output or few changes as safe by default. Review replacements, destroys, updates, IAM changes, encryption, network access, and sensitive data.

## 10. Distinguishing no-op, update, and replacement

After import, the plan typically falls into one of three main categories:

### 10.1. No-op

Terraform knows the resource, provider refresh detects no differences needing adjustment, and HCL matches the desired state. This is the expected result if the goal is to adopt the resource without modifying it.

### 10.2. In-place update

The provider can update attributes without replacing the resource. Examples include certain tags, descriptions, or settings with update APIs. Even without replacement, updates can still affect operations.

### 10.3. Replacement

The provider must create a new resource and delete the old one when an attribute cannot be updated in-place, or when an address/state change causes Terraform to view it as a different resource.

Replacement can cause downtime, IP address loss, endpoint changes, connectivity disruption, or data loss depending on resource type. Do not apply a replacement just to make the plan clean.

## 11. Identifying why a plan proposes replacement

Common causes:

- HCL declares a different value for an immutable attribute or one forcing replacement per the provider schema.
- Resource imported into the wrong account, region, or provider configuration.
- Imported into the wrong resource address.
- Mismatched `for_each` key or `count` index.
- Resource inside a module was renamed or its path changed.
- Provider version changed how an attribute is handled.
- Provider default differs from actual configuration.
- An attribute was omitted and the provider recomputed it from defaults.
- Resource was modified outside Terraform after surveying.

In the plan, watch for annotations like **forces replacement**, **must be replaced**, or **-/+**. Read the specific attribute forcing replacement and check provider documentation. Do not draw conclusions solely from Terraform showing the resource has a change.

If a resource address changed due to HCL refactoring, you can use a `moved` block to transition the binding when the same object remains managed:

~~~hcl
moved {
  from = aws_vpc.main
  to   = module.network.aws_vpc.main
}
~~~

A `moved` block handles address changes in Terraform state; it does not turn an immutable attribute into an in-place updatable attribute.

## 12. Choosing desired state when current state differs from expectations

After surveying, two situations may arise:

1. The team wants to keep existing infrastructure unchanged and bring it into Terraform.
2. The team wants to adopt the infrastructure and then intentionally modify certain attributes.

These two cases require different review approaches. To keep things unchanged, HCL should describe the current values of management significance. To make changes, explicitly document which changes are permitted, why, and their impact.

For example, a bucket currently has versioning enabled, but HCL omits versioning. If the desired state is to keep versioning, declare the appropriate state matching the resource schema. If the goal is to disable versioning, the plan must make that change clear and operators must evaluate the impact on object recovery.

Do not use import as a way to slip infrastructure into state and apply unreviewed configuration changes. Importing and applying configuration changes are two decisions that can be separated.

## 13. Using lifecycle ignore_changes with narrow limits

Sometimes an attribute is managed by another system or frequently changes outside Terraform. The lifecycle meta-argument **ignore_changes** can prevent Terraform from proposing updates for specified attributes during update planning.

Example:

~~~hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    ignore_changes = [
      tags["LastPatchedBy"]
    ]
  }
}
~~~

In this example, an external patching system is responsible for updating the `LastPatchedBy` tag. Terraform continues managing the other attributes, while changes to the selected tag will not generate update plans per the `ignore_changes` rule.

Only use `ignore_changes` when attribute ownership is clear and documented. Do not use **ignore_changes = all** just to make the plan look clean; that can hide critical drift.

`ignore_changes` does not:

- Prevent Terraform from creating or destroying the resource.
- Guarantee the resource will not be replaced for other reasons.
- Substitute for understanding which attributes are managed externally.
- Fix actual values or update state in a general sense.

Restrict the list strictly to attributes managed externally and periodically review whether the exception is still necessary.

## 14. Lifecycle prevent_destroy cannot fix bad configuration

**prevent_destroy** can block a plan that needs to destroy a resource while the lifecycle rule remains present in configuration:

~~~hcl
resource "aws_db_instance" "main" {
  identifier = var.database_identifier

  lifecycle {
    prevent_destroy = true
  }
}
~~~

This is a useful guardrail for critical resources, yet it does not turn a replacement plan into a no-op. Terraform may fail with an error because the plan needs to destroy while the configuration forbids it.

`prevent_destroy` does not replace backups, plan review, or accurate configuration. If the entire resource block is removed from configuration, the lifecycle rule is no longer there to protect the resource as operators might expect. Use it as an additional layer of protection and keep the resource block in configuration.

## 15. Handling imports into modules, count, and for_each

For resources inside modules or created across multiple instances, the import address must include the full module path and instance key.

Example resource in a module:

~~~hcl
import {
  to = module.network.aws_subnet.private["app_a"]
  id = "subnet-0123456789abcdef0"
}
~~~

Example resource with `count`:

~~~hcl
import {
  to = aws_instance.worker[0]
  id = "i-0123456789abcdef0"
}
~~~

Example resource with `for_each`:

~~~hcl
import {
  to = aws_subnet.private["app_a"]
  id = "subnet-0123456789abcdef0"
}
~~~

The key in the address must match the key produced by the `for_each` configuration. If the key is changed, Terraform may view the old instance as no longer existing and propose destroy/create.

When importing multiple instances, verify each remote ID is bound to the exact right key. Do not reuse the same ID for multiple keys unless the provider and resource type have a clearly documented special model; normally one remote object should have only one binding in state.

## 16. Checking provider configuration before import

Provider configuration determines the account, region, project, or endpoint where Terraform operates. Importing with the wrong provider alias can fail to find the resource or read an object with a similar ID in a different environment.

Before importing:

- Confirm provider source and version.
- Confirm region or endpoint.
- Confirm account/project/subscription identity.
- Check required read and management permissions.
- For modules using aliases, verify the mapping in `providers`.
- Do not write credentials directly into HCL or logs.

After importing, use data sources or appropriate platform tools to confirm account identity if needed. Do not infer the account from alias names like `primary` or `production`.

## 17. Distinguishing import from data sources

Not every resource Terraform reads needs to be imported.

| Need | Mechanism |
|---|---|
| Terraform needs to own the creation, update, and deletion lifecycle of the resource | Resource block and import |
| Only need to read information about a resource owned by another system | Data source |
| Need to reference outputs from another Terraform stack | Output sharing mechanism or `terraform_remote_state` after evaluating permissions |
| Need to bring an existing resource into a root module's state | Import |

If a resource is owned by another team or system and your module only needs an ID or endpoint, a data source is usually more appropriate. Import brings the resource into the current configuration's state and can create ownership conflicts if the other system continues managing the same object.

## 18. Process for bringing a resource to a stable plan after import

You can follow this workflow:

1. **Confirm ownership:** confirm the resource is not managed by another state.
2. **Survey current state:** gather ID, account, region, and key attributes.
3. **Choose address:** determine root/module path and `count` or `for_each` key.
4. **Write resource block:** declare required inputs per the provider schema.
5. **Declare import:** use an import block or CLI with the exact ID.
6. **Check binding:** inspect state and confirm the resource address is bound to the right object.
7. **Run plan:** classify no-op, update, replacement, and destroy.
8. **Adjust HCL:** fix mismatched values if the goal is preserving the current state.
9. **Review exceptions:** only use `ignore_changes` for attributes with clear external ownership.
10. **Re-plan:** confirm there are no unintended changes remaining.
11. **Controlled apply:** only apply imports or changes that have been reviewed and approved.
12. **Post-apply verification:** inspect state, actual resource, and logs.

Reference commands:

~~~bash
terraform import aws_vpc.main vpc-0123456789abcdef0
terraform state show aws_vpc.main
terraform plan
~~~

If using an import block, review the import action in the plan and then apply per team procedure. The commands above only illustrate sequence; IDs and addresses must be replaced with values from your real environment.

## 19. Common causes of unintended changes in the plan

| Cause | Symptom | Resolution |
|---|---|---|
| HCL omits attribute differing from default | Plan proposes update | Survey current state and declare desired value explicitly |
| Wrong CIDR or immutable attribute declared | Plan proposes replacement | Verify resource ID and actual attributes |
| Imported with wrong provider/account/region | Cannot find or reads wrong resource | Check provider identity and mapping |
| Imported to wrong resource address | Plan proposes creating resource at another address | Fix import target or move binding cleanly |
| Unstable `for_each` key | Old instance deleted and new instance created | Keep logical keys stable |
| Tags conflict with `default_tags` | Plan repeatedly modifies tags | Align tag conventions and define ownership |
| Different provider version | Schema/defaults or plan changes | Pin version and review changelog |
| External system modifies attributes | Drift appears after refresh | Identify owner and consider narrow `ignore_changes` |
| Resource used instead of data source | Terraform tries to own a resource not belonging to the team | Choose the right management model |
| Another state already manages the same object | Conflicts or two sides overwriting | Establish a single state owner |

## 20. Post-import plan review checklist

- [ ] Resource ID and resource address match.
- [ ] Resource is managed by only one state owner.
- [ ] Provider source, version, account, and region are correct.
- [ ] HCL reflects actual attributes to be preserved.
- [ ] Computed attributes are not misdeclared as inputs.
- [ ] Provider and service defaults have been checked.
- [ ] Tags and provider `default_tags` do not conflict.
- [ ] No unexpected replacements or destroys.
- [ ] Every in-place update has a clear reason and reviewed impact.
- [ ] `for_each` keys/`count` indices are stable.
- [ ] `ignore_changes` applies only to attributes with clear external ownership.
- [ ] `prevent_destroy` is used as an additional guardrail, not a substitute for review.
- [ ] Outputs and sensitive data are protected.
- [ ] Adjusted plan accurately reflects the desired state.
- [ ] Import/apply occurs only after required approvals.

## 21. Conclusion

Import brings an existing resource into Terraform state by creating a binding to a resource address. To prevent unintended changes in the plan, HCL must accurately describe the resource's managed attributes, use the right provider configuration, and target the right instance address. Understand the difference between inputs and computed attributes, and check defaults, tags, provider schemas, and attributes that force replacement.

Survey the current state before writing configuration, review import addresses, read the plan carefully, and distinguish no-ops from updates or replacements. Only use lifecycle `ignore_changes` for attributes with clear external ownership; do not use it to hide configuration mismatches. Once the plan reflects the desired state and all changes have been evaluated, the resource is ready to be managed by Terraform in a controlled manner.
