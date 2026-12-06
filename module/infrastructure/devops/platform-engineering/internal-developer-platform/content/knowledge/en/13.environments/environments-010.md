# Reclaiming Environments Without Accidentally Deleting Shared Resources or Data

A team closes a pull request and asks the IDP to delete its preview environment. A controller sees the namespace expired, deletes the workload, and proceeds to delete databases, queues, buckets, and permissions sharing the prefix `orders-pr-217`. However, that database is still used by another test job; the queue is a shared broker; the bucket holds reports needed for an audit; and a new workload was just recreated under the same environment name. A seemingly simple cleanup operation can cause data loss, service outages, and corrupted operational evidence.

**Environment decommissioning** is the process of ending an environment and handling each related resource, binding, identity, dataset, and piece of evidence according to ownership and lifecycle policies. It is a vital capability of an Internal Developer Platform (IDP): developers self-create services, provision resources, and deploy via golden paths, yet also need a self-service path to terminate environments safely, verifiably, and traceably.

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, the IDP is designed as an **internal product** uniting the service catalog, software templates, self-service APIs, policy guardrails, platform operations, and developer experience measurement. This lesson focuses on the question: **how do you reclaim exactly what belongs to a terminating environment while preserving shared resources, retained data, and other environments?**

Core principle:

> **Deleting an environment does not mean deleting every resource with a similar name. Every operation must rely on resource identity, ownership, consumer graphs, deletion authority, data policies, and observed state evidence.**

## 1. Why Can Cleanup Cause Severe Incidents?

An environment can span dozens of resources across multiple control planes:

- Namespaces, workloads, service accounts, persistent volumes, and ingress.
- Managed databases, schemas, users, snapshots, and backups.
- Queues, topics, consumer groups, brokers, DLQs, and message retention.
- Buckets, object versions, CDNs, DNS, load balancers, and IP addresses.
- IAM roles, policies, service principals, workload identities, and grants.
- Secrets, certificates, encryption keys, and KMS grants.
- Logs, traces, test reports, artifacts, and incident evidence.

Not all share the same owner, lifecycle, or deletion rights. A database may be a shared instance with per-service schemas. A queue broker may serve multiple teams while individual topics belong to one environment. A snapshot may hold sensitive data requiring retention even after a preview ends.

Faulty cleanup can cause:

1. **Data loss:** wiping databases, object versions, queue backlogs, or snapshots still needed.
2. **Service outages:** deleting shared DNS, network routes, brokers, or identities used by other consumers.
3. **Security exposure:** deleting workloads while leaving public endpoints, IAM grants, or secrets active.
4. **Cost leakage:** deleting namespaces while leaving disks, IPs, databases, and load balancers running.
5. **Audit gaps:** deleting logs or release evidence needed for incident/legal review.
6. **Race conditions:** stale cleanup workers deleting resources of a newer incarnation.
7. **Ownership disputes:** one team requesting deletion of resources owned by another team/provider.

Therefore, **cleanup correctness** must be treated as a product and operational requirement, not a post-deploy side script.

## 2. Distinguishing Environment, Incarnation, Resource, and Binding

To delete accurately, identify the exact objects.

| Entity | Meaning | Example |
| --- | --- | --- |
| **Service** | Logical component and business owner. | `orders-api` |
| **Environment** | Logical context for a purpose. | `orders-pr-217` |
| **Incarnation** | Specific provisioning run of an environment. | `orders-pr-217/run-04` |
| **Execution target** | Cluster/account/namespace where workloads run. | `cluster-test-a` / `namespace-217` |
| **Resource** | Provider-managed asset. | `db-instance-628` |
| **Binding** | Relationship between consumer and resource. | `orders-api` preview uses topic `orders-test-217` |
| **Consumer** | Workload/service/job currently using the resource. | `orders-worker-test` |
| **Owner** | Accountable team/individual per policy. | `team-checkout` |
| **Retention record** | Decision preserving data/evidence. | Snapshot retained until review date |

**Environment ID is not resource ID.** Environment names can be reused, resources can be renamed or moved across providers, and multiple environments can share one resource. Each incarnation needs a distinct ID; each resource must be identified by authoritative provider/account/region/tenant and resource ID.

### Identity example

~~~yaml
# Illustrative schema, not an existing standard API/CRD.
environment:
  environmentId: orders-pr-217
  incarnationId: run-04
  generation: 12
  serviceId: orders-api
  ownerTeamId: team-checkout
resources:
  - provider: cloud-db
    account: sandbox-account-a
    region: region-a
    resourceId: db-628
    ownership: dedicated
    bindingId: bind-orders-preview-db
  - provider: messaging
    account: shared-platform
    region: region-a
    resourceId: broker-01
    ownership: shared
    bindingId: bind-orders-preview-topic
~~~

Provider names, IDs, and schema are hypothetical. What matters is **separating `resourceId` and `bindingId`**, allowing one consumer to detach without deleting the shared resource.

## 3. Classifying Resources Before Decommissioning

Cleanup decisions require knowing each resource's category.

| Category | Characteristics | Typical action |
| --- | --- | --- |
| **Dedicated** | Provisioned exclusively for one incarnation with clear deletion authority. | Deletable after checking data/retention. |
| **Shared** | Has multiple consumers or is platform-managed jointly. | Remove environment's binding/consumer; keep resource. |
| **Externally managed** | Owned or managed by another team/provider. | Request owner execution or approval. |
| **Retained** | Kept per retention, incident, legal, or business policy. | Preserve within approved scope and timeframe. |
| **Ephemeral** | Re-creatable, holds no state requiring preservation. | Delete per TTL and policy. |
| **Stateful** | Holds data, backlog, or operational state. | Quiesce, backup/retention review, and verify before deletion. |
| **Unknown/unmanaged** | Unknown owner, consumer, or provisioning source. | Investigate; never auto-delete. |

