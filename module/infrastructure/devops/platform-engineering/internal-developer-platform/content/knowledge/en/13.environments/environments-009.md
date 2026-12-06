# Handling Unused, Abandoned, or Ownerless Environments

A backend team creates a preview environment for a pull request, a QA team spins up staging to test a migration, and the platform team provisions a sandbox to evaluate a new database version. Weeks later, the pull request is closed, testing has finished, and the person in charge moved to another project. Namespaces keep running, databases still hold data, load balancers keep billing, and IAM grants and secrets remain active. The service catalog no longer points to anyone accountable. Nobody is sure which resources can be deleted, which must be kept, and whether some workload still uses them.

This is an **environment lifecycle and resource ownership** problem. Unused, abandoned, or ownerless environments waste cloud spend, expand attack surfaces, retain sensitive data past policy limits, cause drift, and complicate incident investigations. Yet auto-deleting too aggressively can wipe data that needed retention, break shared dependencies, or halt a low-traffic yet critical workload.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, an Internal Developer Platform (IDP) is built as an **internal product** enabling developers to self-create services, provision resources, and deploy via golden paths. The service catalog, software templates, self-service APIs, policy guardrails, platform operations, and developer experience measurement must coordinate so **every environment has an explicit owner, purpose, status, lifespan, and ending path**.

Core principle:

> **No environment should exist indefinitely without a purpose, owner, and lifecycle policy. Yet never delete solely on a single idle signal: verify ownership, dependencies, data, retention, exceptions, and actual state before reclaiming.**

This lesson covers the lifecycle model, distinguishing idle/stale/orphaned/ownerless, detection via inventory and signals, claim/notify/expire workflows, risk evaluation, safe decommissioning, automation, reconciliation, FinOps, security, and operational exercises.

## 1. Why Are Abandoned Environments a Platform Problem?

An inactive environment can still consume resources or hold open access permissions. Typical impacts:

- **Cost:** compute, databases, disks, snapshots, public IPs, load balancers, NAT gateways, logs, backups, and licenses.
- **Security:** outdated workloads, unrotated/unrevoked credentials, public preview endpoints, active cloud permissions.
- **Data:** production copies, test fixtures, exports, and snapshots lingering with unclear retention.
- **Reliability:** stale resources consume quotas/capacity, generate monitoring noise, and confuse incident responders.
- **Governance:** missing owners, data classification, purpose, approvals, and expiration dates.
- **Developer experience:** catalog cluttered with invalid environments, causing developers to pick wrong endpoints or versions.

A strong IDP treats **ending an environment as a product capability**, on par with creating and deploying. Self-service is incomplete if provisioning resources is easy while reclaiming them requires filing tickets or guessing what is safe to delete.

### Hidden cost example

A preview with just one tiny pod left may still hold a managed database, NAT gateway, load balancer, disk snapshots, and log retention. Near-zero CPU does not mean near-zero cost. Idle detection must inspect **the full resource graph**, not just workload metrics.

## 2. Distinguishing Idle, Stale, Orphaned, and Ownerless

These terms describe distinct states and should not be used interchangeably.

| State | Meaning | Example | Handling direction |
| --- | --- | --- | --- |
| **Idle** | Observed activity below threshold over a defined window. | Preview received no requests or jobs for 48 hours. | Check purpose, schedule, and owner before sleeping/expiring. |
| **Stale** | Metadata, desired state, or verification evidence is outdated. | Catalog has not updated deployments in 30 days. | Reconcile with authoritative sources. |
| **Orphaned** | Resource lacks a valid ownership/consumer relationship in registry. | Database has no remaining environment binding. | Inspect provider inventory and dependency graph. |
| **Ownerless** | No current accountable person/team can be identified. | Owner team was disbanded. | Claim/transfer or escalate; restrict privileges and risky actions. |
| **Expired** | Lease/TTL passed per policy. | Preview exceeded 24 hours without extension. | Grace period, notify, and clean up per policy. |
| **Abandoned** | No valid purpose remains and no owner claims after defined workflow. | Trial sandbox ended, owner confirmed abandonment. | Decommission with verification. |
| **Retained** | Intentionally kept per data, legal, incident, or business policy. | Snapshot preserved for investigation. | Must have owner, reason, access scope, and review/expiry date. |

An environment can be **idle yet not orphaned**, such as staging running only before releases. A resource can be **active yet ownerless**, such as a database carrying traffic whose team registry entry lost its owner. The two cases demand different responses.

## 3. Environment Lifecycle Model

Represent the lifecycle with explicit states, transition events, and allowed conditions.

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Provisioning
    Provisioning --> Active: verified ready
    Provisioning --> Failed: creation error
    Active --> Idle: inactivity threshold
    Idle --> Active: valid use / owner activity
    Active --> Expiring: lease nearing expiry
    Idle --> Expiring: lease expired
    Expiring --> Active: approved renewal
    Expiring --> GracePeriod: notification sent
    GracePeriod --> Active: owner claims / renewal approved
    GracePeriod --> Decommissioning: no valid claim
    Active --> Decommissioning: owner requests deletion
    Failed --> Decommissioning: cleanup policy
    Decommissioning --> Retained: data/evidence retained
    Decommissioning --> Deleted: cleanup verified
    Decommissioning --> CleanupFailed: residual resources
    CleanupFailed --> Decommissioning: safe retry
    Retained --> Deleted: retention expired + approval
    Deleted --> [*]
~~~

States can be implemented via controllers, database state, or workflow engines. What matters is **tracking state per environment incarnation**, not just environment name. A recreated preview needs a new run/incarnation ID so cleanup from the prior run never impacts the new one.

### Lifecycle events

- Create requested / provisioned / ready.
- Owner assigned / transferred / removed.
- Activity observed / idle threshold reached.
- Lease renewed / nearing expiry / expired.
- Retention hold placed / released.
- Decommission requested / approved / started.
- Resource deleted / retained / cleanup failed.
- Reconciliation found orphan / ownership mismatch.

Each event should include source, actor, timestamp, correlation ID, and generation to handle retries or delayed events.

## 4. Ownership: Who Is Accountable for Environments and Resources?

An **Owner** is an individual or team accountable for purpose, access permissions, data, cost, and lifecycle decisions. The owner is not necessarily the person who created the resource or the account that ran provisioning.

### Roles to distinguish

