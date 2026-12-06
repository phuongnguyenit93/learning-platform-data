# Managing the Lifecycle from Creation to Resizing and Decommissioning

> **Chapter:** Shared Services  
> **Context:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM — an Internal Developer Platform (IDP) designed as an internal product helping developers create services, provision resources, and deploy via golden paths; integrating service catalog, software templates, self-service APIs, guardrails, operations, and measuring developer experience.  
> **Focus:** Managing the full lifecycle of databases, caches, queues/event streams, and object storage: creation, binding, usage, capacity resizing, operations, recovery, upgrades, permission changes, revocation, and decommissioning.  
> **Scope:** Offerings with published owners, support levels, and boundaries. YAML, APIs, figures, and diagrams in this lesson are illustrative examples, not an IDP standard or pre-existing service commitment.

## Learning Objectives

After completing this lesson, you will be able to:

1. Explain why the **backing-service lifecycle** must be treated as a long-term product contract rather than just a successful provisioning workflow.
2. Distinguish service offering, service instance, service binding, application consumer, desired state, and actual state.
3. Design state machines for creation, updates, degradation, recovery, deletion, and handling partial failures.
4. Build self-service APIs with idempotency, resource versioning, preconditions, asynchronous states, and reconciliation.
5. Choose how to resize capacity or throughput according to database, cache, queue/stream, and object storage traits; anticipate limits, costs, downtime, and data risks.
6. Organize backups, restores, credential rotation, version upgrades, and migrations as change journeys with authorization, acceptance criteria, and rollbacks.
7. Classify unused resources, apply expiration/TTLs, notify owners, and safely decommission according to data classification, retention, and legal holds.
8. Avoid accidental data deletion, orphan resources, secret leaks, policy bypasses, resource drift, and rising operational costs when scaling self-service.
9. Divide responsibilities across application teams, platform teams, SRE/DBA/data teams, and providers.
10. Measure coverage, self-service completion, change lead time, failure rates, incidents, costs, and reclamation effectiveness to guide IDP improvements.

## 1. Why Does the Lifecycle Matter More Than a Create Button?

A development team creating a dev database in five minutes via the portal is a good experience — **but only the starting point**.

After a few months, situations evolve:

- Data grows, filling storage and requiring a capacity increase.
- Connections rise, queries slow down, or compute resources run short.
- An engine version approaches end of support and must be upgraded.
- Workload credentials must be rotated after staffing changes or security alerts.
- Another service needs a binding with limited read permissions.
- The app team wants to move from dev to production with different backups, restores, and on-call.
- Unused dev resources stay around, while backups, bucket objects, and IAM roles keep accruing charges.
- An app is deleted yet the service catalog still records dependencies, leaving unclear whether the resource can be deleted.
- A delete workflow times out after the provider has already begun executing, leaving an ambiguous state.
- A production database is accidentally deleted despite containing data required under policy.

If the IDP automates only Create, these changes revert to manual tickets, ad-hoc scripts, or direct cloud-console edits. The golden path stops being the standard path once the resource is provisioned.

**Thesis:** A backing-service offering is truly mature only when application teams have a supported path across **Create → Use → Change → Recover → Retire**, with clear policies and accountable owners.

### 1.1. Two Objects with Different Lifecycles

| Object | Example | Lifecycle |
| --- | --- | --- |
| **Service instance** | PostgreSQL orders-dev, Redis cache-dev, queue email-jobs, bucket invoices-dev | Provision, ready, scale/update, degrade, restore, decommission |
| **Service binding** | order-api connecting to DB, email-worker consuming queue | Request, grant, ready, rotate/modify, revoke |

Deleting a binding does not necessarily mean deleting the resource. Deleting a resource must account for **all remaining dependent bindings and consumers**, retention, and actual data. Separating these two objects allows one database to serve multiple apps with different permissions and safely revoke individual consumers.

### 1.2. Lifecycle from a Product Perspective

| Stage | What Users Want to Do | IDP Commitment to State |
| --- | --- | --- |
| Discover | Pick the right service | Offering, scope, tier, limits, cost |
| Create | Receive a usable resource | Permissions, quotas, workflow, READY verification |
| Bind to app | Connect securely | Identity, secret ref, network, ACL/binding |
| Use | Run stable workloads | Observability, SLOs, support route |
| Change | Scale size, throughput, retention up/down | Eligibility, plan, downtime, cost, rollback |
| Maintain | Rotate, patch, upgrade, migrate | Versioning, notices, testing, maintenance windows |
| Recover | Handle incidents, restore data | Backup policy, tiered RPO/RTO, drills |
| Reclaim | Stop using and stop paying | Dependency checks, retention, revoke, audit |
| Retire | Preserve or delete data per policy | Deletion proof and appropriate record retention |

Not every package supports every action via self-service. For example, a production database may allow viewing status and opening a restore request, while executing the restore requires approval and DBA/SRE assistance.

## 2. Concepts to Distinguish

### 2.1. Offering, Instance, Consumer, and Owner

- **Capability:** category of ability, e.g., storing relational data or running background jobs.
- **Offering/package:** scoped contract with support level, e.g., PostgreSQL Dev Standard.
- **Instance:** specific resource provisioned from an offering, with ID, owner, region, size, state.
- **Consumer:** workload or application using the instance.
- **Binding:** permissions, identity, and connectivity between consumer and instance.
- **Owner:** party accountable for lifecycle, cost, and data decisions.
- **Provider:** system implementing the database, cache, queue, or object storage.
- **Operator/controller:** component executing or reconciling desired state where present.

An instance may outlive the application that created it. Conversely, an application may migrate connections from an old database to a new one while keeping both instances running during migration.

### 2.2. Desired State vs. Actual State

**Desired state:** approved target state, e.g., medium database, dev region A, encrypted, 14-day TTL.

**Actual state:** real condition reported by the provider, e.g., small size, 80% storage, backup running, or resource deleted.

**Observed state:** what the IDP can verify from the provider, IAM, network, backups, and monitoring. Observed state may lag or be incomplete.

When these three diverge, the IDP needs reconciliation and reporting mechanisms rather than assuming every change is instantaneously synchronous.

### 2.3. Workflow Status Differs from Data Health

A storage-expansion request may be **UPDATING** while the database is still **SERVING** app connections. A restore request that completed technically yet whose data has not been verified by the app owner may be **NOT VERIFIED** from a business standpoint.

Separate:

1. **Operation status:** which request is running and its result.
2. **Resource lifecycle:** provisioning, ready, updating, deleting, or deleted.
3. **Health status:** healthy, degraded, unavailable, unknown.
4. **Data safety status:** backup/retention/restore verification and data-preservation constraints.

Do not collapse everything into a single active/false boolean column.

## 3. Reference Architecture for Backing-Service Lifecycle

An IDP should orchestrate existing trusted tools such as IaC, cloud providers, Kubernetes operators, IAM, secret managers, the service catalog, backups, and observability. There is no need to build a database engine or replace specialized controllers.

~~~mermaid
flowchart TB
    Dev["Developer / Application owner"] --> UI["Portal / Template / CLI"]
    UI --> API["IDP API: authn, authz, policy, offering"]
    API --> Workflow["Lifecycle workflow + durable state"]
    Workflow --> IaC["IaC / Operators / Provider API"]
    IaC --> Resources["DB / Cache / Queue / Object Storage"]
    Workflow --> Binding["Identity + Network + Service Binding"]
    Workflow --> Catalog["Catalog / Ownership / Dependencies"]
    Workflow --> Backup["Backup / Restore / Data Policy"]
    Workflow --> Observe["Observability / Audit / Cost"]
    IaC --> Reconcile["Actual state observation"]
    Resources --> Reconcile
    Reconcile --> Workflow
    API --> Status["Operation status + actionable errors"]
    Status --> Dev
~~~

### 3.1. Responsibility Boundaries

| Layer | Responsibility | Not Automatically Guaranteed |
| --- | --- | --- |
| Portal/CLI | Guide package selection and actions | Security if server skips checks |
| IDP API | Authz, inputs, quotas, policies, idempotency, audit | Provider finished upon HTTP 202 |
| Workflow/controller | Orchestration, retries, durable state, reconciliation | Correct business database queries |
| Provider/operator | Resource state and specialized operations | Correct application binding |
| Identity/binding | Workload access with permitted actions | App handles transactions/duplicates cleanly |
| Backup/restore | Copies and recovery operations per tier | RPO/RTO met without drills |
| Catalog | Owners, offerings, resource/dependency refs | Metadata always fresh without reconciliation |
| Monitoring/FinOps | Metrics, audits, usage/costs | Automatically optimizing all workloads |

### 3.2. Do Not Duplicate Sources of Truth

