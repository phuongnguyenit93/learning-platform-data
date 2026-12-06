# Coordinating Emergency Operations with Declarative Sources to Prevent Overwrites

## Objectives and Context

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the Internal Developer Platform (IDP) is an **internal product** enabling developers to self-create services, provision resources, deploy via golden paths, and operate using a service catalog, templates, self-service APIs, and policy guardrails. Most modern systems are managed through a **declarative source of truth**: Git repositories, Helm/Kustomize manifests, Terraform, configuration management, policy bundles, or custom resources. Controllers continuously compare live state with desired state and reconcile systems back to declared configuration.

During an incident, on-call responders sometimes must mutate live running state directly to stop impact immediately: rolling back a deployment, scaling workloads, blocking traffic, changing config, rotating credentials, disabling an integration, or adjusting quotas. If that change is uncoordinated with the declarative source, **reconciliation can automatically overwrite it** seconds or minutes later. Conversely, rushing an emergency state into Git without checking owners and controllers can cause a sync to reapply hazardous configuration or fight with autoscalers and operators.

The topic **“Coordinating Emergency Operations with Declarative Sources to Prevent Overwrites”** belongs to the **Self-Service Operations** chapter. Its goal is to design workflows enabling developers/on-call to resolve incidents rapidly while preserving consistency across runtime, desired state, controllers, and change history.

After this lesson, you will be able to:

1. Distinguish **desired state**, **observed/live state**, **last-applied state**, and state managed by intermediate controllers.
2. Identify the authoritative declarative source per resource/field and identify active reconciling controllers.
3. Evaluate when to edit the declarative source first versus when a controlled emergency live change is justified.
4. Design the workflow **snapshot → authorize → coordinate → execute → backport → reconcile → verify**.
5. Pause or scope down reconciliation with clear boundaries and expirations when genuinely needed, avoiding broad controller shutdowns.
6. Resolve conflicts across GitOps, Terraform, HPA/KEDA, operators, admission policies, and field ownership.
7. Ensure emergency changes are recorded, reviewed, backported to the source of truth, and assigned accountable owners.
8. Test race conditions, sync loops, stale plans, controller restarts, and rollbacks.
9. Measure recovery time, overwrite counts, drift duration, and on-time emergency backport rate.

**Running scenario:** Production `inventory-api` fails after a release. On-call needs an immediate rollback to the previous artifact, yet the GitOps repository still declares the broken version, risking automatic reversion back to the buggy release. In a second scenario, `notification-worker` needs emergency throttling while HPA/KEDA or GitOps manages replicas, so a direct scale command risks controller overwrites or unexpected queue backlogs.

Service names, action IDs, commands, configs, and timestamps in this lesson are **design examples**, and must be adapted to your organization's live controllers and runtimes.

## 1. Desired State and Observed State Are Different Concepts

### 1.1. Four States to Distinguish

| Concept | Meaning | Example |
|---|---|---|
| **Desired state** | State requested by the declarative source | Git declares image `inventory-api:v42` |
| **Observed/live state** | State currently running in the runtime | Deployment runs image `v41` |
| **Last-applied/reconciled state** | Most recent config applied/recorded by controller | GitOps controller synced revision `abc123` |
| **Controller-owned state** | Fields or resources continuously adjusted by another controller | HPA adjusts `spec.replicas` |

A system can hold multiple layers of desired state: Git holds Helm values; Helm renders Kubernetes manifests; admission mutates objects; operators generate child resources; HPA adjusts replicas; cloud providers hold real state. Asking **“which file is the source of truth?”** is rarely enough—you must know **who owns the resource and who owns each field**.

### 1.2. The Reconciliation Loop

~~~mermaid
flowchart LR
    Source["Declarative source"] --> Controller["Reconciliation controller"]
    Controller --> Desired["Desired object/config"]
    Desired --> Runtime["Live runtime"]
    Runtime --> Observe["Observed state"]
    Observe --> Diff["Compare desired vs observed"]
    Diff --> Controller
    Runtime --> Metrics["Health / SLI / events"]
    Metrics --> Operator["Human incident operator"]
    Operator --> Emergency["Emergency live change"]
    Emergency --> Runtime
~~~

Controllers keep reconciling after an emergency live change. If the source still declares the old value, the live change is **temporary drift** and may be reverted.

Reconciliation is not a bug; it is how systems maintain convergence. The mistake is making an emergency edit without **coordinating with the mechanism managing that state**.

### 1.3. Example of an Overwritten Version

| Time | Git Desired State | Live State | Event |
|---|---|---|---|
| T0 | v42 | v42 | System normal |
| T1 | v42 | v42 | Release v42 causes errors |
| T2 | v42 | v41 | On-call performs live rollback to v41 |
| T3 | v42 | v41 | Service temporarily stabilizes |
| T4 | v42 | v42 | GitOps sync reapplies broken desired version |
| T5 | v42 | v42 | Incident recurs |

Live rollback helped briefly yet **did not alter desired state**. Without updating the declarative source or coordinating the controller, the system regresses into failure.

### 1.4. Declarative Sources Are Not Only Git

Common sources include:

- Git repositories with manifests, Helm values, or Kustomize overlays.
- Terraform/OpenTofu configurations and state.
- Configuration management like Ansible or OS-level managers.
- Platform APIs/portals storing resource specs.
- Custom Resources and operators.
- Policy engines and admission controllers.
- HPA/KEDA/autoscalers driven by metrics.
- Secret managers or certificate controllers.
- Cloud control planes with resource policies.

One resource can be managed across multiple layers; identify the **authoritative source and field ownership boundaries** before editing.

## 2. Identifying the Source of Truth and Owning Controllers

### 2.1. Service Catalog Is a Starting Point, Not Final Proof

The catalog should surface:

- Service owner/team, environment, criticality, and runtime.
- Registered repository/config paths or resource references.
- Related deployments, GitOps apps, Helm releases, or Terraform workspaces.
- Reconciling controllers/operators.
- On-call, escalation, and runbooks.
- Fields managed by autoscalers, operators, or runtime controls.
- Emergency change workflows and backport requirements.

Catalogs can be stale. Prior to incident actions, resolvers must inspect the live resource and attached controllers—never trusting manually typed repo URLs or labels alone.

### 2.2. Ownership by Resource and by Field

A single resource does not necessarily have a single controller. For example, a Kubernetes Deployment:

| Field/Resource | Possible Owner | What to Check |
|---|---|---|
| `spec.template.spec.containers[].image` | GitOps/Helm | Repository revision and sync policy |
| `spec.replicas` | HPA/KEDA or GitOps if no autoscaler | Which controller writes this field? |
| `status.*` | Kubernetes controller | Never edit directly as desired config |
| ConfigMap data | GitOps, config operator, or app workflow | Declarative source and rollout dependency |
| Secret data | External secret manager/controller | Secret source, rotation, sync interval |
| Service/Ingress routing | GitOps, service mesh, traffic controller | Are multiple controllers managing it? |
| Pod child resources | Deployment/StatefulSet/Job controller | Direct Pod edits rarely stick |

This table is illustrative. Field managers, server-side apply, and real ownership depend on manifests, API operations, and controllers. **Never guess ownership solely from YAML files or app names.**

### 2.3. One Resource Can Have Multiple Reconciliation Loops

Example `notification-worker`:

~~~mermaid
flowchart TD
    Git["Git: Helm values / worker config"] --> GitOps["GitOps controller"]
    GitOps --> Deploy["Deployment / ScaledObject"]
    KEDA["KEDA ScaledObject"] --> HPA["Generated HPA"]
    HPA --> Replicas["Deployment replicas"]
    Operator["Platform operator"] --> Deploy
    Deploy --> Pods["Worker Pods"]
    Queue["Queue lag / metrics"] --> KEDA
    Pods --> Queue
~~~

GitOps may manage the Deployment template; KEDA creates/manages the HPA; the HPA adjusts replicas. A direct scale command can be immediately overwritten by the HPA. Editing Git values in the wrong place may cause the operator to render another value. Before acting, find the **actual writer of the target field**.

### 2.4. Declarative Sources Can Be Layered

A configuration chain might look like:

**Portal request → platform API → Git commit → Helm values → rendered manifest → Kubernetes object → operator-generated child → runtime state**

Distinguish:
- **User intent:** what the user asked for.
- **Platform desired spec:** spec persisted/authorized by the platform.
- **Repository desired state:** Git content watched by controllers.
- **Rendered/effective manifest:** output of templates/overlays.
- **Live object:** API server state.
- **Runtime behavior:** live processes/traffic.

If the platform API is the primary declarative source, committing directly to an underlying repo creates a competing writer. The IDP must publish the **official change path** and name the authoritative source for every resource.

## 3. Why Emergency Changes Get Overwritten

### 3.1. Common Conflict Patterns

| Emergency Change | Declarative Source/Controller Holding Old Value | Consequence |
|---|---|---|
| Direct image rollback | GitOps still declares broken new image | Broken version reapplied |
| Scale replicas down | GitOps/HPA/KEDA holds different capacity | Replicas bounce back or oscillate |
| Live ConfigMap edit | Helm/GitOps still holds old config | Old config synced back |
| Block traffic via live rule | Ingress/mesh policy controller reconciles | Traffic reopens unexpectedly |
| Direct Secret edit | External Secrets controller | Old secret synced back |
| Cloud firewall rule edit | Terraform/IaC still declares old rule | Risky rule reappears |
| Direct database parameter edit | Managed DB config workflow | Parameter reset or restart triggered |
| Patch operator-managed CR | Operator reconciles from old spec | Child resource reverts |
| Disable scheduled job live | Git scheduler definition still enabled | Job runs again |
| Temporarily disable policy | Policy bundle still enforces | Policy re-enabled or drift flagged |

### 3.2. Two Opposite Risk Directions

1. **Emergency change overwritten:** live state updates rapidly, yet the controller restores old source state.
2. **Source update distributes bad state:** responders hastily commit an unverified value, and the controller fans it out across many resources.

Both are **coordination problems**, not simply “GitOps getting in the way.” The declarative source may be protecting systems from an unreviewed live patch—or desired state may lag behind an active incident.

### 3.3. Drift Is Not Always a Bug

Some drift is intentional and temporarily accepted during incidents. Classify drift clearly:

- **Expected emergency drift:** authorized change with TTL/owner and backport deadline.
- **Unintentional drift:** out-of-process edits or provider/controller-introduced deltas.
- **Controller-owned dynamic state:** HPA-managed replicas, operator-managed statuses; static sources shouldn't overwrite them.
- **Unknown drift:** unidentified actor/source; investigate before reconciling.

Never blindly “fix drift” without knowing its origin. A forced sync can undo active incident mitigation.

## 4. Choosing a Strategy: Source-First or Emergency Live-First?

### 4.1. Source-First — Update the Declarative Source First

Prefer when:

- Incident urgency allows time for review/commit/deploy.
- The source pipeline is healthy and delivers changes quickly enough.
- You do not need to bypass a broken controller or unavailable pipeline.
- Changes span many resources and benefit from audit/review.
- The action is config, capacity, or routing cleanly expressible in desired state.

Pros: source and runtime share one intent with zero prolonged drift. Cons: pipelines, approvals, sync intervals, or controllers may be too slow in critical incidents.

### 4.2. Emergency Live-First — Mutate Runtime First, With Coordination

Needed when:
- Impact must stop faster than the source pipeline can run.
- GitOps/controllers are broken or unsafe to sync.
- The emergency action has an explicit live-execution contract.
- Incident commander/on-call is authorized under policy.
- Mechanisms exist to record, bound drift, backport to source, and verify.

Live-first is not an unbounded bypass. It requires **pre-authorized actions, target scopes, TTLs/owners, evidence, and backport deadlines**.

### 4.3. Decision Matrix

| Condition | Approach |
|---|---|
| Source pipeline healthy, moderate urgency | Source-first, monitor reconciliation |
| Pipeline slow while incident demands immediate relief | Emergency live-first with lease, owner, and backport |
| Controller repeatedly reapplying harmful config | Narrowly coordinate pause/suspend or fast-track source fix; avoid sync loops |
| Controller/owner unknown | Stop self-service edits; escalate to platform owner |
| Irreversible data mutation | Separate data recovery workflow, approvals, and snapshots |
| Live patch risks overwrite before source updates | Coordinate controller first or use atomic workflow adapter |
| Multiple declarative sources conflict | Resolve ownership before applying |

### 4.4. Do Not Choose Live-First Just to Save a Few Clicks

A fast patch later overwritten by a controller causes a second incident. Measure **time to stable state**—including backport, reconciliation, and verification—not just time to the first command.

## 5. Incident Workflow Coordinated with Declarative Sources

### 5.1. Standard Sequence

~~~mermaid
flowchart TD
    Start["Incident / urgent need"] --> Scope["Identify target, owner, action"]
    Scope --> Source["Locate source of truth and controllers"]
    Source --> Snapshot["Snapshot desired/live/revision/field ownership"]
    Snapshot --> Plan["Choose source-first or emergency live-first"]
    Plan --> Auth["Incident authorization + change scope"]
    Auth --> Coordinate["Coordinate sync/reconcile/autoscaler"]
    Coordinate --> Apply["Apply bounded emergency action"]
    Apply --> Observe["Verify runtime and customer impact"]
    Observe --> Backport["Backport change to authoritative source"]
    Backport --> Reconcile["Controlled resume/trigger reconciliation"]
    Reconcile --> Verify["Verify desired = effective where expected"]
    Verify --> Close["Audit, close exception, aftercare"]
~~~

Non-conflicting steps can run in parallel, yet **ownership, snapshots, and authorization must precede any side effects**. Never treat backporting as an unowned “do later” task without a deadline.

### 5.2. Before Changing Live State

Record:

- Incident/change ID, severity, incident commander, and actor.
- Resource identity/UID, environment, cluster/region, and owner.
- Current desired revision, live revision, and observed values.
- Source repository/path/workspace/platform object.
- Controller(s), sync policy, interval, last reconcile, and pending operations.
- Field ownership or managed fields if applicable.
- Action, parameters, scope, expected duration, and rollback.
- Potentially affected consumers/dependencies.
- Backport owner, deadline, and reconciliation-resume criteria.

If you do not know which controller writes a field, **do not live-patch as a routine self-service action**. Escalate to verify ownership first.

### 5.3. Identifying and Coordinating Controllers

Options may include:
- Temporarily halting sync for that specific application/resource.
- Using a controller-supported action, annotation, or maintenance mechanism.
- Updating source first, then triggering controlled sync.
- Adjusting autoscaler/operator settings through their owning source.
- Keeping the controller active while excluding a specific field/resource per supported contract.
- If isolation isn't possible, never suspend broad controllers unilaterally; engage the incident commander/platform owner.

There is no universal pause command across all GitOps/IaC tools. Pause/suspend mechanisms and blast radius vary by tool, version, CRD, and setup. Always **inspect status and scope before pausing**, and set an auto-resume/owner deadline.