| Role | Responsibility |
| --- | --- |
| **Environment owner** | Confirms purpose, claims/renews, selects users, decides termination within permitted bounds. |
| **Service owner** | Accountable for the application and its environments. |
| **Resource owner** | Accountable for specific resources such as databases, buckets, or queues. |
| **Data owner/steward** | Defines classification, purpose, retention, and data access rights. |
| **Platform operator** | Maintains control plane, lifecycle controllers, inventory, and cleanup workflows. |
| **Security/compliance approver** | Reviews exceptions or actions involving sensitive data/permissions per policy. |
| **Cost owner** | Accountable for budgets or charged cost centers. |

An environment can have one owner team and multiple resource owners. **Never infer data deletion rights solely from namespace ownership or environment creation rights.**

### Minimum ownership metadata

- `ownerTeamId` and contact group.
- `serviceId`, `environmentId`, `incarnationId`.
- `createdBy`, `createdAt`, `lastOwnerReviewAt`.
- `purpose` and `environmentClass`.
- `costCenter` or billing attribution.
- `dataClassification` and `retentionPolicyRef`.
- `leaseExpiresAt`, `maxLifetime`, and renewal policy.
- `supportRunbookRef` and escalation route.

A personal username or email should never be the sole ownership mechanism: employees leave, accounts deactivate, and groups rename. Use stable team identities with transfer workflows.

## 5. Ownership Must Extend to the Resource Graph

Environments often provision numerous resources outside the cluster:

~~~mermaid
flowchart TB
    ENV["orders-pr-217 / incarnation run-04"]
    OWNER["Owner team-checkout"]
    APP["Namespace / workload"]
    DB["Dedicated test database"]
    BUCKET["Test object bucket"]
    IAM["Workload identity / grants"]
    SECRET["Secret references"]
    DNS["Preview DNS / ingress"]
    LOG["Logs / test reports"]
    BROKER["Shared messaging cluster"]
    TOPIC["Dedicated test topic"]
    ENV --> OWNER
    ENV --> APP
    ENV --> DB
    ENV --> BUCKET
    ENV --> IAM
    ENV --> SECRET
    ENV --> DNS
    ENV --> LOG
    ENV --> TOPIC
    TOPIC --> BROKER
~~~

A useful resource inventory must distinguish:

- **Dedicated:** belongs exclusively to one environment/incarnation; deletable with its lifecycle.
- **Shared:** used by multiple consumers; when an environment ends, remove only its binding/consumer.
- **Externally managed:** owned/managed by another team/provider; IDP does not auto-delete without authority.
- **Retained:** must stay due to retention, incident, legal, or business requirements.
- **Unknown/unmanaged:** exists at provider, yet registry cannot determine owner/consumer.

The resource graph needs **provider ID, account, region, tenant, owner, consumer bindings, lifecycle class, and deletion authority**. Relying solely on names or tags risks deleting identically named resources.

## 6. Detecting Unused Environments

No single idle signal fits every workload. An API may receive zero weekend traffic yet be actively tested Monday morning. A batch environment runs once a month. A database sees few queries yet holds retained data.

### Signals to combine

| Signal | Source | Limitations |
| --- | --- | --- |
| HTTP request/ingress traffic | Gateway, service mesh, load balancer | Misses workers, batch jobs, or direct DB usage. |
| CPU/memory/replica activity | Runtime metrics | Idle resources still bill; low metrics tell nothing about business purpose. |
| Database connections/queries | DB metrics/audits | Backups, replication, and maintenance also generate activity. |
| Queue messages/consumer lag | Broker telemetry | Consumers may run on schedules. |
| Job/scheduler history | Workflow scheduler | Monthly/quarterly jobs have long quiet stretches. |
| Developer activity | Portal, deployments, access events | Do not over-collect or treat every catalog view as active business use. |
| Git/PR/release linkage | SCM/CI | PR closure does not prove zero other consumers remain. |
| Lease/TTL | Environment registry | Leases can go stale if renewal events drop. |
| Resource cost | Cloud billing/cost APIs | Billing lags and shared costs are hard to attribute. |
| Owner confirmation | Claim/review workflow | Must verify the respondent holds authority. |

### Defining activity by workload type

- **HTTP service:** request count, successful traffic, active routes, and health.
- **Worker:** message consumption, scheduled jobs, and backlog.
- **Database:** active consumers, connection patterns, backup/replication, and retention.
- **Batch/ML job:** run schedule, owner, and next expected execution.
- **Preview:** PR state, last deployment, last human access, and TTL.
- **Performance test:** booked test windows and resource reservations.

An environment should be flagged idle only when **its workload activity definition is clear**, a sufficient observation window has elapsed, and source freshness is known.

## 7. Distinguishing Idle from Missing Telemetry

Missing metrics do not mean zero activity. Agents can stop shipping metrics, exporters can break, or cloud APIs can become unreachable.

| Observation | Appropriate interpretation |
| --- | --- |
| Fresh metrics, zero traffic, no jobs, owner confirms end of purpose | Can mark as idle candidate. |
| Stale metrics or disconnected exporter | Unknown; investigate telemetry. |
| API has zero traffic yet scheduler lists next week's job | Scheduled/active by purpose. |
| Low DB queries yet retention hold exists | Retained; never delete for idle. |
| Environment owner no longer in team | Ownerless candidate; needs transfer/escalation. |
| Cloud resource lacks registry binding | Orphan candidate; do not delete immediately. |

**Never treat missing data as safe proof to delete.** For resources holding data or strong permissions, whenever owner, consumers, or retention cannot be verified, transition to an investigation/hold state.

## 8. Policies for TTL, Leases, Idle Thresholds, and Grace Periods

Lifespan mechanisms solve different problems:

- **TTL (Time To Live):** maximum permitted lifespan per policy.
- **Lease:** time-bounded right of use; needs renewal to continue.
- **Idle threshold:** period of inactivity before proposing sleep/expiration.
- **Grace period:** window after notification before cleanup starts.
- **Maximum lifetime:** hard cap on total duration including extensions.
- **Retention period:** how long data/evidence must be kept, potentially outliving the environment.

### Example policies by profile

| Profile | Default TTL | Idle signal | Grace period | Renewal |
| --- | ---: | ---: | ---: | --- |
| PR preview | 24 hours | 12 hours | 12 hours | While PR open and owner claims |
| Team integration | 7 days | 3 days | 2 days | Owner team confirms |
| Migration validation | 72 hours | Per test run | 24 hours | Per runbook/data owner |
| Shared staging | 30-day review cycle | Do not use simple idle | 7 days | Service owner |
| Performance experiment | Per booking | Per test window | 1 day | Capacity owner |
| Production | Per business lifecycle | Never auto-delete for idle | Change process | Owner and governance |

