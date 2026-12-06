# Sources of Drift from Manual Operations, Self-Managed Services, and Other Tools

Infrastructure as Code (IaC) describes the desired infrastructure state and helps bring actual resources to that state. In an operational environment, the actual state can change from many sources: an administrator edits directly in the cloud console, a service self-adjusts resources based on load, or another tool such as Ansible, a Kubernetes controller, or a deployment pipeline performs updates.

These changes can create *configuration drift*: the actual state differs from the state described in IaC code or tracked by the IaC tool. However, not every runtime change is drift that needs to be fixed. An autoscaler increasing replica counts by design, a managed service replacing a failed node, or a controller adjusting workload state can be intended behavior. What matters is identifying which source owns each attribute, which changes are permitted, and how to synchronize that decision into the management model.

## 1. Distinguishing Desired Configuration, State, and Actual State

To investigate drift, it is first necessary to distinguish three layers:

- **Declarative configuration:** the IaC code expressing the state the team wants to maintain, such as CIDRs, firewall rules, machine types, minimum counts, and IAM permissions.
- **State:** the data the IaC tool uses to map resource addresses in code to managed resources and store attributes needed for subsequent runs.
- **Actual state:** the resource attributes existing on the cloud platform or target system at the time of observation.

Drift can occur when the actual state changes without the declarative configuration being updated. State may not reflect that change until the tool refreshes or queries the provider. Therefore, comparing an old state file against source code will not necessarily detect every recent change.

For example, the code declares a security group allowing only HTTPS from a load balancer. An operator opens an additional SSH port from the public network to troubleshoot an incident. The actual state now differs from the code; the next plan may propose deleting the manually added rule. Without understanding the reason for the change, applying it could break an access path currently in use or overlook a vulnerability that needs addressing.

## 2. Sources of Drift from Manual Operations

Manual operations typically occur when an operator needs to act quickly, investigate an incident, or change an attribute through an administrative interface. These changes do not necessarily go through the repository, pull request, plan, and approval workflow of IaC.

Common examples include:

- Editing security groups, firewall rules, route tables, or network ACLs directly in the cloud console.
- Changing instance types, machine counts, disk sizes, or server metadata.
- Modifying IAM policies, role trust relationships, or bucket access permissions to resolve an error.
- Changing database parameters, backup retention, maintenance windows, or deletion protection.
- Adding DNS records, changing load balancer targets, or swapping TLS certificates.
- Editing configuration files, installing packages, or restarting services directly on a server.
- Deleting or changing resource tags, causing automation, billing, or policies to stop identifying them properly.

### Why Do Manual Operations Create Drift?

Manual changes usually affect only the current state. If IaC code is not updated, subsequent plan/apply runs still rely on the old configuration. An emergency change may be needed for a few minutes but persist for weeks because there is no step to record and synchronize it.

| Situation | Change Outside IaC | Future Risk |
|---|---|---|
| Restoring access | Opening a port or adding a source CIDR | Temporary rule becomes a permanent access path |
| Increasing capacity | Changing machine type or increasing instance count | Costs rise; IaC may revert to the old configuration |
| Fixing IAM | Adding broad permissions to make an app work | Permissions exceed the least privilege principle |
| Handling a database | Disabling deletion protection or changing retention | Data becomes hard to recover in an incident |
| OS hotfix | Modifying packages or config files directly | Other servers lack the same change; server replacement loses the hotfix |

Emergency manual changes should be treated as time-bound exceptions. The person performing them must record the reason, scope, expiration time, and the person responsible for either porting the change into code or rolling it back.

## 3. Sources of Drift from Self-Managed Services

Many cloud services and runtime platforms self-adjust part of their state to maintain availability, performance, or scalability. These controllers can modify attributes of resources that IaC created.

Examples:

- **Autoscaling:** increasing or decreasing instance/replica counts based on load, schedule, or metrics.
- **Managed databases:** failing over the primary, replacing failed nodes, applying patches per maintenance policy, or adjusting endpoints after failover.
- **Kubernetes controllers:** Deployment controllers creating replicas, HPA adjusting pod counts, and operators updating dependent objects.
- **Load balancers:** updating target health status, node addresses, or backend members according to autoscaling.
- **Storage services:** replicating data automatically, replacing physical nodes, or adjusting underlying partitions.
- **Certificate managers:** renewing certificates and updating the certificate version attached to a listener.
- **Cloud policy/remediation services:** automatically tagging resources, enabling encryption, blocking public access, or fixing non-compliant configurations.

These changes may be intended behavior. If IaC pins an attribute that a controller needs to adjust automatically, the two sides will continuously overwrite each other.