### 5.4. Pause Only When Necessary and With Guardrails

When a controller repeatedly reapplies broken state, a narrow pause stops sync loops while fixing source. Before pausing:

1. Pinpoint the exact application/resource/field to pause.
2. Confirm no child resources or shared services rely on that controller loop.
3. Record current state and revision.
4. Assign an accountable owner and expiry/timebox.
5. Keep monitoring drift and other queued changes held back from reconciling.
6. Define resume and rollback criteria.
7. Emit audit events for pause, resume, and outcome.

Cluster-wide controller pauses can stall security patches and recovery changes across unrelated workloads. **Never treat pausing as a safe lock unless the pause's own blast radius has been evaluated.**

### 5.5. Emergency Changes Need Scope and Expiration

An exception record can include:
- `incidentId`, `changeId`, `actor`, `approver`.
- `sourceRef`, `resourceUid`, `controllerRef`, `fieldScope`.
- `livePatchRef`, before/after diff, and justification.
- `startedAt`, `expiresAt`, backport deadline.
- `expectedReconcileBehavior`, pause state, and resume owner.
- `verificationPlan`, `rollbackPlan`, residual risks.

Upon expiry, the system must not blindly auto-revert a protective live change. It should **flag overdue status, block exception extensions, and require the owner to decide between backport, resume, or revert** per policy. Automatic rollback fits only when compensation is proven safe.

## 6. Coordinating with GitOps Controllers

### 6.1. GitOps Continuously Compares Source to Cluster

GitOps controllers watch repo revisions, render manifests, and reconcile cluster resources. Many support automated sync, self-heal, pruning, or health assessment. After an emergency live patch, a controller might:

- Detect drift and revert fields back to Git values.
- Reapply a whole manifest, touching unrelated fields if ownership is unclear.
- Prune resources absent from source.
- Retry failed syncs continuously.
- Report OutOfSync/Drift without auto-fixing, depending on config.

Never assume behavior from a product's brand name alone. Check **sync policy, self-heal, prune, retry, ignore-diff rules, health status, and controller version** for that specific application.

### 6.2. Source-First for Release Rollbacks

If the source pipeline is healthy and fast enough, update the artifact/config in the authoritative repository, review under emergency change rules, and trigger sync. Before merging:

1. Verify the prior revision/artifact remains available and valid.
2. Check compatibility with deployed schemas/configs.
3. Render manifests/Helm outputs and inspect the diff.
4. Identify all affected resources, not just the image tag.
5. Attach incident/change references and approver.
6. Monitor controller sync and runtime rollout.
7. Verify SLIs and business outcomes after apply.

Source-first avoids unnecessary live drift. Still, a syntactically valid commit can break production; always review the **effective rendered change**.

### 6.3. Emergency Live-First When GitOps Overwrites

When an incident demands rolling back faster than the pipeline runs:

1. Record source revision and live revision.
2. Identify the exact reconciling application/resource.
3. Check whether the controller enables self-heal/retry.
4. If needed, pause/suspend at the **narrowest tool-supported scope**.
5. Apply the bounded live change and verify immediately.
6. Update the authoritative source to reflect the new desired state.
7. Inspect rendered diffs and ownership.
8. Trigger/resume reconciliation under control.
9. Confirm the controller converges on the valid version without reapplying the broken one.
10. Close the exception and preserve evidence.

Pausing/suspending is not mandatory for every emergency change. If source updates fast enough or the controller doesn't self-heal that field, pausing may be unnecessary.

### 6.4. Pausing/Suspending Has Its Own Blast Radius

Halting GitOps reconciliation can delay security updates, certificates, policies, or other fixes. Check:

- Is the pause scoped to an application, kustomization, Helm release, or cluster-wide controller?
- Are child resources and dependencies still managed?
- Is a prune/sync operation mid-flight?
- Does the controller still evaluate incoming source revisions?
- When resumed, will a massive backlog sync apply many bundled changes at once?
- Are there auto-resume/expiry timers and overdue alerts?
- Who can pause and who must approve?

Use only supported, tested pause mechanisms. Never manually strip finalizers, scale controllers to zero, or alter controller Deployments to block syncs unless following an approved platform procedure.

### 6.5. Ignore-Differences Rules Can Hide Real Drift

Some GitOps controllers allow ignoring diffs on fields owned by another controller, such as HPA-managed `replicas`. This setting requires **exact scoping**. Broad ignore-diff rules mask dangerous drift or unintended edits. Document:

- Resource group/kind/name and exact field path.
- Owning controller for that field.
- Justification and review cadence/expiry.
- How to prove the other controller actually manages the field.
- Assurance that all other fields still reconcile.
- Tests verifying entire resources or broad specs aren't accidentally ignored.

Ignoring diffs is not a permanent workaround to keep emergency patches alive forever.

## 7. Kubernetes: Field Ownership, HPA, and Operators

### 7.1. Determining Field Writers

In Kubernetes, multiple controllers can touch one object. `replicas` might come from a Deployment manifest, HPA, or KEDA-managed HPA; `status` updates from controllers; admission webhooks mutate Pod specs. Check:

- Owner references and controller chains.
- `managedFields`/field managers when using server-side apply.
- HPA/KEDA targets and metrics.
- GitOps sync settings.
- Operator Custom Resources and generated children.
- Admission mutations/defaults and policies.
- Runtime rollout status and live Pods.

`managedFields` helps clarify writers, yet **is neither a security boundary nor sole proof**. Client-side apply, patches, and updates can alter how ownership appears.

### 7.2. Do Not Scale a Deployment Directly If an Autoscaler Owns `replicas`

If an HPA controls `replicas`, a direct scale command changes replicas only momentarily before HPA recalculates from metrics and overwrites it. Coordinate according to goal:

- For **temporary throttling**, adjust HPA min/max or scaling behavior via the owning declarative source/supported adapter.
- If KEDA scales from queue metrics, check `ScaledObject`, activation thresholds, cooldowns, and fallbacks.
- If consumers must stop to protect downstreams, use a dedicated graceful drain/maintenance mode rather than just cutting replicas.
- If the autoscaler cannot honor a time-bound override, don't patch `replicas` hoping it sticks.

Illustrative ownership example:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: notification-worker
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: notification-worker
  minReplicas: 4
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
~~~

This is just an example HPA. For a temporary capacity cap, modify the **HPA source/managed resource** via supported workflows with incident link, expiry, and backport. Before restoring prior min/max bounds, evaluate queue lag and capacity.

### 7.3. HPA Is Not the Only Controller That Can Overwrite

KEDA generates HPAs from `ScaledObject`s; operators render Deployments; platform operators generate child objects; admission policies mutate fields on create/update. Editing the wrong layer gets overwritten or starts a controller tug-of-war.

Core rule: **edit the source of the controller owning the field**, not its output—unless a supported adapter provides a time-bounded override.

### 7.4. Server-Side Apply and Field Conflicts

Server-side apply tracks ownership per field manager. When two managers apply the same field, the API server rejects with a conflict. Handle by:

- Inspecting `managedFields` to identify the current manager.
- Determining the authoritative source and handoff process.
- Never treating `--force-conflicts` as an “always overwrite” button.
- When transferring ownership, updating the old controller/source so it stops reclaiming the field.
- Monitoring subsequent reconciliation loops.
- Auditing field-ownership transitions.

Force apply resolves the API-server conflict momentarily without **changing the old controller's logic**, which will keep fighting back on its next sync.

### 7.5. Patching Pods/Child Resources Rarely Sticks

