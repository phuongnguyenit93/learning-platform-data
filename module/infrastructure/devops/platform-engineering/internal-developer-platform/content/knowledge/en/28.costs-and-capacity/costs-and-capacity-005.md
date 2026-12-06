# Detecting Expired Temporary Environments and Unused Resources

A pull request was merged two weeks ago, yet its preview environment is still running. Its namespace was deleted, but the database, load balancer, public IP, and snapshot remain. On another cluster, a staging service has nearly zero CPU usage for three days while waiting for a scheduled test cycle. A database sees zero application traffic yet still runs month-end reporting. The cost dashboard flags many low-activity resources, but you cannot conclude all of them should be deleted.

This is the challenge of detecting **expired temporary environments** and **unused resources**. Accurate detection cuts costs, reclaims capacity, and shrinks the attack surface. False detection can disrupt live services, destroy data, break testing, or wipe required audit evidence.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the Internal Developer Platform (IDP) is designed as **an internal product** helping developers self-create services, provision resources, and deploy via golden paths. The service catalog, templates, self-service APIs, guardrails, platform operations, and developer experience metrics must coordinate to know which resources still serve a purpose, which have outlived their lease, and who is accountable for action.

Core principle:

> **Low-activity signals only generate candidates for investigation; lifecycle metadata, ownership, dependencies, retention, and policy decide the action. Detection, approval, reclamation, and verification must remain distinct steps with explicit states and evidence.**

## 1. Why Detect Unused Environments and Resources?

Cloud and platform resources can keep incurring charges long after their original purpose has ended:

- Preview environments still running after pull requests close.
- Namespaces deleted while external databases or load balancers persist.
- Persistent volumes, snapshots, public IPs, or DNS records lacking consumers.
- Databases provisioned for completed experiments remaining active.
- Queues/topics left behind after workloads end.
- CI runners, caches, or artifact storage accumulating over time.
- Reservations holding GPU/capacity past their booking windows.
- Log indices or backups retaining data from decommissioned environments.

These issues cause:

1. **Cost leakage:** spend continues without generating value.
2. **Capacity waste:** shared pools are tied up by unneeded resources.
3. **Security exposure:** stale endpoints, credentials, or identities linger.
4. **Operational complexity:** inventory fills with resources lacking clear owners.
5. **Noisy-neighbor risk:** temporary workloads occupy other services' quota/capacity.
6. **Audit uncertainty:** nobody knows which resources must be kept or who decided.

The goal is not to delete every quiet resource. The goal is to detect the right targets accurately, verify purpose, and move them into the right lifecycle state.

## 2. Distinguishing Expired, Idle, Orphaned, and Unused

These terms are often used interchangeably, yet describe distinct situations:

| Status | Meaning | Example | First Action |
| --- | --- | --- | --- |
| **Expired environment** | Lease/TTL has elapsed per lifecycle policy. | Preview expired after 72 hours. | Evaluate renewal or decommission. |
| **Idle environment** | Environment is still valid, but activity sits below baseline for a period. | Dev sandbox with zero traffic for 5 days. | Verify usage schedule and owner. |
| **Orphaned resource** | No reliable owner, parent environment, or binding can be found. | Disk remaining after namespace deletion. | Reconcile inventory and provenance. |
| **Unattached resource** | Resource lacks any provider-level attachment/consumer. | Public IP detached from NIC/load balancer. | Check ownership and dependencies. |
| **Unused candidate** | Multiple signals suggest the resource may no longer have a purpose. | DB with zero connections and no scheduled jobs. | Create a candidate for review. |
| **Retained resource** | Intentionally preserved under retention, incident, or business policy. | Snapshot retained for audit. | Preserve per policy with owner/expiry. |

**Expired does not mean unused; idle does not mean orphaned; orphaned does not automatically permit deletion.** An environment past TTL may be supporting an active incident. A resource without an owner mapping could be critical shared infrastructure.

## 3. Environment, Incarnation, Resource, and Binding

Accurate detection requires separating these entities:

| Entity | Meaning | Example |
| --- | --- | --- |
| Service | Business component and owner. | orders-api |
| Environment | Usage context. | orders-pr-217 |
| Incarnation | Specific creation instance of an environment. | run-04 |
| Resource | Provider-managed resource. | db-628 |
| Binding | Relationship between environment/service and resource. | preview using dedicated topic |
| Lease | Time-bounded usage entitlement. | Expires at 18:00 UTC |
| Consumer | Workload/job actively using the resource. | orders-worker-preview |
| Owner | Accountable team/individual. | team-checkout |

Environment names can be reused. A preview may be recreated multiple times for the same PR ID under different incarnations. Detection jobs must bind candidates to environment ID, incarnation ID, generation, and provider resource ID so old candidates never touch newer incarnations.

### Lifecycle Metadata Example

~~~yaml
environment:
  environmentId: orders-pr-217
  incarnationId: run-04
  generation: 12
  serviceId: orders-api
  ownerTeamId: team-checkout
  environmentClass: preview
  createdAt: "2026-12-01T09:00:00Z"
  lastRenewedAt: "2026-12-02T09:00:00Z"
  expiresAt: "2026-12-04T09:00:00Z"
  lifecycleState: Active
  purposeRef: pull-request-217
