# Retention Policies and Responsibilities of the Destination Storage System

## Learning Objectives

After this lesson, learners can:

- Explain the telemetry lifecycle from when an application generates data until the destination storage system expires and deletes it.
- Distinguish responsibilities across application teams, Collector/platform teams, backend owners, security teams, and data consumers.
- Design separate retention policies for traces, metrics, and logs based on purpose, sensitivity, cost, and operational needs.
- Distinguish retention, sampling, queues, backups, archives, replication, and deletion.
- Identify where TTL/retention, storage limits, downsampling, access controls, and auditing are configured in the destination system.
- Build a data deletion workflow spanning indexes, replicas, caches, archives, backups, and downstream systems.
- Assess shared responsibilities when using a SaaS backend versus self-hosting storage systems.
- Create a retention matrix, test expiration periods, and prove data was handled according to policy.

## Context

This lesson belongs to the **Data Security** chapter of the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module. The module guides integrating OpenTelemetry into Java/Spring Boot to collect traces, metrics, and logs with unified context, designing spans, propagation, sampling, semantic conventions, and exporting telemetry through the Collector to diagnose cross-service request flows.

Telemetry is valuable for incident investigation, performance monitoring, and understanding system behavior. However, every stored trace, metric point, or log record incurs cost and may contain sensitive data. Keeping data too long increases storage costs, widens access exposure, and prolongs the lifetime of sensitive data. Deleting too early can deprive operations teams of evidence needed for investigations, trend analysis, or audits.

OpenTelemetry provides the data model, API, SDK, and Collector to generate, receive, process, and export telemetry. **OpenTelemetry does not enforce a uniform retention period across backends.** The destination storage system and the organization operating it must define, configure, and verify retention policies. OpenTelemetry documentation also states that implementers are responsible for understanding what data instrumentation emits, protecting sensitive information, and implementing appropriate storage safeguards.

## 1. What Is Retention and Where Does It Sit in the Pipeline?

**Retention** is the time window or resource limit for which a system retains data before it expires and is removed per policy. Policies can be based on data age, volume, signal type, tenant, environment, sensitivity level, or a combination of those conditions.

An OpenTelemetry pipeline typically looks like:

```mermaid
flowchart LR
    A[Java / Spring Boot SDK] --> B[Collector receiver]
    B --> C[Collector processors]
    C --> D[Exporter]
    D --> E[Backend ingestion]
    E --> F[Hot storage and index]
    F --> G[Downsample / archive]
    G --> H[Expiration and deletion]
    H --> I[Backup expiry and purge evidence]
```

Each stage has a distinct purpose:

- **Instrumentation:** decides which fields are generated and recorded.
- **Collector processing:** can filter, transform, route, sample, or enrich data.
- **Exporter/transport:** delivers telemetry to the destination system, optionally with queues and retries.
- **Backend ingestion:** authenticates, normalizes, assigns tenant, and accepts data.
- **Storage/index:** stores records, time series, trace spans, log events, and query structures.
- **Archive/downsampling:** moves data to a cheaper tier or reduces granularity.
- **Expiration/deletion:** removes data from places governed by policy.

Long-term retention is normally enforced in backends, databases, object storage, or analytics platforms. Collector queues exist only to assist forwarding and tolerate brief outages; they are not a telemetry store for querying weeks or months of history.

### 1.1. Distinguish Key Concepts

| Concept | Purpose | Example |
|---|---|---|
| Retention | Defines how long data persists | Operational logs retained for 30 days |
| Sampling | Reduces the number of traces recorded/exported | Keep 5% of normal traces |
| Aggregation/downsampling | Reduces detail while keeping trends | Roll up 10-second metrics into 5-minute averages |
| Sending queue | Temporarily buffers data awaiting export | Collector waits for backend recovery |
| Retry | Retries sending on downstream failures | Exporter retries after HTTP 503 |
| Backup | Creates copies for recovery | Daily storage snapshots |
| Replication | Maintains copies for HA/fault tolerance | Database replicas in another zone |
| Archive | Moves data to long-term/cheaper storage tiers | Object storage holding compressed logs |
| Deletion/purge | Removes data from systems in deletion scope | Deletes indexes, objects, and copies on schedule |