A resource can be both shared and stateful, or dedicated yet retained. Therefore, use **multiple independent attributes** instead of a single enum trying to describe every trait.

### Do not classify by name

A name like `orders-pr-217-db` does not prove a database belongs exclusively to the preview. It could be an alias to a shared cluster or a recycled name. Check provider resource IDs, ownership bindings, IaC state, consumer graphs, and authoritative metadata.

## 4. Ownership and Deletion Authority

**Someone requesting environment deletion does not automatically hold authority to delete every related resource.**

| Role | Permissions/responsibilities |
| --- | --- |
| Environment owner | Requests ending the environment and confirms purpose is complete. |
| Service owner | Confirms application, consumers, and dependencies are no longer needed. |
| Resource owner | Decides operations on resources within their management scope. |
| Data owner/steward | Decides retention, deletion, or data handling. |
| Platform operator | Executes controllers/workflows within delegated bounds. |
| Security/incident/legal approver | Places or lifts holds, approves policy exceptions. |
| Cost owner | Confirms cost attribution and financial accountability. |

A team may be authorized to delete a preview namespace and template-provisioned dedicated DB, yet lack rights to delete a shared broker or audit logs. Permissions should attach to **resource type, ownership, action, and scope**, not just an `EnvironmentAdmin` role.

### Metadata required before provisioning resources

- `ownerTeamId`, `createdBy`, `managedBy`.
- `environmentId`, `incarnationId`, `bindingId`.
- `ownershipClass`: `dedicated`/`shared`/`external`/`retained`.
- `dataClassification` and `retentionPolicyRef` if holding data.
- Consumers or reference to dependency graph.
- `deletionAuthority` and `cleanupContract`.
- `sourceRef`: IaC run, provisioning request, or provider inventory.

Missing metadata is a bug to fix on the provisioning path. It cannot be safely patched by guessing resources from names during cleanup.

## 5. Dependency Graph Determines Deletion Order and Scope

A single resource may be a dependency for many services. Before deleting, determine **who uses it, which links break, and which consumers stay alive**.

~~~mermaid
flowchart TB
    ENV["orders-pr-217 / incarnation run-04"]
    APP["orders-api preview"]
    DB["Dedicated test database db-628"]
    TOPIC["Dedicated topic orders-test-217"]
    BROKER["Shared broker broker-01"]
    BUCKET["Dedicated test bucket"]
    DNS["Preview DNS record"]
    ID["Workload identity"]
    OTHER["inventory-worker-test"]
    ENV --> APP
    ENV --> DB
    ENV --> TOPIC
    TOPIC --> BROKER
    ENV --> BUCKET
    ENV --> DNS
    ENV --> ID
    OTHER --> BROKER
~~~

When ending `orders-pr-217`:

- `orders-api` preview can be stopped and deleted.
- `db-628` can be deleted if truly dedicated, data owner permits, and no retention hold applies.
- The dedicated topic can be deleted after handling producers/consumers/backlog.
- Remove only the corresponding binding/topic consumer; **never delete `broker-01`** because `inventory-worker-test` still uses it.
- Bucket/DNS/identity can be deleted if ownership and provider state confirm the exact incarnation.

### Do not confuse usage with ownership

“Service uses database” does not mean “service owns database.” “Environment created secret reference” does not mean “permitted to delete underlying secret.” Dependency graphs must express edge types: `owns`, `provisions`, `consumes`, `publishes-to`, `grants-access`, `routes-to`, `retained-by`.

## 6. Deletion Plan: List Actions Before Executing

A plan should specify **exact resources, actions, rationale, dependencies, risks, approvers, and expected outcomes**.

~~~yaml
# Illustrative decommission plan.
apiVersion: platform.example.org/v1alpha1
kind: EnvironmentDecommissionPlan
metadata:
  environmentId: orders-pr-217
  incarnationId: run-04
spec:
  reason: pull-request-closed
  actions:
    - resourceRef: cloud://sandbox-a/region-a/namespace/ns-217
      action: delete
      ownership: dedicated
      verify: provider-not-found
    - resourceRef: cloud-db://sandbox-a/region-a/db-628
      action: delete
      ownership: dedicated
      preconditions:
        - no-active-consumers
        - data-retention-cleared
    - resourceRef: messaging://shared/broker-01/topic/orders-test-217
      action: delete-binding-and-topic
      ownership: shared-parent-dedicated-child
      preconditions:
        - producers-stopped
        - backlog-policy-satisfied
    - resourceRef: messaging://shared/broker-01
      action: retain
      ownership: shared
      reason: other-consumers-exist
  approval:
    resourceOwnerVerified: true
    dataOwnerVerified: true
~~~

URIs and schema are hypothetical. Real plans need callable provider IDs, policy evaluations, and evidence sources. Approval fields must never be trusted from client-submitted YAML; the backend verifies them independently.

### Plans must also list what is NOT deleted

Explicitly state which shared resources are kept and which bindings are detached. This helps reviewers catch overly broad deletion scopes and explains why certain costs or resources remain after an environment terminates.

## 7. Dry-Run and Diff Before Deleting

Dry-runs catch resources that do not belong to the environment or still serve active consumers. A plan can show:

- Resources to delete, detach, revoke, retain, or transfer ownership.
- Provider IDs, region/account, resource owners, and sources.
- Active consumers and related bindings.
- Data classifications, retention/backup status, and holds.
- Shared parent resources to preserve.
- Impacts on downtime, backlogs, DNS, credentials, and quotas.
- Unverified conditions or unavailable provider APIs.

### Diff example

