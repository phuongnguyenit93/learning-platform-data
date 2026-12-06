# Handling Emergency Out-of-Band Changes and Bringing Them Back Under Management

In infrastructure operations, teams sometimes must modify resources directly in the cloud console, via a provider CLI, or through another emergency tool rather than going through a pull request and normal Terraform workflow. For example, operations may need to temporarily open a network rule to restore service, increase database capacity when storage nears full, or adjust load balancer settings to mitigate an incident.

Out-of-band changes can be necessary to restore service quickly, yet they create a gap between HCL configuration, Terraform state, and live infrastructure. If unrecorded and not brought back under management, the next `terraform plan` may revert the emergency change, recreate deleted resources, or modify a configuration the team relies on to keep the service running.

This lesson explains how teams coordinate during emergency changes, record decisions, evaluate drift, choose how to sync HCL and state, test the plan, and return infrastructure to a reviewed, controlled deployment workflow.

## 1. What Is an Out-of-Band Change?

An out-of-band change is a change made directly on the target system without passing through the agreed infrastructure management workflow—such as pull request, review, plan, and apply. Changes may be made by operators, security teams, automated systems, or service providers.

Examples:

- Opening a port on a security group to restore connectivity to a service.
- Increasing volume or database size to resolve a capacity shortage.
- Disabling a failing component to reduce incident impact.
- Editing an IAM policy to restore workload access.
- Manually creating a replacement resource when the Terraform pipeline cannot run.
- Deleting a resource suspected of posing a security risk.

Emergency changes can be justified during an incident. Problems arise when teams fail to record the change, fail to assign an owner, or neglect to update managed configurations after the service stabilizes.

## 2. Three States to Reconcile

When an out-of-band change occurs, the team must distinguish three states:

| Component | Role | Question to answer |
| --- | --- | --- |
| HCL configuration | Describes the desired state | Which configuration does the team want infrastructure to maintain after the incident? |
| Terraform state | Maps Terraform addresses to recorded objects and attributes | Which objects does Terraform manage, and does state reflect the latest change? |
| Live infrastructure | Current state in the cloud or target system | Which configuration and IDs are resources actually running with? |

A manual change usually updates live infrastructure first. Terraform state may not reflect the new attributes until a provider refresh runs and state is written. HCL retains the old desired state until the team updates the source code.

Therefore, never assume editing directly in the cloud automatically updates `.tf` files or state. Terraform requires a deliberate process to detect, evaluate, and bring changes under management.

## 3. Response Principles During Emergency Changes

During an incident, the primary goal is protecting service availability and data. Even so, every change needs a trail so other teams can understand and continue managing it.

Principles to apply:

1. Change only the narrowest scope needed to mitigate impact or restore service.
2. Use emergency permissions following least privilege and short lifetimes.
3. Record who made the change, when, which resource, before/after values, and why.
4. Link the action to an incident or change record for a single place of traceability.
5. Notify the Terraform owner and incident coordinator as soon as possible.
6. Avoid running `terraform apply` concurrently with emergency actions on the same resources or state.
7. Once the service is stable, capture configuration decisions in a pull request and reviewed plan.

If a situation threatens data integrity or availability, teams may need to act immediately under an approved break-glass procedure. Recording must occur during or right after the action, depending on system capabilities.

## 4. Team Roles

Clear role assignment prevents multiple people from editing the same resource or defining conflicting desired states.

| Role | Responsibility |
| --- | --- |
| Incident commander | Coordinates priorities, decides response scope, and communicates status |
| Change executor | Performs the emergency action, logs evidence, and records outcome |
| Terraform owner | Assesses impact on HCL, state, modules, and pipelines |
| Service owner | Confirms service behavior and desired post-incident state |
| Security/Platform reviewer | Evaluates access permissions, risks, and control requirements as needed |
| Change approver | Reviews plans and authorizes bringing configuration back into standard workflow |

In small teams, one person may hold several roles. Even so, emergency decisions, action evidence, and plan reviews to bring changes back into Terraform must still be clearly recorded.

## 5. Recording Changes as They Happen

A good change record helps the Terraform owner understand exactly what happened. At minimum, record:

- Incident ID or change ID.
- Actor and responsible team.
- Start/end timestamps, time zone, and tools used.
- Cloud account, project/subscription, region, and workspace involved.
- Terraform address or resource ID on the target system.
- Prior attribute values, new values, and justification.
- Commands or actions executed, results, and observed evidence.
- Impact on service, data, and security.
- Expiration of temporary changes, rollback conditions, and follow-up owner.

