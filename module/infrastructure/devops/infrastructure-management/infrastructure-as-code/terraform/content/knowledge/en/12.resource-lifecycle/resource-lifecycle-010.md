# Designing a Dedicated Approval Workflow for Destructive Changes

**Chapter: Resource Lifecycle**

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, learners practice managing infrastructure with Terraform and HCL—from providers, resources, and modules to `plan`/`apply` workflows and dependency graphs. A configuration change might simply update a tag, or it might delete a database, replace a load balancer, shrink a cluster, or destroy a volume holding data. Destructive changes must be identified, assessed, and approved through a dedicated workflow before applying.

Terraform generates an execution plan to describe intended operations. The plan is the technical foundation for review, yet a safe process also requires risk classification, designated approvers, artifact protection, recovery readiness checks, and ensuring the `apply` command executes the exact approved plan. This lesson explains how to design those control gates for individual workflows and CI/CD pipelines.

## 1. What Is a Destructive Change?

A destructive change is any change that can delete an existing object, replace an object with a new one, or cause loss of data, accessibility, or active services.

In Terraform, common scenarios include:

- Removing a resource from configuration while it still exists in state.
- Decreasing **count** or removing a key from **for_each**, leaving one or more instances out of the desired configuration.
- Changing an attribute where the provider requires replacing the resource rather than updating it in-place.
- Running **terraform destroy** or **terraform plan -destroy**.
- Using the **-replace** option to force Terraform to replace a resource.
- Changing module or resource addresses so Terraform misinterprets the old object as needing deletion and the new object as needing creation.
- Modifying storage, database, network, or IAM configurations in ways that risk data loss, service disruption, or access lockouts.

Not every replacement causes data loss, yet replacement can create downtime windows, alter endpoints, change IP addresses, or delete the old object after creating the new one. Therefore, assess actual impact by resource type and provider behavior.

## 2. Identifying Operations in a Terraform Plan

A plan displays the actions Terraform intends to execute on each resource. Common symbols:

| Symbol | Meaning | Attention Level |
|---|---|---|
| **+** | Create new resource | Generally lower, though it may incur cost or open access |
| **~** | Update in-place | Inspect attributes and operational impact |
| **-** | Delete resource | Destructive |
| **-/+** | Delete old resource, then create replacement | May cause disruption or data loss |
| **+/-** | Create replacement resource first, then delete old one | Still a replacement; verify coexistence support |

For example, a plan may show:

~~~text
# aws_db_instance.application must be replaced
-/+ resource "aws_db_instance" "application" {
      identifier = "application-db"
      ...
    }
~~~

The **-/+** symbol shows Terraform intends to destroy the existing object and create a replacement. If the resource holds data, review snapshots, backups, retention policies, recovery time, and data migration options before approving.

Do not read only the final summary counts. Inspect every resource with a delete or replacement action, which attribute triggered replacement, which dependent resources also change, and whether any sensitive attributes are masked.

## 3. Common Causes of Deletion or Replacement

### 3.1. Removal from Configuration or Count Changes

If a resource block is removed from configuration while the object remains in state, Terraform typically plans to delete that object. Similarly, lowering `count` or removing a `for_each` key drops the corresponding instance from desired configuration.

Example:

~~~hcl
variable "worker_count" {
  type    = number
  default = 2
}

resource "aws_instance" "worker" {
  count         = var.worker_count
  ami           = var.ami_id
  instance_type = "t3.small"
}
~~~

When `worker_count` drops from 2 to 1, Terraform removes the instance whose index falls outside `count`. Reviewers must identify which specific instance is being deleted and whether active workloads run on it.

With `for_each`, removing a map key also deletes the corresponding instance. Review resource addresses by key rather than looking solely at total counts.

### 3.2. Attribute Changes Requiring Replacement

Some provider attributes cannot be modified in-place. When their value changes, the provider marks the resource for replacement. Rules depend on the resource type and provider version.

For example, changing an identifier field or network attribute may require creating a new object. Do not guess solely from attribute names; check replacement markers in the plan and provider schema documentation.

### 3.3. Changing Resource or Module Addresses

