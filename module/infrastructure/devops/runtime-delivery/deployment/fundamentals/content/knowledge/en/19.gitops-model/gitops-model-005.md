# Detecting and Handling Drift Caused by Manual Changes

In the GitOps model, the desired state of the system is declared in Git, and a controller continuously brings the running environment back to that state. However, production can still be modified directly: an on-call engineer increases replicas with `kubectl`, edits an environment variable on a workload, changes ingress routing, adjusts autoscaler settings, or deletes a resource during an incident. These actions can be helpful in an emergency, but if they are not recorded in the declarative source, they create **configuration drift**—a discrepancy between the desired state and the actual state.

Drift is not merely a problem of "Git differs from the cluster." It can cause the next reconciliation cycle to overwrite an emergency adjustment, returning the system to the original failure, or delete a resource an operator just created. Conversely, if the controller neither detects nor corrects drift, production may continue running with an unreviewed, untested configuration lacking a clear change history.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, teams need an intentional process to detect, classify, and handle drift. That process must define which fields GitOps manages, which changes may exist temporarily, when to auto-reconcile, when approval is required, and how to bring emergency changes back into Git. The goal is to keep production state explainable, auditable, and reproducible.

## 1. Desired State, Live State, and Configuration Drift

GitOps starts from a desired state described through manifests, charts, templates, or declarative configuration in Git. Pipelines may render environment-specific configurations, and the controller applies them to the cluster or target system.

Three concepts must be distinguished:

- **Source state:** the configuration stored in Git, including the commit, branch/tag, and selected overlays or values.
- **Rendered desired state:** the final configuration after applying templates, variables, overlays, and policies for a specific environment.
- **Live state:** the resource state currently recorded by the API or target system.

Drift occurs when live state differs from rendered desired state in attributes that GitOps is responsible for managing.

For example, Git declares a Deployment with 3 replicas, yet an operator runs a direct scale command and the cluster now has 8 replicas. If the `replicas` field is managed by GitOps, this is drift. If `replicas` is intentionally delegated to a Horizontal Pod Autoscaler (HPA), live values changing with metrics may be expected behavior rather than drift needing correction.

Therefore, you cannot mechanically diff entire YAML files. You must know who owns each field and which fields are permitted to be controlled by another controller.

## 2. Why Do Manual Changes Happen?

Direct changes in an environment can stem from many causes:

- An on-call responder needs to increase capacity or temporarily disable a route during an incident.
- An engineer tweaks configuration to test a hypothesis.
- A non-GitOps pipeline updates the same resource.
- Another operator or controller modifies a field on its own.
- An admission webhook adds or modifies attributes when creating a resource.
- An autoscaler adjusts replicas or node counts.
- A cloud provider updates platform-managed fields.
- An admin tool modifies a resource without creating a Git commit.
- A manual adjustment is made while a migration or rollout is underway.

Not every change outside Git is a violation. Valid changes can come from specialized controllers or platform-generated fields. What matters is whether the change falls within the defined ownership contract and is recorded according to process.

## 3. Impact of Drift on Deployments

Undetected drift can lead to the following consequences:

- Production diverges from the reviewed and tested configuration.
- The next sync overwrites a hotfix or emergency adjustment.
- The controller recreates a resource that was manually deleted.
- Prune deletes a resource belonging to the managed inventory when it is no longer in desired state; resources created outside Git are only affected if the controller identifies them as within its management scope.
- Two controllers continuously overwrite the same field.
- Rollback or environment recreation yields results different from the running environment.
- An incident recurs because a direct fix was never recorded in Git.
- Audits cannot determine who changed configuration or why.
- Staging and production gradually diverge even though both supposedly run the same release.

A direct edit can restore service in minutes, but if it is not turned into a commit or intentionally reverted, it creates operational debt and makes future deployments unpredictable.

## 4. How Does a GitOps Controller Detect and Handle Drift?

A GitOps controller typically runs a reconciliation loop:

1. Read the configured source revision.
2. Render manifests or desired state for the environment.
3. Read live state from the target system.
4. Compare managed attributes.
5. Compute differences.
6. Depending on policy, alert, require approval, or apply changes.
7. Repeat periodically or upon receiving events.

This loop prevents state from depending on a single pipeline execution. If someone modifies a resource after sync, the controller can detect it on the next check.

~~~mermaid
flowchart TD
    A["Selected Git revision"] --> B["Render desired state"]
    B --> C["Read live state"]
    C --> D["Compare managed fields"]
    D --> E{"Drift present?"}
    E -->|No| F["Mark Synced / Healthy per policy"]
    E -->|Yes| G["Classify and record diff"]
    G --> H{"Handling policy"}
    H -->|Alert only| I["Alert and wait for responder"]
    H -->|Manual approval| J["Create review/sync request"]
    H -->|Auto reconcile| K["Apply desired state"]
    I --> L["Update Git or revert change"]
    J --> L
    K --> M["Verify live state after reconcile"]
    L --> B
    M --> D
~~~

State names and check timing vary across products. Some controllers detect drift via periodic polling, while others combine watch events with periodic resyncs. Do not assume manual changes are detected instantaneously; know the interval, latency, and refresh conditions of the tool in use.

## 5. Distinguishing Real Drift from Expected Differences

Comparing desired and live state can generate diffs that should not be overwritten. Some fields are managed automatically by the API server, admission controllers, or specialized controllers.

Examples:

- `metadata.resourceVersion`, `UID`, and creation timestamps are managed by the Kubernetes API server.
- `status` reflects observed state, not desired configuration.
- An HPA manages replica counts while GitOps manages the rest of the Deployment.
- A service mesh sidecar injector adds containers or annotations.
- A certificate controller updates secrets and certificate expiration fields.
- A specialized controller updates statuses or endpoints.
- A cloud provider assigns IP addresses or default values.
- A webhook normalizes configuration when resources are created.

Treating every difference as drift to overwrite can cause the controller to repeatedly revert fields another component needs to manage. This produces reconcile loops, false alerts, or broken operator behavior.

Clearly define:

- Which fields belong to GitOps.
- Which fields belong to other controllers.
- Which fields are generated by the API server.
- Which fields are allowed to differ within defined bounds.
- Which fields should trigger alerts without automatic correction.
- Which fields must never be changed manually.

Ignoring a diff must have a clear rationale and narrow scope. Never ignore an entire resource just because of a few dynamic fields.

## 6. Resource Ownership and Field Ownership

A system can have multiple controllers interacting with the same resource. To prevent contention, define ownership at both the resource level and the field level.

Example for a Deployment:

- GitOps manages image, command, environment variables, resource requests/limits, and the pod template.
- The HPA manages the replica count.
- Kubernetes manages `status` and system metadata.
- Admission webhooks may inject sidecars or security contexts according to policy.

If both GitOps and the HPA manage `replicas`, the controller may repeatedly force replicas to a value different from what the autoscaler wants. This is an ownership conflict, not simply an operation that needs syncing multiple times.

When using Kubernetes Server-Side Apply, `managedFields` helps show which manager owns each field. However, `managedFields` does not replace the organization's ownership contract; it is only technical data supporting investigation.

A practical rule is that every important field should have one clear owner. If ownership changes, update manifests, controller configuration, and operational procedures together.

## 7. Classifying Drift by Risk Level

Not all drift warrants the same response. Drift can be classified by impact and intent.

| Drift category | Example | Handling approach |
|---|---|---|
| Emergency operational drift | Scaling up replicas to reduce load | Allow temporarily within a time limit, record, and move the change into Git or revert |
| Unapproved configuration drift | Directly editing an image or command | High-severity alert, identify actor, and reconcile per policy |
| Drift from another controller | HPA modifying replicas | Fix ownership or intentionally ignore the specific field |
| Platform-induced drift | API server adding metadata | Exclude from comparison via standard mechanisms |
| Security drift | Expanding RBAC permissions, changing network policies | Prioritize handling, inspect audit logs, and restore approved policy |
| Data or stateful resource drift | Modifying a PVC, storage class, or database config | Assess data impact before reconciling |
| Unexpected drift from another pipeline | Another tool updating the same resource | Stop conflict, establish source of truth, and unify workflows |