- Actual resource state should be verified from the provider.
- Desired config should have one clearly defined source—either IaC/GitOps or a controller state store, depending on architecture.
- Ownership should come from a trusted registry/catalog.
- Secret values stay in the secret manager; the IDP stores references only.
- Request audits live in an appropriate logging/audit system.
- Billing/usage comes from cloud/FinOps sources.

If a user alters a resource via the cloud console behind the IDP's back, **drift** occurs. Establish a policy: prohibit out-of-band edits, support controlled import, or detect and require review—never silently overwrite when data loss is possible.

## 4. A Failure-Resilient State Machine

Good lifecycle management needs a clear state machine with **guarded transitions**. This is a resource-level example, not a prescription for every provider.

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> VALIDATING
    VALIDATING --> REJECTED: Scope / policy denied
    VALIDATING --> PROVISIONING: Authorized
    PROVISIONING --> BINDING: Provider created
    PROVISIONING --> FAILED: Provision error
    BINDING --> READY: Access and checks pass
    BINDING --> FAILED: Binding error
    FAILED --> RECONCILING: Safe retry / investigation
    RECONCILING --> PROVISIONING: Resource not yet created
    RECONCILING --> BINDING: Resource exists, binding pending
    READY --> UPDATING: Resize / rotate / upgrade
    UPDATING --> READY: Verified change
    UPDATING --> DEGRADED: Partial failure
    READY --> DEGRADED: Incident
    DEGRADED --> RECOVERING: Repair / restore
    RECOVERING --> READY: Health and data verified
    RECOVERING --> DEGRADED: Recovery not complete
    READY --> DECOMMISSION_PENDING: Authorized retirement
    DEGRADED --> DECOMMISSION_PENDING: Authorized retirement
    DECOMMISSION_PENDING --> DELETING: Retention / dependency checks pass
    DELETING --> DELETED: Provider and access cleanup verified
    DELETING --> DELETE_BLOCKED: Policy / partial failure
    DELETE_BLOCKED --> DELETING: Reconcile / approval
    DELETED --> [*]
~~~

### 4.1. State Transition Principles

1. **Each operation gets its own operation ID**, never overwriting prior operation history.
2. **State transitions require preconditions**, e.g., disallow resize while a restore is running if the provider does not support it.
3. **Resources containing data must be protected**, never deleted just because a creation workflow failed at another step.
4. **Timeouts do not equal total failure**; re-read actual state.
5. **READY requires verification criteria**, not merely provider available status.
6. **Policies may change between request and execution**; define revalidation rules.
7. **No infinite retries**; cap attempts, use backoff, and escalate.
8. **Audit every transition** including actor, permissions, policy version, and outcome.

### 4.2. Instance State and Operation Status Must Be Viewed Separately

| Operation | Instance State | Meaning |
| --- | --- | --- |
| Scale request PENDING | READY | App still serving, request not yet executed |
| Scale RUNNING | UPDATING or READY | Change may be online depending on provider |
| Scale FAILED | READY / DEGRADED | Resource may still serve at old size |
| Restore RUNNING | RECOVERING | Restoring does not mean serving |
| Delete PENDING_APPROVAL | READY | Resource not yet approved for deletion |
| Delete FAILED | DELETE_BLOCKED | Needs inventory and safe resolution |
| Backup FAILED | READY / DEGRADED | App may still run while data-protection posture degrades |

Reporting "resource FAILED" for every update error can mislead users into thinking the app stopped running when the old size is still serving.

## 5. Contract of a Self-Service Journey

An offering must publish **supported actions**, not just Create inputs.

| Action | Target | Required Inputs | Completion Criteria | Approval May Be Needed |
| --- | --- | --- | --- | --- |
| Create | New instance | Offering, team, environment, preset, data | Resource READY, binding/metadata per contract | Production or over quota |
| Get status | Instance/operation | Authorized ID | Clear state and verification source | No, but read permission required |
| Bind | Consumer + instance | Identity, permission profile | Consumer allowed to connect | Cross-team/data access |
| Resize | Instance | Target size/throughput | Provider at target size, app health checked | Over quota or disruption risk |
| Rotate | Binding/credential | Scope/version | App uses new credential, old credential handled | Sensitive permissions |
| Upgrade | Engine/instance | Target version, plan | New version, compatibility tests, rollback/runbook | Production or breaking change |
| Backup/restore | Data instance | Recovery point, destination | Tiered restore/validation | Production/sensitive data |
| Unbind | Binding | Consumer, resource | Permissions revoked per real semantics | When multiple consumers depend |
| Delete | Instance | Reason, owner/data confirmation | Resource/permission/billing cleanup verified | Production, retention, legal hold |
| Extend TTL | Instance | New expiry, reason | Expiration policy updated | Exceeds cap |

Not every action is immediately automated. For example, restoring a production database might be **assisted**, yet users still need a standard path to request, track, and receive results.

### 5.1. READY Conditions After Create

For PostgreSQL Dev Standard, READY may require:

- Instance created with the right engine/version and size.
- Private network and TLS per policy.
- App identity/grants and secret reference attached.
- Test connection with app permissions (not admin).
- Resource has owner, cost allocation, monitoring, and tiered backup policy.
- User receives instance ID, status URL, binding refs, docs, and support route.

For queues, READY requires queue existence and profile-matched publish/consume rights; it does not promise business handlers execute exactly-once. For caches, READY does not promise data survives eviction. For buckets, READY requires private policies and scoped access, not promising uploaded files are safe if the app skips content checks.

## 6. Designing Asynchronous APIs and Idempotency

Create, scale, restore, or delete can take several minutes. Do not hold a long HTTP connection open and infer success/failure from a client timeout.

### 6.1. Instance Creation Request

~~~http
POST /v1/service-instances
Idempotency-Key: team-orders-db-dev-2026-001
Content-Type: application/json
Authorization: Bearer <trusted-user-token>

{
  "offeringId": "postgresql-dev-standard",
  "offeringVersion": "1",
  "serviceId": "order-api",
  "ownerTeam": "team-orders",
  "environment": "dev",
  "dataClassification": "synthetic",
  "sizePreset": "small",
  "expirationDays": 14
}
~~~

This is an illustrative API. The IDP must verify `ownerTeam`/entitlement from a trusted source rather than relying solely on the client.

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-601
Content-Type: application/json

{
  "operationId": "op-601",
  "state": "PENDING",
  "targetResourceId": "db-orders-dev-01",
  "statusUrl": "/v1/operations/op-601"
}
~~~

**202 Accepted does not mean the resource is READY.** What matters is that users can track progress, receive remediation, and inspect the final outcome.

### 6.2. Idempotency Keys and Resource Versioning

A retried request with the same idempotency key and valid payload **must not create another database**. The IDP must:

- Bind keys to actor/owner/operation/scope for the contract duration.
- Detect key reuse with a different payload.
- Persist request ↔ operation ↔ resource mappings.
- Inspect actual state before retrying at the provider.
- Never reuse a Create idempotency key for an unrelated Scale or Delete.
- Enforce concurrency control: certain operations must not run simultaneously on the same resource.

When changing sizes, **optimistic concurrency control** or resource versioning is also needed to prevent two independent requests from overwriting each other.

For example: team A requests small → medium; simultaneously, another automation requests small → large. Without preconditions, the final outcome and bill could contradict intent.

### 6.3. Resize Request with Version Condition

~~~http
POST /v1/service-instances/db-orders-dev-01/resize
Idempotency-Key: resize-orders-db-medium-003
If-Match: "resource-version-17"
Content-Type: application/json

{
  "targetSizePreset": "medium",
  "reason": "Increased test traffic",
  "changeWindow": "approved-dev-window"
}
~~~

The `If-Match` header is **one design pattern** to avoid mutating stale versions. Systems may use `expectedVersion` in the body or other locking mechanisms; clearly define conflict handling and how to re-read current state.

### 6.4. Conditional Operation Status

~~~json
{
  "operationId": "op-621",
  "resourceId": "db-orders-dev-01",
  "type": "RESIZE",
  "state": "RUNNING",
  "requestedBy": "team-orders",
  "requestedTarget": { "sizePreset": "medium" },
  "currentObserved": { "sizePreset": "small" },
  "progress": {
    "step": "provider-resize",
    "providerAccepted": true,
    "verified": false
  },
  "documentationUrl": "https://docs.example.org/ops/database-resize",
  "supportRoute": "platform-data-help"
}
~~~

Do not claim a resize succeeded just because the provider API accepted the request. Observe that the resource reached the expected size/health and record completion conditions.

### 6.5. Actionable Errors Without Secrets

~~~json
{
  "operationId": "op-621",
  "resourceId": "db-orders-dev-01",
  "type": "RESIZE",
  "state": "FAILED",
  "failure": {
    "code": "RESIZE_LIMIT_EXCEEDED",
    "category": "POLICY_OR_QUOTA",
    "retryable": false,
    "message": "Target exceeds approved quota",
    "remediation": "Select a smaller preset or submit a quota increase request"
  },
  "observedResourceState": "READY",
  "cleanupRequired": false
}
~~~

