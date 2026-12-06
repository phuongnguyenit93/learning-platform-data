# Assigning Implementers, Approvers, and Incident Responders

In the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module, deployment preparation goes beyond preparing images, manifests, and release commands. Teams must clearly establish who executes each step, who holds authority to advance changes, and who coordinates if a release degrades the service. These three responsibilities must be aligned before opening the deployment window.

Role assignment is especially critical when selecting Recreate, Rolling Update, Blue-Green, or Canary. Each strategy has distinct traffic shifting mechanics, resource consumption, and blast radius. Without designating who monitors health, who calls a halt, and who executes rollback, teams waste precious minutes debating while the service is degraded.

After this lesson, learners can distinguish the responsibilities of implementers, approvers, and incident responders; build a RACI matrix; define Go/No-Go, pause, and rollback authorities; and organize handoffs and incident coordination on Kubernetes or cloud platforms.

## 1. Why Assign Roles Before Deployment?

A release spans many activities: confirming change scope, verifying data compatibility, approving the plan, deploying resources, shifting traffic, monitoring metrics, deciding to proceed or roll back, and verifying service stability. These tasks are often spread across multiple individuals or teams.

When authority is ambiguous, common breakdowns occur:

- The implementer unilaterally proceeds even though error rates crossed agreed thresholds.
- The approver does not know who is operating on the cluster or cloud, preventing confirmation of live status.
- An on-call responder spots an issue but does not know who is authorized to pause the rollout or revert routes to the old version.
- Multiple people edit configurations or trigger rollbacks simultaneously, causing conflicting changes and confusion over which state is active.
- Someone holding required access or domain knowledge is unavailable during the deployment window, forcing delays to find a substitute.

Clear role assignment gives every decision a single accountable owner, every action a designated operator, and keeps stakeholders informed at the right times. It also creates an audit trail: who approved, who deployed, who observed, who authorized rollback, and what the final outcome was.

## 2. Three Core Responsibilities

### 2.1. Implementer / Operator

The implementer directly executes the change according to the approved plan. This role may be filled by a DevOps engineer, SRE, platform engineer, or service engineer granted permissions in the target environment.

Before deployment, the implementer must:

- Confirm the exact service, environment, namespace, image version, manifests, and change scope.
- Verify access permissions, tooling, connectivity, and required resources; know how to revert to the previous version.
- Review the runbook, traffic-shifting steps, health checks, stop conditions, and rollback commands.
- Confirm with the approver that start preconditions are met; never unilaterally expand scope beyond the approved change.

During deployment, the implementer:

- Executes steps sequentially and announces key checkpoints.
- Monitors command outputs, Pod or instance statuses, endpoints, health checks, and alerts.
- Logs timestamps, versions, key commands or actions, outcomes, and any deviations from plan.
- Pauses the rollout whenever pre-defined stop conditions trigger or live state diverges significantly from the plan.
- Proceeds, shifts traffic, or rolls back strictly within delegated authority and agreed procedures.

The implementer must never conceal operational mistakes or silently relax risk thresholds mid-release. When encountering errors outside the runbook, notify the coordinator and decision maker while preserving diagnostic evidence.

### 2.2. Approver

The approver evaluates whether a change meets the conditions to begin or advance to the next stage. Depending on organizational process, this may be a service owner, change manager, engineering lead, or delegated authority.

The approver must inspect:

- Scope, target environment, timing, and expected impact of the change.
- Test results, risk assessment, API and data compatibility, migration plan, and backup readiness if applicable.
- Whether the deployment strategy fits downtime tolerance, resources, and rollback needs.
- Confirmation of the implementer, observer, incident responder, and backups/alternates.
- Readiness of dashboards, alerts, SLOs, stop thresholds, success criteria, and notification plans.

The approver issues the **Go / No-Go** decision at the scheduled time. Go means mandatory conditions are met and execution may begin within the approved scope. No-Go means deferring or canceling the change until missing conditions are resolved. If data safety, system health, or rollback capability remains unverified, deferring is a valid outcome.

The approver also defines upfront which deviations require re-approval—such as changing the image, widening user exposure, altering migrations, exceeding downtime bounds, or skipping a check. Avoid requiring re-approval for every routine step already covered in the runbook, as that slows response without adding meaningful control.