Pods managed by Deployments/StatefulSets/Jobs get recreated from templates. Patching a live Pod vanishes on reschedule/restart while controllers recreate Pods from the old template. When emergencies involve images, env vars, volumes, security contexts, or resource limits, find the template/source owner rather than patching one instance and assuming the workload is fixed.

### 7.6. Status, Spec, and Runtime State

Never edit `status` fields as desired state. Controllers update `status` to report observed conditions. Recover by updating `spec`/managed configuration through the authoritative source and watching `status` converge. For custom resources/operators with specialized semantics, follow the operator's official API/actions and platform runbooks.

## 8. Terraform/IaC and Cloud Resource Drift

### 8.1. Cloud Console Live Changes Get Overwritten by IaC

An on-call responder might adjust a firewall rule, database parameter, instance size, route, or autoscaling cap directly in the cloud console while Terraform/OpenTofu configs hold old values. The next `plan`/`apply` can:

- Revert back to the old configuration.
- Replace or recreate the resource depending on provider/schema.
- Detect drift yet propose changes contradicting the emergency fix.
- Alter dependent resources via state/dependency graphs.

Never treat console edits as “quick fix and forget.” Record provider resource ID, workspace, state lineage/serial, config revision, and owner.

### 8.2. Safe Workflow with Terraform/OpenTofu

1. Identify workspace, backend, state lock, and module/source owner.
2. Record change/incident ID, provider resource ID, and pre-change state.
3. Evaluate live state vs. current configuration using standardized refresh/plan workflows.
4. Inspect proposed diffs, replacements/destructions, and dependency impacts.
5. After an emergency live change, reconcile config to express the approved desired state.
6. Generate a fresh plan and review thoroughly before apply.
7. Never hand-edit state files to “erase drift.”
8. Post-apply, verify provider state and dependent resources.
9. Archive plan reference, commit, apply identity, and provider operation evidence.

Refresh, plan, and apply semantics vary across versions and providers. Never run generic commands in an incident without checking backend locks, provider behavior, and local procedures.

### 8.3. State Is Not Desired Configuration

Terraform state maps resource addresses to remote objects and last-known attributes; configuration declares desired resources. Editing state does not update configuration. Import/move/refresh-only workflows may help when resources were created out of band, yet require review and plans preventing accidental destroy/recreate.

Never delete a state entry just to make a plan look “clean.” Doing so tricks the next apply into treating the live resource as unmanaged or creating destructive actions.

### 8.4. IaC Emergency Exceptions

An exception record should capture:
- Workspace/backend and module source revision.
- Resource address and provider resource ID.
- Live change diff and provider operation reference.
- Configuration source requiring backport.
- State version/lock context where relevant.
- Reviewer, applier, and backport deadline.
- Plan artifact/hash and apply/verification outcome.

Whenever a resource changes outside IaC, **reconcile remote state and configuration** before applying. Never apply a stale plan approved pre-incident after an emergency live edit.

## 9. Secret, Certificate, and Policy Controllers

### 9.1. Live Secret Patches Get Overwritten by External Controllers

Secrets often sync from Vault/secret managers, External Secrets operators, cloud secret stores, or sealed/encrypted Git sources. Editing a Kubernetes Secret live while the external store still holds the old secret lets the controller overwrite the rotated credential back to the old one, breaking service connectivity.

Verify:
- Secret source and owner.
- Refresh/reconcile intervals and event triggers.
- Consumer reload mechanics.
- Whether dual credentials/overlap windows exist.
- How old versions revoke and how consumers are verified on the new one.
- Audit evidence free of plaintext secrets.

### 9.2. Credential Compromise Requires Balancing Security and Availability

When a secret leaks, security may demand immediate revocation before all consumers migrate. In that special incident case: **do not delay revocation just to avoid drift**, yet coordinate source and consumers so controllers never re-sync the compromised secret.

Typical flow:
1. Incident commander/security confirms compromised scope.
2. Revoke or disable old credential per emergency policy.
3. Create new credential in the authoritative secret manager.
4. Update consumer references/rollout.
5. Verify consumers use the new credential.
6. Update Git/platform desired references without committing plaintext secrets.
7. Verify external secret controllers do not re-sync old values.
8. Save provider audit refs and check evidence redaction.

### 9.3. Policy Bundles and Admission Controls

Responders sometimes want to disable policies to allow recovery. Policy controllers may re-enable them, or broad waivers expose unrelated resources. Prefer **scoped, time-bounded, approved exceptions tied to exact targets** if supported by the policy engine—recording reason, policy version, exception ID, expiry, and owner responsible for closing it.

Never delete cluster-wide policies or disable admission webhooks to fix one workload without an approved emergency procedure.

## 10. Backporting Emergency Changes to the Declarative Source

### 10.1. Backporting Is Mandatory for Live-First Changes

An emergency live change is merely a time-boxed exception until the source reflects the new intent. Backporting belongs **inside the incident workflow** with an owner and deadline, not as an optional post-incident chore.

Steps:

1. Identify the authoritative source for the resource/field.
2. Translate the live diff into the matching declarative change.
3. Render/validate configuration and check policies.
4. Link incident/change reference and before/after evidence.
5. Review/approve per emergency change rules.
6. Merge/commit into the branch/revision watched by the controller.
7. Confirm the controller picks up the new revision.
8. Reconcile under control and verify no unintended rollback occurs.
9. Close the drift exception with commit/provider references.

### 10.2. Never Blindly Backport Full Live Snapshots

Live objects contain fields generated by autoscalers, operators, schedulers, or admission mutations. Never dump an entire live manifest into Git. Backport only **the team-owned declarative intent**. For example, never hardcode current HPA-managed replica counts into a Deployment when the autoscaler remains the owner.

### 10.3. Emergency Commits Still Need Appropriate Review

Reviews can be streamlined per incident policy while still requiring:
- Identified author and authorized reviewer/approver.
- Clear, minimal diff containing no unrelated edits.
- Validated/rendered manifests or plans.
- Rollback/recovery plan.
- Links to incident, evidence, and owner.
- Timestamps for commit and controller sync.

Avoid anonymous shared Git credentials when accountability matters. Commit author, committer, CI identity, and provider identity may differ; audits must correlate them.

### 10.4. When Immediate Backporting Is Blocked

Blockers like Git provider outages, branch protections, merge conflicts, or unavailable source owners can delay backports. Handle by:

- Logging an exception with explicit expiry, owner, and deadline.
- Keeping drift monitors and overwrite-risk alerts active.
- Deciding whether the controller can keep syncing or requires a narrow pause.
- Preserving the verified diff and evidence.
- Handing off clearly to the next on-call/incident commander.
- Escalating overdue deadlines—never letting exceptions harden into permanent config.

**Never blindly resume reconciliation** if the stale source will re-trigger the incident. Equally, never keep controllers paused indefinitely to dodge backporting.

## 11. APIs and State Machine for Emergency Changes

### 11.1. Emergency Operation Record

~~~yaml
# Illustrative IDP-designed schema.
emergencyChange:
  changeId: EMG-580
  incidentId: INC-321
  actor: user:oncall-42
  approver: user:incident-commander
  target:
    serviceId: inventory-api
    environment: production
    resourceUid: deployment-uid-502
  declarativeOwner:
    system: gitops
    sourceRef: repo/platform-services/inventory-api
    revision: abc123
    controllerRef: gitops-app/inventory-production
    fieldScope:
      - spec.template.spec.containers[0].image
  liveChange:
    action: rollback-release
    before: image-v42
    after: image-v41
    providerOperationRef: rollout-ops-91
  coordination:
    reconciliationPaused: false
    pauseExpiresAt: null
    backportOwner: team-inventory
    backportDeadline: "2027-02-01T10:00:00Z"
  verification:
    runtimeHealthy: PENDING
    sourceUpdated: PENDING
    reconcileVerified: PENDING
  state: AUTHORIZED