Do not return sensitive stack traces or credentials in error payloads. **Policy denial**, **provider capacity unavailable**, **concurrency conflict**, and **workflow bug** are distinct error categories requiring different handling.

## 7. Managing Concurrent Changes on a Single Resource

When a resource is managed by multiple automations or teams, conflicting operations must be prevented.

### 7.1. Potentially Conflicting Operations

| Operation A | Operation B | Risk |
| --- | --- | --- |
| Resize | Delete | Continuing to resize a resource being deleted |
| Restore | Schema migration | New data overwritten or schema mismatch |
| Credential rotation | App deployment | App fetches invalidated secret version |
| Engine upgrade | Backup configuration change | Incompatible recovery windows |
| Bucket lifecycle change | Data retention hold | Prematurely deleting retained data |
| Queue retention change | Consumer replay | Insufficient events left to replay |
| Resource owner transfer | Revoke old IAM | Consumer disruption or lingering excess rights |

One approach is **serializing mutually incompatible operations** per resource using expected versions and operation locks with TTL/recovery. Yet never leave locks stuck indefinitely if a worker crashes. Durable workflows must have a policy-governed lock recovery path.

### 7.2. Intent Differs from Reconciliation

When a user selects medium, the IDP saves **desired size=medium** after passing policy. The provider may take a while before reporting medium. The reconciler checks and advances, without requiring the user to resend requests.

If the provider is already at medium while IDP telemetry still reports small, handle **stale observation** and refresh state before retrying. Retrying is not always the right answer.

### 7.3. Manual Changes and Drift

If an engineer changes instance size in the cloud console without updating desired state, the IDP has policy options:

- **Prevent:** use IAM to block out-of-band modifications where possible.
- **Detect and alert:** compare desired vs. actual and require review.
- **Reconcile back:** restore desired state if safe and permitted.
- **Import/adopt:** update desired state after approval and evidence.

For production data, **auto-reconciling via delete/recreate** can be catastrophic. Never treat every form of drift as trivially fixable like correcting a label.

## 8. Scaling and Resizing Models by Need

Capacity changes can take several forms:

- **Vertical scaling:** increasing/decreasing CPU, RAM, or instance/node size.
- **Horizontal scaling:** adding replicas, shards, partitions, or workers to distribute load.
- **Storage scaling:** increasing capacity, changing tier, or adjusting throughput/IOPS.
- **Elastic/autoscaling:** auto-adjusting from signals within policy bounds.
- **Application-level scaling:** tuning connection pools, consumer concurrency, batching, or caching before enlarging resources.

Not all services support scaling down, scaling up, or online changes identically. Some providers only allow increasing storage; shrinking storage may require creating a new instance and migrating data.

### 8.1. Questions Before Scaling

1. Is the bottleneck truly compute, memory, IOPS, storage, network, or the application?
2. Which baselines and metrics prove the need?
3. Is the target size within quota/budget and the offering?
4. Will the change trigger downtime, failover, eviction, lag, or dropped sessions?
5. Does the provider support online resizing or require a maintenance window?
6. Are backups/restore points and practical rollback available?
7. Could scaling down cause capacity exhaustion when workload picks back up?
8. Is there a cheaper/lower-risk change like indexing, query tuning, backpressure, or TTL tuning?
9. After the change, who verifies the app actually improved?
10. How does long-term run cost change and who owns it?

### 8.2. Separating Technical Checks from Outcomes

| Technical Question | Product Outcome Question |
| --- | --- |
| Does provider report instance at 4 vCPU? | Did application p75 query/response time improve? |
| Does queue have additional partitions? | Did consumer lag and job processing time drop? |
| Did cache memory increase? | Did hit rate improve without pointless cost increase? |
| Did bucket switch storage class? | Is data still accessible when needed, at suitable retrieval cost? |

Resize success should have **two acceptance layers**: provider/guardrail state passes, and application impact aligns with expectations. The IDP need not guarantee every query gets faster, yet must provide observability so users can evaluate.

## 9. Databases: Modifying Compute, Storage, and Topology

Databases are stateful resources with high change risk. Scaling capacity must consider **data and recoverability**, not just picking a new size.

### 9.1. Tunable Dimensions

| Change | Meaning | Risk |
| --- | --- | --- |
| Increase CPU/RAM | Query capacity, cache memory | Restart/failover/cost depending on provider |
| Increase storage | More data space | May be irreversible; IOPS/billing shifts |
| Change storage tier/IOPS | Storage performance | Cost levels, maintenance, provider limits |
| Add read replicas | Offload read traffic | Replica lag, read-after-write consistency |
| Adjust connection pools | Reduce connection overload | Misconfiguration can increase timeouts |
| Partition/shard | Distribute data/throughput | Complexity, keys/transactions, migrations |
| Engine upgrade | Security/features and EOL | Schema/driver/extension compatibility |
| HA topology | Reduce some outage modes | Cost, failover, and replication semantics |

### 9.2. Almost-Full Storage Does Not Always Mean Simply Adding GB

Check:

- How transaction logs, temp files, indexes, and actual data are growing.
- Projected growth rate until hitting the storage ceiling.
- Whether data has TTL/archival or partition retention.
- Whether provider couples storage size and IOPS/performance.
- Whether backup retention and snapshot storage grow too.
- Whether recovery procedures exist before high-risk actions.

A good dashboard shows a **capacity forecast**, utilization, growth rate, and action options—not merely a context-free "Increase size" button.

### 9.3. Scaling Down and Migration

Suppose a database has a 500 GiB volume while actual data is only 80 GiB. The provider might disallow shrinking volumes in place. A viable path could be:

1. Create a new instance with appropriate capacity.
2. Confirm backup/restore or logical migration paths.
3. Sync data and verify schema and consistency.
4. Switch connections/bindings in a controlled manner.
5. Measure performance and handle rollback readiness.
6. Retain the old instance per retention/cutover plan before deletion.

Do not present **Scale down** as a simple in-place operation if the provider actually requires a complex migration.

### 9.4. Data-Driven Database Resize Decisions

A production change plan should include:

- Data owner and authorized approvers.
- Baselines for storage, CPU, connections, latency, and errors.
- Backup status and available recovery points.
- Maintenance window, expected interruption/connection resets.
- Plan A, rollback or failover triggers, and real rollback feasibility.
- Smoke tests via application identity and relevant business workflows.
- Post-change observation, incident on-call, and communications.

**Never promise zero downtime** unless provider, engine, schema migration, and application are verified under matching workloads.

## 10. Caches: Scaling Amid Eviction and Data Correctness

Caches can typically scale by nodes, memory, or shards, yet topology changes can trigger eviction, rehashing, cache misses, and load spikes against source databases.

### 10.1. Signals to Measure

- Memory used/free, eviction rate, and key count.
- Workload hit/miss rates.
- Read/write latency and error rates.
- CPU/network/connection saturation.
- Hot keys or key-distribution skew.
- Warm-up recovery duration after restarts/scaling.
- Load hitting source databases when cache misses rise.

### 10.2. Capacity Changes Can Overload Data Sources

Suppose a cache node is replaced or resharded. Evicted keys cause all consumers to re-read the database simultaneously:

- App latency rises even though the cache backend looks "healthy."
- Database connection pools spike suddenly.
- Unbounded retries can cause a stampede.
- Stale values or invalidation races become visible.

Combine sizing with fallbacks, TTL jitter, backpressure, request coalescing, and concurrency caps where appropriate. These are primarily **application responsibilities**; the platform should provide guidance and metrics rather than promising to fix cache logic automatically.

### 10.3. Rules for Scaling Down Caches

If memory shrinks, eviction and source-system impacts must be accepted or controlled. If a cache is holding critical state, re-evaluate **offering fit** rather than treating it as an ordinary cache.

## 11. Queues and Event Streams: Capacity Includes Processing and Retention

A queue can back up not from broker CPU starvation, but because consumers process slowly or downstream dependencies fail.

### 11.1. Capacity Dimensions

| Dimension | Work Queue | Event Stream |
| --- | --- | --- |
| Producers | Send/publish rate | Ingest rate |
| Consumers | Worker concurrency and ack rate | Consumer groups, partition assignments |
| Backlog | Depth, oldest message age | Consumer lag, retention window |
| Storage | Message retention and DLQ | Partition logs, compaction/retention |
| Ordering | Message group/queue semantics | Partition ordering |
| Scaling | Workers, queue quota, or broker tier | Partitions, brokers, throughput |
| Risk | Retry storms, poison messages, duplicates | Rebalances, hot partitions, replay load |

### 11.2. Adding Workers Does Not Always Raise Throughput

If each worker calls a rate-limited downstream API, adding 10 workers might simply multiply 429 errors and retries. The IDP should surface capacity/lag and useful bounds, while application teams verify idempotency, batching, and backpressure.