~~~

Illustrative schema. Expiry timestamps must use consistent timezone/format standards; the backend must verify owner and generation from the registry.

## 4. Leases and TTLs: The Basis for Detecting Expired Temporary Environments

A **lease** grants usage rights for an environment/resource over a bounded interval. **TTL (time to live)** defines the default duration before a lease expires.

A temporary environment should carry:

- `createdAt`.
- `expiresAt`.
- `defaultTTL` and `maximumLifetime`.
- `lastRenewedAt`.
- `ownerTeamId` and `serviceId`.
- Purpose/ticket/PR reference.
- Renewal policy and approver.
- Cleanup policy and retention class.

Examples:

| Environment Class | Illustrative Default TTL | Renewal |
| --- | ---: | --- |
| Preview | 72 hours | Auto-renew while PR stays open or owner confirms. |
| Development sandbox | 7 days | Owner renews as needed. |
| Integration test | 24 hours | Test workflow may renew during execution. |
| Performance test | Booking window | Requires approval beyond booking window. |
| Staging | No short default TTL | Governed by release/lifecycle policy. |

Values must adapt to workloads and organizational policy. Production and long-lived staging require separate lifecycles and must not inherit preview TTLs.

## 5. Data Sources for Detection

No single source suffices to prove a resource is unused.

| Source | Data | Answers |
| --- | --- | --- |
| Environment registry | Lease, owner, purpose, state, generation | Has the environment expired? |
| Service catalog | Service owner, criticality, contacts | Who is accountable? |
| Cloud inventory | Resource IDs, attachments, state, tags | Does the resource exist and what is it attached to? |
| Kubernetes API | Namespaces, pods, PVCs, events, finalizers | Do workloads/objects still exist? |
| IaC/provisioning records | Resource provenance and bindings | Which request created the resource? |
| Metrics/telemetry | CPU, memory, requests, connections, bytes | Has activity been persistently low? |
| Logs/traces | Requests, jobs, errors, scheduled activity | Is there rare or scheduled workload activity? |
| Billing exports | Spend, usage, SKU, resource ID | Is the resource still incurring charges? |
| IAM/secret inventory | Principals, grants, last activity | Is the identity still in use? |
| Data catalog/retention | Classification, holds, expiry | Must the data be retained? |
| Schedulers/CI systems | Bookings, pipelines, upcoming runs | Does the resource have scheduled future use? |

Every source needs freshness timestamps and reliability scores. Missing telemetry does not mean zero usage; presence in provider inventory does not mean an owner is known.

## 6. Inventory and Resource Identity

A detection pipeline needs a normalized inventory recording:

- Provider, account/project, region/zone.
- Provider resource ID and resource type.
- Service/environment/incarnation/binding IDs.
- Owner, operator, and cost center.
- `createdAt`, `lastObservedAt`, `lastAttachedAt`.
- `managedBy`/provisioning source.
- Resource lifecycle class.
- Data classification/retention reference.
- Current state and dependency references.

Resource names and tags aid search, not unique identity. Provider IDs are scoped by account/region; identical ID strings may not be unique across providers or tenants.

### Provenance

Provenance explains how a resource came to exist:

- Self-service request ID.
- Template/profile version.
- IaC workspace/state reference.
- Controller/custom resource UID.
- Provider operation ID.
- Parent environment/incarnation.

If a resource lacks provenance, flag it as an unknown/orphan candidate and investigate. Never guess ownership from naming prefixes.

## 7. Signals of an Expired Environment

Strong signals:

- `expiresAt` has passed.
- Lease was not renewed within the policy window.
- Pull request/ticket/project reference closed.
- Booking or test run completed.
- Environment registry transitioned to Expired.
- Owner requested termination.

Supporting signals:

- Zero ingress traffic.
- Zero active jobs or sessions.
- Workload replicas at zero.
- No future scheduled runs.
- Low resource usage over a sufficient window.

The `expiresAt` timestamp is the authoritative lifecycle signal when registry and policy are valid. Low traffic only supports the assessment; it should not replace leases.

## 8. Signals of Potentially Unused Resources

Depending on resource type, signals include:

- No attachments or consumer references.
- Zero traffic/requests/connections over an observation window.
- CPU, memory, I/O, or network below threshold over an extended period.
- Database with zero active sessions, queries, or scheduled jobs.
- Queue/topic with no producers/consumers and zero backlog.
- Disk/volume with no mounts or attachments.
- Public IP/load balancer with zero targets.
- Snapshot/backup lacking retention owner or restore dependency.
- Secret/certificate lacking consumer references or recent usage.
- Reservation with no workloads during its booking window.

One signal alone is rarely enough. A database with no queries for 24 hours may still serve a report running on the last day of the month.

## 9. Distinguishing Idle from Intentional Low Traffic

A workload can have low activity and remain completely valid:

- Weekly/monthly batch jobs.
- Disaster recovery standbys.
- Pre-warmed caches ahead of peak hours.
- Off-season seasonal services.
- Staging active only during release windows.
- Databases serving periodic reporting or reconciliation.
- Reserved capacity for failover or peaks.
- Security scanners and scheduled maintenance.

Detection must recognize **expected activity patterns**. Flag a resource as idle only when the observation window covers its activity cycle and no valid upcoming schedule exists.

## 10. Observation Windows and Usage Thresholds

Thresholds depend on resource class:

| Resource | Signal | Illustrative Window |
| --- | --- | --- |
| Preview workload | No ingress/jobs, TTL expired | Lease expiry + grace period |
| Dev VM | Low CPU/network/sessions | 3–7 days |
| Database | Low connections/queries/I/O | 7–30 days or across batch cycle |
| Queue/topic | Low producer/consumer/backlog | 7–14 days plus schedule check |
| Disk/volume | Unattached | Provider state + grace |
| Public IP | Unattached | Provider state + owner check |
| Snapshot | No restore reference, retention expired | Per data policy |
| CI runner | No jobs in pool | 7–30 days by workload pattern |

These are policy design examples, not universal defaults. Production databases, security systems, and disaster recovery require longer windows or automatic exclusion.

### Handling Missing Telemetry

If metrics are absent, collectors fail, or provider APIs time out, mark status as `Unknown`/`InsufficientEvidence`. Never treat missing data as zero usage or generate destructive recommendations from gaps.

## 11. Multi-Dimensional Candidate Classification

A detection engine can classify candidates into:

| Candidate Class | Primary Evidence | Risk Level |
| --- | --- | --- |
| Expired temporary environment | Lease expired, purpose completed | Low to medium depending on resource |
| Idle non-production workload | Sustained low usage, known owner | Medium |
| Orphaned compute/storage | Parent/binding lost, provider resource remains | Medium to high |
| Unattached network resource | Provider confirms no attachment | Low to medium |
| Unused stateful resource | Low activity, holds data | High |
| Stale reservation | Booking expired, no consumers | Low to medium |
| Retained resource | Active hold/retention record | Not a cleanup candidate |
| Unknown owner/usage | Missing provenance or telemetry | High; requires review |

Detection output must carry reason, evidence, confidence, owner, and suggested action—never just an `unused` boolean.

## 12. Candidate Scoring and Confidence

Scoring helps prioritize review queues, but scores never replace policy.

One example:

\[
\text{Candidate score}
=w_1E+w_2I+w_3O+w_4D-w_5R-w_6U
\]

Where:

- \(E\): degree of lease/TTL expiry.
- \(I\): strength of idle signals.
- \(O\): clarity of ownership/provenance.
- \(D\): independence (no consumers/dependencies).
- \(R\): data/criticality/retention risk.
- \(U\): uncertainty from missing telemetry or inventory.
- \(w_i\): weights set by the policy owner.

For example, a preview past TTL with a closed PR, no consumers, and a clear owner takes top cleanup priority. A production database with 3 days of zero traffic but a monthly batch schedule is excluded or routed to manual review.

**Never use a high score to auto-delete stateful resources.** Hard policy gates such as legal holds, production criticality, shared ownership, and unknown provider states always take precedence.

## 13. False Positives: Why Detectors Get It Wrong

Common causes:

- Metrics dropped due to broken agents/collectors.
- Infrequently scheduled workloads.
- Unmeasured traffic traversing private endpoints.
- Databases receiving traffic strictly via batch or CDC.
- Failover standbys carrying zero normal traffic.
- Resources held for upcoming releases or incidents.
- Service transferred owners without updating the catalog.
- Shared resources serving consumers in another account/namespace.
- Lagging provider inventory updates.
- Resources mid-migration or mid-restore.

Detectors need exclusion/suppression records carrying owner, reason, scope, start/end dates, and review dates. Suppressions must never be indefinite or ownerless.

## 14. False Negatives: Unused Resources Missed by Detectors

Some resources evade detection because:

- Health checks or monitoring traffic generate synthetic activity.
- An IP/volume remains attached to a resource with no active workload.
- A database keeps an open connection pool despite handling zero requests.
- Logs continuously emit heartbeats without business value.
- Tags/owners remain intact even though the environment ended.
- Snapshots and backups lack runtime telemetry.
- Shared resources still hold stale tenants without binding metadata.

Detection must therefore combine lifecycle metadata, provider state, dependency graphs, activity, and billing—never a single metric like CPU or last activity timestamp.

## 15. Detection Pipeline: Ingest, Correlate, Classify, Notify

~~~mermaid
flowchart LR
    REG["Environment registry / catalog"]
    INV["Cloud and Kubernetes inventory"]
    OBS["Metrics, logs, traces, jobs"]
    BILL["Billing and usage"]
    DATA["Retention / holds / schedules"]
    NORM["Normalize identities and timestamps"]
    CORR["Correlate owner, bindings, consumers"]
    DET["Evaluate TTL and idle rules"]
    SCORE["Confidence and risk gates"]
    CAND["Candidate registry"]
    REVIEW["Owner review / notification"]
    REG --> NORM
    INV --> NORM
    OBS --> NORM
    BILL --> NORM
    DATA --> NORM
    NORM --> CORR --> DET --> SCORE --> CAND --> REVIEW