Severity should consider scope, disruption potential, and data-loss risk. A replica change may be easy to reverse; a storage or access-permission change can carry far greater consequences.

## 8. Detection and Reconciliation Modes

Teams should choose a response mode suited to each environment and resource type.

### Alert-only

The controller detects drift and alerts without changing live state automatically. This mode fits when:

- The environment sees frequent emergency operations.
- Resources have hard-to-reverse side effects.
- The team is evaluating ownership or the safety of auto-heal.
- A change requires investigation before correction.

Alert-only does not mean ignoring drift. There must be alert recipients, a resolution SLA, and a way to record decisions.

### Manual approval

The controller displays the diff and waits for an authorized approver before syncing. This mode creates a checkpoint for production or high-risk changes.

Approvers should inspect:

- The Git revision and rendering source.
- Resources and fields that will change.
- Current live state.
- Expected impact.
- Whether pruning or restarts will occur.
- Whether data or traffic will be affected.

### Auto-reconcile

The controller automatically drives live state back to desired state upon detecting drift. This mode works well for stateless, reproducible configurations with clear ownership contracts.

Auto-reconcile fixes discrepancies quickly, but can overwrite an emergency adjustment not yet recorded in Git. For critical resources, define policies, stopping criteria, alerts, and break-glass procedures before enabling it.

### Conditional auto-reconcile

Some systems can auto-correct safe groups of fields while requiring approval or alerting only for high-risk fields. This approach fits resources containing multiple attribute groups with differing impact levels.

## 9. Detecting Drift with Explainable Diffs

An alert stating only "resource OutOfSync" is usually insufficient for responders to make decisions. Diffs should show:

- Which resource changed.
- Which namespace, cluster, or environment is affected.
- Which field differs from desired state.
- The desired value and live value.
- The Git revision used for comparison.
- Detection timestamp and actor if audit data is available.
- Which controller or manager might own the field.
- Whether the change triggers restarts, traffic shifts, pruning, or data impact.

Example:

~~~diff
spec:
  replicas:
-   3
+   8
~~~

This diff shows live replicas at 8 while desired state is 3. Before fixing it, verify whether `replicas` is owned by GitOps or managed by an HPA. If the responder scaled up to handle a traffic spike, immediate auto-sync could drop capacity while the incident is still active.

Diffs should be generated from the rendered desired state for the exact environment. Comparing unrendered template files against live state can lead to false conclusions by ignoring values, overlays, or environment variables.

## 10. Periodic vs. Event-Driven Detection

There are two common ways to detect drift:

- **Periodic comparison:** the controller periodically reads desired and live state and computes diffs.
- **Event-driven detection:** the system receives events when resources change and triggers checks.

Periodic comparison is straightforward and catches changes whose events might have been missed. Event-driven detection enables faster reactions but must handle duplicate, delayed, or dropped events.

A reliable design often combines both: events enable early detection, while periodic resync confirms final state. Tune intervals appropriately for API server load and urgency. Polling too frequently creates unnecessary pressure; polling too infrequently lets drift linger.

Measure the time from live-state modification to detection, from detection to decision, and from decision to completed reconciliation.

## 11. Workflow for Legitimate Manual Changes

During an incident, direct edits may be needed to mitigate impact faster than a normal Git review workflow. This is a break-glass operation.

A break-glass workflow should specify:

1. Reason and accountable person.
2. Scope of resources/fields permitted for change.
3. Expiration window or exit condition.
4. How before-and-after values are recorded.
5. Scoped emergency access permissions.
6. How to prevent the controller from overwriting during mitigation if necessary.
7. How to verify service health after the edit.
8. Steps to move the change into Git or revert it.
9. Audit records and post-incident review.

Do not disable the entire GitOps controller arbitrarily. If reconciliation must be paused temporarily, scope and duration must be explicit, with an owner and an expiration alert.