These are policy design examples, not universal defaults. Production or critical-data resources need dedicated decommissioning workflows.

### Renewals must be conditional

A Renew button should not extend forever. Policies can require:

- Owner/team remains valid.
- Purpose still exists with a next review date.
- Related PR/ticket/experiment remains active if profile requires.
- Data classification and retention comply.
- Quotas and budgets permit.
- No security hold or incident lock exists.
- Does not exceed maximum lifetime without an approved exception.

## 9. Claiming and Transferring Ownership

When an owner leaves a team or a team disbands, environments must be **claimed or transferred** instead of staying untouched forever.

### Claim workflow

1. Registry detects invalid owner or disbanded group in team directory.
2. Notifies registered service owner, team lead, or cost owner.
3. Recipient confirms purpose and accepts accountability.
4. Policy verifies they hold authority over the service/resource/data.
5. Updates owner metadata and management permissions via transfer workflow.
6. Logs audit event and sets next review date.

### Do not transfer ownership just by editing a tag

Transfers may require:

- Updating billing/cost centers.
- Confirming data owner and retention.
- Updating IAM groups and approvers.
- Shifting on-call/support routing.
- Checking ownership of secrets, certificates, and integrations.
- Transferring repo/service catalog ownership.

If nobody claims it, the environment becomes **ownerless** and enters escalation policy. Ownerless does not automatically mean immediate deletion.

## 10. Notifications and Escalation Before Cleanup

A good reclamation workflow notifies early enough, reaches the right people, and offers clear actions.

~~~mermaid
flowchart TD
    IDLE["Idle / expiry candidate"]
    CHECK["Validate telemetry, owner, dependencies, retention"]
    NOTICE["Notify owner + service team"]
    CLAIM{"Claim / renew / transfer?"}
    EXTEND["Renew within policy + set next review"]
    ESC["Escalate to service owner / cost owner"]
    HOLD{"Retention or security hold?"}
    RETAIN["Retain with owner and review date"]
    PLAN["Prepare decommission plan"]
    APPROVE{"Destructive action authorized?"}
    DELETE["Decommission and verify"]
    FAILED["Cleanup failed / residual resources"]
    IDLE --> CHECK --> NOTICE --> CLAIM
    CLAIM -->|"Yes, valid"| EXTEND
    CLAIM -->|"No / timeout"| ESC --> HOLD
    HOLD -->|"Yes"| RETAIN
    HOLD -->|"No"| PLAN --> APPROVE
    APPROVE -->|"Yes"| DELETE
    APPROVE -->|"No / uncertain"| RETAIN
    DELETE --> FAILED
~~~

### Notification contents

Notifications should include:

- Environment ID, service, current owner, and resource summary.
- Reason: idle threshold, lease expiry, ownerless, or stale inventory.
- Last activity with source/timestamp, avoiding sensitive data in notifications.
- Scheduled sleep/cleanup date/time with explicit timezone.
- Expected impact: downtime, data deletion, loss of preview URL.
- Actions: claim, renew, transfer, request hold, or confirm delete.
- Links to inventory, runbooks, and support contacts.

Never put secret values, database records, or sensitive details into email/chat alerts. Links must enforce authentication and properly scoped authorization.

## 11. Decommissioning Is Not a Simple Delete Command

Before deleting an environment, understand its resource graph and decide the action for each resource.

### Decision classification

| Resource | Possible decision | Pre-checks |
| --- | --- | --- |
| Stateless preview pods | Delete | Workloads/traffic stopped, exact incarnation. |
| Dedicated test DB | Delete or snapshot/retain | Data owner, retention, backups, and consumers. |
| Shared database server | Keep; drop dedicated schema/DB only if permitted | Shared consumers, resource owner, and authority. |
| Object bucket | Delete objects/bucket or retain | Versioning, legal/incident holds, exports. |
| Shared queue broker | Keep; remove dedicated consumer/topic per policy | Consumer graph, backlog, replay requirements. |
| IAM grants/service accounts | Revoke | No valid workloads/consumers remain. |
| Secrets/certificates | Revoke/expire/retain metadata | Rotation, dependent workloads, and audit. |
| DNS/ingress/load balancers | Remove | Traffic, dependencies, shared routes. |
| Logs/traces/test reports | Expire or retain separately | Retention, incident evidence, access scope. |
| Backups/snapshots | Delete or retain per data policy | Recovery windows, legal holds, ownership. |

**Deletion authority follows resource ownership and policy.** An environment owner can request ending a preview yet cannot necessarily delete a shared DB or incident evidence.

## 12. Decommissioning Order and Dependency Graph

Deleting resources out of order can leave orphans or break other consumers.

A reference sequence:

1. Stop accepting new requests, cut ingress, and mark environment `Decommissioning`.
2. Notify consumers/owners and halt scheduled jobs, workers, or deployments.
3. Revoke user access, workload identities, and unnecessary secret grants.
4. Stop producers before handling queues; check backlog, DLQ, and replay policies.
5. Snapshot/backup data only when retention/recovery requires it.
6. Delete dedicated data stores, volumes, buckets, and compute in dependency order.
7. Remove DNS, ingress, load balancers, routes, and bindings.
8. Revoke secrets/certificates/test credentials per policy.
9. Reconcile provider inventory, cost/quota, and resource graph.
10. Mark `Deleted` once verified; if resources remain, `CleanupFailed` or `Retained`.

### Producers and consumers

For messaging systems, understand producer/consumer relationships. Stopping consumers before draining queues leaves unprocessed backlogs; deleting topics while other consumers still subscribe causes data loss. Flows may need **stop producers → drain/retain backlog → stop consumers → remove dedicated topic** depending on app semantics.

No universal order fits every resource type. Map the dependency graph and ownership before automating.

## 13. Data, Backups, and Retention Have Independent Lifecycles

An expired environment does not mean all related data must be deleted immediately. Conversely, keeping full database snapshots indefinitely just because nobody decided is equally poor practice.

### Distinguishing data classes

- **Ephemeral test data:** regenerable from fixtures; normally deleted with the preview.
- **Developer-created state:** experimental data that may need exporting or owner confirmation before deletion.
- **Production-derived data:** must obey classification, purpose, approvals, and retention.
- **Logs/telemetry:** have separate retention; may contain sensitive fields.
- **Backups/snapshots:** can contain full source data and need protection equivalent to the source.
- **Incident evidence:** kept per incident/legal policy under restricted access.
- **Shared service state:** never deleted because one consumer environment ended.

### What retention records should state