~~~

### Steps

1. Ingest data from registries, inventory, telemetry, billing, and retention systems.
2. Normalize resource IDs, timestamps, account/region, and units.
3. Correlate resources to environments/incarnations, services, owners, and consumers.
4. Evaluate lease expiry and resource-specific idle rules.
5. Apply policy exclusions, holds, and risk gates.
6. Create/update candidates with evidence and confidence.
7. Notify owners/operators and open review windows.
8. Promote eligible candidates to the decommission planning workflow.

The detection engine only creates candidates. The cleanup controller executes a separate workflow with authorization and provider verification.

## 16. Event-Driven and Scheduled Detection

Both approaches complement each other:

### Event-Driven

- PR closed/merged.
- Environment lease renewed/expired.
- Deployment deleted.
- Kubernetes namespace removed.
- Provider resource detached.
- Reservation window ended.
- Owner/service lifecycle changed.

Pros: fast response with rich event context. Cons: events can be dropped, delayed, or duplicated.

### Scheduled Scans

- Hourly lease expiry sweeps.
- Daily cloud inventory reconciliation.
- 7/30-day idle signal evaluations.
- Unattached disk/IP checks.
- Reservation and owner mapping reconciliation.

Pros: catches resources missed when events fail to arrive. Cons: detection lag and scan overhead.

Combine event-driven triggers with periodic reconciliation so neither is a single point of failure.

## 17. Detecting Expired Environments in Kubernetes

Kubernetes provides:

- Namespace labels/annotations.
- Creation timestamps and owner references.
- Pods, Deployments, StatefulSets, Jobs, CronJobs.
- PVCs/PVs and VolumeAttachments.
- Services, Ingress/Gateway, LoadBalancer status.
- Events, finalizers, and custom resources.

### Workflow

1. Read environment ID/incarnation/generation from namespace metadata.
2. Cross-check the environment registry and `expiresAt`.
3. Inspect active pods, jobs, scheduled jobs, and recent deployments.
4. Inspect PVCs/PVs, snapshots, and external resource references.
5. Check owner, holds, exceptions, and renewals.
6. Create candidates, notify owners, and wait through the grace period.

An empty namespace with zero pods does not mean zero remaining resources. A PVC with a Retain reclaim policy preserves its PV; operators may have provisioned external databases; load balancers may outlive deleted Services.

## 18. Detecting Unused Cloud Resources

Cloud inventory scans should uncover:

- Long-stopped VMs/instances with disks still incurring charges.
- Unattached disks/volumes.
- Unassociated public IPs.
- Load balancers lacking healthy targets or traffic.
- Snapshots/backups past retention or missing owners.
- NAT/gateways/network endpoints with zero flows.
- Databases lacking consumers/activity across full cycles.
- Object storage prefixes without owners or producers.
- Reservations/commitments without associated workloads.

### Provider State Is Authoritative

Zero traffic on a dashboard does not prove a load balancer has no targets. Query the provider API directly in the exact account/region. When permissions or API outages block inspection, record the state as `Unknown`.

## 19. Databases, Queues, and Object Storage

Stateful resources require specialized signals:

### Databases

- Active sessions/connections.
- Query/transaction volumes.
- Read/write IOPS and storage growth.
- Replication/CDC/backup jobs.
- Scheduled reporting/batch consumers.
- Data classification and retention.

### Queues/Brokers

- Producer/consumer activity.
- Backlog, offsets, DLQs, and replay requirements.
- Scheduled consumers.
- Retention windows and message classification.

### Object Storage

- Object access/request patterns.
- Versioning, replication, and lifecycle rules.
- Legal/incident holds.
- Consumers, exports, and artifact references.
- Restore dependencies and retention expiry.

Low activity can be normal for stateful systems. Never auto-delete databases, queues, or object data based purely on low CPU or zero request counts.

## 20. Detecting Unneeded Reservations and Capacity

Reservations can lock up capacity even without running workloads:

- GPU bookings for completed load tests.
- Reserved node pools for canceled migrations.
- Unreleased temporary capacity bursts.
- CI runner reservations for closed projects.

Detection must cross-check:

- Reservation owner and request ID.
- Start/end windows.
- Workload/job status.
- Actual utilization during the booking window.
- Renewal/exception records.
- Parent quota/capacity pools.

Expired reservations should release per contract. If workloads are still running, never release blindly; route to review and inspect actual provider allocations.

## 21. Cost Signals Help Prioritize Candidates

Billing helps rank remediation order:

- Daily/monthly cost of the resource.
- Spend accrued after environment expiry.
- Estimated idle cost.
- Cost of retained snapshots/disks/IPs.
- Opportunity cost on shared capacity pools.