### 11.3. Adding Partitions Can Break Ordering Assumptions

In some event streaming platforms, increasing partitions changes key mapping, consumer assignments, or relative ordering among events as producer partitioning shifts. Evaluate against the actual technology and published ordering contract. Never advertise "adding partitions never affects apps" without verification.

### 11.4. Reducing Retention Is a Data Change

Shortening message retention from seven days to one day can:

- Eliminate replay ability when a consumer is down for several days.
- Alter post-incident recovery paths.
- Reduce storage cost.
- Affect audit or data obligations.

Therefore, **changing retention** requires policy/data-owner review just like other data-management actions, not merely cost optimization.

## 12. Object Storage: Scaling Primarily via Usage, Policy, and Lifecycle

Object storage generally does not require "resizing a bucket" like adding database vCPUs. Lifecycle decisions usually involve:

- Storage classes, replication, regions, and access patterns.
- Request rates, throughput, multipart uploads, and egress.
- Retention, versioning, lifecycle tiering, and data deletion.
- Bucket policies/IAM, presigned URLs, and ownership.
- Object sizes, namespace/key distribution, retrieval costs.
- Data classification, encryption, and key management.

### 12.1. Changing Storage Class Requires Looking at Total Cost

A storage class with a lower per-GB price may carry high retrieval fees, long restore delays, or minimum storage durations. Never move frequently accessed data to an archive tier just for lower storage rates.

An offering should state conditions:

| Workload | Potentially Suitable Choice | What to Check |
| --- | --- | --- |
| Frequently accessed product images | Class optimized for frequent access | Latency, requests, egress |
| Monthly downloaded reports | Infrequent-access tier where suitable | Retrieval and restore delays |
| Temporary CI artifacts | TTL/lifecycle cleanup | No remaining consumers or data retention |
| Regulated archival documents | Suitable retention/hold | Legal holds, deletion rights, encryption |

Do not turn storage-class changes into silent data mutations when retrieval semantics change.

### 12.2. Understanding Versioning and Deletion Properly

When versioning is enabled, deleting an object may create a delete marker while old versions remain and accrue charges. Retention/legal holds may block deleting versions. Lifecycle rules must also respect data obligations.

An **Empty bucket** button requires accurate description, high permission protection, and verification. Never make it the default production cleanup.

## 13. Backup and Restore Are Independent Lifecycle Journeys

Backup is a **protection mechanism**; restore is the **process proving you can return to a usable state**. An instance with backups enabled but never drill-tested has unproven RTO or RPO.

### 13.1. Concepts

- **RPO (Recovery Point Objective):** maximum acceptable data loss measured in time relative to incident occurrence.
- **RTO (Recovery Time Objective):** target duration to restore service after interruption.
- **Snapshot:** point-in-time state capture, with consistency depending on method.
- **PITR:** ability to recover to a point in time within a supported window.
- **Replica:** copy used for availability/read scale; **does not replace backups**.
- **Restore validation:** verifying data, permissions, connectivity, and application health after recovery.

Every RPO/RTO figure must tie to offering/tier, scope, and test evidence; never infer them from provider marketing.

### 13.2. Controlled Restore Workflow

~~~mermaid
flowchart TD
    A["Restore request + incident/change ID"] --> B["Verify permissions and data policy"]
    B --> C["Select recovery point / target"]
    C --> D["Verify backup availability + overwrite risk"]
    D --> E["Approvals / maintenance window if needed"]
    E --> F["Restore into suitable target"]
    F --> G["Verify data + schema + permissions + network"]
    G --> H{"Application owner confirms?"}
    H -->|Yes| I["Update binding/cutover + audit"]
    H -->|No| J["Keep isolated, investigate, and resolve"]
~~~

Prefer restoring to a **new instance for verification** where appropriate, rather than overwriting a serving resource without evaluating rollback feasibility.

### 13.3. Never Automate Deletion Immediately After Restore

An old database may still be needed for reconciliation or rollback after cutover. The workflow must:

1. Identify remaining dependent data and consumers.
2. Preserve the old resource for an approved window.
3. Verify consistency/schema/app behavior on the new resource.
4. Obtain an explicit decision from the data owner.
5. Deprovision strictly per retention, obligations, and proper procedures.

### 13.4. Backup Characteristics by Service Type

| Service | Protection Capabilities to Clarify |
| --- | --- |
| Database | Snapshots, transaction logs, PITR if supported, restore drills |
| Cache | Data may be reproducible; persistence and recovery depend on tier |
| Queue/stream | Retention/replay, DLQ, and consumer offsets; not automatically business backups |
| Object storage | Versioning, replication, lifecycle, and backups/holds per data policy |

Do not define one generic backup checklist and claim it suffices for every kind of state.

## 14. Engine Upgrades and Migrations: Lifecycle Is More Than Resizing

A backing service can hit engine version end-of-support or provider API/protocol changes. Upgrades can break applications even when the resource itself stays healthy.

### 14.1. Version Layers to Manage

| Version | Example | Impact Scope |
| --- | --- | --- |
| Offering contract | PostgreSQL Dev v1 → v2 | Scope, API, defaults, support |
| Provider adapter / IaC module | New Terraform module or operator | Provisioning, reconciliation |
| Resource engine | PostgreSQL/Redis/broker version | Protocol, schema, drivers, extensions |
| Client/SDK | Driver or app integration | TLS, retries, auth, serialization |
| Data/schema | DB schema, message schema, object format | Compatibility and migration |
| Policy bundle | IAM, encryption, quotas, retention | Permissions, capacity, and compliance |

### 14.2. Version-Change Checklist

- Reason: security, EOL, performance, or features?
- Are source/target versions supported and tested?
- Are there breaking changes in schema, API, protocol, or SQL?
- Which workloads/consumers depend on it, and who are their owners?
- Is there a backup/restore or data export path before upgrading?
- Is the upgrade online or does it require maintenance?
- Is real rollback possible, or does it require restoring to an older version?
- Do credentials, certificates, IAM, or endpoints change?
- Are there integration tests on the real runtime and a canary/phased rollout plan?
- Are support routes, release notes, and migration deadlines published?

### 14.3. Golden Path for Migration

~~~mermaid
sequenceDiagram
    participant Owner as Application owner
    participant API as IDP lifecycle API
    participant P as Provider / IaC
    participant Test as Test + Monitor
    Owner->>API: Request upgrade target version
    API->>API: Scope, policy, dependency, preflight
    API-->>Owner: Plan + risk/downtime + approval
    Owner->>API: Approve / schedule
    API->>P: Backup / prepare / upgrade
    P-->>API: Provider state + version
    API->>Test: App binding and smoke checks
    alt Verified
      Test-->>API: PASS
      API-->>Owner: READY + version + changelog
    else Failed
      Test-->>API: FAIL + evidence
      API-->>Owner: DEGRADED / RECOVERY PLAN
    end
~~~

Do not call rollback safe if the engine already applied a data format or schema that cannot be downgraded. Describe **reversibility** separately for each change type.

## 15. Rotation and Permission Changes During Instance Lifetime

A database or bucket may live for years; credentials, service bindings, and team ownership change many times.

### 15.1. Permission Lifecycle

- Assign separate identities per workload/environment.
- Attach access profiles matching exact actions/resources.
- Rotate secrets/tokens/certificates per policy.
- Handle token refreshes and credential overlap where needed.
- Revoke individual consumers upon retirement or owner transfer.
- Re-evaluate permissions when data classification changes.
- Check drift between desired grants and actual provider ACLs.
- Maintain audits of permission changes.

### 15.2. Permission Changes Do Not Require Recreating Resources

Suppose team-analytics no longer needs to read the reporting database:

1. Verify consumer and binding ID.
2. Revoke DB grants/IAM, credential entitlements, and exclusive network access without disrupting other consumers.
3. Check still-live tokens/sessions per engine semantics.
4. Prove the consumer cannot establish new connections under old permissions once revocation takes effect.
5. Update the catalog dependency graph and audit.
6. **Do not delete the reporting database**, since other owners still own the resource.

### 15.3. Rotation Can Cause Outages Without a Plan

A DB client with a long-lived connection pool or a queue consumer lacking refresh support can lose access after credentials change.

Execute:

- Prepare new credentials and secret reference/version.
- Update app/runtime retrieval and test connections.
- Allow an overlap window where provider and security policy permit.
- Handle active sessions and controlled failovers/restarts.
- Revoke old credentials, audit, and monitor auth failures.

Never promise generic zero-downtime rotation across all providers; test against real drivers and workloads.

## 16. Detecting Unused Resources Before Reclamation

An infrequently active resource is not necessarily unneeded. A database serving monthly reports, a queue used for disaster recovery, a bucket holding regulated records, or a cache hit only during traffic spikes may all show low requests over a period.

Distinguish clearly:

| Status | Meaning | Appropriate Action |
| --- | --- | --- |
| **Active** | Clear consumers, ownership, and activity | Monitor and support per tier |
| **Idle** | Little/no activity in measurement window | Contact owner, check usage and business calendar |
| **Unused candidate** | No verifiable consumers/usage; needs review | Evaluate retention, cost, and dependencies |
| **Expired** | Reached published TTL/expiration date | Notify, extend, or start decommissioning |
| **Orphaned** | No identifiable owner, source, or lifecycle | Re-establish ownership, isolate risk, never blind-delete |
| **Decommission approved** | Sufficient owner/policy confirmation to reclaim | Transition to DECOMMISSION_PENDING |
| **Deleted** | Provider confirmed resource and access handled | Store audit and check residual billing |

### 16.1. Usage Evidence Sources

- Service catalog: owners, apps, and dependency refs.
- Resource provider: state, connection counts, requests/traffic, or throughput.
- Access logs: bindings/identities used within the measurement window.
- CI/CD and runtime: deployments currently referencing endpoints/secrets.
- Billing: whether the resource still generates charges.
- Backup/restore policy: retention obligations or DR purpose.
- Owner confirmation: batch schedules, experiments, seasonality, next usage date.
- Governance: retention, legal holds, and audit requirements.

**Seven days with no traffic is not sufficient proof for deletion.** Evaluate workload traits, observation window, telemetry completeness, and data obligations.

### 16.2. A Decommission Proposal Record

~~~yaml
apiVersion: platform.example.org/v1
kind: DecommissionCandidate
metadata:
  id: retire-candidate-042
spec:
  resourceId: db-orders-dev-01
  resourceType: postgresql
  ownerTeam: team-orders
  environment: dev
  evidence:
    lastObservedConnection: "2026-11-10"
    runningApplicationConsumers: 0
    bindingsRecorded: 0
    costStillAccruing: true
  policy:
    expirationDate: "2026-12-10"
    dataClassification: synthetic
    retentionHold: false
  review:
    requiredOwnerConfirmation: true
    status: awaiting-owner
  proposal:
    action: decommission
    preserveBackupAccordingToTier: true
~~~

This is a teaching schema. If metadata and inventory are untrustworthy, `bindingsRecorded: 0` **does not prove** the resource has no consumers.

## 17. TTL and Expiration: Conditional Automation

TTLs prevent test environments, temporary queues, or preview resources from living forever. Yet TTL is not a universal data-deletion policy.

### 17.1. When Is TTL Appropriate?

- Dev/test resources with synthetic data that are easy to recreate/restore.
- Branch or pull-request preview environments.
- Caches/queues serving a short-term test campaign.
- Sandbox databases with clear owners and durations.
- Training environments with quotas/cost limits.

### 17.2. TTL Must Be Published in the Contract

| Field | Meaning |
| --- | --- |
| CreatedAt | Resource creation timestamp |
| ExpiresAt | Policy-driven package expiration timestamp |
| LastOwnerReview | Last time the owner confirmed continued need |
| ExtensionPolicy | Who may extend, maximum duration limits |
| NotificationSchedule | Reminder milestones before expiration |
| GracePeriod | Conditional wait window before deletion, if any |
| DataRetention | How long data/backups must be kept separately |
| DeleteProtection | Conditions disallowing automatic deletion |
| CleanupOwner | Who resolves if the controller cannot delete |

A dev package might define a default 14-day TTL; that is an **example**, not a universal rule. Exact settings require approval based on need, cost, and data policy.

### 17.3. Extensions Must Not Become a Quota Bypass

If a team continually extends hundreds of test databases, TTL loses meaning. Cap total lifetime, require rationale, track budgets, and trigger reviews above thresholds. Yet also avoid deleting resources supporting active testing without proper warning and support.

### 17.4. Retention Differs from TTL

- **Instance TTL:** when an instance is expected to stop being provisioned for active use.
- **Data retention:** obligation to keep data or records by data class.
- **Backup retention:** how long backup copies exist.
- **Legal hold:** requirement to preserve data regardless of normal deletion schedules.
- **Log/audit retention:** duration operational evidence must be kept.

Deleting an instance can leave behind snapshots, backups, object versions, or logs per retention. Never report "all data deleted" merely after verifying the instance disappeared.

## 18. Delete and Decommission Is a Data-Protection Workflow

A **delete request** is not permission to wipe every component immediately. For stateful resources, verify owners, consumers, data, retention, and operational impact.

### 18.1. Mandatory Preflight Before Decommission

1. **Permissions:** does the actor have authority to delete an instance for that owner/environment?
2. **Purpose:** is the resource temporary dev/test or production/critical?
3. **Consumers:** do apps, workers, batch jobs, external clients, or DR dependencies still use it?
4. **Data:** classification, retention, backups, legal holds, and export needs?
5. **Operations:** are restores, migrations, backups, or other changes currently running?
6. **Security:** which IAM roles, secrets, keys, and network rules must be revoked?
7. **Cost:** which charges continue accruing after instance deletion?
8. **Approval:** does risk level require dual confirmation, change windows, or on-call?
9. **Rollback:** if deleted by mistake, what recovery points exist and what is the expected recovery time?
10. **Evidence:** post-deletion, who verifies and where are audits stored?

### 18.2. Decommission Pipeline

~~~mermaid
flowchart TD
    A["Request decommission"] --> B["Authz + ownership + scope"]
    B --> C["Inventory bindings, consumers, data, and backups"]
    C --> D{"Retention / hold / active dependency?"}
    D -->|Yes| E["BLOCKED + explanation + owner action"]
    D -->|No| F["Approval + notice + grace window if required"]
    F --> G["Quiesce consumers / drain workloads"]
    G --> H["Backup/export preservation per tier"]
    H --> I["Revoke bindings + secret entitlement"]
    I --> J["Delete provider resource idempotently"]
    J --> K["Verify absence or expected terminal state"]
    K --> L["Cleanup catalog/network/alerts"]
    L --> M["Audit + residual billing review"]
    M --> N["DELETED confirmed"]
~~~

For certain workloads, the order of revocation/preservation vs. deletion varies to preserve data consistency or reduce outages. This is a reference architecture, not a substitute for resource-specific runbooks.

### 18.3. Distinguishing Three Deletion States

- **Delete requested:** user requested deletion; resource may still be running.
- **Provider deleted:** backend verified the resource was removed per provider semantics.
- **Decommission completed:** bindings, owner metadata, network access, secret entitlements, backup/retention, and billing aftermath are all resolved or explicitly tracked as residual.

Never return a final DELETED status for a resource still held by the provider under retention or carrying unmanaged snapshots.

## 19. Reclaiming by Resource Type: No One-Size-Fits-All Command

### 19.1. Databases

Before deleting:

- Identify data owners, consumers, and active connections.
- Check backups, PITR/retention, replication, replicas, and exports.
- Ensure no migration or restore is in progress.
- Announce maintenance/cutover if production.
- Revoke credentials, DB roles, and application bindings cleanly.
- Verify deletion, backup retention, and remaining charges.

Never auto-delete a production DB just because the app deployment was removed from Kubernetes; batch jobs, analytics consumers, or data-retention obligations may remain.

### 19.2. Caches

Data may be easier to rebuild, yet still verify:

- Does the cache hold sessions, locks, cursors, or state?
- Once deleted, can the source database handle cache misses?
- Do consumers have sound fallback/reconnection?
- Should a replacement cache be drained/warmed up?
- Are shared tenants using the same instance?

Saying "cache is unimportant so delete immediately" can cause severe outages or stampedes.

### 19.3. Queues and Event Streams

Before deleting a queue/topic:

- Check producers and consumers still publishing/consuming.
- Measure depth/lag, remaining messages, DLQ, retention, and replay needs.
- Decide whether to drain, reroute, or preserve messages.
- Update producer/consumer bindings and routing.
- Record proof of data handling per contract.
- Delete the resource per permissions and policy once complete.

Deleting a queue while unprocessed messages remain can drop tasks even when the broker reports success.

### 19.4. Object Storage

Before deleting a bucket:

- Inventory objects/old versions, delete markers, and retention/legal holds.
- Check replication, lifecycle, access logs, and encryption/key dependencies.
- Verify consumers and still-valid presigned URLs.
- Revoke IAM/policies within scope without affecting other buckets.
- Execute version/object deletion per policy, not merely deleting an empty container.
- Reconcile residual storage/request/replication costs.

A bucket may fail to delete while objects or versions are held under retention. In that case, the right status is **DELETE_BLOCKED**, not "successfully deleted."

## 20. Partial Failures and Reconciliation After Deletion

Not every deletion is atomic. Examples:

- IAM role revoked while database still exists.
- Provider deletes instance successfully while workflow misses the response.
- Queue deleted while catalog still displays READY.
- Bucket blocked by retention hold and cannot be deleted.
- Backups remain and keep accruing charges.
- Alerts fire to old owners because metadata was not updated.