### Moving a Hotfix into Git

Once the system stabilizes:

- Compare live state against the current Git revision.
- Identify which changes need to be kept.
- Update manifests or values in the appropriate branch.
- Review the diff and run policy checks.
- Merge through the approval process.
- Confirm the controller reconciled to the new revision.
- Remove any temporary pause state or exceptions that were enabled.
- Link the incident, commit, and production change together.

If the hotfix is no longer needed, revert live state according to policy and verify the controller converges. Never leave a temporary change in place indefinitely just because the incident ended.

## 12. When Should Drift Be Fixed Automatically?

Auto-heal is suitable when the following conditions are met:

- Desired state has been reviewed and is trustworthy.
- The drifted field belongs to GitOps.
- The change is safely reversible or reproducible.
- No approved emergency operation is currently active.
- Reconciliation will not cause data loss or unacceptable disruption.
- The controller has proper permissions and auditing.
- There is a way to verify state after correction.

For example, a stateless ConfigMap edited outside Git can be restored automatically if the application can roll out safely. Conversely, auto-deleting a PVC or altering storage configuration should never be enabled just because the controller is capable of doing so.

Auto-heal must be tied to resource classes or field policies. Never flip a global "self-heal" flag without assessing the impact on each resource type.

## 13. Caution with Prune and Manually Deleted Resources

Prune deletes live resources that no longer appear in desired state or are no longer managed per policy. It can be a valid cleanup step, yet also a high-impact action.

There are two distinct cases:

- A resource is deleted manually while still present in Git: the controller can recreate the resource if policy permits.
- A resource is created manually and absent from Git: the controller may ignore it or prune it depending on ownership and prune policy configuration.

Exercise special caution with:

- PersistentVolumeClaims and PersistentVolumes.
- Databases, buckets, or storage holding data.
- Namespaces containing multiple applications.
- Secrets and certificates.
- Resources shared across multiple controllers.
- Resources with finalizers or unreleased dependencies.

Before enabling automatic pruning, verify inventory, ownership, deletion policies, finalizers, and backup mechanisms. You can require manual approval for stateful resources or exclude them from automatic pruning under specific rules.

## 14. Avoiding Conflicts Between GitOps and Autoscalers or Other Controllers

A common source of drift is multiple controllers writing the same field.

For example, a Git manifest declares `replicas: 3`. An HPA scales replicas to 7 under high CPU. If GitOps keeps enforcing desired `replicas: 3`, the HPA pushes back to 7. Both controllers may continuously overwrite each other or emit meaningless `OutOfSync` alerts.

The solution is assigning clear ownership:

- GitOps manages the Deployment template and application configuration.
- The HPA manages the replica count.
- GitOps does not enforce the `replicas` field when delegated to an HPA, or configures diff-ignore on that exact field per tool capabilities.
- The HPA has appropriate min/max bounds and metrics.
- Changes to HPA min/max bounds still go through Git.

Likewise, clarify ownership with certificate controllers, service meshes, database operators, `external-dns`, secrets operators, and admission webhooks.

Do not ignore an entire resource just to silence alerts. Doing so can hide unauthorized changes to images, security contexts, RBAC, or network policies.

## 15. Security Configuration Drift Requires High Priority

A manual security change can introduce risk even while the application continues functioning normally.

Examples:

- Granting `cluster-admin` privileges to a service account.
- Opening a network policy to all traffic sources.
- Switching an image to an unspecified tag.
- Disabling pod security controls.
- Attaching a secret from a different environment.
- Exposing an administrative port externally.
- Disabling TLS or swapping in an unapproved certificate.

These changes require high-priority alerts and auditing of the actor and timestamp. Policy engines or admission controls can block certain invalid configurations before they are even written to the API.

When security drift is detected, do not auto-reconcile and skip investigation. Determine whether it was an approved emergency change, a misconfiguration, or unauthorized activity. After evaluation, restore the approved policy and log the incident.

## 16. Managing Secrets and Avoiding Data Exposure in Diffs