| Resource | Current state | Plan | Outcome |
| --- | --- | --- | --- |
| `ns-217` | Dedicated namespace | Delete | Deleted |
| `db-628` | Dedicated DB, no consumers | Delete after data check | Pending retention verification |
| `topic-orders-217` | Dedicated topic, backlog 42 | Drain/retain then delete | Pending backlog handling |
| `broker-01` | Shared, 4 consumers | Retain | Kept |
| `audit-bucket` | Shared evidence store | Retain | Kept |
| `role-orders-217` | Dedicated identity role | Revoke/delete | Verify trust relationships |

**Dry-run is not an absolute guarantee.** New consumers can appear after plan generation, provider state can mutate, and events can arrive late. Plans need expiration windows, generation/fencing, and precondition checks right before each destructive action.

## 8. Two Phases: Prepare and Commit

For stateful or large blast-radius resources, separate **prepare** and **commit**:

1. **Prepare:** determine scope, inventory, consumers, owners, retention, approvals, and plan.
2. **Freeze/Quiesce:** block new edits or new binding requests during decommissioning.
3. **Revalidate:** verify the plan still matches the latest generation and provider state.
4. **Commit:** execute actions sequentially in dependency order.
5. **Verify:** confirm deletion/detachment/revocation at authoritative sources.
6. **Finalize:** update catalog, audits, quotas, and lifecycle state.

~~~mermaid
sequenceDiagram
    actor Owner as Environment owner
    participant API as IDP lifecycle API
    participant PLAN as Planner / policy engine
    participant REG as Registry / dependency graph
    participant OPS as Cleanup controller
    participant CLOUD as Cloud / data / IAM providers
    Owner->>API: Request decommission
    API->>PLAN: Validate actor, scope, and reason
    PLAN->>REG: Resolve incarnation, owners, bindings, consumers
    REG-->>PLAN: Resource graph + retention + holds
    PLAN-->>API: Dry-run plan + unresolved conditions
    API-->>Owner: Review and approvals
    Owner->>API: Confirm plan revision
    API->>PLAN: Revalidate generation and preconditions
    PLAN-->>API: Commit allowed / blocked
    API->>OPS: Execute approved actions
    OPS->>CLOUD: Detach / revoke / delete by provider ID
    CLOUD-->>OPS: Observed results
    OPS->>REG: Persist evidence and residual resources
    REG-->>API: Deleted / Retained / CleanupFailed
    API-->>Owner: Final status and audit links
~~~

This is a conceptual workflow model. Certain low-risk actions may automate after a grace period, while destructive actions on stateful/shared/retained resources require fitting controls.

## 9. Freeze and Quiesce Before Deleting

If resources continue writing data or serving traffic during cleanup, state can change between planning and deletion.

**Quiescing** can include:

- Blocking new requests or putting the preview in maintenance mode.
- Stopping ingress/routes to workloads.
- Halting producers before draining queues.
- Pausing schedulers, CronJobs, and background workers.
- Waiting for active transactions or jobs to finish within a timeout.
- Checking open connections and active consumers.
- Blocking new bindings/resources for the decommissioning incarnation.

Do not force-terminate every workload immediately. For database migrations, queue processing, or long jobs, use **graceful shutdowns and deadlines**. If safe quiescing fails, transition to `blocked`/`needs-review` rather than pretending cleanup succeeded.

## 10. Shared Resources: Detach Bindings Instead of Deleting Parents

This is the most critical boundary in cleanup:

| Resource pattern | When environment terminates |
| --- | --- |
| Shared DB server + dedicated database/schema | Remove credentials/bindings; drop only dedicated database/schema after owner/data checks. |
| Shared broker + dedicated topic | Stop dedicated producers/consumers, process backlog, delete topic if permitted; keep broker. |
| Shared object bucket + dedicated prefix | Delete objects/versions under prefix if ownership/retention verified; keep shared bucket and policy. |
| Shared VPC + dedicated security group | Remove dedicated rules/attachments; keep shared VPC and routes. |
| Shared Kubernetes cluster + dedicated namespace | Delete namespace objects; keep cluster, shared controllers, and node pools. |
| Shared secret manager + per-environment secret version | Revoke/delete exact secret binding/version; keep shared vault and keys. |
| Shared DNS zone + preview record | Delete dedicated record; keep zone and other services' records. |

**Shared parents and dedicated children must be tracked as distinct resource IDs.** If a provider API only operates at the parent level, the cleanup controller must use child-scoped APIs or route to the owner workflow—never delete a parent to clean up one child.

## 11. Databases: Protecting Data and Schemas

Databases require maximum caution because deletion is often irreversible.

### Before deleting

1. Verify database ID, instance/cluster, account, region, and owner.
2. Distinguish dedicated database, dedicated schema, or shared instance.
3. Check active connections, jobs, replication, CDC, and consumers.
4. Identify data classification, source/lineage, and purpose.
5. Check backups/snapshots, retention, and legal/incident holds.
6. Verify data owner and deletion authority.
7. Check if synthetic fixtures, migration evidence, or audits need exporting/retaining.
8. Plan actions for users, roles, grants, schemas, and databases.

### Dedicated databases

If exclusively provisioned, holding synthetic data, having zero consumers, zero holds, and policy permission, it can be deleted after quiescing and verification. Database backups must also follow a lifecycle; never leave snapshots floating indefinitely outside inventory.

### Shared database servers

If the environment holds only a dedicated schema/database on a shared server:

- Operate strictly on the bound schema/database.
- Revoke environment-specific users/roles.
- Verify grants are not shared with other services.
- Keep the instance, backups, and maintenance configs managed by the resource owner.
- Never drop the database if another service still has consumers or owner confirmation is missing.

### Backups are not kept or deleted automatically

Backups can hold the same sensitive data as the source. Apply classification, access, encryption, retention, and deletion per policy. **Snapshots kept “just in case” need an owner, review date, and reason**, never indefinite default retention.

## 12. Message Brokers, Queues, and Event Backlogs

Deleting a topic/queue with remaining messages can drop unprocessed events or break replay capability.

### What to determine

