# Direct Changes Overwritten by Configuration Management or GitOps Tools

In the `DEVOPS_INTERNAL_DEVELOPER_PLATFORM` module, an Internal Developer Platform (IDP) helps developers create services, provision resources, and deploy via standardized paths. These capabilities typically rely on Infrastructure as Code (IaC), configuration management tools, Kubernetes controllers, and GitOps to keep environments in a declared state. A common incident occurs when an engineer modifies a resource directly via a cloud console, `kubectl`, or an admin UI, only for an automated tool to overwrite that change afterward.

For example, a developer scales up deployment replicas to absorb a traffic spike. Minutes later, the GitOps controller detects that live state diverges from the manifest in Git and reverts replicas back to the declared count. An engineer edits a security group to restore connectivity, yet the next configuration management run removes that rule. An operator patches an environment variable directly inside the cluster to mitigate a bug, while the next pipeline run redeploys the old configuration. From the human actor's perspective, the edit succeeded; from the control system's perspective, it was drift needing correction back to desired state.

This is not necessarily a tool bug. The tool is executing declarative reconciliation as designed: the state declared in the authoritative source is desired state, and the controller works to converge live systems toward it. Incidents typically arise because edits happen outside the configuration-owning workflow, fail to update the source of truth, or stem from misunderstanding which fields controllers manage.

The IDP should help developers modify resources through the proper workflow, clarify authoritative configuration sources, and support break-glass during incidents. When an emergency change must be made directly, the system must record, evaluate, and sync that change back into the source of truth before the reconciler reverts it.

## 1. Understanding Desired State, Observed State, and Reconciliation

In declarative systems, operators describe desired state. Configuration management tools or controllers collect live observed state, compare the two, and execute actions to reduce differences.

Key concepts:

- **Desired state:** configuration declared in Git, IaC, manifests, policies, or configuration repositories.
- **Observed state:** configuration and behavior currently live in a provider, cluster, or host.
- **Drift:** divergence between desired state and observed state across managed fields.
- **Reconciliation:** the process of comparing and driving observed state toward desired state.
- **Source of truth:** the source recognized by the organization as authoritative for defining a configuration.
- **Reconciler/controller:** the component monitoring and applying changes to preserve desired state.

A general loop:

~~~mermaid
flowchart TD
    G[Desired state in Git or IaC] --> R[Reconciler]
    L[Live observed state] --> R
    R --> C{States match?}
    C -->|Yes| S[Keep monitoring]
    C -->|No| A[Apply corrective change]
    A --> L
    S --> G
~~~

Reconciliation may run continuously, on a schedule, or on triggers. The goal is not freezing every field immutably; the goal is ensuring managed fields remain aligned with the declared contract.

## 2. Why Direct Changes Get Overwritten

When someone alters a live resource without updating desired state, the system holds two conflicting truths:

- The operator wants the new state.
- The repository or configuration definition still describes the old state.

Reconcilers generally treat desired state as authoritative. Upon detecting drift, they may restore the old configuration.

Direct actions that frequently cause this:

- Editing replicas, images, or environment variables with `kubectl`.
- Modifying firewall rules or security groups in the cloud console.
- Changing VM packages/configurations over SSH.
- Editing DNS records directly in a provider UI.
- Creating or deleting resources outside IaC.
- Changing RBAC, network policies, or admission policies inside a cluster.
- Modifying database configs without updating migration/config repositories.
- Editing secrets directly in a secret manager when secrets sync from another source.

The manual change might survive seconds, minutes, or longer depending on reconciliation frequency. Once overwritten, the engineer may repeat the edit, triggering a tug-of-war between manual changes and the controller.

## 3. Distinguishing How Configuration Management Tools Operate

Not every tool reconciles the same way. When investigating an incident, identify which tool owns the resource and which triggers reapply configuration.

| Mechanism | Typical Model | When Direct Changes Can Be Overwritten |
|---|---|---|
| GitOps controller | Watches Git and continuously compares live state | When the controller syncs or self-heals |
| Configuration management agent | Applies desired config on schedule or agent run | When the agent reruns or gets triggered |
| Terraform/IaC pipeline | Compares state/config and applies on pipeline runs | When the next `plan`/`apply` reapplies code config |
| Kubernetes operator | Watches custom resources and manages child objects | When the controller reconciles operator-owned resources |
| Helm release management | Release values/rendered manifests are managed inputs | When upgrades/rollbacks/reconciliation apply manifests |
| Image/build pipeline | Builds artifacts from pinned source and config | When new deployments swap images or runtime config |
| Secret/config sync controller | Syncs data from external sources | When the next sync overwrites target values |