Diffs are essential tools, but they can contain sensitive values. If a Secret is modified, displaying full before/after values in a UI, logs, or notifications can expose credentials.

Best practices:

- Redact secret values in diffs and logs.
- Show only metadata, hashes, or version status where appropriate.
- Restrict permission to view diffs of sensitive resources.
- Never store plaintext secrets in Git.
- Use a secret manager or encryption-at-rest under the chosen model.
- Record secret versions or references rather than contents.
- Audit access whenever secrets change.

A secret change can break connections or require workload restarts. Reconciliation needs a rollout plan and verification that the application uses the new version.

## 17. Observing Drift and Measuring Convergence Time

A drift management workflow needs metrics to track how long discrepancies persist and whether handling is effective.

Useful metrics:

- Number of `OutOfSync` resources by cluster, namespace, and application.
- Number of drifted fields by risk level.
- Time from modification to detection.
- Time from detection to reconciliation.
- Time from reconciliation to `Healthy`/`Synced`.
- Auto-heal success and failure counts.
- Count of drift confirmed as expected/controller-managed.
- Number of active break-glass exceptions.
- Number of pruned resources.
- Field ownership conflict counts.
- Count of recurring drift after correction.

Logs should include resource identity, Git revision, controller, field path, actor if identifiable, and handling decision. Never log secret values or full sensitive payloads.

Dashboards should distinguish "drift pending action," "reconciling," "converged," and "temporarily accepted." Showing only a single red `OutOfSync` status makes it hard for responders to prioritize.

## 18. Preventing Recurring Drift with Permissions and Processes

Drift detection is a post-change control layer. Prevention reduces the number of incidents requiring intervention.

Preventive measures:

- Use RBAC to restrict direct write access to production.
- Reserve resource modification rights for the GitOps controller and accountable operations groups.
- Grant break-glass permissions with time limits and auditing.
- Use admission policies to block non-compliant configurations.
- Do not let multiple pipelines manage the same resource.
- Standardize how environment overlays and values are declared.
- Require every hotfix to carry an issue/incident reference.
- Automatically generate tickets or PRs from direct edits where tooling supports it.
- Periodically review access permissions and active exceptions.
- Revoke temporary permissions after incidents end.

Do not forbid all direct operations in every situation if the organization relies on break-glass for recovery. What matters is that emergency access is bounded, logged, and paired with a step to bring state back to the managed source.

## 19. Example: Detecting Manually Modified Replicas

Git declares a Deployment with 3 replicas. During a traffic surge, an on-call engineer runs a direct scale command to 8 replicas to reduce latency. A few minutes later, the GitOps controller detects that live state differs from desired state.

The team follows the process:

1. Identify the diff: desired replicas is 3, live replicas is 8.
2. Check audit logs for the actor, timestamp, and reason.
3. Verify whether an HPA manages `replicas`.
4. If this is a valid break-glass action, mark a time-bounded exception and prevent auto-reconcile from overwriting while the incident is ongoing.
5. Monitor capacity, latency, and database connections to determine the appropriate replica level.
6. If 8 replicas must be kept, update the source configuration or HPA policy in Git.
7. Review and merge the change per workflow.
8. Confirm the controller converges to the new revision.
9. If the change is no longer needed, revert per plan and verify service health.
10. Remove the exception and close the audit record.

~~~mermaid
sequenceDiagram
    participant Op as On-call engineer
    participant Cluster as Cluster
    participant Git as Git repository
    participant Ctrl as GitOps controller
    participant Obs as Dashboard
    Op->>Cluster: Scale Deployment to 8 replicas
    Ctrl->>Cluster: Read live state
    Ctrl->>Git: Read desired state (3 replicas)
    Ctrl->>Ctrl: Detect drift
    Ctrl->>Obs: Alert OutOfSync and diff
    Op->>Obs: Verify reason and audit
    Op->>Git: Submit reviewed replicas/HPA change
    Git-->>Ctrl: New revision
    Ctrl->>Cluster: Reconcile to new desired state
    Ctrl->>Obs: Report converged status