A 1 USD/month candidate is low urgency; a 1,000 USD/day GPU reservation demands fast attention. High cost never grants automatic deletion authority—data risk, criticality, and ownership gates remain mandatory.

### Potential Savings

\[
\text{Potential avoidable cost}
=\text{Estimated ongoing cost}
\times\text{Expected remaining period}
\]

This is an estimated opportunity, not realized savings. Confirm savings only after resources are reclaimed and billing/provider states reconcile.

## 22. Candidate Registry and Evidence Records

Each candidate should record:

- Candidate ID and rule/version.
- Provider resource ID and scope.
- Environment/incarnation/generation if applicable.
- Owner/service/team.
- Candidate type: expired, idle, orphaned, unattached, stale reservation.
- Evidence list with source timestamps.
- Observation window and thresholds.
- Confidence/risk level.
- Exclusions/holds/suppressions.
- Suggested action and review deadline.
- State, reviewer, and audit history.

A candidate registry prevents duplicate alerts on every scan. Existing candidates update as new evidence arrives while preserving decision history.

## 23. State Machine for Detection and Review

~~~mermaid
stateDiagram-v2
    [*] --> Observed
    Observed --> Candidate: rule matched
    Candidate --> Suppressed: valid exemption or hold
    Candidate --> Notified: owner identified
    Candidate --> NeedsReview: owner or evidence unclear
    Notified --> Renewed: lease extended
    Notified --> GracePeriod: no renewal / review accepted
    NeedsReview --> Notified: owner and evidence resolved
    NeedsReview --> Suppressed: approved retention
    GracePeriod --> Revalidated: grace expired
    Revalidated --> Renewed: new activity or lease
    Revalidated --> DecommissionReady: policy checks pass
    Revalidated --> NeedsReview: conflict or unknown
    DecommissionReady --> Decommissioning
    Decommissioning --> VerifiedClosed
    Decommissioning --> CleanupFailed
    CleanupFailed --> Decommissioning: retry/recovery
    Suppressed --> Candidate: suppression expires
    Renewed --> [*]
    VerifiedClosed --> [*]
~~~

Keep detection candidate state separate from decommission state when an environment spans resources with different lifecycles. A retained database may outlive decommissioned compute.

## 24. Grace Periods and Owner Notifications

Never delete immediately upon first detecting expiry/idle status, except for strictly ephemeral classes with explicit policies and unambiguous evidence.

Grace periods can:

- Notify owners prior to expiry.
- Send a 24-hour reminder.
- Mark Expired while keeping workloads alive during the grace window.
- Allow owners to renew, export, or request retention.
- Escalate if owners fail to respond.
- Revalidate after grace expiry and build a decommission plan.

Grace duration depends on environment class and blast radius. Previews can use short grace periods; staging or stateful test data need longer windows. Notifications must route via the service catalog/team directory with fallbacks for inactive owners.

## 25. Suppressions, Exemptions, and Retention Holds

A resource may be exempted from cleanup due to:

- Legal hold.
- Security incident.
- Release certification.
- Disaster recovery exercise.
- Scheduled batch/report.
- Business owner extension.
- Data retention obligation.
- In-progress migration/restore.

Suppression records require:

- Resource/environment scope.
- Reason and evidence.
- Owner/approver.
- Start/end/review dates.
- Data access policy if retained.
- Exit criteria.

Disallow open-ended suppressions without review dates. When a suppression expires, re-evaluate the candidate with fresh data rather than auto-deleting immediately.

## 26. Distinguishing Orphaned vs. Shared Resources

A resource missing registry bindings could be:

- A true orphan from failed cleanup.
- A shared resource managed in another catalog.
- An external resource owned by another team/provider.
- A policy-retained resource.
- Missing or stale inventory mappings.

Before flagging as orphaned:

1. Query provider identity within the account/region.
2. Inspect tags and provisioning provenance.
3. Inspect IAM/network/storage attachments.
4. Search the dependency graph for consumers.
5. Check with resource or platform owners via escalation.
6. Leave in an unresolved state if evidence is insufficient.

**Never delete a shared parent resource just to clear a missing binding.** Detach the consumer-specific child or escalate to the owner workflow.

## 27. Separating Detection and Decommission Permissions

The detection engine needs read access to inventory, metrics, and billing. The cleanup controller needs scoped detach/revoke/delete permissions per resource. Separating privileges limits blast radius:

- Detector reads and creates candidates.
- Reviewer verifies ownership, purpose, and exceptions.
- Policy engine authorizes allowed actions.
- Cleanup controller executes the approved plan.
- Verifier checks provider state and audit evidence.

Never let a "CPU < 1% for 7 days" query invoke a provider delete API directly.

## 28. Safe Actions: Notify, Renew, Stop, Detach, or Delete?

Candidates can trigger different actions:

| Action | When Appropriate | Example |
| --- | --- | --- |
| Notify | Insufficient evidence or early threshold breach. | Idle dev sandbox. |
| Renew | Valid purpose confirmed by owner. | Extended staging release window. |
| Sleep/scale-to-zero | Compute can stop while preserving state. | Off-hours dev environment. |
| Stop | Workload safely stops before deleting data. | Temporary VM after tests. |
| Detach/revoke | Consumer-specific bindings/credentials should be removed. | Remove preview DNS or identity grant. |
| Delete | Dedicated resource finished purpose; owner/policy approve. | Ephemeral namespace and synthetic DB. |
| Retain/archive | Data must stay per policy. | Snapshot under incident hold. |
| Transfer ownership | Resource still needed under a new owner. | Database handed off to another team. |

Select actions by resource type, state, dependencies, and policy. One environment might stop compute, retain a snapshot, revoke credentials, and drop DNS across separate steps.

## 29. Dry-Run and Decommission Plans

Before destructive actions, generate a plan listing:

- Exact resource IDs and provider scopes.
- Candidate evidence and rule version.
- Owner, deletion authority, and approvals.
- Active consumers/bindings.
- Retention/hold status.
- Planned actions: notify, stop, detach, revoke, delete, retain.
- Dependency order and preconditions.
- Expected post-action provider states.
- Rollback/recovery or residual handling.

Dry-runs must also state what will be preserved and why. Plans expire whenever generation, consumer graphs, owners, or provider states change.

## 30. Race Conditions and Stale Candidates

Suppose the detector flags `orders-pr-217/run-04` as expired. While the old candidate sits in its grace period, the owner recreates `run-05`. If the cleanup worker looks up solely by environment name, it could destroy `run-05`.

Guard against this with:

- Incarnation ID and generation.
- Provider resource IDs rather than name-only lookups.
- Candidate/plan revisions and expiry.
- Compare-and-swap/fencing tokens.
- Revalidation before every destructive action.
- Idempotency keys for retries.
- Decommission reservation/lease locks.

If generation increments, transition old candidates to `Stale`/`NeedsReview`. Never execute an old plan against a new incarnation.

## 31. Handling Partial Failures and Orphan Recovery

Cleanup can stall mid-flight:

- Namespace deleted, database remains.
- Workload stopped, disk still attached.
- DNS removed, load balancer undeleted.
- IAM revocation timed out.
- Provider API timed out leaving delete outcome unknown.

Distinguish states clearly:

- Candidate.
- NeedsReview.
- Decommissioning.
- PartiallyDecommissioned.
- CleanupFailed.
- Retained.
- VerifiedClosed.
- Unknown.

Never mark `VerifiedClosed` while any required resource remains `Unknown`. Retry per resource action, check provider state before re-invoking, and assign residual resources to an owner.

## 32. Self-Service APIs for Detection and Cleanup Review

The IDP can expose:

- `GET /environments/{id}/lifecycle`: lease/state/expiry.
- `GET /resources/candidates`: candidates within authorized scopes.
- `GET /candidates/{id}`: evidence, confidence, and suggested actions.
- `POST /candidates/{id}/renew`: extend lease.
- `POST /candidates/{id}/suppressions`: request retention/exemption.
- `POST /candidates/{id}/decommission-plans`: generate dry-run plan.
- `POST /decommission-plans/{id}/confirm`: confirm plan revision.

### Example Candidate Response

~~~json
{
  "candidateId": "cand-217",
  "candidateType": "expired-environment",
  "environmentId": "orders-pr-217",
  "incarnationId": "run-04",
  "generation": 12,
  "ownerTeamId": "team-checkout",
  "detectedAt": "2026-12-04T10:00:00Z",
  "evidence": [
    {"type": "lease-expired", "source": "environment-registry"},
    {"type": "pull-request-closed", "source": "source-control"},
    {"type": "no-active-consumers", "source": "dependency-inventory"}
  ],
  "confidence": "high",
  "state": "notified",
  "gracePeriodEndsAt": "2026-12-05T10:00:00Z"
}
~~~

Illustrative schema. Actor, owner, evidence, and confidence must be resolved server-side; clients cannot inflate confidence or grant themselves deletion authority.

## 33. Dashboards for Developers and Platform Operators

### Developer/Team View

- Temporary environments approaching expiry.
- Expired environments and grace deadlines.
- Owner, purpose, and last renewed time.
- Resource breakdown and estimated ongoing cost.
- Candidates awaiting renewal, retention, or decommission.
- Active exceptions/holds and review dates.

### Platform/Operator View

- Idle/orphan/unattached candidates by resource type.
- Potential avoidable spend and capacity impact.
- Unknown owner/telemetry/inventory conflicts.
- Candidate age and review SLA.
- Cleanup success/partial failure rates.
- Excluded shared resources and reasons.
- Top noisy rules/false positives.

Dashboards must distinguish candidate counts, confirmed unused items, and verified deletions. Never report total candidate value as realized savings.

## 34. Metrics for Detection Quality