Terraform typically does not continuously revert resources simply because drift exists; standard behavior detects drift during `plan`/`refresh` or overwrites it on the next `apply`. If an organization runs scheduled `plan`/`apply` jobs or other automation, direct edits can still be reverted. Verify exact schedules and triggers rather than assuming every IaC tool acts like a continuous controller.

## 4. Distinguishing Drift from Valid Unmanaged Changes

Not every difference between desired and observed state is a violation. Some fields are provider-generated, controller-managed, or dynamically tuned at runtime.

Examples:

- The `status` field of Kubernetes objects updated by controllers.
- Replica counts adjusted by a Horizontal Pod Autoscaler.
- Provider-added metadata or identifiers.
- Controllers updating fields they own.
- Resources dynamically provisioned by autoscalers.
- Fields explicitly marked ignore or externally managed by design.

Know which fields belong to whom. If GitOps and an autoscaler both try to manage replicas, they will fight continuously. If Terraform manages a resource while another controller manages one attribute, define ownership boundaries and configure ignore/change-detection rules appropriately.

Drift should only be evaluated on fields covered by the authoritative source's management contract. Ignoring differences arbitrarily hides dangerous changes; managing every field simultaneously creates controller conflicts.

## 5. Symptoms of an Overwrite Incident

An incident caused by reconciliation overwriting direct edits typically exhibits:

- A direct edit succeeds, then reverts to its previous value.
- A resource oscillates back and forth between two configs.
- Events or audit logs show a controller/service account applying updates.
- GitOps dashboards report `OutOfSync` or self-heal events.
- Configuration management logs record agents reapplying resources.
- Terraform plans show changes slated to revert on the next apply.
- Pod restarts or rollouts occur right after a sync.
- Network rules or IAM policies vanish after a maintenance run.
- Temporary fixes keep getting undone periodically.

Do not conclude based solely on timing coincidence. Cross-check audit logs, controller logs, Git commits, pipeline runs, resource versions, and live update timestamps.

## 6. Typical IDP Scenario

A developer deploys a new service via a golden path. The Deployment is declared in Git with two replicas. During a traffic surge, an on-call engineer runs:

~~~bash
kubectl scale deployment/orders-api --replicas=6 -n production
~~~

The command succeeds and pods scale up. Yet the GitOps controller continues watching the repository manifest specifying `replicas: 2`. On the next sync, the controller scales the deployment back down to two replicas.

Consequences may include:

- Added capacity lasts only briefly.
- Load stays high and the service starves for replicas again.
- The on-call engineer repeats the scale command.
- The controller keeps overwriting it.
- Audit logs record repeated flip-flopping updates.
- The team wastes time fighting symptoms instead of fixing desired state or autoscaling policies.

The root issue is not `kubectl` syntax. Replicas are managed by GitOps; direct changes were never reflected in the authoritative source.

Proper handling is confirming the capacity target, updating the manifest or autoscaling policy in the managed repository, reviewing via emergency change path if needed, and letting the controller reconcile from the updated source.

## 7. Impact on Reliability and Operational Safety

Overwritten manual changes can impact multiple dimensions:

- **Availability:** outage mitigation configs get reversed, keeping the service broken.
- **Security:** temporary protective rules get deleted, or revoked access returns from legacy config.
- **Data integrity:** storage, backup, or database edits fail to stick.
- **Capacity:** replicas, quotas, or autoscaling thresholds snap back to insufficient values.
- **Networking:** routes or firewall rules revert, severing connectivity.
- **Cost:** manually created resources sit outside inventory and escape cleanup.
- **Auditability:** unclear which changes were approved, who acted, and which config is authoritative.
- **Developer experience:** users see commands succeed while state fails to persist.

The gravest impacts happen when direct edits serve as incident mitigations without syncing the new configuration back into the source of truth.

## 8. Find the Authoritative Source Before Fixing

When a change gets overwritten, the first step is identifying which source manages the resource and field.

Check:

1. Service catalog for owner and related platform capabilities.
2. Corresponding IaC/GitOps or configuration management repository.
3. Resource annotations/labels indicating controller or release owner.
4. Pipelines and latest commits that applied configuration.
5. Controllers/operators watching the resource.
6. Field ownership if supported by the system.
7. Provider/cluster audit logs.
8. Active change and exception processes.

One resource can be managed across layers. For instance, Terraform creates the cluster, GitOps manages namespaces and workloads, an operator manages database custom resources, and an autoscaler manages replicas. Pinpoint the exact owner of the overwritten field rather than guessing a repository with a similar service name.

If the source of truth cannot be found, stop repeating direct edits. Preserve evidence, identify the owner, and pause non-emergency changes until decided.

## 9. Reading Audit Trails to Identify the Overwriting Actor

To find what overwrote the change, gather:

- Resource ID and namespace/account/project.
- Modified field.
- Before and after values.
- Timestamp of manual update.
- Actor or service account performing the overwrite.
- Controller/pipeline execution ID.
- Applied Git commit or configuration version.
- Resource version/ETag if available.
- Correlation ID or operation ID.

In Kubernetes, `managedFields` helps identify which field manager owns specific fields. Audit logs reveal which user or service account sent the request. In cloud providers, activity logs typically record principals and API operations. In configuration management, inspect agent runs, job IDs, and configuration revisions.

Never infer the actor solely from a display name shown in the portal. A platform workflow may execute API calls under a workload identity; audits must link the original request to the service account and operation ID.

## 10. Determine Why the Manual Change Was Made

Investigations should ask not only who made the change, but why they felt forced to act directly.

Common causes:

- The IDP lacks a workflow for that need.
- Golden paths omit needed configuration options.
- Developers do not know the manifest repository or owner.
- Approval processes move too slowly during incidents.
- Runbooks prescribe direct commands without mentioning the source of truth.
- Operators do not realize the resource is GitOps-managed.
- Access to Git or pipelines is missing.
- Reconcilers fail to surface sync status or revert reasons.
- Multiple sources contest the same field.
- Configuration drift persists silently with no alerts.

Forbidding `kubectl` or consoles without providing a viable change path drives users toward workarounds or control bypasses. Improve self-service paths and emergency change procedures.

## 11. Incident Response Procedure When Changes Are Overwritten

During an incident, prioritize restoring service while avoiding further conflicting edits.

Procedure:

1. Identify affected service, resource, environment, and user impact.
2. Gather audit logs, controller events, and current configuration.
3. Identify the authoritative source and field owner.
4. Halt repeated direct edits that keep getting overwritten.
5. Evaluate the desired change and its risks.
6. Pick the right emergency change path.
7. Update the source of truth or apply a controlled override mechanism.
8. Review/approve per incident policy.
9. Let the reconciler apply the new state.
10. Verify live state and health post-reconcile.
11. Monitor to confirm it does not revert again.
12. Document timeline, decisions, and action items.

During an outage, the incident commander decides mitigations and coordinates owners. Never reflexively disable an entire reconciler; doing so can block security fixes or other valid changes.

## 12. Updating the Source of Truth via the Standard Path

Standard changes should begin at the authoritative source:

1. Locate the repository or configuration definition owning the resource.
2. Open a change per the review workflow.
3. Modify the required fields.
4. Run validation, policy checks, and plan/diff.
5. Review impact and dependencies.
6. Merge or approve per authority.
7. Let the pipeline/controller apply the configuration.
8. Verify observed state.
9. Update catalog/operation status if needed.
10. Record outcomes and link the change to the resource.

With GitOps, commit to the managed branch and let the controller sync. With Terraform, update HCL/modules/variables and execute plan/apply through the pipeline. With configuration management, update role/playbook/state repositories and trigger jobs per process. With Kubernetes operators, edit custom resources or operator-owned config rather than patching child resources directly.

The standard path must be fast enough for routine changes. If small tweaks require excessive manual steps, the platform team should expose controlled parameters or workflows.

## 13. Break-Glass: Controlled Emergency Changes

Some incidents demand direct edits because the standard path is unready or unreachable. Break-glass is an approved emergency mechanism for those cases.

A break-glass procedure should define:

- Who is authorized to activate it.
- Usage criteria and severity levels.
- Minimal permission scope and duration.
- How reason, actor, and resource are logged.
- How incident commanders and owners are notified.
- How reconcilers are prevented from reverting during the needed window.
- How changes are reconciled back into the source of truth.
- How emergency privileges are revoked.
- How post-incident reviews run.