Moving a resource to another module, renaming its local name, or changing a `for_each` key alters the state address. If Terraform does not recognize it as the same object, the plan may propose deleting the old address and creating the new address.

When only the address changes and the underlying object should remain intact, consider using a **moved block** or appropriate state commands under a controlled workflow. Always review the plan to verify Terraform recognizes the move properly.

### 3.4. Proactive Replacement Requests

The **-replace=ADDRESS** option asks Terraform to replace a resource even when no attribute forces replacement:

~~~bash
terraform plan -replace="aws_instance.application"
~~~

This is an intentional operation and must be reviewed as a destructive change. Document the rationale, goal, downtime impact, and how the new instance will be verified before the old one is removed.

## 4. Setting Up the prevent_destroy Guardrail

The **prevent_destroy** lifecycle meta-argument blocks destroy operations as long as the resource block still declares this lifecycle rule:

~~~hcl
resource "aws_db_instance" "production" {
  identifier        = "production-db"
  engine            = "postgres"
  instance_class    = "db.t3.large"
  allocated_storage = 100

  lifecycle {
    prevent_destroy = true
  }
}
~~~

If a plan needs to delete or replace this resource, Terraform returns an error rather than performing the destructive action. This is a useful guardrail for critical resources such as databases or storage.

However, **prevent_destroy** has limitations:

- It is only effective while the resource block remains in configuration with that lifecycle rule.
- If the entire resource block is removed from configuration, the lifecycle rule is no longer present to block deletion.
- It does not replace backups, service-level deletion protection, IAM permissions, or approval workflows.
- It does not prevent deletions performed directly outside Terraform.

Use `prevent_destroy` as a configuration-level safeguard. For production databases, combine it with provider deletion protection, IAM policies restricting delete permissions, and independent approval workflows.

Do not enable `prevent_destroy` indiscriminately on every resource. When controlled replacement is required, operators must understand how to remove the guardrail, plan the change, and meet approval conditions before editing the lifecycle rule.

## 5. Other Lifecycle Rules Are Not Approval Mechanisms

Several lifecycle meta-arguments alter how Terraform handles changes, but they do not replace an approval gate:

| Meta-argument | Effect | Limitations |
|---|---|---|
| **prevent_destroy** | Blocks destroy while the resource block retains this rule | Loses effect if the block is removed from configuration |
| **create_before_destroy** | Creates the new object before deleting the old one during replacement | Requires coexistence support and quotas; still a destructive change |
| **ignore_changes** | Ignores specified attribute changes during planning | Does not protect the resource from destroy or replacement from other causes |
| **replace_triggered_by** | Requests replacement when a referenced object changes | Can trigger additional replacements needing review |

Example of `create_before_destroy`:

~~~hcl
resource "aws_launch_template" "application" {
  name_prefix   = "application-"
  image_id      = var.ami_id
  instance_type = "t3.small"

  lifecycle {
    create_before_destroy = true
  }
}
~~~

Creating first can reduce downtime, yet it does not mean the change is safe for auto-approval. Verify quotas, resource names, connectivity, health checks, and traffic shifting.

## 6. Classifying Risk Levels Before Approval

Do not require the same approval level for every change. Build a risk matrix based on action type, environment, data sensitivity, and blast radius.

| Level | Example | Recommended Controls |
|---|---|---|
| Low | Deleting stateless test resources in a sandbox workspace | Review by environment owner |
| Medium | Replacing stateless instances recoverable from an image | Plan review and health check verification |
| High | Changing networking, IAM, load balancers, or shared storage | Independent reviewer, dependency check, and scheduled deployment window |
| Critical | Deleting production databases, data volumes, or multi-system changes | Multi-party approval, verified backup/restore, maintenance window, and rollback plan |

Classification criteria should include:

- Environment: development, staging, or production.
- Action: delete, replacement, in-place update, or permission change.
- Data type: ephemeral/recreatable data vs. critical business data.
- Scope: single instance, module, region, or multi-account.
- Impact: downtime, data loss, connectivity disruption, or security impact.
- Recoverability: available backups, RTO/RPO, and designated recovery owner.

Risk thresholds and approval tiers should be clearly defined by the organization, codified as policy, and enforced consistently in CI/CD.