- Is the topic/queue dedicated or shared?
- Which producer and consumer identities are bound?
- Current backlog, offsets, retry queues, and DLQs.
- Message retention and replay requirements.
- Payload classification and retention obligations.
- Do other services/environments use the consumer group?

### Reference processing order

1. Halt producers of the terminating incarnation.
2. Confirm producers stopped sending messages.
3. Per policy, drain, replay, archive, or expire the backlog.
4. Stop dedicated consumers and record any needed offsets/status.
5. Remove IAM grants and consumer bindings.
6. Delete dedicated topic/queue once consumers are gone and retention allows.
7. Preserve the broker/shared cluster.

Exact ordering depends on broker and application semantics. Events replayable from another source differ from queues holding single-execution commands. Never assume draining is automatically safe; understand duplicates, ordering, and idempotency.

## 13. Object Storage, Volumes, and Snapshots

Object storage can retain multiple versions, delete markers, replicas, lifecycle archives, and retention locks. A simple delete-object call may not erase all data.

### Checklist

- Identify bucket/container owner and resource ID.
- Identify prefixes/object sets owned by the environment and verify ownership.
- Check versioning, replication, archive tiers, and legal holds.
- Check logs, reports, exports, screenshots, and test artifacts.
- Check persistent volumes, snapshots, and backup copies.
- Identify encryption key/KMS grants and other dependencies.
- Delete exact objects/versions per provider semantics and policy.
- Reconcile via inventory/listing and deletion evidence.

On shared buckets, **prefix naming is not an absolute security boundary**. IAM policies and object ownership must ensure teams only delete their own objects. If objects lack reliable ownership metadata, route to review instead of recursively deleting by prefix.

## 14. Kubernetes and External Resources

Namespaces are useful scopes yet do not contain every resource created by workloads.

### Resources to inventory

- Namespaced objects: Deployment, StatefulSet, Service, Job, CronJob, ConfigMap, Secret, PVC.
- Cluster-scoped objects: CRDs, ClusterRoles, ClusterRoleBindings, webhook configurations.
- Persistent volumes and storage snapshots.
- Load balancers, ingress, Gateway API resources.
- ExternalDNS records, certificates, and secret references.
- Cloud databases, buckets, queues, IP addresses, and security groups.
- Operators/controllers capable of creating external resources.

### Finalizers and controller ownership

Custom resources can use finalizers to wait for controllers to clean up external resources. If a controller stops working, objects stick in `Terminating`. **Never strip finalizers just to make a namespace vanish** without knowing which external resources remain.

Runbooks should record:

1. Controller/finalizer owner and semantics.
2. Created external provider resource IDs.
3. Cleanup actions and retry behavior.
4. How deletion is verified at the provider.
5. How orphans are handled if the controller is gone.

Cluster-scoped resources or CRDs are typically shared across namespaces. Never delete them just because one preview namespace ends.

## 15. IAM, Secrets, Certificates, and Keys

Permission revocation is part of decommissioning, yet requires identifying exact principals and trust relationships.

### Items potentially needing action

- Dedicated workload identities and service accounts.
- Cloud roles, policy attachments, and trust relationships.
- Database users/roles/grants and active sessions.
- Secret references, secret versions, and access grants.
- API keys, OAuth clients, certificates, and deploy keys.
- KMS grants/key aliases and encryption dependencies.

### Safe workflow

1. Find all consumers using the identity/credential.
2. Stop workloads or migrate valid remaining consumers to a new identity.
3. Revoke scoped permissions/credentials.
4. Wait for or force token/session expiration per provider semantics.
5. Verify old credentials fail access attempts.
6. Delete dedicated principals if no trust relationships remain.
7. Retain audit metadata; zero plaintext secrets.

Never delete an IAM role just because its name includes `orders-pr-217`. It might be used by another workload or shared controller. Rely on provider IDs, trust policies, attachments, and observed assume-role activity.

## 16. Networking, DNS, and Ingress

A deleted environment leaving behind DNS records or firewall rules creates security and routing hazards.

Verify:

- DNS A/AAAA/CNAME/TXT records and ownership.
- Ingress/Gateway routes, load balancer listeners, and target groups.
- Firewall/security group/network policy rules.
- Private endpoints, peering, routes, and NAT resources.
- TLS certificates, certificate bindings, and renewal automation.
- External webhook callbacks and allowlists.

**Shared DNS zones, VPCs, or gateways must never be deleted with a preview.** Remove only dedicated records, routes, listeners, or attachments after confirming zero consumers remain. For reusable hostnames, manage cache/TTL and dangling DNS risks.

## 17. Logs, Telemetry, Artifacts, and Audit Evidence

Not all data should be deleted with the environment:

| Data | Handling direction |
| --- | --- |
| Ephemeral application logs | Delete per environment log retention if no hold applies. |
| Test reports | Retain for duration needed as PR/release evidence. |
| Build artifacts | Follow artifact retention and provenance policy. |
| Security/audit logs | Follow independent retention and access policy. |
| Incident evidence | Retain per incident/legal hold; never auto-clean. |
| Metrics/traces | Retain per retention/aggregation; check for sensitive payloads. |
| Backups/snapshots | Data owner decides per classification/recovery policy. |

Deleting an environment must not erase the audit record of the deletion itself. Preserve event, actor, plan, approvals, resource IDs, and observed outcomes per defined retention.

## 18. Retention and Legal/Incident Holds

Before any destructive action, check for holds:

- Legal holds or data preservation orders.
- Security incident investigations.
- Release certification or audit evidence.
- Data retention obligations.
- Recovery windows or backup policies.
- Time-bound business owner requests.

A **retention record** should capture owner, resource/data scope, reason, classification, approver, start/end/review dates, access policy, and exit criteria.

When a hold exists, decommissioning can still proceed for unneeded compute/network/identities while data snapshots/logs move to a controlled retained zone. **A hold does not require keeping the entire environment running**, yet must preserve exact required evidence.

