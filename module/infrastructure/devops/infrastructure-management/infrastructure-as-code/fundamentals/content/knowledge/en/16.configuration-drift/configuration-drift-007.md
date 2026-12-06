# Coordinating After Emergency Changes Made Outside IaC

During a production incident, operations teams sometimes have to modify infrastructure directly through the cloud console, CLI, or API to restore service. Examples include temporarily opening a network rule to restore connectivity, scaling up a database server size, changing application replica counts, or shifting traffic to a healthy region.

These actions may be necessary to resolve an incident quickly, but they create **configuration drift**: actual state no longer matches Infrastructure as Code (IaC) configuration. If a pipeline runs again without evaluating the emergency change, the tool may revert the measure keeping the service healthy, create extra resources, replace resources, or delete a resource that was created manually.

After the incident, the team must coordinate between responders, service owners, and IaC maintainers to record the changes, decide which state to keep, synchronize state and source code, and redeploy through a controlled workflow. The goal is to restore consistency without losing track of operational decisions made during the incident.

## 1. Why Do Emergency Changes Outside IaC Create Drift?

IaC describes the desired state of infrastructure. The tool uses configuration, state, and information read from the provider to compute required actions. When an operator modifies a resource directly outside IaC, configuration and actual state can diverge.

Examples:

- IaC restricts SSH to only the management network, while the on-call engineer temporarily opens SSH from an emergency support address.
- Code declares a small database instance class, while the operator increases the size to relieve bottlenecks.
- Code declares three application servers, while the operator scales to six replicas to absorb load.
- A failed server is replaced with a new machine via the console, while state still records the old machine ID.
- A network rule or volume is created manually to restore service, with no corresponding resource in state yet.

Direct changes can get the service running again. However, if left undocumented and unhandled after the incident, the team faces risks:

- The next apply may revert a change that is still needed.
- IaC code does not reflect the configuration the team is running.
- Others do not know the reason, implementer, or expiration of the change.
- Manually created resources may not be managed and protected by IaC.
- Subsequent plans may propose unexpected replace or destroy actions.
- Audits and incident reviews lack evidence of before-and-after state.

Drift after an emergency change is not necessarily a mistake by the incident responder. It is a consequence that must be managed whenever response procedures permit out-of-band IaC actions.

## 2. Principles for Post-Incident Coordination

A good workflow balances rapid response speed with long-term change control.

**Prioritize service stability.** During an incident, responders follow approved runbooks and break-glass permissions. Do not delay necessary recovery measures just to update IaC code immediately.

**Record as soon as possible.** Save the modified resource, before-and-after values, implementer, timestamp, reason, ticket or incident ID, and observed results.

**Prevent unexpected automation rollbacks.** Before a pipeline applies or a controller reconciles, check whether the emergency change is still needed and which automated systems manage that attribute.

**One owner per attribute.** Identify which tool or team is responsible for the final value. Avoid letting IaC, autoscalers, controllers, and operators write the same field without coordination rules.

**Distinguish temporary changes from permanent changes.** A break-glass measure usually has an expiration. If the decision is to keep it long-term, bring that decision into code, policies, and review.

**Restore standard workflows after remediation.** Once IaC, state, and infrastructure are reconciled, redeploy via approved pipelines and verify the service.

## 3. Classifying Changes Before Synchronizing

Do not apply the same handling to every out-of-band IaC change. First, determine which category the change falls into.

| Change Type | Example | Post-Incident Direction |
|---|---|---|
| Temporary for recovery | Opening a network rule for 30 minutes to restore access | Keep as long as needed, set expiration, and roll back under control |
| Long-term accepted change | Increasing database capacity because operational needs changed | Update code and review so IaC reflects the new decision |
| Manually created resource | Creating a new volume or rule to restore service | Decide whether to keep; if keeping, bring under management via import or matching config |
| Manually replaced resource | Replacing old server with a new one via console | Reconcile IDs, dependencies, and state; update addresses or import the new resource if needed |
| Change by another controller | Autoscaler increasing replica count | Clarify which controller owns the attribute and adjust management boundaries |
| Unapproved change | Broadening access permissions by mistake | Assess impact and restore approved configuration |