| Group | Metric | Meaning |
| --- | --- | --- |
| **Expired environment coverage** | Share of environments with valid lease/expiry metadata. | Lifecycle metadata coverage. |
| **Candidate precision** | Share of candidates confirmed genuinely unneeded. | False-positive rate. |
| **Candidate recall** | Share of known unused resources found by the detector. | Detection effectiveness. |
| **Owner resolution rate** | Share of candidates with a verified owner. | Ownership quality. |
| **Evidence completeness** | Share of candidates with full source/time/dependency evidence. | Review readiness. |
| **Time to detect** | Elapsed time from expiry/idle condition to candidate creation. | Detection latency. |
| **Time to resolve** | Elapsed time from candidate to renewal/retention/verified close. | Lifecycle efficiency. |
| **False deletion count** | Resources deleted erroneously. | Safety; target is 0. |
| **Residual resource count** | Resources left behind after decommission. | Cleanup thoroughness. |
| **Potential vs. realized savings** | Estimated vs. verified billing savings. | Prevents phantom savings claims. |
| **Capacity recovered** | Reclaimed capacity confirmed by provider. | Technical impact. |
| **Suppression expiry backlog** | Overdue exemptions awaiting review. | Governance health. |

Measure precision and recall using review outcomes and audits—not just rule match counts. A detector flooding queues with ownerless or evidence-poor candidates increases toil rather than creating value.

## 35. Practical Scenario: Expired Preview with Remaining Resources

A company's IDP automatically spins up previews for pull requests. A scan finds:

- Environment `orders-pr-217` passed its 48-hour TTL and its PR is merged.
- The preview namespace has zero pods left, yet a PVC/PV remains.
- Database `db-628` had zero queries for 5 days; QA runs a weekly batch on Fridays.
- Topic `orders-test-217` has had no consumers for 3 days yet holds a 42-message backlog.
- Public IP `ip-217` is unattached.
- Snapshot `snap-217` carries an incident hold.
- Shared broker `broker-01` still serves three other services.
- Environment ID `orders-pr-217` was already recreated as `run-05`.
- The service catalog still lists the old owner `team-checkout`.
- The metrics collector dropped 12 hours of data during the observation window.

### Tasks

1. Classify expired environments, idle, orphaned, unattached, retained, and shared resources.
2. Determine which evidence has high/low reliability and which sources are stale.
3. Verify the current owner and incarnation/generation.
4. Decide whether the PVC/PV can be deleted or requires checking reclaim policy/attachments.
5. Handle the database with scheduled QA batches.
6. Handle the topic backlog and shared broker.
7. Remove the public IP cleanly after owner checks.
8. Preserve the snapshot under incident hold.
9. Prevent the stale `run-04` candidate from impacting `run-05`.
10. Build the dry-run plan, grace period, notifications, and provider verification.
11. Handle missing telemetry without assuming zero usage.
12. Measure potential savings and realized savings post-cleanup.

### Reference Solution Approach

Flag `run-04` as an expired candidate based on lease and PR state, locked strictly to the old incarnation/generation. Re-verify owner mappings before notifying or committing. Check PVC/PV attachments, reclaim policy, snapshots, and data retention—never delete solely because the namespace has zero pods. Exclude the database from auto-deletion or route to `NeedsReview` because of the periodic QA batch. Handle the topic backlog per semantics: detach the preview's binding while keeping `broker-01` intact and holding topic deletion until the owner confirms backlog policy. Promote `ip-217` as a candidate once the provider confirms it is unattached and owner/dependency checks pass. Mark `snap-217` as `Suppressed`/`Retained` under incident hold with a review date. Reduce confidence for the 12-hour metrics gap, extending observation or waiting for telemetry recovery. Block old candidates from touching `run-05`. After cleanup, reconcile provider inventory, billing, and audits to confirm actual savings.

## 36. Roadmap for Implementing Detection Capabilities

### Phase 1 — Metadata and Lifecycle Contracts

- Stable service/environment/incarnation/resource/binding IDs.
- Owner, purpose, TTL, expiry, and renewal policies.
- Resource provenance and retention metadata.
- Profile-specific lifecycle rules.

### Phase 2 — Inventory and Evidence Sources

- Cloud/Kubernetes inventory.
- IaC/provisioning records.
- Metrics, logs, jobs, and schedulers.
- Billing, IAM, and data retention.
- Freshness and confidence metadata.

### Phase 3 — Candidate Detection

- Expiry rules and resource-specific idle windows.
- Orphan/unattached detection.
- Dependency and consumer correlation.
- Suppressions, holds, and risk gates.
- Candidate registry and deduplication.

### Phase 4 — Review and Safe Lifecycle

- Owner notifications and grace periods.
- Renew/retain/sleep/detach/delete actions.
- Dry-run decommission plans.
- Generation fencing and idempotent cleanup.
- Provider verification and partial failure recovery.

### Phase 5 — FinOps and Continuous Improvement

- Potential vs. realized savings.
- Capacity recovered.
- Precision/recall and false-positive reviews.
- Policy tuning and developer feedback.
- Cleanup runbooks and operational SLOs.