## 19. Dependency Checks and Blast Radius

Before deleting, calculate impact across consumers.

### Questions

- Does any service, job, user, or environment still use the resource?
- Are new bindings being created concurrently?
- Does the resource have shared parents or child resources?
- Is there traffic, active connections, queue backlog, or scheduled jobs?
- Are any routes/secrets/identities used by other services?
- Will deleting the resource affect backups, restores, or replication?
- Are any resources merely metadata aliases to another resource?

### Blast radius by scope

| Scope | Example | Control level |
| --- | --- | --- |
| Single incarnation | Dedicated preview namespace. | Can automate when ownership is clear. |
| One service on shared platform | Dedicated topic/schema on shared broker/database. | Verify consumers and resource owner. |
| One team | Shared staging or test account. | Team/resource owner review. |
| Multiple teams | Shared cluster, VPC, broker, or observability. | Platform owner/change process. |
| Production/data-critical | DBs, backups, audits, or shared identities. | Data/resource owners and specialized workflow. |

Blast radius is not just resource count. One IAM role can unlock broader access than an entire database; one DNS record can disrupt major traffic. Assess by **business and security impact**.

## 20. Race Conditions: Environment Recreated During Cleanup

Suppose `orders-pr-217/run-04` hits TTL. A cleanup worker schedules namespace deletion. A developer pushes a new commit creating `run-05` under the same environment ID. If the worker finds resources by the name `orders-pr-217`, it can wipe the new workload.

### Safeguards

1. **Incarnation ID:** every creation gets a unique ID.
2. **Generation/fencing tokens:** workers check current generation.
3. **Provider resource IDs:** act strictly on exact IDs recorded in the plan.
4. **Compare-and-swap:** transition state only if version/generation has not changed.
5. **Deletion lock/lease:** block new requests or mandate a fresh incarnation during cleanup.
6. **Idempotency keys:** retrying an action produces zero extra side effects.
7. **Precondition revalidation:** check owner, consumers, retention, and provider state right before deleting.

A stale cleanup worker must be rejected if the generation has advanced. Never allow a previously authorized delete to touch fresh resources just because the environment name stayed the same.

## 21. Idempotency and Per-Resource Retries

Provider APIs can time out after executing deletion. If controllers retry without checking, they can misread state or cause side effects.

### Desired behavior

- If the resource is gone and the provider confirms NotFound per valid semantics, mark the delete step complete.
- If the resource persists, retry the idempotent action with the exact provider ID.
- If the provider returns timeout/Unknown, query observed state before deciding to retry.
- If the resource changed owners or gained new consumers, halt the plan and re-evaluate.
- If the resource is shared, retry only the detach action within binding scope.

Do not treat every HTTP 404 as success if an ID could target the wrong account/region or permissions hide the resource. Verify exact scope and API semantics.

## 22. Partial Failures: Some Resources Deleted, Some Not

Multi-provider cleanup is rarely atomic. A namespace may be gone while the database is pending, IAM revocation timed out, and DNS records remain.

### Aggregate statuses

| Status | Meaning |
| --- | --- |
| **`Planned`** | Plan generated, not yet executed. |
| **`Blocked`** | Missing approval, owner, retention, or dependency evidence. |
| **`Decommissioning`** | Executing actions. |
| **`PartiallyDecommissioned`** | Some actions completed; residual resources remain. |
| **`CleanupFailed`** | Errors requiring intervention or retry. |
| **`Retained`** | Resource/data intentionally retained. |
| **`Deleted`** | All mandatory actions verified complete. |
| **`Unknown`** | Cannot verify due to provider/source unavailability. |

Never mark an environment `Deleted` while a database or IAM grant remains in an unknown state. You can mark workloads stopped while overall lifecycle stays `PartiallyDecommissioned`.

### Retry strategy

- Bounded exponential backoff with jitter.
- Retry per individual resource action, not blindly rerunning the entire plan.
- Store provider request IDs and latest errors.
- Provide dead-letter/manual review queues.
- Alert owners/operators upon SLA breaches.
- Never release quotas/cost attribution until provider state reconciles.

## 23. Reconciling Registry, IaC, and Provider Inventory

No single source describes full state:

- Environment registry knows owner, purpose, incarnation, and lease.
- IaC state knows managed resource bindings.
- Cloud/provider inventory knows actual resources.
- Kubernetes API knows objects and finalizers.
- IAM/secret manager knows grants and identities.
- Data catalog knows classification/retention.
- Monitoring knows traffic/consumers over time.

~~~mermaid
flowchart LR
    REG["Environment registry"]
    IAC["IaC state / bindings"]
    CLOUD["Cloud + Kubernetes inventory"]
    IAM["IAM / secret inventory"]
    DATA["Data catalog / retention"]
    OBS["Activity / consumers"]
    COMP["Correlate IDs, ownership, generation"]
    DEC{"Evidence consistent?"}
    PLAN["Generate decommission plan"]
    HOLD["Unknown / conflict / hold"]
    REG --> COMP
    IAC --> COMP
    CLOUD --> COMP
    IAM --> COMP
    DATA --> COMP
    OBS --> COMP
    COMP --> DEC
    DEC -->|"yes"| PLAN
    DEC -->|"no"| HOLD
~~~

If the registry says a resource is dedicated while provider inventory shows other consumers, stop and investigate. If IaC state is lost yet provider resources remain, never auto-delete by name; trace owner and provenance. **Source conflicts are states to resolve**, not excuses to pick whichever source is convenient.

## 24. Kubernetes Finalizers and Controller Cleanup

When a custom resource representing a cloud database or bucket is deleted, a finalizer can tell its controller to reclaim the external resource before Kubernetes completes deletion.

### Why finalizers matter