| Field | Purpose |
| --- | --- |
| Data/resource owner | Who holds decision authority. |
| Classification | Protection level. |
| Purpose/hold reason | Why it must be kept. |
| Retention start/expiry | Start date and review/deletion date. |
| Storage locations/replicas | Including backups and exports. |
| Access policy | Who may read/restore/export. |
| Deletion method/evidence | How to erase and proof of completion. |

**Taking a snapshot is not a way to defer decisions forever.** Snapshots incur cost, risk, and retention obligations. Identify who owns them, where they can be restored, and when they must be deleted.

## 14. Sleep, Scale-to-Zero, or Delete?

Not every idle environment should be deleted. Costs can be trimmed across tiers of intervention.

| Action | When suitable | Considerations |
| --- | --- | --- |
| **Notify only** | Shared staging, unclear purpose. | Leaves runtime unchanged. |
| **Scale down** | Stateless workloads able to restart. | Minimum replicas, SLO, cold start. |
| **Scale to zero** | Previews/jobs not needing 24/7 uptime. | Event triggers, startup dependencies, persistent resources. |
| **Sleep/suspend** | Sandboxes supporting pause/resume. | DB connections, leases, state consistency, resume latency. |
| **Detach** | Remove consumer/route from shared service. | Shared resource still has other owners. |
| **Snapshot and delete** | Stateful previews with short-term needed data. | Snapshot classification, access, TTL, and restore tests. |
| **Full decommission** | Purpose ended, no retention/holds. | Dependency order and verified cleanup. |

Policies can apply per **resource class**, not just environment class. For example, scale deployments to zero while keeping the DB during a grace period; delete the DB afterward if the owner fails to claim it.

## 15. Cloud Resource Inventory and Tag Hygiene

Tags help locate resources, yet tags are not the sole source of ownership. Users edit tags, providers have untaggable resources, and tags get dropped on clones.

### Suggested metadata/tags

- `platform.service-id`
- `platform.environment-id`
- `platform.incarnation-id`
- `platform.owner-team`
- `platform.purpose`
- `platform.lifecycle-class`
- `platform.created-at`
- `platform.expires-at`
- `platform.cost-center`
- `platform.managed-by`

Avoid putting PII, secrets, tokens, customer data, or sensitive incident details in tags. Tag values need formatting rules, length limits, and normalization.

### Reconcile multiple sources

Compare:

- Environment registry and resource bindings.
- IaC state and provider inventory.
- Cloud tags/labels.
- Kubernetes objects and controller ownership metadata.
- Billing exports and cost allocation.
- IAM grants, secret references, and network resources.

If a resource appears at a provider without an owner binding, flag it as an **orphan candidate** for investigation. Never delete immediately just because a tag is missing or malformed.

## 16. Kubernetes: Namespace Cleanup and Out-of-Cluster Resources

Kubernetes namespace deletion does not guarantee all out-of-cluster resources are reclaimed.

Components to check:

- Deployments, StatefulSets, Jobs, CronJobs, Pods, and Services.
- PVCs/PVs and storage snapshots.
- LoadBalancer services, ingress, Gateway API resources.
- ExternalDNS records, certificates, and secret references.
- Cloud-managed databases, buckets, queues, and IP addresses.
- IAM roles/service accounts/workload identity bindings.
- Operators/controllers capable of creating external resources.

### Finalizers and deletion lifecycle

A custom resource with a finalizer may wait for a controller to clean up external resources before deletion completes. If the controller dies or provider APIs fail, the object can stay in `Terminating` indefinitely.

Never manually strip finalizers just to make a namespace disappear before understanding which resources are protected. Runbooks must identify:

1. Owning controller and finalizer semantics.
2. External resource IDs created.
3. Whether cleanup actions are idempotent.
4. Whether resources are already gone at the provider.
5. Whether to retry or escalate.

**A `Terminating` namespace is not proof resources were deleted**, and removing a finalizer does not replace cleanup.

## 17. Databases, Storage, and Queues: Check State Before Deleting

### Databases

- Are there active connections or scheduled jobs?
- Are there replication, backups, snapshots, or retention holds?
- Dedicated database or shared server/schema?
- Who is the data owner and who holds deletion authority?
- Must synthetic fixtures, migration evidence, or audits be exported/retained per policy?
- Release quotas/costs only after provider confirms state?

### Object storage

- Are there object versions, lifecycle rules, replication, or legal holds?
- Are there exports/test reports needing retention?
- Does a bucket policy allow other teams access?
- Does deleting objects actually wipe all versions/replicas under provider semantics?

### Queues/event systems

- Which producers still publish?
- Which consumers still subscribe?
- How must backlogs, DLQs, offsets, and replay windows be handled?
- Dedicated or shared topic?
- Do message payloads carry separate data classifications and retention?

### Cache/search

- Can the cache be rebuilt, or does it hold session/business state?
- Do search indexes have other consumers or aliases pointing to them?
- Can keys/namespaces be safely wiped independently?

Do not apply one generic delete call to all stateful resources. Each requires fitting contracts and verification.

## 18. IAM, Secrets, and Network Resources Can Also Orphan

Resources less visible on dashboards still pose long-term risks:

- Cloud roles/policies and service principals.
- Access keys, OAuth clients, tokens, and certificates.
- DNS records, firewall/security group rules, and private endpoints.
- CI credentials, deploy keys, and registry permissions.
- Secret manager entries, KMS grants, and key aliases.
- Webhook endpoints and external provider accounts.

### Permission revocation workflow

1. Identify the identity and all workloads/consumers using it.
2. Verify the environment incarnation and owner.
3. Stop or migrate valid workloads.
4. Revoke grants, tokens, certificates, and sessions.
5. Verify old credentials truly fail authentication.
6. Remove dedicated network rules, endpoints, and DNS.
7. Keep audit metadata per policy, zero plaintext secrets.

Never delete a role just because its name contains an environment ID; it may be shared or used by another resource. **Provider identities and trust relationships** are the true basis.

## 19. Ownerless Environments: Risk-Based Handling Workflow

When an owner is no longer valid, transition the environment to **`OwnerlessCandidate`** and start the workflow.

### Steps

1. Check team directory, service catalog, and ownership history.
2. Look up service owner, repository `CODEOWNERS`/team, cost center, and on-call owner.
3. Inspect traffic, deployments, data classification, resource graph, and retention.
4. Notify potential parties able to assume ownership.
5. Temporarily restrict high-risk actions like widening permissions or adding new data if policy dictates.
6. Allow claim/transfer with appropriate approval.
7. If unclaimed, escalate to platform governance/cost/data owners.
8. Decide to retain, sleep, transfer, or decommission based on evidence.