~~~

Fields are illustrative. Never store credentials or secret values in the record. Enforce read authorization before displaying `sourceRef` and resource IDs.

### 11.2. State Machine

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> AUTHORIZED: incident policy and approval
    REQUESTED --> DENIED: out of scope
    AUTHORIZED --> SNAPSHOTTED: source/live/controller captured
    SNAPSHOTTED --> COORDINATED: reconcile plan decided
    COORDINATED --> APPLIED: bounded live/source action
    APPLIED --> VERIFIED: runtime effect checked
    VERIFIED --> BACKPORTED: authoritative source updated
    BACKPORTED --> RECONCILING: controller resumed/triggered
    RECONCILING --> CLOSED: desired/effective verified
    APPLIED --> REMEDIATION_REQUIRED: partial/failure
    VERIFIED --> BACKPORT_PENDING: source unavailable
    BACKPORT_PENDING --> BACKPORTED: owner completes update
    BACKPORT_PENDING --> ESCALATED: deadline exceeded
    RECONCILING --> REMEDIATION_REQUIRED: overwrite/conflict
    REMEDIATION_REQUIRED --> RECONCILING: recovery and retry
    DENIED --> [*]
    CLOSED --> [*]
    ESCALATED --> [*]
~~~

`CLOSED` is reached only when desired and effective states align under the ownership contract, or an exception formally closes with justification and owner sign-off. If the source is down, hold in `BACKPORT_PENDING`/`ESCALATED` rather than pretending completion.

### 11.3. Emergency Change Creation API

~~~http
POST /platform/v1/emergency-changes
Content-Type: application/json

{
  "incidentId": "INC-321",
  "serviceId": "inventory-api",
  "environment": "production",
  "resourceRef": "deployment/dep-502",
  "actionId": "deployment.rollback",
  "parameters": {
    "targetRevision": "release-v41"
  },
  "reason": "v42 causes elevated 5xx",
  "sourceRef": "repo/platform-services/inventory-api",
  "backportDeadline": "2027-02-01T10:00:00Z"
}

HTTP/1.1 202 Accepted
Location: /platform/v1/emergency-changes/EMG-580
~~~

This endpoint is a hypothetical IDP API. The backend must verify resource ownership, incident validity, actor/approver, `sourceRef`/controller mapping, and action policy. Clients must never specify arbitrary `sourceRef` values to write into unowned repos.

### 11.4. Do Not Let Clients Arbitrarily Pause Controllers

If a dedicated pause endpoint exists, it should accept a **resolved controller reference**, supported pause scope, reason, expiry, and approver. The backend evaluates pause blast radius and calls only authorized adapters—never exposing a generic `disableReconcile` boolean across all resources.

## 12. Post-Change Verification and Closing Drift Exceptions

### 12.1. Four Verification Layers

1. **Live/runtime:** right image/config/capacity running; Pods/instances ready; no pending rollouts.
2. **Source:** repository/platform spec reflects intended change; traceable commit/revision.
3. **Controller:** controller reconciled the new revision; zero sync loops or conflicts.
4. **Business/reliability:** SLIs, queue lag, error rates, transactions, and dependency health stabilized.

Never equate a source commit with controller sync, nor controller sync with business recovery.

### 12.2. Post-Reconciliation Drift Checks

Useful drift checks distinguish:
- Permitted drift on autoscaler/runtime-owned fields.
- Authorized emergency drift awaiting backport.
- Unowned/unknown drift.
- Policy-violating drift.
- Deltas from defaulting/admission mutation.
- Resources absent from source at risk of pruning.

Byte-for-byte equality between Git and live objects is unnecessary. Compare **effective desired fields under the ownership contract**, ignoring valid dynamic/status fields while documenting exclusions.

### 12.3. Safe Reconciliation Resume

Before resuming or triggering sync:
1. Confirm the source revision was reviewed and merged.
2. Render outputs and inspect the full diff.
3. Confirm controller target and scope.
4. Check interactions with child resources, operators, and autoscalers.
5. Check resource health and incident state.
6. Re-run preflights/policies.
7. Resume/trigger via supported mechanisms.
8. Monitor sync, health, drift, and SLIs.
9. If the controller reapplies broken state, pause/escalate per runbook and transition to `REMEDIATION_REQUIRED`.

### 12.4. Closing Exceptions with Evidence

To close an emergency change, archive:
- Incident/change ID and decision makers.
- Before/after desired/live snapshots.
- Live patch diff and source commit.
- Controller pause/resume events if any.
- Provider operation ID and runtime verification.
- Field-ownership-aware drift check result.
- Backport/review references.
- SLI/business outcomes and residual risks.
- Exception expiry closure and owner sign-off.

If a field cannot return directly to static source (e.g., dynamic autoscaler output), record the owning controller and expected semantics rather than leaving an infinite exception open.

## 13. Case Study A — Rolling Back `inventory-api` Without GitOps Overwriting It

### 13.1. Situation

Release `v42` of `inventory-api` spikes 5xx errors. On-call identifies `v41` as the latest compatible artifact. Live Deployment runs `v42`; the GitOps app still tracks a revision declaring `v42` with automated self-heal enabled.

Running only a live rollback risks the controller restoring `v42`. Pausing GitOps without updating source leaves prolonged drift and confuses subsequent responders about desired state.

### 13.2. Coordinated Workflow

1. Open incident; verify incident commander/on-call rollback authorization.
2. Resolve Deployment UID, GitOps application, repo path, and revision.
3. Snapshot desired `v42`, live `v42`, rollout status, source revision, and policy.
4. Verify `v41` artifact availability, signatures/trust, and schema compatibility.
5. Pick source-first if the pipeline completes quickly enough; otherwise use emergency live-first.
6. If self-heal fights live changes, pause only that specific application/resource with a timebox.
7. Roll back live to `v41` or push source change through pipeline; record provider operation.
8. Monitor rollout, readiness, DB compatibility, and error rates.
9. Backport `v41` to the authoritative repository under emergency review rules.
10. Render diffs to verify image/config accuracy.
11. Trigger/resume GitOps sync under control.
12. Verify controller syncs the new revision, live remains on `v41`, and `v42` is not reapplied.
13. Close the exception, resume normal reconciliation, and archive evidence.

### 13.3. What to Avoid

- Never pause the entire GitOps controller for one service.
- Never commit `v41` to a non-authoritative repo.
- Never change live images while ignoring config/schema compatibility.
- Never mark the incident resolved merely when rollout completes.
- Never erase `v42` release history or audit trails.
- Never leave emergency exceptions without backport owners/deadlines.

### 13.4. Definition of Done

- Runtime serves the approved release and is healthy.
- Authoritative source reflects `v41` (or newly approved desired state).
- Controller reconciled that revision.
- Zero sync loops or overwrites remain.
- Business SLIs and dependency health pass over the observation window.
- Emergency pause/exception is closed and evidence is traceable.

## 14. Case Study B — Scaling `notification-worker` When HPA/KEDA Owns Replicas

### 14.1. Situation

`notification-worker` runs 8 consumers. Downstream provider rate limits spike alongside queue backlog. On-call wants to throttle concurrency temporarily to protect the downstream. GitOps manages the Deployment; a KEDA `ScaledObject` reads queue metrics and drives an HPA managing replicas.