Three main decisions can be used:

1. **Keep the change:** the change becomes part of the new desired state.
2. **Revert the change:** the approved IaC state remains right and the emergency measure is no longer needed.
3. **Keep temporarily, then revert:** the change is needed until conditions are safe to return to standard configuration.

The decision must be recorded along with an accountable person and exit criteria. Do not let a temporary change stay indefinitely just because the service currently works.

## 4. Recording Evidence Right After Break-Glass Actions

Before editing code or state, the team needs a record sufficient to reconstruct what happened.

An emergency change record should include:

- Related incident ID or ticket.
- Resource ID, name, environment, account, and deployment region.
- Implementer and role used.
- Start and end timestamps of the action.
- Value or configuration before the change.
- Value or configuration after the change.
- Technical reason and symptoms addressed.
- Commands, API calls, or console actions used, if safely storable.
- Post-change observations: health checks, metrics, logs, or business checks.
- Approver or post-incident verifier.
- Expiration of the temporary change and person responsible for reverting.

Never write plaintext secrets, tokens, or private keys into tickets, logs, or PR descriptions. For credentials, record the secret identifier, issuing system, and rotation workflow.

If the platform has audit logs, link API events to the incident record. Audit logs help confirm who changed what and when; the operational record explains why the change was made.

## 5. Controlling Pipelines and Controllers Before Reconciling

Before running plan or apply, know which processes may continue modifying the resource.

Examples:

- An IaC pipeline may have a pending apply from an older pull request.
- A scheduled drift remediation job may automatically create or apply changes.
- A controller may continuously overwrite replica counts or runtime configuration.
- An autoscaler may adjust capacity based on load.
- Another operations team may be working on the same incident.

Coordination steps:

1. Notify the IaC-owning team of the incident status and affected resources.
2. Check if any apply or plan is running against the same state.
3. Pause or hold automated jobs at risk of reverting the emergency change, following approved operational controls.
4. Scope automation restrictions only to affected resources or environments; avoid disabling more broadly than necessary.
5. Identify which controller owns runtime attributes.
6. Ensure no two concurrent applies write to the same state.

Terraform state locking helps prevent multiple Terraform processes from updating the same state simultaneously if the backend supports locking. It does not prevent someone from modifying a resource directly in the cloud, nor does it lock other controller systems. Thus, state locking is part of coordination, not a substitute for communication between teams.

Do not use state lock `force-unlock` just to bypass a process whose status is unknown. First verify whether the lock-holding process has finished and follow backend procedures.

## 6. Observing Actual State and Comparing with IaC State

Once an incident record is in place and related processes are controlled, the team gathers current state.

Distinguish:

- **Desired state:** the configuration approved by the team in IaC code.
- **IaC state:** the data the tool uses to track resources and platform identifiers.
- **Actual state:** the resources and attributes currently existing on the platform.

A direct change can make actual state differ from desired state. Once the provider observes the change, local or remote state can be refreshed during a plan. However, the team must still make the operational decision: keep, revert, or keep temporarily.

With Terraform, you can generate a plan aimed only at updating state with observed information:

~~~bash
terraform plan -refresh-only
~~~

A refresh-only plan shows the state and output updates Terraform expects to record from current resources. It does not modify cloud resources to match code.

If the team decides to accept the modified actual state into state, review and apply the refresh-only plan per procedure. If the team decides to revert the change, a normal plan after evaluation will show the actions needed to return the resource to declared configuration.

Keep in mind:

- Refresh-only updates how Terraform records resources; it does not update configuration files.
- A normal plan may still propose changes so actual state matches desired state in code.
- If the provider cannot read an attribute or the API returns inconsistent data, observed results may be incomplete.
- Do not use refresh-skipping modes to hide drift during incident handling.
- Do not delete state to force the tool to recreate resources.

## 7. Deciding Whether to Keep or Revert Changes

This is the most important step after understanding actual state.

### Keeping the Change as the New Desired State