### Do not assume the creator is owner forever

Creators may have left the company or changed teams. Owners should be **accountable team identities**, while creators remain historical metadata. Store `createdBy` and `ownerTeamId` separately.

## 20. Orphan Detection and Confidence Scoring

Orphan candidates can be ranked using multiple signals, yet scores only prioritize investigation—they never replace authorization.

Example factors:

- Missing owner in registry.
- No active deployment binding.
- No consumers in dependency graph.
- Resource absent from IaC state or ownership inventory.
- Past expiry with no valid renewal.
- Full telemetry showing zero activity over a fitting window.
- Accruing costs with no cost center.

### Classification examples

| Signals | Orphan confidence | Action |
| --- | --- | --- |
| Missing owner, stale telemetry, resource present in provider inventory | Low | Investigate; do not delete. |
| Owner team disbanded, resource receiving traffic | Cannot treat safely as orphan | Escalate/transfer urgently. |
| PR closed, lease expired, dedicated resource, zero consumers, owner confirmed | High | Decommission per policy. |
| Namespace gone yet DB/bucket still bound to another service | Not an orphan | Keep resource; remove exact binding. |
| No tags, no registry entry, yet DB holds data | High risk | Data owner/provider investigation. |

**No owner and no traffic** still do not prove authority to delete data. Classification, retention, and deletion authority are required.

## 21. Automation Controllers: Safe, Idempotent, and Fenced

A lifecycle controller can automate detection, notifications, renewals, sleeping, and cleanup. Yet it is also a destructive component if poorly designed.

### Invariants to uphold

1. Every action binds to `environmentId` and `incarnationId`.
2. Cleanup touches only resources with verified ownership bindings.
3. Shared resources only detach consumers/bindings per authority.
4. Every workflow uses an idempotency key and request generation.
5. Stale workers cannot delete resources belonging to newer generations.
6. Dry-run/plans exist for destructive or high-risk actions.
7. Partial failures retry without creating extra side effects.
8. Provider state is checked before marking `Deleted` or releasing quota.
9. Retention/legal/incident holds are evaluated prior to deletion.
10. Every decision has an audit trail and support path.

### Race condition illustration

Preview `orders-pr-217` hits TTL. A cleanup worker starts deleting the namespace. Simultaneously, a developer pushes a new commit creating `incarnation run-05`. If cleanup looks up resources only by namespace name, the old worker can wipe the new workload. Use **incarnation IDs, generation/fencing tokens, and resource IDs** so stale workers touch only resources from the old run.

## 22. Decommissioning Workflow with Dry-Run and Approvals

For low-risk resources, policies may permit automated cleanup after a grace period. For databases, production-derived data, shared resources, or ownerless resources, deeper checks are required.

### A pre-deletion plan

~~~text
Environment: orders-pr-217
Incarnation: run-04
Owner: team-checkout
Reason: PR closed; lease expired

Planned actions:
  delete: namespace/orders-pr-217
  delete: database/orders-pr-217-test
  delete: bucket/orders-pr-217-artifacts
  revoke: identity/orders-pr-217-workload
  revoke: secret-binding/orders-pr-217
  remove: dns/orders-pr-217.preview.example
  detach-only: shared-broker/orders-events-consumer
  retain-until: test-report-217 (retention policy)

Checks:
  owner-claim: none after grace period
  active-consumers: none for dedicated resources
  data-hold: false
  shared-resource-delete: prohibited
~~~

This is an illustrative plan. Real plans need provider resource IDs rather than display names as final identifiers. If owner claims, data holds, or consumer states cannot be verified, the plan must halt or route for review.

### Risk-tiered approvals

| Tier | Example | Decision |
| --- | --- | --- |
| **Low** | Ephemeral stateless previews, synthetic data, dedicated resources. | Auto-cleanup after notice/grace per policy. |
| **Medium** | Team integration with test DB and artifacts. | Owner claim/renew or owner approval prior to delete. |
| **High** | Production-derived data, shared resources, long-lived staging. | Data/resource owner review and verified plan. |
| **Critical** | Production or resources under legal/incident holds. | Dedicated change/incident/governance process; never idle auto-delete. |

## 23. Reconciling Registry, IaC, and Cloud Inventory

No single source sees everything:

- Registry knows owners, purposes, leases, and lifecycles.
- IaC state knows module-managed resources.
- Cloud providers know actual resources and billing status.
- Kubernetes knows cluster workloads and objects.
- IAM/secret managers know grants, credentials, and identities.
- Monitoring knows activity over observation windows.
- Billing knows recorded costs after a certain lag.

A reconciler needs to correlate by provider IDs and timestamps:

~~~mermaid
flowchart LR
    REG["Environment registry"]
    IAC["IaC state / bindings"]
    CLOUD["Cloud + Kubernetes inventory"]
    IAM["IAM / secret inventory"]
    MET["Activity / monitoring"]
    BILL["Cost / billing"]
    COMP["Correlate IDs, owner, generation, freshness"]
    CLASS{"Classify candidate"}
    CLAIM["Ownerless / orphan / stale queue"]
    HOLD["Hold / unknown / investigate"]
    PLAN["Verified decommission plan"]
    REG --> COMP
    IAC --> COMP
    CLOUD --> COMP
    IAM --> COMP
    MET --> COMP
    BILL --> COMP
    COMP --> CLASS
    CLASS -->|"evidence sufficient"| CLAIM --> PLAN
    CLASS -->|"missing or conflicting evidence"| HOLD
~~~

### Event-driven and periodic reconciliation

Events react quickly when PRs close, leases expire, or owners change teams. Periodic scans catch dropped events, unregistered resources, and lingering grants. Both are needed.

**Events can duplicate, arrive late, or arrive out of order.** Use event IDs, generations, source timestamps, and idempotent updates; never use last-event-received-wins for destructive state.

## 24. Handling Partial Failures and Stuck Cleanups

Cleanup can partially succeed:

- Namespace deleted, yet database provider times out.
- IAM grant revoked, yet existing tokens/sessions stay valid until expiry.
- DNS removed, yet load balancer remains.
- Bucket objects deleted, yet versioned objects/snapshots persist.
- Provider deleted resource, yet catalog missed the event.

### States to represent