Sampling is not retention: unselected traces may never reach the backend; selected traces are still subject to retention deletion. Backups also do not automatically extend business retention; backups must have their own lifecycle policy.

### 1.2. Do Not Confuse Collector Queues with Backend Retention

The Collector can use an in-memory sending queue or a persistent queue via a storage extension if supported by the exporter. These queues handle outages and restarts on the export path. They have their own capacity, retry window, disk budget, and lifecycle. Once the backend receives data, retention of that data in the backend is managed by the destination storage system.

Do not use persistent queues as a substitute for log archives or trace stores. Do not treat the Collector's `file_storage` as a way to satisfy multi-month telemetry retention, historical search, or backend deletion requests.

## 2. Who Is Responsible?

Retention policies work only when responsibilities are clearly assigned. "The Collector exported successfully" does not mean the backend stored data durably, applied the right TTL, or deleted it on schedule.

| Role | Primary Responsibilities | Required Evidence |
|---|---|---|
| Application team | Emit only needed telemetry; classify attributes/log fields; set service identity; keep unnecessary secrets/PII out of telemetry | Field catalog, instrumentation reviews, sample data tests |
| OpenTelemetry/Collector platform team | Protect receivers/exporters, TLS/auth, routing, filtering/redaction per design, queues/retries, and pipeline observability | Versioned configs, network policies, pipeline metrics, change records |
| Backend/storage owner | Ingestion, tenant isolation, encryption at rest, retention/TTL, indexing/compaction, backups, restores, deletion, audits, and capacity | Storage policies, access logs, backup/restore tests, expiry evidence |
| Security/privacy/data governance | Define classifications, purposes, limits, legal requirements, and data handling procedures | Approved policies, risk assessments, data inventory |
| SRE/operations | Monitor availability, capacity, retention jobs, queues, backups, and expiration alerts | Dashboards, alerts, runbooks, incident records |
| Data consumers | Access strictly for intended purposes, avoid exporting data outside permitted scope, obey usage lifetimes | Role assignments, audit trails, query/export logs |
| SaaS vendor | Operate infrastructure per contract, protect the platform, execute retention/deletion per committed service | DPA/contract, security controls, service documentation, deletion reports |

One person or team may hold multiple roles in smaller organizations. What matters is that every decision has an accountable owner, an approver, and verifiable evidence.

### 2.1. Responsibilities of the Application Team

The application team understands the business meaning of telemetry best. They must:

- Set `service.name`, `service.version`, and `deployment.environment.name` consistently.
- Select log levels, span attributes, events, and metric dimensions that support diagnostics.
- Never record passwords, access tokens, cookies, session secrets, payment data, or PII without a clear purpose.
- Avoid recording full request/response bodies, sensitive URL queries, or SQL containing user data.
- Identify which fields are identifying data, secrets, or linkable to an individual.
- Communicate schema/attribute changes that may affect routing, retention, or access policies.

The backend cannot automatically know that `customer.email` needs deletion under a specific request unless the application provides manageable metadata or identifiers. Therefore, data minimization must begin at the source.

### 2.2. Responsibilities of the Collector/Platform Team

The platform team owns transport and processing at the Collector tier:

- Open OTLP endpoints only to authorized sources; authenticate senders and protect transport.
- Verify receivers, processors, exporters, and component versions.
- Apply filtering/redaction/routing per approved policies.
- Never inadvertently turn sensitive attributes into global labels or Resource attributes.
- Protect persistent queues, file storage, local disks, and exporter secrets.
- Monitor receive/export failures, queues, retries, dropped data, and pipeline configurations.
- Confirm destination backends match the right tenant, cluster, environment, and data class.

The Collector can enforce part of a policy, but does not replace the backend retention owner. A filter processor cannot delete copies already exported earlier or archives already written in another system.

### 2.3. Responsibilities of the Destination Storage Owner

The backend/storage owner must define and operate:

- Retention periods for raw data, indexes, rollups, and archives.
- TTLs by signal, tenant, environment, sensitivity level, or purpose.
- Maximum capacity, quotas, compaction, and behavior when quotas are exceeded.
- Encryption at rest, key management, access control, and tenant isolation.
- Backups, snapshots, replication, restores, and backup retention periods.
- Deletion workflows, tombstones, purging, cache invalidation, and copy verification.
- Auditing for access, exports, retention changes, and deletions.
- Data residency, cross-region replication, and backup locations.

