# Emergency Change Procedures and Reconciling the Source of Truth

When a production incident occurs, operations teams may need to modify infrastructure immediately to restore service: temporarily opening a network flow, switching endpoints, scaling capacity, revoking credentials, fixing policies, or restoring a resource. In such situations, waiting for the entire standard change process can prolong downtime. However, if emergency actions are executed directly via the console or CLI without updating Infrastructure as Code (IaC), the system enters a state where actual infrastructure and the authoritative management source are no longer consistent.

An emergency change is complete only when the service is stabilized, actions are recorded, residual risks are assessed, and either the authoritative source is updated or infrastructure is returned to the approved state. In module **DEVOPS_IAC_FUNDAMENTALS**, Git stores the desired configuration, Terraform state maps resource addresses to real-world resources, and the cloud platform provides the running state. The emergency workflow must bring these three parts back into a single state with a clear owner.

## Why Is an Emergency Change Procedure Needed?

Standard change workflows typically include: creating a pull request, running tests, generating a plan, reviewing, approving, applying, and verifying. During critical incidents, waiting for every step can increase mean time to recovery (MTTR) and impact users.

Examples:

- A security group accidentally blocks database connections, taking a production application offline.
- A credential is exposed and must be revoked immediately.
- An overloaded workload requires capacity scaling before the system crashes.
- A route or DNS record must be adjusted to shift traffic away from a failing zone.
- A resource is accidentally deleted and must be restored from a snapshot or backup.
- A new policy causes disruption and requires restoring the last known working configuration.

These changes must happen quickly while still controlling scope, execution identity, impact, and recoverability. An emergency change procedure provides a conditional fast-track path with accountable people and evidence for post-incident review.

Not every urgent request is an emergency change. Tight deadlines or poorly planned late changes do not automatically constitute an emergency incident. Clear criteria are required to prevent using the emergency path to bypass standard reviews.

## When Should an Emergency Change Be Triggered?

An emergency change is typically considered when one or more conditions apply:

- A production service is down or severely degraded.
- There is a risk of data loss, data exposure, or data integrity compromise.
- An exploited vulnerability or compromised credential requires immediate containment.
- An infrastructure component is causing widespread impact across multiple services.
- Action is required to prevent an ongoing incident from escalating.
- Waiting for the standard workflow exceeds the safe recovery window.

Organizations should define severity levels, trigger criteria, authorized decision-makers, and permitted action scopes. For instance, an incident commander may authorize an immediate mitigation change, while changes that could delete data or alter security boundaries require additional authorized approvers.

A minimum emergency change record should contain:

| Field | Content to Record |
| --- | --- |
| Incident ID | Related incident identifier |
| Severity | Severity level and impact |
| Business impact | Affected services, users, or data |
| Change objective | Specific recovery goal |
| Scope | Account/project, region, resources, and environment |
| Owner | Executor and accountable team |
| Approver | Incident commander or authorized person |
| Risk/rollback | Risks, stop conditions, and recovery plan |
| Execution evidence | Commands, API events, logs, timestamps, and outcomes |
| Reconciliation owner | Person responsible for updating IaC post-incident |

Information must be sufficient for others to understand why the action was taken, who authorized it, which resources were affected, and what conditions confirmed service recovery.

## Roles and Responsibilities During Emergencies

In a major incident, one person should not simultaneously decide the risk level, modify infrastructure, confirm success, and close the incident without independent traceability.

Roles may include:

- **Incident commander:** coordinates the incident, sets priorities, assigns tasks, and decides when an emergency change is needed.
- **Change operator:** executes infrastructure operations within the agreed scope.
- **Technical reviewer:** checks commands, plans, or technical approaches; when circumstances allow, review may occur concurrently or immediately after the action.
- **Service/resource owner:** confirms business impact, data impact, and recovery conditions.
- **Security owner:** participates when changes affect IAM, credentials, network exposure, encryption, or auditing.
- **Scribe/incident recorder:** logs timelines, decisions, commands, and evidence.
- **IaC maintainer:** updates the repository, state, and pipeline after the system stabilizes.

For minor incidents, one person may wear multiple hats per organizational policy. For broad-impact or high data/security-risk changes, independent review should be involved whenever conditions permit.

## Distinguishing Emergency, Manual, and Out-of-Band Changes

An emergency change may be performed using Terraform, cloud CLI, console, or recovery tools. Acting directly on the platform is not inherently wrong; the requirement is recording it and synchronizing the management source afterward.

