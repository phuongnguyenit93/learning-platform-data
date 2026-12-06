# Assessing Impact on Names, Network Addresses, Data, and Access Permissions

A Terraform plan may show a large number of changes, yet resource count alone does not convey the full level of risk. A name change can break links to monitoring systems; a CIDR or route change can disconnect services; a database replacement can cause downtime or data loss; expanding an IAM policy can grant permissions beyond what is needed. Therefore, plan review must assess the practical impact of each change on running systems.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, plan review connects resource configuration, state, the dependency graph, and the `plan/apply` workflow. This lesson, part of the **Plan Review** chapter, guides evaluating changes across four categories: names and identifiers, network addresses, data, and access permissions. The goal is to identify what changes, which components are affected, the level of risk, and the prerequisites required before approval.

## 1. Read a Plan by Impact, Not Just Resource Count

A Terraform plan compares the desired configuration against state and information read from the provider to propose actions. During review, identify both direct actions and downstream consequences for dependent components.

Common symbols in text plan output:

| Symbol | Action | Questions to Ask |
|---|---|---|
| `+` | Create resource | Are the new resource's name, network placement, data, and permissions appropriate? |
| `~` | Update in-place | Do attribute changes affect connectivity, compatibility, or security? |
| `-` | Destroy resource | Do any data, workloads, or services depend on it? |
| `-/+` | Destroy then create | Is there downtime, data loss, or an ID/IP change? |
| `+/-` | Create then destroy, typically due to `create_before_destroy` | Can two objects coexist simultaneously; do names, quotas, and service limits allow it? |

A plan with only a few changed lines can still carry high risk. For example, opening a security group from an internal CIDR to `0.0.0.0/0` is a single-attribute change, yet it can expose a service to the Internet. Conversely, dozens of tag changes may carry low operational impact if those tags are not used as keys for routing, authorization, or billing.

When reading each resource, determine:

- The Terraform address and environment to which the resource belongs.
- Which attributes change and why.
- Whether the provider will update in-place or replace the resource.
- Which resources depend on it.
- Impact on users, data, connectivity, and access permissions.
- Whether it can be rolled back or requires a dedicated migration plan.

## 2. Assessing Resource Names and Identifiers

Names are commonly used to identify resources in cloud consoles, logs, monitoring, DNS, inventory, and operational workflows. When a plan changes a name, distinguish display names from identifiers the platform uses to manage the object.

### 2.1. Distinguishing Terraform Addresses, Resource Names, and Provider Identifiers

Three types of identifiers commonly appear:

| Type | Example | Role |
|---|---|---|
| Terraform address | `aws_instance.app`, `module.network.aws_vpc.main` | Identifies the resource in configuration and state |
| Display name or tag | `Name = "payments-api"` | Helps humans, inventory tools, and monitoring identify it |
| Provider identifier | Instance ID, VPC ID, ARN, bucket name | Identifies the object on the target platform |

Renaming a resource in Terraform code—for example, from `aws_instance.app` to `aws_instance.application`—changes the Terraform address. Without an appropriate address-move instruction, Terraform may treat the old address as removed from configuration and the new address as a resource to create. This can lead to a destroy/create even though the intent was merely renaming in code.

If only a display tag changes, the provider can usually update in-place. However, changing an identifying attribute such as a bucket name or certain service names may not be supported in-place and may force replacement. Exact behavior depends on the resource schema and provider version; rely on the plan to confirm.

### 2.2. Questions When Reviewing Name Changes

- Does the new name follow naming conventions for the project, environment, and region?
- Is the name unique within the scope required by the target service?
- Do monitoring, alerting, backup, inventory, or CMDB systems query by the old name?
- Do DNS records, URLs, certificates, allowlists, or policies reference the old name?
- Is the name used in IAM policies, tag conditions, automation, or billing rules?
- Does the rename cause resource replacement or change an ID/ARN?
- If the name is used by external systems, has the timing for updating those references been determined?

For example, changing a `Name` tag from `orders-api` to `order-service` might only affect display. However, renaming a bucket or an endpoint can affect applications, pipelines, DNS, and access permissions. Do not evaluate these two cases identically just because both are called "renaming."

### 2.3. Changing Resource Addresses in Terraform

When you only want to rename a resource identifier in configuration while continuing to manage the same remote object, you can use a `moved` block to declare the address transition:

```hcl
moved {
  from = aws_instance.app
  to   = aws_instance.application
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

The `moved` block instructs Terraform to move the managed address in state alongside the configuration refactoring. It does not rename or replace the remote object. During plan review, verify that Terraform recognizes this as an address move rather than proposing creating a new resource and destroying the old one.

If the resource is managed inside a module or uses `count`/`for_each`, source and target addresses must include the exact module path, key, or index. Do not manually edit state to mask an unexplained plan.

## 3. Assessing Network Addresses and Connectivity

Network changes can affect many workloads simultaneously. A changed CIDR, route, or security group rule can disconnect services, broaden access scope, or introduce address conflicts.

### 3.1. Inspecting CIDRs and Address Ranges

When a plan modifies a VPC, subnet, or IP range, check:

- Does the new CIDR fall within the network range allocated by the organization?
- Does it overlap with other VPCs, subnets, on-premises networks, VPNs, or peering ranges?
- Does the subnet have enough addresses for workloads, load balancers, endpoints, and growth?
- Does the change affect static IP addresses, allowlists, firewalls, or DNS records?
- Does the provider support changing the CIDR in-place or require recreating the resource?
- Does the system need a transition phase running old and new ranges in parallel?

For example, changing a subnet CIDR from `10.20.1.0/24` to `10.20.2.0/24` may force replacing the subnet depending on the platform and resource type. When a subnet is replaced, dependent VMs, network interfaces, load balancers, or endpoints may need adjustment. Do not view a subnet solely as an isolated resource.

### 3.2. Inspecting Routes and Traffic Paths

When a plan changes a route table, gateway, NAT, VPN, or peering, trace the traffic path:

```mermaid
flowchart LR
    APP["Application instance"] --> SG["Security group"]
    SG --> SUBNET["Subnet"]
    SUBNET --> RT["Route table"]
    RT --> TARGET{"Route target"}
    TARGET --> IGW["Internet gateway"]
    TARGET --> NAT["NAT gateway"]
    TARGET --> VPN["VPN / transit gateway"]
    TARGET --> LOCAL["Local VPC route"]