If the backend is a SaaS service, carefully read what the vendor manages versus what the customer must configure. Never assume SaaS defaults match your organization's desired retention.

## 3. Designing Policies per Signal

Traces, metrics, and logs have different characteristics. Do not apply a single retention period to all three merely because they flow through the same Collector.

### 3.1. Traces

Traces often have high volume, with each request generating multiple spans and attributes. Diagnostic value centers on:

- Investigating errors and slow requests.
- Analyzing inter-service latency.
- Identifying dependencies and bottlenecks.
- Linking with log records, exemplars, and deployment versions.

Policies can be tiered:

- Normal traces are kept in hot storage long enough for day-to-day operational investigations.
- Error, high-latency, or critical-transaction traces can be selected via sampling policies or routed to suitable storage if the backend supports classification.
- Traces containing sensitive data must have access restrictions and retention matching their data class.
- Archived traces should keep Trace ID, service identity, and timestamp to support querying under designed procedures.

Tail sampling or head sampling reduces data entering the backend, but is not a deletion policy for already stored data. If the backend does not support attribute-based retention, route data groups into separate tenants/datasets before storage.

### 3.2. Metrics

Metrics are typically time series with metric names and dimensions/labels. Their value includes:

- SLO monitoring, alerting, and capacity planning.
- Trend analysis over hours/days/months.
- Pre/post-deployment comparisons.
- Performance investigations via recording rules or rollups.

Raw/high-resolution samples can be kept for detailed investigation windows, followed by longer-lived aggregates/rollups. Determine how downsampling impacts percentiles, histogram buckets, counter rates, and aggregate calculations.

High-cardinality metrics inflate index and storage costs. Avoid dynamic labels like user ID, request ID, session ID, or full URLs. If long-term customer-group statistics are needed, use bounded, approved dimensions.

### 3.3. Logs

Logs often have long bodies, exception stack traces, request metadata, and free-form text. They typically contain more sensitive information than metrics/traces.

Log policies should distinguish:

- Application diagnostic logs.
- Security/audit logs.
- Access logs and network logs.
- Business event logs.
- Debug/verbose logs.

Each category has distinct purposes and retention requirements. Security/audit logs may require separate retention and tamper-evident controls. Debug logs usually require shorter retention than production diagnostic logs. Never use severity level as the sole basis: an `INFO` log can still contain personal data or secrets.

### 3.4. Cross-Signal Links

LogRecords carry Trace ID/Span ID and metrics carry exemplars to pivot investigators from one signal to another. If traces are deleted after 7 days while logs stay 30 days, links from older logs to traces will break. If metric exemplars retain trace IDs longer than traces exist, investigative links will also break.

When designing retention, check relationships between:

- Trace retention and log retention.
- Exemplars and trace availability.
- Recording rules/rollups and raw metric retention.
- Deployment metadata and historical signals.

All signals do not need identical retention; explicitly document which investigative workflows are supported over each timeframe.

## 4. Storage Lifecycle: Hot, Warm, Archive, and Deletion

A backend may organize data into tiers:

| Tier | Purpose | Characteristics |
|---|---|---|
| Hot | Interactive queries and alerting | Fast, fully indexed, high cost |
| Warm | Recent historical investigation | Often compressed, fewer resources, slower queries |
| Archive | Long-term retention or on-demand audits | Lower cost, may require restore before querying |
| Expired/deleted | Data past retention or under valid deletion requests | No longer queryable via normal paths; purged per policy |

Downsampling or archiving does not automatically mean data was deleted. Raw copies may still reside in snapshots, backups, or object archives. Policies must state which data is kept, which is transformed, and which must be completely deleted.

### 4.1. From What Timestamp Does Retention Start Counting?

Backends may compute age based on:

- Event timestamp recorded by the SDK/producer.
- Ingestion timestamp when the backend receives the data.
- Block/index creation or completion time.
- Tenant/dataset creation time or when the policy was applied.

Differences matter when telemetry arrives late, is replayed from queues, or is backfilled. For instance, a log event from 20 days ago re-sent today may remain for a full 30 days if TTL counts from ingestion time; if TTL counts from event time, it may expire almost immediately upon arrival. Verify backend behavior and document it in the policy.