### 2.3. Incident Responder

The incident responder is engaged when a release degrades service quality or availability. This may be the service's on-call engineer, SRE, platform engineer, DBA, or domain specialist for the affected component.

In practice, distinguish two responsibilities often grouped under this label:

- **Incident Commander (IC):** coordinates the incident, assesses severity, assigns investigators, maintains a single communication channel, tracks impact, and coordinates recovery decisions. The IC owns overall cadence and incident status.
- **Technical Responder:** investigates and remediates technical issues within an assigned component—such as the application, Kubernetes, networking, database, queue, or cloud load balancer. They collect evidence, propose mitigations, and execute technical actions within authorized permissions.

In small teams, one person may wear both hats. For critical services or major incidents, separate the coordinator from hands-on responders so the IC maintains the big picture without missing communications.

Incident responders must know how to recognize impact, trigger runbooks, call a rollout halt, switch to mitigations, and confirm recovery. They must hold appropriate access or know how to summon someone with access. Never hand broad administrative access to every on-call engineer; enforce least privilege alongside a prepared emergency break-glass escalation process.

## 3. Supporting Roles and Final Accountability

The three core roles often benefit from a release coordinator or service owner. This person owns the plan, gathers evidence, confirms attendance, and summarizes results—without necessarily running commands or acting as approver.

A typical structure includes:

| Role | Primary Responsibility | Decision or Output |
|---|---|---|
| Release Owner / Service Owner | Coordinate plan, confirm scope and readiness, track release outcomes | Release plan, Go/No-Go recommendation, completion sign-off |
| Implementer / Operator | Execute changes and log results | Deployment actions, traffic shifts, rollout pause, or authorized rollback |
| Approver | Assess risk and authorize changes within policy | Go/No-Go decision and necessary exception approvals |
| Incident Commander | Coordinate response during incidents | Assign tasks, set update cadence, coordinate recovery |
| Technical Responder | Investigate and fix technical components | Diagnostic evidence, mitigations, technical verification |
| Observer / Scribe / Communications | Watch dashboards, log decisions, update stakeholders | Timeline, observed metrics, and status updates |

One individual may hold multiple roles in smaller teams, provided they explicitly state which role they are acting in at each moment. For high-risk changes, keep approval independent from execution in line with organizational change-management policy.

## 4. Using a RACI Matrix to Prevent Gaps

RACI clarifies responsibility for every activity:

- **R — Responsible:** person who directly performs the task.
- **A — Accountable:** person ultimately answerable for the outcome with corresponding decision authority. Each activity should have exactly one A.
- **C — Consulted:** person providing input before decisions or execution.
- **I — Informed:** person kept updated on progress or outcomes.

Example matrix for a production deployment:

| Activity | Release Owner | Implementer | Approver | Incident Commander | Technical Responder / Observer |
|---|---|---|---|---|---|
| Define scope and plan | A/R | C | C | I | C |
| Verify manifests, tests, and data compatibility | A | R | C | I | C |
| Confirm dashboards, stop thresholds, and rollback | A | R | C | C | C |
| Make Go/No-Go decision | R | C | A | I | I |
| Execute deployment per plan | A | R | I | I | C |
| Monitor health and report checkpoints | A | R | I | C | R |
| Coordinate when an incident occurs | C | R | I | A/R | R |
| Diagnose affected components | I | C | I | A | R |
| Decide rollback within delegated scope | C | C | I | A | C |
| Execute decided rollback | I | R | I | A | C |
| Confirm service recovery and close incident | A | C | I | R | R |
| Conduct release retrospective and lessons learned | A/R | C | I | C | C |

This matrix is an example to adapt to your team's real structure. For "monitoring," an independent observer can watch dashboards while the implementer runs commands. For diagnosis, the IC coordinates overall response while technical responders perform specialist investigation. If your organization uses different approval or privilege structures, modify the matrix to match policy rather than copying it mechanically.

## 5. Pause, Resume, and Rollback Authority Must Be Pre-Defined

Pre-deploy Go/No-Go and mid-deploy rollback are separate decision points. Teams must agree on authority for each decision type upfront.