If the incident proved the old configuration is no longer suitable, the team may decide to keep the change.

For example, a database was scaled up to restore service, and post-incident review shows the new capacity is needed long-term.

Workflow:

1. Record the decision and reason in the incident record.
2. Update the corresponding IaC variables, resources, or modules.
3. Add necessary tests and policies.
4. Create a pull request linked to the incident.
5. Generate a plan to verify the new configuration introduces no unexpected changes.
6. Review and approve.
7. Apply through the standard pipeline.
8. Verify the next plan proposes no unintended changes.

If direct changes in the cloud already set the resource to the new value, a plan after updating code may no longer need to modify the resource. That still needs verification against the provider and current state.

### Reverting to the Approved State

If the change was only a temporary fix and recovery conditions have stabilized, the team can return the resource to standard configuration.

For example, an emergency SSH rule was opened to resolve an incident. Once standard administrative access works, the team confirms the temporary rule can be closed.

Workflow:

1. Check that the alternative path is ready.
2. Confirm no active sessions or tasks depend on the temporary rule.
3. Generate a plan to close the rule or restore old attributes.
4. Review impact and verify it does not drop needed access paths.
5. Apply via an authorized pipeline.
6. Check connectivity, logs, and security posture after reverting.
7. Close the incident task and record the rollback timestamp.

### Keeping Temporarily with a Clear Expiration

Some changes cannot be reverted immediately. For example, the team needs to keep a larger database size until query optimization is completed.

In this case, clearly document:

- Reason for keeping temporarily.
- Current value and final target value.
- Conditions allowing rollback.
- Expiration or re-evaluation date.
- Accountable owner.
- Alerts or reminder tickets when approaching expiration.

If IaC still declares the old value, a normal plan may immediately propose reverting. The team must control pipelines or update configuration temporarily under review to avoid an automated apply removing a still-needed measure. Every exception must have an expiration and an exit path.

## 8. Updating IaC Code to Reflect Approved Decisions

When deciding to keep a change, IaC code must become the source expressing the new state.

Areas that may need updating:

- Variable values or per-environment configuration files.
- Resource attributes.
- Inputs/outputs between modules.
- Security policies and rules.
- Autoscaling or controller configurations.
- Image, package, or module versions.
- Operational documentation and tests.
- Backup, retention, and alerting configurations if the change increases risk.

Do not put one-off or incident-specific values into shared module defaults if other environments do not need them. Prefer passing explicitly named and scoped inputs.

For example, if production database capacity is adjusted long-term, update the per-environment variable:

~~~hcl
variable "database_instance_class" {
  description = "Database instance size per environment"
  type        = string
}

resource "aws_db_instance" "primary" {
  identifier     = "orders-production"
  instance_class = var.database_instance_class
}
~~~

Actual variable values are managed in production configuration and must be reviewed. Do not put sensitive data in regular variables or committed files if policy requires a secret manager.

The pull request should state:

- Incident ID.
- Out-of-band IaC changes made.
- Decision to keep, revert, or keep temporarily.
- Updated files and resources.
- Expected impact on state and infrastructure.
- Test, validate, and plan results.
- Reviewer and expiration conditions if it is a temporary exception.

## 9. Handling Resources Created Manually Outside IaC

Another scenario is when an operator creates a new resource directly on the platform to restore service. In that case, the resource is not yet managed in state.

Before importing, determine:

- Does the resource need to exist long-term?
- Is there already an IaC resource managing the same function?
- Does the new resource duplicate or conflict with another resource?
- What will its logical address in configuration be?
- Are critical attributes and dependencies described yet?
- Can it be imported without triggering unexpected changes or replacements?

Terraform supports `import` blocks to declare an existing resource to bring into state:

~~~hcl
import {
  to = aws_instance.recovered
  id = "i-0123456789abcdef0"
}

resource "aws_instance" "recovered" {
  ami           = var.recovered_ami_id
  instance_type = var.recovered_instance_type
}
~~~