### Example: Autoscaling and Desired Capacity

Suppose Terraform creates an Auto Scaling Group with `desired_capacity = 2`. When load increases, the autoscaler scales up to 5 instances. If Terraform continues to treat the value 2 as the desired state, the next plan may propose scaling down to 2 instances. If applied while load is still high, that change could degrade service capacity.

In this design, you need to decide which tool owns each attribute:

- IaC manages `min_size`, `max_size`, the launch template, and autoscaling policies.
- The autoscaler manages `desired_capacity` or the runtime replica count.
- Monitoring processes check whether actual counts stay within limits and policies.

Terraform can ignore changes to a specific attribute using `lifecycle.ignore_changes` when that attribute is actively managed by another system. It must be used very selectively; ignoring too broadly can hide unauthorized changes or cause the declarative configuration to no longer reflect operational intent.

```hcl
resource "aws_autoscaling_group" "app" {
  name                = "orders-app"
  min_size            = 2
  max_size            = 10
  desired_capacity    = 2
  vpc_zone_identifier = var.private_subnet_ids

  lifecycle {
    # External autoscaler is responsible for changing desired_capacity.
    ignore_changes = [desired_capacity]
  }
}
```

This is an illustrative example. When using `ignore_changes`, ensure the autoscaler truly owns that attribute and has appropriate bounds. IaC should still manage the necessary limits, policies, and foundational configuration.

## 4. Sources of Drift from Other Tools and Pipelines

A system may use multiple tools simultaneously. If ownership boundaries are unclear, one tool may modify resources managed by another tool.

Common cases include:

- Terraform creates a virtual machine and Ansible configures the OS, but cloud-init or a startup script also overwrites the same configuration file.
- Terraform manages a Kubernetes Deployment, while Argo CD or Flux also syncs the manifest for that exact Deployment.
- A cloud CLI pipeline updates a security group outside Terraform.
- A script calls an API to create DNS records while Terraform also declares those records.
- Configuration management modifies a package version, while an image pipeline builds a new image with a different version.
- A policy remediation tool modifies a resource for compliance, while IaC continues declaring the old configuration.
- A team uses the console or a separate tool to modify a resource while the platform team is preparing to apply.

| Tool / Source | Possible Scope of Change | How to Define Responsibility |
|---|---|---|
| Terraform / OpenTofu | Cloud resources and provider-supported attributes | One state/root module acts as owner for each resource group |
| Ansible / Chef / Puppet | Packages, users, files, services on machines | Manage only configuration inside handed-off machines |
| Packer / image pipeline | OS images and base software | Release immutable images; IaC references image ID/version |
| Kubernetes / GitOps | Deployments, Services, ConfigMaps, and workloads | GitOps manages workloads; IaC manages the cluster and assigned foundation |
| Cloud CLI / script | Any resource the API allows modifying | Restrict permissions, record audits, and do not use alongside the primary owner |
| Policy remediation | Attributes auto-remediated for compliance | Clarify whether policy is owner or alert-only; sync changes into code |

Each resource or attribute should have a single primary write owner. Other tools can read, inspect, or propose changes. If ownership must be transferred, follow a handoff process for state, inventory, permissions, and deployment schedules to avoid two systems managing the same target over a long period.

## 5. Distinguishing Real Drift from Permitted Runtime Changes

Not every difference in an API response should be treated as an error. Some attributes change continuously or are managed by the service on behalf of the user.

Examples of potentially acceptable differences:

- Replica counts changing via HPA within declared limits.
- Instance counts changing per autoscaling policy.
- Target health status changing across the server lifecycle.
- Managed database failing over to another node while maintaining the service endpoint.
- Metadata or computed fields returned by the provider after resource creation.
- A service renewing certificates automatically according to a configured workflow.

Examples of drift needing investigation:

- A firewall opens an additional port from the Internet without an approved request.
- An IAM role is granted administrative permissions broader than policy allows.
- A database has encryption disabled or backup retention reduced.
- A production resource has its region, subnet, or endpoint changed unexpectedly.
- A server configuration file is edited manually, making nodes in the same group inconsistent.
- Another tool modifies an attribute owned by IaC without agreement.

To classify, ask:

1. Which attribute changed and who performed the change?
2. Is the change within designed automated behavior?
3. Is that attribute owned by IaC or another controller?
4. Is the new value within approved bounds and policies?
5. Can source code, state, audit logs, and telemetry prove the origin?

A permitted difference should be documented as an explicit contract, for example: "HPA manages replicas within 3–12; GitOps manages min/max and metric configuration." Do not rely on verbal assumptions like "it is normal for the service to change that."

