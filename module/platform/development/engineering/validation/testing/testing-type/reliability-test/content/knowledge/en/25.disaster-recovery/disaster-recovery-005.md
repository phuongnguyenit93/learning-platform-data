# Order of Bringing Components Back Online

## Lesson Objectives

In reliability testing (`VALIDATION_TESTING_TYPE_RELIABILITY_TEST`), a system after a disaster cannot be considered restored merely because servers have booted or every container is in a running state. Components typically depend on each other: networking and DNS are needed before services connect; identity systems and secrets must be ready before applications authenticate; storage and databases must be restored before services read/write data; message brokers need proper state and offsets before consumers process events; finally, ingress and workers open in phases.

This lesson guides how to determine and test the order of bringing components back online after a widespread outage. The focus is on building a dependency graph, identifying foundational layers and core services, selecting compatible recovery points, setting gates for each phase, controlling traffic and background processing, and proving business journeys have recovered within RTO/RPO.

After this lesson, you will be able to:

- Map dependencies across infrastructure, control plane, data, shared platform, and applications.
- Identify components that must recover first, components that can recover in parallel, and components to defer.
- Build a verifiable recovery dependency graph and startup order.
- Distinguish among process running, service ready, data consistent, and business service restored.
- Place recovery gates before opening traffic, consumers, schedulers, or external integrations.
- Avoid split-brain, out-of-order replay, event storms, stale caches, and duplicate side effects.
- Design test scenarios for recovery ordering, failover, and failback.
- Measure RTO/RPO per service and across full business journeys, retaining recovery evidence.

## 1. Why does recovery order determine the outcome?

A distributed system has multiple dependency layers. If a component is brought online before its dependencies are ready, it may fail to start, write data to the wrong source, process events out of order, or generate heavy load on a recovering service.

For example, after a deployment region is lost:

- An application may start yet fail to resolve the database DNS.
- A database may run while volumes are improperly attached or recovery logs have not finished replaying.
- A message broker may accept connections while topics, partitions, or offsets have not been restored.
- Consumers may run before the database and broker reach the same recovery point, causing duplicate or missed writes.
- Ingress may open traffic when only a fraction of replicas are ready.
- Schedulers may fire hours of overdue jobs, creating bursts that overload the system.
- Caches may hold pre-disaster data and overwrite or mask newly restored state.
- Payment or notification services may execute side effects again if unknown transactions are not reconciled.

Therefore, recovery order is not merely a list of startup commands. It is an orchestration plan for state, data, traffic, and side effects governed by dependency conditions.

### 1.1 Four states not to confuse

| State | Meaning | Evidence |
|---|---|---|
| Process running | Process or container is running | Process status, container state |
| Service ready | Service can accept defined request types | Readiness probes, dependency checks |
| Data consistent | Data restored to recovery point and passed checks | WAL/LSN, manifest, checksums, consistency checks |
| Business service restored | Business journey executes accurately and meets service criteria | Smoke tests, SLIs/SLOs, transaction reconciliation |

A service can be running without being ready. A database can be ready for read connections without being allowed to accept writes. A broker can accept producers while consumers must stay paused. An application can return passing health checks while placing an order still cannot complete. The DR plan must specify which states allow advancing and what evidence authorizes transition.

### 1.2 Objectives of recovery ordering

A good order should achieve:

- Recover foundational dependencies before the components that need them.
- Preserve data and avoid writing to two sources of truth simultaneously.
- Select compatible recovery points for databases, object storage, brokers, and related components.
- Limit load while the system has not yet reached full capacity.
- Open priority journeys first, then open auxiliary features.
- Allow inspection and stopping at each recovery gate.
- Meet RTO while preserving RPO and business correctness.

The order must reflect actual architecture. No single fixed sequence fits every system; the dependency graph and recovery conditions drive the decision.

## 2. Mapping components and the dependency graph

Before determining order, list the components and relationships needed for them to operate.

A system typically has the following groups:

| Group | Typical components | Role in recovery |
|---|---|---|
| Foundation infrastructure | Compute, storage, network, firewalls, load balancers | Provide resources and connectivity |
| Control plane | Cluster control plane, orchestration, service discovery | Schedule workloads and locate services |
| Network naming | DNS, routing, certificates, ingress network | Enable components to find and authenticate each other |
| Identity and access | IAM, identity provider, KMS, secrets | Grant access and decrypt data |
| Data foundation | Persistent volumes, databases, object storage | Restore primary data sources |
| Messaging | Message brokers, event logs, schema registry | Restore event streams and processing positions |
| Shared platform | Config service, API gateway, observability, feature flags | Provide shared capabilities |
| Core application | Authentication-facing APIs, order, account, inventory | Restore core business journeys |
| Derived services | Search, cache, analytics, recommendations | Rebuild or synchronize derived data |
| Background processing | Consumers, workers, schedulers, batch jobs | Resume asynchronous work |
| External integrations | Payment, shipping, email, partner APIs | Synchronize with external systems |
| User entry points | Public DNS, CDN, ingress, web/mobile backend | Route users into ready services |

### 2.1 Drawing dependency relationships

A dependency graph shows which components another component needs before it can recover safely. Arrows point from prerequisites to dependent components.

Example:

~~~mermaid
flowchart TD
    A[Compute, network, storage] --> B[Cluster control plane]
    A --> C[DNS, routing, certificates]
    B --> D[Secrets and identity]
    C --> D
    A --> E[Persistent volumes]
    D --> F[Database recovery]
    E --> F
    D --> G[Object storage recovery]
    F --> H[Message broker and event state]
    G --> I[Core application services]
    F --> I
    H --> I
    C --> I
    I --> J[Search and cache rebuild]
    H --> K[Consumers and background workers]
    I --> K
    I --> L[Ingress and user traffic]
    J --> L
    K --> M[Full business processing]
~~~

This is a simple example. Real systems may have multiple parallel branches, cyclic dependencies, or shared components. Define exact prerequisites rather than simply writing “start A before B.”

### 2.2 Classifying dependencies

Relationships can be divided into types:

- **Hard dependency:** a component cannot operate properly if the dependency is unready. For example, the order service needs the database to read/write order state.
- **Readiness dependency:** a process can run, yet must not accept traffic until the dependency meets conditions.
- **Soft dependency:** features can degrade or use fallbacks when the dependency is missing. For example, a recommendation service is not mandatory for placing an order.
- **Recovery dependency:** required for recovery actions though not necessarily for normal operation. For example, a backup catalog or key management supporting restores.
- **Operational dependency:** needed for safe observation and coordination, such as monitoring, log collection, alerting, and access control.
- **External dependency:** outside direct control and requires status checks before enabling integrations.

Do not turn every dependency into a hard dependency. Doing so can block the entire system behind a minor feature. Conversely, classifying a mandatory dependency as soft can let applications start and corrupt data.

### 2.3 Recording readiness conditions

For each component, explicitly record:

- mandatory dependencies;
- target state to reach;
- data or checkpoints to verify;
- health/readiness checks;
- initial maximum load;
- actions when a gate fails;
- authorized personnel or roles to confirm.

For example, a database does not merely need a running process. Conditions may include right volume identity, recovery completed, WAL replayed to selected marker, no abnormal recovery state, read/write probes passing, and replication policy satisfied.

## 3. Setting priorities and recovery tiers

Not every component carries the same priority. Choose order based on business value, technical dependencies, RTO/RPO, and recoverability.

### 3.1 Classification by tier

A reference model:

| Tier | Objective | Examples |
|---|---|---|
| Tier 0 — Recovery foundation | Enable orchestration and recovery of other layers | Network, storage access, identity, KMS, control plane, DNS |
| Tier 1 — Data and transaction core | Restore sources of truth and transaction recording | Databases, object storage, transaction logs, broker state |
| Tier 2 — Critical business path | Restore essential journeys | Account, order, inventory, payment orchestration |
| Tier 3 — Shared and derived services | Restore auxiliary or rebuildable capabilities | Search, cache, analytics, reporting |
| Tier 4 — Deferred processing and integrations | Resume background work and non-essential features | Bulk consumers, schedulers, email, batch, partner sync |

Tiers are not an absolute startup order. A system may need observability from Tier 0 to monitor database recovery, even if the observability service partly depends on a database. Restore minimal independent observability before risky operations.

### 3.2 Prioritizing by business journey

Identify critical journeys and the minimal components needed to complete them.

Examples:

| Journey | Mandatory dependencies | Can be deferred |
|---|---|---|
| Login | DNS, identity, account store, secrets | Analytics, recommendations |
| Account lookup | Identity, valid database/replica | Search index if an alternate read path exists |
| Create order | Identity, inventory, order database, payment per policy | Email, analytics, recommendations |
| Search | Search index and synchronized data source | Reporting |
| Send reports | Data warehouse, batch workers | Public customer ingress |