### 20.1. Designing Safe Deletion Retries

If the provider stops responding:

1. Check operation status and desired deletion state.
2. Query the provider API to see if the instance still exists.
3. If already gone, continue metadata cleanup and auditing.
4. If still present, inspect status/holds and permissions.
5. Retry using the appropriate operation/idempotency key if safe.
6. If unresolvable automatically, escalate with resource inventory and completed steps.
7. Never recreate the resource because a delete returned an unknown response.

### 20.2. Never Delete Metadata Too Early

If the IDP hard-deletes the resource record right upon receiving DELETE, it loses:

- Idempotency mappings and operation history.
- Owner/cost center for billing reconciliation.
- Resource IDs needed to clean up secrets, networking, and backups.
- Audit trail proving the deletion decision.
- Dependency graph to assess impact.
- Ability to detect lingering orphan resources.

Instead of purging records immediately, transition to **tombstone/retired metadata** with appropriate retention and access controls. Never store secret values in tombstones.

### 20.3. Distinguishing Orphans from Drift

- **Orphan resource:** real resource still exists without a managed owner or desired state.
- **Stale catalog record:** catalog shows resource exists while backend deleted it.
- **Drift:** actual configuration differs from desired configuration.
- **Dangling binding:** binding points to a missing resource or consumer.
- **Residual backup:** backup persisting post-instance-deletion per policy.
- **Residual cost:** lingering bills or retention fees.

Each condition requires its own remediation. "Run global cleanup" is not a safe answer.

## 21. Observability and SLOs for Lifecycle Operations

Lifecycle operations happen less frequently than everyday read/write API calls, yet carry high impact. Measure **change quality**, **data safety**, and **experience**.

### 21.1. Suggested SLIs by Operation Type

| Operation | Suggested SLI | What to Avoid |
| --- | --- | --- |
| Create | Rate of eligible requests reaching READY | Treating HTTP 202 as success |
| Bind | Rate of consumers connecting with proper permissions | Checking only provider available |
| Resize | Rate of verified target states within window | Relying only on API accepted |
| Upgrade | Rate of version changes passing health/compatibility checks | Treating engine version bump as whole-system success |
| Backup | Backup success, age, and policy coverage | Assuming backups equal restores |
| Restore | Restore validation success, elapsed recovery | Counting only provider restore done |
| Rotate | Rate of consumers on new credentials, old revoked | Ignoring lingering active tokens/sessions |
| Delete | Rate of completed decommissions without policy remnants | Counting closed tickets only |
| TTL cleanup | Overdue resources still alive, cost, and overdue age | Ignoring data retention/holds |
| Reconcile | Drift detection and time-to-reconcile | Auto-fixing data-risky drift |

### 21.2. Scoped SLOs

Hypothetical example:

> "Within a 28-day window, at least 95% of authorized standard dev/test database Resize requests within quota reach verified target size within 45 minutes, with pre-defined exclusions and handling for provider maintenance."

This target is **illustrative of writing style**, not an SLO applicable to every IDP. Distinguish:

- Initial support response time.
- Operation completion time.
- Duration resource is unavailable or degraded.
- Incident data-recovery duration.
- Data-service RPO/RTO where applicable.

A database resize might finish in 20 minutes yet drop connections for 10 minutes. Report both operation completion and application impact.

### 21.3. Segmentation Is Essential

- Resource kind: database/cache/queue/object storage.
- Environment: dev/test/staging/production.
- Tier and data class.
- Size and region.
- Offering/engine/provider version.
- New teams vs. experienced teams.
- Online operations vs. maintenance/approval-gated ones.
- Manual support vs. full self-service completion.

Do not use a single "all lifecycle operations" average to mask slow production deletes or frequently failing cache resizes.

## 22. Lifecycle Cost and TCO

Easily created resources can live longer than needed or spawn duplicates on retries. Costs do not stop when the provider reports Create succeeded.

### 22.1. Cost Categories

| Component | Scenario |
| --- | --- |
| Resource compute | DB/cache/broker instances, replicas, workers |
| Storage/data | Primary storage, snapshots, retained backups, old bucket versions |
| Network/egress | Cross-zone/region replication, client downloads |
| Operations | On-call, incidents, restore drills, maintenance |
| Support | Resize/quota tickets, permission troubleshooting |
| Automation | Workflow engine, IaC runners, audit logs, telemetry |
| Migration | Parallel instances, data transfer, compatibility tests |
| Decommission | Cleanup, exports, retention handling, verification |
| Unused resources | Idle dev DBs, consumerless queues, stale caches |
| Cost allocation | Missing owners/tags hindering chargeback and optimization |

### 22.2. Illustrative TTL Calculation

Assume 20 test databases cost an average of **18 currency units/30 days** when running the full period, billed linearly with time; each instance is actually needed for 12 days.

Without cleanup:

\[
20 \times 18 = 360\ \text{currency units}
\]

With cleanup after day 12:

\[
20 \times 18 \times \frac{12}{30} = 144\ \text{currency units}
\]

The theoretical difference is **216 currency units** in this simplified model.

In reality, account for leftover storage, retained backups, networking, minimum billing, licenses, spot/reservations, rate changes, and whether instances were actually deleted on schedule. Never publish this as **realized savings** until reconciled against actual billing and residual charges.

### 22.3. Converting Manual Effort Accurately

Suppose a manual resize previously took 30 minutes of platform engineer effort and 10 minutes of developer effort; with self-service it takes 5 minutes of developer work and 8 minutes of amortized platform operations effort:

- Before: 40 minutes of effort per journey.
- After: 13 minutes of equivalent effort when amortized.
- Hypothetical difference: 27 minutes/journey.

Across 100 comparable journeys, that represents 45 hours of capacity released. **Do not count ticket wait time** as labor hours; lead time and hands-on effort are distinct metrics.

### 22.4. Do Not Optimize Costs by Breaking Data

A proposal to auto-delete every bucket unread for 60 days might lower bills while destroying retention or DR. Cost should be one decision dimension alongside data safety, reliability, and user needs.

## 23. Roles and Risk-Based Approvals

A developer allowed to scale a dev cache from small to medium may lack permission to shorten production backup retention or delete a database holding customer data.

### 23.1. Responsibility Matrix

| Action | Application Owner | Platform Team | DBA/SRE/Data Owner | Provider |
| --- | --- | --- | --- | --- |
| Create dev resource | Selects package and owner, confirms purpose | Eligibility, workflow, policy, binding | Reviews when needed | Provisions |
| Resize within quota | States need and validates app | Checks policy, API, reconciles | Advises on risk/performance | Resizes backend |
| Engine upgrade | Tests app, schema, drivers | Contract, workflow, status | Change plan/DB expertise | Engine operations |
| Credential rotation | Client refresh/reconnect | Bindings, secrets/policies | Incident/DB ACL support | Credential backend |
| Restore | Decides recovery point, verifies business data | Requests, audits, workflow | Executes restore per tier | Backup/restore operations |
| Delete production | Confirms data/dependencies | Guardrails, approvals, revoke, reconcile | Data retention/hold, recovery sign-off | Resource deletion |
| Dev TTL cleanup | Confirms still needed/extends | Notifies, checks, workflow | Reviews if data class requires | Cleanup |
| Cost review | Sizing, explains demand | Usage/chargeback, quotas | Capacity/reliability review | Billing facts |

Depending on company structure, DBAs or managed providers may own larger slices. Users need a **clear support contact**, even if work routes across internal teams behind the scenes.

### 23.2. Risk-Based Change Classification

| Level | Example | Controls |
| --- | --- | --- |
| **Low** | Scale dev cache up one preset within quota | Self-service + audit, health checks |
| **Medium** | Resize dev database requiring restart | Impact notice, scoped approval, backup check |
| **High** | Production engine major upgrade | Change plan, owner/DBA/SRE review, recovery path |
| **Very high** | Delete production database or shorten data retention | Authority, independent confirmation, policy/retention, and audit |

Actual risk depends on data class, workload, tier, and recoverability; this is only an illustrative classification.

## 24. Policies and Guardrails Across Every State Transition

Critical controls must be enforced at the API/workflow and provider layers, not by hiding portal buttons.

| Guardrail | At Creation | At Resize/Update | At Deletion |
| --- | --- | --- | --- |
| Authentication/authorization | Who creates, for which team | Who may modify the resource | Who may delete data |
| Ownership | Owner required | Owner still valid, team transfers | Owner/data steward confirms |
| Environment/data class | Offering matches scope | No policy-violating risk expansion | Retention/hold protection |
| IAM/network | Least privilege, private | No widening paths during config changes | Revoke bindings/secrets |
| Quota/budget | Within limits | Delta cost and target quota | Check retained costs |
| Backup/restore | Right tier, policy applied | Pre-change recovery point if needed | Preservation per policy |
| Audit | Actor, request, policy decision | Before/after diff, approvals | Who deleted, which resource, evidence |
| Reliability | READY verification | Health/rollback/maintenance | Drain/dependency safety |
| Version | Offering/module/engine | Target and compatibility | Retired versions and cleanup refs |