Scaling the Deployment directly down to 2 is quickly overridden by HPA/KEDA. Editing `replicas` in Git while KEDA keeps higher min/max bounds still allows the autoscaler to scale back up.

### 14.2. Identifying Field Ownership

- GitOps manages the Deployment template and `ScaledObject` spec.
- KEDA watches queue metrics and creates/drives the HPA.
- HPA updates `replicas` per scaling policy.
- Workers process messages with ack/lease semantics.
- Downstream provider enforces its own quotas/rate limits.

Identify who owns **capacity policy**, not merely who owns the Deployment manifest.

### 14.3. Safe Strategy

Options:
- Use a contract-bound platform action adjusting `ScaledObject`/HPA bounds within approved limits.
- Update the declarative source first if the pipeline is fast enough.
- For emergency live-first, narrowly pause overriding controllers (only where supported), apply a temporary cap with expiry.
- Use graceful drain/worker concurrency controls if supported as capabilities.
- Monitor queue lag, in-flight work, DLQs, processing rates, and downstream throttling.
- Backport the capacity policy to the authoritative source before resuming reconciliation.
- Reconcile and confirm no autoscaler bounce occurs.

Never drop replicas so low that backlog/freshness SLOs break. A capacity cap also won't fix rate limits if aggressive retries continue amplifying load.

### 14.4. Post-Incident Review

Record actual capacity over time, queue backlog, provider rate limits, retries/DLQs, cap duration, source updates, and controller resume. Evaluate improving golden paths with adaptive concurrency/backoff instead of relying on emergency production patches.

## 15. Failure Modes and Recovery

### 15.1. Scenario Table

| Failure | Consequence | Response |
|---|---|---|
| Controller overwrites live patch | Incident recurs | Narrow policy-bound pause/reconcile, update source |
| Git committed yet controller won't sync | Prolonged source/live drift | Check auth, health, revision, and sync status |
| Pause expires or forgotten | Other security/config changes stall | Alert, escalate owner, controlled resume |
| Two controllers fight over one field | Oscillation/drift | Identify field owner, transfer ownership |
| Stale IaC plan applied | Unintended resource mutations | Refresh/replan/review before apply |
| Emergency patch hits wrong resource | Unintended blast radius | Halt, restore per runbook, escalate incident |
| Backport conflict | Source cannot update cleanly | Resolve with owner; keep deadlined exception |
| Source update incompatible with runtime | Rollout fails | Pause expansion, verified rollback/recovery |
| Provider timeout post-apply | Uncertain side effects | Reconcile actual state; never blind-retry |
| Controller restarts while paused | Pause persistence varies by tool | Verify live controller state and audit |
| Autoscaler bounce | Capacity swings erratically | Adjust owning source/controller policy |
| Secret controller re-syncs old secret | Rotated credential overwritten | Fix authoritative secret store, follow rotation/revocation |
| Drift monitor loses telemetry | Overwrites go undetected | Alert telemetry gap, manually reconcile state |
| Backport deadline missed | Temporary fix turns permanent | Escalate, restrict new actions, force owner decision |

### 15.2. Partial Failures Must Be Explicitly Represented

An emergency workflow may enter states such as:
- **LIVE_APPLIED_SOURCE_PENDING:** runtime changed, source not yet backported.
- **SOURCE_UPDATED_RECONCILE_PENDING:** source updated, controller not yet converged.
- **RECONCILE_CONFLICT:** controller blocked by field ownership/conflicts.
- **OVERWRITE_DETECTED:** runtime reverted to unwanted value.
- **PAUSE_EXPIRING:** pause window nearing expiration.
- **RECOVERY_REQUIRED:** live state diverges from expected; needs accountable responder.

Never display “Completed” merely because a live patch API call succeeded. The state machine must tell on-call **who owns the next step**.

### 15.3. Never Auto-Resume or Auto-Revert Without Context

Upon exception expiry:
- Backport finished: resume/reconcile and verify.
- Source still stale while live patch protects production: never auto-resume into a fresh incident; escalate to owner/commander.
- Live patch no longer needed: revert via audited workflow and verify.
- Owner/controller unclear: hold for policy review, alert, and restrict further changes.

Auto-resume is safe only when preconditions are evaluated and desired state aligns.

## 16. Testing Coordination Between Live State and Declarative Sources

### 16.1. Test Matrix

| Layer | Positive Test | Negative/Failure Test |
|---|---|---|
| Catalog/source mapping | Accurate repo/workspace/controller | Stale path, wrong owner |
| Resource identity | Accurate UID/revision | Name collision, recreated resource |
| Field ownership | Right manager/controller | HPA/operator/GitOps fighting over field |
| Emergency authz | Valid incident/role/approver | Self-approval, wrong scope |
| Snapshot | Desired/live/controller revisions saved | Stale/missing snapshot |
| Live action | Bounded and verified action | Provider timeout, wrong target |
| Reconciliation coordination | Narrow/timeboxed pause when needed | Broad pause or forgotten resume |
| Backport | Source diff matches field/intent | Wrong repo commit or dynamic fields in Git |
| Resume | Controller converges on new desired state | Reapplies old harmful revision |
| IaC | Fresh plan reviewed | Applying stale plan or manual state edits |
| Secrets/policies | Authoritative source updated | External controller re-syncs old value |
| Audit | Actor, source, controller, diff, evidence | Missing provider ref/backport owner |
| Recovery | Partial failures assigned owners | Blind auto-resume/revert |

### 16.2. Priority Negative Tests

1. Live image rollback while GitOps desired still holds broken version → warns of overwrite risk.
2. Client submits unowned source repo path → `DENIED`.
3. HPA owns `replicas` yet user sends direct scale → adapter requires updating autoscaler policy or denies.
4. Operator-managed child object patched directly → warns child will recreate; redirects to CR/source owner.
5. Emergency pause without expiry/owner → exception creation blocked.
6. User attempts cluster-wide pause when scoped to one app → policy denies.
7. Backport commit alters out-of-scope resources → review gate fails.
8. Resuming sync while source still declares incident-causing value → preflight blocks.
9. Controller restarts mid-pause → workflow verifies actual pause persistence.
10. Terraform plan generated pre-incident console edit → forces refresh/replan/review.
11. External Secrets re-syncs old secret → detects version mismatch, never reports rotation complete.
12. Two controllers compete on one field → detects oscillation and forces ownership resolution.
13. Git outage leaves backport pending → preserves exception owner/deadline and drift alerts.
14. Provider API times out post-live-patch → reconciles before retrying.
15. Backport merges yet controller hasn't synced → state remains `SOURCE_UPDATED_RECONCILE_PENDING`.
16. Runtime stays healthy yet source update is incompatible → exception stays open.
17. Exception deadline passes without source update → escalates rather than blind auto-resume.
18. Desired/effective match while business SLIs still fail → technical closure stays distinct from incident closure.

### 16.3. Fault Injection

In an authorized sandbox, simulate:
- Stopping the GitOps reconciliation worker after a live patch.
- Pushing a new commit while an emergency workflow is under review.
- Changing resource UID between snapshot and apply.
- Timing out provider APIs after applying changes.
- Restarting controllers while pause flags are active.
- Triggering field-manager conflicts.
- Dropping drift telemetry temporarily.
- Failing the backport pipeline after runtime recovered.

Expected outcomes: no blind side-effect retries, no hazardous auto-resumes, durable state/audits, deadlined owned exceptions, and reconciliation resuming only once desired state matches.