## 7. Dedicated Approval Workflow for Destructive Changes

A practical workflow can be structured into the following gates:

1. **Author change:** the contributor updates configuration and documents purpose, scope, and rationale.
2. **Generate plan:** run plan with the exact target workspace, backend, provider versions, and environment variables.
3. **Analyze destructive actions:** identify every resource with delete or replacement actions, including indirect changes in dependent modules.
4. **Assess risk:** evaluate data, downtime, quotas, dependencies, and recoverability.
5. **Automated checks:** run policies to block or require review when actions exceed thresholds.
6. **Independent approval:** an authorized reviewer inspects the plan, backup evidence, and operational runbook.
7. **Apply exact plan:** execute the exact approved saved plan, in the right environment and within its validity window.
8. **Post-apply verification:** verify resource state, health checks, connectivity, data integrity, and logs.
9. **Retain audit evidence:** store the commit, plan artifact, policy output, approver identity, and apply results per audit policy.

~~~mermaid
flowchart TD
    A[Commit configuration] --> B[Saved Terraform plan]
    B --> C{Any delete or replacement?}
    C -->|No| D[Standard review]
    C -->|Yes| E[Classify risk and verify backups]
    E --> F{Policy and approver pass?}
    F -->|No| G[Block or request changes]
    F -->|Yes| H[Apply exact saved plan]
    D --> H
    H --> I[Post-deploy checks and store audit]
~~~

If the plan changes after review, the workflow must return to plan generation and approval. Never reuse an old approval for a different plan.

## 8. Generating and Protecting a Saved Plan

To review a specific change and apply that exact change, save the plan to a file:

~~~bash
terraform init
terraform plan -out="production.tfplan"
terraform show "production.tfplan"
~~~

**terraform plan -out** produces a saved plan holding Terraform's computed plan. **terraform show** renders its contents for reviewers to inspect. Once approved, apply that exact file:

~~~bash
terraform apply "production.tfplan"
~~~

Applying a saved plan executes the stored plan without prompting for interactive confirmation. Therefore, the approval gate must occur prior to the apply command. Do not let an apply job run automatically right after plan if policy requires authorized review of destructive actions.

Saved plans can contain sensitive data, even when CLI output masks sensitive values. Protect the artifact like state:

- Store in a private artifact store with least-privilege access.
- Bind the plan to the commit, workspace, backend, and variable set used to generate it.
- Enforce retention limits and expire artifacts per policy.
- Never commit plans to repositories or send them over public channels.
- Do not print full JSON plan contents to broadly readable logs.

If state changes after creating the plan, Terraform may refuse apply because the saved plan is stale. In that case, create a new plan, re-review, and re-approve; do not attempt to bypass staleness validation.

## 9. Inspecting Plans with Automated Tools

Terraform can export plans to JSON for CI/CD tools or policy engines to analyze:

~~~bash
terraform show -json "production.tfplan" > "production-plan.json"
~~~

In a JSON plan, each resource change has a **change.actions** field describing planned operations. Possible values include **create**, **read**, **update**, and **delete**; replacement is typically represented by a sequence containing both **delete** and **create**.

Illustrative structure:

~~~json
{
  "address": "aws_db_instance.application",
  "change": {
    "actions": ["delete", "create"]
  }
}
~~~

A policy can detect resources with delete or replacement actions and apply rules based on environment, resource type, or tags. Parse the JSON structure according to the Terraform version schema in use; do not simply grep for the string `delete` across the file, as that lacks context and misclassifies changes.

JSON plans may contain sensitive values. When used in pipelines, process them in least-privilege jobs, avoid dumping raw JSON to logs, and store only sanitized evaluation summaries.

## 10. Building Policy Gates for Destructive Actions

A policy gate is an automated control layer evaluating plans before permitting apply. It can be implemented with:

- **Sentinel** in HCP Terraform/Terraform Enterprise to enforce policies per workspace and run workflow.
- **Open Policy Agent (OPA)** or compatible tools to evaluate JSON plans in CI/CD pipelines.
- Native CI/CD rules to classify destructive actions and require manual approval.

Example policies to enforce:

