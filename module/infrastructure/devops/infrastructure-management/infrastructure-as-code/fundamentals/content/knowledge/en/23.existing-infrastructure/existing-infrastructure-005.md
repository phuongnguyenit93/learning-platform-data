# Writing Configuration Matching Current State and Checking Before Allowing Edits

Bringing an existing system under Infrastructure as Code (IaC) management requires understanding the running configuration before declaring the desired state. If code is written based on assumptions or default values without inspecting current state, the first **`terraform plan`** may propose broadening permissions, altering networks, replacing servers, or deleting data. A syntactically valid configuration does not mean it accurately reflects the running system.

A safe adoption workflow begins by inventorying resources and actual attributes, confirming ownership, mapping resources into state, and writing configuration matching the current state. Afterward, the team inspects the plan and allows changes only when every discrepancy has been explained and approved. In the **`DEVOPS_IAC_FUNDAMENTALS`** module, this approach brings existing infrastructure under IaC management while keeping state, dependencies, and resource lifecycles consistent.

## Why Match Current State Before Making Changes?

Running infrastructure has often accumulated configurations via consoles, scripts, other tools, or handovers. For example, a VPC may have CIDRs, DNS settings, flow logs, routes, and tags set at different times. If a Terraform configuration describes only part of it and inadvertently uses default values that differ from reality, the plan may propose changing those attributes.

Common risks when adopting existing systems:

- **Unintended changes:** Terraform proposes updating attributes that the team only meant to manage and record.
- **Unwanted replacement:** an attribute that cannot be updated in-place forces the provider to replace the resource.
- **Loss of connectivity:** changing CIDRs, routes, security groups, DNS, or endpoints disrupts workloads.
- **Data impact:** databases, buckets, volumes, or keys have their lifecycle, retention, or encryption altered.
- **Ownership conflicts:** a resource is already managed by another state or tool yet gets imported into a new state.
- **Unexplained drift:** code, state, and actual state are not clearly distinguished, leaving reviewers unsure which source is authoritative.

Therefore, the initial objective is not to have Terraform change many resources. The goal is to accurately determine current state, create exact bindings, and understand every difference before permitting `apply`.

## Distinguishing Configuration, State, and Remote Reality

When managing a resource, distinguish three perspectives:

1. **Configuration:** declarations in IaC code expressing the state the team wants to manage.
2. **Terraform state:** data stored by Terraform mapping resource addresses to remote objects and read/recorded attributes.
3. **Remote reality:** the current configuration and status of the resource on the target cloud or platform.

~~~mermaid
flowchart TD
    A[Configuration in Git] --> D[Terraform plan]
    B[Terraform state] --> D
    C[Remote reality via provider/API] --> D
    D --> E[No-op: configuration matches]
    D --> F[Update: differences require explanation]
    D --> G[Replace or destroy: stop and conduct heightened review]
~~~

If a resource is not yet managed by Terraform, state may lack a binding even though the object exists in the cloud. In that case, inventorying and importing are required before evaluating differences among code, state, and reality.

A normal `plan` command can refresh information for resources already in state before comparing. It does not automatically discover and import all unmanaged resources. Discovering existing resources requires inventory/API queries, cloud asset inventories, or dedicated discovery processes.

## Step 1: Inventory Current State Before Writing Configuration

Before creating resource blocks, collect information from the platform using read-only APIs/CLIs or controlled management interfaces. The inventory scope should cover:

| Group | Attributes to Record | Example Questions |
| --- | --- | --- |
| Identity | Resource ID, name, account/project, region, owner | Is this the exact object to adopt? |
| Network | VPC/VNet, subnet, CIDR, routes, security groups, endpoints | Which workloads depend on this connectivity path? |
| Security | IAM, trust policy, encryption, public access, keys | Do current permissions and protections meet standards? |
| Data | Versioning, backup, retention, lifecycle, deletion protection | Is there data that must not be lost or altered? |
| Operations | Monitoring, logging, health checks, maintenance | Who receives alerts and handles incidents? |
| Cost | SKU/size, capacity, storage, traffic, licenses | Are there recurring costs or limits to preserve? |
| Associations | Associations, DNS, load balancers, dependencies, other states | Which components are affected if the resource changes? |
| Governance | Tags, policies, change windows, approvals, owner | Who has authority to modify and approve? |