- **Emergency change:** a change triggered by an incident or critical risk, following emergency approval rules.
- **Manual/out-of-band change:** a direct change outside the IaC pipeline, which may be an emergency change or another operational action.
- **Drift:** divergence between desired configuration, state, and actual resource status.
- **Reconciliation:** the process of determining the intended final state and updating code/state or returning resources to standard configuration.

Not every out-of-band change is an emergency change. A manual change might be an unauthorized operation, an incident response action, or an attribute delegated to another system. Classify it before deciding whether to keep or revert it.

## Principles for Executing Emergency Changes

### 1. Prioritize Service Restoration and Minimize Impact

Define the minimal target needed. For example, if a firewall rule blocks valid traffic, open only the exact source, destination, protocol, and port required. Do not open the entire network or grant broad admin permissions just to recover quickly when narrower options exist.

### 2. Limit Scope

Explicitly identify resources, accounts, regions, and environments. Do not apply a change across multiple environments merely because they share a module. Use least-privilege, short-lived identities whenever possible.

### 3. Record Before, During, and After Execution

Log the incident ID, executor, timestamps, commands/API actions, resource IDs, before/after values if available, results, and rationale. If everything cannot be recorded prior to acting, capture it as soon as the situation allows.

### 4. Preserve Recoverability

Do not delete or replace critical data before confirming backups, snapshots, and restore capabilities. If an irreversible operation is required, obtain appropriate approval or choose a lower-risk temporary mitigation.

### 5. Avoid Multiple Writers to the Same State

If the emergency change uses Terraform, still enforce backend locking and coordinate applies per state. If acting via console/CLI, do not run concurrent pipeline applies against the same state without sequencing. Terraform's state lock does not prevent console users or other API clients from modifying resources.

### 6. Never Skip Post-Action Verification

Verify both resource status and service behavior. A successful API call does not prove the application has recovered. Check health, connectivity, metrics, logs, and relevant business workflows.

## Executing Emergency Changes via IaC When Possible

If the pipeline and Terraform are still operating safely, prefer expressing the change in an emergency branch or pull request with an expedited workflow. This preserves code history and produces a plan for review.

A cycle might look like:

1. Create an emergency branch from a known code version.
2. Make the smallest necessary change.
3. Run formatting, validation, and appropriate quick checks.
4. Generate a plan against the right backend/workspace.
5. Expedited review by authorized personnel under emergency policy.
6. Apply the exact saved plan.
7. Run health checks and verify behavior.
8. Merge or integrate the change into the standard branch per emergency procedure.
9. Open a follow-up PR if tests, documentation, or post-recovery improvements are needed.

For example, a network rule change expressed in code:

~~~hcl
resource "aws_vpc_security_group_ingress_rule" "api_from_app" {
  security_group_id = aws_security_group.api.id
  description       = "Emergency restore: allow API traffic from app subnet"
  ip_protocol       = "tcp"
  from_port         = 8443
  to_port           = 8443
  cidr_ipv4         = "10.40.12.0/24"
}
~~~

Values in this example are illustrative. In a real incident, CIDRs, ports, resource addresses, and rationale must be verified with the owner. After recovery, evaluate whether the rule should remain long-term or is only temporary. If temporary, document the expiration time and who is responsible for removing it.

## When Direct Changes via Console or CLI Are Required

There are cases where the pipeline is down, runners fail, pipeline credentials are revoked, or the pipeline itself is causing the incident. In such cases, operators may need to act directly on the platform.

The workflow should include:

1. Verify break-glass identity and permissions per policy.
2. Confirm the right account/project, region, and resource ID.
3. Capture pre-change configuration if time permits.
4. Perform the minimal action needed to restore service.
5. Save commands, API event/request IDs, timestamps, and outcomes.
6. Inspect resource status after the action.
7. Run service behavior checks.
8. Notify the incident commander and owner.
9. Flag the change as out-of-band so the IaC maintainer reconciles it later.

Do not share break-glass credentials in chat or logs. Use temporary privilege elevation, record audit trails, and revoke permissions afterward. If console actions cannot capture CLI commands, save screenshots/evidence or audit events per policy, along with an exact description of changed fields.

## Post-Incident: Deciding to Keep or Revert the Change

This is a critical decision before updating the source of truth. Not every emergency change should remain in long-term configuration.

There are two primary paths:

### Path A: Keep the Emergency Change as the New Desired State

Choose when the change resolved the root cause, is accepted by the owner, and needs to be maintained long-term.

Steps:

1. Verify the actual values after the emergency change.
2. Determine which attributes should be managed by IaC.
3. Update the configuration in Git to reflect the approved final state.
4. Add variables, modules, policies, tests, and documentation if needed.
5. Check Terraform state and remote reality.
6. Generate a new plan; the goal is typically a no-op for the adopted change, or only reviewed supplemental changes.
7. Review and merge the change into the standard branch.
8. Monitor drift and confirm the normal pipeline manages the resource.

### Path B: Revert the Change and Return to the Previous Desired State

Choose when the action was only a temporary mitigation, introduces new risks, or is not approved for retention.

Steps:

1. Confirm the service is stable and safe for rollback.
2. Identify the target configuration to restore.
3. Create an IaC change or reviewed recovery plan.
4. Inspect the plan to understand impact.
5. Apply following the appropriate workflow.
6. Verify the service and configuration have returned to the approved state.
7. Document the duration it existed and how temporary changes were removed.

Do not revert an emergency change solely because Git code has not been updated yet. The change may be actively protecting the service or data; confirm with the incident commander and owner before returning the system to its previous state.

## Reconciling the Source of Truth: Git, Terraform State, and Actual Resources

These three components play distinct roles:

| Component | Role | Post-Emergency Action |
|---|---|---|
| Git/IaC configuration | Stores desired state and reviewed change history | Update code if emergency state is kept; or record restoration changes if reverted |
| Terraform state | Stores bindings and attributes recorded by the provider | Refresh/reconcile when needed; import new resources if kept and lacking bindings |
| Remote infrastructure | Running state on the platform | Verify actual configuration, operations, connectivity, and behavior |

Updating code does not mean manually editing state. State is not where intended changes live; Git configuration expresses desired state. Never edit state just to make a plan diff disappear while code still describes a different state from reality.

### When the Resource Is Already Managed by Terraform

If the manual operation only modified attributes of a resource that already has a binding, generate a new plan so Terraform refreshes provider info and compares it against code.

A refresh-only plan can inspect state updates to record:

~~~bash
terraform plan -refresh-only -out=refresh.tfplan
terraform show refresh.tfplan
~~~

If the goal is to update state to reflect remote reality, review before applying the refresh-only plan:

~~~bash
terraform apply refresh.tfplan
~~~

Refresh-only updates state from provider-read information; it does not edit Git configuration and does not bring resources to desired state. Afterward, decide whether to keep or revert:

- If keeping the change, update code to reflect the new desired state, then run a normal plan.
- If reverting, keep code at the approved state and use a normal plan to bring the resource back to that state after confirming safety.

In many workflows, a normal plan already refreshes before calculating changes. Refresh-only is helpful when state updates need separate inspection and approval, though not strictly required for every incident.

### When a New Resource Was Created Outside Terraform

If an emergency change created a new resource and the organization decides to keep it, bring the resource under IaC ownership. Before importing:

1. Verify resource ID, resource type, account/project, and region.
2. Confirm the resource belongs to the incident and is not managed by another state.
3. Write the resource block at the intended address.
4. Use an `import` block or the `import` command per provider documentation.
5. Inspect state and run a plan to align configuration.
6. Confirm no unintended replacement or destruction occurs.

Example:

~~~hcl
resource "aws_s3_bucket" "incident_artifacts" {
  bucket = "company-incident-artifacts"
}

import {
  to = aws_s3_bucket.incident_artifacts
  id = "company-incident-artifacts"
}
~~~

This example illustrates structure only. Bucket names and import IDs must be verified; check versioning, encryption, access policies, retention, and data before taking over management. Importing does not automatically generate complete configurations and does not replace plan review.

### When a Resource Was Deleted or Replaced Outside Terraform

If a resource was deleted manually, state may still hold a binding while the provider cannot find the object. Plans may propose recreating it or return errors depending on the resource and provider. If the resource was replaced by a new object, identify IDs and ownership relationships before importing or moving bindings.

Do not run `state rm` or `state mv` simply to clear error messages. These commands alter bindings in state without fixing remote resources. Use them only when executing a verified ownership transfer or address adjustment plan.

## Updating Git and Change History After an Incident

Once the service stabilizes, the IaC maintainer must create a follow-up PR or finalize the emergency PR. A solid follow-up change should include:

- Incident ID and link to the incident record.
- Description of the emergency change and rationale.
- Related resource addresses and remote resource IDs.
- Values or behaviors retained/reverted.
- Audit/API evidence and post-change checks.
- Terraform plan after updating code.
- New tests or policies to prevent recurrence.
- Reviewers, approvers, and owner.
- Removal deadline if the change is temporary.

If the initial action was performed directly on the cloud, do not fabricate a commit pretending Terraform executed it. Clearly document the out-of-band operation and link the audit event. Git history must truthfully reflect when code was updated, while the incident record stores when the operational action occurred.

### Example Follow-up Commit/PR

~~~text
Title: Reconcile emergency API ingress change

Context:
- Incident: INC-2048
- Emergency action: restored API traffic from the approved app subnet
- Operator: platform-on-call
- Executed at: 2026-12-02T10:42:00Z

IaC reconciliation:
- Added the approved ingress rule to the Terraform configuration
- Added a test for the allowed source CIDR
- Added a policy check preventing broad administrative ingress
- Verified the production plan contains no unintended replacement

Follow-up:
- Confirmed with service owner
- Reviewed audit event and connectivity test
- Temporary exception expires at the recorded date
~~~

This is an illustrative template. Never include tokens, secrets, or sensitive data in commits/PRs. Timestamps and identities must come from actual records.

## Keeping State Safe During Emergencies

Emergency changes often occur while multiple people work on an incident. This raises the risk of multiple pipelines or operators modifying the same state.

Principles:

- Confirm backend, workspace, and state key before every Terraform command.
- Use a locking backend and keep locking enabled.
- Do not run concurrent applies against the same state.
- Pause automated pipelines if they might overwrite in-progress changes.
- Never use `-lock=false` to bypass locks.
- If an apply is interrupted, verify active processes and operations before using `force-unlock`.
- Back up state via protected procedures before sensitive recovery operations.
- Never manually edit state files directly.
- Use import/moved/state operations according to a plan and Terraform documentation.
- Re-enable state-writing pipelines only after verifying state and owner.

Terraform's state lock coordinates only operations going through that backend and locking mechanism. It does not lock the console or other API clients. Thus, the incident commander must coordinate both manual actions and pipelines to avoid collisions.

## Break-Glass Access and Revoking Permissions

Break-glass is an emergency privilege elevation mechanism when normal access workflows cannot meet recovery needs. It is a controlled exception, not a persistent shared account.

A break-glass design should include:

- Individual identity or mechanism identifying the user.
- Strong authentication and audit logging.
- Least privilege scoped to the incident.
- Short duration and automatic expiration/revocation.
- Approval or notification per policy.
- Monitoring of all API actions during active use.
- Post-incident audit and credential/session revocation.
- Secret rotation procedures if credentials risk exposure.

If broad permissions were needed to restore service, document the reason, duration, and mitigating controls. After the incident ends, verify that temporary role assignments, access keys, tokens, firewall rules, and privileges have been removed.

## Post-Incident Review and Preventing Recurrence

After recovery, the organization should hold a review proportionate to incident severity. The goal is to understand systemic causes, improve controls, and update IaC to prevent repetition.

Questions to examine:

- Which change or condition initiated the incident?
- Why did pre-deployment tests/policies not catch it?
- Were there manual actions or deployment paths outside the pipeline?
- Did the emergency change process have clear owners and approvals?
- Can permission scopes be narrowed or safer actions automated?
- Which IaC modules, tests, policies, or monitoring need updates?
- Is there leftover drift or ownerless resources to address?
- Did recovery time meet the RTO target?
- Was data affected and was RPO met?

Review outcomes should become concrete changes: adding policies, tests, alerts, runbooks, module input validations, backup/restore drills, or pipeline improvements. Avoid merely writing "be more careful" without actionable items and owners.

## End-to-End Workflow from Emergency Change to Reconciliation