1. Forbid deleting production databases without data owner approval.
2. Forbid destroying storage tagged **DataClass=critical** unless backups are verified.
3. Require two independent approvers for changes impacting multiple regions.
4. Block replacing resources with deletion protection without an approved change request.
5. Require a maintenance window when expected downtime exists.
6. Block apply if the plan artifact does not match the reviewed commit or workspace.

Policy gates should provide clear pass/fail outcomes and actionable violation messages. If a policy blocks execution without naming the offending resource and violated condition, authors cannot fix configuration cleanly.

## 11. Designing Manual Approval in CI/CD

A pipeline can be split into stages/jobs:

| Job | Responsibility | Run Condition |
|---|---|---|
| Validate | Format, validate, and check inputs | On commit or pull request |
| Plan | Create saved plan and summarize changes | After Validate passes |
| Policy | Inspect delete/replacement actions and enforce rules | Plan artifact exists |
| Approval | Require reviewer sign-off on destructive actions | Policy permits proceeding |
| Apply | Apply the exact approved saved plan | Valid approval granted |
| Verify | Check health, resource status, and deployment outcome | Apply succeeded |

Separate permissions for creating plans from permissions for applying to production. The change author should not necessarily be the final approver. Approval gates can leverage protected environments, required reviewers, or native CI/CD approval features.

Do not treat running **terraform apply -auto-approve** as an approval mechanism. That flag simply skips Terraform's interactive prompt. In automated pipelines, the approval gate must run independently before the apply job, and the apply job must only accept an approved plan artifact.

## 12. What Reviewers Must Check

Reviewers must examine both technical impact and operational readiness:

**Change scope**

- Which resources are being deleted or replaced?
- Are any resources indirectly affected via dependencies or modules?
- Are there unexpected changes to account, region, workspace, or backend?

**Data and services**

- Do the resources contain critical data?
- Did the latest backup/snapshot succeed, and is it restorable?
- Is there downtime, or do endpoints, IPs, or DNS change?
- Do dependent services need configuration updates or traffic shifting?

**Recoverability**

- Is there a rollback or forward-fix plan?
- Who is accountable for executing recovery?
- Do RTO/RPO meet business requirements?
- Is there a scheduled maintenance window and stakeholder notice?

**Plan integrity**

- Which commit generated the plan?
- Are the workspace, backend, and environment variables correct?
- Is the artifact still valid and unaltered?
- Did any changes occur after the plan was approved?

## 13. Backups and Recovery Planning

Approving destructive changes requires evidence that data or services can be restored if needed. Seeing that a snapshot exists is not enough to prove a backup is usable.

Before deleting or replacing resources holding data, verify:

- A backup or snapshot was taken right before the change.
- The backup belongs to the right account, region, database, or volume.
- Retention policies keep the backup long enough.
- Access to backups is protected independently from the resource being deleted.
- The restore procedure has been tested with an assigned owner.
- Recovery time fits RTO and recovery point fits RPO.

For stateful services, you may need a data migration plan, final synchronization, integrity checks, and traffic cutover. **create_before_destroy** only sequences creation and deletion; it does not copy data or guarantee applications transition safely to the new object.

## 14. Additional Safeguards and Their Limits

No single lifecycle rule replaces an approval workflow:

| Mechanism | Role | Key Consideration |
|---|---|---|
| **prevent_destroy** | Blocks destroy from Terraform config while the rule remains present | Not absolute protection if the resource block is deleted |
| Service deletion protection | Blocks certain deletions at the service layer | Must know how to toggle it and who holds permission |
| IAM/RBAC | Restricts who can delete or modify resources | Must apply across console, API, and pipelines |
| State locking | Prevents concurrent state writes when supported by backend | Does not replace approvals or API limits |
| Backups and snapshots | Supports data recovery | Restore capability must be tested |
| Manual approval and policy | Controls who and what conditions permit apply | Must bind to the exact saved plan |

**ignore_changes** is not a way to protect resources from deletion. It only ignores changes on specified attributes during planning. Similarly, **terraform state rm** does not delete objects on the platform; it removes the address from state so Terraform stops managing it. Neither is a substitute for destroy approval.