## 17. Measuring Coordination Effectiveness

### 17.1. KPIs Beyond Command Execution Speed

| Metric | Meaning |
|---|---|
| **Time to stable recovery** | From incident action until runtime/source/controller/business stabilize |
| **Emergency overwrite rate** | Share of emergency live changes overwritten by controllers |
| **Backport completion rate** | Exceptions brought back to source on schedule |
| **Drift duration** | Time live/source diverge outside ownership contracts |
| **Pause duration** | Time controllers/resources remain paused |
| **Pause expiry breaches** | Unresolved overdue pause exceptions |
| **Reconcile conflict rate** | Controller conflicts/oscillations |
| **Reapply incident rate** | Incidents recurring from stale source reapplication |
| **Evidence completeness** | Snapshots, owners, diffs, provider refs, backports, and verification present |
| **Unowned change rate** | Emergency changes lacking a backport owner |
| **IaC plan rework** | Plans regenerated due to stale state/console edits |
| **Recovery verification rate** | Runtime and source verified independently |

### 17.2. Denominator Definitions

~~~text
emergency_overwrite_rate =
  emergency_live_changes_overwritten_by_controller
  / emergency_live_changes_exposed_to_reconciliation

backport_on_time_rate =
  emergency_changes_backported_before_deadline
  / emergency_changes_requiring_backport

drift_duration =
  time_source_and_live_state_return_to_expected_consistency
  - time_emergency_drift_started

verified_coordination_rate =
  emergency_changes_with_source_owner_controller_and_runtime_verified
  / completed_emergency_changes
~~~

Explicitly define expected drift from autoscaler/controller-managed dynamic fields; counting normal replica fluctuations makes metrics meaningless. Segment by controller, resource type, action, and severity.

### 17.3. Hypothetical Scorecard Example

Out of 40 emergency live changes needing backports:
- 34 returned to source before deadline.
- 4 missed deadlines yet had exception owners and escalation.
- 2 were overwritten by controllers before source updated.
- 1 overwrite caused an incident recurrence.
- 3 pause exceptions exceeded timeboxes.

Never collapse these into one percentage. Fix the 2 overwrites by examining sync policies, ownership, and backport latency; fix the 3 pause breaches via expiry alerts and reconcilers. The goal is not cutting pause counts by banning emergency controls, but **shrinking drift duration and preventing controllers from reapplying hazardous config**.

## 18. Anti-Patterns and Design Principles

| Anti-Pattern | Risk | Better Approach |
|---|---|---|
| Live-patching without finding source owner | Controller overwrites | Resolve source/controller upfront |
| Editing only Git during urgent rollbacks | Slow pipelines prolong incidents | Pick source-first vs. live-first by urgency |
| Live-first without backport deadline | Drift becomes permanent | Exception records, owners, and alerts |
| Cluster-wide controller pause | Unrelated services lose reconciliation | Smallest supported pause scope |
| Pausing without TTL/owner | Forgotten resumes | Timeboxes, expiry alerts, runbooks |
| Editing `replicas` owned by HPA | Autoscaler bounce | Update HPA/KEDA policy at owning source |
| Patching Deployment-managed Pods | Pods recreate from old template | Update Deployment template/source |
| Patching operator-created child objects | Operator reverts changes | Update custom resource/owning source |
| Broad ignore-diff rules | Masks dangerous drift | Reviewed field-level exceptions |
| Forcing field conflicts unreviewed | Lost ownership and controller fights | Clear handoff, source updates, verification |
| Console edits without provider refs | Untraceable changes | Provider audits + change records |
| Applying stale Terraform plans | Recreates/overwrites live fixes | Refresh/replan/review post-emergency |
| Hand-editing IaC state | Breaks mappings, risks destroys | Official state/import workflows |
| Backporting full live snapshots | Freezes dynamic state in source | Backport only team-owned intent |
| Resuming before source updates | Re-triggers incident | Gate resume on desired state |
| Auto-reverting on exception expiry | May restore broken state | Expiry escalates rather than blind auto-revert |
| Closing incidents before controller syncs | Drift and recurrence risks linger | Verify runtime, source, controller, and SLIs |
| Shared Git/provider credentials | No actor attribution | Individual identity + execution principal |
| Auditing only “patch succeeded” | Proves zero convergence | Snapshots, diffs, controller/provider events |
| Not measuring overwrites/backports | Repeat incidents | Drift/overwrite metrics and postmortems |

Core principle: **every emergency live change must have a path back to the declarative source—or an explicit explanation of which other controller owns that field**.

### 18.1. Guardrails Do Not Replace Operational Accountability

Emergency buttons simplify execution without removing the need to understand controller semantics. Operators must know:
- Where desired state will update.
- When controllers could overwrite live changes.
- Which other resources a pause/suspend affects.
- Who owns the backport and when it is due.
- Where to escalate if controllers fail to converge.

Never use an “I take responsibility” checkbox to legitimize unauthorized changes or unowned sources.

## 19. Implementation Roadmap in an IDP

### Phase 1 — Inventory and Ownership

1. Audit service catalog, repos/workspaces, GitOps apps, Helm releases, operators, and IaC ownership.
2. List existing disruptive/emergency actions.
3. Map field ownership across critical resources.
4. Inventory controller sync policies, autoscalers, external secrets, and admission controls.
5. Pick a pilot use case such as deployment rollback.
6. Document support owners, incident paths, and non-goals.

**Output:** traceable source/controller map for a pilot service cohort.

### Phase 2 — Emergency Contracts

1. Define action IDs, parameters, scopes, and supported runtimes.
2. Design emergency change records, source references, and field scopes.
3. Publish source-first vs. live-first selection criteria.
4. Build scoped, expiring pause/suspend adapters where needed.
5. Define backport owners/deadlines and approvals.
6. Design state machine, API, idempotency, and conflict handling.
7. Define evidence and recovery verification.

**Output:** testable coordination workflows requiring zero ad-hoc controller bypasses.

### Phase 3 — GitOps/IaC/Runtime Integration

1. Connect catalog/resource resolver to repo/workspace/controller refs.
2. Read desired/live/revision/`managedFields` and controller states.
3. Build adapters for source updates, live actions, and reconcile status.
4. Integrate HPA/KEDA/operator ownership where relevant.
5. Add drift detection and overwrite/pause-expiry alerts.
6. Persist provider-native audit refs and diffs.
7. Run negative/fault tests in sandboxes.

**Output:** end-to-end coordinated emergency actions.

### Phase 4 — Controlled Incident Pilot

1. Pick an on-call/service owner cohort with runbooks.
2. Drill both live-first and source-first rollbacks.
3. Simulate controller overwrites, pipeline outages, and backport conflicts.
4. Measure time to stable recovery, drift duration, and evidence completeness.
5. Audit unclear HPA/operator/IaC ownership cases.
6. Refine policies and UX from post-incident reviews.

**Output:** support decisions per action/runtime without blanket production enablement.

### Phase 5 — Standardization and Continuous Operations

1. Extend source/controller mapping across all golden paths.
2. Require owners/deadlines on all emergency drift.
3. Monitor pause exceptions and overdue backports.
4. Eliminate source-of-truth conflicts and dual writers.
5. Version adapters/APIs and migration contracts.
6. Periodically review audits, security policies, and controller upgrades.
7. Feed lessons learned into service onboarding templates.

**Output:** clear return paths from incident fixes to desired state, fewer overwrites, and shorter drift.

### 19.1. Roles and Responsibilities