This allows restoring a valuable subset of functions before the entire platform is ready. However, declare functions available only after that journey's data and dependencies pass recovery gates.

### 3.3 How RTO/RPO affect ordering

Components with short RTOs or those acting as prerequisites for many services must be prioritized in the plan. Components with strict RPOs need recovery points selected and data verified before opening consumers or new writes.

A service may start early while held read-only if reconciliation is needed. This can satisfy lookup targets while not yet satisfying write targets. RTO should be defined per capability and journey, not just as a single global state.

## 4. Recovering the infrastructure and control plane layer

The foundational layer provides resources and orchestration. If this layer is unstable, upper services may repeatedly restart, be rescheduled, or lose connectivity.

### 4.1 Compute, network, and storage

Verify before deploying workloads:

- compute capacity suffices for recovery workloads and headroom;
- network routes, firewalls, subnets, and security policies are right;
- persistent volumes are attached to the right nodes or zones;
- volume identities and filesystem mounts are valid;
- storage classes, encryption, and key access are ready;
- clock synchronization is reliable enough for certificates, tokens, and log correlation;
- internal DNS resolves service names;
- required endpoints do not point back to the failed old site.

Do not open public traffic simply because network links are up. Verify paths reach the right recovery zone and confirm no write paths remain to the old primary.

### 4.2 Cluster control plane and orchestration

The control plane must be stable enough for scheduling, service discovery, and health checks to work. Verify:

- API/control plane is ready;
- nodes are eligible to run workloads;
- persistent volume claims bind cleanly;
- network plugins and service routing work;
- admission policies and secret mounting work;
- autoscaling does not spawn excessive workloads while capacity is constrained;
- workloads are not stuck in restart loops due to unready prerequisites.

For multi-cluster or multi-region systems, verify the target cluster has the right configuration and version before restoring applications.

### 4.3 DNS, certificates, and routing

DNS and certificates are frequently overlooked in DR because applications may keep running while clients fail to connect or verify TLS.

Check:

- zones and records are restored properly;
- DNS TTLs and caches are factored into switchover duration;
- internal service discovery points to recovery endpoints;
- certificates are valid and SANs match hostnames;
- chains and private keys are loaded properly;
- routes, ingress, and load balancer health checks target the right backends;
- no records still point mistakenly to the old primary.

DNS propagation can take time after changes. The plan must specify when redirection occurs and how to verify clients actually connect to the recovery site.

## 5. Restoring identity, secrets, and access permissions

Services may fail to read backups without encryption keys, or fail to connect to databases if secrets and certificates have not been restored.

Before restoring data and applications, verify:

- identity provider or administrative authentication mechanism;
- KMS/HSM and key versions needed to decrypt backups;
- secrets for databases, brokers, and applications;
- service accounts and workload identities;
- permissions to access storage and backup repositories;
- certificates, token signing keys, and rotation state;
- audit logs for recovery operations.

Do not swap keys or secrets arbitrarily during a restore. Mismatched key versions can prevent backup decryption; inconsistent token signing keys can invalidate issued sessions or tokens.

Emergency access design needs controls and audit logging. Break-glass privileges should be tested in drills to ensure operators can recover when ordinary identity services are also impacted.

## 6. Restoring storage and primary data sources

The data foundation usually determines whether business journeys can reopen. Before starting dependent services, verify data sources and recovery points.

### 6.1 Verifying volumes and backup artifacts

- Volumes attached to the right devices and zones.
- Filesystems not in an error or unexpected read-only state.
- Backup artifacts complete with valid checksums.
- Manifests and encryption keys available.
- Database and schema versions compatible.
- Transaction logs/WAL continuous up to the recovery point.
- Snapshots belong to a recovery set compatible with object storage and brokers if needed.

Do not restore multiple incompatible backups and hope applications self-synchronize. Select a recovery set with a clear manifest or replay rules.

### 6.2 Restoring the database

A reference sequence:

1. Block applications and consumers from writing to the database.
2. Select base backup and recovery point per RPO.
3. Restore data files and transaction logs.
4. Replay WAL/logs using engine mechanisms.
5. Verify recovery completion and expected database state.
6. Check schema, constraints, indexes, and consistency.
7. Verify replication or decide which node is authoritative.
8. Run bounded read/write probes.
9. Open access to required services only after the gate passes.