| State | Meaning |
| --- | --- |
| `Decommissioning` | Workflow currently executing. |
| `CleanupPending` | Waiting on provider/consumer action. |
| `CleanupFailed` | Step errored or residual resources persist. |
| `Retained` | Resource/data intentionally retained per policy. |
| `Deleted` | All mandatory actions verified complete. |
| `Unknown` | Cannot verify because source/provider unavailable. |

Never mark `Deleted` just because an API returned `202 Accepted`. Retries must be idempotent, with backoff, limits, and escalation. If a provider API fails persistently, create a ticket/alert for the right owner instead of looping forever.

## 25. FinOps: Costs Must Tie to Owners and Purposes

Unused environments incur direct and indirect costs. FinOps needs to link **resource inventory → environment → service/team → cost center**.

### Cost metrics

- Cost by environment class and team.
- Cost of previews/ephemeral environments.
- Cost of idle candidates.
- Cost of retained snapshots, disks, and logs.
- Shared resource costs allocated via usage or allocation models.
- Unattributed costs lacking owner/cost center.
- Estimated savings vs. actual savings post-cleanup.

### Avoid misreading billing

Billing data lags; a deleted resource still appears in current-period reports. Never use zero cost as proof a resource is deleted. **Provider inventory and billing are complementary**: one shows existence, the other shows billed charges.

### Example idle cost estimate

Suppose a preview keeps a database and load balancer costing an estimated \$18/day combined. If 20 previews with no remaining purpose linger an extra 10 days:

\[
\text{Potential avoidable cost}
=20\times18\times10=3{,}600\text{ USD}
\]

This is an illustrative calculation excluding shared costs, billing lag, snapshot retention, or cleanup costs. Record actual savings only after reconciling invoices and confirming resources were reclaimed.

## 26. Security: Idle Resources Are Still Attack Surface

A zero-traffic environment can still:

- Keep an old public endpoint or firewall rule open.
- Run vulnerable images, runtimes, or database engines.
- Hold unrotated/unrevoked secrets and access keys.
- Have impersonatable IAM roles.
- Hold production-derived data past retention.
- Use outdated certificates or DNS records.
- Be skipped by patching/vulnerability management due to missing owners.

### Risk-based handling

1. Identify environment/resource owner and classification.
2. Inspect public exposure, IAM grants, secret references, and vulnerability status.
3. If activity is unneeded, consider **disabling ingress/egress or sleeping** per policy while awaiting claim.
4. Revoke unneeded credentials, checking dependencies first.
5. Never delete data/backups before retention and owners are assessed.
6. Put ownerless resources into a queue with SLAs and escalation.
7. Record evidence and notify accountable parties.

Not every idle resource needs immediate network cutoff: a scheduled staging environment may need to stay alive. Actions must follow purpose and threat models, not one blanket threshold.

## 27. Retention Holds and Exceptions

An environment may need to stay despite being idle:

- Incident investigations.
- Legal holds or evidence preservation requirements.
- Release certification/audits.
- Long-running performance experiments.
- Migration validation needing reproducible results.
- Data owner requesting snapshots retained during a retention window.

### Exception record fields

| Field | Contents |
| --- | --- |
| Exception ID | Unique identifier. |
| Owner/approver | Accountable person/team and approver. |
| Environment/resource scope | Exact objects retained. |
| Reason/purpose | Justification and related work. |
| Data/security classification | Protection level required. |
| Approved until | Review/expiration date. |
| Cost center/budget | Who bears the cost. |
| Access/retention controls | Who can access, which data is kept. |
| Exit criteria | Conditions to end the hold and decommission. |

Exceptions must never become a “never delete” checkbox. They require review dates, owners, and exit conditions. Upon expiration, the system must re-evaluate.

## 28. Service Catalog and Actionable Lifecycle States

The service catalog should quickly answer:

- Which service/team owns this environment?
- Who is accountable and able to claim it?
- What are its purpose, class, TTL, last activity, and data classification?
- What is in its resource graph; which resources are shared/dedicated?
- Are there any holds/exceptions/incidents?
- Why was it flagged idle/orphan/ownerless?
- When does the next action run, and who can decide?

### Example current view

~~~text
Environment: orders-pr-217
Service: orders-api
Owner: team-checkout
Class: testing / preview
Incarnation: run-04
Purpose: review PR #217
Last verified activity: 2026-12-01 09:00 UTC
Lease expires: 2026-12-02 09:00 UTC
Lifecycle: Expiring / grace period
Data: synthetic / orders-fixtures-v4
Resources:
  dedicated: namespace, test DB, bucket, DNS
  shared: messaging cluster (consumer binding only)
Security: test identity active; no production binding
Cost estimate: provider inventory + billing link
Next action: claim, renew, transfer or decommission
Runbook: environment lifecycle / cleanup
~~~

This is an illustrative display, not real environment state. UI must link to authoritative sources with freshness timestamps. Never show secrets or sensitive data in summary cards.

### Key reason codes

- `OWNER_NOT_FOUND`
- `LEASE_EXPIRED`
- `IDLE_THRESHOLD_REACHED`
- `RESOURCE_BINDING_MISSING`
- `RETENTION_HOLD_ACTIVE`
- `ACTIVE_CONSUMER_FOUND`
- `TELEMETRY_STALE`
- `CLEANUP_PROVIDER_ERROR`

Reason codes help developers understand why the system made a decision and how to resolve it.

## 29. Lifecycle API Contract

Self-service APIs can expose actions:

| Action | Meaning | Mandatory checks |
| --- | --- | --- |
| `claim` | Assume ownership or confirm current owner. | Does actor hold authority for service/team? |
| `transfer` | Switch owner team/resource. | New owner accepts; data/cost/support transfer. |
| `renew` | Extend lease. | Purpose, max lifetime, quotas, holds. |
| `sleep` | Pause/scale down. | Workload type, data consistency, resume contract. |
| `decommission` | Request ending the environment. | Owner, dependency graph, retention, approvals. |
| `hold` | Retain per incident/legal/business need. | Approver, reason, expiry/review date. |
| `reconcile` | Reconcile desired/observed inventory. | Source authority and scope. |

### Example response

~~~json
{
  "requestId": "lifecycle-req-217",
  "environmentId": "orders-pr-217",
  "incarnationId": "run-04",
  "action": "decommission",
  "status": "accepted",
  "conditions": [
    {"type": "OwnerVerified", "status": "True"},
    {"type": "RetentionChecked", "status": "True"},
    {"type": "SharedResourcesProtected", "status": "True"},
    {"type": "ProviderCleanup", "status": "Unknown"}
  ],
  "statusUrl": "https://platform.example.org/lifecycle/lifecycle-req-217"
}
~~~