```

Key review points:

- Does the `0.0.0.0/0` or `::/0` route change target?
- Which subnets are associated with the route table after the change?
- Are private workloads shifted onto a direct Internet path?
- Do NAT gateways, VPNs, transit gateways, or peering connections remain in the right state?
- Are any specific routes removed, breaking connectivity to internal services?
- Are DNS resolvers, private hosted zones, and endpoints affected?
- Does a new route create a path bypassing existing network segmentation?

You cannot conclude a subnet is private solely from its name or tags. Inspect the route table, public IP assignment, gateways, and actual access mechanisms.

### 3.3. Inspecting Security Groups and Firewall Rules

Security groups, network ACLs, and firewall rules determine who can connect to a service. When a plan adds, edits, or removes rules, evaluate source, destination, protocol, and ports.

Illustrative ingress change example:

```hcl
resource "aws_vpc_security_group_ingress_rule" "https_from_office" {
  security_group_id = aws_security_group.app.id
  description       = "HTTPS from approved office network"
  cidr_ipv4         = var.office_cidr
  from_port         = 443
  to_port           = 443
  ip_protocol       = "tcp"
}
```

A change from an internal CIDR to `0.0.0.0/0` widens the access source to all of IPv4. During review, ask:

- Does the new rule restrict the source using an appropriate CIDR or security group?
- Do ports and protocols match service requirements?
- Do egress rules open outbound access too broadly?
- Is an existing rule removed, disrupting legitimate connections?
- Are administrative ports such as SSH or RDP opened to public sources?
- Does the change affect multiple workloads sharing the same security group?

Evaluate rules by their combined effective behavior. A new rule might be harmless if an equivalent rule already exists, or it might bypass network segmentation if it opens a broader source than existing rules.

### 3.4. IP Addresses and DNS May Change After Replacement

Public IPs, private IPs, network interface addresses, and DNS names may be assigned by the provider. When a resource is replaced, those values may change. If applications or systems outside Terraform hardcode those addresses, replacement can cause outages.

Check:

- Is an Elastic IP or static address used that must be preserved?
- Do DNS records automatically update from the new output?
- Do partner allowlists or external firewalls need updating?
- Do clients cache DNS or hold long-lived connections?
- Do dependent services use raw IPs instead of DNS/service discovery?

Do not assume an output named `public_ip` remains unchanged after replacement. If a stable address is required, design with static IPs, DNS, or service discovery appropriate to the provider.

## 4. Assessing Impact on Data and Storage

Data risks commonly arise when a plan deletes or replaces databases, buckets, volumes, file shares, snapshots, or other storage resources. A destroy operation can delete data or render data inaccessible even if backups still exist.

### 4.1. Classifying Resources That Hold Data

| Resource Category | Impact to Consider |
|---|---|
| Database instance/cluster | Data loss, downtime, endpoint changes, replicas, and failover |
| Object storage bucket | Deletion of objects, versions, lifecycles, policies, endpoints, or access permissions |
| Block volume | Volume loss, detachment from servers, filesystem becoming inaccessible |
| File storage | Loss of shares, mount targets, paths, and access permissions |
| Snapshot/backup | Loss of restore points or retention changes |
| KMS key | Encrypted data may become undecryptable if the key is deleted or disabled |

Before approving a destroy or replacement operation, determine whether the resource stores persistent data or only reproducible data. Classify by business role, not merely by resource name.

### 4.2. Identifying the Actual Effect on Data

When reading a plan, distinguish:

- Deleting the managed resource while external data may remain intact.
- Deleting the resource along with all data stored inside it.
- Replacing the resource with a new object without automatically migrating data.
- Detaching a volume from a compute instance while keeping the volume.
- Deleting backups or snapshots, reducing recoverability.
- Changing encryption keys or policies, rendering data inaccessible.

Behavior depends on the provider and resource attributes. For instance, databases may have deletion protection or final snapshot options; buckets may have versioning and object lock; volumes have attributes controlling whether they are deleted with an instance. Check the schema and provider documentation for the exact resource changing.

### 4.3. Verifying Backups and Recovery Plans

Before approving a plan affecting data, confirm:

- Has the latest backup completed, and is it outside the scope of deletion?
- Can the backup be restored within RTO/RPO targets?
- Is the snapshot application-consistent or only block-level?
- Does a database migration require schema conversion or data synchronization?
- Is there a plan to retain the old resource during a transition period?
- Has someone been assigned to verify data after migration?
- Is a maintenance window or user notification needed?

A backup is only valuable if it can be restored. A plan deleting a production database must not be approved just because "backups are enabled"; you need to know which backup will be used, recovery time, and how data will be verified.

### 4.4. Inspecting Encryption and Data Access Permissions

Changes to KMS keys, key policies, bucket policies, database parameters, or secret references can prevent applications from reading data. Evaluate encryption of existing data, decryption capability, workload permissions, and key lifecycle.

A key change might not delete data yet still make the data unusable. Therefore, inspect relationships among keys, principals, policies, roles, and resources using that key.

## 5. Assessing Access Permissions and Privilege Scope

A plan can alter IAM policies, roles, trust policies, permission boundaries, resource policies, security groups, or data access permissions. Check who receives new permissions, for which resources, and under what conditions.

### 5.1. Reading Permissions by Principal, Action, and Resource

An IAM policy generally needs evaluation across three components:

- **Principal:** the identity or service receiving permissions, such as a user, role, or service principal.
- **Action:** operations allowed or denied, such as reading objects, writing logs, creating instances, or decrypting data.
- **Resource:** the resources on which actions can act.

Illustrative policy example:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:GetObject"],
      "Resource": ["arn:aws:s3:::app-reports/*"]
    }
  ]
}
```

When a plan changes a policy, check:

- Are sensitive actions added, such as `Delete`, `Put`, `PassRole`, `AssumeRole`, or administrative permissions?
- Is `Resource` broadened from specific ARNs to wildcard `*`?
- Is `Principal` broadened to more users, roles, or accounts?
- Are `Condition` clauses restricting source, tags, regions, or time removed?
- Does the new policy conflict with permission boundaries or explicit denies?
- Does a trust relationship allow another account or service to assume the role?

Do not judge a policy solely by line count. A single wildcard can grant vast permissions even though the plan only changed one string.

### 5.2. Assessing Role and Service Account Permissions

When a role is attached to a compute instance, function, or workload identity, inspect both role policies and trust policies. A trust policy change can allow a new principal to assume the role; an attached policy change can escalate permissions for principals already permitted to assume it.

Questions to ask:

- Which workloads use this role?
- Is the role shared across multiple services?
- Are the new permissions genuinely needed for the deployed functionality?
- Can permissions be scoped down by resource ARN or condition?
- Are administrative permissions or unintended role-passing permissions granted?
- Does any change revoke secret-reading, log-writing, or KMS access permissions, causing service outages?

Review both granted permissions and revoked permissions. Over-restricting permissions can also break applications, block pipeline deployments, or prevent backup jobs from running.

### 5.3. Assessing Network Permissions and Data Access Permissions