Never put secrets, access keys, tokens, or customer data into change records. Reference an access-controlled evidence store instead.

Example abbreviated record:

```text
Incident: INC-2048
Resource: aws_security_group.api
Action: Added TCP/8443 ingress from the health-check system's IP range
Reason: Restore health endpoint checks after network change
Actor: on-call-platform
Time: 2026-11-30T09:20:00+07:00
Temporary: Yes
Expiry/Review: After service stabilizes, max 2 hours
Terraform owner: platform-infrastructure
Evidence: Reference change log in cloud audit
```

This information illustrates record structure only. Teams should use the organization's chosen incident/change management system.

## 6. Coordinating Terraform During Incident Response

Direct changes in the cloud do not acquire a Terraform state lock. Thus, state locks do not prevent someone using the console from editing a resource while Terraform is running.

When beginning incident response:

- Notify the teams owning the relevant pipelines and states.
- Pause deployment jobs awaiting apply if they could overwrite the emergency change.
- Check whether any plan/apply process is currently active on the same state.
- Do not run two apply commands concurrently on the same state.
- Do not use `-lock=false` to bypass lock conflicts.
- Do not run `terraform force-unlock` without confirming the lock-holding process has terminated and the lock is genuinely orphaned.

If an apply is already running, coordinate with the pipeline operator to check which stage the operation is in. Never abruptly kill processes or delete locks without understanding the impact on state and infrastructure.

After emergency actions conclude, establish a clear window for the Terraform owner to refresh, plan, and return configuration to management. During this window, teams must know who holds authority to modify resources.

## 7. Detecting Drift After Emergency Changes

Drift is the difference between desired configuration and live state read by the provider. After an out-of-band change, run plan to observe differences:

```bash
terraform plan
```

A standard plan refreshes resources before computing changes. It may reveal:

- Attributes modified in place.
- Attributes requiring resource replacement.
- Resources that no longer exist.
- A manually created resource becomes managed by Terraform only after configuration is written and imported into state; Terraform does not automatically discover all new resources in a cloud account.
- Data sources or outputs returning different values.

Plan is an observation and assessment tool; never apply right away just because drift appears. First confirm whether the emergency change should be kept long-term or was only a temporary measure.

To inspect how state would change when merely recording current reality, create a refresh-only plan:

```bash
terraform plan -refresh-only -out=emergency-refresh.tfplan
terraform show emergency-refresh.tfplan
```

A refresh-only plan does not modify remote resources. Only apply it to update state after review and approval:

```bash
terraform apply emergency-refresh.tfplan
```

Do not use refresh-only as a substitute for updating HCL. If configuration still describes the old state, subsequent standard plans may propose reverting the emergency change.

## 8. Deciding Whether to Keep, Revert, or Replace the Change

Once the service stabilizes, the incident commander, service owner, and Terraform owner must decide on the final desired state.

| Decision | When appropriate | Terraform handling |
| --- | --- | --- |
| Keep change | Emergency change proved necessary and is accepted long-term | Update HCL/variables/modules to describe the new state, then review plan |
| Revert | Change was purely temporary or no longer needed | Keep standard desired configuration and plan to restore infrastructure to it |
| Replace with another solution | Emergency measure carries risk or only treats symptoms | Design a new change, test, and deploy through the standard workflow |
| Stop managing resource | Resource no longer belongs to the Terraform module scope | Update configuration and handle state binding per a reviewed plan |

Do not let a temporary change persist indefinitely just because the service is working. Attach a review deadline or expiration date to every exception.

## 9. Bringing Approved Changes Back into HCL

If the team decides to keep the change, Terraform configuration must express the new desired state. For example, a security group originally permitted only HTTPS, but during an incident the team opened an additional health-check port:

```hcl
resource "aws_security_group" "api" {
  name        = "api-service"
  description = "Access rules for API service"
  vpc_id      = aws_vpc.main.id

  ingress {
    description = "HTTPS"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = var.application_cidrs
  }

  ingress {
    description = "Health check path approved after incident INC-2048"
    from_port   = 8443
    to_port     = 8443
    protocol    = "tcp"
    cidr_blocks = var.health_check_cidrs
  }
}
```

This example assumes the new rule has been evaluated and approved for retention. In real deployments, pass CIDR ranges via input variables, verify least-privilege access sources, and follow organizational network policies. Do not copy a broad IP range from an emergency action without a risk review.