The response only confirms receipt and selected checks. `Deleted` can be reported only once provider cleanup is verified. APIs need idempotency keys, generations, and reason codes to handle retries.

## 30. Runbook for Handling Orphan/Ownerless Environments

An operational runbook needs clear steps so responders do not guess.

### Upon detection

1. Open environment/resource record and verify IDs, incarnation, provider scope.
2. Check owner/team directory, service registry, repository, and cost center.
3. Review last activity with source/timestamp; verify telemetry completeness.
4. Check deployments, consumers, DB connections, jobs, and network routes.
5. Determine data classification, backups, retention, and holds.
6. Assess public exposure, IAM grants, secrets, and vulnerability status.
7. Choose claim/transfer, notify, sleep, retain, or decommission.
8. If deleting, generate a plan/dry-run and confirm deletion authority.
9. Execute cleanup per resource class, checking partial failures.
10. Reconcile cloud/IAM/DNS/billing and update catalog/audits.

### When owner cannot be identified

- Do not grant additional permissions or widen exposure by default.
- Never delete stateful data based solely on inactivity.
- Escalate to service owner, cost owner, data owner, or platform governance.
- If clear security risk exists, apply controlled containment and notify incident/security.
- Document who owns the next decision and its deadline.

### When cleanup fails

Keep `CleanupFailed` or `Unknown` status, store resource IDs and provider errors, alert owners/operators, retry with backoff, and never release quotas for unverified resources.

## 31. Measuring Lifecycle Effectiveness and Developer Experience

An effective lifecycle capability trims cost and risk without unexpectedly taking away needed developer environments.

| Category | Metric | Interpretation |
| --- | --- | --- |
| **Ownership coverage** | Rate of environments/resources with valid owners. | Separate team owner from creator. |
| **Ownerless age** | Time from detection to claim/transfer/decommission. | Track escalation SLAs. |
| **Idle cost** | Cost of idle candidates over time. | Use billing + inventory, noting billing lag. |
| **Orphan resource count** | Provider resources lacking valid bindings/owners. | Separate unknown from verified orphans. |
| **Expiry compliance** | Rate of previews ending within TTL/grace policies. | Exclude valid retained exceptions as errors. |
| **Cleanup completeness** | Rate of cleanups verifying data, IAM, DNS, and resources. | Measure by provider state. |
| **Cleanup failure rate** | Rate of workflows hitting partial/provider failures. | By resource class and provider. |
| **Unintended deletion** | Count of active/shared/retained resources wrongly deleted. | Target zero; analyze near misses. |
| **Access revocation latency** | Time from expiry until grants actually revoke. | Inspect provider and session/token behavior. |
| **Cost attribution coverage** | Rate of spend tied to environment/team/cost center. | Shrink unattributed costs. |
| **Developer interruption rate** | Count of needed environments unexpectedly slept/deleted. | Measures false positives and idle model quality. |
| **Lifecycle task success** | Rate of claim/renew/transfer/delete completed self-service. | Track ticket/manual intervention volume. |

### Do not optimize solely for deleted environment count

Deleting lots of resources does not prove good FinOps. The system might have deleted staging prematurely, wiped needed snapshots, or forced repeated recreations. Combine **actual savings, cleanup correctness, unintended deletions, and DX**.

## 32. Roadmap to Implement the Capability in an IDP

### Phase 1 — Inventory and ownership

- Standardize service/environment/resource IDs.
- Attach owner team, purpose, class, cost center, and data classification.
- Connect registry to cloud/Kubernetes/IAM inventories.
- Classify shared, dedicated, externally-managed, and retained resources.

### Phase 2 — Leases and notifications

- Add TTLs/leases to preview templates.
- Surface last activity and freshness.
- Send pre-expiry notifications.
- Build claim/renew/transfer flows with owner verification.

### Phase 3 — Safe lifecycle actions

- Add sleep/scale-to-zero for fitting resource classes.
- Build decommission plans/dry-runs.
- Verify dependency graphs, data retention, and deletion authority.
- Add idempotency, generation fencing, and partial-failure statuses.

### Phase 4 — Reconciliation and orphan detection

- Compare registry, IaC, provider inventory, IAM, and billing.
- Classify unknown/orphan candidates using confidence and evidence.
- Create queues/alerts for ownerless resources.
- Measure cost attribution and cleanup completeness.

### Phase 5 — Policy and FinOps expansion

- Add risk tiers, retention holds, and approval workflows.
- Auto-clean low-risk previews past grace periods.
- Reconcile shared resources, snapshots, secrets, DNS, and quotas.
- Pilot with developer teams and tune idle thresholds.

~~~mermaid
flowchart LR
    INV["Inventory + stable IDs"]
    OWN["Owner, purpose, data, and cost metadata"]
    LEASE["TTL / lease / idle signals"]
    CLAIM["Notify + claim / transfer / renew"]
    PLAN["Dependency + retention + risk assessment"]
    CLEAN["Safe decommission + verification"]
    MET["FinOps, security, and DX metrics"]
    INV --> OWN --> LEASE --> CLAIM --> PLAN --> CLEAN --> MET
    MET -. "tune policies and thresholds" .-> LEASE
~~~

## 33. Common Mistakes

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| **Deleting immediately on low CPU.** | Halts batch/scheduled/staging environments. | Workload-aware activity models and grace periods. |
| **No owner team.** | Nobody accountable for cost, data, and lifecycle. | Mandatory owner team, transfer workflows. |
| **Creator is permanent owner.** | Employee leaves yet resources persist. | Separate `createdBy` and `ownerTeamId`. |
| **Deleting only the namespace.** | DBs, buckets, IAM, DNS, and snapshots remain. | Resource graphs and provider verification. |
| **Deleting shared resources with one environment.** | Breaks other consumers. | Detach bindings; delete resources only with owner authority. |
| **Using missing telemetry as idle signal.** | Deletes active environments. | `Stale`/`Unknown` states and source checks. |
| **Infinite renewal with one button.** | Previews turn into permanent resources. | Maximum lifetime, purpose reviews, and exceptions. |
| **No grace period/notifications.** | Developers lose active environments. | Notices, claims, escalations, and support links. |
| **Keeping snapshots forever to avoid decisions.** | Cost and sensitive data accumulate. | Retention owners, expiry, and reviews. |
| **Deleting IAM roles by name.** | Can break other workloads. | Provider IDs, trust graphs, and consumer checks. |
| **Cleanup success based on HTTP 202.** | Resources still exist at provider. | Observed deletion and reconciliation. |
| **Last event received wins.** | Stale events delete new incarnations. | Generation/fencing and idempotency. |
| **Not allocating shared costs.** | Teams never see real costs. | Allocation models and cost attribution. |
| **Measuring number of resources deleted.** | Incentivizes over-cleanup. | Actual savings + correctness + DX. |
| **Ownerless means delete immediately.** | Data loss or breaking active services. | Escalation, retention, and deletion authority. |