Some providers offer attributes like **force_destroy** or custom deletion protection settings. These behaviors are defined by the provider/service schema; consult official docs and plans before modifying them.

## 15. Handling Plan Changes After Approval

An approved plan applies only to the exact contents generated at planning time. If any of the following occur, generate a new plan and re-approve:

- A new commit alters HCL or module sources.
- Input variables, workspace, or provider configuration change.
- State is updated by another apply run.
- The plan artifact is replaced, expired, or no longer linked to the original commit.
- Policies or risk thresholds change.
- Out-of-band cloud changes affect the outcome.

Never run a new plan and apply the new result under an old approval. The new plan may include additional deletions, replacements, or permission changes that reviewers never saw.

If a saved plan becomes stale, generate a fresh plan and repeat policy/review/approval gates. Never bypass stale-plan errors to force a deployment through.

## 16. Emergency Procedures

Sometimes destructive changes are urgent—to mitigate an incident, revoke exposed credentials, or contain a security breach. Emergency workflows should be designed ahead of time:

1. Define who is authorized to declare an emergency change.
2. Record the incident, affected resources, and why normal approval lead time cannot wait.
3. Require at least one independent reviewer if circumstances permit.
4. Generate and review a plan to the extent feasible; avoid out-of-scope edits.
5. Apply using pre-defined emergency privileges.
6. Verify post-change state and restore service.
7. Complete records, audit logs, and a post-incident review.

The emergency path must never become a routine shortcut to skip approvals. Every exception requires an accountable owner, documented justification, and a clear time bound.

## 17. Common Mistakes When Approving Destructive Changes

| Mistake | Risk | Remediation |
|---|---|---|
| Reviewing only changed resource counts | Missing a deleted database or critical resource | Inspect every delete/replacement action and resource address |
| Assuming replacement is always safe | Potential data loss or downtime | Check provider behavior, backups, and coexistence support |
| Relying solely on **prevent_destroy** | Deleting the resource block nullifies the rule | Combine IAM, deletion protection, and approval gates |
| Approving one plan then generating another to apply | Applied actions no longer match approved actions | Apply the exact saved plan or re-approve the new plan |
| Storing plan artifacts publicly | Potential exposure of sensitive data | Restrict artifact permissions and retention |
| Using **-auto-approve** without an external gate | Skips interactive confirmation | Enforce independent manual approval/policy gates |
| Allowing the same person to author and approve production changes | Lack of independent oversight | Separate requester, reviewer, and approver roles |
| Treating snapshot existence as sufficient to delete | Backup might not be restorable | Verify evidence and test restores |
| Using **ignore_changes** to hide plan diffs | Masks drift or attribute changes | Investigate root causes and handle per policy |
| Using **state rm** to avoid destroy | Terraform stops tracking while the object still exists | Use `state rm` only in controlled ownership handoff workflows |

## 18. Checklist Before Approving a Destructive Change

- [ ] Identified all resources with delete or replacement actions.
- [ ] Confirmed correct workspace, backend, account, and region.
- [ ] Understood why Terraform requests deletion or replacement.
- [ ] Assessed dependencies and impact on related services.
- [ ] Identified data at risk and verified backup/restore readiness.
- [ ] Planned downtime, traffic cutover, or maintenance windows if needed.
- [ ] Ran policy gates and resolved any violations.
- [ ] Independent approver reviewed the exact saved plan.
- [ ] Plan artifact is protected and tied to the specific commit.
- [ ] Apply job will execute the exact approved plan.
- [ ] Designated owner assigned for post-apply verification and incident response.

## 19. Conclusion

Destructive changes must be treated as a distinct, tightly controlled change category. Terraform plans help surface deletions and replacements, while lifecycle rules like **prevent_destroy** act as one configuration-level guardrail. An effective approval workflow classifies risk, verifies data and dependencies, confirms backups, evaluates policies, requires independent review, and executes the exact approved saved plan.

Integrating these control gates into CI/CD reduces the chance of accidentally deleting production resources, losing data, or applying a different plan than what was reviewed. Retaining audit evidence, verifying post-apply state, and maintaining an explicit emergency workflow keep infrastructure changes both automatable and accountable.