~~~

If an HPA is the new owner of `replicas`, the right fix is updating the HPA or omitting the `replicas` field from what GitOps applies. Do not force GitOps and an HPA to fight over writing the same value.

## 20. Example: Drift from a Network Policy Hotfix

Suppose a service cannot call a dependency after deployment. An on-call engineer temporarily opens an ingress rule directly on the cluster to restore traffic. Later, the controller detects that the NetworkPolicy differs from desired state.

The team should:

- Verify the added rule has only the necessary source, port, and protocol.
- Check audit logs and incident records to identify who applied it.
- Assess the security risk of the temporary rule.
- If the rule is valid, update the Git manifest with minimal scope.
- Run policy checks and reviews before merging.
- Reconcile and verify traffic works.
- If the rule is no longer needed, revert it and verify connectivity.
- Set a clear expiration on the exception if it cannot be moved into Git immediately.

Do not simply disable drift detection on `NetworkPolicy` to silence the alert. Doing so can mask unintended access-widening changes.

## 21. Drift Handling Runbook

When receiving a drift alert, an on-call responder can follow these steps:

1. Identify the affected cluster, namespace, application, and resource.
2. Note the Git revision and rendered desired state currently applied.
3. Inspect the field-level diff, not just the high-level status.
4. Determine field ownership and involved controllers.
5. Check audit logs, actor, timestamp, and ticket/incident records.
6. Classify the drift: expected, break-glass, accidental, conflicting controller, or security-sensitive.
7. Evaluate the impact of immediate auto-reconcile.
8. Choose alert-only, manual approval, auto-reconcile, or a time-bounded pause.
9. If keeping the change, update Git; otherwise, revert live state per plan.
10. Verify post-reconcile status and record the outcome.
11. Clear temporary exceptions and review root causes of recurrence.

If ownership or impact is unclear, do not run blind sync/prune actions. Inspect dependencies and resource state before taking potentially destructive actions.

## 22. Designing a Controlled Diff-Ignore Policy

Some fields must be excluded from comparison because they are managed by another controller or the API server. However, overly broad ignore rules weaken detection of unauthorized changes.

A good ignore rule should:

- Apply only to specific resources or resource groups sharing the same ownership.
- Ignore only specific field paths.
- Have a documented reason and owner.
- Include tests ensuring sensitive fields are still compared.
- Have a review schedule or removal condition.
- Never mask unintended changes to images, commands, RBAC, security contexts, or network policies.

For example, ignoring `replicas` when an HPA owns that field can be reasonable. Ignoring the entire Deployment `spec` is not, because it could hide image or container privilege changes.

## 23. Distinguishing Drift from an Unconverged Rollout

An application undergoing a rolling update may temporarily have old and new replicas coexisting. This is not necessarily drift; it may be a valid transitional state while the controller fulfills desired state.

Distinguish between:

- **Desired state mismatch:** live spec differs from desired configuration.
- **Progressing:** the controller is actively applying changes toward desired state.
- **Unhealthy:** the resource fails health conditions.
- **Drift:** a managed field was modified outside the expected reconciliation process.
- **Stale observation:** the tool is displaying unrefreshed data.

Before concluding drift, inspect `generation`, `observedGeneration`, rollout status, and controller status. Looking solely at replica counts mid-rollout can trigger false alarms.

Similarly, a resource may have an updated spec while Pods have not changed because the rollout is waiting on readiness or capacity. That is a deployment progress issue, not necessarily drift.

## 24. Git Is Authoritative, but Exact Revision Must Be Specified

Saying "Git is the source of truth" is insufficient without knowing the revision and source-selection rules.

Define:

- Which branch, tag, or commit the environment tracks.
- Which overlay or values apply to the environment.
- Which renderer and tool version generate manifests.
- Which secret references and external configurations participate in rendering.
- Which policies govern prune and auto-heal.
- How to handle a force-pushed branch or revoked revision.
- How to record the artifact digest linked to deployment configuration.