## 34. Case Study: Cleaning Up Abandoned Checkout Environments

A company has eight backend teams and an IDP provisioning environments from templates. The checkout team previously created `orders-staging`, `orders-pr-217`, and a database testing sandbox. Six weeks later:

- The preview creator transferred teams; the service catalog still lists that personal email as owner.
- PR #217 closed, yet the namespace, managed PostgreSQL, bucket, and public DNS remain.
- The database holds data seeded from production with only names and emails stripped.
- A queue broker is shared with three other services; one consumer remains active.
- The preview's IAM role can read secrets in the production account.
- Logs and test reports are retained indefinitely.
- Monitoring shows zero metrics for 10 days due to a broken exporter.
- Billing shows \$240/month unattributed to any cost center.
- The former owner team disbanded; nobody claims ownership.
- An old cleanup job keeps retrying and looks up resources solely by namespace name.

### Tasks

1. Classify each environment/resource as idle, stale, orphan candidate, ownerless, retained, or active.
2. Identify missing evidence and why absent metrics cannot prove idleness.
3. Find a new owner via service registry, repo/team ownership, cost center, and resource owners.
4. Design notification, claim, transfer, and escalation workflows.
5. Classify database data, logs, reports, snapshots, and retention holds.
6. Assess the production secret access and required containment.
7. Map the dependency graph for the queue broker, consumers, and preview topic; identify what only detaches bindings.
8. Create a decommission plan with resource IDs, generation fencing, dry-run, and approval.
9. Handle IAM, DNS, DB, bucket, namespace, logs, and cost attribution.
10. Fix the cleanup job so it never touches new incarnations and handles partial failures.
11. Define terminal states if the database still holds a retention hold or provider APIs cannot verify deletion.
12. Choose metrics evaluating actual savings, ownership coverage, cleanup correctness, revocation, and developer interruption.

### A reference approach

First mark the environment **`OwnerlessCandidate`/`UnknownActivity`**, because a broken exporter means 10 days of missing metrics is not proof of idleness. Query service/team registries and resource inventory to find a new owner; escalate to data/cost owners if the old team disbanded. Inspect the production-secret grant and restrict/revoke permissions per incident/security processes. For the production-derived database, assess classification, owner, retention, and copies before deletion. Keep the shared broker, removing only dedicated consumers/topics once zero remaining consumers are confirmed. Cleanup uses provider resource IDs and incarnation IDs rather than namespace names; delete dedicated preview resources per plan and verify each step. Logs/reports follow owned/expiring retention. Catalog updates state to `Retained`/`Deleted`/`CleanupFailed` based on evidence, and billing reconciles after lag.

**Never conclude a database can be deleted simply because a PR closed.** Data, shared dependencies, permissions, and ownership have separate lifecycles.

## 35. Operational Checklist

### Ownership and inventory

- [ ] Every environment has owner team, purpose, service ID, environment ID, and incarnation ID.
- [ ] Creator separated from owner; transfer/claim handles team or staff changes.
- [ ] Resource inventory stores provider IDs, account/region/tenant, owners, consumers, and lifecycle classes.
- [ ] Dedicated, shared, externally-managed, retained, and unknown resources distinguished.
- [ ] Cost center/billing attribution and support runbooks exist.

### Idle and expiration

- [ ] Idle definitions tailored by workload type and telemetry freshness.
- [ ] TTL, lease, grace period, maximum lifetime, and retention separated.
- [ ] Notifications include owner, reason, timestamp, impact, and actions.
- [ ] Renewals validate purpose, quotas, owners, and maximum lifetimes.
- [ ] Ownerless/unknown candidates have escalation SLAs.

### Decommissioning and cleanup

- [ ] Dependency graphs and deletion authority verified.
- [ ] Data classifications, backups, snapshots, and legal/incident holds checked.
- [ ] Shared resources detach bindings/consumers only, never accidentally deleted.
- [ ] IAM, secrets, certificates, DNS, networking, DBs, storage, and logs all have lifecycles.
- [ ] Dry-run, idempotency, generation fencing, and partial-failure handling implemented.
- [ ] `Deleted` recorded only after provider verification; quotas release against reality.

### Measurement

- [ ] Ownership coverage and ownerless age.
- [ ] Idle cost, orphan candidates, and cost attribution.
- [ ] Cleanup completeness/failures and unintended deletions.
- [ ] Access revocation latency and security findings.
- [ ] Developer interruption/task success and lifecycle ticket volume.

## 36. Takeaways

- **Idle, stale, orphaned, ownerless, expired, and abandoned are distinct states.** Each needs tailored signals and actions.
- **Owners must be stable teams or identities**, not just environment creators. Creators, service owners, resource owners, data owners, and cost owners can differ.
- **Resource ownership follows dependency graphs and provider IDs.** A namespace does not represent all databases, buckets, IAM, DNS, logs, and snapshots.
- **Missing telemetry does not mean zero activity.** `Unknown`/`stale` requires investigation, never defaulting to `idle`.
- **TTLs, leases, idle thresholds, grace periods, maximum lifetimes, and data retention** solve separate problems.
- **Notifications, claims, transfers, and escalations** help developers keep needed environments and avoid accidental deletions.
- **Decommissioning requires verifying consumers, data, backups, secrets, IAM, networking, and deletion authority.** Shared resources detach bindings only when one environment ends.
- **Cleanup must be idempotent, generation-fenced, and provider-verified.** HTTP Accepted does not mean resources are gone.
- **FinOps requires cost attribution and actual savings**, balanced with cleanup correctness and developer experience.
- **The IDP is an internal product:** creating, operating, and ending environments all require self-service contracts, guardrails, catalog integration, runbooks, and clear metrics.

**Self-review question:** A preview has passed its TTL, the individual creator left the team, telemetry dropped, the database holds production-derived data, the queue still serves another consumer, and an IAM role can still read production secrets. Build the **classification, claim/transfer, containment, retention review, notification, decommission plan, dependency-ordered cleanup, and verification workflow**. What evidence permits marking `Deleted`, and under what conditions must `Ownerless`, `Retained`, `Unknown`, or `CleanupFailed` be kept?