The database can be brought up read-only first to inspect data. Enable writes only after ruling out that the old primary still accepts writes or that data still needs reconciliation.

### 6.3 Restoring object storage and files

If the database references objects, corresponding object versions and metadata must be restored. Check object keys, version IDs, checksums, retention, and access permissions. Do not open services to users if mandatory objects for restored journeys are not yet ready.

### 6.4 Selecting the authoritative source and preventing split-brain

When the old primary might still be alive, fence or isolate it before allowing the recovery site to accept writes. If two sites accept writes simultaneously, data can diverge and become hard to merge.

Evidence required:

- the old primary is blocked from accepting writes;
- leases, quorum, or leader election mechanisms pick only one source;
- write endpoints point to the right primary;
- replicas and consumers cannot independently elect multiple leaders;
- DNS and routing do not distribute writes across both sites.

Do not consider failover complete just because the new endpoint responds. Verify data-source ownership and fencing.

## 7. Restoring message brokers and event state

Message brokers are typically prerequisites for services producing or consuming events. However, broker readiness does not mean consumers are allowed to run immediately.

Before opening the broker:

- verify cluster metadata, topics, partitions, and replication;
- restore appropriate event logs or backups;
- identify offsets and watermarks for each consumer group;
- verify schema registry and schema versions;
- confirm retention is sufficient to replay needed events;
- identify dead-letter queues and retry topics;
- check producer/consumer ACLs and credentials.

### 7.1 Restoring the broker before consumers

Start the broker and verify metadata first. Next, restore necessary producers/consumers in a stopped or paused state. Enable consumers only when databases and related data sources are ready at a compatible recovery point.

If consumers run too early, they can:

- write to a database that has not finished recovery;
- read events newer than the database recovery point;
- reprocess already-committed events;
- emit side effects to external systems before internal transactions are reconciled.

### 7.2 Determining offsets and replay strategy

Offsets may need to start from a recorded checkpoint or an earlier position to replay. Decisions must rely on database state, event archives, inbox/outbox, and idempotency.

For each consumer group, record:

- chosen offset or watermark;
- events already processed before the incident;
- events requiring replay;
- deduplication rules;
- partition or key ordering requirements to preserve;
- expected backlog volume;
- safe consumption rate.

Do not set all consumers to earliest or latest offsets without analyzing business impact. Events can be lost or duplicate side effects created.

## 8. Restoring shared platform and observability

Several shared services are needed for applications to recover properly:

- config service and feature flags;
- service discovery;
- API gateway;
- schema registry;
- secrets/config distribution;
- logging, metrics, tracing, and alerting;
- job orchestration;
- artifact/container registry.

Restore minimal observability before opening components with side effects. Without logs, metrics, or traces, operators struggle to see whether consumers are replaying, databases are lagging, or requests are retrying.

Observability may have its own dependencies. For instance, dashboards may rely on databases or object storage. Maintain a minimal independent observation path: logs shipped outside the impacted zone, metrics scraped from the control plane, or an independent alerting channel.

Configs and feature flags must be verified per environment. Do not accidentally apply old production configs pointing to the lost primary or inadvertently enable all consumers at once.

## 9. Restoring core application services

Once infrastructure, identity, data foundation, and messaging pass required gates, bring core business services into operation.

### 9.1 Starting by dependency graph

A reference order:

1. Internal authentication services and account lookup.
2. Source-of-truth data services such as inventory, customer, and order.
3. Transaction orchestration services.
4. Payment services or provider adapters.
5. APIs serving core journeys.
6. Search/read models and caches once synchronized or with clear fallbacks.

Actual order must follow the dependency graph. If the order service needs inventory and the payment adapter, both dependencies must be ready or have an approved degraded policy before the order service accepts requests.

### 9.2 Application readiness gates

Readiness should not check only processes or ports. It may include:

- configuration loaded properly;
- secrets and certificates valid;
- database reachable with valid schema;
- mandatory dependencies returning valid responses;
- migrations or startup tasks completed;
- message producers able to write if the journey requires it;
- recovery state no longer locked;
- initial capacity matching opened traffic.

It is not always necessary to call every dependency in every readiness probe. Deep probes can generate load and cause a slow dependency to mark every pod unready at once. Distinguish startup, liveness, and readiness, choosing stable checks with short timeouts.

### 9.3 Opening traffic in waves

Once core services are ready, do not open full traffic immediately. Steps can include:

1. Run internal synthetic transactions.
2. Open traffic to a small user group or percentage.
3. Monitor error rate, latency, database load, and queues.
4. Gradually increase percentage if gates keep passing.
5. Halt ramp-up or roll back routing if metrics cross thresholds.

Traffic ramping avoids heavy load spikes while caches are cold, replicas are catching up, or connection pools have just initialized.

## 10. Restoring caches, search, and read models

Caches, search indexes, and read models are typically derived data. They can be restored from snapshots or rebuilt from primary sources. Order depends on rebuild time and RTO requirements.

### 10.1 Caches

Do not automatically bring old caches back into service if data might be newer than the restored database. Determine:

- which recovery point the cache snapshot belongs to;
- whether keys carry versions or TTLs;
- whether the cache holds session states or locks;
- whether data can be rebuilt from primary sources;
- whether full or namespace-level invalidation is needed;
- whether warm-up puts heavy load on the database.

For sensitive data like balances or inventory, stale caches can drive wrong decisions. Other read features may open first while writes/orders wait until caches synchronize.

### 10.2 Search indexes and read models

If indexes are derived data, they can be rebuilt from databases and event logs. Before opening search:

- identify the indexed watermark;
- verify schema/mapping;
- compare document counts and checksums/samples;
- replay events from a compatible watermark;
- ensure no documents are newer than the recovery point;
- measure rebuild speed and impact on primary sources.

If rebuilding takes long, open journeys not relying on search first. When search runs in degraded mode, the UI must reflect data limitations.

### 10.3 Analytics and reporting

Analytics are usually not prerequisites for processing transactions. Ingestion or rebuilds can be deferred until the core path stabilizes. However, preserve event archives and watermarks so analytical data is not lost. Prevent batch analytics from competing for I/O with recovering databases.

## 11. Restoring consumers, workers, and schedulers

Background processing can generate heavy load and side effects. Therefore, this group is usually enabled in a controlled manner after core services and data have stabilized.

### 11.1 Consumers

Before enabling consumers:

- target database is ready at a compatible recovery point;
- broker metadata and offsets are verified;
- idempotency/inbox/deduplication works;
- downstream dependencies are ready or have retry policies;
- initial concurrency and rate limits are low;
- dead-letters and poison messages are controlled.

Enable consumer groups one by one by priority. Monitor backlog, oldest message age, processing rate, error rate, and side effects. Increase concurrency in steps rather than turning everything on at once.

### 11.2 Workers and batch jobs

Workers may process files, emails, payments, or data syncs. Check job states before resuming:

- jobs running at incident time;
- jobs that committed yet did not record completion;
- whether jobs can rerun safely or must resume from checkpoints;
- whether stale locks or leases still exist;
- whether already-generated outputs need duplicate checks.

Non-idempotent batches need checkpoints and reconciliation. Do not restart an entire batch from the beginning if it already produced partial side effects.

### 11.3 Schedulers and overdue jobs

After downtime, a scheduler may have many overdue runs. If all execute immediately, the system can suffer a burst.

Define clearly:

- which schedules need catch-up;
- which schedules to skip if overdue;
- which schedules run only once;
- which schedules coalesce multiple missed runs into one;
- concurrency and rate limits;
- priority order;
- backlog limits;
- when normal scheduling resumes.

Do not turn on schedulers at the same time as all consumers if databases and downstreams are still recovering.

## 12. Restoring external integrations

External services may not suffer the same site disaster, yet their transaction states continue changing. For example, a payment provider may have confirmed charges while internal systems were offline.

Before enabling integrations:

- verify endpoints and credentials;
- check quotas and rate limits;
- identify unreconciled external transaction IDs;
- fetch transaction statuses via partner APIs or reports;
- identify webhooks/callbacks already sent and stored;
- ensure idempotency keys and deduplication work;
- start with low traffic.

Do not replay every request lacking a response as if it never happened. A request might have been processed by the provider. Put UNKNOWN transactions through reconciliation before allowing retries to create side effects.

Email, notifications, or analytics can open after the core path. Payment, inventory reservation, and shipping may be higher-priority dependencies depending on the journey.

## 13. Recovery gates and phase transition criteria

Each phase needs an explicit gate. A gate is a condition that must be met before advancing to the next phase.