### 4.2. TTL and Compaction Do Not Always Delete Immediately

Some storage engines mark expired or deleted data with tombstones before physical compaction/cleanup finishes. During that window, data may disappear from normal queries while bytes remain on disk or in snapshots.

For example, Prometheus local TSDB uses tombstones for series deleted via API; block cleanup and compaction run periodically. Therefore, "delete command issued" and "physically purged from all copies" are two different states. Deletion workflows must distinguish logical deletion, query visibility, and physical purge.

## 5. Configuring Retention Policies at the Destination Storage System

The Collector exports telemetry to backends via pipelines; the backend ingests and stores the data. Retention must be configured in the destination's storage/database or control plane.

### 5.1. Defining Application Scope

Retention may be applied at scopes such as:

- Entire cluster or project.
- Tenant/account.
- Dataset/index/table/bucket.
- Signal: traces, metrics, or logs.
- Environment: development, staging, production.
- Data class or event group.
- Namespace/service if supported by backend policies.

Choose a scope granular enough to separate data with differing requirements, while avoiding thousands of unmanageable policies. If a backend supports TTL only per dataset, route telemetry from the Collector to separate datasets based on normalized Resource attributes.

### 5.2. Using Resource Attributes as Routing Metadata

Commonly useful Resource attributes:

- `service.name`
- `service.version`
- `deployment.environment.name`
- `cloud.region`
- `k8s.cluster.name`
- `k8s.namespace.name`

Use a tenant identifier only when a multi-tenant model is clearly designed and the backend enforces tenant boundaries. Never put emails, customer names, account secrets, or user IDs into Resource just for filtering convenience.

Resource metadata may be mapped to labels/tags/index fields. That affects cardinality, index size, and access permissions; verify backend mapping rather than assuming every Resource attribute becomes a queryable field.

### 5.3. Example Policy per Signal

The table below is a template for operations teams to populate and approve, not default timeframes:

| Signal/Dataset | Purpose | Hot Retention | Archive/Rollup | Deletion Condition |
|---|---|---|---|---|
| Operational traces | Request and latency investigation | SRE-approved duration | Archive only if long-term investigation is required | TTL expiry, barring valid holds |
| Error/critical traces | Major incident investigation | May exceed normal traces if backend supports classification | Controlled archive if required | Separate TTL expiry and legal hold release |
| Raw metrics | Alerting and detailed investigation | Per needed resolution | Rollup into longer intervals | Raw TTL expiry |
| Aggregated metrics | Trend analysis | Full hot index may be unnecessary | Retained longer per purpose | Aggregate expiration |
| Application logs | Debugging and operations | Per class and log level | Archive if required | TTL and purge procedure |
| Security/audit logs | Investigation and auditing | Per security policy | Tamper-evident archive if needed | Policy expiry and legal hold release |

Never pick day counts by guesswork. Data owners must balance incident detection latency, investigation windows, audit obligations, sensitivity, and cost.

### 5.4. Example Prometheus Retention Configuration

Prometheus local TSDB supports time-based and size-based retention. In current Prometheus configurations, this can be declared under `storage.tsdb.retention`:

```yaml
storage:
  tsdb:
    retention:
      time: 30d
      size: 80GB
```

This is an illustrative example for Prometheus local storage only. If neither time nor size is set, default retention time is 15 days. When both are configured, whichever condition is reached first triggers deletion of old blocks. Disk sizing must leave headroom for the WAL, head chunks, and compaction; never provision a volume equal exactly to the retention size. Legacy command-line flags for time/size retention have been deprecated in favor of config file settings; verify documentation for your Prometheus version before applying.

Prometheus local storage is single-node storage and does not inherently provide replication/cluster durability. If long-term storage or HA is needed, design dedicated remote storage/backends. Do not apply this Prometheus example to trace/log backends.

## 6. Backup, Restore, and Retention Are Three Interrelated Policies

Backups aid recovery when storage fails or data is accidentally deleted. Retention defines how long data may remain in active systems. Restore brings data back from backups. All three must align:

- Backups must not be retained indefinitely after original data expires.
- Restores must not accidentally resurrect legally deleted data.
- Snapshots/replicas may hold old copies after the primary hits TTL.
- Archives may have separate durations yet still fall under the same data governance.
- Backup encryption keys and restore permissions also require management.

### 6.1. Backup Retention

Define separately:

- Snapshot/backup frequency.
- Number of full/incremental backups retained.
- Locations and regions where backups are stored.
- Encryption level and access permissions.
- Backup expiration window.
- Recovery Time Objective (RTO) and Recovery Point Objective (RPO).
- How deletion requests are excluded or re-applied after restore.

Never treat snapshots as queryable archives without a restore/index procedure. Conversely, queryable archives still require retention, access controls, and deletion policies.

### 6.2. Restore and Deletion Ledger

If a subject/tenant has been deleted while old backups still exist, a restore can bring that data back. One way to manage this is maintaining a controlled deletion ledger: a list of deletion requests, data scope, timestamps, processed systems, and backup states. After a restore, re-run necessary purge/TTL operations before reopening data to users.

The deletion ledger is also sensitive data requiring protection. Store only minimal identifiers and status needed for execution, restrict access, and never turn the ledger into a duplicate holding full deleted records.

### 6.3. Replicas and Disaster Recovery

Replication aids availability, but does not automatically isolate copies from deletions—or guarantee immediate deletion everywhere. A delete may replicate to all replicas, while old snapshots may linger. Clarify:

- Are replicas synchronous or asynchronous?
- Is retention enforced at the primary, shard, or individual object store?
- Are snapshots deleted/expired under the same policy?
- Does the DR region cross residency boundaries?
- After failover, do retention jobs continue running?

## 7. Deleting Data Across All Copies

A deletion request does not end when queries stop returning records. Data may still exist in:

- Raw data tables/chunks.
- Inverted indexes, search indexes, and metadata indexes.
- Replicas, shards, and read replicas.
- Query caches, materialized views, and rollups.
- Object storage archives.
- Backups, snapshots, and disaster recovery copies.
- Export files, data lakes, SIEMs, or downstream systems.
- Persistent queues in the Collector or message brokers.
- Developer laptops, incident attachments, and exported reports.

### 7.1. Scoping Deletion

Before deleting, determine:

1. Relevant subject/tenant/service or data class.
2. Time range and timezone.
3. Searchable Trace IDs, log IDs, metric dimensions, or identifiers.
4. Datasets/indexes/buckets and all downstream copies.
5. Backups/snapshots covering the same time range.
6. Whether a valid legal hold, audit, or incident investigation requires preserving the data.

Telemetry is typically optimized for queries by time and dimensions, and not every record carries a stable user identifier. If subject-based deletion is required, design suitable identifiers upfront without creating high-cardinality metric labels solely to support deletion.

### 7.2. Logical Delete vs. Physical Purge

Workflows should track explicit states:

- Requested: request recorded.
- Scoped: datasets, timeframes, and copies identified.
- Blocked/held: retained under valid approval workflow.
- Logical delete: data no longer visible in normal queries.
- Physical purge: data removed from storage/indexes/replicas per system capabilities.
- Backup expiry: backup copies reached end-of-life or processed per policy.
- Verified: evidence gathered from all in-scope systems.

Never mark a deletion as "complete" merely after running one delete command on the primary without checking indexes, replicas, and backup policies.

### 7.3. Late-Arriving Telemetry and Replay

Data can arrive late due to SDK batching, Collector retries, persistent queues, or message brokers. If a record was deleted while an older copy sat in a queue, it can be re-sent once the backend recovers. Deletion policies must consider:

- Is ingestion blocked for deleted tenants/subjects?
- Is stale data filtered by event timestamp?
- Are matching backlogs cleared from queues/brokers?
- Is there a replay-prevention or quarantine mechanism before writing to the backend?
- Is TTL based on event time or ingestion time?

Without replay controls, deleted data can reappear. Retention jobs must coordinate with ingestion policies and the deletion ledger.

## 8. Storage Access Control and Auditing

Retention does not reduce risk if anyone can read and export sensitive data. Backends need:

- RBAC by role and tenant.
- Separation of query, export, delete, and retention-change permissions.
- Least privilege for service accounts, dashboards, and automation.
- MFA/SSO for administrative privileges where supported by the platform.
- Audit logs for sensitive queries, bulk exports, policy changes, and delete actions.
- Limits on broad queries, bulk exports, and API tokens.
- Temporary privilege elevation procedures for incident responders.

Example role permissions:

| Role | Appropriate Permissions |
|---|---|
| Application developer | View telemetry for assigned services/environments |
| On-call engineer | Query traces/logs for incidents within scope |
| Platform operator | Manage pipelines and exporters, without default read access to all payloads |
| Storage administrator | Manage clusters, capacity, backups, and retention |
| Security auditor | View audit/policy evidence within scope |
| Data export operator | Export upon approval with auditing |

Permission to alter retention can cause data to be deleted prematurely or retained too long. Separate this permission from standard query permissions and record approvers.

## 9. Encryption, Tenant Isolation, and Data Residency

### 9.1. Encryption in Transit

The Collector sends data to backends over TLS/mTLS across untrusted networks. Manage CAs, certificate rotation, authentication, and secrets across their lifecycles. Never disable certificate validation just to resolve connection errors.

### 9.2. Encryption at Rest

Storage backends must encrypt volumes/databases/object storage per platform capabilities. Clarify:

- Who manages encryption keys?
- How keys are rotated and revoked?
- Whether snapshots/backups use the same encryption mechanism?
- Whether keys can be scoped by tenant or data class?
- Recovery procedures if keys are lost or expired?

### 9.3. Tenant Isolation

In multi-team or multi-customer environments, isolate tenants using backend-supported mechanisms such as accounts/projects/datasets/indexes/namespaces and RBAC. Never rely solely on a tenant label without enforcement in the query/storage layer.

Test that users of tenant A cannot query, export, or delete tenant B's data. Check dashboard variables, API tokens, alert rules, and archive access as well.

### 9.4. Data Residency

Telemetry can contain details about users, infrastructure, request paths, or system behavior. When backends replicate across regions or use SaaS, determine where primary data, replicas, backups, support bundles, and disaster recovery copies reside. Routing telemetry to an endpoint near the application does not guarantee data never leaves the region.

## 10. Using SaaS vs. Self-Hosting Backends

### 10.1. SaaS Backends

Vendors typically operate storage infrastructure, replication, platform encryption, and some backups. Customers still must:

- Select retention plans/settings matching their purpose.
- Verify actual TTLs for traces, metrics, logs, and archives.
- Configure tenants, RBAC, SSO, and auditing.
- Verify export APIs, deletion workflows, and backup expiration.
- Determine data residency, subprocessors, and contractual deletion timeframes.
- Minimize sensitive data before sending.

Never rely solely on marketing claims like "secure" or "compliant"; verify actual configurations and service agreements governing your tenant.

### 10.2. Self-Hosted Backends

The organization operates all or most of the stack:

- Database/cluster lifecycle and patching.
- Disks, object storage, capacity, compaction, and retention jobs.
- Backups, restores, replication, and disaster recovery.
- Encryption keys, RBAC, auditing, and tenant isolation.
- Monitoring of storage and deletion jobs.
- Incident response when data is leaked, lost, or not deleted on schedule.

Self-hosting offers deeper control at the cost of higher operational burden. Choose the model based on team capability, control requirements, and total lifecycle cost.

## 11. Designing a Retention Matrix

Each dataset should have a reviewable policy record. Template:

| Field | Information to Record |
|---|---|
| Dataset/signal | traces, metrics, logs, or archive |
| Data owner | Business-accountable team |
| Storage owner | Backend-managing team |
| Purpose | Investigation, SLO, audit, capacity, or other purpose |
| Data classification | Public/Internal/Confidential/Restricted per organizational taxonomy |
| Source and route | SDK, Collector pipeline, exporter, and destination |
| Retention basis | Event time, ingestion time, or other timestamp |
| Hot retention | Duration in fast query tier |
| Archive/rollup | Whether tiered or downsampled |
| Maximum retention | Final upper bound including archives |
| Access groups | Roles/tenants allowed to query/export |
| Deletion workflow | TTL, API delete, purge, backup expiry |
| Residency | Regions, replicas, and backup locations |
| Evidence | Dashboards, audits, job status, and test reports |
| Review date | Policy review schedule |