Record the source and collection timestamp. Resource state may change between inventorying and planning; for critical resources, re-query right before generating the final plan.

### Verifying the Right Account and Provider Scope

A valid ID can still point to a resource in a different account or region. Before importing or reading data, confirm:

- Credentials or workload identity in use.
- Account, subscription, project, or organization.
- Region/zone and provider alias.
- Backend, workspace, and state key.
- Full resource ID per the platform API.

Do not rely on default configurations on personal machines or runners. Use explicit input variables and provider configurations, and check execution identity via appropriate APIs before reading or modifying resources.

## Step 2: Determine Resource Ownership

A resource may currently be managed by:

- An existing Terraform state.
- Another IaC project or cloud-native tool.
- A configuration management system.
- An operations team performing manual tasks.
- A controller or service automatically adjusting attributes.

Before adopting, determine which source owns the lifecycle. Never import the same remote object into two active states. If an old state owns the resource, establish a clear handover workflow: freeze changes, back up state, transfer or remove the binding from the old state per plan, and verify the new state.

If certain attributes are managed by another service, document the boundary. For instance, Terraform can manage the VPC and subnets while a Kubernetes controller manages workload replica counts. Avoid letting two tools write the same attribute because they can continuously overwrite each other.

## Step 3: Map Existing Resources into Terraform State

When a resource exists without a binding in state, use import to connect the resource address to the import ID defined by the provider.

For example, an existing VPC on AWS has ID `vpc-0123456789abcdef0`. The intended configuration uses address `aws_vpc.shared`:

~~~hcl
resource "aws_vpc" "shared" {
  cidr_block           = "10.40.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true
  instance_tenancy     = "default"

  tags = {
    Name        = "shared-production"
    Environment = "production"
    Owner       = "platform"
  }
}

import {
  to = aws_vpc.shared
  id = "vpc-0123456789abcdef0"
}
~~~

This is an illustrative example; CIDR, DNS settings, and tag values must come from verified current state or approved change decisions. The import ID and resource schema must match the AWS provider version in use.

You can use an `import` block in configuration to review alongside a pull request, or use the CLI command:

~~~bash
terraform import aws_vpc.shared vpc-0123456789abcdef0
~~~

Importing only creates a binding in state; it does not automatically guarantee configuration matches and does not generate complete resource blocks. After importing, use these commands to inspect the address and attributes recorded by the provider:

~~~bash
terraform state list
terraform state show aws_vpc.shared
~~~

State output may contain sensitive data. Never commit state or paste full output into public logs.

## Step 4: Write Configuration Reflecting Accurate Current State

After inventorying and importing, write resource blocks with the attributes to be managed. Distinguish:

- **User-configurable attributes:** declare explicitly when they affect behavior, security, or operations.
- **Computed/read-only attributes:** read by the provider from the API and not directly configurable.
- **Default values:** may be applied by Terraform/provider/API; verify actual values and provider version.
- **Attributes outside the module's ownership:** do not casually bring under management if another controller is the owner.

Do not mechanically copy every attribute appearing in `state show` into code. Some values are API-generated outputs, some are aggregate fields, and some cannot be set directly. Conversely, critical attributes such as encryption, public access, retention, backups, deletion protection, and network exposure should be reviewed explicitly.

### Example VPC Reconciliation

Suppose the API reports the existing VPC as:

| Attribute | Verified Actual Value |
| --- | --- |
| VPC ID | `vpc-0123456789abcdef0` |
| CIDR | `10.40.0.0/16` |
| DNS support | `true` |
| DNS hostnames | `true` |
| Tenancy | `default` |
| Name tag | `shared-production` |

The resource block must describe managed values and match verified data. If configuration sets `enable_dns_hostnames = false` when reality is `true`, the plan may propose disabling DNS hostnames. If this is strictly an adoption step, that change must not be applied silently.