Break-glass must never be a shared admin account or an open-ended exception. Emergency access must be scoped to a person/identity, resource scope, and time window with full auditing.

## 14. Do Not Disable Reconcilers Without Understanding Blast Radius

Disabling a GitOps controller, configuration agent, or policy controller stops overwrites temporarily, yet also disables convergence for other valid changes.

Before pausing or suspending a controller, confirm:

- Which resources does the controller manage?
- How many services/teams depend on it?
- Are security/policy updates queued to apply?
- Do other controllers share management of the resource?
- Will pausing break health monitoring or cleanup?
- Are there a TTL and owner for the pause state?
- How will you resume and inspect drift afterward?

If pausing is necessary, pause only the specific authorized application/resource scope with an incident owner and expiration. Never shut down a cluster-wide or org-wide controller when a single deployment needs an emergency change.

## 15. Using Time-Bounded Emergency Overlays or Overrides

Some systems support time-bounded overlays, patches, or overrides to apply emergency edits without altering base configs immediately. This requires explicit governance.

An override record should contain:

- Overridden resource and field.
- Desired value.
- Reason and incident/change reference.
- Owner and approver.
- `CreatedAt` and `expiresAt`.
- Reconciliation behavior.
- Source-of-truth update task.
- Override removal criteria.

Conceptual configuration example:

~~~yaml
emergencyOverride:
  resource: deployment/orders-api
  field: spec.replicas
  value: 6
  reason: incident-capacity-mitigation
  owner: team-commerce-oncall
  approval: change-incident-482
  expiresAt: "2026-12-01T14:00:00Z"
  sourceUpdateRequired: true
~~~

This example is illustrative, not a standard schema for a specific tool. Overrides must be supported by the controller or workflow; never invent arbitrary annotations if the reconciler ignores those semantics.

## 16. Bringing Emergency Changes Back into Git or IaC

Once direct mitigation stabilizes the service, sync the changes into the source of truth.

Steps:

1. Export or capture live configuration post-mitigation.
2. Compare against current desired state.
3. Extract only fields that should persist.
4. Translate changes into a commit or IaC update.
5. Inspect diffs to avoid committing ephemeral runtime fields.
6. Run policy, security, and compatibility checks.
7. Review under emergency change rules.
8. Merge/apply.
9. Let the reconciler reapply from the updated source.
10. Confirm observed state matches desired state.
11. Close the override or pause.
12. Link incident, commit, operation, and resource.

Never paste raw live YAML or provider exports blindly into a repository. Exports can include dynamic fields, credential references, status blocks, or controller-owned values. Commit only fields owned by the manifest.

## 17. Managing Field Ownership Across Multiple Controllers

One resource can be touched by several controllers or automations. Prevent two systems from writing conflicting desired values to the same field.

Examples:

- GitOps manages replica count.
- HPA also adjusts replicas.
- Another deployment tool patches the image.
- An operator manages fields on child resources.
- Platform workflows update annotations or labels.

Establish clear field ownership:

| Field / Field Group | Potential Appropriate Owner |
|---|---|
| Application image/version | Release pipeline or GitOps |
| Static resource requests/limits | Workload manifest owner |
| Dynamic replica count | HPA/autoscaler when configured |
| Application labels/annotations | Platform convention or service owner per schema |
| Runtime status | Kubernetes/controller |
| Cloud resource identity | Provider/controller |
| Secret value | Secret manager; workload holds references only |
| Service metadata | Service catalog owner per field-level contract |

Kubernetes server-side apply tracks field managers owning specific fields. When multiple managers modify the same field, conflicts or forced ownership transfers can occur. Never treat force-apply as a default; determine the rightful manager and the reason for transferring ownership.

## 18. Distinguishing Sources of Truth by Resource Type

Not all data belongs in a single repository.

Examples:

- IaC repositories may be the source for cloud networks and managed databases.
- GitOps repositories may be the source for Kubernetes workloads.
- Secret managers are the authoritative source for secret values.
- Service catalogs are the source for ownership and business metadata.
- Identity providers are the source for group memberships.
- Database migration repositories are the source for schema evolution.
- Provider inventories are the source for observed resource identifiers.

One resource may draw different fields from different sources. Define ownership at the field or domain level instead of assigning one source of truth to an entire object.