- They give controllers an opportunity to run cleanup.
- They can leave objects in `Terminating` if controllers/providers error.
- Stripping finalizers can leave orphaned resources or lose references needed for cleanup.

### Remediation workflow

1. Identify the custom resource and finalizer owner.
2. Read status/conditions and controller events.
3. Extract provider resource IDs from status/registry.
4. Check provider state and cleanup authority.
5. Restore the controller or run an approved recovery workflow.
6. Remove the finalizer only once external cleanup is verified or the resource transitions to a governed retained/managed state with an owner.

Never patch finalizers empty to “tidy up” without understanding the impact. A vanished namespace leaving an active external DB is a security and cost incident.

## 25. Data Deletion and Secure Disposal

Logically deleting a resource does not always mean data is gone from every copy.

Layers to inspect:

- Primary data store.
- Replicas and read replicas.
- Backups, snapshots, and point-in-time recovery logs.
- Object versions, archives, and cross-region copies.
- Caches, search indexes, and analytics pipelines.
- Exports, local downloads, and CI artifacts.
- Encryption keys, wrapped keys, and tokenization mappings.

Deletion methods include delete APIs, lifecycle expirations, cryptographic erasure, or provider-specific workflows. **Never claim secure erasure** after issuing a single delete call without understanding provider semantics, replicas, backups, and retention.

### Deletion evidence

Depending on resource type, evidence can include:

- Provider resource state/operation ID.
- Inventory query confirming zero matching objects/resources in scope.
- Deletion marker/version status.
- Access test confirming principal no longer has access.
- KMS/key lifecycle evidence per policy.
- Backup expiry schedule or deletion confirmation.
- Audit event and approver.

Some backups cannot be deleted immediately due to immutable retention. The right status is **`RetainedUntil(date)`** with access controls, not `Deleted`.

## 26. Shared Accounts, Clusters, and Networks

An environment can run inside a shared account/cluster. Never delete parents just because a child expires.

### Cloud accounts/projects

Accounts typically host multiple teams, audit configs, shared roles, networking, and billing. Environment cleanup removes only bound resources; never close the account/project.

### Kubernetes clusters

Keep the cluster, CRDs, operators, admission policies, and shared node pools. Delete namespace-scoped objects and dedicated external resources after verification.

### Networks

Keep VPCs/VNets, subnets, shared NAT, transit gateways, and shared DNS zones. Remove dedicated routes, security groups, private endpoints, or listeners once consumers are gone.

### Shared observability

Keep the logging/metrics/tracing platform. Delete or expire environment-specific labels, dashboards, test artifacts, and data per retention. Never delete shared indices still used by other services.

## 27. Shared Secrets and Encryption Keys

Secret stores and KMS are usually shared services. Decommissioning an environment may require:

- Revoking the workload's secret access grants.
- Deleting dedicated secret versions if no consumers remain and policy allows.
- Revoking dedicated certificates/credentials.
- Keeping shared vaults, KMS keys, or key policies.
- Checking previously issued tokens/sessions and remaining lifetimes.
- Retaining audit metadata and rotation evidence.

**Never delete a shared encryption key** just because one bucket/database is deleted. Doing so can render other consumers' data unreadable. Key destruction is normally a special action requiring owner and retention checks.

## 28. Shared DNS, Certificates, and Public Endpoints

DNS and certificates may serve multiple previews/service endpoints.

Before deleting:

1. Identify zone, record ID, and owner.
2. Check target/load balancer and aliases.
3. Check whether the certificate covers other SANs/domains.
4. Check renewal automation and consumers.
5. Delete only the dedicated record/attachment; never delete shared zones/certificates.
6. Verify propagation, cache TTL, and zero dangling endpoints.

One certificate can cover many hostnames; deleting the underlying certificate can disrupt other services. Without certificate ownership mapping, require resource owner review.

## 29. Self-Service API for Decommissioning

The IDP can provide a unified API to request plans, approve, commit, and track cleanup.

### Example request

~~~json
{
  "environmentId": "orders-pr-217",
  "incarnationId": "run-04",
  "generation": 12,
  "reason": "pull-request-closed",
  "mode": "dry-run",
  "requestedBy": "authenticated-actor-context",
  "idempotencyKey": "close-pr-217-run-04"
}
~~~

Clients cannot self-assert `requestedBy`, owner, deletion authority, or bypass retention by adding extra fields. The backend extracts actor from authenticated context, computes permissions, and generates the plan from authoritative sources.

### Response

~~~json
{
  "requestId": "decommission-req-217",
  "status": "planned",
  "planRevision": 3,
  "summary": {
    "delete": 5,
    "detach": 2,
    "revoke": 3,
    "retain": 2,
    "blocked": 1
  },
  "conditions": [
    {"resource": "db-628", "condition": "RetentionReview", "status": "Pending"},
    {"resource": "broker-01", "condition": "SharedResource", "status": "Retain"}
  ],
  "statusUrl": "https://platform.example.org/lifecycle/decommission-req-217"
}
~~~

This response is illustrative. Action counts do not replace reviewing the resource-level plan. `planned` does not mean deleted; commit must reference the exact plan revision and revalidate conditions.

## 30. Audit Trail and Decommissioning Evidence

Every action needs:

- Request ID, plan revision, and idempotency key.
- Environment/incarnation/generation.
- Requesting actor, approver, and execution identity.
- Resource provider IDs and ownership classification.
- Action: delete, detach, revoke, retain, transfer.
- Reason, policy decision, and retention/hold checks.
- Preconditions and dependency evidence.
- Provider request IDs, observed outcomes, and timestamps.
- Partial failures, retries, and manual interventions.

Never write plaintext secrets or customer data into audits. Audits must be protected from unauthorized edits/deletions and follow retention policies. **The decommission record is evidence of what was decided and done**, so it must never be deleted along with the environment.

## 31. Cost, Quotas, and Chargeback After Cleanup