### 11.1. Illustrative Matrix Example

| Dataset | Purpose | Hot | Archive | Access | Owner |
|---|---|---|---|---|---|
| Production traces | Incident and latency investigation | SRE-approved timeframe | Only when long-term investigation required | On-call, service team | Observability |
| Production application logs | Debugging and operations | Per class and log level | Per approved policy | Service team, on-call | Application + platform |
| Security audit logs | Investigation and auditing | Per security policy | Tamper-evident archive if needed | Security/auditor | Security |
| Raw infrastructure metrics | Alerting and capacity | High resolution over operational window | May downsample | SRE/platform | Infrastructure |
| Aggregated business metrics | Business trends | Per dashboard needs | May retain longer than raw | Business roles | Data owner |

This is an illustrative template without hardcoded day counts. Organizations must determine concrete durations from purpose, applicable laws/regulations, contracts, and operational needs.

### 11.2. Change Approval Mechanism

A retention change should document:

1. Rationale and affected datasets.
2. Data owner and storage owner.
3. Impact on incident investigation, audits, and cost.
4. Migration/rollup/archive plan if applicable.
5. How existing data is handled when shortening retention.
6. How enforcement of the new policy will be verified.
7. Rollback/mitigation in case of accidental deletion.

Shortening retention can delete historical data; extending retention increases risk and cost. Both require change control.

## 12. Testing Retention and Deletion

Do not read configuration alone and conclude policies are working. Test end-to-end:

### 12.1. Sentinel Records

Generate test data with unique markers per signal:

- Trace with a test-marker span attribute.
- Log record with a test-marker body/attribute.
- Metric series with a low-cardinality test label.

Record event timestamp, ingestion time, tenant, dataset, and backend query results. Use markers containing no PII or secrets.

### 12.2. Expiration Testing

1. Configure a short retention period in a test environment.
2. Send data before and after the boundary timestamp.
3. Confirm query visibility over time.
4. Wait for the backend's actual TTL/compaction cycle.
5. Inspect indexes, raw stores, archives, and replicas using admin tools.
6. Record the lag between logical expiration and physical purge.

Never assume TTL runs instantaneously. Some systems execute background cleanup by block/partition or compaction schedules.

### 12.3. Backup and Restore Testing

1. Create a snapshot containing test markers.
2. Delete the marker from primary storage per policy.
3. Restore the snapshot into an isolated environment.
4. Verify the deletion ledger or purge workflow runs before reopening data.
5. Confirm the marker does not appear in normal access paths after restore.

### 12.4. Tenant Isolation Testing

Create two test tenants with distinct markers. Using a role belonging to tenant A, attempt to query/export/delete tenant B's data; attempts must be denied. Test APIs, dashboards, and archive storage alike.

### 12.5. Late Data and Replay Testing

Push a record with an old event timestamp through queues/replay after the retention policy has run. Confirm the backend enforces the right TTL basis and deletion rules. If data belongs to a deleted subject, verify whether ingestion filters/quarantines prevent it from reappearing.

## 13. Monitoring and Operational Evidence

Backend and platform owners should monitor:

- Raw/index/archive volume by signal and tenant.
- Ingestion rate and storage growth.
- Retention job success/failure and cleanup duration.
- Data past expiration yet unpurged.
- Backup age, backup expiration, and restore test results.
- Delete requests: pending, blocked, completed, failed.
- Copy/region counts and replication lag.
- RBAC changes, query/export audits, and admin operations.
- Collector exporter failures, queue backlogs, and persistent queue disk usage.