### 24.1. Distinguishing Three Denial Types

- **Policy denial:** request violates a mandatory rule; e.g., deleting data under legal hold.
- **Quota/resource limit:** insufficient budget or exceeding quota; may have a quota-increase path.
- **Out-of-scope:** IDP does not yet support the action or resource type, without necessarily violating org-wide policy.

Users need distinct remediation for each type. Do not return a generic 403 for every case.

### 24.2. Runtime Permissions Differ from Lifecycle Permissions

An app allowed to SELECT/INSERT into a DB is not automatically allowed to resize/delete the database. Nor should the IDP provisioner share application credentials. Change workflows need dedicated permissions and auditing, especially in production.

## 25. Documentation, Notifications, and User Experience

A solid lifecycle API without impact notifications can still cause incidents if developers do not know a resource will restart, permissions will change, or data is about to be deleted.

### 25.1. What Each Action Must Communicate

- **Before running:** preconditions, target, cost, permissions, data impact, downtime, approvals.
- **While running:** operation ID, current step, resource status, ETA only when evidenced.
- **On success:** actual outcome, verification checks, version/size, dashboards, and runbooks.
- **On failure:** failed step, whether the resource is still serving, retryability, support route.
- **On rollback:** what state is restored, and which changes cannot be undone.
- **On deletion:** what data was removed, retained backups, uncleaned billing/metadata parts.

### 25.2. Sample Capacity-Increase Notice

> "Your request to resize PostgreSQL orders-dev from small to medium has been accepted. The resource is updating; applications may experience reconnects per offering limits. Only once provider state and connectivity checks pass will the request transition to COMPLETED. Track via the operation ID and linked dashboard."

Never write "zero downtime" without commitment and proof.

### 25.3. Sample Pre-Deletion Notice

> "Database orders-test-02 has reached its dev-environment expiration date. We observed no active consumers during the measurement window, though this does not replace owner confirmation. Please extend if still needed or confirm decommissioning. Data and backups will follow published policy; the request is blocked if retention/holds or unresolved dependencies exist."

This wording gives users clear next steps without assuming telemetry is infallible.

## 26. Case Study: Database Lifecycle of an Ordering Service

**Hypothetical context:** Sao Mai Company has 16 application teams. The IDP offers PostgreSQL Dev Standard, Cache Dev, Work Queue Dev, and Private Bucket. Team **team-orders** creates order-api from a template with IAM and service bindings.

### 26.1. Creation

- Developer logs in via SSO, selects dev/test PostgreSQL offering.
- Form picks size small, synthetic data class, 14-day TTL.
- IDP verifies team ownership, quota, environment, and policy.
- API returns an operation ID upon accepting the request.
- IaC/provider creates the instance; identity binding, networking, and TLS are verified.
- Catalog stores resource ID, owner, expiry, dashboard, and policy/version.
- READY is declared once the app identity can connect.

**Metrics:** request-to-READY time and completion rate without platform engineers manually intervening.

### 26.2. Scaling Capacity

A week later, database storage fills up from large loaded test datasets. The developer selects medium.

The IDP must verify:

1. Is storage growth the true cause, or test data lacking TTL?
2. Can the provider resize online or does it require a restart?
3. Is the change within quota/budget?
4. Are necessary backups/restore points present?
5. Does the app need to verify reconnect/connection pools?
6. Post-resize, are storage and latency/health checked?

If cleaning expired test data solves it, resizing might be unnecessary. If resizing is chosen, record before/after and owner decision.

### 26.3. Version Event

The engine version approaches end of support. The platform team announces the required upgrade, supplying a migration checklist, backup links, and a test environment. The application owner tests drivers and schema migrations.

The IDP tracks the upgrade operation separately, distinguishing engine version from offering version. If the engine upgrades successfully yet app tests fail, report **DEGRADED/RECOVERY REQUIRED**—never report READY just because the provider returned success.

### 26.4. Decommissioning

The application is replaced by another service, yet a monthly reporting job remains. Inventory shows zero HTTP traffic for two weeks.

Deleting immediately would break the reporting job and risk data loss. The team must:

- Check dependencies from the reporting job and its owner.
- Consult the data owner on retention/backup/export.
- Migrate or retire the reporting job per plan.
- Confirm zero remaining consumers.
- Revoke bindings and credentials in a controlled way.
- Decommission the database after approval; verify residual backups/costs.
- Keep an appropriate audit tombstone.

**Lesson:** Short-term lack of traffic is insufficient proof that a resource can be deleted.

### 26.5. A Post-Pilot Decision

Suppose over one quarter the IDP processes 50 dev/test lifecycle requests (Create/Resize/Rotate/Delete):

- 40 complete end-to-end without manual intervention.
- 5 policy/permission errors lack clear remediation.
- 3 retry errors hit provider timeouts.
- 2 Delete requests are rightly blocked due to remaining dependencies.
- 6 expired instances have incomplete cleanup.

The self-service completion rate in this eligible sample is:

\[
40/50 = 80\%
\]

However, **the two Delete requests rightly blocked for data safety are not necessarily system failures**. Analyze un-self-servable requests separately from valid policy-decision outcomes; never inflate Delete success by removing dependency checks.

Sensible decision: fix permission error messaging, idempotency, notifications, and expired-instance handling before expanding to production deletion.

## 27. Measuring Journey Value Instead of Just Counting Operations

Rising Create or Resize counts do not prove IDP value. A strong self-service product measures completed user jobs and resource operational quality.

### 27.1. Quantities to Distinguish

| Concept | Definition |
| --- | --- |
| Demand | Independent demand after deduplicating retries |
| Eligible | Within offering/action scope with valid preconditions |
| Adopted | User picks IDP workflow instead of tickets/alternatives |
| Accepted | API accepted operation, not yet complete |
| Completed | Transition met acceptance criteria for the action |
| Self-served | Completed without platform intervening on user's behalf |
| Protected block | Request rightly blocked due to policy/retention/dependency |
| Abandoned/Failed | Unfinished within window or ended in error |
| Residual | Resources/backups/access/costs remaining after task closure |

### 27.2. Sample Calculation

In one period, there are 180 backing-service lifecycle needs, deduplicated of retries:

- 135 fall within IDP scope.
- 108 of 135 choose self-service.
- 90 of 108 reach the action's verified final outcome without manual intervention.

Then:

\[
Coverage = 135/180 = 75\%
\]

\[
Adoption = 108/135 = 80\%
\]

\[
Completion_{\text{started}} = 90/108 \approx 83.3\%
\]

\[
SelfService_{\text{scope}} = 90/135 \approx 66.7\%
\]

\[
SelfService_{\text{overall}} = 90/180 = 50\%
\]

Reports should split by operation, resource type, and tier. Never compare simple dev Creates directly against production Deletes requiring mandatory multi-party approvals without context.

### 27.3. Guardrails Are Not Secondary Metrics

| Outcome | Accompanying Guardrail |
| --- | --- |
| Higher Create completion | No over-privileged grants, resources have owners |
| Faster Resize time | No outage/incident spikes above threshold |
| Faster Restore speed | Valid post-restore data, RPO/RTO met if committed |
| Faster Delete | No deletion violating retention/holds |
| Lower unused cost | No deletion of DR or periodic-workload resources |
| Higher Upgrade throughput | No spikes in client/schema errors or rollback failures |
| Fewer support tickets | No shifting manual burden silently onto app teams |

## 28. Common Anti-Patterns