When an environment ends, the platform must reconcile costs and capacity:

- Compute, databases, storage, snapshots, IPs, load balancers.
- Ongoing shared broker/cluster costs.
- Logs/retained data costs.
- Provider billing lag and pending operations.
- Quota reservations and resource counts.
- Cost center/team attribution.

Never release quotas immediately on sending a delete request. Release only once resource states satisfy defined criteria. If resources are retained, continue assigning owner/cost center and billing them accordingly.

### Distinguish estimated and actual savings

A plan may estimate cost reductions, yet real billing lags and shared costs do not drop linearly. Track separately:

- Estimated avoidable cost.
- Confirmed removed resources.
- Billing-period actual cost delta.
- Remaining retained/shared costs.

This prevents reporting unsubstantiated savings.

## 32. Metrics for Evaluating Cleanup Correctness

| Metric | Meaning | Notes |
| --- | --- | --- |
| **Cleanup completion rate** | Rate of decommission requests reaching valid terminal states. | Separate `Retained` from `Deleted`. |
| **Unintended deletion count** | Number of resources/data accidentally deleted. | Target zero; investigate near misses. |
| **Shared-resource incident rate** | Incidents from deleting/disrupting shared dependencies. | Classify blast radius. |
| **Residual resource count** | Resources remaining post-cleanup. | Separate validly retained from orphans. |
| **Revocation latency** | Time from decommission until permissions actually revoke. | Inspect providers/sessions. |
| **Data retention compliance** | Rate of data/snapshots handled per policy. | Includes holds and backup expiry. |
| **Plan accuracy** | Rate of plans accurately reflecting observed resources and consumers. | Track false positives/unknowns. |
| **Partial failure rate** | Rate of workflows hitting provider errors or stuck finalizers. | By resource type/provider. |
| **Cleanup duration** | Time from request to verified terminal state. | Percentiles and by tier. |
| **Cost attribution after cleanup** | Rate of retained/shared spend with valid owners. | Account for billing lag. |
| **Developer self-service success** | Rate of cleanups completing without manual tickets. | Never trade correctness. |

### An example completion rate

Out of 100 decommission requests:

- 82 complete and providers confirm every mandatory action.
- 10 transition to `Retained` with owner, reason, and expiry.
- 5 are `Blocked` due to missing deletion authority.
- 3 enter `CleanupFailed` due to provider APIs.

Do not lump all 100 into one delete-success figure. Report:

\[
\text{Verified terminal resolution}
=\frac{82+10}{100}\times100\%=92\%
\]

Here **82 Deleted** and **10 Retained** are two distinct outcomes. The remaining 8 requests need attention; retained is not a successful deletion.

## 33. Runbook When Cleanup Is Unsafe or Conflicting

When a plan detects unknown owners, shared consumers, data holds, or inconsistent provider state:

1. Transition the environment to `DecommissionBlocked` or `NeedsReview`.
2. Halt destructive actions; do not proceed with steps depending on unclear resources.
3. Save the plan revision, resource IDs, and collected evidence.
4. Identify owner/service owner/resource owner/data owner.
5. Check active consumers, networking, IAM, data lineage, and retention.
6. If security exposure exists, contain per incident process without destroying evidence.
7. Obtain approval from the right authority and update the plan revision.
8. Revalidate generation, provider state, and consumer graph.
9. Resume individual idempotent actions; handle partial failures.
10. Reconcile inventory, audits, catalog, quotas, and billing.

### Situations where you must stop

- Exact resource ID or account/region cannot be determined.
- Owner/deletion authority is unclear.
- Active consumers exist or new bindings appeared.
- Data classification/retention is unconfirmed.
- Legal/incident holds are active.
- Plan is stale or generation changed.
- Provider API cannot confirm deletion results.
- A shared parent resource landed on the delete list.

**Stopping destructive actions is the right operational outcome** when evidence is insufficient. Safe, independent steps—such as removing a verified preview ingress or revoking a risky dedicated credential—may still proceed after updating the plan and assessing impact.

## 34. Case Study: Reclaiming a Preview Without Breaking the Shared Platform

A company has eight backend teams, and the IDP auto-creates previews for pull requests. The checkout team requests deleting `orders-pr-217`. Inventory shows:

- Namespace `ns-217` serves only `incarnation run-04`.
- Database `db-628` was created by the preview, yet a QA job still connects via a shared role.
- Topic `orders-test-217` has a backlog of 42 messages; broker `broker-01` is used by three other services.
- Bucket `checkout-artifacts` is a shared bucket; prefix `orders-pr-217/` holds test reports and an export file of unknown classification.
- IAM role `role-orders-217` has trust relationships with two service accounts.
- DNS record `pr-217.preview.example` points to a shared load balancer.
- An incident hold applies to one test report.
- A developer created `incarnation run-05` under the same environment ID while `run-04` cleanup was scheduled.
- An old cleanup script looks up resources by name and has permission to delete the shared broker itself.

### Tasks

1. Distinguish environment ID, incarnation ID, generation, resource ID, and binding ID.
2. Classify resources as dedicated/shared/retained/unknown.
3. Determine deletion authority for database, queue, bucket, IAM, and DNS.
4. Design a dry-run plan indicating which actions delete, detach, revoke, or retain.
5. Handle the QA job's database connection and shared role.
6. Decide how to process the 42 messages and topic before deleting.
7. Delete only preview-owned objects/versions in the shared bucket while preserving incident evidence.
8. Evaluate IAM trust relationships before revoking the role.
9. Remove the DNS record without deleting the shared load balancer.
10. Prevent `run-04` cleanup from impacting `run-05` via generation fencing.
11. Handle partial failures if the DB provider times out after the namespace is gone.
12. Define required evidence before marking `Deleted` and releasing quotas.

### A reference approach