| Role | Responsibility |
|---|---|
| Incident commander | Urgency, scope, and incident authorization decisions |
| On-call/service owner | Service verification, execution/recovery, and backporting |
| Platform/GitOps owner | Controller behavior, pause/resume, source mapping |
| IaC/cloud owner | Workspace/state/provider plans and resource ownership |
| Security/IAM owner | Permissions, break-glass, policy exceptions |
| Dependency owner | Assessing impact on shared services/data |
| Reviewer/approver | Reviewing diffs, source changes, and exceptions per policy |
| IDP product owner | Workflow UX, API contracts, metrics, and support matrix |

One person may wear multiple hats, yet **actor, approver, source owner, and controller owner must stay clearly identified**.

## 20. Checklist and Practical Exercises

### 20.1. Pre-Emergency-Live-Change Checklist

**Source and Ownership**
- [ ] Service owner, environment, resource UID, and controller identified.
- [ ] Authoritative source/repo/workspace/platform API identified.
- [ ] Field owner, HPA/KEDA/operator/secret controller/admission identified.
- [ ] Desired revision, live revision, and observed state snapshotted before mutating.
- [ ] Verified no unexpected competing source/controller writes the target field.

**Authorization and Coordination**
- [ ] Incident/change ID, actor, approver, and urgency recorded.
- [ ] Action/parameters/target scopes and policies are clear.
- [ ] Source-first vs. live-first selected with documented rationale.
- [ ] Any controller pause uses minimum scope, expiry, owner, and resume plan.
- [ ] Backport owner/deadline and overdue escalation defined.
- [ ] No broad controller pauses without blast-radius assessment.

**Execution and Recovery**
- [ ] Snapshots/diffs and provider references preserved.
- [ ] Action enforces idempotency, timeouts, and verification.
- [ ] Live effects, dependencies, and SLIs verified.
- [ ] Only source-owned declarative intent backported.
- [ ] Rendered/plan diffs reviewed prior to reconciliation.
- [ ] Reconciliation triggered/resumed under control.
- [ ] Source, controller, runtime, and business outcomes verified.
- [ ] Exceptions closed or escalated rather than blindly auto-reverted/resumed.

**Evidence and Aftercare**
- [ ] Actor, approver, executor, source revision, controller, and resource IDs recorded.
- [ ] Before/after diffs, pause/resume events, provider ops, and verification logged.
- [ ] Drift/overwrites and pause expirations monitored.
- [ ] Incident/postmortem links, residual risks, and owners persisted.
- [ ] Runbooks/golden paths updated to cut down repeated manual patches.

### 20.2. Exercise A — Live-First Rollback and GitOps

Production `inventory-api` runs `v42`, spiking 5xx errors. GitOps auto-sync/self-heal is enabled and source declares `v42`. On-call wants an immediate live rollback to `v41`.

Do the following:

1. Identify desired/live/controller states.
2. List sources and evidence to inspect.
3. Choose source-first vs. live-first based on urgency.
4. Design pause scope if needed and explain why not cluster-wide.
5. Describe live rollback, verification, and backporting `v41`.
6. Define sync-resume conditions and Definition of Done.
7. List three failure modes if source stays unupdated.

**Passing criteria:** controllers cannot silently redeploy `v42` without detection.

### 20.3. Exercise B — HPA/KEDA Owning Replicas

`notification-worker` has a GitOps-managed Deployment, a queue-lag KEDA `ScaledObject`, and an HPA controlling replicas. On-call scales down to 2, yet HPA scales back up to 10.

Do the following:

- Identify field/resource owners at each layer.
- Explain why patching the Deployment does not stick.
- Propose a temporary capacity action targeting the rightful owner.
- Design expiry/backport/restore policies.
- Pick metrics checking queue lag, in-flight messages, and downstream rate limits.
- Design a test proving zero autoscaler bounce.

### 20.4. Exercise C — Terraform Drift After Console Edits

During an incident, on-call edits a cloud firewall rule in the console to block malicious traffic. Terraform config/state still holds the old rule, and the next plan proposes reopening it.

Do the following:

1. Record resource ID, workspace, state version, and provider operation reference.
2. Determine when to refresh/replan.
3. Update the authoritative source and review the plan.
4. Explain avoiding manual state-file edits.
5. Check dependencies/routes and verification before applying.
6. Define an emergency exception if a Git/provider outage persists.
7. Specify conditions to close drift.

### 20.5. Exercise D — Secret Controller Overwriting New Credentials

A secret leaked; on-call revoked the old credential and updated the live Secret. An External Secrets controller keeps syncing the old value from the secret manager.

Design:
- Security response and rotation sequence.
- Authoritative secret source to update.
- Consumer migration/overlap or emergency revocation policy.
- Verification that the controller stops re-syncing the old secret.
- Audit evidence free of plaintext secrets.
- Recovery and post-use review.

### 20.6. Exercise E — Incident Workflows and Metrics

Out of 30 emergency live changes:
- 24 were backported before deadline.
- 3 missed deadlines yet had owners/escalation.
- 3 were overwritten by controllers; 1 caused an incident recurrence.
- 2 controller pauses exceeded timeboxes.

Do the following:

1. Calculate on-time backport rate and overwrite rate across live changes exposed to reconciliation (assuming all 30 were exposed).
2. Propose two alerts for pause expiry and backport deadlines.
3. Analyze why overwrites could stem from source owners, sync policies, or backport latency.
4. Propose one verifiable product workflow improvement.
5. Explain why KPIs shouldn't be gamed by removing pauses or approvals.

### Self-Check Questions

1. How do desired state, live state, and last-applied state differ?
2. Why can a single resource have multiple controllers?
3. Why must field ownership be known before emergency patches?
4. When is source-first appropriate?
5. When can live-first be justified?
6. Why does live-first require a backport owner and deadline?
7. Which workloads can pausing reconciliation affect?
8. Why is a cluster-wide pause its own risk?
9. Which fields can HPA/KEDA and GitOps fight over?
10. Should server-side apply conflicts be solved casually with force apply?
11. Why do direct Pod patches rarely persist?
12. How does Terraform state differ from Terraform configuration?
13. Why must state files never be hand-edited to erase drift?
14. How can a secret controller overwrite a rotation?
15. When is ignore-diff helpful versus dangerous?
16. What problems can backporting a full live snapshot cause?
17. What conditions allow resuming reconciliation?
18. If runtime is healthy while source stays stale, is the exception closed?
19. How do you measure emergency overwrite rate and drift duration?
20. Why does an HTTP 200 operation not prove source, runtime, and controller are aligned?

**Completion criteria:** explain the full chain **incident intent → source/controller ownership → desired/live snapshot → authorization → coordination → bounded emergency action → verification → backport → controlled reconciliation → audit/closure**.

## Conclusion

**Coordinating emergency operations with declarative sources to prevent overwrites** is a vital IDP operational capability. Reconciliation converges systems toward desired state, yet if on-call edits live state while declarative sources retain stale config, controllers can reintroduce errors. Conversely, rushed source updates can propagate unverified config across resources.

Sound workflows start by identifying **sources of truth, controllers, and field ownership**, snapshotting desired/live states, and choosing source-first or emergency live-first by urgency. When reconciliation must pause, use supported mechanisms with narrow scopes, timeboxes, owners, and resume plans. Emergency live changes require evidence, verification, and **backporting to the authoritative source**—followed by controlled reconciliation and verification across runtime, controller, and business outcomes.

The goal is not preventing all drift at any cost, but **managing exceptions deliberately—never letting controllers overwrite active recovery, never leaving orphaned live patches, and returning systems cleanly to verifiable declarative consistency**.