~~~mermaid
flowchart TD
    A[Detect incident or critical risk] --> B[Incident commander authorizes emergency change]
    B --> C[Define objective, scope, owner, and risk]
    C --> D{IaC pipeline safe and ready?}
    D -- Yes --> E[Emergency branch/PR, quick tests, and plan]
    E --> F[Emergency approval]
    F --> G[Apply exact saved plan]
    D -- No --> H[Audited break-glass via console/CLI]
    H --> I[Record commands, API events, and status]
    G --> J[Verify health and service recovery]
    I --> J
    J --> K{Service stable?}
    K -- No --> L[Continue incident response]
    L --> C
    K -- Yes --> M[Decide whether to keep or revert change]
    M --> N[Inspect state and remote reality]
    N --> O[Update Git or revert plan]
    O --> P[Import/refresh/reconcile if needed]
    P --> Q[New plan, review, and approval]
    Q --> R[Apply via standard workflow if needed]
    R --> S[Post-incident review, revoke break-glass, and monitor drift]
~~~

The workflow may iterate if additional drift or unrecorded changes are discovered. Close the incident change only when the owner confirms the final state, the management source is synchronized, or a follow-up plan exists with an accountable owner and deadline.

## Emergency Change Closure Checklist

| Item | Required Evidence |
| --- | --- |
| Incident and objective | Incident ID, severity, impact, and recovery objective |
| Authorization | Approver, operator, identity, and break-glass duration |
| Scope | Account/project, region, resource IDs, and resource addresses |
| Execution | Commands/API actions, timestamps, request/operation IDs, and results |
| Service | Health checks, connectivity, metrics, and service owner confirmation |
| Data | Backup/restore or confirmation of no data impact |
| Final decision | Keep or revert change, and approver |
| Git/IaC | Follow-up PR/commit and updated policies/tests |
| Terraform state | Bindings, refresh/import/reconcile, and state backup if needed |
| Plan | Newly reviewed plan with no unintended changes |
| Break-glass | Sessions/credentials revoked, temporary permissions removed |
| Monitoring | Drift checks, alerts, and post-incident actions with owners |

If a critical item remains incomplete, document its status, residual risk, accountable owner, and due date. Never mark the management source as synchronized simply because the service is back up.

## Common Pitfalls

- **Using emergency changes for routine urgent work:** weakens review rigor and sets a bypass precedent.
- **Overly broad change scope:** opening permissions or networks wider than necessary for recovery.
- **Not recording actions:** losing evidence of actor, timing, API calls, and modified values.
- **Assuming state locks block all changes:** consoles and APIs outside Terraform can still modify resources.
- **Updating state without updating code:** the next plan may revert resources back to old configurations.
- **Updating code to match every manual edit:** can legitimize unapproved or unsafe operations.
- **Reverting too early:** removing a mitigation actively keeping the service stable.
- **Importing without verifying ownership:** can create two states managing the same resource.
- **Using `state rm` or manual state edits to clean a plan:** risks losing bindings and causing unintended creation/deletion.
- **Forgetting to revoke break-glass privileges:** leaving emergency access active after an incident.
- **Skipping post-incident tests/policies:** the root cause may recur on the next deployment.
- **Closing the incident as soon as health checks pass:** Git, state, and remote reality may not yet align.

## Self-Check Exercise

A production incident prevents the API from connecting to the database. The on-call team uses the console to add an ingress rule from the application subnet to the database security group. The service recovers. The security group is already managed by Terraform in state, but the repository lacks the new rule. An automated pipeline is queued to run on the same environment.

Determine:

1. Who must decide this is an emergency change and who is responsible for recording it?
2. Before making the change, how should CIDR, port, protocol, and resource scope be constrained?
3. After the change, what evidence confirms the API has recovered?
4. Why must the queued pipeline be coordinated before running apply?
5. How do you check drift and decide whether to keep or revert the rule?
6. If keeping the rule, how should Git and Terraform state be updated?
7. If the rule is only temporary, how do you track expiration and safely remove it?
8. Which break-glass permissions must be revoked after the incident?
9. What tests or policies could prevent a similar incident from recurring?

Hint: the incident commander confirms the objective and authorization; the operator adds only the minimal required rule, records the audit trail, and verifies connectivity from the exact subnet. Pause or coordinate the pipeline to prevent an apply from overwriting the change. Generate a new plan so Terraform detects drift; if keeping the rule, update the configuration in a PR and verify the plan has no unintended changes. If reverting, use a reviewed plan to remove the rule once the service owner confirms safety. Revoke temporary permissions and add appropriate connectivity tests or policies.

An emergency change workflow is truly complete only when the service is verified, actions are traceable, temporary permissions are resolved, and the source of truth reflects the final decision. **Restore first, record thoroughly, then reconcile Git, Terraform state, and actual infrastructure** enables teams to respond quickly to incidents while preserving IaC control and reproducibility.