Lock cleanup to `run-04` and the approved generation. Delete the namespace by provider ID after quiescing. For `db-628`, stop the QA connection or move the job to a separate role, verify data retention, and delete the DB only if data/resource owners approve. For the topic, stop producers, process the backlog per semantics and retention, detach dedicated consumers/bindings, and delete the topic if permitted; keep the broker. Inside the shared bucket, handle prefix/object versions via ownership metadata, retain the report under the incident hold, and never delete the bucket. For the IAM role, analyze trust relationships, migrate valid consumers, and revoke only dedicated principals; never delete shared rights. The DNS record can be removed after verifying ownership while keeping the shared load balancer. If the DB API times out, mark `PartiallyDecommissioned`/`CleanupPending`, retry by resource ID, and hold quota release. All actions log audits and provider evidence.

**There is no single safe delete command for an entire resource graph.** Decisions must be made resource by resource and binding by binding.

## 35. Roadmap to Implement the Capability in an IDP

### Phase 1 — Standardize identities and ownership

- Environment/incarnation/generation IDs.
- Resource provider IDs and binding IDs.
- Owner, `managedBy`, deletion authority, and lifecycle class.
- Data classification, retention, and consumer references.

### Phase 2 — Build inventory and dependency graph

- Ingest from registry, IaC, Kubernetes, cloud, IAM, and data catalog.
- Distinguish `owns`/`consumes`/`depends-on`/`shared-parent`.
- Detect unknown resources and source conflicts.

### Phase 3 — Planning and dry-run

- Generate resource-level action plans.
- Show `delete`/`detach`/`revoke`/`retain`/`blocked`.
- Verify consumers, retention, owners, and blast radius.
- Add plan revisions and expirations.

### Phase 4 — Controllers and verified cleanup

- Prepare/commit workflow.
- Quiesce, idempotency, generation fencing, and retries.
- Provider-specific cleanup and finalizer handling.
- Partial-failure/reconciliation, audits, and catalog status.

### Phase 5 — Pilot and expand

- Start with ephemeral previews using synthetic data.
- Test shared DB/topic/bucket and retention cases.
- Test race conditions and provider timeouts.
- Measure unintended deletions, residual resources, cleanup duration, and DX.

~~~mermaid
flowchart LR
    ID["Stable IDs + ownership"]
    GRAPH["Resource and consumer graph"]
    POLICY["Data / retention / authority checks"]
    PLAN["Dry-run plan + approval"]
    QUIESCE["Freeze / quiesce / revalidate"]
    EXEC["Scoped provider actions"]
    VERIFY["Verify delete / detach / revoke"]
    AUDIT["Catalog + audit + quota + metrics"]
    ID --> GRAPH --> POLICY --> PLAN --> QUIESCE --> EXEC --> VERIFY --> AUDIT
    AUDIT -. "reconcile and improve" .-> GRAPH
~~~

## 36. Checklist Before Committing Decommissioning

### Identity and ownership

- [ ] Environment ID, incarnation ID, and generation identified.
- [ ] Resource IDs sourced from authoritative providers/registries.
- [ ] Owner, resource owner, and deletion authority verified.
- [ ] Dedicated/shared/external/retained/unknown classified separately.
- [ ] Plan does not rely solely on names, tags, or prefixes.

### Dependencies and data

- [ ] Consumer graph and active connections inspected.
- [ ] Producers/consumers, queue backlogs, offsets, and DLQs handled.
- [ ] Databases/schemas/objects/backups/snapshots have data owner and retention decisions.
- [ ] Shared parent resources preserved; only permitted child bindings removed.
- [ ] Incident/legal holds checked.
- [ ] Secrets, IAM, keys, certificates, DNS, and network dependencies evaluated.

### Execution and verification

- [ ] Dry-run plan has revision, expiry, risk, and approvals.
- [ ] Quiesce/freeze and precondition revalidation complete.
- [ ] Generation fencing/idempotency blocks old cleanup from touching new incarnations.
- [ ] Actions execute in resource-specific dependency order.
- [ ] Provider state confirms delete/detach/revoke; `unknown` never treated as success.
- [ ] Partial failures have retries, escalation, and residual inventory.
- [ ] Audits, catalog, quotas, and billing updated from actual state.

## 37. Takeaways

- **Environment decommissioning is a per-resource, per-binding process**, not deleting everything with a matching name.
- **Environments, incarnations, resources, and bindings have distinct identities.** Use provider IDs and generations to avoid unintended impacts.
- **Shared resources usually require only detaching consumers/bindings**; preserve parent resources for other teams.
- **Deletion authority depends on owner, resource type, data policy, and blast radius.** Environment creators do not automatically hold rights to delete all data.
- **Dry-runs, dependency graphs, and consumer checks** surface impact before committing.
- **Quiesce stateful workloads** and handle transactions, backlogs, offsets, and snapshots before deleting.
- **Data, backups, logs, and incident evidence have independent retention.** Ending an environment does not end data retention duties.
- **IAM, secrets, DNS, networking, and certificates** must also be revoked/detached in exact scope; never delete shared identities/keys.
- **Prepare/commit, idempotency, generation fencing, and provider verification** guard against race conditions and partial failures.
- **`Deleted` applies only once all mandatory actions are verified.** `Retained`, `Blocked`, `Unknown`, and `CleanupFailed` are valid states when safe deletion is not possible.
- **The IDP is an internal product:** decommissioning needs self-service contracts, guardrails, catalog integration, audits, runbooks, and metrics just like environment creation.

**Self-review question:** A preview must terminate, yet its database still has a consumer, its topic has a backlog, its bucket is shared, its IAM role holds multiple trust relationships, DNS points to a shared load balancer, and one report carries an incident hold. Design a **resource-level decommission plan** specifying every delete/detach/revoke/retain action, owner and approval, dependency order, generation fencing, preconditions, provider evidence, and terminal state. What must be verified before marking the environment `Deleted`?