If the IDP displays owners from the catalog while users edit tags in the cloud console, the two can diverge. Define which field is authoritative and whether tags mirror the catalog or vice versa.

## 19. Alerting on Drift Before Reconcilers Overwrite

Drift detection provides a window to catch out-of-band edits before they are silently reverted.

A useful workflow:

- Collect desired and observed state.
- Normalize managed fields.
- Identify the actor or change source if available.
- Classify drift as expected, approved, emergency, or unauthorized.
- Raise alerts/findings by severity.
- Notify resource and controller owners.
- Let owners either update the source of truth or confirm reverting the edit.
- Track until drift resolves.

With GitOps, monitor `OutOfSync` state and diffs. With Terraform, scheduled plans detect drift; review plans before applying. With configuration management, agent reports highlight altered or non-convergent configs.

Not all drift warrants paging on-call. Minor metadata drift can be informational; IAM, network exposure, or encryption drift needs higher priority.

## 20. Designing the IDP So Developers Use the Right Change Path

The IDP must offer convenient change workflows so users are not tempted to open cloud consoles or patch clusters directly.

Capabilities may include:

- Validated forms/APIs to adjust resource profiles.
- Capacity scaling workflows with quota checks.
- Network policy change requests with approvals.
- Secret rotation workflows integrated with the secret manager.
- Versioned templates and IaC modules.
- Auto-generated pull requests with diffs and policy results.
- Plan previews prior to apply.
- Operation statuses and audit links.
- Rollback or forward-fix procedures.

For example, instead of letting developers run `kubectl scale`, the portal can offer a "Temporary capacity boost" action with expiry, reason, and owner. The workflow updates desired state or creates a managed autoscaling override. When expired, the override clears and state is verified.

Self-service does not mean anyone can edit any field. It delivers approved, contracted changes bounded by role.

## 21. Distinguishing Config Changes from Ephemeral Operational Actions

Some actions should not be modeled as permanent configuration:

- Restarting a pod to recover a wedged process.
- Draining a node before maintenance.
- Cordoning a node during investigation.
- Temporary scaling during an incident.
- Failing over a database per runbook.
- Emergency credential revocation.
- Disabling traffic to an endpoint.

These can be time-bounded operational actions or state transitions rather than permanent desired configuration. The IDP must separate permitted direct operational actions from configuration changes requiring source-of-truth updates.

For example, a pod restart can be executed by a controller without modifying manifests. Changing replica counts or image tags is a config change that must pass through the managed source. Boundaries depend on architecture and field ownership.

## 22. Recovering from Repeated Overwrites

If a manual edit has been reverted multiple times, break the loop and recover systematically:

1. Assign an incident owner.
2. Identify the overwriting controller.
3. Confirm the desired value and why it is needed.
4. Stop repeated direct edits.
5. Update desired state or apply a supported override.
6. Verify policies and approvals.
7. Trigger one controlled reconciliation.
8. Verify observed state and service health.
9. Monitor across at least one reconciliation cycle.
10. Revoke overrides or emergency access.
11. Document root cause and update runbooks.

If legacy configuration is causing an active outage, prioritize mitigation—yet every mitigation needs an accountable owner, expiry, and source-of-truth sync step. Never let an emergency state become permanently unmanaged configuration.

## 23. Testing Reconciliation Before Rollout

Changes to the IDP or controllers should be tested to avoid overwrite loops.

Recommended tests:

- Introduce manual drift on managed fields and confirm the controller reverts properly.
- Update via the source of truth and confirm the controller keeps the new value.
- Modify fields owned by another controller and confirm zero contention.
- Simulate controller outage and resume.
- Test Git reverts/rollbacks.
- Test IaC plans when live state diverges from code.
- Test TTL-based overrides and expirations.
- Test conflicts across field managers.
- Test actor auditing and correlation.
- Test owner notifications on drift.
- Test policies blocking unauthorized edits.
- Test recovery once the source of truth updates.

Verify behavior during controller downtime too. An edit might survive temporarily while the controller is offline, only to revert the moment the controller recovers—a key scenario for incident drills.

## 24. Runbook for Direct Changes and GitOps Reconciliation

Runbooks should help on-call engineers act without hunting for the source of truth mid-incident.

A runbook needs:

- How to identify which controller manages a resource.
- How to locate the repository and owner.
- How to inspect desired/observed diffs.
- How to view controller events and audit logs.
- How to determine field ownership.
- Emergency change paths and break-glass criteria.
- How to update Git/IaC.
- How to pause/resume controllers where allowed.
- How to verify reconciliation and health.
- How to revoke emergency permissions.
- Integration contacts/escalations.
- Explicit actions not to take.

Test runbooks periodically. If a runbook still tells engineers to patch directly without updating the source of truth, the runbook itself perpetuates the anti-pattern.

## 25. Team Roles During Incident Resolution

An incident involving manual drift may span multiple owners:

| Role | Responsibility |
|---|---|
| Service owner | Determine application impact and required config values |
| GitOps/config owner | Explain desired state, controllers, and reconciliation behavior |
| Infrastructure owner | Verify provider resources, networking, quotas, and audits |
| Platform capability owner | Provide change workflows, operation state, and developer context |
| Security/control owner | Assess emergency permissions, policies, and exceptions |
| Incident commander | Coordinate mitigation, communication, and escalation decisions |

The engineer who made the manual edit provides the reason, timestamp, and touched resources. The controller owner explains why the edit reverted. The service owner confirms desired state. One coordinator ensures changes land back in the source of truth before closing the incident.

## 26. Mistakes to Avoid

- **Repeating manual edits:** controllers keep reverting, creating a tug-of-war loop.
- **Disabling all reconcilers:** blocks security updates and other valid changes.
- **Skipping source-of-truth identification:** editing the wrong repository or layer.
- **Treating all drift as errors:** fields may belong to autoscalers or other controllers.
- **Ignoring audit trails:** remaining blind to which actor or automation overwrote the value.
- **Arbitrarily forcing field ownership:** creates conflicts or steals fields from other controllers.
- **Copying full live manifests into Git:** injects dynamic fields or sensitive values into config sources.
- **Using shared admin credentials for break-glass:** destroys attribution and blast-radius control.
- **Omitting expiry on overrides:** emergency configs linger unmanaged forever.
- **Updating Git without checking live state:** applies may fail or get overwritten elsewhere.
- **Skipping resume tests:** drift piles up during pauses and explodes upon resume.
- **Neglecting runbooks:** on-call keeps following the exact steps that caused the incident.

## 27. Criteria for Preventing Overwrite Incidents

A sound IDP and operating model should ensure:

- Every resource/field has a clear source of truth and owner.
- Catalog or inventory identifies the controller managing each resource.
- Desired state and observed state can be inspected and compared.
- Drift is classified by field ownership and severity.
- Developers have self-service workflows for common edits.
- Emergency changes have identity, scope, approval, and audit.
- Overrides carry expirations and source-of-truth sync tasks.
- GitOps/configuration management has alerts and runbooks.
- Controllers do not fight over fields with autoscalers/other operators.
- IaC plans/applies are reviewed via clear pipelines.
- Side effects carry operation IDs, correlation, and evidence.
- Rollbacks/reconciles are tested in safe environments.
- Incident reviews feed lessons into workflows, policies, and docs.

## 28. Quick On-Call Triage Checklist

When a direct edit is overwritten, confirm:

- Which resource changed?
- Which field snapped back to its old value?
- Who or which controller executed the later update?
- Which repository or system holds the source of truth?
- Which controller owns that field?
- Is the new change approved?
- Can the source of truth be updated right now?
- If break-glass is needed, what are the scope and expiry?
- Can the reconciler resume without unintended side effects?
- Does live state post-reconcile meet operational goals?
- Have overrides and emergency permissions been revoked?
- Are runbooks, audits, and incident records updated?

## 29. Criteria for a Durable Change

A change is complete when:

- Desired value and reason are confirmed.
- The right source of truth is updated.
- Applicable policies, reviews, and approvals are complete.
- The reconciler applied the new desired state.
- Observed state matches authoritative configuration.
- Service health and dependencies are verified.
- No controller is overwriting fields owned by another owner.
- Overrides or break-glass access have expired/been revoked.
- Audits link requester, approver, commit, and resource.
- Runbooks and documentation are updated if procedures shifted.

When direct edits are overwritten by configuration management or GitOps tools, the root issue is misalignment between operational action and authoritative sources. An IDP must clarify which owner controls each resource and field, provide workflows to update desired state, and support time-bounded break-glass for incidents. When every change flows back to its source of truth, reconcilers become reliable mechanisms for preserving state rather than systems constantly undoing operators' mitigation efforts.