After updating HCL:

1. Create a branch and pull request linked to the incident.
2. Explain why the change is kept, any expiration if still temporary, and the responsible owner.
3. Run `terraform fmt` and `terraform validate`.
4. Generate a new plan after refresh to compare HCL with live state.
5. Verify the plan does not accidentally delete, replace, or broaden permissions unexpectedly.
6. Review and merge according to repository policy.

If HCL already matches the out-of-band change, the plan may show no resource modification actions. Applying the approved plan still lets Terraform record a fresh state snapshot through the standard workflow.

## 10. When a Resource Was Created Manually During an Incident

Sometimes teams must create a new resource directly in the cloud because the Terraform pipeline cannot operate. That resource has no binding in state. If the team wants to continue managing it with Terraform:

1. Identify the resource's ID and actual configuration.
2. Write the corresponding resource block in HCL.
3. Use an `import` block or import command to bind the existing object to the Terraform address.
4. Run plan and adjust HCL so no unintended changes are proposed.
5. Review the plan before applying.

Example `import` block:

```hcl
resource "aws_s3_bucket" "incident_archive" {
  bucket = var.incident_archive_bucket_name
}

import {
  to = aws_s3_bucket.incident_archive
  id = "existing-incident-archive"
}
```

An `import` block brings the import operation into the plan/apply workflow. Importing does not create a new bucket; it binds an existing resource to the configuration address. HCL must accurately describe existing attributes so the plan does not propose unwanted changes.

Never import one resource into two Terraform addresses or two independent states at once. Before importing, verify which module/state is the authoritative owner.

## 11. When a Resource Was Deleted Manually

If a managed resource was deleted outside Terraform, a refresh detects that the object no longer exists. A standard plan may propose recreating the resource because HCL still declares it.

The team must decide:

- If deletion was accidental and recovery is needed, review the recreation plan—especially for databases, volumes, or stateful data resources.
- If deletion was intentional and the resource is no longer needed, update HCL to reflect retiring management and review the plan.
- If the resource must remain under management but move to another module or state, plan a controlled ownership and binding transfer.

Do not use `terraform state rm` merely to make a resource disappear from the plan. That command removes the binding from state without deleting the remote resource; if HCL still declares the resource, Terraform may propose creating another resource.

## 12. Transitioning from Temporary Mitigations to Standard Configurations

Emergency changes are typically made for immediate mitigation, while long-term solutions require design time. Teams should distinguish:

- **Temporary mitigation:** Has a clear expiration, owner, and removal condition.
- **Long-term remediation:** Designed, tested, and committed into HCL as the official desired state.

For example, temporarily opening an IP range to restore connectivity may keep the service running, whereas the long-term solution might use private connectivity, updated routing, or a narrower set of access sources.

Do not turn every emergency action into permanent configuration just to eliminate plan drift. Terraform configuration must reflect approved architectural decisions and policies, not merely mirror current reality.

## 13. Reviewing the Plan After Updating Source Code

Plan is a critical checkpoint before changes return to the deployment workflow:

```bash
terraform plan -out=post-incident.tfplan
terraform show post-incident.tfplan
```

Reviewers should confirm:

- Affected resources and attributes match the incident record.
- No changes occur outside incident scope.
- No unexpected resource replacements or destroys occur.
- Network rules, IAM policies, and access permissions remain least-privilege.
- Temporary values have expiration dates or removal plans.
- Providers, modules, and state backend match the right environment.
- The plan artifact belongs to the exact commit and root module under review.

If the plan does not match intent, stop and investigate. Do not use `-target` or ignore ununderstood plan sections to push changes through faster.

## 14. Managing Exceptions and Break-Glass Privileges

Break-glass permissions allow designated roles to execute emergency actions when normal workflows cannot meet response times. These privileges must be controlled as auditable exceptions.

An appropriate policy may require:

- Granting emergency permissions only to on-call teams or designated roles.
- MFA or strong authentication mechanisms.
- Scoping permissions by account, project, resource, or action type.
- Short grant durations with automatic expiration where supported by the platform.
- Full logging of actions and actors.
- Post-incident review by someone who did not directly execute the change if the organization requires separation of duties.
- Revoking emergency permissions immediately upon completion.

Never use untraceable shared accounts. If elevated privileges are needed to resolve an incident, the change record must explicitly note the reason and duration of use.

## 15. Returning to Normal Operations

After changes are synchronized with HCL and state, the team must close the incident lifecycle:

1. Confirm service stability via metrics and service owner verification.
2. Confirm HCL reflects the approved state.
3. Confirm state manages the right resources with no duplicate bindings.
4. Run a final plan to check for any remaining drift.
5. Merge the pull request and store links to the incident/change record.
6. Re-enable deployment pipelines and notify relevant teams of the status.
7. Revoke break-glass permissions and clean up temporary credentials per policy.
8. Close temporary exceptions or convert them into backlog items with owners and deadlines.
9. Conduct a post-incident review to identify ways to reduce future out-of-band changes.

If a change is kept, update operational documentation or module interfaces whenever it alters how teams use the infrastructure.

## 16. Complete End-to-End Example Workflow

Suppose during an incident, on-call temporarily opens a health-check port on a security group to restore the API service. After the service stabilizes, the team determines the rule should stay but with a narrower access source.

Workflow:

```mermaid
flowchart TD
  A[Incident detected] --> B[Incident commander defines scope]
  B --> C[On-call executes emergency change]
  C --> D[Log incident record and evidence]
  D --> E[Stabilize service, pause conflicting applies]
  E --> F[Terraform owner runs plan to detect drift]
  F --> G{Decide desired state}
  G -->|Keep change| H[Update HCL and open pull request]
  G -->|Revert| I[Keep standard config and review restore plan]
  H --> J[Review plan and approve]
  I --> J
  J --> K[Apply via standard workflow]
  K --> L[Verify state, service, and close exception]
```

The desired outcome is reviewed HCL configuration, state continuing to manage the right resources, the incident record linked to the pull request, and emergency permissions revoked.

## 17. Common Misconceptions

**"Cloud changes automatically update HCL."** False. Terraform never edits configuration files on its own; the team must decide and update source code.

**"Running refresh-only brings changes under long-term management."** False. Refresh-only updates state to match observed reality, yet old HCL can still cause subsequent plans to propose reverting the change.

**"State locking stops people from editing resources in the console."** False. Locks coordinate Terraform state operations; they do not lock cloud APIs against out-of-band actions.

**"A plan with zero creates means no changes."** False. A plan may contain updates, replacements, destroys, or output/state changes.

**"Manually created resources should always be deleted and recreated with Terraform."** Not always true. If the resource should be kept, importing can bring it into state for ongoing management.

**"Using `state rm` deletes the resource from the cloud."** False. That command only removes the binding from state.

**"Emergency changes can stay forever if the service is running."** False. Exceptions require an owner, review deadline, and formal decision.

**"Review can be skipped because the change was already made during the incident."** False. Post-incident review is the step that returns decisions to controlled management and prevents lingering drift.

## 18. Post-Emergency Change Checklist

Before closing the incident and re-enabling pipelines, confirm:

- [ ] An incident/change record exists with actor, timestamp, resources, and before/after values.
- [ ] Reason and impact of the change were confirmed by the service owner.
- [ ] The Terraform owner verified the right root module, workspace, and backend.
- [ ] No conflicting Terraform processes are running apply on the same state.
- [ ] Drift was evaluated via plan; refresh-only was used only where appropriate.
- [ ] A decision was made to keep, revert, replace, or retire management of the change.
- [ ] HCL and variables were updated if the change is kept long-term.
- [ ] Manually created resources were imported if ongoing management is needed.
- [ ] The post-change plan was reviewed and approved.
- [ ] State manages the right resources with no duplicate bindings.
- [ ] Break-glass privileges and temporary credentials were revoked.
- [ ] Remaining exceptions have an owner, deadline, and remediation plan.

## 19. Self-Check Questions

1. What is an out-of-band change, and why does it cause drift?
2. Distinguish HCL configuration, Terraform state, and live infrastructure after an emergency action.
3. Why do state locks not prevent direct actions in the cloud console?
4. When should a change be kept by updating HCL versus reverted?
5. How do `terraform plan -refresh-only` and `terraform apply -refresh-only` differ?
6. If a resource was created manually yet must continue being managed by Terraform, what should the team do?
7. Why should you not use `terraform state rm` to delete a resource in the cloud?
8. What evidence must be captured in an incident/change record?
9. Who should review the plan after an emergency change is brought into HCL?
10. What must be done so break-glass permissions do not become a permanent deployment path?

Once you can answer these questions, you are ready to coordinate across teams during emergency infrastructure changes, record and evaluate drift, decide whether to keep or revert changes, bring configurations back into HCL/state, and restore a reviewed Terraform workflow.