## 6. Detecting Drift with Plans and Observation Tools

With Terraform, `terraform plan` typically refreshes resource information from the provider before calculating the plan, unless refresh behavior is disabled or restricted. If differences are found between configuration, state, and the state returned by the provider, the plan may propose updates to return resources to configuration or record current changes.

Commonly used commands:

```bash
# Generate a plan and observe detected changes
terraform plan

# View only the changes needed to update state to actual state
terraform plan -refresh-only

# After review, update state to reflect actual state
terraform apply -refresh-only
```

`-refresh-only` updates state and outputs to reflect current reality without instructing Terraform to modify resources to match configuration. It does not update declarative code. If an external change is intentional and needs to be kept, the team must still update code or adjust the corresponding management boundary. If the change is unauthorized, a normal plan can propose reverting the resource to the declared configuration.

Do not run `apply` or `apply -refresh-only` just to clear a diff before understanding the root cause. First, read the plan, identify affected resources/attributes, and compare against audit logs or change requests.

### Limitations of Drift Detection

Drift detection depends on which attributes the provider can read, how the provider represents values, and when the query runs. Some computed fields, runtime fields, or changes not yet reflected by the API may not appear as expected. A plan with no diff does not prove the entire system has no out-of-band changes.

Therefore, it is best to combine:

- Scheduled Terraform plans or drift detection.
- Cloud audit logs to see who called the API and when the change occurred.
- Config inventory or asset inventory to compare resources.
- Monitoring and policy scanners to detect risky configurations.
- In-host configuration checks using configuration management tools.
- Kubernetes audit logs and controller status for workloads.

## 7. Tracing the Origin of a Change

When drift is detected, the first goal is to determine where the change came from. Do not rush to apply to "clean it up," because doing so can erase evidence or disrupt service.

An investigation workflow can follow these steps:

1. **Identify the resource and attribute:** record the resource address, ID, environment, state, and differing attribute.
2. **Determine the change time:** compare when the provider detected the difference against the latest plan/apply timestamp.
3. **Read audit logs:** look up the API call, identity, source IP, user agent, or pipeline run that made the change.
4. **Cross-check code history:** inspect commits, pull requests, saved plans, and releases around that time.
5. **Check other controllers:** see whether an autoscaler, operator, GitOps, Ansible, script, or remediation policy has permission to update the attribute.
6. **Identify the owner:** locate the team responsible for the resource/attribute and confirm whether the change was approved.
7. **Record the conclusion:** whether the change is accepted, needs rollback, requires a code update, or needs ownership boundary adjustment.

Evidence should be linked by resource ID, timestamp, principal, commit SHA, pipeline run ID, and change ticket. Avoid storing secrets or full state files in investigation tickets; only reference artifacts stored in protected locations.

## 8. Handling Drift by Root Cause

After understanding the origin, choose the appropriate response:

| Root Cause | Decision | Action |
|---|---|---|
| Valid manual change to be kept | Sync code with approved state | Update IaC, open a pull request, generate plan, and review |
| Unauthorized manual change | Restore resource to desired configuration | Generate a normal plan, assess impact, then apply under control |
| Temporary emergency change | Keep within exception period | Record ticket, owner, rollback deadline, and code update plan |
| Autoscaler / controller manages attribute | Accept changes within bounds | Hand over attribute ownership to the controller and configure limits in IaC |
| Two tools writing the same attribute | Fix management boundaries | Choose one owner, hand over, and remove the duplicate write path |
| Provider fails to reflect true state | Investigate provider limit or bug | Check version, API, issues, and add verification outside Terraform |
| Resource not yet managed by IaC | Decide to import or manage externally | Import via workflow or intentionally exclude from scope |

### When an Out-of-Band Change Is Valid

If an operator increases disk size during an incident and the team decides to keep it, IaC code must be updated to describe the new capacity. Then generate a plan to confirm there is no unintended replacement or capacity reduction. Some changes may be irreversible or cannot be shrunk directly; verify resource/provider behavior before applying.

### When a Change Is Unauthorized

If a security group has an unauthorized port opened, evaluate the traffic source and impact before reverting. The plan may propose deleting the rule; reviewers must confirm that this change does not break legitimate access paths and that another controller will not recreate the rule.

## 9. Using `ignore_changes` Selectively

Terraform's `lifecycle.ignore_changes` allows ignoring changes to certain attributes when planning updates. This mechanism is useful when another system is assigned to manage that attribute, but it can obscure drift.

Appropriate example: an autoscaler adjusts desired capacity, while Terraform manages min/max and the launch template configuration. Inappropriate example: adding `ignore_changes = all` simply because plans keep showing diffs from a team manually editing resources.