| Gate | Conditions | Evidence |
|---|---|---|
| G0 — Environment isolated | Old site fenced; recovery zone holds right identity | Routing, leader/quorum, storage identity |
| G1 — Foundation ready | Compute, network, storage, control plane, DNS operational | Health checks and connectivity tests |
| G2 — Access ready | Identity, KMS, secrets, and certificates valid | Auth probes, decrypt tests, audits |
| G3 — Data ready | Database/object store restored to valid recovery set | WAL/LSN, checksums, constraints, manifests |
| G4 — Messaging ready | Broker, topics, schemas, and offsets verified | Broker health, offset manifests |
| G5 — Core services ready | Core services pass readiness and synthetic tests | API probes, transaction tests |
| G6 — Controlled traffic | Traffic ramp meets error/latency/capacity thresholds | SLIs, load, pools, and queues |
| G7 — Background processing ready | Consumers, workers, and schedulers run within budget | Backlog, deduplication, job checkpoints |
| G8 — Business restored | Priority journeys complete accurately | End-to-end transactions, reconciliation, RTO |

Do not bypass gates merely because RTO is running out. If a gate fails, disclose clearly which functions have not recovered and apply degraded mode per policy.

### 13.1 Gate sign-off authority

Specify responsible roles:

- Infrastructure owner signs off on network, compute, and storage.
- Database owner signs off on recovery point and consistency.
- Platform owner signs off on control plane, identity, broker, and observability.
- Application owner signs off on readiness and business journeys.
- Incident commander or authorized delegate signs off on phased traffic opening.

Do not let a single automated health check open the entire system without checking data conditions and side effects.

## 14. Controlling traffic and avoiding recovery-induced overload

Post-disaster, the system may start with cold caches, empty connection pools, replica lag, large backlogs, and downstreams below normal capacity.

Measures to consider:

- open traffic by percentage;
- prioritize critical journeys;
- rate-limit requests;
- limit consumer concurrency;
- enable bulkheads and circuit breakers;
- warm caches under control;
- defer batches and reports;
- apply backpressure as queues grow;
- monitor capacity per node and zone;
- reserve headroom for recovery and reconciliation.

### 14.1 Avoiding retry storms

When a service recovers, many clients may retry simultaneously. Use exponential backoff, jitter, retry budgets, and rate limiting. If `Retry-After` is present, clients must honor it. Do not open circuit breakers or raise concurrency simultaneously when a dependency first recovers.

### 14.2 Avoiding event storms

Consumer backlogs can be massive. Calculate safe consumption rates from database and downstream capacity. Separate topics or priority groups if needed. Track oldest message age, not just total count.

### 14.3 Avoiding cache stampedes

If caches were cleared or expired together, many requests may query the database simultaneously. Use warm-up, request coalescing, TTL jitter, and rate limits on cache misses. Do not let warm-up compete with transaction recovery.

## 15. Testing recovery ordering

A DR test must prove the order is enforced and each gate blocks advancing when conditions are unmet.

### 15.1 Testing unready prerequisites

Choose a prerequisite such as the database or KMS. Keep it unready and start dependent services. Verify:

- services do not accept traffic prematurely;
- readiness accurately reflects the dependency;
- startup retries use backoff;
- no log storms or restart loops occur;
- once the prerequisite is ready, services transition properly;
- no manual steps outside the runbook are needed unless specified.

### 15.2 Testing wrong order

For example, intentionally run consumers before database recovery completes in a test environment. The system must block consumers or reject advancing past the gate. Verify no events are written to a database at the wrong recovery point and no external side effects occur.

Other cases:

- opening ingress before core APIs are ready;
- enabling schedulers before reconciliation finishes;
- starting search before data sources are verified;
- opening producers before broker metadata is ready;
- letting the new site accept writes while the old site is not fenced.

### 15.3 Testing slow component recovery

Slow down one dependency more than expected. Verify independent branches still progress while dependent branches wait at the right gate. Do not let a non-essential component block the whole recovery plan.

### 15.4 Testing failover and split-brain

Simulate connectivity loss between primary and recovery sites. Verify only one node holds write authority. Test leases, quorum, fencing tokens, or leader election per design. Once connectivity returns, verify the old node does not reclaim primary automatically and data is reconciled before rejoining.

### 15.5 Testing phase rollback

If traffic ramp causes error rates or latency to cross thresholds, the plan needs a way to halt ramping or drop back to a restricted state. Test that rollback loses no accepted transactions and does not create two concurrent write endpoints.

## 16. Comprehensive example: recovering an ordering platform at a standby site