Access control does not live solely in IAM. Security groups, network ACLs, firewall rules, bucket policies, database grants, key policies, and endpoint policies can all govern who reaches a service.

For each change, identify:

- Access source: user, role, account, CIDR, VPC, or service.
- Access target: API, database, bucket, endpoint, or network segment.
- Action: read, write, delete, connect, administer, or decrypt.
- Scope: one resource, a group of resources, or an entire account.
- Conditions: tags, region, network path, encryption context, or session.

Pay special attention to simultaneous IAM and network changes. A role with database read permission but no network path cannot reach it; conversely, opening a network path does not mean the application has proper data permissions.

## 6. Assessing Cascading Impact and Order of Changes

A resource is usually part of a dependency graph. When a resource is replaced or deleted, dependent resources may be updated alongside it, or services may temporarily lose connectivity.

Example:

```mermaid
flowchart TD
    VPC["VPC / CIDR"] --> SUBNET["Subnet"]
    SUBNET --> NIC["Network interface"]
    NIC --> VM["Compute instance"]
    SG["Security group rules"] --> VM
    VM --> APP["Application"]
    DNS["DNS record"] --> APP
    ROLE["IAM role and policy"] --> APP
    KEY["KMS key and policy"] --> DATA["Database / storage"]
    APP --> DATA
```

When a plan changes a foundational node, trace dependent resources and consuming services. For example:

- Changing a subnet can affect network interfaces and compute instances.
- Changing a security group can disconnect workloads.
- Changing a role policy can cause applications to lose access to secrets or storage.
- Changing a KMS key policy can prevent workloads from decrypting data.
- Changing a DNS record can direct clients to the wrong endpoint.
- Changing a database endpoint may require updating secrets, configs, and client connection pools.

Consider the create/destroy order. `create_before_destroy` can create the new resource before deleting the old one, yet it does not guarantee automatic data migration or traffic shifting. Some services prohibit two objects with the same name or have quota limits, so replacement can still fail.

## 7. Reading a Plan and Recording Impact by Category

You can inspect a saved plan with:

```shell
terraform show -no-color tfplan
```

If automated analysis or policy integration is needed, export JSON:

```shell
terraform show -json tfplan
```

A JSON plan can contain sensitive values in plaintext. Process it only in an environment with appropriate access permissions and avoid writing full contents to public logs or artifacts.

A four-category review table helps reviewers avoid missing impacts:

| Category | Details to Record | Example Risks |
|---|---|---|
| Names and identifiers | Terraform address, display name, ID/ARN, DNS, and external links | Renaming triggers replacement or breaks monitoring links |
| Network addresses | CIDR, subnet, route, IP, DNS, firewall, and security group | CIDR overlap, connectivity loss, exposing service to Internet |
| Data | Database, bucket, volume, snapshot, backup, encryption, and retention | Data loss, downtime, inability to restore or decrypt |
| Access permissions | Principal, action, resource, trust, condition, network/data policy | Privilege escalation or revocation of required permissions |

### 7.1. Example of Reviewing a Plan Across Multiple Impact Categories

Suppose a plan proposes:

1. Changing the `Name` tag of a compute instance.
2. Changing the CIDR allowed for HTTPS access from the office network to `0.0.0.0/0`.
3. Replacing a database instance due to modifying an attribute that does not support in-place updates.
4. Adding `s3:DeleteObject` permission to an application role.

This can be recorded as:

| Change | Impact to Assess | Conditions Before Approval |
|---|---|---|
| Change `Name` tag | Monitoring, inventory, cost reports, or automation may query by old tag | Confirm tag-dependent systems and new naming convention |
| Open HTTPS ingress to full Internet | Any IPv4 source can attempt connections to port 443 | Confirm service is designed to be public, has app-layer controls, and is approved |
| Database replacement | Possible downtime, endpoint change, and data impact | Verified backup, migration plan, cutover, and rollback |
| Add object deletion permission | Application can delete data within granted ARN scope | Restrict resource, conditions, and actions to minimum need |

Do not approve an entire plan just because one small change has been verified. Each risk category requires clear ownership and acceptance criteria.

## 8. Classifying Risk Levels and Review Decisions

A simple matrix can categorize impact. Actual severity must reflect the environment, data, and organizational policy.

| Level | Signs | How to Handle |
|---|---|---|
| Low | Tag or metadata changes not used by other systems as identifiers | Standard review; confirm no impact on automation |
| Medium | Configuration changes affecting connectivity or service behavior with clear rollback | Thoroughly review dependencies, testing, and deployment timing |
| High | Replacement, data deletion, CIDR/route changes, critical DNS/IP changes, or expanded access permissions | Require system owner, migration/rollback plan, and additional approval |
| Critical | Risk of unrecoverable data loss, broad admin privilege exposure, breaking core network segmentation, or multi-environment impact | Block approval until risk is mitigated and an approved plan exists |