This is an illustrative example. The resource block must describe attributes matching the existing object and provider schema. After importing, generate a plan to see what Terraform wants to modify. Do not assume import automatically produces a complete configuration or guarantees a plan with no changes.

If the resource is only a temporary measure and will be torn down, the team may not need to put it into long-term state. However, ownership, dependencies, expiration, and teardown procedures must still be recorded to avoid orphaned resources.

## 10. Handling Manually Replaced Resources

During an incident, an operator may delete a failed instance and create another via the console. State may still record the old instance's ID.

Determine how the provider and IaC tool recognize the new resource:

- If the old resource is gone and the new resource is unmanaged, you may need to import the new resource into the appropriate address.
- If the tool already detected the old resource is gone and configuration requires creating one, the plan may propose create.
- If the resource was replaced with one at a different logical address, decide whether to move the state address or manage it as a new resource.
- If the new resource is part of an autoscaling group or controller, identify which controller owns the instance.

Do not edit state manually without understanding resource mappings and dependencies. Prefer tool-supported import/move commands or blocks, store state backups per procedure, and review the plan before applying.

## 11. Verifying Plans After Code and State Updates

After the team has recorded actual state and updated code per the decision, generate a new plan to verify.

Example:

~~~bash
terraform fmt -check -recursive
terraform init -lockfile=readonly
terraform validate
terraform plan
~~~

These steps serve different purposes:

- Format check confirms formatting.
- Init downloads dependencies per locked selections.
- Validate checks configuration syntax and semantics.
- Plan compares configuration, state, and provider-read information to compute actions.

When reviewing the plan, check:

- Are any resources destroyed or replaced?
- Are any attributes being reverted unexpectedly?
- Are any new resources unimported or missing from code?
- Did any dependencies change order or outputs?
- Are there changes to permissions, networking, or data outside incident scope?
- Does the plan accurately reflect the recorded keep or revert decision?

If the plan still proposes unexpected changes, stop before applying and determine the cause. Code might not yet reflect actual state, state might not be synchronized, the provider might not read enough attributes, or another controller might still be changing the resource.

Do not use an old saved plan from before the incident to apply after infrastructure has changed. Plans must be regenerated from current state and re-reviewed.

## 12. Coordinating Between IaC and Controllers/Autoscalers

Not every change outside an IaC run is drift for Terraform to fix. Some attributes are assigned to dedicated controllers.

For example, Kubernetes Horizontal Pod Autoscaler (HPA) adjusts replica counts based on load. If Terraform continuously forces replica count to a fixed value while HPA controls that field, the two controllers can overwrite each other.

After an incident, clarify:

- IaC manages the cluster, node pools, policies, and HPA configuration.
- HPA manages runtime replica counts within min/max limits.
- Other controllers manage rollouts or workload status.
- Operators only make direct changes under break-glass procedures and clearly document scope.

If an emergency change adjusted an attribute managed by a controller, inspect the controller's desired state and corresponding configuration source. Do not force runtime values into an IaC module if that module does not own the field.

## 13. Workflow for Closing Out Emergency Changes

A post-incident workflow can be structured as follows:

~~~mermaid
flowchart TD
    A["Execute break-glass change"] --> B["Record incident, resource, before/after"]
    B --> C["Stabilize service and verify"]
    C --> D["Notify IaC owner"]
    D --> E["Control related pipelines/controllers"]
    E --> F["Observe actual state and state"]
    F --> G{"Operational decision"}
    G -- "Keep long-term" --> H["Update IaC code and policy"]
    G -- "Revert" --> I["Create plan to restore configuration"]
    G -- "Keep temporarily" --> J["Set expiration and exit criteria"]
    H --> K["Validate, plan, review"]
    I --> K
    J --> K
    K --> L["Apply with approved permissions"]
    L --> M["Verify and update incident record"]
    M --> N["Close exception and restore standard pipeline"]
~~~

A close-out checklist:

1. Is the service stable according to incident criteria?
2. Have all out-of-band IaC changes been recorded?
3. Have resource and attribute owners been identified?
4. Could any automation unexpectedly revert the change?
5. Has a decision been made to keep, revert, or keep temporarily?
6. Do IaC code and state reflect that decision?
7. Have manually created resources been imported or scheduled for teardown?
8. Has the new plan been reviewed?
9. Does apply use the correct permissions and environment?
10. Have health checks, logs, metrics, and business checks confirmed the result?
11. Does any temporary exception have an owner and expiration?
12. Does the incident record store evidence and decisions?

## 14. Comprehensive Example: Scaling a Database During a High-Load Incident

Suppose a production database becomes overloaded. The on-call engineer increases the instance class directly via the cloud console to restore query processing capacity. The service stabilizes, while IaC code still declares the old instance class.

**Phase 1 — Response**

The on-call engineer links the action to the incident ID, records old and new classes, timestamp, reason, and before/after metrics. The team checks the database, application connections, and query latency.

**Phase 2 — Evaluation**

The database team and IaC team determine whether the new change is a long-term need. If keeping the new class, the owner updates the production variable in the repository. If only needed during peak hours, the team sets an expiration and criteria to scale back to the old class.

**Phase 3 — State Reconciliation**

Terraform reads actual state via the provider. The team can generate a refresh-only plan to see how state needs updating. If accepting current state into state, review and apply refresh-only per workflow. This step does not change the database class in the cloud.

**Phase 4 — Code Update and Plan**

A pull request updates the instance class variable per the approved decision. The pipeline runs format, init, validate, and plan. Reviewers confirm the plan does not propose replacing the database, deleting snapshots, or making unintended network changes.

**Phase 5 — Completion**

Apply through the standard pipeline if needed, verify the next plan has no unwanted drift, verify metrics, and close the incident task. If the change is temporary, create a task with an owner and rollback deadline.

This example shows that synchronizing state and updating code are two separate activities. State records what exists; code expresses what the team decides to maintain.

## 15. Common Mistakes

**Running apply right after the incident ends.** Pipelines may revert emergency measures or delete newly created resources. Classify and review changes first.

**Treating every out-of-band IaC change as unauthorized.** Some break-glass changes are necessary to restore service. Record, evaluate, and bring them back into managed workflows after the incident.

**Updating only state without updating code.** State may reflect actual state, yet the next plan still points toward the old configuration in the repository.

**Updating only code without checking state and actual state.** New resources or changed IDs may not be tracked properly. Plans may propose duplicates or replacements.

**Using refresh-only to fix infrastructure.** Refresh-only updates state from provider-read data; it does not modify cloud resources to match code.

**Importing resources without checking configuration.** Import links a resource to a state address but does not auto-generate a complete desired configuration. Write matching resource blocks and review plans.

**Forgetting expiration on temporary changes.** Emergency open rules or temporary capacity boosts can persist longer than intended without an owner and deadline.

**Allowing multiple controllers to manage one attribute.** Terraform, autoscalers, and controllers can continuously overwrite each other. Assign one authoritative source per field.

**Confusing state locking with cloud change locking.** State locks do not stop console users or other systems from modifying resources directly.

**Closing the incident without verification.** The service may have recovered temporarily while IaC, state, policies, or dependencies remain out of sync.

## 16. Self-Check Questions

After an emergency change outside IaC, try answering:

- Which resource changed and which incident explains that change?
- Who made it, with what permissions, and at what time?
- Where are before-and-after values stored?
- Is the change temporary, permanent, or owned by a controller?
- Which pipelines or controllers could revert it?
- Where do desired state, IaC state, and actual state currently differ?
- When should refresh-only be used and what part does it change?
- Do manually created resources need importing?
- Which variables, resources, or modules in IaC code need updating?
- Does the new plan contain unexpected replace or destroy actions?
- Who approved and who is responsible for reverting the exception?
- Which checks confirm that the service and configuration have stabilized?

Coordinating after emergency changes is part of configuration drift management. Teams need to preserve evidence, understand actual state, decide desired state, synchronize state and IaC code, and verify with plans and runtime checks. When exceptions have clear owners, expirations, and close-out workflows, organizations can respond rapidly while maintaining consistent, auditable infrastructure.