Suppose the primary site loses ability to serve. The standby site has database backups, object storage, and a broker. The goal is to restore account lookup and order creation within agreed RTO/RPO limits.

### Phase A — Isolation and foundation

1. Confirm incident and select recovery site.
2. Fence old site to prevent concurrent writes.
3. Check compute, network, firewalls, storage, and cluster control plane.
4. Restore internal DNS, service discovery, and certificates.
5. Restore identity, KMS, and secrets.
6. Start minimal observability to record remote logs and metrics.

**Gate A:** new site has right resources, right volume identities, admin access, and active observability; old site cannot accept writes.

### Phase B — Data and messaging

1. Select recovery set per manifest.
2. Restore database and replay transaction logs to recovery point.
3. Restore object storage by version and checksum.
4. Check constraints, indexes, transaction IDs, and business invariants.
5. Start broker and restore topics, schemas, partitions, and offsets.
6. Keep consumers paused.
7. Verify database and broker share compatible checkpoints.

**Gate B:** source data consistent, broker metadata and offsets verified, unknown transactions listed for reconciliation.

### Phase C — Core services

1. Start account and identity-facing APIs.
2. Start inventory and order services.
3. Start payment adapter while keeping write actions controlled.
4. Run synthetic read and transaction tests internally.
5. Verify orders, inventory, and payment status do not conflict.

**Gate C:** test lookup and order creation journeys meet criteria; no duplicate side effects; API readiness and SLIs meet initial traffic opening thresholds.

### Phase D — Traffic and auxiliary features

1. Route a small percentage of traffic to the recovery site.
2. Monitor latency, error rate, database connections, and queues.
3. Increase traffic at defined steps.
4. Start bounded search rebuild and cache warm-up.
5. Enable priority consumers group by group.
6. Reconcile payments and unknown external transactions.
7. Enable email, analytics, reporting, and schedulers within budget.

**Gate D:** priority journeys stable; backlog shrinks at expected rate; downstreams not overloaded; auxiliary features opened in order with clear status.

### Phase E — Completing recovery

1. Run end-to-end tests for priority journeys.
2. Reconcile transactions before, during, and after the incident.
3. Verify actual RPO/RTO.
4. Verify new backups at the recovery site.
5. Update service status and remaining limitations.
6. Plan separate failback after the primary site is inspected.

Do not automatically fail back as soon as the primary site comes back up. Failback is a separate data and ownership transition requiring synchronization, fencing, and dedicated testing.

## 17. Failback and rejoining the old site

Failback returns workloads to the primary site or shifts the primary source to another site after the incident is resolved. It is not simply reversing the startup order.

Before failback:

- verify the root cause at the old site has been fixed;
- inspect storage, network, control plane, and identity;
- identify new data generated at the recovery site;
- synchronize data back to the target site per procedure;
- verify log positions, replication lag, and consistency;
- determine when to pause or restrict writes;
- prepare fencing and primary authority transfer;
- verify DNS, routing, and caches;
- prepare rollback if gates fail.

After failback, verify only one source accepts writes, consumers do not reprocess completed events, and background tasks resume from valid checkpoints. Measure disruption time and reconcile transactions on both sides.

## 18. Measuring RTO, RPO, and phase evidence

RTO/RPO should be measured at both component and journey levels. A database may meet its RTO while the system still cannot serve because identity or the broker is not ready.

### 18.1 RTO by milestone

Record timestamps for:

- incident detected;
- site switch decided;
- old site fenced;
- infrastructure ready;
- identity/KMS ready;
- database recovery complete;
- broker ready;
- core services ready;
- first traffic opened;
- first business journey succeeded;
- SLIs returned to target thresholds.

Business RTO should be measured until priority journeys meet serving criteria, not merely until processes run or health endpoints return 200.

### 18.2 Data RPO

Record:

- selected recovery point;
- last transaction confirmed before incident;
- last transaction present after restore;
- event offsets and watermarks;
- object versions/checksums;
- transactions needing reconciliation;
- data lost or needing rebuild.

RPO can differ across database, object storage, broker, and external providers. Assess consistency across them as well.

### 18.3 Mandatory evidence

A recovery record should archive:

- dependency graph and recovery plan version;
- list of components, owners, and tiers;
- start/end timestamps of each step;
- recovery gates and sign-offs;
- backup manifests, LSNs, offsets, versions, and watermarks;
- fencing/leader/quorum evidence;
- readiness, health, and synthetic tests;
- traffic ramp, rate limits, and consumer concurrency;
- queue backlogs, oldest age, and retry metrics;
- transaction reconciliation;
- actual RTO/RPO and remaining limitations.