Do not assign risk solely from `+`, `~`, or `-` symbols. An in-place update can carry critical risk if it opens broad access permissions or alters encryption policies.

## 9. Review Workflow Before Apply

A practical workflow can follow this sequence:

1. **Confirm scope:** correct repository, commit, root module, workspace, backend, and environment.
2. **Read the entire plan:** identify created, updated, replaced, and destroyed resources.
3. **Assess names and identifiers:** check Terraform addresses, display names, IDs, ARNs, DNS, and dependent systems.
4. **Assess networking:** inspect CIDRs, subnets, routes, IPs, DNS, firewalls, and security groups.
5. **Assess data:** identify databases, storage, volumes, backups, snapshots, encryption, and retention.
6. **Assess permissions:** check principals, actions, resources, trust policies, conditions, and network scope.
7. **Assess dependencies:** determine cascading impact, replacement order, downtime, and quotas.
8. **Define mitigations:** backups, migration, tests, rollback, maintenance window, and accountable owners.
9. **Record decision:** approve, reject, or request plan updates; bind the decision to the exact artifact.
10. **Apply exact approved plan:** if configuration, inputs, or state change and invalidate the plan, generate and review a new plan.

This workflow can be integrated into pull requests or CI/CD. Reviewers must examine the exact saved plan artifact for the commit and environment being approved; do not let a fresh plan generated at apply time substitute for the reviewed artifact.

## 10. Common Mistakes When Assessing Impact

| Review Mistake | Why It Is Dangerous | How to Fix |
|---|---|---|
| Looking only at changed resource count | Overlooks a single attribute with major impact | Read every diff and assess across all four risk categories |
| Treating tags and identifying names as identical | May miss replacements or broken external links | Distinguish tags, resource addresses, and provider IDs |
| Checking only whether a new CIDR is syntactically valid | CIDR can still overlap or break routing | Cross-check IPAM, VPCs, VPNs, peering, and on-premises networks |
| Assuming a security group change affects only one machine | Many workloads may share the same security group | Find all resources and services attached to that group |
| Approving deletion simply because backups exist | Backups may be broken, stale, or fail recovery time goals | Verify restore tests, RPO/RTO, and recovery ownership |
| Reading only IAM Actions while ignoring Resource and Condition | Permissions may apply much more broadly than expected | Evaluate principal, action, resource, and condition together |
| Ignoring unknown values in a plan | Final IP, ID, or endpoint may still be undetermined | Identify value sources and how to verify post-apply |
| Approving a plan then letting the pipeline generate another plan | The applied artifact is no longer the reviewed artifact | Bind approval to the exact plan file and apply that file |

## Checklist

- [ ] Confirmed correct commit, environment, workspace, and backend.
- [ ] Read all resource actions in the plan, including create, update, replace, and delete.
- [ ] Distinguished Terraform addresses, display names, and provider identifiers.
- [ ] Identified external systems depending on names, IDs, ARNs, or DNS.
- [ ] Checked CIDRs, subnets, routes, IPs, DNS, and security groups.
- [ ] Assessed potential connectivity loss or expanded network exposure.
- [ ] Identified resources holding data and impact of destroy/replace.
- [ ] Verified backups, restore capability, retention, snapshots, and encryption.
- [ ] Evaluated principals, actions, resources, trust policies, and conditions.
- [ ] Reviewed network permissions and data permissions alongside IAM.
- [ ] Traced the dependency graph and cascading impacts.
- [ ] Identified downtime, migration, rollback, and accountable owners.
- [ ] Confirmed the reviewed plan artifact is the exact artifact to be applied.
- [ ] High risks have mitigation conditions and appropriate approvals.

## References

- [Terraform CLI: plan](https://developer.hashicorp.com/terraform/cli/commands/plan)
- [Terraform CLI: show](https://developer.hashicorp.com/terraform/cli/commands/show)
- [Terraform Language: Resource Lifecycle](https://developer.hashicorp.com/terraform/language/meta-arguments/lifecycle)
- [Terraform Language: References to Values](https://developer.hashicorp.com/terraform/language/expressions/references)
- [Terraform Language: Moved Blocks](https://developer.hashicorp.com/terraform/language/moved)
- [AWS Provider: Security Group](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/security_group)