### Provider Defaults and Value Normalization

Providers can apply default values, normalize lists, or merge tags from provider-level configurations. This can make a plan show differences even when configuration intent looks nearly identical.

For example, the AWS provider can use `default_tags` to inject common tags. Resource `tags` and the aggregate `tags_all` attribute can differ due to inherited tags. Understand tag sources and determine which tags are managed by the resource versus provider defaults or other tools.

When a plan reports an attribute change:

1. Check the value in the current API.
2. Check the schema and behavior of the locked provider version.
3. Determine whether the value is directly configured or defaulted by the provider/API.
4. Check whether another controller or tool manages that attribute.
5. Adjust configuration or ownership boundaries if needed, then generate a new plan.

Do not add values to code solely to clear diffs without understanding the impact. A change that looks like normalization can alter real-world behavior.

## Step 5: Controlled Refresh and Drift Inspection

For resources already in state, a normal `terraform plan` refreshes info from the provider before computing changes, unless options alter refresh behavior. You can run a `refresh-only` plan to see differences between state and remote reality:

~~~bash
terraform plan -refresh-only -out=refresh.tfplan
terraform show refresh.tfplan
~~~

A `refresh-only` plan focuses on updating state to reflect the current state of already managed resources. It does not edit configuration in Git and does not push cloud resources to the desired configuration. If state updates need to be accepted to match remote reality, review before running:

~~~bash
terraform apply refresh.tfplan
~~~

Applying a `refresh-only` plan updates state from provider-read data; it does not perform normal configuration changes on remote resources. Even so, review is required because state is critical data and affects subsequent plans.

Note: `refresh-only` does not discover unmanaged resources and does not replace importing. It also sees only attributes the provider can read and store in state.

## Step 6: Generate a Normal Plan and Classify Every Difference

Once bindings and configuration are prepared, generate a normal plan:

~~~bash
terraform plan -input=false -out=adoption.tfplan
terraform show -no-color adoption.tfplan
~~~

Read the plan per resource address and classify:

| Plan Result | Meaning | Handling During Adoption Phase |
| --- | --- | --- |
| No changes | Code, state, and provider-read data match | Consider finalizing baseline if other requirements pass |
| Update in-place | One or more attributes will change | Explain each attribute; confirm whether within adoption goal |
| Create | Terraform lacks a binding or config requires adding a resource | Verify whether resource truly needs creation or exists unimported |
| Replace | Resource needs to be replaced | Stop and investigate cause, data, downtime, and recovery plan |
| Destroy | Resource will be deleted | Do not proceed without explicit deletion decision and proper approval |
| Unknown after apply | Value determined only at execution time | Identify source and assess whether it alters critical decisions |

During initial adoption, a no-op plan is usually good evidence that configuration is synced with current state within Terraform's management scope. However, a no-op does not prove all security requirements or application behaviors are sound; appropriate policy, API, and behavioral checks are still required.

If a plan has updates, do not assume it is an error. The team might intentionally want to standardize tags or enable logging. Yet every change must be explained and clearly separated from the pure adoption step. For high-risk changes, finalize the baseline first and create a separate pull request for the desired change.

## Handling Common Types of Discrepancies

### Code Value Differs from Current State

If code specifies a value different from the API, determine which value is the approved target. During adoption, it is usually best to adjust code to match verified current state. If the organization wants to change it, log that change as a separate request and assess impact before applying.

### Attribute Managed by Another Tool

Some attributes may be continuously updated by another controller or service. If Terraform also tries to enforce a value, the two systems can create a drift loop. First determine the owner of the attribute. Options include:

- Transferring attribute ownership to Terraform under a handover plan.
- Keeping the attribute outside module scope and not declaring a resource managing it.
- Using a narrowly scoped `lifecycle.ignore_changes` only when genuinely necessary so Terraform ignores changes to an attribute managed by another system.

For example:

~~~hcl
resource "aws_autoscaling_group" "app" {
  # Other attributes

  desired_capacity = 3

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
~~~

This example may fit if an external autoscaler is identified as the owner of `desired_capacity`. However, if Terraform must enforce exact capacity, ignoring this attribute weakens desired state. `ignore_changes` is not a fix for every diff; use it only with clear ownership boundaries and alternative monitoring.

### Computed or API-Normalized Attributes

A provider may read an API-normalized value that differs from the initial configuration string. Check provider documentation and the plan. Do not use `ignore_changes` to mask differences before determining whether it is valid normalization or misconfiguration.

### Resource Exists Without a State Binding

If a plan proposes `create` while inventory shows the object already exists, do not apply to test. Verify resource ID, account, region, and owner, then import into the right address. Generate a new plan to confirm Terraform recognizes the object.

## Using Auto-Generated Configuration as a Draft

Some Terraform versions support generating suggested configuration during import planning, for example:

~~~bash
terraform plan -generate-config-out=generated.tf
~~~

This flag must be used with `import` blocks and a supported Terraform version. Generated configuration may include more attributes than needed, naming inconsistent with module standards, or values needing review. Treat it as a draft, not finished production code.

After generating configuration:

1. Check resource type and provider version.
2. Remove or adjust unnecessary read-only/computed attributes.
3. Name resources, variables, and outputs per repository conventions.
4. Separate modules and dependencies along ownership boundaries.
5. Confirm no secrets or sensitive data were written into code.
6. Run `fmt`, `validate`, and re-plan.
7. Review all update, replace, or destroy actions.

If the Terraform or provider version does not cleanly support config generation, write resource blocks based on documentation and inventoried data.

## Checks Before Permitting Apply

A review workflow can use the following gates:

1. **Scope gate:** correct account/project, region, workspace, backend, and state key.
2. **Ownership gate:** no other state or tool improperly owns the same resource.
3. **Inventory gate:** key attributes have been collected and verified.
4. **Configuration gate:** code accurately reflects current state or explicitly states intentional changes.
5. **Plan gate:** all creates/updates/replaces/destroys are classified and explained.
6. **Security gate:** IAM, encryption, public access, networking, and secrets have been reviewed.
7. **Data gate:** backups, retention, deletion protection, and recoverability are confirmed.
8. **Dependency gate:** dependent resources, other states, and external services have been checked.
9. **Approval gate:** appropriate owners and reviewers approve the exact plan artifact.
10. **Post-apply gate:** APIs, state, and service behavior are verified after deployment.

If a pull request aims strictly to adopt resources, prioritize a plan with no unintended remote changes. If the plan includes approved changes, clearly note them as additional standardization and maintain an appropriate separate rollout plan.

~~~mermaid
flowchart TD
    A[Inventory existing resources] --> B[Verify account, region, and owner]
    B --> C[Check current state]
    C --> D{Resource already has binding?}
    D -- No --> E[Import into exact resource address]
    D -- Yes --> F[Read state and refresh]
    E --> G[Write configuration matching current state]
    F --> G
    G --> H[Validate and generate plan]
    H --> I[Classify every difference]
    I --> J{No-op or all changes approved?}
    J -- No --> K[Stop, fix config, or add review]
    K --> G
    J -- Yes --> L[Approve and apply exact saved plan if needed]
    L --> M[Verify API, state, and behavior]
    M --> N[Monitor drift and ownership]
~~~

## Example: Adopting an Existing Production VPC

Suppose the Platform team needs to bring an existing production VPC into Terraform. The VPC has CIDR `10.40.0.0/16`, DNS support and DNS hostnames enabled, `default` tenancy, plus owner and environment tags. Subnets, route tables, and security groups are used by other teams.

Appropriate workflow:

1. Use read-only APIs/CLIs to confirm VPC ID, account, region, CIDR, DNS settings, tags, and associations.
2. Confirm the Platform team owns the VPC and no other state manages this object.
3. Check target backend/workspace and back up state per procedure.
4. Write the resource block with attributes matching verified data.
5. Add an `import` block for the exact VPC ID.
6. Run the import plan and review actions.
7. Apply the import operation via approved workflow.
8. Run a normal plan and check whether Terraform proposes changing CIDR, DNS, tags, or network attributes.
9. If diffs exist, inspect the cause and determine which changes fall outside adoption scope.
10. Only when the plan has no unexpected changes—or intentional changes are approved—permit applying the corresponding plan.
11. Verify the VPC ID is unchanged, subnets/routes/associations remain intact, and workloads maintain connectivity.

If the plan proposes turning off DNS hostnames or changing CIDR, stop. Do not use `ignore_changes` to hide that diff. First verify API data, provider version, and configuration. If actual values are confirmed and the team only intends to adopt, update the resource block to reflect current state and generate a new plan.

## Distinguishing Current-State Adoption from Security Hardening

A legacy system may not fully meet current standards. For example, a bucket might lack versioning or a security group might have overly broad rules. During adoption, accurately record current state and classify issues, avoiding accidentally fixing many things in a single step without assessing impact.

This can be split into two phases:

- **Adoption/baseline:** verify owner, import, write configuration matching current state, and prove the plan has no unintended changes.
- **Remediation/hardening:** create separate changes to bring the system to desired standards, complete with risk assessment, testing, approval, maintenance windows, and rollbacks.

If a severe security violation requires immediate action, remediation can be prioritized via incident or emergency change workflows. In that case, document the reason, owner, scope, evidence, and how code/state will be synced after the emergency action.

Do not make configuration appear compliant by assuming current state is already fixed. Code, state, and actual resources must reflect the same verified state.

## Common Mistakes

- **Writing code from assumptions:** default values or outdated docs do not reflect current reality.
- **Importing before determining ownership:** can create two states managing the same resource.
- **Confusing refresh with discovery:** refresh only updates resources with existing bindings; it does not discover all unmanaged resources.
- **Applying immediately after import:** plans may contain unintended updates, replacements, or destructions.
- **Copying every field from `state show`:** can pull computed/read-only fields into code or make configuration hard to maintain.
- **Using `ignore_changes` to force a clean plan:** can mask critical drift and forfeit control over desired state.
- **Mixing adoption and hardening:** makes it hard to distinguish changes needed for adoption from new improvements.
- **Ignoring provider defaults:** tags, default values, or normalizations can produce unexplained diffs.
- **Skipping dependency checks:** a resource may be managed properly while changing it disrupts many other workloads.
- **Not saving inventory evidence:** makes it hard to explain why configuration was written with specific values.
- **Assuming no-op proves everything is safe:** a no-op plan does not replace policy, security reviews, and behavioral testing.

## Self-Check Exercise

A team is adopting a production security group attached to multiple workloads. The API shows existing rules allowing HTTPS from an internal network range and SSH from an administrative subnet. The team's initial resource block declares only HTTPS and omits the SSH rule.

Answer the following:

1. Before writing code, which attributes and workloads should be inventoried?
2. How do you confirm the security group is not already managed by another state?
3. After importing, the plan proposes deleting the SSH rule. Why should you not apply immediately?
4. If the SSH rule is an approved operational requirement, how should it be represented in configuration?
5. If the SSH rule is a legacy exception no longer needed, what workflow is required to remove it?
6. Why is applying `ignore_changes` to all ingress rules not an appropriate solution?
7. What evidence should be saved before and after adoption?

Hint: check security group ID, VPC, account, region, IPv4/IPv6 rules, owner, and all workloads attached to the group. Confirm no other state owns it before importing. If the SSH rule is current state to retain during baseline, declare the rule accurately and regenerate the plan. If removing it, treat it as a separate security change requiring owner confirmation, traffic flow evaluation, testing, and approval. Do not ignore all ingress via `ignore_changes` because Terraform would then lose control over critical rules.

When bringing an existing system into IaC, start from **verified current state**, establish clear owners, accurately map resources into state, and write configurations reflecting attributes within management scope. Read the plan as a gate before allowing edits: every difference must have a clear cause, impact, and decision. This approach enables safe infrastructure adoption, builds a reliable baseline, and paves the way for subsequent standardization changes.