### 18.4 Gate reporting table

| Phase | Start/end | Gate | Evidence | Status |
|---|---|---|---|---|
| Foundation | Timestamp | Network/storage/control plane | Health and volume identity | Pass/Fail |
| Access | Timestamp | Identity/KMS/secrets | Auth/decrypt probes | Pass/Fail |
| Data | Timestamp | Recovery point and consistency | Manifest, LSN, checksum | Pass/Fail |
| Messaging | Timestamp | Topics/offsets/schema | Broker validation | Pass/Fail |
| Core services | Timestamp | Readiness and synthetic flows | API/transaction evidence | Pass/Fail |
| Traffic | Timestamp | Error/latency/capacity | SLIs and traffic ramp | Pass/Fail |
| Background | Timestamp | Replay and backlog | Consumer/job metrics | Pass/Fail |
| Business restored | Timestamp | Journeys meet SLO | E2E and reconciliation | Pass/Fail |

## 19. Common mistakes

- **Starting every component simultaneously:** unready dependencies cause restart loops, retry storms, and bad data. Use a dependency graph and recovery gates.
- **Treating process running as recovery:** processes may not be able to read data or reach business readiness. Check layer by layer.
- **Opening ingress before core services:** users send load to unready endpoints. Ramp traffic after synthetic tests.
- **Enabling consumers too early:** events are processed against the wrong database or recovery point. Keep consumers paused until gates pass.
- **Enabling schedulers all at once:** overdue jobs cause bursts and duplicate side effects. Catch up by priority with concurrency limits.
- **Skipping fencing:** old primary and new site accept writes concurrently. Prove only one source holds write authority.
- **Picking latest or earliest offsets arbitrarily:** can drop or replay events. Select offsets via checkpoints and reconciliation.
- **Restoring old caches without freshness checks:** stale data causes wrong decisions. Invalidate or rebuild from primary sources.
- **Opening full traffic immediately:** cold caches and replica lag overload the system. Increase traffic in waves.
- **Lacking independent observability:** cannot verify gates and recovery progress. Prepare logging/metrics outside the incident scope.
- **Treating failback as reversed startup:** data and primary authority have changed. Plan synchronization and fencing separately.
- **Measuring RTO until servers run:** business journeys may still fail. Measure until SLIs and transaction tests pass.
- **Skipping external side-effect reconciliation:** transactions already handled at providers may be resent. Reconcile before retrying.
- **Not testing wrong ordering:** the runbook might fail to stop operators from enabling the wrong component. Test negative gates during drills.

## 20. Completion checklist

Before concluding recovery order has been verified, confirm:

- [ ] Dependency graph built for infrastructure, control plane, identity, data, messaging, and applications.
- [ ] Each dependency classified as hard, soft, readiness, recovery, operational, or external.
- [ ] Recovery tiers and business-journey priorities established.
- [ ] Ready conditions and evidence defined for each component.
- [ ] Old site fenced before new site accepts writes.
- [ ] Networking, storage, DNS, certificates, KMS, and secrets verified.
- [ ] Databases, object storage, and brokers restored to compatible recovery points.
- [ ] Consumers, workers, and schedulers held stopped until dependencies and data are ready.
- [ ] Caches, search, and read models rebuilt or verified for freshness.
- [ ] Traffic opened in waves with load limits and stop conditions.
- [ ] Retry storms, event storms, cache stampedes, and backlogs controlled.
- [ ] External transactions and unknown side effects reconciled before retrying.
- [ ] Unready prerequisites and out-of-order startup scenarios tested.
- [ ] Failover, fencing, split-brain prevention, and failback tested.
- [ ] RTO/RPO measured at component and business-journey levels.
- [ ] Report archives gates, timeline, manifests, offsets, transactions, and SLI/SLO evidence.

## Conclusion

The order of bringing components back online must derive from the dependency graph, recovery points, and business conditions. Infrastructure, access permissions, and data sources must be ready before dependent services; brokers must be verified before consumers; core services must pass readiness and synthetic tests before opening traffic; workers, schedulers, and external integrations must be enabled under limits to avoid load spikes or duplicate side effects. When every phase has recovery gates, fencing, reconciliation, and RTO/RPO evidence, operations can recover with control and prove that critical journeys work properly.