| Anti-Pattern | Consequence | Fix |
| --- | --- | --- |
| IDP supports only Create | All later changes fall back to tickets | Productize resize/rotate/restore/delete within scope |
| Counting HTTP 202 as READY | Resources/bindings may still fail | Verified terminal conditions |
| Omitting operation IDs/idempotency | Retries create duplicates or break audits | Durable state, request mapping |
| Assuming timeout means provider did nothing | Duplicate creation/resizing | Query actual state and reconcile |
| Uncontrolled concurrent Resizes | Overwritten target sizes, unexpected bills | Resource versioning/locking with recovery |
| Resizing based solely on CPU | Wrong bottleneck and waste | Analyze workload, IOPS/connections/lag |
| Promising online scaling for every DB engine | Production outages | Preflight downtime/failover and testing |
| Shrinking DB storage directly when unsupported | Errors or data loss | Migration plan with data validation |
| Adding queue workers indefinitely on lag | Retry storms and downstream overload | Backpressure, idempotency, rate limits |
| Treating cache as durable data storage | Data loss on eviction | State semantics and fallback |
| Enabling object versioning without cleaning old versions | Silent TCO inflation | Lifecycle/retention and billing |
| Enabling backups without restore drills | Unknown recoverability | Restore drills, RPO/RTO evidence |
| Upgrading engine without checking drivers/schemas | Apps fail despite healthy provider | Compatibility/canary/smoke tests |
| Deleting resource after a few days of zero HTTP traffic | Loss of data/periodic jobs | Owner, dependency, retention reviews |
| Auto-expiring production via TTL | Data policy violations | Tier-specific deletion protection |
| Purging metadata right upon DELETE | Lost audit trail and orphan cleanup | Tombstones with retention |
| Treating provider-deleted as zero remaining cost | Backups/logs/versions/egress remain | Residual inventory + FinOps reviews |
| Revoking binding by deleting the database | Breaks other consumers | Separate bindings and instances |
| Ignoring out-of-band IaC drift | Broken state, risky reconciliation | Actual-vs-desired, audits |
| Looking only at overall lifecycle average success | Hides high-risk data failures | Segment by action/tier/data class |
| Dropping policies to raise completion | Data loss/risk | Independent outcome and guardrail tracking |

## 29. Exercise: Designing Lifecycles for Four Resources

**Hypothetical context:** An IDP already has managed PostgreSQL, cache, queues, and object storage. It has a service catalog, IAM, IaC, secret manager, monitoring, and self-service APIs. The platform team is preparing to add **Resize**, **Rotate**, **Restore**, and **Delete**.

In one month, there are 200 independent lifecycle needs (after deduplicating retries):

- 150 fall within supported offering and action scope.
- 120 of 150 are submitted via the IDP.
- 96 of 120 complete to true terminal conditions without platform intervention.
- 24 do not complete: 8 permissions/quotas, 7 provider timeouts, 5 bindings/credentials, and 4 delete preflights rightly blocked due to dependencies or retention.
- 10 dev databases are past TTL, 6 queues have no recent consumers, and 3 buckets retain old versions accruing charges.
- One production PostgreSQL needs more storage yet currently only supports growing, not direct shrinking; one queue has high consumer lag due to downstream API throttling.

### 29.1. Requirements

1. Draw a state machine covering Create, Update, Recover, and Delete; separate operation status from resource health.
2. Describe preconditions and verified completion for a database Resize.
3. Explain why adding queue workers may not fix consumer lag in this scenario.
4. Draft the API request/response for Resize with idempotency key and resource version.
5. Write how to handle a provider timeout after the resize already succeeded while the IDP missed the response.
6. Distinguish revoking an app's **binding** from deleting a **database** with multiple consumers.
7. Define TTL, retention, backup retention, and legal hold for a dev database and a production bucket.
8. Create a decommission checklist for a queue with DLQ messages and a versioned bucket.
9. Propose how to identify idle/unused resources without accidentally deleting a month-end batch job.
10. Calculate coverage, in-scope adoption, self-service completion among IDP starts, in-scope completion, and overall self-service.
11. Analyze the four rightly blocked Delete preflights: should they count as technical errors?
12. Set five outcome metrics and five lifecycle guardrails.
13. Design alerts, support routes, and decision logs for `DELETE_BLOCKED`.
14. List additional conditions required before allowing self-service deletion of production resources.

### 29.2. Calculation Hints

\[
Coverage=150/200=75\%
\]

\[
Adoption_{\text{scope}}=120/150=80\%
\]

\[
Completion_{\text{IDP starts}}=96/120=80\%
\]

\[
SelfService_{\text{scope}}=96/150=64\%
\]

\[
SelfService_{\text{overall}}=96/200=48\%
\]

Note: **four rightly blocked Delete preflights** are valid safety decisions. When evaluating correctness, maintain a dedicated metric for **policy decision correctness** rather than lumping every rejection into technical failures. The calculation above uses 96 to measure *completed operations* for requests; report denied/blocked outcomes separately.

### 29.3. Solution Hints

- Database resize: preflight capacity/quotas, downtime, backups, target size, runtime health, and connection tests; provider accepted is not READY.
- Queue lag: inspect consumer processing and downstream throttling before adding partitions/workers.
- Delete database: verify bindings, owners, active jobs, and data retention; a retired binding does not mandate deleting the instance.
- TTL: apply primarily to temporary resources with owner notifications, extensions, and data safeguards.
- Bucket versioning: inspect noncurrent versions, delete markers, retention, legal holds, and residual costs.
- Provider timeout: reconcile using resource ID/operation ID; never blindly resend or create duplicates.
- Production delete: appropriate rights/approvals, dependency graph, data classification, backup/restore paths, change windows, and audits.

## 30. Shared-Services Lifecycle Operations Checklist

| Question | Minimum Evidence |
| --- | --- |
| Does the offering list supported lifecycle actions? | Create, scale, rotate, restore, delete with scope |
| Are owners and data accountability clear? | Team/app/catalog and data steward when needed |
| Are resource ID, operation ID, desired/actual state tracked? | Durable state, provider references |
| Do APIs support idempotency and concurrency control? | Retries avoid duplicates; version conflicts clear |
| Does READY mean usable? | Provider + app binding verified |
| Does the state machine handle partial failure? | FAILED/DEGRADED/RECONCILING/DELETE_BLOCKED |
| Are resize limits and costs enforced? | Target size, quotas, budgets, and capacity |
| Are downtime/consistency evaluated? | Preflights and change windows where needed |
| Is recovery supported when upgrades fail? | Backup/restore/migration plans |
| Can credentials be rotated? | Secret lifecycle, app reconnect, revocation |
| Is access reviewed after owner transfers? | Reauthorization and drift reviews |
| Are TTL and extension policies defined? | ExpiresAt, owner notifications, grace logic |
| Is TTL separated from data retention? | Backup/hold policies never overridden |
| Are consumers checked before Delete? | Catalog bindings + runtime/inventory |
| Are queues/DLQs drained or handled? | Message policies and owner sign-off |
| Are old bucket versions handled? | Lifecycle, retention, actual deletion |
| Is restore tested before deleting critical data? | Restore evidence, tiered RPO/RTO |
| Is accidental production deletion prevented? | Approvals, data classes, and protection controls |
| Is state reconciled with providers? | Verified actual state and drift detection |
| Are secrets, networking, and IAM protected? | Scoped identities, audits, cleanup |
| Is residual billing handled? | Backup/storage/egress and residual-cost reviews |
| Are there runbooks for stuck operations? | Timeouts, retries, escalations |
| Are SLIs/SLOs segmented by operation/tier? | Clear denominators, windows, and owners |
| Are rightly blocked operations analyzed separately? | Policy correctness distinct from technical failures |
| Are before/after notices sent for changes? | Targets, risks, status, docs, and support |
| Is there a versioning/deprecation plan? | Offering/module/engine and consumer migrations |
| Are end-to-end pilot results collected? | Real developers complete jobs, not just providers |
| Is there a decision log? | Scale/iterate/stop decisions, guardrails |
| Is recovery from deletion failures handled? | Tombstones, provider inventory, safe retries |
| Are truly unused resources verified? | Owners, dependencies, data retention, and usage |

## 31. Key Takeaways

- **Backing-service lifecycles begin at demand and do not end at Create.** An IDP adds value when users are supported from provisioning, binding, changing, and recovering through decommissioning.
- Separate **instance lifecycle**, **binding lifecycle**, **operation status**, **resource health**, and **data safety**; each layer has distinct states and accountabilities.
- **API 202 Accepted does not mean the operation is complete.** Use operation IDs, durable state, idempotency, resource versioning, and verified completion.
- **Resizing carries data and operational risk:** not every provider scales down or online; databases, caches, queues, and object storage follow different capacity mechanics.
- Backups must pair with **restore validation**, tiered RPO/RTO definitions, and test evidence; replicas do not automatically replace backups.
- Upgrades, migrations, secret rotation, and owner transfers require compatibility, authorization, notices, partial-failure handling, and reconciliation.
- **TTL differs from data retention and legal holds.** Never delete production or stateful resources based solely on low traffic.
- **Decommissioning** must verify consumers, owners, data, backups, IAM/networking, provider deletion, catalog state, and residual costs; deleting an instance does not remove all backups/objects/logs.
- Provider timeouts or drift require reading actual state before retrying; never blindly recreate resources or delete to "clean up" errors.
- Measure **coverage, adoption, completion, change lead time, reliability, cost, and guardrails**; a request rightly blocked by retention is a valid protective outcome, not always an error.
- A mature golden path takes **day-2** responsibility: monitoring, version upgrades, capacity adjustments, recovery, support, and safe retirement within published scope.

**Self-check question:** A dev database has had no connections for 21 days and reached its TTL, yet still has retained backups and a month-end batch job. How would you evaluate decommissioning criteria, design operation states, and communicate with the owner to cut costs without losing data or breaking the application?