| Decision | Primary Owner | Conditions to Agree Upon |
|---|---|---|
| Start deployment | Approver | Checklist passed, valid window, exact scope, on-call coverage present |
| Pause rollout | Implementer holds safe-stop authority; IC may request stop | Metrics breach threshold, health checks fail, rollout stalls, or discrepancy found |
| Resume after checkpoint | Release Owner per approved criteria; escalate to Approver if scope changes | Metrics healthy, no critical alerts, resume criteria satisfied |
| Rollback per defined thresholds | IC coordinates; Implementer executes | Runbook and rollback authority pre-approved; trigger criteria documented |
| Exceptions or out-of-scope changes | Approver or policy-authorized delegate | Re-evaluate risk, data, downtime, and business impact |

The implementer should always be empowered to stop an ongoing operation when clear danger appears. Safe pauses are generally reversible and buy evaluation time. Resuming after a pause must follow agreed criteria.

Never force the IC to convene a new approval meeting for an emergency rollback if trigger conditions and authority were pre-approved in the runbook. Conversely, if an action exceeds delegated authority—such as a destructive schema change or multi-service impact—summon the authorized decision maker. Document these rules in the plan so nobody argues about authority mid-incident.

## 6. Role Breakdown by Deployment Strategy

### 6.1. Recreate

Recreate stops the current version before creating the new version for the same workload. The approver must sign off on the downtime window, acceptable impact, and user communication. The implementer verifies the old image, new image, stop/start order, startup duration, and health checks. Incident responders must stand ready if the new version fails to start or post-migration data proves incompatible with the old version.

Before starting, designate who holds authority to abort the release if downtime exceeds bounds. The runbook must define a deadline for reverting to the old version—never wait indefinitely while the service has zero healthy endpoints.

### 6.2. Rolling Update

Rolling Update replaces Pods incrementally, so `v1` and `v2` may serve concurrently during transition. The implementer configures `maxSurge`, `maxUnavailable`, and readiness probes, and tracks rollout progress. The approver confirms both versions are compatible with databases, APIs, messages, and caches during coexistence.

Observers or responders watch error rates, latency, Ready/NotReady Pod counts, and resource utilization. If the rollout hangs or quality degrades, the IC calls a pause and coordinates the decision to proceed or roll back per approved thresholds.

### 6.3. Blue-Green

Blue-Green keeps both the current and new environments running simultaneously. The implementer deploys and validates Green, confirms health checks, and switches routes or selectors per plan. The approver confirms Green passed tests, has sufficient capacity, and is compatible with shared data before cutting over production traffic.

Responders must know which route sends traffic back to Blue, who holds route-switching permissions, and what triggers a switchback. Blue remains a viable rollback target only while it stays healthy, retains capacity, and can still read data Green may have written.

### 6.4. Canary

Canary sends a fraction of traffic to the new version and gradually scales up as metrics stay healthy. The approver signs off on ramp increments, observation intervals, metrics, and stop thresholds. The implementer configures weighted routing or rollout tools, verifies actual observed weights, and logs each checkpoint.

Responders monitor differences between canary and stable groups across error rates, latency, and business metrics. When canary breaches thresholds, the IC orders weights reverted to stable; the implementer executes the change and technical responders investigate root cause. Never increase weights solely because Pods are `Ready` if business metrics fail criteria.

## 7. Preparing Handoffs and Deployment-Window Communications

Before the release window opens, the Release Owner should circulate a brief summary to all participants containing:

- Service name, environment, change ID, current version, and target version.
- Start time, expected end time, allowed downtime, and primary communication channel.
- Named implementer, approver, IC, technical responders, observer, and backups; confirmation of availability.
- Deployment steps, checkpoints, metrics, stop thresholds, success criteria, and rollback commands/actions.
- Dependencies potentially impacted: databases, queues, caches, APIs, DNS, ingress, load balancers, or third-party services.
- Status update cadence and who notifies support teams or users.

During deployment, use a single primary coordination channel to avoid fragmented updates. The implementer announces high-impact actions—such as stopping Pods, running migrations, or switching routes—before executing them. The observer records timestamps and outcomes. The IC announces when an incident is declared, updates severity/impact, and coordinates responding teams. The Release Owner maintains alignment with the service owner and business stakeholders.