~~~mermaid
flowchart LR
    META["Lease + owner + provenance"]
    SOURCES["Inventory + telemetry + billing + retention"]
    DETECT["Expiry / idle / orphan detection"]
    REVIEW["Evidence + risk + owner review"]
    PLAN["Dry-run + grace + approval"]
    CLEAN["Scoped cleanup and provider verification"]
    LEARN["Metrics + savings + rule tuning"]
    META --> SOURCES --> DETECT --> REVIEW --> PLAN --> CLEAN --> LEARN
    LEARN -. "improve metadata and rules" .-> META
~~~

## 37. Common Pitfalls

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| **Low CPU = unused.** | Accidentally deletes batch, standby, or scheduled workloads. | Multi-signal detection and usage schedules. |
| **TTL expired = delete immediately.** | Ignores incidents, renewals, and grace periods. | Candidate, notify, revalidate, and decommission workflow. |
| **No owner metadata.** | Candidates sit unaddressed. | Enforce owner/provenance on the provisioning path. |
| **Using resource names as identity.** | Old candidates hit newer incarnations. | Provider IDs, incarnations, and generations. |
| **Empty namespace = no remaining resources.** | Misses PVs, IPs, DBs, and external resources. | Inventory the full dependency graph. |
| **Missing telemetry = zero usage.** | False positives during collector outages. | Mark as Unknown/insufficient evidence. |
| **Ignoring scheduled jobs.** | Deletes periodically used resources. | Workload calendars and proper observation windows. |
| **Orphan = permitted to delete.** | Wipes shared/external/retained resources. | Owner resolution and deletion authority. |
| **Candidate score auto-triggers deletion.** | Bypasses holds and high-impact risks. | Hard policy gates and approvals. |
| **No grace period.** | Owners lack a window to renew/export. | Notifications and review windows. |
| **Skipping shared consumer checks.** | Disrupts other services. | Dependency graphs and scoped actions. |
| **Reporting candidate cost as savings.** | Claims unrealized savings. | Measure actual billing post-verified cleanup. |

## 38. Operational Checklist

### Metadata and Detection

- [ ] Environments carry stable IDs, incarnation, generation, owner, purpose, and `expiresAt`.
- [ ] Resources carry provider IDs, provenance, service/environment bindings, and lifecycle classes.
- [ ] Detection combines registry, inventory, telemetry, billing, schedulers, and retention.
- [ ] Idle windows match resource types and workload schedules.
- [ ] Missing/stale telemetry is flagged as Unknown.
- [ ] Candidates carry evidence, source timestamps, confidence, and rule versions.

### Review and Policy

- [ ] Owners/resource owners are verified.
- [ ] Shared consumers, dependencies, and data retention are checked.
- [ ] Suppressions/holds specify reason, approver, expiry, and review date.
- [ ] Grace periods and notification routes fit the environment class.
- [ ] Stale candidates revalidate against generation/provider state.
- [ ] Detectors never directly invoke destructive provider actions.

### Cleanup and Outcomes

- [ ] Dry-runs list delete/detach/revoke/retain actions.
- [ ] Cleanup uses provider resource IDs and idempotency/fencing.
- [ ] Partial failures and residual resources have owners.
- [ ] Provider inventory confirms final states.
- [ ] Billing confirms realized savings after appropriate lag.
- [ ] Metrics track precision, false deletions, detection latency, and capacity recovered.

## 39. Key Takeaways

- **Expired, idle, orphaned, unattached, and unused are distinct states.** Never use them synonymously.
- **Leases/TTLs are strong lifecycle signals for temporary environments.** Low usage requires observation over resource-specific windows.
- **Environments, incarnations, resources, and bindings have distinct identities.** Use provider IDs and generations to avoid mixing old and new resources.
- **Detection requires multiple sources:** registries, service catalog, cloud/Kubernetes inventory, IaC, telemetry, billing, schedulers, IAM, and retention.
- **Missing telemetry or inventory is Unknown, not zero.** Never delete based on incomplete data.
- **Scheduled jobs, standbys, seasonal workloads, and incident holds** must be factored into false-positive protection.
- **Orphaned does not automatically permit deletion.** Always verify owner, shared consumers, provenance, and deletion authority.
- **Detectors generate candidates; reviewers/policy decide; cleanup controllers execute; verifiers confirm.**
- **Grace periods, renewals, suppressions, and retention records** protect legitimate ongoing purposes.
- **Dry-runs, generation fencing, idempotency, and provider verification** guard against stale candidates and partial failures.
- **Potential savings differ from realized savings.** Recognize savings only after verified cleanup and billing reconciliation.
- **The IDP is an internal product:** detecting expired and idle resources must tie directly to the service catalog, lifecycle APIs, guardrails, runbooks, and developer experience.

**Self-review question:** A preview environment passed its TTL, yet its empty namespace leaves behind a PV, a database runs periodic batch jobs, a topic retains a backlog, a public IP is unattached, a snapshot carries an incident hold, and the environment was recreated under a new incarnation. Design the **detection evidence, resource classification, owner/dependency resolution, observation windows, confidence/risk gates, notifications/grace period, dry-run plan, generation fencing, cleanup verification, and FinOps metrics**. Which signals suffice to create a candidate, and what evidence is mandatory before any destructive action?