A running Collector or an exporter returning success does not prove data was durably stored and queryable at the destination. Verify data arrives, is queryable within retention, and disappears once policy expires. Collector internal telemetry observes intake/export paths, whereas backend metrics/audits prove storage and retention operate properly.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using one retention for all signals | Sensitive logs kept too long; historical metrics deleted too soon | Separate policies by signal, data class, and purpose |
| Thinking the Collector controls backend retention | Data lingers in destination storage | Configure TTL/retention at the backend |
| Thinking sampling is deletion | Exported data remains until TTL/deletion | Manage sampling and retention separately |
| Thinking backups follow primary TTL | Snapshots can retain data longer | Establish backup lifecycles and deletion workflows |
| Deleting only the primary index | Copies remain in replicas/archives/caches | Maintain deletion inventory and verify purges |
| Using event time without controlling late arrivals | Old data can be re-ingested | Define TTL basis, replay filters, and deletion ledger |
| Not separating query and delete permissions | Users may delete or export outside their duties | Enforce RBAC/least privilege and auditing |
| Attaching PII to metric labels | Cardinality and sensitive-data surface grow | Apply data minimization and label allowlists |
| Using `service.name` as the sole tenant boundary | Tenant isolation is not enforced at storage | Use backend tenant controls and RBAC |
| Not testing restores | Deleted data can return | Test deletion ledger after restores |
| Not monitoring retention jobs | TTL can silently stop running | Alert on job failures and stale expired data |
| Treating archiving as deleting raw data | Raw/index/backup copies still remain | Clearly define archiving, purging, and maximum retention |

## 15. Adoption Workflow in the Java/Spring Boot Module

1. **Inventory telemetry:** list Resource attributes, span attributes/events, metric dimensions, and log fields emitted by applications.
2. **Classify data:** identify operational data, secrets, PII, or restricted data.
3. **Define purpose:** clarify which investigation, SLO, audit, or analytics goal each dataset serves.
4. **Choose sampling/minimization:** strip unnecessary data at the source; never use retention to compensate for over-collection.
5. **Design Collector routes:** split signals or data classes to appropriate destinations when backends require differing policies.
6. **Evaluate backends:** verify TTL, indexes, backups, deletion, RBAC, residency, and operational APIs.
7. **Document retention matrix:** owners, scopes, clock basis, hot/archive/max retention, and deletion workflows.
8. **Configure storage:** set TTL/retention/compaction/rollups at destinations and matching backup lifecycles.
9. **Secure access:** TLS/mTLS, encryption at rest, tenant isolation, RBAC, and auditing.
10. **Test:** sentinel expiry, deletion, late data, replay, restore, and tenant isolation.
11. **Monitor:** retention jobs, storage growth, delete backlogs, and query/export access.
12. **Review periodically:** revisit when adding services, attributes, tenants, backends, or when data requirements change.

## 16. Self-Assessment Checklist

- [ ] I can explain how retention differs from sampling, queues, retries, backups, and archives.
- [ ] I know OpenTelemetry does not prescribe a uniform TTL across all backends.
- [ ] I have identified owners for applications, Collector, storage, security, and consumers.
- [ ] I maintain separate retention for traces, metrics, and logs.
- [ ] I have defined the TTL clock basis: event time, ingestion time, or another milestone.
- [ ] I know raw data, indexes, rollups, archives, and backups each have separate lifecycles.
- [ ] I configure TTLs in the destination storage system itself.
- [ ] I have RBAC, tenant isolation, encryption, and auditing in place.
- [ ] I have a deletion process covering replicas, caches, archives, and backups.
- [ ] I control late arrivals/replays so deleted data does not reappear.
- [ ] I test retention expiry, restores, and deletions.
- [ ] I maintain operational evidence for retention jobs and purges.

## Conclusion

Telemetry retention policies are a shared responsibility across data-producing teams, Collector/platform teams, backend owners, and data governance teams. Applications must minimize and classify data right at the source; the Collector protects, processes, and routes per pipeline; the destination storage system owns TTL/retention, indexes, archives, backups, access control, and deletion. Traces, metrics, and logs have distinct profiles and require policies tailored by signal and purpose. Backups, replicas, caches, and queues also carry their own lifecycles; deleting from primary storage does not guarantee purging every copy. Build a retention matrix with owners, configure policies at the destination, test expiry/restore/replay, and maintain evidence proving data is retained for the right duration and purged within the right scope.

## References

- [OpenTelemetry — Handling sensitive data](https://opentelemetry.io/docs/security/handling-sensitive-data/)
- [OpenTelemetry — Collector architecture](https://opentelemetry.io/docs/collector/architecture/)
- [OpenTelemetry — Collector security](https://opentelemetry.io/docs/security/)
- [OpenTelemetry — Collector internal telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)
- [Prometheus — Storage and retention](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Configuration and retention settings](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)