During shift handoffs, the outgoing owner must state clearly which version currently receives traffic, which rollout step is active, any anomalous metrics, actions already taken, pending decisions, and whether rollback conditions remain valid. Never hand off with just "currently deploying."

## 8. Hands-On Example: Deploying `v2` of the Checkout Service on Kubernetes

Suppose the team prepares to release `checkout:v2` for a six-replica Deployment. `v2` includes a database schema change and deploys via Rolling Update. The team assigns roles as follows:

| Person / Role | Assignment in Example |
|---|---|
| Linh — Release Owner | Coordinates schedule, verifies checklist, communicates with service owner |
| Minh — Implementer | Inspects manifests, executes rollout, monitors Pods, and runs rollback if directed |
| An — Approver | Reviews migration, `v1`/`v2` compatibility, stop thresholds, and issues Go/No-Go |
| Huy — Incident Commander | Coordinates if error rates or latency breach thresholds; pages specialists as needed |
| Database & SRE Teams — Technical Responders | Check migrations, connection pools, metrics, and recovery readiness |

**Before release:** An confirms the migration uses compatible expansion, `v1` can still read the schema after adding the new field, and backups/recovery plans are verified. Minh verifies images, namespace, replicas, probes, `maxSurge`, `maxUnavailable`, and the previous revision. Linh confirms attendance, active dashboards, and announced schedule. An grants Go.

**During rollout:** Minh starts the update and announces each checkpoint. SRE watches Ready Pods, error rates, and p95 latency; the Database team monitors connections and queries. Linh records timestamps and outcomes. If a `v2` Pod repeatedly fails readiness or error rates exceed threshold, Minh pauses the rollout and alerts Huy.

**When an incident occurs:** Huy declares an incident, assigns SRE to inspect logs and Database to inspect the migration, and orders holding rollout state to prevent widening impact. Under the approved runbook, Huy authorizes rollback within delegated scope; Minh runs `kubectl rollout undo deployment/checkout` if the prior revision remains valid. The Database team verifies `v1` reads data written by `v2`. Linh updates stakeholders.

**After recovery:** Huy confirms metrics returned within acceptable bounds and closes incident coordination. Linh summarizes final serving version, timeline, and actions taken. Engineering creates follow-up tasks for root-cause analysis and fixing the migration or application before the next release attempt.

Illustrative command for the implementer to monitor rollout:

```bash
kubectl rollout status deployment/checkout
```

Illustrative rollback command:

```bash
kubectl rollout undo deployment/checkout
```

Run rollback commands only after confirming the exact deployment, namespace, permissions, and runbook conditions. `rollout undo` reverts the workload revision; it does not automatically undo database migrations or restore data written in a new format.

## 9. Role-Assignment Checklist Before Pressing Deploy

### People and Authority

- [ ] Primary implementer and backup designated.
- [ ] Approver authorized for the target environment and risk level designated.
- [ ] On-call IC and technical responders designated; availability confirmed for the entire deployment window.
- [ ] Authorities to pause rollout, decide rollback, and execute rollback clearly defined.
- [ ] Required access permissions verified; no reliance on unavailable personal accounts.

### Plan and Evidence

- [ ] Change has clear scope, versions, environment, timing, and impact.
- [ ] Test results, health checks, and data compatibility reviewed.
- [ ] Dashboards, baselines, alerts, and stop thresholds ready.
- [ ] Runbooks exist for traffic shifting, rollout pause, and rollback.
- [ ] Method exists to verify the old version still works with new data during the rollback window.
- [ ] Communication channels, update schedule, and stakeholder notifiers defined.

### Go/No-Go and Closure

- [ ] Approver recorded the Go/No-Go decision.
- [ ] Every key checkpoint has an assigned observer and continuation decision maker.
- [ ] In an incident, the IC knows how to activate the response workflow and engage specialists.
- [ ] Post-release owner designated to verify stability, update the change record, and summarize outcomes.

If an implementer, approver, or responder is unavailable during the deployment window, defer risky changes according to organizational policy. Even a sound technical plan can fail if nobody is accountable for decisions and actions when the critical moment arrives.