Before using it, determine:

- Which specific attribute is managed by another tool?
- What is the name of the tool or controller owning that attribute?
- What values are safe bounds and continue to be managed by IaC?
- Which system will alert if values exceed bounds?
- Who is accountable if the controller modifies the attribute incorrectly?
- When transferring ownership, what is the process for removing `ignore_changes` and syncing state/code?

`ignore_changes` is not a way to fix drift. It only alters how Terraform plans changes for the specified attributes. Other critical attributes still need to be monitored and protected by policies or observation tools.

## 10. Preventing Recurring Drift through Process and Ownership

Detecting drift is only part of the work; you need to reduce the likelihood of drift recurring.

- **Standardize the change path:** routine changes go through Git, pull requests, plans, reviews, and applies.
- **Manage manual access:** restrict console/CLI permissions; use break-glass access for emergencies with full audit logging.
- **Maintain an exception process:** every emergency change has an owner, expiration, and sync or rollback step.
- **Define controller boundaries:** clearly document which resources/attributes are owned by IaC, autoscalers, GitOps, configuration management, and policy remediation.
- **Use separate identities:** pipelines and workloads have least privilege; avoid shared credentials that can modify any resource.
- **Monitor continuously:** run scheduled plan/drift detection and alert on sensitive changes.
- **Check policies:** detect public access, overly broad permissions, disabled encryption, or reduced retention.
- **Review boundary changes:** when introducing new tools, update the ownership matrix and handoff workflow.

A simple ownership matrix can be stored alongside operational documentation:

| Resource / Attribute | Primary Write Owner | Read-Only / Inspection Tools | Change Rule |
|---|---|---|---|
| VPC, subnet, route | Terraform | Policy scanner, monitoring | Via pull request and plan |
| Security group | Terraform | Cloud audit, security scanner | Emergency exceptions must have a ticket and expire |
| ASG min/max and launch template | Terraform | Autoscaling metrics | Changed through IaC |
| ASG desired capacity | Autoscaler | Terraform plan/drift monitor | Controller may change within limits |
| OS packages and config files | Ansible or image pipeline (pick one owner) | Compliance scanner | Via configuration repo or image release |
| Kubernetes replicas | HPA/controller by design | GitOps/monitoring | HPA owns runtime count; Git manages policies and limits |
| IAM role/policy | Terraform or IAM platform owner | Access analyzer, audit log | Security review and controlled apply |

The matrix must reflect actual architecture. Do not copy this example without confirming which tools actually write those attributes.

## 11. Example Workflow for Handling a Manual Change

Suppose an operator adds an SSH rule from a new CIDR to troubleshoot a server incident. The next day, Terraform plan reports it will delete that rule.

Appropriate workflow:

1. Identify the new rule, source CIDR, timestamp, and related security group.
2. Check audit logs to see who created the rule and via which console, CLI, or pipeline.
3. Check the change ticket or incident to confirm purpose and expiration.
4. Determine whether the rule is still needed; if so, replace it with an approved access path such as a VPN or bastion with restricted sources.
5. If keeping the change, update IaC code via a pull request; if not, let the plan delete the rule after verifying the alternative access path.
6. Review the plan, especially any other rules modified in the same security group.
7. Apply after approval and test both allowed and blocked connections.
8. Close the exception and store evidence, including the approver and verification results.

Do not add `ignore_changes` for the entire security group just to stop Terraform from reporting diffs. Doing so can hide dangerous rules added later.

## 12. Checklist When Drift Is Detected

- [ ] Identified the resource, attribute, environment, and impact level.
- [ ] Distinguished declarative configuration, state, and actual state.
- [ ] Checked plan and provider refresh before deciding to apply.
- [ ] Traced the change source via audit logs, pipelines, and controllers.
- [ ] Determined whether the change is authorized, a temporary exception, or unauthorized.
- [ ] Confirmed the owner of the changed resource and attribute.
- [ ] Decided to update code, roll back, import, or transfer ownership.
- [ ] Evaluated the impact of replace/delete and effects on data/services.
- [ ] `ignore_changes` is applied only to attributes with an identified external owner.
- [ ] Verified other controllers do not keep overwriting after remediation.
- [ ] Recorded evidence and measures to prevent recurring drift.

Drift can come from operators, self-managed services, or another tool. Handling it properly begins with identifying the source and ownership of the changed attribute. When every piece of state has a clear owner, exceptional changes are documented, and runtime controllers are bounded within their designed scope, IaC can maintain consistent configuration without fighting the automated mechanisms needed for operations.