A drift report should indicate the specific commit from which desired state was rendered. If the controller tracks a moving branch, the same path can yield different outputs over time. For production, use explicit, auditable release revisions.

## 25. Testing Drift and Reconciliation Before Production

Before enabling auto-heal, test in a representative environment:

- Edit a GitOps-owned field and confirm drift is detected.
- Edit a field owned by an HPA or another controller and confirm no reconcile loop occurs.
- Delete a resource in Git and test the prune policy.
- Delete a live resource still present in Git and test recreation behavior.
- Create a manual resource outside Git and test inventory/ownership handling.
- Modify a security field and confirm appropriate alerting.
- Trigger a diff involving a Secret and verify redaction.
- Simulate Git or API server disconnection and recovery.
- Pause reconciliation during break-glass and verify expiration/alerts.
- Update Git while a manual edit is underway.
- Confirm the controller does not overwrite fields managed by other controllers.

Start with alert-only, observe false positives, and verify ownership. Only then enable auto-reconcile for low-risk resource classes and expand gradually.

## 26. Common Misconceptions

**"Every difference between Git and the cluster is drift."** Some fields are managed by HPAs, the API server, webhooks, or operators. Compare according to ownership.

**"Auto-heal is always safe."** Auto-heal can overwrite needed hotfixes or impact stateful resources. Apply policies per resource and field.

**"Every manual change is unauthorized."** Break-glass edits may be necessary during production incidents. Such edits must have a reason, time bound, and step to sync back into Git.

**"Turning off reconciliation freezes the system forever."** Pausing only defers the loop; it requires a time limit, alerts, and an owner to re-enable it.

**"Ignoring diffs on the whole resource solves conflicts."** This hides critical fields as well. Ignore only fields owned by another controller.

**"A successful sync means the application is healthy."** Sync only indicates desired state was applied per controller mechanics. Verify readiness, traffic, and business outcomes.

**"Prune only cleans up harmless leftover resources."** Prune can delete storage, Secrets, or shared resources. Separate ownership, backups, and policies are needed.

**"Fixing one drift instance ends the problem."** If the root cause is direct write permissions or multiple controllers sharing field ownership, drift will recur.

## 27. Checklist for Managing Drift from Manual Changes

Before running GitOps in production, teams should confirm:

- Is desired state rendered from a specific commit/revision?
- Are resource and field ownership clearly delineated?
- Which other controllers are permitted to modify resources?
- Are drift detection intervals and convergence times defined?
- Do diffs clearly show the resource, field, desired value, and live value?
- Are secrets and sensitive data redacted?
- Is drift classified by risk level?
- Are alert-only, manual approval, and auto-reconcile selected by resource class?
- Does auto-heal avoid overwriting active break-glass operations?
- Do break-glass actions have a reason, accountable owner, time limit, and audit trail?
- Is there a workflow to transfer hotfixes back into Git?
- Is prune guarded for stateful/shared resources?
- Do ignore rules specify narrow fields, rationale, and a review schedule?
- Do RBAC and admission policies curb out-of-process edits?
- Do dashboards measure detection time, reconciliation time, and recurring drift?
- Have controller conflicts, in-progress rollouts, and disconnections been tested?
- Does the runbook include verification steps before and after reconciliation?

## 28. Connecting Drift Management to the Deployment Lifecycle

GitOps turns environment configuration into a versioned, reviewable part of deployment. Yet when direct edits occur in production, the system must detect and handle discrepancies by ownership and risk level.

An effective workflow renders desired state from a specific revision, compares it with live state at the field level, separates true drift from changes made by other controllers, and selects alerting, approval, or automatic reconciliation. For break-glass actions, teams must record the rationale, enforce time bounds, and move valid changes back into Git. For unaccepted changes, perform controlled reversion and verify service health afterward.

When drift detection, field ownership, auditing, prune policies, and auto-heal are designed together, GitOps keeps environments converged while still supporting incident response. Operators know which state is desired, who is authorized to change it, and what will happen on the controller's next reconciliation cycle.
